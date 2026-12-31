"""WebSocket commands for the messenger tab (admin or restricted child access)."""
from __future__ import annotations

import asyncio
import base64
import binascii
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
import functools
import logging
import re
import time
from typing import TYPE_CHECKING, Any, cast

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.components.websocket_api import decorators as ws_decorators
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.components.websocket_api.messages import event_message
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import (
    HomeAssistantError,
    ServiceValidationError,
    Unauthorized,
)
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .access import MESSENGER, async_register_command, get_access
from .archive import message_timestamp
from .const import (
    CONF_LINK_PREVIEW,
    DOMAIN,
    MESSENGER_UPLOAD_MAX_BYTES,
    SIGNAL_ARCHIVED_CHATS,
    SIGNAL_MESSENGER_EVENT,
)
from .error_text import async_error_text
from .link_preview import LinkPreviewError, async_get_link_preview
from .messenger import MessengerHub
from .messenger.base import (
    DISAPPEARING_TIMER_SECONDS,
    MEDIA_KINDS,
    QR_EXPIRED,
    REACTION_EMOJIS,
    SEARCH_ALL_KINDS,
    STATUS_CONNECTED,
    TGS_MIME,
    CallRejectUnsupportedError,
    ChatInfoUnsupportedError,
    DisappearingUnsupportedError,
    GroupCreateUnsupportedError,
    GroupManagementUnsupportedError,
    MemberTagUnsupportedError,
    MessageDeleteNotAllowed,
    MessageEditNotAllowed,
    MessageForwardNotAllowed,
    MessengerError,
    MessengerMessage,
    MessengerModule,
    MessengerSendUnconfirmedError,
    OutgoingMedia,
    PollUnsupportedError,
    PollVoteNotAllowedError,
    StatusUnsupportedError,
    build_search_snippet,
    classify_message_kind,
    contact_card,
    deletion_id,
    error_summary,
    group_event_dict,
    is_emoji,
    media_kind_for_mime,
    messenger_action_error,
    resolve_ha_zone,
)
from .messenger.child_unread import is_child_text
from .messenger.playstation import PlayStationModule
from .messenger.telegram_user import TelegramUserModule
from .mute_store import MUTE_KIND_CHATS
from .read_aloud import (
    MAX_TEXT_CHARS,
    MAX_TEXTS,
    async_mark_read,
    async_speak,
    check_quiet,
    check_target,
    is_echo,
    read_options,
    tts_engine,
    tts_language,
)
from .runtime_data import get_runtime_data, require_runtime_data
from .scheduled import ScheduledMessages
from .starred import StarredStore, starred_store
from .texts import home_text

_LOGGER = logging.getLogger(__name__)

MAX_TEXT = 4096
SEARCH_ALL_MODULE_TIMEOUT = 15.0


def _hub(hass: HomeAssistant) -> MessengerHub:
    return require_runtime_data(hass).messenger_hub


def _messenger_errors(
    func: Callable[
        [HomeAssistant, ActiveConnection, dict[str, Any]],
        Awaitable[None],
    ],
) -> Callable[
    [HomeAssistant, ActiveConnection, dict[str, Any]],
    Awaitable[None],
]:
    """Turn messenger failures into websocket errors."""

    @functools.wraps(func)
    async def wrapper(
        hass: HomeAssistant,
        connection: ActiveConnection,
        msg: dict[str, Any],
    ) -> None:
        try:
            await func(hass, connection, msg)
        except HomeAssistantError as err:
            connection.send_error(
                msg["id"], "messenger_error", await async_error_text(hass, err)
            )
        except ChatInfoUnsupportedError as err:
            connection.send_error(msg["id"], "messenger_error", str(err))
        except GroupManagementUnsupportedError:
            ha_err = HomeAssistantError(
                translation_domain=DOMAIN, translation_key="messenger_group_unsupported"
            )
            connection.send_error(
                msg["id"], "messenger_error", await async_error_text(hass, ha_err)
            )
        except GroupCreateUnsupportedError:
            ha_err = HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="messenger_group_create_unsupported",
            )
            connection.send_error(
                msg["id"], "messenger_error", await async_error_text(hass, ha_err)
            )
        except MemberTagUnsupportedError as err:
            ha_err = HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key=err.translation_key or "messenger_member_tag_unsupported",
            )
            connection.send_error(
                msg["id"], "messenger_error", await async_error_text(hass, ha_err)
            )
        except DisappearingUnsupportedError:
            ha_err = HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="messenger_disappearing_unsupported",
            )
            connection.send_error(
                msg["id"], "messenger_error", await async_error_text(hass, ha_err)
            )
        except StatusUnsupportedError:
            ha_err = HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="messenger_status_unsupported",
            )
            connection.send_error(
                msg["id"], "messenger_error", await async_error_text(hass, ha_err)
            )
        except CallRejectUnsupportedError:
            ha_err = HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="messenger_call_unavailable",
            )
            connection.send_error(
                msg["id"], "messenger_error", await async_error_text(hass, ha_err)
            )
        except PollUnsupportedError:
            ha_err = HomeAssistantError(
                translation_domain=DOMAIN, translation_key="messenger_poll_unsupported"
            )
            connection.send_error(
                msg["id"], "messenger_error", await async_error_text(hass, ha_err)
            )
        except PollVoteNotAllowedError:
            ha_err = HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="messenger_poll_vote_not_allowed",
            )
            connection.send_error(
                msg["id"], "messenger_error", await async_error_text(hass, ha_err)
            )
        except MessengerSendUnconfirmedError as err:
            ha_err = HomeAssistantError(
                translation_domain=DOMAIN, translation_key=err.translation_key
            )
            connection.send_error(
                msg["id"], "messenger_error", await async_error_text(hass, ha_err)
            )
        except MessengerError as err:
            connection.send_error(msg["id"], "messenger_error", str(err))
        except TimeoutError:
            connection.send_error(msg["id"], "timeout", "Messenger did not answer")
        except Exception as err:  # noqa: BLE001 - library errors (flood wait, …)
            _LOGGER.warning("Messenger command %s failed: %s", msg["type"], err)
            connection.send_error(msg["id"], "messenger_error", type(err).__name__)

    return wrapper


def _child_access(
    hass: HomeAssistant, connection: ActiveConnection
) -> tuple[TelegramUserModule, dict[str, str]]:
    runtime = get_runtime_data(hass)
    user = connection.user
    if (
        runtime
        and user
        and user.is_active
        and not user.system_generated
        and get_access(hass).allows(user.id, MESSENGER)
    ):
        hub = runtime.messenger_hub
        module = hub.modules.get("telegram")
        if isinstance(module, TelegramUserModule):
            contacts = hub.child_contacts(user.id, module.account_id)
            if contacts:
                return module, contacts
    raise Unauthorized


@callback
def _subscribe_child(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
    account: int | None,
) -> None:
    """Recheck grants after options reloads and strip previews and quoted text."""

    @callback
    def forward(event: dict[str, Any]) -> None:
        if event.get("type") != "message" or event.get("module") != "telegram":
            return
        try:
            current, allowed = _child_access(hass, connection)
        except Unauthorized:
            return
        item = event.get("message") or {}
        chat_id = item.get("chat_id")
        if (
            current.account_id != account
            or chat_id not in allowed
            or not is_child_text(item)
        ):
            return
        clean = {
            k: item.get(k)
            for k in ("module", "chat_id", "id", "text", "out", "ts", "sort", "cursor")
        }
        connection.send_message(
            event_message(
                msg["id"],
                {
                    "type": "message",
                    "module": "telegram",
                    "message": clean,
                    "chat": {"id": chat_id, "name": allowed[chat_id]},
                },
            )
        )

    connection.subscriptions[msg["id"]] = async_dispatcher_connect(
        hass, SIGNAL_MESSENGER_EVENT, forward
    )
    connection.send_result(msg["id"])


@callback
def _subscribe_total(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
    subscribe: Callable[[str, Callable[[int], None]], Callable[[], None]],
) -> None:
    if connection.user is None:
        raise Unauthorized
    last: int | None = None

    @callback
    def forward(total: int) -> None:
        nonlocal last
        if not get_access(hass).allows(connection.user.id, MESSENGER):
            return
        if total != last:
            last = total
            connection.send_message(event_message(msg["id"], {"total": total}))

    connection.send_result(msg["id"])
    connection.subscriptions[msg["id"]] = subscribe(connection.user.id, forward)


@ws_decorators.async_response
async def _child_command(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Keep the limited text API separate from all administrator code paths."""
    command = msg["type"].rsplit("/", 1)[1]
    try:
        module, contacts = _child_access(hass, connection)
    except Unauthorized:
        # Every card asks these two: without contacts there is simply nothing,
        # and Home Assistant would log each refusal as an error.
        if command == "modules":
            connection.send_result(msg["id"], [])
            return
        if command == "subscribe_unread":
            connection.subscriptions[msg["id"]] = lambda: None
            connection.send_result(msg["id"])
            return
        raise
    if msg.get("module", "telegram") != "telegram":
        raise Unauthorized
    if command == "modules":
        connection.send_result(
            msg["id"],
            [
                {
                    "key": "telegram",
                    "name": module.name,
                    "status": STATUS_CONNECTED,
                    "capabilities": [],
                    "send_typing": False,
                }
            ],
        )
        return
    if command == "chats":
        unread = _hub(hass).child_unread.counts(connection.user.id)
        chats = [
            {
                "module": "telegram",
                "kind": "user",
                "id": key,
                "name": name,
                "unread": unread.get(key, 0),
            }
            for key, name in contacts.items()
        ]
        connection.send_result(
            msg["id"],
            {
                "chats": chats[: msg["limit"]],
                "errors": {},
                "capabilities": {"telegram": []},
            },
        )
        return
    if command == "subscribe":
        _subscribe_child(hass, connection, msg, module.account_id)
        return
    if command == "subscribe_unread":
        _subscribe_total(hass, connection, msg, _hub(hass).child_unread.subscribe)
        return

    chat_id = msg.get("chat_id", "")
    before = msg.get("before", 0)
    if (
        command not in ("messages", "send", "mark_read")
        or chat_id not in contacts
        or not re.fullmatch(r"[1-9][0-9]*", chat_id)
        or any(k in msg for k in ("archive_context_id", "mentions", "reply_to"))
        or not isinstance(before, int)
        or before > 2**31 - 1
    ):
        raise Unauthorized
    if command == "mark_read":
        _hub(hass).child_unread.mark_read(connection.user.id, chat_id)
        connection.send_result(msg["id"], {"suppressed": True})
        return
    if command == "send":
        try:
            await _hub(hass).async_check_child_send(chat_id)
        except ServiceValidationError as err:
            connection.send_error(
                msg["id"], "rate_limited", await async_error_text(hass, err)
            )
            return
    try:
        async with asyncio.timeout(30):
            items = await module.async_child_texts(
                chat_id,
                msg.get("limit", 1),
                before,
                msg["text"] if command == "send" else None,
            )
    except Exception as err:  # noqa: BLE001 - never expose Telegram details
        _LOGGER.warning("Telegram child chat failed (%s)", type(err).__name__)
        error = HomeAssistantError(
            translation_domain=DOMAIN, translation_key="child_messenger_failed"
        )
        connection.send_error(
            msg["id"], "messenger_error", await async_error_text(hass, error)
        )
        return
    current, allowed = _child_access(hass, connection)
    if current is not module or chat_id not in allowed:
        raise Unauthorized
    if command == "send":
        if items:
            _hub(hass).emit({"type": "sent", "module": "telegram", "message": items[0]})
        connection.send_result(msg["id"], {"message": items[0] if items else None})
    else:
        connection.send_result(msg["id"], {"messages": items})


def _admin_or_child(
    func: Callable[[HomeAssistant, ActiveConnection, dict[str, Any]], None],
) -> Callable[[HomeAssistant, ActiveConnection, dict[str, Any]], None]:
    """Route non-admins exclusively through the restricted API."""

    @functools.wraps(func)
    @callback
    def dispatch(
        hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
    ) -> None:
        if connection.user and connection.user.is_admin:
            func(hass, connection, msg)
        else:
            _child_command(hass, connection, msg)

    return dispatch


@ws_decorators.websocket_command(
    {vol.Required("type"): "chatassistant/messenger/modules"}
)
@_admin_or_child
@callback
def ws_modules(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """List the enabled messenger modules and their status."""
    runtime_data = get_runtime_data(hass)
    if runtime_data is None or runtime_data.messenger_hub is None:
        connection.send_error(msg["id"], "not_loaded", "ChatAssistant is not loaded")
        return
    hub = runtime_data.messenger_hub
    connection.send_result(
        msg["id"],
        [hub.describe(module) for module in hub.modules.values()],
    )


async def _annotate_starred(
    hass: HomeAssistant,
    user_id: str | None,
    module: str,
    chat_id: str,
    messages: list[dict[str, Any]],
) -> None:
    if not user_id or not messages:
        return
    store: StarredStore = starred_store(hass)
    await store.async_load()
    starred = store.starred_ids(user_id, module, chat_id)
    if not starred:
        return
    for item in messages:
        mid = item.get("id")
        if mid is not None and deletion_id(module, mid) in starred:
            item["starred"] = True


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/chats",
        vol.Optional("module"): str,
        vol.Optional("limit", default=50): vol.All(int, vol.Range(min=1, max=200)),
    }
)
@_admin_or_child
@ws_decorators.async_response
@_messenger_errors
async def ws_chats(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Return the chat list of all (or one) connected modules, newest first."""
    hub = _hub(hass)
    modules = [hub.get(msg["module"])] if "module" in msg else list(hub.modules.values())
    chats: list[dict[str, Any]] = []
    errors: dict[str, str] = {}
    for module in modules:
        try:
            chats.extend(await asyncio.wait_for(module.async_list_chats(msg["limit"]), 30))
        except (TimeoutError, MessengerError) as err:
            errors[module.key] = str(err) or type(err).__name__
        except Exception as err:  # noqa: BLE001 - one module must not hide the others
            _LOGGER.warning("Chat list of %s failed: %s", module.key, err)
            errors[module.key] = type(err).__name__
    invites = [c for c in chats if c.get("invite")]
    pinned = [c for c in chats if c.get("pinned") and not c.get("invite")]
    rest = sorted(
        (c for c in chats if not c.get("pinned") and not c.get("invite")),
        key=lambda c: c.get("last_ts") or "",
        reverse=True,
    )
    runtime_data = get_runtime_data(hass)
    manager = runtime_data.session_manager if runtime_data is not None else None
    if manager is not None and not manager.messenger_send_read_receipts:
        await hub.read_markers.async_load()
        hub.read_markers.apply(chats)
    uid = connection.user.id if connection.user is not None else None
    store = runtime_data.archived_chats if runtime_data is not None else None
    if store is None:
        # Unloaded meanwhile: an empty archive would bring archived chats back
        connection.send_error(msg["id"], "not_loaded", "ChatAssistant is not loaded")
        return
    archived = store.list_for(uid) if uid is not None else []
    listed = {(str(c["module"]), str(c["id"])) for c in chats}
    loaded = {module.key for module in modules} - errors.keys()
    # An old chat may be missing in the newest ones but stays in the user's archive
    rest.extend(
        {**chat, "unread": 0, "last_text": "", "last_ts": None}
        for chat in archived
        if chat["module"] in loaded and (chat["module"], chat["id"]) not in listed
    )
    enriched: list[dict[str, Any]] = []
    for chat in invites + pinned + rest:
        item = dict(chat)
        ca_muted = bool(
            manager
            and manager.user_mutes.is_muted(
                uid, MUTE_KIND_CHATS, f"{item.get('module')}:{item.get('id')}"
            )
        )
        item["ca_muted"] = ca_muted
        item["ref"] = hub.chat_reference(str(item["module"]), str(item["id"]))
        item["muted"] = bool(item.get("muted")) or ca_muted
        hub.enrich_chat_activity(item)
        if (last_id := item.get("last_message_id")) is not None and hub.is_deleted(
            item["module"], str(item["id"]), last_id
        ):
            item.update(last_text="", last_deleted=True)
        elif (
            hub.once_texts is not None and hub.once_texts.protected(
                item["module"], str(item["id"]), last_id, item.get("last_text")
            )
        ):
            item["last_text"] = home_text(hass, "once_text_label")
        enriched.append(item)
    connection.send_result(
        msg["id"],
        {
            "chats": enriched,
            "errors": errors,
            # Separate from the rows: also valid for chats that are not listed now
            "archived": [{"module": c["module"], "id": c["id"]} for c in archived],
            "capabilities": {
                module.key: sorted(getattr(module, "capabilities", ()))
                for module in modules
            },
        },
    )


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/messages",
        vol.Required("module"): str,
        vol.Required("chat_id"): str,
        vol.Optional("limit", default=40): vol.All(int, vol.Range(min=1, max=100)),
        vol.Optional("poll_open_chat"): bool,
        vol.Optional("archive_context_id"): vol.All(str, vol.Length(min=1, max=512)),
        vol.Optional("before"): vol.Any(
            vol.All(int, vol.Range(min=1)), vol.All(str, vol.Length(max=200))
        ),
    }
)
@_admin_or_child
@ws_decorators.async_response
@_messenger_errors
async def ws_messages(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Return messages of one chat, oldest first (with SQLite archive fallback)."""
    hub = _hub(hass)
    before = msg.get("before")
    limit = msg["limit"]
    chat_id = msg["chat_id"]
    mod_name = msg["module"]
    if msg.get("poll_open_chat"):
        active = hub.modules.get(mod_name)
        if isinstance(active, PlayStationModule):
            await active.async_poll_open_chat(chat_id)
        connection.send_result(msg["id"], {"messages": []})
        return
    target = msg.get("archive_context_id")
    if target or (isinstance(before, str) and before.startswith("arch:")):
        if target:
            messages = await hub.archive.async_context(mod_name, chat_id, target)
        else:
            messages = await hub.archive.async_get_messages(
                mod_name, chat_id, limit, before
            )
        await hub.async_recheck_archive(messages)
        await _annotate_starred(
            hass, connection.user.id if connection.user else None, mod_name, chat_id, messages
        )
        messages = [hub.visible_message(m) for m in messages]
        if target and hub.is_deleted(mod_name, chat_id, target):
            messages = []
        connection.send_result(msg["id"], {"messages": messages})
        return
    messages = []
    if mod_name in hub.modules and not str(chat_id).startswith("import_"):
        module = hub.get(mod_name)
        messages = await asyncio.wait_for(
            module.async_get_messages(chat_id, limit, before), 30
        )
        await hub.async_attach_contacts(messages)
        messages = [hub.visible_message(m, remember=True) for m in messages]
        await require_runtime_data(hass).transcriber.async_attach(messages)
        if (translator := require_runtime_data(hass).translator) is not None:
            await translator.async_attach(messages)
        if hub.archive.enabled and messages:
            hass.async_create_background_task(
                hub.archive.async_record_many(messages), name="chatassistant_archive_page"
            )
    if len(messages) < limit and (hub.archive.enabled or str(chat_id).startswith("import_")):
        need = limit - len(messages)
        cutoff = message_timestamp(messages[0].get("ts")) if messages else before
        archived = await hub.archive.async_get_messages(mod_name, chat_id, need, cutoff)
        seen_ids = {deletion_id(mod_name, m["id"]) for m in messages}
        older = [m for m in archived if deletion_id(mod_name, m["id"]) not in seen_ids]
        await hub.async_recheck_archive(older)
        messages = older + messages
    if not chat_id.startswith("import_"):
        deleted = await hub.async_deleted_history(
            mod_name, chat_id, limit, before, messages
        )
        if deleted:
            messages = sorted(
                [*messages, *deleted], key=lambda m: int(message_timestamp(m.get("ts")))
            )
    messages = [hub.visible_message(m) for m in messages]
    await _annotate_starred(
        hass, connection.user.id if connection.user else None, mod_name, chat_id, messages
    )
    connection.send_result(msg["id"], {"messages": messages})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/send",
        vol.Required("module"): str,
        vol.Required("chat_id"): str,
        vol.Required("text"): vol.All(str, vol.Strip, vol.Length(min=1, max=MAX_TEXT)),
        vol.Optional("reply_to"): vol.All(vol.Coerce(str), vol.Length(min=1, max=200)),
        vol.Optional("mentions"): [
            {
                vol.Required("id"): vol.All(vol.Coerce(str), vol.Length(min=1, max=256)),
                vol.Optional("name"): vol.All(str, vol.Length(max=200)),
                vol.Optional("offset"): vol.All(vol.Coerce(int), vol.Range(min=0)),
                vol.Optional("length"): vol.All(vol.Coerce(int), vol.Range(min=1)),
            }
        ],
    }
)
@_admin_or_child
@ws_decorators.async_response
@_messenger_errors
async def ws_send(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Send a text message."""
    hub = _hub(hass)
    module = hub.get(msg["module"])
    mentions = msg.get("mentions")
    sent = await asyncio.wait_for(
        module.async_send_text(
            msg["chat_id"], msg["text"], msg.get("reply_to"), mentions=mentions
        ),
        30,
    )
    # Other open displays show the message right away (WhatsApp reports it via
    # its own event when the gateway returns no message id)
    if sent.get("id") is not None:
        hub.emit({"type": "sent", "module": module.key, "message": sent})
        sent = hub.visible_message({
            "module": module.key, "chat_id": msg["chat_id"], **sent,
        })
    connection.send_result(msg["id"], {"message": sent})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/send_once_text",
        vol.Required("module"): str,
        vol.Required("chat_id"): vol.All(str, vol.Length(min=1, max=512)),
        vol.Required("text"): vol.All(str, vol.Strip, vol.Length(min=1, max=500)),
        vol.Required("minutes"): int,
        vol.Optional("reply_to"): vol.All(vol.Coerce(str), vol.Length(min=1, max=200)),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_send_once_text(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Send a text that is deleted for everyone after a few minutes."""
    hub = _hub(hass)
    module, chat_id = msg["module"], msg["chat_id"]
    if hub.once_texts is None:
        raise messenger_action_error("messenger_delete_unavailable")
    sent = await hub.once_texts.async_send(
        module, chat_id, msg["text"], msg["minutes"], msg.get("reply_to")
    )
    if sent.get("id") is not None:
        hub.emit({"type": "sent", "module": module, "message": sent})
        sent = hub.visible_message({"module": module, "chat_id": chat_id, **sent})
    connection.send_result(msg["id"], {"message": sent})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/participants",
        vol.Required("module"): str,
        vol.Required("chat_id"): vol.All(str, vol.Length(min=1, max=512)),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_participants(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Return known participants of a chat/group for @mention selection."""
    module = _hub(hass).get(msg["module"])
    participants = await asyncio.wait_for(
        module.async_list_participants(msg["chat_id"]), 15
    )
    connection.send_result(msg["id"], {"participants": participants})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/send_location",
        vol.Required("module"): str,
        vol.Required("chat_id"): str,
        vol.Required("lat"): vol.All(vol.Coerce(float), vol.Range(min=-90.0, max=90.0)),
        vol.Required("lon"): vol.All(vol.Coerce(float), vol.Range(min=-180.0, max=180.0)),
        vol.Optional("name"): vol.All(str, vol.Strip, vol.Length(max=200)),
        vol.Optional("address"): vol.All(str, vol.Strip, vol.Length(max=300)),
        vol.Optional("reply_to"): vol.All(vol.Coerce(str), vol.Length(min=1, max=200)),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_send_location(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Send a location message if the module supports it (privacy: never log coords)."""
    hub = _hub(hass)
    module = hub.get(msg["module"])
    if "location" not in module.capabilities or msg["chat_id"].startswith("import_"):
        raise MessengerError(f"{module.name} does not support locations")
    sent = await asyncio.wait_for(
        module.async_send_location(
            msg["chat_id"],
            msg["lat"],
            msg["lon"],
            msg.get("name"),
            msg.get("address"),
            msg.get("reply_to"),
        ),
        30,
    )
    if isinstance(sent.get("location"), dict) and "zone" not in sent["location"]:
        zone = resolve_ha_zone(hass, msg["lat"], msg["lon"])
        if zone:
            sent["location"] = {**sent["location"], "zone": zone}
    if sent.get("id") is not None:
        hub.emit({"type": "sent", "module": module.key, "message": sent})
        sent = hub.visible_message({
            "module": module.key, "chat_id": msg["chat_id"], **sent,
        })
    connection.send_result(msg["id"], {"message": sent})


_SEND_ATTACHMENT_FIELDS: dict[str | vol.Marker, Any] = {
    vol.Required("module"): str,
    vol.Required("chat_id"): vol.All(str, vol.Length(min=1, max=512)),
    vol.Optional("reply_to"): vol.All(vol.Coerce(str), vol.Length(min=1, max=200)),
}


async def _async_send_attachment(
    hub: MessengerHub,
    module: MessengerModule,
    connection: ActiveConnection,
    msg: dict[str, Any],
    send: Awaitable[dict[str, Any]],
    failed_key: str,
    timeout: int,
) -> None:
    try:
        sent = await asyncio.wait_for(send, timeout)
    except HomeAssistantError:
        raise
    except Exception as err:
        _LOGGER.debug(
            "Messenger send failed for %s (%s)", module.key, type(err).__name__
        )
        raise messenger_action_error(failed_key) from err
    if sent.get("id") is not None:
        hub.emit({"type": "sent", "module": module.key, "message": sent})
        sent = hub.visible_message(
            {"module": module.key, "chat_id": msg["chat_id"], **sent}
        )
    connection.send_result(msg["id"], {"message": sent})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/send_contact",
        **_SEND_ATTACHMENT_FIELDS,
        vol.Optional("contact_id"): vol.Match(r"[0-9a-f]{64}\Z"),
        vol.Optional("name"): vol.All(str, vol.Strip, vol.Length(min=1, max=200)),
        vol.Optional("numbers"): vol.All(
            [vol.All(str, vol.Strip, vol.Length(min=1, max=80))],
            vol.Length(min=1, max=20),
        ),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_send_contact(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Share one phone book entry or the provided contact details."""
    runtime = require_runtime_data(hass)
    hub = runtime.messenger_hub
    module = hub.get(msg["module"])
    if msg["chat_id"].startswith("import_"):
        raise messenger_action_error("messenger_contact_unsupported")
    if contact_id := msg.get("contact_id"):
        if "name" in msg or "numbers" in msg:
            raise messenger_action_error("messenger_contact_invalid")
        phone = runtime.session_manager.phone
        book = phone.phonebook
        entry = (
            next((c for c in book.contacts if c.id == contact_id), None)
            if phone.enabled or book.enabled else None
        )
        if entry is None:
            raise messenger_action_error("messenger_contact_not_found")
        contact = contact_card(entry.name, [entry.number])
    else:
        numbers = msg.get("numbers", [])
        contact = contact_card(msg.get("name"), numbers)
        if contact and len(contact["numbers"]) != len(set(numbers)):
            raise messenger_action_error("messenger_contact_invalid")
    if contact is None:
        raise messenger_action_error("messenger_contact_invalid")
    await _async_send_attachment(
        hub, module, connection, msg,
        module.async_send_contact(msg["chat_id"], contact, msg.get("reply_to")),
        "messenger_contact_failed", 120,
    )


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/send_sticker",
        **_SEND_ATTACHMENT_FIELDS,
        vol.Required("filename"): vol.All(str, vol.Length(min=1, max=100)),
        vol.Required("content_base64"): vol.All(
            str, vol.Length(min=1, max=4 * ((MESSENGER_UPLOAD_MAX_BYTES + 2) // 3))
        ),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_send_sticker(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Upload a WebP or TGS sticker from the card."""
    hub = _hub(hass)
    module = hub.get(msg["module"])
    if msg["chat_id"].startswith("import_"):
        raise messenger_action_error("messenger_sticker_unsupported")
    try:
        data = await hass.async_add_executor_job(
            functools.partial(base64.b64decode, msg["content_base64"], validate=True)
        )
    except (ValueError, binascii.Error) as err:
        raise messenger_action_error("messenger_sticker_invalid") from err
    if not data or len(data) > MESSENGER_UPLOAD_MAX_BYTES:
        raise messenger_action_error("messenger_sticker_invalid")
    filename = re.sub(r"[^\w.() -]", "_", msg["filename"])
    is_webp = data.startswith(b"RIFF") and data[8:12] == b"WEBP"
    if filename.lower().endswith(".webp") and is_webp:
        mime = "image/webp"
    elif filename.lower().endswith(".tgs") and data.startswith(b"\x1f\x8b\x08"):
        mime = TGS_MIME
    else:
        raise messenger_action_error("messenger_sticker_format")
    media = OutgoingMedia(data, filename, mime, "sticker")
    await _async_send_attachment(
        hub, module, connection, msg,
        module.async_send_sticker(msg["chat_id"], media, msg.get("reply_to")),
        "messenger_sticker_failed", 180,
    )


def _reaction_module(hass: HomeAssistant, msg: dict[str, Any]) -> MessengerModule:
    module = _hub(hass).modules.get(msg["module"])
    if (
        module is None
        or "reactions" not in module.capabilities
        or msg["chat_id"].startswith("import_")
    ):
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="messenger_reactions_unavailable"
        )
    return module


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/react",
        vol.Required("module"): str,
        vol.Required("chat_id"): vol.All(str, vol.Length(min=1, max=512)),
        vol.Required("message_id"): vol.All(str, vol.Length(min=1, max=512)),
        vol.Required("emoji"): vol.All(str, vol.Length(min=1, max=128)),
        vol.Optional("remove", default=False): bool,
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_react(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Set or remove a reaction on the connected messenger account."""
    module = _reaction_module(hass, msg)
    allowed = msg["emoji"] in REACTION_EMOJIS or (
        "any_reaction" in module.capabilities and is_emoji(msg["emoji"])
    )
    if not msg["remove"] and not allowed:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="messenger_reaction_unsupported"
        )
    try:
        await asyncio.wait_for(
            module.async_react(
                msg["chat_id"], msg["message_id"], msg["emoji"], remove=msg["remove"]
            ),
            30,
        )
    except Exception as err:  # gateway error bodies can contain chat data
        _LOGGER.debug("Reaction failed for %s (%s)", module.key, type(err).__name__)
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="messenger_reaction_failed"
        ) from err
    connection.send_result(msg["id"])


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/edit",
        vol.Required("module"): str,
        vol.Required("chat_id"): vol.All(str, vol.Length(min=1, max=512)),
        vol.Required("message_id"): vol.All(str, vol.Length(min=1, max=512)),
        vol.Required("text"): vol.All(str, vol.Strip, vol.Length(min=1, max=MAX_TEXT)),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_edit(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Edit a message authored by the connected messenger account."""
    module = _hub(hass).modules.get(msg["module"])
    if (
        module is None
        or module.status != STATUS_CONNECTED
        or "edit" not in module.capabilities
        or msg["chat_id"].startswith("import_")
    ):
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="messenger_edit_unavailable"
        )
    try:
        await asyncio.wait_for(
            module.async_edit_message(msg["chat_id"], msg["message_id"], msg["text"]),
            30,
        )
    except MessageEditNotAllowed as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="messenger_edit_not_allowed"
        ) from err
    except Exception as err:  # gateway exceptions may contain chat data
        _LOGGER.debug("Edit failed for %s (%s)", module.key, type(err).__name__)
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="messenger_edit_failed"
        ) from err
    connection.send_result(msg["id"])


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/delete_for_all",
        vol.Required("module"): str,
        vol.Required("chat_id"): vol.All(str, vol.Length(min=1, max=512)),
        vol.Required("message_id"): vol.All(str, vol.Length(min=1, max=512)),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_delete_for_all(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Revoke one message authored by the connected account."""
    hub = _hub(hass)
    module = hub.modules.get(msg["module"])
    chat_id, message_id = msg["chat_id"], msg["message_id"]
    if (
        module is None or module.status != STATUS_CONNECTED
        or "delete_for_all" not in module.capabilities or chat_id.startswith("import_")
    ):
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="messenger_delete_unavailable"
        )
    try:
        if hub.is_deleted(module.key, chat_id, message_id):
            raise MessageDeleteNotAllowed
        await asyncio.wait_for(module.async_delete_message(chat_id, message_id), 30)
    except MessageDeleteNotAllowed as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="messenger_delete_not_allowed"
        ) from err
    except Exception as err:  # gateway responses may contain chat data
        _LOGGER.debug("Deletion failed for %s (%s)", module.key, type(err).__name__)
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="messenger_delete_failed"
        ) from err
    store = starred_store(hass)
    await store.async_load()
    store.remove_message(module.key, chat_id, message_id)
    connection.send_result(msg["id"])


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/star",
        vol.Required("module"): str,
        vol.Required("chat_id"): vol.All(str, vol.Length(min=1, max=512)),
        vol.Required("message_id"): vol.All(vol.Coerce(str), vol.Length(min=1, max=512)),
        vol.Optional("ts"): vol.Any(None, str),
        vol.Optional("text", default=""): str,
        vol.Optional("sender", default=""): str,
        vol.Optional("media"): vol.Any(None, str),
        vol.Optional("chat_name", default=""): str,
    }
)
@ws_decorators.async_response
@_messenger_errors
async def ws_star(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Star a message locally for the current Home Assistant user."""
    if not connection.user:
        connection.send_error(msg["id"], "unauthorized", "Authentication required")
        return
    store = starred_store(hass)
    await store.async_load()
    entry = store.star(
        connection.user.id,
        module=msg["module"],
        chat_id=msg["chat_id"],
        message_id=msg["message_id"],
        ts=msg.get("ts"),
        text=msg.get("text", ""),
        sender=msg.get("sender", ""),
        media=msg.get("media"),
        chat_name=msg.get("chat_name", ""),
    )
    connection.send_result(msg["id"], {"starred": entry})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/unstar",
        vol.Required("module"): str,
        vol.Required("chat_id"): vol.All(str, vol.Length(min=1, max=512)),
        vol.Required("message_id"): vol.All(vol.Coerce(str), vol.Length(min=1, max=512)),
    }
)
@ws_decorators.async_response
@_messenger_errors
async def ws_unstar(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Remove a star locally for the current Home Assistant user."""
    if not connection.user:
        connection.send_error(msg["id"], "unauthorized", "Authentication required")
        return
    store = starred_store(hass)
    await store.async_load()
    removed = store.unstar(
        connection.user.id, msg["module"], msg["chat_id"], msg["message_id"]
    )
    connection.send_result(msg["id"], {"removed": removed})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/starred/list",
        vol.Optional("module"): str,
        vol.Optional("chat_id"): str,
        vol.Optional("limit", default=50): vol.All(vol.Coerce(int), vol.Range(min=1, max=200)),
        vol.Optional("offset", default=0): vol.All(vol.Coerce(int), vol.Range(min=0)),
    }
)
@ws_decorators.async_response
@_messenger_errors
async def ws_starred_list(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Return starred messages strictly for the current Home Assistant user."""
    if not connection.user:
        connection.send_error(msg["id"], "unauthorized", "Authentication required")
        return
    store = starred_store(hass)
    await store.async_load()
    result = store.list_starred(
        connection.user.id,
        module=msg.get("module"),
        chat_id=msg.get("chat_id"),
        limit=msg["limit"],
        offset=msg["offset"],
    )
    connection.send_result(msg["id"], result)


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/link_preview",
        vol.Required("url"): str,
    }
)
@ws_decorators.async_response
async def ws_link_preview(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Fetch a local, SSRF-safe link preview for an authenticated user."""
    if not connection.user:
        connection.send_error(msg["id"], "unauthorized", "Authentication required")
        return
    options = read_options(hass)
    enabled = bool(options.get(CONF_LINK_PREVIEW, True))
    try:
        result = await async_get_link_preview(hass, msg["url"], enabled=enabled)
    except LinkPreviewError as err:
        connection.send_error(msg["id"], "link_preview_failed", str(err))
        return
    connection.send_result(msg["id"], result)


def _check_forwardable(hub: MessengerHub, module: str, chat_id: str, mid: str) -> None:
    """Check both forwarding modes, including requests from older cards."""
    if hub.is_deleted(module, chat_id, mid) or (
        hub.once_texts is not None and hub.once_texts.protected(module, chat_id, mid)
    ):
        raise MessageForwardNotAllowed


async def _send_forward_copy(
    hub: MessengerHub,
    source: MessengerModule,
    target: MessengerModule,
    chat_id: str,
    message_id: str,
    target_chat_id: str,
) -> dict[str, Any]:
    """Fetch the original and send its text or attachment through the usual adapter."""
    original = await source.async_get_forward_source(chat_id, message_id)
    if original.deleted or hub.is_deleted(source.key, chat_id, message_id) or (
        hub.once_texts is not None and hub.once_texts.protected(
            source.key, chat_id, message_id, original.text
        )
    ):
        raise MessageForwardNotAllowed
    if not original.media:
        if not original.text.strip():
            raise MessageForwardNotAllowed
        return await target.async_send_text(target_chat_id, original.text)

    attachment = original.media[0]
    file = attachment.file or {}
    if (
        "media_send" not in target.capabilities
        or (file.get("size") or 0) > MESSENGER_UPLOAD_MAX_BYTES
    ):
        raise MessageForwardNotAllowed
    data, mime = await source.async_get_media(chat_id, message_id)
    if (
        not data or len(data) > MESSENGER_UPLOAD_MAX_BYTES
        or hub.is_deleted(source.key, chat_id, message_id)
    ):
        raise MessageForwardNotAllowed
    mime = mime.partition(";")[0].strip().lower()
    if not re.fullmatch(r"[a-z]+/[a-z0-9.+-]{1,100}", mime):
        mime = "application/octet-stream"
    filename = re.sub(r"[^\w.() -]", "_", str(file.get("name") or ""))[:100].strip(" .")
    if not filename:
        filename = f"file.{mime.split('/')[1].split('+')[0]}"
    kind = media_kind_for_mime(mime)
    if attachment.kind == "voice" and "voice_send" in target.capabilities:
        kind = "voice"
    return await target.async_send_media(
        target_chat_id, OutgoingMedia(data, filename, mime, kind), original.text
    )


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/forward",
        vol.Required("module"): str,
        vol.Required("chat_id"): vol.All(str, vol.Length(min=1, max=512)),
        vol.Required("message_id"): vol.All(str, vol.Length(min=1, max=512)),
        vol.Required("target_module"): str,
        vol.Required("target_chat_id"): vol.All(str, vol.Length(min=1, max=512)),
        vol.Required("mode"): vol.In(("native", "copy")),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_forward(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Forward one original to the chosen chat using the confirmed mode."""
    hub = _hub(hass)
    source = hub.modules.get(msg["module"])
    target = hub.modules.get(msg["target_module"])
    chat_id, message_id = msg["chat_id"], msg["message_id"]
    target_chat_id = msg["target_chat_id"]
    if (
        source is None or source.status != STATUS_CONNECTED
        or target is None or target.status != STATUS_CONNECTED
        or chat_id.startswith("import_") or target_chat_id.startswith("import_")
    ):
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="messenger_forward_unavailable"
        )
    native = source is target and "forward" in source.capabilities
    if msg["mode"] != ("native" if native else "copy"):
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="messenger_forward_unavailable"
        )
    try:
        _check_forwardable(hub, source.key, chat_id, message_id)
        if native:
            sent = await asyncio.wait_for(
                source.async_forward_message(chat_id, message_id, target_chat_id), 30
            )
        else:
            sent = await asyncio.wait_for(
                _send_forward_copy(
                    hub, source, target, chat_id, message_id, target_chat_id
                ),
                180,
            )
    except MessageForwardNotAllowed as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="messenger_forward_not_allowed"
        ) from err
    except Exception as err:  # gateway responses may contain chat data
        _LOGGER.debug("Forwarding failed for %s (%s)", source.key, type(err).__name__)
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="messenger_forward_failed"
        ) from err
    if sent and sent.get("id") is not None:
        hub.emit({"type": "sent", "module": target.key, "message": sent})
    connection.send_result(msg["id"])


MESSENGER_MANY_MAX = 50


def _validate_many_ids(raw_ids: list[str]) -> list[str]:
    if not raw_ids or len(raw_ids) > MESSENGER_MANY_MAX:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="messenger_many_limit_exceeded",
        )
    return list(dict.fromkeys(str(mid) for mid in raw_ids))


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/delete_many",
        vol.Required("module"): str,
        vol.Required("chat_id"): vol.All(str, vol.Length(min=1, max=512)),
        vol.Required("message_ids"): [vol.All(vol.Coerce(str), vol.Length(min=1, max=512))],
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_delete_many(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Revoke multiple messages in one chat (max 50), returning per-ID results (F19)."""
    message_ids = _validate_many_ids(msg["message_ids"])
    hub = _hub(hass)
    module = hub.modules.get(msg["module"])
    chat_id = msg["chat_id"]
    if (
        module is None
        or module.status != STATUS_CONNECTED
        or "delete_for_all" not in module.capabilities
        or chat_id.startswith("import_")
    ):
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="messenger_delete_unavailable"
        )
    store = starred_store(hass)
    await store.async_load()
    results: list[dict[str, Any]] = []
    for mid in message_ids:
        try:
            if hub.is_deleted(module.key, chat_id, mid):
                raise MessageDeleteNotAllowed
            await asyncio.wait_for(module.async_delete_message(chat_id, mid), 30)
            store.remove_message(module.key, chat_id, mid)
            results.append({"id": mid, "ok": True})
        except MessageDeleteNotAllowed:
            results.append({"id": mid, "ok": False, "error": "not_allowed"})
        except Exception as err:  # noqa: BLE001 - gateway responses may contain chat data
            _LOGGER.debug("Batch delete failed for %s/%s (%s)", module.key, mid, type(err).__name__)
            results.append({"id": mid, "ok": False, "error": "failed"})
    connection.send_result(msg["id"], {"results": results})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/forward_many",
        vol.Required("module"): str,
        vol.Required("chat_id"): vol.All(str, vol.Length(min=1, max=512)),
        vol.Required("message_ids"): [vol.All(vol.Coerce(str), vol.Length(min=1, max=512))],
        vol.Required("target_module"): str,
        vol.Required("target_chat_id"): vol.All(str, vol.Length(min=1, max=512)),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_forward_many(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Forward multiple messages in one chat (max 50), returning per-ID results (F19)."""
    message_ids = _validate_many_ids(msg["message_ids"])
    hub = _hub(hass)
    source = hub.modules.get(msg["module"])
    target = hub.modules.get(msg["target_module"])
    chat_id = msg["chat_id"]
    target_chat_id = msg["target_chat_id"]
    if (
        source is None
        or source.status != STATUS_CONNECTED
        or target is None
        or target.status != STATUS_CONNECTED
        or chat_id.startswith("import_")
        or target_chat_id.startswith("import_")
    ):
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="messenger_forward_unavailable"
        )
    native = source is target and "forward" in source.capabilities
    results: list[dict[str, Any]] = []
    for mid in message_ids:
        try:
            _check_forwardable(hub, source.key, chat_id, mid)
            if native:
                sent = await asyncio.wait_for(
                    source.async_forward_message(chat_id, mid, target_chat_id), 30
                )
            else:
                sent = await asyncio.wait_for(
                    _send_forward_copy(hub, source, target, chat_id, mid, target_chat_id),
                    180,
                )
            if sent and sent.get("id") is not None:
                hub.emit({"type": "sent", "module": target.key, "message": sent})
            results.append({"id": mid, "ok": True})
        except MessageForwardNotAllowed:
            results.append({"id": mid, "ok": False, "error": "not_allowed"})
        except Exception as err:  # noqa: BLE001 - gateway responses may contain chat data
            _LOGGER.debug("Batch forward failed for %s/%s (%s)", source.key, mid, type(err).__name__)
            results.append({"id": mid, "ok": False, "error": "failed"})
    connection.send_result(msg["id"], {"results": results})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/copy_many",
        vol.Required("module"): str,
        vol.Required("chat_id"): vol.All(str, vol.Length(min=1, max=512)),
        vol.Required("message_ids"): [vol.All(vol.Coerce(str), vol.Length(min=1, max=512))],
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_copy_many(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Assemble formatted text for up to 50 archived messages without network calls (F19)."""
    message_ids = _validate_many_ids(msg["message_ids"])
    hub = _hub(hass)
    rows = await hub.archive.async_get_messages_by_ids(msg["module"], msg["chat_id"], message_ids)
    by_id = {str(r["id"]): r for r in rows}
    lines: list[str] = []
    missing: list[str] = []
    for mid in message_ids:
        item = by_id.get(mid)
        if item is None:
            missing.append(mid)
            continue
        sender = str(item.get("sender") or home_text(hass, "transcript_me" if item.get("out") else "call_unknown"))
        ts_val = str(item.get("ts") or "")
        body = str(item.get("text") or "")
        if not body and item.get("media"):
            body = f"[{item['media']}]"
        prefix = f"[{ts_val}] {sender}" if ts_val else sender
        lines.append(f"{prefix}: {body}".strip())
    connection.send_result(
        msg["id"], {"text": "\n".join(lines), "count": len(lines), "missing": missing}
    )


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/reaction_details",
        vol.Required("module"): vol.In(("discord",)),
        vol.Required("chat_id"): vol.All(str, vol.Length(min=1, max=512)),
        vol.Required("message_id"): vol.All(str, vol.Length(min=1, max=512)),
        vol.Optional("emoji"): vol.All(str, vol.Length(min=1, max=128)),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_reaction_details(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Read Discord's current reactions or resolve the senders for one emoji."""
    module = _reaction_module(hass, msg)
    try:
        reactions = await asyncio.wait_for(
            module.async_reaction_details(msg["chat_id"], msg["message_id"], msg.get("emoji")),
            30,
        )
    except Exception as err:  # gateway error bodies can contain chat data
        _LOGGER.debug("Reaction details failed for %s (%s)", module.key, type(err).__name__)
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="messenger_reaction_details_failed"
        ) from err
    connection.send_result(msg["id"], reactions.to_dict())


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/poll_reactions",
        vol.Required("module"): vol.In(("telegram",)),
        vol.Required("chat_id"): vol.All(str, vol.Length(min=1, max=512)),
        vol.Required("message_ids"): vol.All(
            [vol.All(int, vol.Range(min=1, max=2**31 - 1))],
            vol.Length(min=1, max=40),
        ),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_poll_reactions(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Refresh Telegram reactions only for the card's visible messages."""
    module = _reaction_module(hass, msg)
    try:
        reactions = await asyncio.wait_for(
            module.async_poll_reactions(msg["chat_id"], msg["message_ids"]), 15
        )
    except Exception as err:  # gateway error bodies can contain chat data
        _LOGGER.debug(
            "Reaction refresh failed for %s (%s)", module.key, type(err).__name__
        )
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="messenger_reaction_details_failed",
        ) from err
    snapshots = {
        str(message_id): state.to_dict() for message_id, state in reactions.items()
    }
    connection.send_result(msg["id"], snapshots)


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/search",
        vol.Required("module"): str,
        vol.Required("chat_id"): str,
        vol.Required("query"): vol.All(str, vol.Strip, vol.Length(min=2, max=100)),
        vol.Optional("limit", default=50): vol.All(int, vol.Range(min=1, max=100)),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_search(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Search the messages of one chat (live + SQLite archive), newest first."""
    hub = _hub(hass)
    mod_name = msg["module"]
    chat_id = msg["chat_id"]
    query = msg["query"]
    limit = msg["limit"]
    live: list[dict[str, Any]] = []
    if mod_name in hub.modules and not str(chat_id).startswith("import_"):
        module = hub.get(mod_name)
        live = await asyncio.wait_for(module.async_search(chat_id, query, limit), 60)
        await hub.async_attach_contacts(live)
    archived = await hub.archive.async_search(query, module=mod_name, chat_id=chat_id, limit=limit)
    seen = {deletion_id(mod_name, m["id"]) for m in live}
    archived = [m for m in archived if deletion_id(mod_name, m["id"]) not in seen]
    await hub.async_recheck_archive(archived)
    merged = live + archived
    merged = [hub.visible_message(m, remember=True) for m in merged]
    merged = [m for m in merged if not m.get("deleted")]
    merged.sort(key=lambda m: message_timestamp(m.get("ts")), reverse=True)
    connection.send_result(msg["id"], {"messages": merged[:limit]})


def _parse_search_before(
    raw_before: float | str | None,
) -> tuple[float, str, str, str] | float | None:
    """Parse a search_all before cursor (composite cursor or timestamp)."""
    if raw_before is None:
        return None
    if isinstance(raw_before, str) and "|" in raw_before:
        parts = raw_before.split("|", 3)
        if len(parts) == 4:
            return (message_timestamp(parts[0]), parts[1], parts[2], parts[3])
    return message_timestamp(raw_before)


def _search_sort_key(message: dict[str, Any]) -> tuple[float, str, str, str]:
    """Deterministic descending sort key for search_all results."""
    return (
        message_timestamp(message.get("ts")),
        str(message.get("module") or ""),
        str(message.get("chat_id") or ""),
        str(message.get("id") or ""),
    )


def _format_search_hit(
    message: dict[str, Any], query: str, kind: str
) -> dict[str, Any]:
    """Format a normalized global search hit without any HTML."""
    hit: dict[str, Any] = {
        "module": str(message.get("module") or ""),
        "chat_id": str(message.get("chat_id") or ""),
        "chat_name": str(
            message.get("chat_name") or message.get("chat_id") or ""
        ),
        "message_id": message.get("id"),
        "ts": message.get("ts"),
        "sender": str(message.get("sender") or ""),
        "kind": kind,
        "snippet": build_search_snippet(message, query),
    }
    for field in ("media", "file", "link", "links", "anchor"):
        if message.get(field) is not None:
            hit[field] = message[field]
    return hit


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/search_all",
        vol.Required("query"): vol.All(str, vol.Strip, vol.Length(min=2, max=100)),
        vol.Optional("kinds"): vol.All(cv.ensure_list, [vol.In(SEARCH_ALL_KINDS)]),
        vol.Optional("modules"): vol.All(cv.ensure_list, [str]),
        vol.Optional("limit", default=30): vol.All(int, vol.Range(min=1, max=100)),
        vol.Optional("before"): vol.Any(
            float, int, vol.All(str, vol.Length(min=1, max=240))
        ),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_search_all(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Search across all enabled messenger modules and the SQLite archive in parallel."""
    hub = _hub(hass)
    query: str = msg["query"]
    limit: int = msg["limit"]
    wanted_kinds = set(msg.get("kinds") or ())
    requested_modules: list[str] = list(
        dict.fromkeys(str(m) for m in (msg.get("modules") or []) if m)
    )
    before_cursor = _parse_search_before(msg.get("before"))
    before_ts: float | None = (
        before_cursor[0] if isinstance(before_cursor, tuple) else before_cursor
    )
    # Fetch enough items per source to cover filtering and paging cleanly
    fetch_limit = min(200, max(limit * 3, 60))

    live_targets: list[tuple[str, MessengerModule]] = []
    errors: dict[str, str] = {}
    if requested_modules:
        for mod_name in requested_modules:
            if mod_name in hub.modules:
                module = hub.modules[mod_name]
                if module.status == STATUS_CONNECTED:
                    live_targets.append((mod_name, module))
                else:
                    errors[mod_name] = module.status or "not_connected"
    else:
        for mod_name, module in hub.modules.items():
            if module.status == STATUS_CONNECTED:
                live_targets.append((mod_name, module))

    async def _run_module(
        mod_name: str, module: MessengerModule
    ) -> list[dict[str, Any]]:
        return await asyncio.wait_for(
            module.async_search_all(query, fetch_limit, before=before_ts),
            timeout=SEARCH_ALL_MODULE_TIMEOUT,
        )

    tasks: list[Awaitable[list[dict[str, Any]]]] = [
        _run_module(mod_name, module) for mod_name, module in live_targets
    ]
    archive_coro = hub.archive.async_search(
        query,
        modules=requested_modules or None,
        limit=fetch_limit,
        before=before_ts,
    )
    results = await asyncio.gather(*tasks, archive_coro, return_exceptions=True)

    live_hits: list[dict[str, Any]] = []
    for (mod_name, _module), res in zip(live_targets, results[:-1], strict=True):
        if isinstance(res, TimeoutError):
            errors[mod_name] = "timeout"
        elif isinstance(res, Exception):
            errors[mod_name] = str(res) or type(res).__name__
        else:
            live_hits.extend(cast(list[dict[str, Any]], res))

    archive_res = results[-1]
    archived_hits: list[dict[str, Any]] = []
    if isinstance(archive_res, Exception):
        errors["archive"] = str(archive_res) or type(archive_res).__name__
    else:
        archived_hits = cast(list[dict[str, Any]], archive_res)

    seen = {
        (
            str(m.get("module") or ""),
            str(m.get("chat_id") or ""),
            deletion_id(str(m.get("module") or ""), m["id"]),
        )
        for m in live_hits
        if m.get("id") is not None
    }
    archived_only = [
        m
        for m in archived_hits
        if m.get("id") is not None
        and (
            str(m.get("module") or ""),
            str(m.get("chat_id") or ""),
            deletion_id(str(m.get("module") or ""), m["id"]),
        )
        not in seen
    ]
    await hub.async_recheck_archive(archived_only)

    viewer_id = str(getattr(connection.user, "id", "") or "")
    filtered: list[tuple[dict[str, Any], str]] = []
    for raw in live_hits + archived_only:
        owner = raw.get("owner")
        if owner is not None and str(owner) != viewer_id:
            continue
        vis = hub.visible_message(raw, remember=True)
        if vis.get("deleted"):
            continue
        kind = classify_message_kind(vis)
        if wanted_kinds and kind not in wanted_kinds:
            continue
        if before_cursor is not None:
            key = _search_sort_key(vis)
            if isinstance(before_cursor, tuple):
                if key >= before_cursor:
                    continue
            elif key[0] >= before_cursor:
                continue
        filtered.append((vis, kind))

    filtered.sort(key=lambda pair: _search_sort_key(pair[0]), reverse=True)
    has_more = len(filtered) > limit
    page = filtered[:limit]
    formatted = [_format_search_hit(item, query, kind) for item, kind in page]
    next_before: str | None = None
    if has_more and page:
        last_key = _search_sort_key(page[-1][0])
        next_before = f"{last_key[0]}|{last_key[1]}|{last_key[2]}|{last_key[3]}"

    connection.send_result(
        msg["id"],
        {
            "messages": formatted,
            "has_more": has_more,
            "next_before": next_before,
            "errors": errors,
        },
    )


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/media",
        vol.Required("module"): str,
        vol.Required("chat_id"): str,
        vol.Required("kind"): vol.In(MEDIA_KINDS),
        vol.Optional("limit", default=60): vol.All(int, vol.Range(min=1, max=100)),
        vol.Optional("before"): vol.Any(
            vol.All(int, vol.Range(min=1)), vol.All(str, vol.Length(max=200))
        ),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_media(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Photos/videos, files or links of one chat, newest first (v2.21.0)."""
    hub = _hub(hass)
    module = hub.get(msg["module"])
    result = await asyncio.wait_for(
        module.async_list_media(
            msg["chat_id"], msg["kind"], msg["limit"], msg.get("before")
        ),
        60,
    )
    items = [hub.visible_message(m, remember=True) for m in result["items"]]
    result["items"] = [m for m in items if not m.get("deleted")]
    connection.send_result(msg["id"], result)


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/chat_info",
        vol.Required("module"): str,
        vol.Required("chat_id"): str,
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_chat_info(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Return chat metadata, mute/pin state, media counts, and optional members."""
    runtime_data = require_runtime_data(hass)
    hub = runtime_data.messenger_hub
    mod_name = msg["module"]
    chat_id = msg["chat_id"]
    is_import = str(chat_id).startswith("import_")

    module = hub.modules.get(mod_name)
    if module is None and not is_import:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="messenger_module_unavailable"
        )

    info: dict[str, Any] = {
        "name": chat_id,
        "kind": "direct",
        "muted": False,
        "pinned": False,
    }
    if module is not None and not is_import:
        try:
            mod_info = await asyncio.wait_for(module.async_chat_info(chat_id), 15)
            info.update(mod_info)
        except ChatInfoUnsupportedError:
            try:
                chats = await asyncio.wait_for(module.async_list_chats(50), 15)
            except (MessengerError, TimeoutError):
                chats = []
            for chat in chats:
                if str(chat.get("id") or "") == chat_id:
                    info["name"] = str(chat.get("name") or chat_id)
                    info["kind"] = str(chat.get("kind") or "direct")
                    info["muted"] = bool(chat.get("muted"))
                    info["pinned"] = bool(chat.get("pinned"))
                    break

    raw_kind = str(info.get("kind") or "direct").lower()
    if raw_kind in ("user", "bot", "direct"):
        normalized_kind = "direct"
    elif raw_kind in ("group", "channel"):
        normalized_kind = raw_kind
    else:
        normalized_kind = "direct"

    uid = connection.user.id if connection.user is not None else None
    manager = runtime_data.session_manager
    ca_muted = bool(
        manager is not None
        and manager.user_mutes.is_muted(
            uid, MUTE_KIND_CHATS, f"{mod_name}:{chat_id}"
        )
    )
    muted = bool(info.get("muted")) or ca_muted

    counts = await hub.archive.async_chat_counts(mod_name, chat_id)
    if module is not None and not is_import and module.status == STATUS_CONNECTED:
        try:
            recent = await asyncio.wait_for(
                module.async_get_messages(chat_id, 100, None), 10
            )
        except (MessengerError, HomeAssistantError, TimeoutError):
            recent = []
        if recent:
            live_counts = {"media": 0, "documents": 0, "links": 0}
            for item in recent:
                if item.get("deleted"):
                    continue
                k = classify_message_kind(item)
                if k == "media":
                    live_counts["media"] += 1
                elif k == "document":
                    live_counts["documents"] += 1
                elif k == "link":
                    live_counts["links"] += 1
            for k in ("media", "documents", "links"):
                counts[k] = max(counts[k], live_counts[k])

    result: dict[str, Any] = {
        "name": str(info.get("name") or chat_id),
        "kind": normalized_kind,
        "muted": muted,
        "pinned": bool(info.get("pinned")),
        "can_manage": bool(info.get("can_manage")),
        "is_admin": bool(info.get("is_admin")),
        "counts": counts,
    }
    for opt in ("avatar", "description"):
        val = info.get(opt)
        if isinstance(val, str) and val.strip():
            result[opt] = val.strip()
    if "members" in info and isinstance(info["members"], list):
        result["members"] = info["members"]
    if (
        module is not None
        and not is_import
        and (options := module.chat_timer_options(chat_id))
    ):
        timer = info.get("chat_timer")
        result["chat_timer"] = timer if isinstance(timer, int) else None
        result["chat_timer_options"] = list(options)

    connection.send_result(msg["id"], result)


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/group_update",
        vol.Required("module"): str,
        vol.Required("chat_id"): str,
        vol.Optional("name"): vol.All(str, vol.Strip, vol.Length(min=1, max=120)),
        vol.Optional("description"): vol.All(str, vol.Length(max=1000)),
        vol.Optional("avatar_base64"): str,
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_group_update(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Update a messenger group's name, description, or avatar."""
    name = msg.get("name")
    description = msg.get("description")
    avatar_b64 = msg.get("avatar_base64")
    if name is None and description is None and not avatar_b64:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="messenger_group_empty_update"
        )
    avatar_bytes: bytes | None = None
    if avatar_b64:
        raw = str(avatar_b64).split(",", 1)[-1]
        try:
            avatar_bytes = base64.b64decode(raw, validate=True)
        except (binascii.Error, ValueError) as err:
            raise MessengerError("invalid_avatar") from err
        if len(avatar_bytes) > MESSENGER_UPLOAD_MAX_BYTES:
            raise MessengerError("avatar_too_large")
    module = _hub(hass).get(msg["module"])
    res = await asyncio.wait_for(
        module.async_group_update(
            msg["chat_id"],
            name=name,
            description=description,
            avatar=avatar_bytes,
        ),
        30,
    )
    connection.send_result(msg["id"], {"updated": res})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/group_members",
        vol.Required("module"): str,
        vol.Required("chat_id"): str,
        vol.Required("action"): vol.In(["add", "remove"]),
        vol.Required("member_ids"): vol.All(
            cv.ensure_list, [vol.All(str, vol.Strip, vol.Length(min=1, max=200))], vol.Length(min=1, max=50)
        ),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_group_members(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Add or remove members in a messenger group."""
    module = _hub(hass).get(msg["module"])
    res = await asyncio.wait_for(
        module.async_group_members(msg["chat_id"], msg["action"], msg["member_ids"]),
        30,
    )
    connection.send_result(msg["id"], res)


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/group_admin",
        vol.Required("module"): str,
        vol.Required("chat_id"): str,
        vol.Required("member_id"): vol.All(str, vol.Strip, vol.Length(min=1, max=200)),
        vol.Required("admin"): bool,
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_group_admin(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Promote or demote a group admin."""
    module = _hub(hass).get(msg["module"])
    res = await asyncio.wait_for(
        module.async_group_admin(msg["chat_id"], msg["member_id"], msg["admin"]),
        30,
    )
    connection.send_result(msg["id"], res)


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/group_member_tag",
        vol.Required("module"): vol.All(str, vol.Length(min=1, max=32)),
        vol.Required("chat_id"): vol.All(str, vol.Length(min=1, max=160)),
        vol.Required("member_id"): vol.All(
            str, vol.Strip, vol.Length(min=1, max=200)
        ),
        vol.Required("tag"): vol.All(str, vol.Strip, vol.Length(max=32)),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_group_member_tag(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Set or clear a member tag/title in a group (F22)."""
    hub = _hub(hass)
    module = hub.get(msg["module"])
    if "member_tags" not in module.capabilities:
        raise MemberTagUnsupportedError(f"{module.name} does not support member tags")
    res = await asyncio.wait_for(
        module.async_set_member_tag(msg["chat_id"], msg["member_id"], msg["tag"]),
        30,
    )
    tag_val = str(res.get("tag", msg["tag"]))
    now_ms = int(time.time() * 1000)
    ge = group_event_dict(
        "member_tag_changed",
        target=msg["member_id"],
        value=tag_val,
    )
    sys_msg = MessengerMessage(
        module=module.key,
        chat_id=msg["chat_id"],
        id=f"tag_{now_ms}_{msg['member_id']}",
        text="",
        ts=datetime.now(UTC).isoformat(),
        out=True,
        sort=now_ms,
        cursor=int(now_ms / 1000),
        anchor=int(now_ms / 1000),
        group_event=ge,
    ).to_dict()
    hub.emit({"type": "message", "module": module.key, "message": sys_msg})
    connection.send_result(msg["id"], res)


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/group_create",
        vol.Required("module"): str,
        vol.Required("name"): vol.All(str, vol.Strip, vol.Length(min=1, max=120)),
        vol.Required("member_ids"): vol.All(
            cv.ensure_list,
            [vol.All(str, vol.Strip, vol.Length(min=1, max=200))],
            vol.Length(min=1, max=50),
        ),
        vol.Optional("description"): vol.Any(
            None, vol.All(str, vol.Strip, vol.Length(max=1000))
        ),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_group_create(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Create a new messenger group (F18)."""
    module = _hub(hass).get(msg["module"])
    if "group_create" not in module.capabilities:
        raise GroupCreateUnsupportedError(
            f"{module.name} does not support group creation"
        )
    desc = msg.get("description")
    if desc == "":
        desc = None
    res = await asyncio.wait_for(
        module.async_group_create(
            msg["name"],
            msg["member_ids"],
            description=desc,
        ),
        30,
    )
    connection.send_result(msg["id"], res)


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/chat_timer_set",
        vol.Required("module"): vol.All(str, vol.Length(min=1, max=32)),
        vol.Required("chat_id"): vol.All(str, vol.Length(min=1, max=160)),
        vol.Required("seconds"): vol.All(
            vol.Coerce(int), vol.In(DISAPPEARING_TIMER_SECONDS)
        ),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_chat_timer_set(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Set or disable disappearing messages timer for a chat (F20)."""
    hub = _hub(hass)
    module = hub.get(msg["module"])
    if "disappearing" not in module.capabilities:
        raise DisappearingUnsupportedError(
            f"{module.name} does not support disappearing messages"
        )
    res = await asyncio.wait_for(
        module.async_set_chat_timer(msg["chat_id"], msg["seconds"]),
        15,
    )
    hub.emit(
        {
            "type": "group_changed",
            "module": module.key,
            "chat_id": msg["chat_id"],
            "chat_timer": res.get("seconds", msg["seconds"]),
        }
    )
    connection.send_result(msg["id"], res)


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/chat_timer_get",
        vol.Required("module"): vol.All(str, vol.Length(min=1, max=32)),
        vol.Required("chat_id"): vol.All(str, vol.Length(min=1, max=160)),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_chat_timer_get(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Read the current disappearing messages timer for a chat (F20)."""
    module = _hub(hass).get(msg["module"])
    chat_timer: int | None = None
    try:
        info = await asyncio.wait_for(module.async_chat_info(msg["chat_id"]), 15)
        raw_timer = info.get("chat_timer")
        if isinstance(raw_timer, int) and raw_timer >= 0:
            chat_timer = raw_timer
    except ChatInfoUnsupportedError:
        chat_timer = None
    connection.send_result(
        msg["id"],
        {
            "chat_id": msg["chat_id"],
            "seconds": chat_timer,
            "supported": "disappearing" in module.capabilities,
            "allowed_seconds": list(module.chat_timer_options(msg["chat_id"])),
        },
    )


@ws_decorators.websocket_command(
    {vol.Required("type"): "chatassistant/messenger/calls"}
)
@ws_decorators.require_admin
@callback
def ws_calls(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Return the messenger calls ringing right now (F23)."""
    connection.send_result(msg["id"], {"calls": _hub(hass).calls})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/call_reject",
        vol.Required("module"): vol.All(str, vol.Length(min=1, max=32)),
        vol.Required("call_id"): vol.All(str, vol.Length(min=1, max=200)),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_call_reject(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Reject a ringing messenger call (F23)."""
    module = _hub(hass).get(msg["module"])
    await asyncio.wait_for(module.async_reject_call(msg["call_id"]), 15)
    connection.send_result(msg["id"])


@ws_decorators.websocket_command(
    {vol.Required("type"): "chatassistant/messenger/status_list"}
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_status_list(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Return the status updates of all messengers that have them (F21)."""
    items: list[dict[str, Any]] = []
    errors: list[str] = []

    async def load(module: MessengerModule) -> None:
        try:
            rows = await asyncio.wait_for(module.async_list_status(), 30)
        except Exception as err:  # noqa: BLE001 - one module must not hide the others
            _LOGGER.debug("Status of %s failed (%s)", module.key, type(err).__name__)
            errors.append(module.key)
            return
        items.extend({**row, "module": module.key} for row in rows)

    await asyncio.gather(
        *(
            load(module)
            for module in _hub(hass).modules.values()
            if module.status == STATUS_CONNECTED and "status" in module.capabilities
        )
    )
    items.sort(key=lambda item: str(item["ts"]), reverse=True)
    connection.send_result(msg["id"], {"items": items, "errors": sorted(errors)})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/status_send",
        vol.Required("module"): vol.All(str, vol.Length(min=1, max=32)),
        vol.Required("text"): vol.All(str, vol.Strip, vol.Length(min=1, max=700)),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_status_send(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Publish a text status; photos use the upload view (F21)."""
    module = _hub(hass).get(msg["module"])
    if "status_text" not in module.capabilities:
        raise StatusUnsupportedError
    await asyncio.wait_for(module.async_send_status(msg["text"], None), 120)
    connection.send_result(msg["id"])


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/status_delete",
        vol.Required("module"): vol.All(str, vol.Length(min=1, max=32)),
        vol.Required("status_id"): vol.All(str, vol.Length(min=1, max=255)),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_status_delete(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Take back an own status update (F21)."""
    module = _hub(hass).get(msg["module"])
    try:
        await asyncio.wait_for(module.async_delete_status(msg["status_id"]), 30)
    except MessageDeleteNotAllowed as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="messenger_delete_not_allowed"
        ) from err
    connection.send_result(msg["id"])


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/group_leave",
        vol.Required("module"): str,
        vol.Required("chat_id"): str,
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_group_leave(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Leave a messenger group."""
    module = _hub(hass).get(msg["module"])
    await asyncio.wait_for(module.async_group_leave(msg["chat_id"]), 30)
    connection.send_result(msg["id"], {"left": True})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/poll_create",
        vol.Required("module"): str,
        vol.Required("chat_id"): str,
        vol.Required("question"): vol.All(str, vol.Strip, vol.Length(min=1, max=300)),
        vol.Required("options"): vol.All(
            cv.ensure_list,
            [vol.All(str, vol.Strip, vol.Length(min=1, max=120))],
            vol.Length(min=2, max=12),
        ),
        vol.Optional("multiple_answers", default=False): bool,
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_poll_create(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Create a poll in a messenger chat."""
    hub = _hub(hass)
    module = hub.get(msg["module"])
    created = await asyncio.wait_for(
        module.async_create_poll(
            msg["chat_id"],
            msg["question"],
            msg["options"],
            multiple_answers=msg["multiple_answers"],
        ),
        30,
    )
    if hub.archive.enabled and created.get("id") is not None:
        await hub.archive.async_record(created)
    connection.send_result(msg["id"], {"message": hub.visible_message(created)})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/poll_vote",
        vol.Required("module"): str,
        vol.Required("chat_id"): str,
        vol.Required("message_id"): vol.Any(int, vol.All(str, vol.Length(min=1, max=200))),
        vol.Required("option_ids"): vol.All(
            cv.ensure_list,
            [vol.Any(int, vol.All(str, vol.Length(min=1, max=120)))],
            vol.Length(min=1, max=12),
        ),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_poll_vote(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Vote on an existing poll in a messenger chat."""
    module = _hub(hass).get(msg["module"])
    option_ids = [str(oid) for oid in msg["option_ids"]]
    res = await asyncio.wait_for(
        module.async_vote_poll(msg["chat_id"], str(msg["message_id"]), option_ids),
        30,
    )
    connection.send_result(msg["id"], res)


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/mark_read",
        vol.Required("module"): str,
        vol.Required("chat_id"): str,
    }
)
@_admin_or_child
@ws_decorators.async_response
@_messenger_errors
async def ws_mark_read(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Mark a chat as read unless read receipts are suppressed for privacy."""
    manager = require_runtime_data(hass).session_manager
    module = _hub(hass).get(msg["module"])
    # Without receipts nothing goes to the sender; a local marker instead (v2.56.1)
    await async_mark_read(hass, module, msg["chat_id"])
    connection.send_result(
        msg["id"], {"suppressed": not manager.messenger_send_read_receipts}
    )


@ws_decorators.websocket_command(
    {vol.Required("type"): "chatassistant/messenger/qr", vol.Required("module"): str}
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_qr(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Return the pairing QR code of a module (data URL) while pairing."""
    module = _hub(hass).get(msg["module"])
    qr = await asyncio.wait_for(module.async_get_qr(), 20)
    connection.send_result(msg["id"], {"qr": qr})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/restart_pairing",
        vol.Required("module"): str,
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_restart_pairing(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Start pairing again after the QR code ran out (never automatically)."""
    module = _hub(hass).get(msg["module"])
    if module.error != QR_EXPIRED:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="messenger_pairing_not_expired",
        )
    try:
        await asyncio.wait_for(module.async_restart_pairing(), 20)
    except MessengerError as err:
        # The gateway's answer may hold addresses: log only its kind
        _LOGGER.warning(
            "Restarting the %s pairing failed: %s", msg["module"], error_summary(err)
        )
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="messenger_pairing_restart_failed",
        ) from err
    connection.send_result(msg["id"])


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/contacts",
        vol.Required("module"): str,
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_contacts(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Return contacts a new chat can be started with (v2.75.9)."""
    module = _hub(hass).get(msg["module"])
    contacts = await asyncio.wait_for(module.async_list_contacts(), 15)
    connection.send_result(msg["id"], {"contacts": contacts})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/new_chat",
        vol.Required("module"): str,
        vol.Required("address"): vol.All(str, vol.Strip, vol.Length(min=3, max=255)),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_new_chat(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Start a chat with a phone number."""
    module = _hub(hass).get(msg["module"])
    chat = await asyncio.wait_for(module.async_open_chat(msg["address"]), 30)
    connection.send_result(msg["id"], {"chat": chat})


@ws_decorators.websocket_command(
    {vol.Required("type"): "chatassistant/messenger/subscribe_unread"}
)
@_admin_or_child
@callback
def ws_subscribe_unread(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Stream only changes to this user's unread total."""
    _subscribe_total(hass, connection, msg, _hub(hass).unread.subscribe)


@ws_decorators.websocket_command(
    {vol.Required("type"): "chatassistant/messenger/subscribe"}
)
@_admin_or_child
@callback
def ws_subscribe(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Stream messenger messages, activity, read receipts and module status."""

    @callback
    def forward(event: dict[str, Any]) -> None:
        connection.send_message(event_message(msg["id"], event))

    @callback
    def forward_archived(user_id: str, event: dict[str, Any]) -> None:
        if user_id == connection.user.id:
            forward(event)

    remove = [
        async_dispatcher_connect(hass, SIGNAL_MESSENGER_EVENT, forward),
        async_dispatcher_connect(hass, SIGNAL_ARCHIVED_CHATS, forward_archived),
    ]

    @callback
    def unsubscribe() -> None:
        for unsub in remove:
            unsub()

    connection.subscriptions[msg["id"]] = unsubscribe
    connection.send_result(msg["id"])


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/archived_chats/set",
        vol.Required("module"): vol.All(str, vol.Length(min=1, max=50)),
        vol.Required("chat_id"): vol.All(vol.Coerce(str), vol.Length(min=1, max=512)),
        vol.Required("archived"): bool,
        vol.Optional("name", default=""): vol.All(str, vol.Length(max=200)),
        vol.Optional("kind", default="user"): vol.All(str, vol.Length(max=20)),
    }
)
@ws_decorators.require_admin
@callback
def ws_archived_chats_set(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Move a chat into or out of this user's archive, only in ChatAssistant."""
    runtime_data = get_runtime_data(hass)
    if runtime_data is None or runtime_data.archived_chats is None:
        connection.send_error(msg["id"], "not_loaded", "ChatAssistant is not loaded")
        return
    store, uid = runtime_data.archived_chats, connection.user.id
    if msg["archived"]:
        store.archive(uid, msg["module"], msg["chat_id"], msg["name"], msg["kind"])
    else:
        store.unarchive(uid, msg["module"], msg["chat_id"])
    connection.send_result(msg["id"], {"archived": msg["archived"]})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/typing",
        vol.Required("module"): str,
        vol.Required("chat_id"): vol.All(str, vol.Length(min=1, max=255)),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
async def ws_typing(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Send an optional typing indicator without transmitting draft text."""
    hub = _hub(hass)
    module = hub.modules.get(msg["module"])
    sent = False
    if module is not None:
        try:
            sent = await hub.async_send_typing(module, msg["chat_id"])
        except Exception as err:  # noqa: BLE001 - optional gateway request
            _LOGGER.debug(
                "Could not send %s typing indicator: %s", module.key, type(err).__name__
            )
    connection.send_result(msg["id"], {"sent": sent})


def _scheduled(hass: HomeAssistant) -> ScheduledMessages:
    return require_runtime_data(hass).scheduled


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/schedule",
        vol.Required("module"): str,
        vol.Required("chat_id"): str,
        vol.Optional("chat_name", default=""): vol.All(str, vol.Length(max=200)),
        vol.Required("text"): vol.All(str, vol.Strip, vol.Length(min=1, max=MAX_TEXT)),
        vol.Required("due"): cv.datetime,
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_schedule(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Plan a text message for later (v2.24.0)."""
    _hub(hass).get(msg["module"])  # the module has to be switched on
    try:
        item = _scheduled(hass).add(
            msg["module"], msg["chat_id"], msg["chat_name"], msg["text"], msg["due"],
            connection.user.id,
        )
    except ValueError as err:
        text = "Time is in the past" if str(err) == "past" else "Too many scheduled messages"
        connection.send_error(msg["id"], str(err), text)
        return
    connection.send_result(msg["id"], {"item": item})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/scheduled",
        vol.Optional("module"): str,
        vol.Optional("chat_id"): str,
    }
)
@ws_decorators.require_admin
@callback
def ws_scheduled(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Pending and failed scheduled messages, soonest first."""
    connection.send_result(
        msg["id"], {"items": _scheduled(hass).items(msg.get("module"), msg.get("chat_id"))}
    )


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/schedule_update",
        vol.Required("schedule_id"): str,
        vol.Optional("action", default="update"): vol.In(["update", "cancel", "send_now"]),
        vol.Optional("text"): vol.All(str, vol.Strip, vol.Length(min=1, max=MAX_TEXT)),
        vol.Optional("due"): cv.datetime,
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_schedule_update(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Change, cancel or send a scheduled message now."""
    scheduled = _scheduled(hass)
    try:
        if msg["action"] == "cancel":
            if not scheduled.cancel(msg["schedule_id"]):
                raise KeyError(msg["schedule_id"])
            connection.send_result(msg["id"], {"item": None})
            return
        if msg["action"] == "send_now":
            item = await scheduled.async_send_now(msg["schedule_id"])
        else:
            item = scheduled.update(msg["schedule_id"], msg.get("text"), msg.get("due"))
    except KeyError:
        connection.send_error(msg["id"], "not_found", "Scheduled message not found")
        return
    except ValueError:
        connection.send_error(msg["id"], "past", "Time is in the past")
        return
    connection.send_result(msg["id"], {"item": item})


@ws_decorators.websocket_command(
    {vol.Required("type"): "chatassistant/messenger/archive/stats"}
)
@ws_decorators.require_admin
@ws_decorators.async_response
async def ws_archive_stats(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Return SQLite message archive counts and size (v2.43.0)."""
    connection.send_result(msg["id"], await _hub(hass).archive.async_stats())


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/archive/chats",
        vol.Optional("module"): str,
        vol.Optional("limit", default=100): vol.All(int, vol.Range(min=1, max=500)),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
async def ws_archive_chats(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """List archived and imported chats (v2.43.0)."""
    chats = await _hub(hass).archive.async_list_chats(msg.get("module"), msg["limit"])
    connection.send_result(msg["id"], {"chats": chats})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/archive/search",
        vol.Required("query"): vol.All(str, vol.Strip, vol.Length(min=2, max=100)),
        vol.Optional("module"): str,
        vol.Optional("chat_id"): str,
        vol.Optional("limit", default=50): vol.All(int, vol.Range(min=1, max=200)),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
async def ws_archive_search(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Search across all chats in the SQLite message archive (v2.43.0)."""
    hub = _hub(hass)
    hits = await hub.archive.async_search(
        msg["query"],
        module=msg.get("module"),
        chat_id=msg.get("chat_id"),
        limit=msg["limit"],
    )
    await hub.async_recheck_archive(hits)
    connection.send_result(msg["id"], {"messages": [
        m for m in hits if not hub.is_deleted(m["module"], m["chat_id"], m["id"])
    ]})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/archive/import_whatsapp",
        vol.Required("filename"): vol.All(str, vol.Length(min=1, max=200)),
        vol.Required("content_base64"): str,
        vol.Optional("chat_id", default=""): str,
        vol.Optional("chat_name", default=""): str,
        vol.Optional("self_names", default=list): [str],
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_messenger_errors
async def ws_archive_import_whatsapp(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Import a WhatsApp .txt or .zip chat export into SQLite (v2.43.0)."""
    try:
        res = await _hub(hass).archive.async_import_whatsapp(
            msg["content_base64"],
            msg["filename"],
            chat_id=msg.get("chat_id") or "",
            chat_name=msg.get("chat_name") or "",
            self_names=msg.get("self_names") or [],
        )
    except ValueError as err:
        connection.send_error(msg["id"], "invalid_export", str(err))
        return
    connection.send_result(msg["id"], res)


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/archive/clear",
        vol.Optional("module"): str,
        vol.Optional("chat_id"): str,
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
async def ws_archive_clear(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Clear archived SQLite messages (v2.43.0)."""
    deleted = await _hub(hass).archive.async_clear(msg.get("module"), msg.get("chat_id"))
    connection.send_result(msg["id"], {"deleted": deleted})


@callback
@ws_decorators.websocket_command({vol.Required("type"): "chatassistant/read/info"})
@ws_decorators.require_admin
@callback
def ws_read_info(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Read-aloud settings and speakers for the card (v2.58.0)."""
    options = read_options(hass)
    targets = []
    for entity_id in options["targets"]:
        state = hass.states.get(entity_id)
        if state is None:
            continue
        targets.append(
            {
                "entity_id": entity_id,
                "name": str(state.attributes.get("friendly_name") or entity_id),
                "echo": is_echo(hass, entity_id),
            }
        )
    connection.send_result(
        msg["id"],
        {
            "engine": tts_engine(hass, options["engine"]),
            "language": tts_language(hass),
            "long": options["long"],
            "sender": options["sender"],
            "skip_muted": options["skip_muted"],
            "targets": targets,
        },
    )


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/read/speak",
        vol.Required("target"): str,
        vol.Required("texts"): vol.All(
            [vol.All(str, vol.Length(max=MAX_TEXT_CHARS))], vol.Length(min=1, max=MAX_TEXTS)
        ),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
async def ws_read_speak(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Speak what the card built on one of the configured speakers."""
    options = read_options(hass)
    target = msg["target"]
    if target not in options["targets"]:
        connection.send_error(msg["id"], "not_allowed", "Speaker not configured")
        return
    try:
        check_target(hass, target)
        check_quiet(options)
    except HomeAssistantError as err:
        connection.send_error(msg["id"], "read_refused", await async_error_text(hass, err))
        return
    hass.async_create_background_task(
        _async_speak_logged(hass, target, msg["texts"], options["engine"]),
        name="chatassistant_read_speak",
    )
    connection.send_result(msg["id"], {"started": True})


async def _async_speak_logged(
    hass: HomeAssistant, target: str, texts: list[str], engine: str
) -> None:
    try:
        await async_speak(hass, target, texts, engine)
    except HomeAssistantError as err:
        _LOGGER.warning("Read aloud on %s failed: %s", target, err)


def async_setup_messenger_websocket(hass: HomeAssistant) -> None:
    """Register the messenger commands."""
    for command in (
        ws_modules,
        ws_chats,
        ws_messages,
        ws_send,
        ws_send_once_text,
        ws_send_location,
        ws_send_contact,
        ws_send_sticker,
        ws_participants,
        ws_star,
        ws_unstar,
        ws_starred_list,
        ws_archived_chats_set,
        ws_link_preview,
        ws_react,
        ws_edit,
        ws_delete_for_all,
        ws_delete_many,
        ws_forward,
        ws_forward_many,
        ws_copy_many,
        ws_reaction_details,
        ws_poll_reactions,
        ws_search,
        ws_search_all,
        ws_chat_info,
        ws_chat_timer_get,
        ws_chat_timer_set,
        ws_calls,
        ws_call_reject,
        ws_status_list,
        ws_status_send,
        ws_status_delete,
        ws_group_create,
        ws_group_update,
        ws_group_members,
        ws_group_admin,
        ws_group_member_tag,
        ws_group_leave,
        ws_poll_create,
        ws_poll_vote,
        ws_media,
        ws_mark_read,
        ws_qr,
        ws_restart_pairing,
        ws_new_chat,
        ws_contacts,
        ws_subscribe,
        ws_subscribe_unread,
        ws_typing,
        ws_schedule,
        ws_scheduled,
        ws_schedule_update,
        ws_archive_stats,
        ws_archive_chats,
        ws_archive_search,
        ws_archive_import_whatsapp,
        ws_archive_clear,
        ws_read_info,
        ws_read_speak,
    ):
        async_register_command(hass, command)
