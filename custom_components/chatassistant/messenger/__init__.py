"""Messenger hub: runs the enabled messenger modules."""
from __future__ import annotations

import asyncio
from collections import OrderedDict
from dataclasses import dataclass, field
import logging
from math import ceil
from time import monotonic, time
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send

from ..archive import MessageArchive
from ..const import (
    CONF_MESSENGER_SEND_TYPING,
    CONF_MSG_DISCORD_ENABLED,
    CONF_MSG_MATRIX_ENABLED,
    CONF_MSG_SIGNAL_ENABLED,
    CONF_MSG_TELEGRAM_ENABLED,
    CONF_MSG_WHATSAPP_ENABLED,
    CONF_SIGNAL_NUMBER,
    CONF_SIGNAL_URL,
    CONF_TG_API_HASH,
    CONF_TG_API_ID,
    CONF_WAHA_API_KEY,
    CONF_WAHA_SESSION,
    CONF_WAHA_SUBSCRIBE_PRESENCE,
    CONF_WAHA_URL,
    DEFAULT_WAHA_SESSION,
    SIGNAL_MESSENGER_EVENT,
)
from ..message_stats import MessageStats
from .base import (
    STATUS_CONNECTED,
    STATUS_ERROR,
    MessengerError,
    MessengerModule,
    MessengerPresence,
    ReactionState,
)
from .read_markers import ReadMarkers

_LOGGER = logging.getLogger(__name__)

ACTIVITY_CACHE = 512
TYPING_INTERVAL = 4
TYPING_ACTORS = 64
TYPING_UPDATE_INTERVAL = 1


@dataclass(slots=True)
class _TypingActivity:
    actors: dict[str, float] = field(default_factory=dict)
    last_event: float = 0
    published_until: float = 0
    pending: asyncio.TimerHandle | None = None

    @property
    def until(self) -> float:
        return max(self.actors.values(), default=0)


@dataclass(slots=True)
class _PresenceActivity:
    value: MessengerPresence | None
    observed_at: float
    expiry: asyncio.TimerHandle | None = None


class MessengerHub:
    """Holds the messenger modules of the config entry."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the hub."""
        self.hass = hass
        self.modules: dict[str, MessengerModule] = {}
        self.stats = MessageStats(hass)
        self.archive = MessageArchive(hass)
        self.read_markers = ReadMarkers(hass)
        self.send_typing = False
        self._typing: OrderedDict[tuple[str, str], _TypingActivity] = OrderedDict()
        self._presence: OrderedDict[tuple[str, str], _PresenceActivity] = OrderedDict()
        self._last_typing: OrderedDict[tuple[str, str], float] = OrderedDict()
        self._typing_requests: set[tuple[str, str]] = set()

    @callback
    def emit(self, event: dict[str, Any]) -> None:
        """Forward a module event to subscribed cards and archive if enabled."""
        if event.get("type") == "status":
            event = {**event, "send_typing": self.send_typing}
            if event.get("status") != STATUS_CONNECTED:
                self._clear_activity(event["key"])
        self.stats.observe(event)
        if (
            self.archive.enabled
            and event.get("type") in ("message", "sent")
            and isinstance(event.get("message"), dict)
        ):
            msg = event["message"]
            if "module" not in msg and event.get("module"):
                msg = {**msg, "module": event["module"]}
            self.hass.async_create_background_task(
                self.archive.async_record(msg),
                name="chatassistant_archive_msg",
            )
        async_dispatcher_send(self.hass, SIGNAL_MESSENGER_EVENT, event)

    @callback
    def emit_typing(
        self,
        module: str,
        chat_id: str,
        actors: dict[str, bool],
        *,
        timeout: int = 8,
        replace: bool = False,
    ) -> None:
        """Apply changes to the actors typing in a chat and publish its expiry."""
        key = (module, chat_id)
        activity = self._typing.pop(key, None)
        if activity is None:
            activity = _TypingActivity()
        now = monotonic()
        was_typing = activity.until > now
        actors_after = {
            actor: until for actor, until in activity.actors.items()
            if not replace and until > now
        }
        for actor, typing in actors.items():
            actors_after.pop(actor, None)
            if typing:
                actors_after[actor] = now + timeout
        if not actors_after:
            if activity.pending is not None:
                activity.pending.cancel()
            if was_typing:
                self._emit_typing_event(key, 0)
            return

        activity.actors = dict(list(actors_after.items())[-TYPING_ACTORS:])
        self._typing[key] = activity
        if len(self._typing) > ACTIVITY_CACHE:
            _, oldest = self._typing.popitem(last=False)
            if oldest.pending is not None:
                oldest.pending.cancel()

        if activity.until == activity.published_until and was_typing:
            if activity.pending is not None:
                activity.pending.cancel()
                activity.pending = None
            return
        delay = activity.last_event + TYPING_UPDATE_INTERVAL - now
        if not was_typing or delay <= 0 or activity.published_until <= now + delay:
            self._publish_typing(key)
        elif activity.pending is None:
            activity.pending = self.hass.loop.call_later(
                delay, self._publish_typing, key
            )

    @callback
    def _publish_typing(self, key: tuple[str, str]) -> None:
        activity = self._typing[key]
        if activity.pending is not None:
            activity.pending.cancel()
            activity.pending = None
        activity.last_event = monotonic()
        activity.published_until = activity.until
        remaining = max(0, ceil((activity.until - activity.last_event) * 1000))
        self._emit_typing_event(key, remaining)

    @callback
    def _emit_typing_event(self, key: tuple[str, str], remaining: int) -> None:
        module, chat_id = key
        self.emit(
            {"type": "typing", "module": module, "chat_id": chat_id,
             "typing_remaining_ms": remaining}
        )

    @callback
    def emit_presence(
        self,
        module: str,
        chat_id: str,
        presence: MessengerPresence | None,
        *,
        observed_at: float | None = None,
    ) -> None:
        """Publish the contact's current presence, including a withdrawn status."""
        key = (module, chat_id)
        observed_at = monotonic() if observed_at is None else observed_at
        existing = self._presence.get(key)
        if existing is not None:
            if observed_at < existing.observed_at:
                return
            if existing.value == presence:
                existing.observed_at = observed_at
                self._presence.move_to_end(key)
                return
            if existing.expiry is not None:
                existing.expiry.cancel()
        activity = self._presence[key] = _PresenceActivity(presence, observed_at)
        if presence is not None and presence.online_until is not None:
            remaining = presence.online_until.timestamp() - time()
            if remaining <= 0:
                activity.value = None
            else:
                activity.expiry = self.hass.loop.call_later(
                    remaining, self._expire_presence, key, activity
                )
        self._presence.move_to_end(key)
        if len(self._presence) > ACTIVITY_CACHE:
            oldest_key, oldest = self._presence.popitem(last=False)
            if oldest.expiry is not None:
                oldest.expiry.cancel()
                self._emit_presence_event(oldest_key, None)
        before = existing.value.to_dict() if existing and existing.value else None
        after = activity.value.to_dict() if activity.value else None
        if before != after:
            self._emit_presence_event(key, after)

    @callback
    def _emit_presence_event(
        self, key: tuple[str, str], presence: dict[str, Any] | None
    ) -> None:
        module, chat_id = key
        self.emit(
            {"type": "presence", "module": module, "chat_id": chat_id,
             "presence": presence}
        )

    @callback
    def _expire_presence(
        self, key: tuple[str, str], activity: _PresenceActivity
    ) -> None:
        if self._presence.get(key) is activity:
            self.emit_presence(*key, None, observed_at=activity.observed_at)

    @callback
    def _clear_activity(self, module: str | None = None) -> None:
        for key in list(self._typing):
            if module is not None and key[0] != module:
                continue
            if (timer := self._typing.pop(key).pending) is not None:
                timer.cancel()
        for key in list(self._presence):
            if module is not None and key[0] != module:
                continue
            if (timer := self._presence.pop(key).expiry) is not None:
                timer.cancel()

    @callback
    def enrich_chat_activity(self, chat: dict[str, Any]) -> None:
        """Include recent gateway activity in a chat snapshot."""
        key = (chat["module"], str(chat["id"]))
        if (typing := self._typing.get(key)) is not None:
            remaining = ceil((typing.until - monotonic()) * 1000)
            if remaining > 0:
                chat["typing_remaining_ms"] = remaining
        if key in self._presence:
            presence = self._presence[key].value
            if (
                presence and presence.online_until
                and presence.online_until.timestamp() <= time()
            ):
                presence = None
            chat["presence"] = presence.to_dict() if presence is not None else None

    async def async_send_typing(self, module: MessengerModule, chat_id: str) -> bool:
        """Send a heartbeat only with consent and throttle it across cards."""
        if (
            not self.send_typing
            or module.status != STATUS_CONNECTED
            or "typing" not in module.capabilities
            or chat_id.startswith("import_")
        ):
            return False
        key = (module.key, chat_id)
        now = monotonic()
        if (
            key in self._typing_requests
            or now - self._last_typing.get(key, -TYPING_INTERVAL) < TYPING_INTERVAL
        ):
            return False
        self._last_typing[key] = now
        self._last_typing.move_to_end(key)
        if len(self._last_typing) > ACTIVITY_CACHE:
            self._last_typing.popitem(last=False)
        self._typing_requests.add(key)
        try:
            await asyncio.wait_for(module.async_send_typing(chat_id), 10)
        finally:
            self._typing_requests.discard(key)
        return True

    @callback
    def emit_reactions(
        self, module: str, chat_id: str, message_id: int | str,
        state: ReactionState | None = None,
    ) -> None:
        """Update subscribed cards without treating a reaction as a new message."""
        self.emit(
            {
                "type": "reactions",
                "module": module,
                "chat_id": chat_id,
                "message_id": message_id,
                **(state.to_dict() if state is not None else {}),
            }
        )

    @callback
    def emit_edit(
        self, module: str, chat_id: str, message_id: int | str,
        text: str, edited_at: str | None, *, edit_updated_at: str | None = None,
        **fields: Any,
    ) -> None:
        """Send an edit to subscribed cards and update an archived original."""
        if self.archive.enabled:
            self.hass.async_create_background_task(
                self.archive.async_edit(
                    module, chat_id, str(message_id), text, edited_at, edit_updated_at
                ),
                name="chatassistant_archive_edit",
            )
        self.emit({
            "type": "edited", "module": module, "chat_id": chat_id,
            "message_id": message_id, "text": text, "edited_at": edited_at, **fields,
            **({"edit_updated_at": edit_updated_at} if edit_updated_at else {}),
        })

    def get(self, key: str) -> MessengerModule:
        """Return an enabled module or raise."""
        module = self.modules.get(key)
        if module is None:
            raise MessengerError(f"Messenger {key} is not enabled")
        return module

    async def async_start(self, options: dict[str, Any]) -> None:
        """Create and start every enabled module."""
        self.send_typing = bool(options.get(CONF_MESSENGER_SEND_TYPING, False))
        if (
            options.get(CONF_MSG_TELEGRAM_ENABLED)
            and options.get(CONF_TG_API_ID)
            and options.get(CONF_TG_API_HASH)
        ):
            from .telegram_user import TelegramUserModule, async_load_session

            session = await async_load_session(self.hass)
            self.modules["telegram"] = TelegramUserModule(
                self.hass,
                self,
                int(options[CONF_TG_API_ID]),
                str(options[CONF_TG_API_HASH]),
                session,
            )

        if options.get(CONF_MSG_WHATSAPP_ENABLED) and options.get(CONF_WAHA_URL):
            from .whatsapp_waha import WahaWhatsAppModule

            self.modules["whatsapp"] = WahaWhatsAppModule(
                self.hass,
                self,
                str(options[CONF_WAHA_URL]),
                str(options.get(CONF_WAHA_API_KEY, "")),
                str(options.get(CONF_WAHA_SESSION) or DEFAULT_WAHA_SESSION),
                subscribe_presence=bool(
                    options.get(CONF_WAHA_SUBSCRIBE_PRESENCE, False)
                ),
            )

        if options.get(CONF_MSG_SIGNAL_ENABLED) and options.get(CONF_SIGNAL_URL):
            from .signal_cli import SignalModule

            self.modules["signal"] = SignalModule(
                self.hass,
                self,
                str(options[CONF_SIGNAL_URL]),
                str(options.get(CONF_SIGNAL_NUMBER) or ""),
            )

        if options.get(CONF_MSG_MATRIX_ENABLED):
            from .matrix import MatrixModule, async_load_session as load_matrix

            matrix_session = await load_matrix(self.hass)
            if matrix_session:
                self.modules["matrix"] = MatrixModule(self.hass, self, matrix_session)

        if options.get(CONF_MSG_DISCORD_ENABLED):
            from .discord import DiscordModule, async_load_session as load_discord

            discord_session = await load_discord(self.hass)
            if discord_session:
                self.modules["discord"] = DiscordModule(self.hass, self, discord_session)

        for module in self.modules.values():
            # Connect in the background so a slow messenger never blocks setup
            self.hass.async_create_background_task(
                self._async_start_module(module),
                name=f"chatassistant_messenger_{module.key}",
            )

    async def _async_start_module(self, module: MessengerModule) -> None:
        try:
            await module.async_start()
        except Exception as err:  # noqa: BLE001 - shown in the card, logged here
            module.status = STATUS_ERROR
            module.error = str(err) or type(err).__name__
            _LOGGER.warning("Messenger %s could not start: %s", module.key, err)
        self.emit({"type": "status", **module.as_dict()})

    async def async_stop(self) -> None:
        """Stop all modules."""
        self.send_typing = False
        for module in list(self.modules.values()):
            try:
                await module.async_stop()
            except Exception:
                _LOGGER.exception("Messenger %s did not stop cleanly", module.key)
        self.modules.clear()
        self._clear_activity()
        self._last_typing.clear()
