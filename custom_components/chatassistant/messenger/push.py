"""Report new messenger messages on the phone and send the answer back.

Every messenger runs through an account of the household, so only phones of
administrators take part. The push goes straight to the registered phone:
neither the text nor the address of a chat reaches the event bus or the log.
"""

from __future__ import annotations

import asyncio
from collections import OrderedDict
from collections.abc import Callable, Coroutine
from dataclasses import dataclass, field
import logging
from time import monotonic, time
from typing import TYPE_CHECKING, Any
from urllib.parse import urlencode
from uuid import uuid4

from homeassistant.auth.models import User
from homeassistant.core import Event, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from ..archive import message_timestamp
from ..const import (
    CARD_DASHBOARD_PATH,
    CONF_ANONYMIZE_NOTIFICATIONS,
    CONF_MESSENGER_PUSH_GROUPS,
    CONF_MESSENGER_PUSH_MODULES,
    CONF_MESSENGER_PUSH_TARGETS,
    DEFAULT_MESSENGER_PUSH_MODULES,
    DOMAIN,
    MESSENGER_PUSH_MODULES,
    PUSH_ICONS_URL_BASE,
    PUSH_ICONS_VERSION,
    SIGNAL_MESSENGER_EVENT,
)
from ..dashboard_setup import async_card_path
from ..mute_store import MUTE_KIND_CHATS
from ..notify_channels import xplora_phone_registrations
from ..push import ACTION_EVENT, silent_push
from ..runtime_data import get_runtime_data
from ..texts import home_text
from .base import STATUS_CONNECTED, MessengerModule, deletion_id, deletion_ids

if TYPE_CHECKING:
    from . import MessengerHub

_LOGGER = logging.getLogger(__name__)

ACTION = "CA_MSG_REPLY_"
# A gateway repeats what it missed after an outage: no flood of old messages
MAX_AGE = 300
# A chat that is open on a screen is read before this: no push at all
DELAY = 1.5
# A burst of messages in one chat becomes one push
PAUSE = 5.0
SHOWN = 3
MAX_CHATS = 100
MAX_LINE = 300
MAX_REPLY = 4096
MAX_REPLIES = 512
REPLY_TTL = 24 * 60 * 60
MUTES_TTL = 600
SEND_TIMEOUT = 30

type ChatKey = tuple[str, str]


@dataclass(slots=True)
class _Pending:
    """The unread messages of a chat that a push shows."""

    name: str
    kind: str
    lines: list[tuple[str, str]] = field(default_factory=list)
    webhooks: set[str] = field(default_factory=set)
    sent_at: float = float("-inf")
    sending: bool = False
    timer: asyncio.TimerHandle | None = None


@dataclass(frozen=True, slots=True)
class _Reply:
    """What the reply button of one push on one phone stands for."""

    user_id: str
    module: MessengerModule
    chat_id: str
    expires: float


class MessengerPush:
    """Push new messages to the chosen phones and send their answers."""

    def __init__(self, hub: MessengerHub) -> None:
        """Nothing is sent until phones are chosen."""
        self._hub = hub
        self._hass = hub.hass
        self._targets: list[str] = []
        self._modules: frozenset[str] = frozenset()
        self._groups = False
        self._pending: OrderedDict[ChatKey, _Pending] = OrderedDict()
        self._replies: OrderedDict[str, _Reply] = OrderedDict()
        self._muted: dict[str, tuple[float, frozenset[str]]] = {}
        self._tasks: set[asyncio.Task[None]] = set()
        self._listeners: list[Callable[[], None]] = []

    @callback
    def start(self, options: dict[str, Any]) -> None:
        """Apply the options and listen while at least one phone is chosen."""
        self._targets = list(options.get(CONF_MESSENGER_PUSH_TARGETS) or [])
        self._modules = frozenset(
            options.get(CONF_MESSENGER_PUSH_MODULES, DEFAULT_MESSENGER_PUSH_MODULES)
        )
        self._groups = bool(options.get(CONF_MESSENGER_PUSH_GROUPS, False))
        if not self._targets or self._listeners:
            return
        self._listeners = [
            async_dispatcher_connect(self._hass, SIGNAL_MESSENGER_EVENT, self._event),
            self._hass.bus.async_listen(ACTION_EVENT, self._async_reply),
        ]

    async def async_stop(self) -> None:
        """Forget everything that belongs to the running accounts."""
        for remove in self._listeners:
            remove()
        self._listeners.clear()
        for pending in self._pending.values():
            if pending.timer:
                pending.timer.cancel()
        self._pending.clear()
        self._replies.clear()
        self._muted.clear()
        tasks = list(self._tasks)
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    # ------------------------------------------------------------- messages
    @callback
    def _event(self, event: dict[str, Any]) -> None:
        kind = event.get("type")
        if kind in ("message", "sent"):
            self._message(event)
        elif kind == "read" and not event.get("outbox"):
            self._close((str(event.get("module")), str(event.get("chat_id"))))
        elif kind == "deleted":
            self._deleted(event)

    @callback
    def _message(self, event: dict[str, Any]) -> None:
        msg = event.get("message")
        if not isinstance(msg, dict) or msg.get("id") is None:
            return
        module = str(msg.get("module") or event.get("module") or "")
        key = module, str(msg.get("chat_id") or "")
        if msg.get("out"):
            # Answered on another device: the push has done its job
            self._close(key)
            return
        if (
            event.get("type") != "message"
            or module not in self._modules
            or not key[1]
            or key[1].startswith("import_")
            or msg.get("deleted")
            or msg.get("group_event")
        ):
            return
        sent = message_timestamp(msg.get("ts"))
        if sent and time() - sent > MAX_AGE:
            return
        chat = event.get("chat")
        if not isinstance(chat, dict):
            chat = {}
        if "muted" in chat:
            muted_now = bool(chat.get("muted"))
            if (cached := self._muted.get(module)) is not None:
                ids = cached[1] | {key[1]} if muted_now else cached[1] - {key[1]}
                self._muted[module] = (cached[0], ids)
            if muted_now:
                self._close(key)
                return
        chat_kind = str(chat.get("kind") or "user")
        personal = chat_kind in ("user", "bot")
        if not personal and not self._groups and not msg.get("mentioned_me"):
            return
        mid = deletion_id(module, msg["id"])
        pending = self._pending.get(key)
        if pending is None:
            pending = self._pending[key] = _Pending("", chat_kind)
        elif any(line[0] == mid for line in pending.lines):
            return
        self._pending.move_to_end(key)
        name = str(chat.get("name") or "") or pending.name
        sender = str(msg.get("sender") or "")
        pending.name = name or sender
        text = "" if msg.get("view_once") else str(msg.get("text") or "").strip()
        if not text:
            text = self._label(msg)
        if len(text) > MAX_LINE:
            text = f"{text[: MAX_LINE - 1]}…"
        if not personal and sender:
            text = f"{sender}: {text}"
        pending.lines = [*pending.lines, (mid, text)][-SHOWN:]
        if len(self._pending) > MAX_CHATS:
            _, oldest = self._pending.popitem(last=False)
            if oldest.timer:
                oldest.timer.cancel()
        self._schedule(key, pending)

    def _label(self, msg: dict[str, Any]) -> str:
        kind = str(msg.get("media") or "")
        if msg.get("view_once") or kind not in ("photo", "video", "voice", "document"):
            kind = "other"
        return home_text(self._hass, f"messenger_push_{kind}")

    @callback
    def _deleted(self, event: dict[str, Any]) -> None:
        """Take back what the sender took back."""
        module = str(event.get("module"))
        mid = deletion_id(module, str(event.get("message_id")))
        for key, pending in list(self._pending.items()):
            if key[0] != module or event.get("chat_id") not in (None, "", key[1]):
                continue
            if any(mid in deletion_ids(module, line[0]) for line in pending.lines):
                # The whole push goes: its other texts are still in the chat
                self._close(key)

    @callback
    def _schedule(self, key: ChatKey, pending: _Pending) -> None:
        if pending.timer or pending.sending:
            return
        delay = max(DELAY, pending.sent_at + PAUSE - monotonic())
        pending.timer = self._hass.loop.call_later(delay, self._flush, key, pending)

    @callback
    def _flush(self, key: ChatKey, pending: _Pending) -> None:
        if pending.sending:
            return
        pending.timer = None
        pending.sending = True
        pending.sent_at = monotonic()
        self._run(self._async_push(key, pending))

    @callback
    def _run(self, job: Coroutine[Any, Any, None]) -> None:
        task = self._hass.async_create_background_task(
            job, "chatassistant_message_push"
        )
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    @callback
    def _close(self, key: ChatKey) -> None:
        """Remove the push of a chat that was read or answered."""
        if (pending := self._pending.pop(key, None)) is None:
            return
        if pending.timer:
            pending.timer.cancel()
            pending.timer = None
        if pending.webhooks:
            self._run(self._async_clear(key, set(pending.webhooks)))

    async def _async_clear(self, key: ChatKey, webhooks: set[str]) -> None:
        for webhook in webhooks:
            await self._async_send(
                webhook, "clear_notification", None, {"tag": self._tag(key)}
            )

    def _reference(self, key: ChatKey) -> str:
        """Name a chat in links and tags without its number or address."""
        return self._hub.chat_reference(*key)

    def _tag(self, key: ChatKey) -> str:
        return f"chatassistant_msg_{self._reference(key)}"

    def _anonymize_enabled(self, manager: Any) -> bool:
        """Read anonymize flag from runtime manager or pending reloaded options."""
        if manager.anonymize_notifications:
            return True
        return any(
            bool({**entry.data, **entry.options}.get(CONF_ANONYMIZE_NOTIFICATIONS))
            for entry in self._hass.config_entries.async_entries(DOMAIN)
        )

    # ----------------------------------------------------------------- send
    async def _async_push(self, key: ChatKey, pending: _Pending) -> None:
        lines_snap: list[tuple[str, str]] | None = None
        try:
            module = self._hub.modules.get(key[0])
            data = get_runtime_data(self._hass)
            if (
                module is None
                or data is None
                or await self._async_is_muted(module, key[1])
            ):
                return
            manager = data.session_manager
            path = await async_card_path(self._hass) or CARD_DASHBOARD_PATH
            query = {"ca_tab": f"chat:{key[0]}", "ca_chat": self._reference(key)}
            # Tapping a later push of the same chat has to open it once more
            query["ca_at"] = str(int(time()))
            link = f"{path}?{urlencode(query)}"
            phones = xplora_phone_registrations(self._hass, self._targets)
            recipients: list[tuple[str, User]] = []
            for webhook, registration in phones.items():
                user = await self._async_admin(registration.data.get("user_id"))
                if (
                    user is None
                    or manager.user_mutes.is_muted(
                        user.id, MUTE_KIND_CHATS, f"{key[0]}:{key[1]}"
                    )
                    or (
                        data.archived_chats is not None
                        and data.archived_chats.is_archived(user.id, *key)
                    )
                ):
                    continue
                recipients.append((webhook, user))
            if not recipients or self._pending.get(key) is not pending:
                return
            # Freeze lines/name across all phones in this flush so phones stay consistent
            lines_snap = list(pending.lines)
            name_snap = pending.name
            kind_snap = pending.kind
            for webhook, user in recipients:
                fresh_user = await self._async_admin(user.id)
                if (
                    fresh_user is None
                    or self._pending.get(key) is not pending
                    or manager.user_mutes.is_muted(
                        fresh_user.id, MUTE_KIND_CHATS, f"{key[0]}:{key[1]}"
                    )
                    or (
                        data.archived_chats is not None
                        and data.archived_chats.is_archived(fresh_user.id, *key)
                    )
                ):
                    continue
                user = fresh_user
                hidden = self._anonymize_enabled(manager)
                if hidden:
                    title = home_text(self._hass, "messenger_push_private")
                    message = home_text(self._hass, "push_tap")
                else:
                    title = f"{name_snap or module.name} · {module.name}"
                    # The quotes also keep words like "clear_notification" from being
                    # read as a command by the Companion App.
                    message = "\n".join(f"„{text}“" for _, text in lines_snap)
                payload: dict[str, Any] = {
                    "tag": self._tag(key),
                    "group": "chatassistant_messages",
                    "url": link,
                    "clickAction": link,
                    "channel": home_text(self._hass, "messenger_push_channel"),
                    "ttl": 0,
                    "priority": "high",
                }
                if not hidden and module.key in MESSENGER_PUSH_MODULES:
                    payload["icon_url"] = (
                        f"{PUSH_ICONS_URL_BASE}/{PUSH_ICONS_VERSION}/{module.key}.png"
                    )
                if manager.quiet.all_quiet(
                    {
                        station.station_id
                        for station in manager._stations.values()
                        if not station.is_remote and station.user_id == user.id
                    }
                ):
                    payload.update(silent_push(self._hass))
                action = None
                # Without a name nobody can tell who would get the answer
                if not hidden and kind_snap != "channel":
                    action = f"{ACTION}{uuid4().hex}"
                    self._replies[action] = _Reply(
                        user.id, module, key[1], monotonic() + REPLY_TTL
                    )
                    if len(self._replies) > MAX_REPLIES:
                        self._replies.popitem(last=False)
                    payload["actions"] = [
                        {
                            "action": action,
                            "title": home_text(self._hass, "push_reply"),
                            "behavior": "textInput",
                            "textInputButtonTitle": home_text(self._hass, "push_send"),
                            "textInputPlaceholder": home_text(
                                self._hass, "push_message_to", name=name_snap
                            ),
                        }
                    ]
                pending.webhooks.add(webhook)
                if (
                    not await self._async_send(webhook, message, title, payload)
                    and action
                ):
                    self._replies.pop(action, None)
                if self._pending.get(key) is not pending:
                    # Read while the push was on its way
                    await self._async_clear(key, {webhook})
                    return
        finally:
            pending.sending = False
            pending.sent_at = monotonic()
            if (
                lines_snap is not None
                and self._pending.get(key) is pending
                and pending.lines != lines_snap
            ):
                self._schedule(key, pending)

    async def _async_admin(self, user_id: str | None) -> User | None:
        user = await self._hass.auth.async_get_user(user_id) if user_id else None
        return user if user and user.is_active and user.is_admin else None

    async def _async_is_muted(self, module: MessengerModule, chat_id: str) -> bool:
        """Respect chats that are muted in the messenger itself."""
        loaded = self._muted.get(module.key)
        if loaded is None or monotonic() - loaded[0] > MUTES_TTL:
            try:
                async with asyncio.timeout(SEND_TIMEOUT):
                    chats = await module.async_list_chats(80)
            except Exception as err:  # noqa: BLE001 - gateway errors vary
                _LOGGER.debug(
                    "Muted chats of %s unavailable (%s)", module.key, type(err).__name__
                )
                return loaded is not None and chat_id in loaded[1]
            loaded = (
                monotonic(),
                frozenset(str(chat["id"]) for chat in chats if chat.get("muted")),
            )
            self._muted[module.key] = loaded
        return chat_id in loaded[1]

    async def _async_send(
        self, webhook: str, message: str, title: str | None, data: dict[str, Any]
    ) -> bool:
        """Send to one registered phone, keeping the content off the bus."""
        notifier = self._hass.data.get("mobile_app", {}).get("notify")
        if notifier is None:
            return False
        extra = {"title": title} if title else {}
        try:
            async with asyncio.timeout(SEND_TIMEOUT):
                await notifier.async_send_message(
                    message, target=[webhook], data=data, **extra
                )
        except Exception as err:  # noqa: BLE001 - providers may echo the message
            _LOGGER.warning("Message push failed (%s)", type(err).__name__)
            return False
        return True

    # --------------------------------------------------------------- answers
    async def _async_reply(self, event: Event) -> None:
        """Send the text from the push, once and only for the phone's own user."""
        action = event.data.get("action")
        if not isinstance(action, str) or not action.startswith(ACTION):
            return
        user = await self._async_admin(event.context.user_id)
        if user is None:
            return
        reply = self._replies.get(action)
        if reply is not None and reply.user_id != user.id:
            return
        text = str(event.data.get("reply_text") or "").strip()
        if not text:
            return
        self._replies.pop(action, None)
        if (
            reply is None
            or monotonic() >= reply.expires
            or len(text) > MAX_REPLY
            or self._hub.modules.get(reply.module.key) is not reply.module
            or reply.module.status != STATUS_CONNECTED
        ):
            await self._async_failed(user)
            return
        module, chat_id = reply.module, reply.chat_id
        try:
            async with asyncio.timeout(SEND_TIMEOUT):
                sent = await module.async_send_text(chat_id, text, None)
        except Exception as err:  # noqa: BLE001 - provider errors can include the reply
            _LOGGER.warning(
                "Reply through %s failed (%s)", module.key, type(err).__name__
            )
            await self._async_failed(user)
            return
        if sent.get("id") is not None:
            self._hub.emit({"type": "sent", "module": module.key, "message": sent})
        self._close((module.key, chat_id))
        from ..read_aloud import async_mark_read

        try:
            await async_mark_read(self._hass, module, chat_id)
        except Exception as err:  # noqa: BLE001 - the answer itself has arrived
            _LOGGER.debug("Could not mark a chat as read (%s)", type(err).__name__)

    async def _async_failed(self, user: User) -> None:
        """Never lose an answer silently, also after a restart."""
        path = await async_card_path(self._hass) or CARD_DASHBOARD_PATH
        for webhook, phone in xplora_phone_registrations(
            self._hass, self._targets
        ).items():
            if phone.data.get("user_id") == user.id:
                await self._async_send(
                    webhook,
                    home_text(self._hass, "messenger_push_failed"),
                    home_text(self._hass, "messenger_push_failed_title"),
                    {"url": path, "clickAction": path},
                )
