"""Automatic reply while nobody is home (Brainstorm e5bf9c7f).

One setting per messenger module (house accounts, administrators only) and one
per Home Assistant user for the own chat. A contact gets at most one reply per
absence, also across reloads and restarts, and only a selected contact unless
the owner answers everyone. Message texts never reach the log.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from datetime import datetime
import hashlib
import logging
import secrets
import time
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.util import dt as dt_util

from .const import (
    DOMAIN,
    PRESENCE_AWAY,
    SIGNAL_MESSENGER_EVENT,
    SIGNAL_PRESENCE_UPDATED,
    SIGNAL_STATION_UPDATED,
)
from .flush_store import FlushableStore
from .texts import home_text

if TYPE_CHECKING:
    from .messenger import MessengerHub
    from .session_manager import SessionManager

_LOGGER = logging.getLogger(__name__)

STORE_KEY = f"{DOMAIN}.away_reply"
STORE_VERSION = 1
# Every reply starts with it, and no message that starts with it is answered,
# also not one from another home with the same feature.
MARKER = "🤖"
CHAT = "chat"
MODE_AWAY = "away"
MODE_PERIOD = "period"
MAX_PER_HOUR = 20
# History loaded after a reconnect is never answered
MAX_AGE = 600.0
HOUR = 3600.0


def _timestamp(value: Any) -> str:
    """Accept an ISO date and time with a time zone."""
    parsed = dt_util.parse_datetime(str(value)) if isinstance(value, str) else None
    if parsed is None or parsed.tzinfo is None:
        raise vol.Invalid("expected an ISO date and time with a time zone")
    return parsed.isoformat()


SETTING = vol.Schema(
    {
        vol.Required("enabled"): bool,
        vol.Required("text"): vol.All(str, vol.Strip, vol.Length(min=1, max=500)),
        vol.Required("mode"): vol.In((MODE_AWAY, MODE_PERIOD)),
        vol.Optional("start"): vol.Any(None, _timestamp),
        vol.Optional("end"): vol.Any(None, _timestamp),
        vol.Optional("contacts", default=list): vol.All(
            [vol.All(str, vol.Length(min=1, max=256))], vol.Length(max=500)
        ),
        vol.Optional("everyone", default=False): bool,
        vol.Optional("groups", default=False): bool,
    }
)


def _ts(value: Any) -> float | None:
    """Seconds since the epoch of a stored ISO time."""
    parsed = dt_util.parse_datetime(value) if isinstance(value, str) else None
    return parsed.timestamp() if parsed is not None else None


def check_setting(setting: dict[str, Any]) -> dict[str, Any]:
    """Validate a setting; a period needs a start before its end."""
    clean: dict[str, Any] = SETTING(setting)
    if clean["mode"] == MODE_PERIOD:
        start, end = _ts(clean.get("start")), _ts(clean.get("end"))
        if start is None or end is None or start >= end:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="away_reply_period"
            )
    return clean


class AwayReply:
    """Answer incoming messages once per contact while nobody is home."""

    def __init__(
        self, hass: HomeAssistant, manager: SessionManager, hub: MessengerHub
    ) -> None:
        """Prepare; async_start loads the store and starts listening."""
        self.hass = hass
        self._manager = manager
        self._hub = hub
        self._store = FlushableStore(
            hass, STORE_VERSION, STORE_KEY, private=True, atomic_writes=True
        )
        self.settings: dict[str, dict[str, Any]] = {}
        # target -> {"since": float, "answered": [contact, ...]}
        self._absence: dict[str, dict[str, Any]] = {}
        self._sent: dict[str, list[float]] = {}
        self._capped: set[str] = set()
        self._unsubs: list[CALLBACK_TYPE] = []
        self._tasks: dict[asyncio.Task[None], str] = {}
        self._accounts: dict[str, str] = {}
        self._revisions: dict[str, tuple[str | None, str]] = {}
        self.now: Callable[[], float] = time.time

    async def async_start(self) -> None:
        """Load the settings and listen to messages and presence."""
        data = await self._store.async_load() or {}
        self.settings = {
            str(k): v
            for k, v in (data.get("settings") or {}).items()
            if isinstance(v, dict)
        }
        self._accounts = data.get("accounts") or {}
        self._absence = {
            str(k): v
            for k, v in (data.get("absence") or {}).items()
            if isinstance(v, dict) and isinstance(v.get("since"), (int, float))
        }
        self._sent = {
            str(k): [float(t) for t in v if isinstance(t, (int, float))]
            for k, v in (data.get("sent") or {}).items()
            if isinstance(v, list)
        }
        self._unsubs = [
            async_dispatcher_connect(self.hass, SIGNAL_MESSENGER_EVENT, self._on_event),
            async_dispatcher_connect(
                self.hass, SIGNAL_STATION_UPDATED, self.sync_presence
            ),
            async_dispatcher_connect(
                self.hass, SIGNAL_PRESENCE_UPDATED, self.sync_presence
            ),
        ]
        self.sync_presence()

    async def async_stop(self) -> None:
        """Stop listening and write what is pending."""
        for unsub in self._unsubs:
            unsub()
        self._unsubs = []
        tasks = list(self._tasks)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await self._store.async_save(self._data())

    def _data(self) -> dict[str, Any]:
        return {
            "settings": self.settings,
            "accounts": self._accounts,
            "absence": self._absence,
            "sent": self._sent,
        }

    def _save(self) -> None:
        self._store.async_delay_save(self._data, 1)

    async def async_flush(self) -> None:
        """Confirm settings changes only after writing them to storage."""
        await self._store.async_flush()

    # Settings

    def _account(self, target: str) -> str | None:
        """Keep account identifiers out of the store and the card."""
        if target.startswith(f"{CHAT}:"):
            return None
        module = self._hub.modules.get(target)
        identity = module.reply_account if module else None
        return hashlib.sha256(identity.encode()).hexdigest() if identity else None

    def revision(self, target: str) -> str:
        """Invalidate open forms on edits, account changes and reloads."""
        account = self._account(target)
        current = self._revisions.get(target)
        if current is None or current[0] != account:
            current = self._revisions[target] = (account, secrets.token_hex(16))
        return current[1]

    def _cancel(self, target: str) -> None:
        for task, key in self._tasks.items():
            if key == target:
                task.cancel()

    @callback
    def set(self, target: str, setting: dict[str, Any] | None) -> None:
        """Store a checked setting, or remove it with None."""
        old = self.describe(target)
        new = None if setting is None else check_setting(setting)
        account = self._account(target)
        if new and not target.startswith(f"{CHAT}:") and not account:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="away_reply_account"
            )
        self._cancel(target)
        self._revisions.pop(target, None)
        if new is None:
            self.settings.pop(target, None)
            self._accounts.pop(target, None)
        else:
            self.settings[target] = new
            if account:
                self._accounts[target] = account
        # The same absence survives text edits, toggles and timezone changes.
        if (
            old is None
            or new is None
            or old["mode"] != new["mode"]
            or (
                new["mode"] == MODE_PERIOD
                and any(_ts(old.get(k)) != _ts(new.get(k)) for k in ("start", "end"))
            )
        ):
            self._absence.pop(target, None)
        self._capped.discard(target)
        self.sync_presence()
        self._save()

    def describe(self, target: str) -> dict[str, Any] | None:
        """Return settings only for the account that granted permission."""
        setting = self.settings.get(target)
        if setting is None:
            return None
        if not target.startswith(f"{CHAT}:"):
            account = self._account(target)
            if not account or account != self._accounts.get(target):
                return None
        return dict(setting)

    def active(self, target: str) -> bool:
        """Whether the target answers right now."""
        return self._since(target) is not None

    def people(self, user_id: str) -> list[dict[str, str]]:
        """Other people with a local station this user sees, for the own chat."""
        found: dict[str, str] = {}
        for item in self._manager.list_stations(user_id):
            station = self._manager.get_station(str(item.get("station_id")))
            if (
                station is None
                or station.is_remote
                or not station.user_id
                or station.user_id == user_id
                or not item.get("accepts_chat")
            ):
                continue
            found.setdefault(station.user_id, item.get("user_name") or station.label)
        return [{"id": uid, "name": name} for uid, name in found.items()]

    def hub_modules(self) -> list[str]:
        """Keys of the messenger modules of this home."""
        return list(self._hub.modules)

    # Absence

    def _away(self, target: str) -> bool:
        presence = self._manager.presence
        if presence.hub() == PRESENCE_AWAY:
            return True
        if not target.startswith(f"{CHAT}:"):
            return False
        user_id = target.split(":", 1)[1]
        return any(
            presence.station(station_id) == PRESENCE_AWAY
            for station_id in presence.stations
            if (st := self._manager.get_station(station_id)) is not None
            and st.user_id == user_id
        )

    @callback
    def sync_presence(self, _now: datetime | None = None) -> None:
        """Start or end the absences that follow the presence."""
        now = self.now()
        changed = False
        for target, setting in self.settings.items():
            if setting.get("mode") != MODE_AWAY:
                continue
            running = target in self._absence
            if self._away(target):
                if setting.get("enabled") and not running:
                    self._absence[target] = {"since": now, "answered": []}
                    changed = True
            elif running:
                self._cancel(target)
                # Station ownership becomes known only on registration.
                presence = self._manager.presence
                if target.startswith(f"{CHAT}:") and any(
                    self._manager.get_station(sid) is None
                    and presence.station(sid) == PRESENCE_AWAY
                    for sid in presence.stations
                ):
                    continue
                del self._absence[target]
                changed = True
        if changed:
            self._save()

    def _since(self, target: str) -> float | None:
        """Start of the running absence, None if the target does not answer."""
        setting = self.describe(target)
        if not setting or not setting.get("enabled"):
            return None
        if setting.get("mode") == MODE_PERIOD:
            start, end = _ts(setting.get("start")), _ts(setting.get("end"))
            now = self.now()
            if start is None or end is None or not start <= now < end:
                return None
            return start
        if not self._away(target):
            return None
        record = self._absence.get(target)
        return float(record["since"]) if record else None

    # Answering

    def reply_text(self, target: str) -> str:
        """The marked reply text."""
        prefix = home_text(self.hass, "away_reply_prefix")
        return f"{MARKER} {prefix} {self.settings[target]['text']}"

    def _take(self, target: str, contact: str, sent_at: float) -> bool:
        """Reserve the one reply for this contact, if it may get one."""
        since = self._since(target)
        now = self.now()
        if since is None or sent_at < since or now - sent_at > MAX_AGE:
            return False
        record = self._absence.get(target)
        if record is None or record.get("since") != since:
            record = self._absence[target] = {"since": since, "answered": []}
        if contact in record["answered"]:
            return False
        recent = [t for t in self._sent.get(target, []) if now - t < HOUR]
        self._sent[target] = recent
        if len(recent) >= MAX_PER_HOUR:
            if target not in self._capped:
                self._capped.add(target)
                _LOGGER.warning(
                    "Automatic reply for %s paused: %s replies in the last hour",
                    target.split(":", 1)[0],
                    MAX_PER_HOUR,
                )
            return False
        self._capped.discard(target)
        # Marked before sending: a failed send is never repeated
        record["answered"].append(contact)
        recent.append(now)
        return True

    def _send(self, target: str, job: Callable[[], Awaitable[None]]) -> None:
        """Persist the reservation before any delivery, including local notices."""
        label = target.split(":", 1)[0]

        async def run() -> None:
            try:
                # Cancelling delivery must not interrupt a write in the executor.
                save = self.hass.async_create_task(self._store.async_save(self._data()))
                try:
                    await asyncio.shield(save)
                except asyncio.CancelledError:
                    await save
                    raise
                if self.active(target):
                    await job()
            except Exception as err:  # noqa: BLE001 - never log provider details
                _LOGGER.warning(
                    "Automatic reply via %s failed: %s", label, type(err).__name__
                )

        task = self.hass.async_create_background_task(
            run(), name="chatassistant_away_reply"
        )
        self._tasks[task] = target
        task.add_done_callback(self._tasks.pop)

    @callback
    def _on_event(self, event: dict[str, Any]) -> None:
        """Answer an incoming messenger message."""
        if event.get("type") != "message":
            return
        msg = event.get("message")
        chat = event.get("chat")
        if not isinstance(msg, dict) or not isinstance(chat, dict):
            return
        module = str(msg.get("module") or event.get("module") or "")
        setting = self.settings.get(module)
        chat_id = str(msg.get("chat_id") or chat.get("id") or "")
        if setting is None or not chat_id or msg.get("out"):
            return
        if (
            msg.get("group_event")
            or msg.get("deleted")
            or msg.get("auto")
            or msg.get("sender_bot")
        ):
            return
        if str(msg.get("text") or "").lstrip().startswith(MARKER):
            return
        kind = chat.get("kind")
        selected = chat_id in setting.get("contacts", [])
        if kind == "group":
            if not setting.get("groups") or not selected:
                return
        elif kind not in ("user", "direct") or not (
            selected or setting.get("everyone")
        ):
            return
        sent_at = _ts(msg.get("ts"))
        if sent_at is None or not self._take(module, chat_id, sent_at):
            return
        self._send(module, lambda: self._async_send_messenger(module, chat_id))

    async def _async_send_messenger(self, module_key: str, chat_id: str) -> None:
        module = self._hub.modules.get(module_key)
        if module is None:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="away_reply_failed"
            )
        sent = await module.async_send_text(chat_id, self.reply_text(module_key))
        if isinstance(sent, dict) and sent:
            self._hub.emit(
                {
                    "type": "sent",
                    "module": module_key,
                    "message": {**sent, "auto": True},
                }
            )

    @callback
    def on_chat_message(self, sender_id: str, target_id: str, sent_at: float) -> None:
        """Answer a direct chat message between two stations of this home."""
        sender = self._manager.get_station(sender_id)
        target = self._manager.get_station(target_id)
        if sender is None or target is None or sender.is_remote or target.is_remote:
            return
        if not target.user_id or sender.user_id == target.user_id:
            return
        key = f"{CHAT}:{target.user_id}"
        setting = self.settings.get(key)
        contact = sender.user_id or sender_id
        if setting is None:
            return
        if not setting.get("everyone") and contact not in setting.get("contacts", []):
            return
        if not self._take(key, contact, sent_at):
            return

        async def deliver() -> None:
            if (
                self._manager.get_station(sender_id) is not sender
                or self._manager.get_station(target_id) is not target
            ):
                return
            # Only the station that wrote gets the notice
            delivered = self._manager.send_to_station(
                sender_id,
                {
                    "event_type": "chat_auto_reply",
                    "sender_id": target_id,
                    "sender_name": target.label,
                    "text": self.reply_text(key),
                    "auto": True,
                    "timestamp": int(self.now() * 1000),
                },
            )
            if not delivered:
                _LOGGER.warning(
                    "Automatic reply via %s failed: %s", CHAT, "not delivered"
                )

        self._send(key, deliver)
