"""Messenger hub: runs the enabled messenger modules."""
from __future__ import annotations

import asyncio
from collections import OrderedDict, defaultdict, deque
from collections.abc import Callable
from contextvars import ContextVar
from dataclasses import dataclass, field
import logging
from math import ceil
from time import monotonic, time
from typing import TYPE_CHECKING, Any

from homeassistant.components import persistent_notification
from homeassistant.core import HomeAssistant, ServiceResponse, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.translation import async_get_translations

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry

    from ..once_text import OnceTexts

from ..archive import MessageArchive, message_timestamp
from ..const import (
    CHILD_SEND_LIMITS,
    CONF_CHILD_MESSENGER,
    CONF_MESSENGER_SEND_TYPING,
    CONF_MSG_DISCORD_ENABLED,
    CONF_MSG_FACEBOOK_ENABLED,
    CONF_MSG_MATRIX_ENABLED,
    CONF_MSG_PLAYSTATION_ENABLED,
    CONF_MSG_SIGNAL_ENABLED,
    CONF_MSG_TELEGRAM_ENABLED,
    CONF_MSG_WHATSAPP_ENABLED,
    CONF_SIGNAL_LINK_KNOWN,
    CONF_SIGNAL_NUMBER,
    CONF_SIGNAL_URL,
    CONF_TG_API_HASH,
    CONF_TG_API_ID,
    CONF_WAHA_API_KEY,
    CONF_WAHA_SESSION,
    CONF_WAHA_SUBSCRIBE_PRESENCE,
    CONF_WAHA_URL,
    DEFAULT_WAHA_SESSION,
    DOMAIN,
    EVENT_MESSENGER_CALL,
    SIGNAL_MESSENGER_EVENT,
)
from ..message_stats import MessageStats
from ..notify_channels import xplora_phone_registrations
from ..privacy import UrlCipher
from ..texts import home_text
from .base import (
    CALL_RING_SECONDS,
    STATUS_CONNECTED,
    STATUS_ERROR,
    STATUS_UNAUTHORIZED,
    VCARD_MAX_BYTES,
    MessengerError,
    MessengerModule,
    MessengerPresence,
    ReactionState,
    contact_from_vcards,
    deleted_message,
    deletion_id,
    deletion_ids,
    telegram_channel,
)
from .child_unread import ChildUnread
from .push import MessengerPush
from .read_markers import ReadMarkers
from .unread import UnreadCounter

_LOGGER = logging.getLogger(__name__)

# Only set during one automation send. Providers that await an upload or
# backoff must recheck the grant before issuing another request.
ACTION_ALLOWED: ContextVar[Callable[[], bool] | None] = ContextVar(
    "chatassistant_action_allowed", default=None
)


def check_action_allowed() -> None:
    """Stop a multi-step send if its approval expired while waiting."""
    if (allowed := ACTION_ALLOWED.get()) is not None and not allowed():
        raise MessengerError("Automation approval expired")


ACTIVITY_CACHE = 512
TYPING_INTERVAL = 4
TYPING_ACTORS = 64
TYPING_UPDATE_INTERVAL = 1
RECENT_MESSAGES = 2000
ENDED_CALLS = 50


def _child_display_name(name: str | None, identifier: str, fallback: str) -> str:
    """Keep missing names, raw IDs and phone numbers out of parent pushes."""
    name = (name or "").strip()
    if name == identifier or not any(char.isalpha() for char in name):
        return fallback
    if sum(char.isdecimal() for char in name) >= 5:
        return fallback
    return name


@dataclass(slots=True)
class _ChildSendWindow:
    timestamps: deque[float] = field(default_factory=deque)
    notify_after: float = 0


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
        self.once_texts: OnceTexts | None = None
        self.read_markers = ReadMarkers(hass)
        self.unread = UnreadCounter(self)
        self.child_unread = ChildUnread(self)
        self.push = MessengerPush(self)
        self._cipher = UrlCipher(hass)
        self.send_typing = False
        self._typing: OrderedDict[tuple[str, str], _TypingActivity] = OrderedDict()
        self._presence: OrderedDict[tuple[str, str], _PresenceActivity] = OrderedDict()
        self._calls: dict[
            tuple[str, str], tuple[dict[str, Any], asyncio.TimerHandle]
        ] = {}
        self._ended_calls: OrderedDict[tuple[str, str], None] = OrderedDict()
        self._last_typing: OrderedDict[tuple[str, str], float] = OrderedDict()
        self._typing_requests: set[tuple[str, str]] = set()
        self._deleted: set[tuple[str, str, str]] = set()
        self._deletions_loaded = False
        self._deletions_lock = asyncio.Lock()
        self._recent: OrderedDict[tuple[str, str, str], dict[str, Any]] = OrderedDict()
        self._contact_downloads = asyncio.Semaphore(4)
        self.action_tasks: set[asyncio.Task[ServiceResponse]] = set()
        self._start_tasks: set[asyncio.Task[Any]] = set()
        self._stopping = False
        self._entry: Any = None
        self._child_sends: dict[tuple[str, str, str], _ChildSendWindow] = defaultdict(
            _ChildSendWindow
        )
        self._reauth_started: set[str] = set()
        # Reauth requests that arrived before the hub knew its config entry
        self._reauth_pending: set[str] = set()
        self._skip_reload = False

    def signal_linked(self, account: str, url: str, known: frozenset[str]) -> bool:
        """Store the account a phone was just linked to (reloads the entry).

        Only while this link is still the one in the options: a late answer
        must not replace an account the user chose meanwhile.
        """
        if self._entry is None or self._stopping:
            return False
        current = self._entry.options
        stored_known = current.get(CONF_SIGNAL_LINK_KNOWN)
        if (
            not current.get(CONF_MSG_SIGNAL_ENABLED)
            or current.get(CONF_SIGNAL_NUMBER)
            or not isinstance(stored_known, list)
            or frozenset(stored_known) != known
            or str(current.get(CONF_SIGNAL_URL) or "").rstrip("/") != url
        ):
            return False
        options = {**current, CONF_SIGNAL_NUMBER: account}
        options.pop(CONF_SIGNAL_LINK_KNOWN, None)
        self.hass.config_entries.async_update_entry(self._entry, options=options)
        return True

    @property
    def child_user(self) -> str | None:
        """Return the HA user of the child messenger, if one is set up."""
        if self._entry is None:
            return None
        user: str | None = self._entry.options.get(CONF_CHILD_MESSENGER, {}).get("user")
        return user

    def child_contacts(self, user_id: str, account: int | None) -> dict[str, str]:
        """Read current grants on every request and event."""
        if not account or self._entry is None or self._stopping:
            return {}
        profile = self._entry.options.get(CONF_CHILD_MESSENGER, {})
        if profile.get("user") != user_id or profile.get("account") != account:
            return {}
        return dict(profile.get("contacts", {}))

    async def async_check_child_send(self, chat_id: str) -> None:
        """Reserve an authorized send before yielding to the Telegram client."""
        profile = self._entry.options[CONF_CHILD_MESSENGER]
        now = monotonic()
        active = []
        for key, seconds, default in CHILD_SEND_LIMITS:
            limit = profile.get(key, default)
            if not limit:
                continue
            window = self._child_sends[profile["user"], chat_id, key]
            times = window.timestamps
            while times and times[0] <= now - seconds:
                times.popleft()
            if len(times) >= limit:
                if now >= window.notify_after:
                    window.notify_after = now + seconds
                    await self._async_notify_child_limit(profile, chat_id, key, limit)
                raise ServiceValidationError(
                    translation_domain=DOMAIN, translation_key="child_send_limit"
                )
            active.append(times)
        # A refused send must not consume space in the other window.
        for times in active:
            times.append(now)

    async def _async_notify_child_limit(
        self, profile: dict[str, Any], chat_id: str, key: str, limit: int
    ) -> None:
        """Only show the generic household notice if no phones were selected."""
        texts = await async_get_translations(
            self.hass, self.hass.config.language, "common", [DOMAIN]
        )
        prefix = f"component.{DOMAIN}.common.child_"
        title = texts[prefix + "title"]
        phones = profile.get("parent_phones")
        if not phones:
            persistent_notification.async_create(
                self.hass,
                texts[prefix + key],
                title=title,
                notification_id=f"{DOMAIN}_child_{key}",
            )
            return

        uid = profile["user"]
        user = await self.hass.auth.async_get_user(uid)
        message = texts[prefix + "push_" + key].format(
            child=_child_display_name(
                user.name if user else None, uid, texts[prefix + "unnamed_child"]
            ),
            contact=_child_display_name(
                profile["contacts"].get(chat_id),
                chat_id,
                texts[prefix + "unnamed_contact"],
            ),
            limit=limit,
        )
        for service in dict.fromkeys(phones):
            self._entry.async_create_task(
                self.hass,
                self._async_push_child_limit(service, uid, title, message),
                "chatassistant_child_limit",
            )

    async def _async_push_child_limit(
        self, service: str, uid: str, title: str, message: str
    ) -> None:
        """Send directly to one verified Companion App, keeping names off the bus."""
        try:
            targets = xplora_phone_registrations(self.hass, [service])
            if not targets or any(
                entry.data.get("user_id") == uid for entry in targets.values()
            ):
                _LOGGER.warning("Child messenger parent phone unavailable or invalid")
                return
            async with asyncio.timeout(10):
                await self.hass.data["mobile_app"]["notify"].async_send_message(
                    message, title=title, target=list(targets)
                )
        except Exception as err:  # noqa: BLE001 - providers may echo the message
            _LOGGER.warning(
                "Child messenger parent push failed (%s)", type(err).__name__
            )

    @callback
    def remember_signal_number(self, number: str) -> None:
        """Keep the only account of the Signal app in the options.

        The module already uses it. Reloading would only cut off running calls.
        """
        if (entry := self._entry) is None:
            return
        self._skip_reload = bool(entry.update_listeners)
        self.hass.config_entries.async_update_entry(
            entry, options={**entry.options, CONF_SIGNAL_NUMBER: number}
        )

    @callback
    def take_skip_reload(self) -> bool:
        """Tell once whether the last change of the options was our own."""
        skip, self._skip_reload = self._skip_reload, False
        return skip

    def trigger_reauth(self, module_key: str) -> None:
        """Start a config entry reauth flow once per module when credentials expire."""
        if module_key in self._reauth_started:
            return
        if self._entry is None:
            # e.g. the phone app rejects the first AMI login before
            # async_start() ran: start the flow once the entry is known
            # (v2.76.0-beta.7)
            self._reauth_pending.add(module_key)
            return
        self._reauth_started.add(module_key)
        self._entry.async_start_reauth(self.hass, context={"module": module_key})

    def describe(self, module: MessengerModule) -> dict[str, Any]:
        """Describe a module for the card."""
        return {
            **module.as_dict(),
            "send_once_text": self.once_texts is not None,
            "send_typing": self.send_typing,
            **self._account_marks(module),
        }

    def chat_reference(self, module: str, chat_id: str) -> str:
        """Name a chat in links without its number, address or account."""
        return self._cipher.fingerprint(f"{module}:chat:{chat_id}")

    def action_account(self, module: MessengerModule) -> str:
        """Bind approvals to the same local account marks used by the card."""
        return ".".join(self._account_marks(module).get("account", []))

    def wallpaper_accounts(self, module: MessengerModule) -> tuple[str, ...]:
        """Return the preferred wallpaper account and any earlier partial identity."""
        marks = self._account_marks(module).get("account", [])
        if module.key == "whatsapp" and len(marks) > 1 and marks[0]:
            primary = f"{marks[0]}."
            return (primary, f".{marks[1]}") if marks[1] else (primary,)
        return (".".join(marks),)

    def _account_marks(self, module: MessengerModule) -> dict[str, list[str]]:
        """Let the card notice another account without telling it the IDs."""
        marks = [
            self._cipher.fingerprint(f"{module.key}:{identity}") if identity else ""
            for identity in module.account_ids
        ]
        return {"account": marks} if any(marks) else {}

    @callback
    def emit(self, event: dict[str, Any]) -> None:
        """Forward a module event to subscribed cards and archive if enabled."""
        if self._stopping:
            return
        if event.get("type") == "status":
            event = {
                **event, "send_typing": self.send_typing,
                "send_once_text": self.once_texts is not None,
            }
            mod = self.modules.get(str(event.get("key") or ""))
            if mod is not None:
                event.update(self._account_marks(mod))
            status = event.get("status")
            if mod is not None:
                if status == STATUS_CONNECTED:
                    mod.log_available()
                elif status in (STATUS_ERROR, STATUS_UNAUTHORIZED):
                    mod.log_unavailable(str(event.get("error") or status))
            if status == STATUS_CONNECTED:
                self._reauth_started.discard(str(event.get("key") or ""))
                self._reauth_pending.discard(str(event.get("key") or ""))
            elif status == STATUS_UNAUTHORIZED and event.get("error") in (
                "session_expired",
                "token_invalid",
                "invalid_api_key",
                "not_registered",
                "choose_account",
            ):
                self.trigger_reauth(str(event.get("key") or ""))
            if status != STATUS_CONNECTED:
                self._clear_activity(event["key"])
                for module, call_id in [
                    key for key in self._calls if key[0] == event["key"]
                ]:
                    self.end_call(module, call_id)
        if event.get("type") in ("message", "sent") and isinstance(
            event.get("message"), dict
        ):
            msg = event["message"]
            if "module" not in msg and event.get("module"):
                msg = {**msg, "module": event["module"]}
            chat = event.get("chat")
            if "chat_id" not in msg and isinstance(chat, dict) and "id" in chat:
                msg = {**msg, "chat_id": chat["id"]}
            if self._needs_contact_download(msg):
                self.hass.async_create_background_task(
                    self._async_emit_contact(event, msg), name="chatassistant_vcard"
                )
                return
            event = self._message_event(event, msg)
        elif event.get("type") == "read" and not event.get("outbox"):
            self.read_markers.clear(str(event.get("module")), str(event.get("chat_id")))
        self.stats.observe(event)
        async_dispatcher_send(self.hass, SIGNAL_MESSENGER_EVENT, event)
        self._maybe_emit_group_changed(event)

    @callback
    def _maybe_emit_group_changed(self, event: dict[str, Any]) -> None:
        if event.get("type") != "message":
            return
        msg = event.get("message")
        if not isinstance(msg, dict):
            return
        group_event = msg.get("group_event")
        if not isinstance(group_event, dict):
            return
        chat = event.get("chat")
        chat_id = str(
            msg.get("chat_id")
            or (chat.get("id") if isinstance(chat, dict) else "")
            or ""
        )
        if not chat_id:
            return
        async_dispatcher_send(
            self.hass,
            SIGNAL_MESSENGER_EVENT,
            {
                "type": "group_changed",
                "module": msg.get("module") or event.get("module"),
                "chat_id": chat_id,
                "group_event": group_event,
            },
        )

    @callback
    def _message_event(
        self, event: dict[str, Any], msg: dict[str, Any]
    ) -> dict[str, Any]:
        # Observe confirmations even with both archive and bridge off.
        msg = self.visible_message(msg, remember=True, live=event["type"] == "message")
        event = {**event, "message": msg}
        if msg.get("deleted") and isinstance(chat := event.get("chat"), dict):
            event["chat"] = {**chat, "last_text": "", "last_deleted": True}
        elif (
            isinstance(chat := event.get("chat"), dict)
            and self.once_texts is not None
            and (
                msg.get("once_text")
                or self.once_texts.protected(
                    str(msg.get("module")), str(msg.get("chat_id")),
                    chat.get("last_message_id"), chat.get("last_text"),
                )
            )
        ):
            event["chat"] = {**chat, "last_text": home_text(self.hass, "once_text_label")}
        if self.archive.enabled and not msg.get("once_text"):
            self.hass.async_create_background_task(
                self.archive.async_record(msg), name="chatassistant_archive_msg"
            )
        return event

    def _needs_contact_download(self, message: dict[str, Any]) -> bool:
        if (
            message.get("contact")
            or message.get("deleted")
            or message.get("id") is None
        ):
            return False
        module = message.get("module")
        if module not in self.modules or not message.get("chat_id"):
            return False
        file = message.get("file") or {}
        mime = str(file.get("mime") or "").split(";", 1)[0].strip().lower()
        name = str(file.get("name") or "").lower()
        size = file.get("size")
        return (
            (mime in ("text/vcard", "text/x-vcard") or name.endswith(".vcf"))
            and (not isinstance(size, int) or size <= VCARD_MAX_BYTES)
        )

    async def _async_read_contact(self, message: dict[str, Any]) -> None:
        try:
            async with asyncio.timeout(10), self._contact_downloads:
                data, _ = await self.async_get_media(
                    message["module"], str(message["chat_id"]), str(message["id"])
                )
            if len(data) <= VCARD_MAX_BYTES:
                text = data.decode("utf-8-sig", errors="replace")
                contact = contact_from_vcards([text])
                if contact is not None:
                    message["contact"] = contact
        except Exception as err:  # noqa: BLE001 - malformed or unavailable attachments
            _LOGGER.debug("vCard attachment unavailable (%s)", type(err).__name__)

    async def async_attach_contacts(self, messages: list[dict[str, Any]]) -> None:
        """Normalize vCard attachments in pages returned by a messenger."""
        pending = [
            self._async_read_contact(m)
            for m in messages
            if self._needs_contact_download(m)
        ]
        if pending:
            await asyncio.gather(*pending)

    async def _async_emit_contact(
        self, event: dict[str, Any], message: dict[str, Any]
    ) -> None:
        module = self.modules.get(message["module"])
        message = dict(message)
        await self._async_read_contact(message)
        if self.modules.get(message["module"]) is not module:
            return
        event = self._message_event(event, message)
        self.stats.observe(event)
        async_dispatcher_send(self.hass, SIGNAL_MESSENGER_EVENT, event)
        self._maybe_emit_group_changed(event)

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
    def emit_call(
        self,
        module: MessengerModule,
        call_id: str,
        chat_id: str,
        name: str,
        *,
        video: bool = False,
        group: bool = False,
        can_reject: bool = False,
    ) -> None:
        """Announce a ringing call that has to be answered in the messenger app."""
        key = (module.key, call_id)
        if (
            self._stopping
            or not call_id
            or key in self._calls
            or key in self._ended_calls
        ):
            return
        call = {
            "module": module.key,
            "id": call_id,
            "chat_id": chat_id,
            "name": name,
            "video": video,
            "group": group,
            "can_reject": can_reject,
        }
        # The end of a call can get lost with the connection.
        timer = self.hass.loop.call_later(
            CALL_RING_SECONDS, self.end_call, module.key, call_id
        )
        self._calls[key] = (call, timer)
        self._publish_call(call, "ringing")

    @callback
    def end_call(self, module: str, call_id: str) -> None:
        """Stop announcing a call, no matter how it ended."""
        key = (module, call_id)
        # Gateways repeat the offer, also shortly after the end.
        self._ended_calls[key] = None
        self._ended_calls.move_to_end(key)
        while len(self._ended_calls) > ENDED_CALLS:
            self._ended_calls.popitem(last=False)
        if (active := self._calls.pop(key, None)) is None:
            return
        call, timer = active
        timer.cancel()
        self._publish_call(call, "ended")

    @callback
    def _publish_call(self, call: dict[str, Any], state: str) -> None:
        self.emit({"type": "call", "state": state, **call})
        self.hass.bus.async_fire(
            EVENT_MESSENGER_CALL,
            {
                key: call[key]
                for key in ("module", "chat_id", "name", "video", "group")
            }
            | {"state": state},
        )

    @property
    def calls(self) -> list[dict[str, Any]]:
        """Return the calls ringing right now."""
        return [call for call, _ in self._calls.values()]

    @callback
    def emit_reactions(
        self, module: str, chat_id: str, message_id: int | str,
        state: ReactionState | None = None,
    ) -> None:
        """Update subscribed cards without treating a reaction as a new message."""
        if self.is_deleted(module, chat_id, message_id):
            return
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
    def emit_poll_update(
        self,
        module: str,
        chat_id: str,
        message_id: int | str,
        poll: dict[str, Any],
    ) -> None:
        """Publish updated poll results to subscribed cards and the archive."""
        if self.is_deleted(module, chat_id, message_id):
            return
        if self.archive.enabled:
            self.hass.async_create_background_task(
                self.archive.async_update_poll(module, chat_id, str(message_id), poll),
                f"chatassistant_archive_poll_{module}_{message_id}",
            )
        self.emit(
            {
                "type": "poll_update",
                "module": module,
                "chat_id": chat_id,
                "message_id": message_id,
                "poll": poll,
            }
        )

    @callback
    def emit_edit(
        self, module: str, chat_id: str, message_id: int | str,
        text: str, edited_at: str | None, *, edit_updated_at: str | None = None,
        **fields: Any,
    ) -> None:
        """Send an edit to subscribed cards and update an archived original."""
        if self.is_deleted(module, chat_id, message_id) or (
            self.once_texts is not None
            and self.once_texts.protected(module, chat_id, message_id)
        ):
            return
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

    @callback
    def is_deleted(self, module: str, chat_id: str, message_id: int | str) -> bool:
        """Check a revocation, including account-wide Telegram message IDs."""
        mid, target = deletion_ids(module, message_id)
        return (
            (module, chat_id, mid) in self._deleted
            or (module, chat_id, target) in self._deleted
        ) or (
            module == "telegram" and not telegram_channel(chat_id)
            and (module, "", mid) in self._deleted
        )

    @callback
    def visible_message(
        self, message: dict[str, Any], *, remember: bool = False, live: bool = False
    ) -> dict[str, Any]:
        """Sanitize messages and quoted previews during concurrent gateway reads."""
        module, chat = message.get("module"), message.get("chat_id")
        if not module or chat is None:
            return message
        chat_id = str(chat)
        mid = message.get("id")
        revoked = mid is not None and self.is_deleted(module, chat_id, mid)
        if mid is not None and remember:
            key = module, chat_id, deletion_id(module, mid)
            if revoked and key not in self._recent:
                self.emit_deleted(module, chat_id, mid, message)
            self._remember_message(key, message)
        if message.get("deleted") or revoked:
            return deleted_message(message)
        if self.once_texts is not None and self.once_texts.is_once_text(
            message, live=live
        ):
            return self.once_texts.masked(message)
        reply = message.get("reply")
        if reply and reply.get("id") is not None and self.is_deleted(
            module, chat_id, reply["id"]
        ):
            return {**message, "reply": {**reply, "text": "", "deleted": True}}
        if (
            reply and self.once_texts is not None
            and self.once_texts.protected(
                module, chat_id, reply.get("id"), reply.get("text")
            )
        ):
            return {**message, "reply": {**reply, "text": ""}}
        return message

    @callback
    def _remember_message(
        self, key: tuple[str, str, str], message: dict[str, Any]
    ) -> None:
        recent = self._recent.get(key)
        has_live_cursor = message.get("cursor") is not None and not message.get("archived")
        if recent is None or has_live_cursor:
            self._recent[key] = deleted_message(message)
        self._recent.move_to_end(key)
        if len(self._recent) > RECENT_MESSAGES:
            self._recent.popitem(last=False)

    @callback
    def emit_deleted(
        self, module: str, chat_id: str | None, message_id: int | str,
        message: dict[str, Any] | None = None,
    ) -> None:
        """Hide a revoked message immediately and persist the deletion."""
        cid = chat_id or ""
        key = module, cid, deletion_id(module, message_id)
        newly_deleted = key not in self._deleted
        if not newly_deleted and (message is None or key in self._recent):
            return
        self._deleted.add(key)
        if message is not None:
            snapshots = [deleted_message(message)]
            self._remember_message(key, message)
        elif module == "whatsapp" and key[2].startswith("_"):
            snapshots = [
                msg for (mod, chat, mid), msg in self._recent.items()
                if mod == module and chat == cid and key[2] in deletion_ids(mod, mid)
            ]
        elif cid:
            snapshots = [self._recent[key]] if key in self._recent else []
        else:
            snapshots = [
                msg for (mod, chat, mid), msg in self._recent.items()
                if mod == module and mid == key[2] and not telegram_channel(chat)
            ]
        self.hass.async_create_background_task(
            self.archive.async_delete(module, cid, str(message_id), snapshots),
            name="chatassistant_archive_delete",
        )
        if newly_deleted:
            self.emit({
                "type": "deleted", "module": module, "chat_id": chat_id,
                "message_id": message_id,
            })

    async def async_get_media(
        self, module: str, chat_id: str, message_id: str
    ) -> tuple[bytes, str]:
        """Serve media only while the message is still available."""
        if self.is_deleted(module, chat_id, message_id):
            raise MessengerError
        result = await self.get(module).async_get_media(chat_id, message_id)
        if self.is_deleted(module, chat_id, message_id):
            raise MessengerError
        return result

    async def async_recheck_archive(self, messages: list[dict[str, Any]]) -> None:
        """Pick up deletions for archive rows when a gateway update was missed."""
        candidates: dict[tuple[str, str], list[dict[str, Any]]] = {}
        for item in messages:
            module, chat_id, mid = item["module"], item["chat_id"], item["id"]
            adapter = self.modules.get(module)
            if (
                adapter and adapter.status == STATUS_CONNECTED
                and not chat_id.startswith("import_") and not item.get("deleted")
                and not self.is_deleted(module, chat_id, mid)
            ):
                candidates.setdefault((module, chat_id), []).append(item)

        async def check(module: str, chat_id: str, items: list[dict[str, Any]]) -> None:
            try:
                missing = await self.modules[module].async_missing_messages(
                    chat_id, [str(item["id"]) for item in items]
                )
            except Exception as err:  # noqa: BLE001 - gateway and MTProto errors vary
                _LOGGER.debug(
                    "Archive check failed for %s (%s)", module, type(err).__name__
                )
                return
            for item in items:
                if str(item["id"]) in missing:
                    self.emit_deleted(module, chat_id, item["id"], item)

        try:
            async with asyncio.timeout(12):
                groups = list(candidates.items())
                for offset in range(0, len(groups), 4):
                    await asyncio.gather(*(
                        check(*key, items) for key, items in groups[offset:offset + 4]
                    ))
        except TimeoutError:
            _LOGGER.debug("Messenger archive check timed out")

    async def async_deleted_history(
        self, module: str, chat_id: str, limit: int, before: str | int | None,
        messages: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Fill gaps left by gateways which omit deleted messages from history."""
        if not self._deleted:
            return []
        cutoff = None
        if before is not None:
            stamps = [
                message_timestamp(m.get("ts"))
                for (mod, cid, _), m in self._recent.items()
                if mod == module and cid == chat_id
                and str(m.get("cursor")) == str(before)
            ]
            if not stamps:
                # Opaque or jump cursors cannot bound a deleted-only archive query.
                return []
            cutoff = int(min(stamps)) + 1
        rows = await self.archive.async_get_messages(
            module, chat_id, limit, cutoff, deleted_only=True,
        )
        seen = {deletion_id(module, m["id"]) for m in messages}
        oldest = (
            int(message_timestamp(messages[0].get("ts"))) if len(messages) >= limit else 0
        )
        return [
            m for m in rows if deletion_id(module, m["id"]) not in seen
            and message_timestamp(m.get("ts")) >= oldest
        ]

    def get(self, key: str) -> MessengerModule:
        """Return an enabled module or raise."""
        module = self.modules.get(key)
        if module is None:
            raise MessengerError(f"Messenger {key} is not enabled")
        return module

    async def async_load_deletions(self) -> None:
        """Restore persisted marks before reading any messenger caches."""
        async with self._deletions_lock:
            if not self._deletions_loaded:
                self._deleted.update(await self.archive.async_deletions())
                self._deletions_loaded = True

    async def async_start(
        self,
        options: dict[str, Any],
        *,
        entry: ConfigEntry | None = None,
    ) -> None:
        """Create and start every enabled module."""
        self._reauth_started.clear()
        if entry is not None:
            self._entry = entry
        if self._entry is not None and self._reauth_pending:
            pending, self._reauth_pending = self._reauth_pending, set()
            for module_key in sorted(pending):
                self.trigger_reauth(module_key)
        await self.async_load_deletions()
        try:
            await self._cipher.async_load()
        except (HomeAssistantError, OSError) as err:
            # Without the key there are no account marks or automation grants.
            _LOGGER.warning("Could not read the local key: %s", type(err).__name__)
        if self._start_tasks or self.modules:
            await self.async_stop()
        self._stopping = False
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
                options.get(CONF_SIGNAL_LINK_KNOWN),
            )

        if options.get(CONF_MSG_MATRIX_ENABLED):
            from .matrix import MatrixModule, async_load_session as load_matrix

            matrix_session = await load_matrix(self.hass)
            if matrix_session:
                self.modules["matrix"] = MatrixModule(self.hass, self, matrix_session)

        if options.get(CONF_MSG_FACEBOOK_ENABLED):
            from .facebook import FacebookModule, async_load_session as load_facebook

            self.modules["facebook"] = FacebookModule(
                self.hass, self, await load_facebook(self.hass)
            )

        if options.get(CONF_MSG_PLAYSTATION_ENABLED):
            from .playstation import PlayStationModule, async_load_session as load_psn

            self.modules["playstation"] = PlayStationModule(
                self.hass, self, await load_psn(self.hass)
            )

        if options.get(CONF_MSG_DISCORD_ENABLED):
            from .discord import DiscordModule, async_load_session as load_discord

            discord_session = await load_discord(self.hass)
            if discord_session:
                self.modules["discord"] = DiscordModule(self.hass, self, discord_session)

        await self.child_unread.async_start()
        for module in self.modules.values():
            # Connect in the background so a slow messenger never blocks setup
            if entry is not None:
                task = entry.async_create_background_task(
                    self.hass,
                    self._async_start_module(module),
                    name=f"chatassistant_messenger_{module.key}",
                )
            else:
                task = self.hass.async_create_background_task(
                    self._async_start_module(module),
                    name=f"chatassistant_messenger_{module.key}",
                )
            self._start_tasks.add(task)
            task.add_done_callback(self._start_tasks.discard)
        self.unread.start()
        self.push.start(options)

    async def _async_start_module(self, module: MessengerModule) -> None:
        try:
            await module.async_start()
        except asyncio.CancelledError:
            return
        except Exception as err:  # noqa: BLE001 - shown in the card, logged once via availability
            module.status = STATUS_ERROR
            module.error = str(err) or type(err).__name__
            _LOGGER.debug("Messenger %s could not start: %s", module.key, err)
        if not self._stopping:
            self.emit({"type": "status", **module.as_dict()})

    async def async_stop(self) -> None:
        """Cancel pending startup tasks and stop all modules."""
        # First, while cards still listen: nobody else will report the end
        calls = list(self._calls.values())
        self._calls.clear()
        for call, timer in calls:
            timer.cancel()
            self._publish_call(call, "ended")
        self._stopping = True
        self.send_typing = False
        tasks = [t for t in (*self._start_tasks, *self.action_tasks) if not t.done()]
        for task in tasks:
            task.cancel()
        if unread_task := self.unread.stop():
            tasks.append(unread_task)
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        self._start_tasks.clear()
        await self.child_unread.async_stop()
        await self.push.async_stop()
        for module in list(self.modules.values()):
            try:
                await module.async_stop()
            except Exception:
                _LOGGER.exception("Messenger %s did not stop cleanly", module.key)
        self.modules.clear()
        self._child_sends.clear()
        self._clear_activity()
        self._last_typing.clear()

    @callback
    def replace_module(self, old: MessengerModule, new: MessengerModule) -> None:
        """Swap a running module for a fresh one of the same messenger.

        Signal asks for this when the gateway uses another account: one
        instance keeps to one account. The swap runs in its own task, so a
        task of the old module can ask without waiting for itself. Nothing is
        swapped while the hub stops or restarts, or once *old* is no longer
        the active module.
        """
        if self._stopping or self.modules.get(old.key) is not old:
            return
        task = self.hass.async_create_background_task(
            self._async_replace_module(old, new),
            name=f"chatassistant_messenger_{old.key}",
        )
        self._start_tasks.add(task)
        task.add_done_callback(self._start_tasks.discard)

    async def _async_replace_module(
        self, old: MessengerModule, new: MessengerModule
    ) -> None:
        try:
            await old.async_stop()
        except Exception:
            _LOGGER.exception("Messenger %s did not stop cleanly", old.key)
        if self._stopping or self.modules.get(old.key) is not old:
            return
        self.modules[old.key] = new
        await self._async_start_module(new)
