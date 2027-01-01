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
import logging
import math
import secrets
import time
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.storage import Store
from homeassistant.helpers.translation import async_get_cached_translations
from homeassistant.util import dt as dt_util

from .const import (
    DOMAIN,
    PRESENCE_AWAY,
    SIGNAL_MESSENGER_EVENT,
    SIGNAL_PRESENCE_UPDATED,
    SIGNAL_STATION_UPDATED,
)
from .flush_store import FlushableStore
from .messenger import ACTION_ALLOWED, MessengerHub
from .messenger.base import STATUS_CONNECTED
from .messenger.matrix import MatrixModule
from .messenger.whatsapp_waha import WahaWhatsAppModule
from .texts import home_text
from .voice_messenger import SEND_TIMEOUT, emit_sent

if TYPE_CHECKING:
    from .session_manager import SessionManager

_LOGGER = logging.getLogger(__name__)

STORE_KEY = f"{DOMAIN}.away_reply"
STORE_VERSION = 1
# The full localized prefix distinguishes echoes from ordinary robot emoji.
MARKER = "🤖"
CHAT = "chat"
MESSENGERS = frozenset({"whatsapp", "telegram", "signal", "matrix", "discord"})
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


def is_auto_reply(hass: HomeAssistant, message: dict[str, Any]) -> bool:
    """Recognize marked events and echoes from either supported language."""
    if message.get("auto"):
        return True
    text = str(message.get("text") or "").lstrip()
    if not text.startswith(f"{MARKER} "):
        return False
    for language in ("de", "en"):
        texts = async_get_cached_translations(hass, language, "common", DOMAIN)
        prefix = texts.get(f"component.{DOMAIN}.common.away_reply_prefix")
        if prefix and text.startswith(f"{MARKER} {prefix}"):
            return True
    return False


_CONTACTS = vol.All([vol.All(str, vol.Length(min=1, max=256))], vol.Length(max=500))
SETTING = vol.Schema(
    {
        vol.Required("enabled"): bool,
        vol.Required("text"): vol.All(str, vol.Strip, vol.Length(min=1, max=500)),
        vol.Required("mode"): vol.In((MODE_AWAY, MODE_PERIOD)),
        vol.Optional("start"): vol.Any(None, _timestamp),
        vol.Optional("end"): vol.Any(None, _timestamp),
        vol.Optional("contacts", default=list): _CONTACTS,
        # Matrix room IDs survive a change from direct chat to group.
        vol.Optional("group_contacts"): _CONTACTS,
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


async def async_remove_away_reply(hass: HomeAssistant) -> None:
    """Forget private settings and reservations when removing the integration."""
    await FlushableStore(hass, STORE_VERSION, STORE_KEY, private=True).async_remove()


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
        self._pending: dict[str, asyncio.Task[None]] = {}
        self._accounts: dict[str, str] = {}
        self._revisions: dict[str, tuple[str | None, str]] = {}
        self.now: Callable[[], float] = time.time

    async def async_start(self) -> None:
        """Load the settings and listen to messages and presence."""
        data = await self._store.async_load()
        if not isinstance(data, dict):
            if data is not None:
                _LOGGER.warning("Ignoring invalid automatic reply storage")
            data = {}

        def section(name: str) -> dict[str, Any]:
            value = data.get(name)
            return value if isinstance(value, dict) else {}

        self.settings.clear()
        for target, setting in section("settings").items():
            # A damaged permission such as the string "false" must not opt in.
            try:
                self.settings[target] = check_setting(setting)
            except (vol.Invalid, HomeAssistantError):
                _LOGGER.warning("Ignoring invalid automatic reply settings")
        self._accounts = section("accounts")
        self._absence = {}
        for target, record in section("absence").items():
            if (
                isinstance(record, dict)
                and isinstance(record.get("since"), (int, float))
                and isinstance(record.get("answered"), list)
                and all(isinstance(item, str) for item in record["answered"])
            ):
                self._absence[target] = record
            elif target in self.settings:
                # Duplicate prevention is no longer reliable for this target.
                self.settings[target]["enabled"] = False
        self._sent = {
            k: [float(t) for t in v if isinstance(t, (int, float))]
            for k, v in section("sent").items()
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

    @callback
    def stop(self) -> None:
        """Revoke sends synchronously before any platform starts unloading."""
        self._revisions.clear()
        for unsub in self._unsubs:
            unsub()
        self._unsubs = []
        for task in self._tasks:
            task.cancel()

    async def async_stop(self) -> None:
        """Wait for cancellation and write what is pending."""
        if self._unsubs:
            self.stop()
        await asyncio.gather(
            *self._tasks, *self._pending.values(), return_exceptions=True
        )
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

    async def _write(self) -> dict[str, Any]:
        """Read back through a fresh store since save can fail silently."""
        reader: Store[dict[str, Any]] = Store(
            self.hass, STORE_VERSION, STORE_KEY, private=True
        )
        await self._store.async_save(self._data())
        data = await reader.async_load()
        return data if isinstance(data, dict) else {}

    async def async_set(self, target: str, setting: dict[str, Any] | None) -> None:
        """Block delivery until the change has reached private storage."""
        if not self._unsubs or target in self._pending:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="away_reply_changed"
            )
        self.set(target, setting)
        # A disconnected websocket must not leave an untracked store write.
        task = self.hass.async_create_task(
            self._confirm_setting(target), eager_start=False
        )
        self._pending[target] = task
        task.add_done_callback(lambda _: self._pending.pop(target))
        await asyncio.shield(task)

    async def _confirm_setting(self, target: str) -> None:
        """Finish verification and any rollback before the final unload save."""
        try:
            saved = await self._write()
        except (OSError, HomeAssistantError):
            saved = {}
        if (
            not isinstance(saved.get("settings"), dict)
            or not isinstance(saved.get("accounts"), dict)
            or saved.get("settings", {}).get(target) != self.settings.get(target)
            or saved.get("accounts", {}).get(target) != self._accounts.get(target)
        ):
            if target in self.settings:
                self.settings[target]["enabled"] = False
            self._save()
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="away_reply_storage"
            )

    # Settings

    def _account(self, target: str) -> str | None:
        """Keep account identifiers out of the store and the card."""
        if target.startswith(f"{CHAT}:"):
            return None
        module = self._hub.modules.get(target)
        if target not in MESSENGERS or module is None:
            return None
        mark = self._hub.action_account(module)
        if not mark:
            return None
        if isinstance(module, (MatrixModule, WahaWhatsAppModule)):
            scope = module.reply_scope
            return f"{scope}:{mark}" if scope else None
        return mark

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

    def _contact_ref(self, target: str, user_id: str) -> str:
        """Scope opaque contact IDs to the user who sees them."""
        if user_id.startswith("local:"):
            return user_id
        mark = self._hub.chat_reference(target, user_id)
        return f"local:{mark}" if mark else ""

    def card_setting(self, target: str) -> dict[str, Any] | None:
        """Hide even previously saved HA user IDs from the card."""
        setting = self.describe(target)
        if setting and target.startswith(f"{CHAT}:"):
            setting["contacts"] = [
                ref
                for uid in setting["contacts"]
                if (ref := self._contact_ref(target, uid))
            ]
        return setting

    def notify_cards(self, target: str, source: ActiveConnection | None = None) -> None:
        """Ask only the other authorized cards to refresh, without sending data."""
        for sid in self._manager._local_ids():
            station = self._manager.get_station(sid)
            if (
                not station
                or not (connection := station.connection)
                or connection is source
            ):
                continue
            if target.startswith(f"{CHAT}:"):
                if target != f"{CHAT}:{station.user_id}":
                    continue
            elif not connection.user or not connection.user.is_admin:
                continue
            self._manager.send_to_station(sid, {"event_type": "away_reply_updated"})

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
            ref = self._contact_ref(f"{CHAT}:{user_id}", station.user_id)
            if ref:
                found.setdefault(ref, item.get("user_name") or station.label)
        return [{"id": uid, "name": name} for uid, name in found.items()]

    def hub_modules(self) -> list[str]:
        """Keys of the messenger modules of this home."""
        return sorted(MESSENGERS.intersection(self._hub.modules))

    # Absence

    def _away_stations(self, target: str) -> list[str]:
        """Only known stations of this recipient can start a local absence."""
        if not target.startswith(f"{CHAT}:"):
            return []
        presence = self._manager.presence
        return [
            sid
            for sid in presence.stations
            if presence.station(sid) == PRESENCE_AWAY
            and (station := self._manager.get_station(sid)) is not None
            and target == f"{CHAT}:{station.user_id}"
        ]

    @callback
    def sync_presence(self, _now: datetime | None = None) -> None:
        """Start or end the absences that follow the presence."""
        now = self.now()
        changed = False
        presence = self._manager.presence
        for target, setting in self.settings.items():
            if setting.get("mode") != MODE_AWAY:
                continue
            record = self._absence.get(target)
            stations = self._away_stations(target)
            if record is not None and target.startswith(f"{CHAT}:"):
                # Across disconnects keep only stations linked to this absence.
                # Legacy records lack ownership until the first registration.
                previous = record.get("stations")
                if not isinstance(previous, list):
                    if not stations and any(
                        self._manager.get_station(sid) is None
                        and presence.station(sid) == PRESENCE_AWAY
                        for sid in presence.stations
                    ):
                        continue
                    previous = []
                stations.extend(
                    sid
                    for sid in previous
                    if isinstance(sid, str)
                    and self._manager.get_station(sid) is None
                    and presence.station(sid) == PRESENCE_AWAY
                )
            if presence.hub() == PRESENCE_AWAY or stations:
                if setting.get("enabled") and record is None:
                    record = self._absence[target] = {"since": now, "answered": []}
                    changed = True
                if record is not None and record.get("stations") != stations:
                    record["stations"] = stations
                    changed = True
            elif record is not None:
                self._cancel(target)
                del self._absence[target]
                changed = True
        if changed:
            self._save()

    def _since(self, target: str) -> float | None:
        """Start of the running absence, None if the target does not answer."""
        setting = self.describe(target)
        if (
            not self._unsubs
            or target in self._pending
            or not setting
            or not setting.get("enabled")
        ):
            return None
        if setting.get("mode") == MODE_PERIOD:
            start, end = _ts(setting.get("start")), _ts(setting.get("end"))
            now = self.now()
            if start is None or end is None or not start <= now < end:
                return None
            return start
        if self._manager.presence.hub() != PRESENCE_AWAY and not self._away_stations(
            target
        ):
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
        if (
            since is None
            or not math.isfinite(sent_at)
            or sent_at < since
            or now - sent_at > MAX_AGE
        ):
            return False
        record = self._absence.get(target)
        if record is None or record.get("since") != since:
            record = self._absence[target] = {"since": since, "answered": []}
        module = self._hub.modules.get(target)
        if isinstance(module, WahaWhatsAppModule):
            canonical = module.canonical_chat_id
            if any(canonical(c) == canonical(contact) for c in record["answered"]):
                return False
        elif contact in record["answered"]:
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

    def _send(
        self, target: str, contact: str, job: Callable[[], Awaitable[None]]
    ) -> None:
        """Persist the reservation before any delivery, including local notices."""
        label = target.split(":", 1)[0]
        since = self._absence[target]["since"]

        async def run() -> None:
            try:
                # Cancelling delivery must not interrupt a write in the executor.
                save = self.hass.async_create_task(self._write())
                try:
                    saved = await asyncio.shield(save)
                except asyncio.CancelledError:
                    await save
                    raise
                record = saved.get("absence", {}).get(target, {})
                if record.get("since") != since or contact not in record.get(
                    "answered", []
                ):
                    raise HomeAssistantError(
                        translation_domain=DOMAIN, translation_key="away_reply_storage"
                    )
                if self._since(target) == since:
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
        if event.get("type") == "status":
            key = str(event.get("key") or "")
            if (
                key in MESSENGERS
                and key in self._revisions
                and self._revisions[key][0] != self._account(key)
            ):
                self.revision(key)
                self.notify_cards(key)
            return
        if event.get("type") != "message" or event.get("account_conflict"):
            return
        msg = event.get("message")
        chat = event.get("chat")
        if not isinstance(msg, dict) or not isinstance(chat, dict):
            return
        module = str(msg.get("module") or event.get("module") or "")
        setting = self.settings.get(module)
        chat_id = str(msg.get("chat_id") or chat.get("id") or "")
        provider = self._hub.modules.get(module)
        if (
            setting is None
            or provider is None
            or not chat_id
            or msg.get("out") is not False
            or event.get("module", module) != module
            or chat.get("invite")
            or chat.get("server_channel")
            or chat.get("module", module) != module
            or str(chat.get("id")) != chat_id
        ):
            return
        if (
            msg.get("group_event")
            or msg.get("deleted")
            or msg.get("auto")
            or str(msg.get("text") or "").lstrip().startswith(MARKER)
            or msg.get("sender_bot")
            or msg.get("sender_unknown")
        ):
            return
        kind = chat.get("kind")
        contacts = setting.get("contacts", [])
        selected = chat_id in contacts
        if isinstance(provider, MatrixModule):
            # Old selections have no proof of group consent. Require re-selection.
            group = chat_id in setting.get("group_contacts", ())
            selected = selected and group == (kind == "group")
        if isinstance(provider, WahaWhatsAppModule):
            canonical = provider.canonical_chat_id
            chat_id = canonical(chat_id)
            selected = any(canonical(c) == chat_id for c in contacts)
        if kind == "group":
            if not setting.get("groups") or not selected:
                return
        elif kind not in ("user", "direct") or not (
            selected or setting.get("everyone")
        ):
            return

        def allowed() -> bool:
            return (
                self._hub.modules.get(module) is provider
                and provider.status == STATUS_CONNECTED
                and self.settings.get(module) is setting
                and self.active(module)
                and (
                    not isinstance(provider, MatrixModule)
                    or provider.can_auto_reply(chat_id, kind)
                )
            )

        sent_at = _ts(msg.get("ts"))
        if sent_at is None or not allowed() or not self._take(module, chat_id, sent_at):
            return

        async def deliver() -> None:
            if not allowed():
                return
            token = ACTION_ALLOWED.set(allowed)
            try:
                async with asyncio.timeout(SEND_TIMEOUT):
                    sent = await provider.async_send_text(
                        chat_id, self.reply_text(module)
                    )
            finally:
                ACTION_ALLOWED.reset(token)
            if sent and allowed():
                emit_sent(self._hub, module, {**sent, "auto": True})

        self._send(module, chat_id, deliver)

    @callback
    def on_chat_message(self, sender_id: str, target_id: str, sent_at: float) -> None:
        """Answer a direct chat message between two stations of this home."""
        sender = self._manager.get_station(sender_id)
        target = self._manager.get_station(target_id)
        if sender is None or target is None or sender.is_remote or target.is_remote:
            return
        if not sender.user_id or not target.user_id or sender.user_id == target.user_id:
            return
        key = f"{CHAT}:{target.user_id}"
        setting = self.settings.get(key)
        contact = sender.user_id
        if setting is None:
            return
        if (
            not setting.get("everyone")
            and contact not in setting["contacts"]
            and self._contact_ref(key, contact) not in setting["contacts"]
        ):
            return

        def eligible() -> bool:
            return (
                self._manager.access.allows(sender.user_id, CHAT)
                and self._manager.access.allows(target.user_id, CHAT)
                and self._manager.can_direct_chat(sender_id, target_id)
                and (
                    setting["mode"] == MODE_PERIOD
                    or self._manager.presence.effective(target_id) == PRESENCE_AWAY
                )
            )

        if not eligible() or not self._take(key, contact, sent_at):
            return

        async def deliver() -> None:
            if (
                self._manager.get_station(sender_id) is not sender
                or self._manager.get_station(target_id) is not target
                or not eligible()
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

        self._send(key, contact, deliver)
