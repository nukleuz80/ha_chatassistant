"""Telegram as the user's own account (like the phone app), via Telethon."""
from __future__ import annotations

import asyncio
from collections import OrderedDict
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from hashlib import blake2s
import io
import logging
from time import monotonic
from typing import TYPE_CHECKING, Any, Protocol, cast

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from ..const import (
    MESSENGER_MEDIA_MAX_BYTES,
    TELEGRAM_SESSION_STORE_KEY,
    TELEGRAM_SESSION_STORE_VERSION,
)
from ..texts import home_text
from . import check_action_allowed
from .base import (
    CALL_RING_SECONDS,
    STATUS_CONNECTED,
    STATUS_ERROR,
    STATUS_STARTING,
    STATUS_STOPPED,
    STATUS_UNAUTHORIZED,
    TGS_MIME,
    CallRejectUnsupportedError,
    ContactCard,
    DisappearingUnsupportedError,
    GroupManagementUnsupportedError,
    MemberTagUnsupportedError,
    MessageDeleteNotAllowed,
    MessageEditNotAllowed,
    MessageForwardNotAllowed,
    MessengerError,
    MessengerMessage,
    MessengerModule,
    MessengerPresence,
    OutgoingMedia,
    ReactionState,
    StatusUnsupportedError,
    animation_kind,
    contact_card,
    contact_from_vcards,
    contact_vcard,
    ephemeral_dict,
    group_event_dict,
    location_dict,
    mention_entry,
    message_window_open,
    messenger_action_error,
    poll_dict,
    reaction_emoji,
    single_message_media,
    telegram_channel,
)
from .media import async_convert_voice

if TYPE_CHECKING:
    from . import MessengerHub

    class _ContactMedia(Protocol):
        """Fields exposed by Telethon's MessageMediaContact."""

        first_name: str
        last_name: str
        vcard: str
        phone_number: str

_LOGGER = logging.getLogger(__name__)

KEY = "telegram"
DEVICE_MODEL = "Home Assistant"
APP_NAME = "ChatAssistant"
DEFAULT_EDIT_WINDOW = 48 * 60 * 60
# Telegram marks media to be seen once with the largest timer
VIEW_ONCE_TTL = 0x7FFFFFFF
STORY_PREFIX = "story:"
STORY_PEERS = 50


def _store(hass: HomeAssistant) -> Store[dict[str, Any]]:
    return Store(hass, TELEGRAM_SESSION_STORE_VERSION, TELEGRAM_SESSION_STORE_KEY)


async def async_load_session(hass: HomeAssistant) -> str:
    """Return the saved Telethon session string ('' if none)."""
    data = await _store(hass).async_load()
    return str((data or {}).get("session", ""))


async def async_save_session(hass: HomeAssistant, session: str) -> None:
    """Persist the Telethon session string in .storage."""
    await _store(hass).async_save({"session": session})


async def async_remove_session(hass: HomeAssistant) -> None:
    """Delete the saved session."""
    await _store(hass).async_remove()


async def async_revoke_session(
    hass: HomeAssistant, session: str, api_id: int, api_hash: str
) -> None:
    """Sign out a saved session while the module is disabled or offline."""
    await async_import_telethon(hass)
    from telethon.errors import UnauthorizedError

    client = _new_client(session, api_id, api_hash)
    try:
        await client.connect()
        if await client.get_me() is not None and not await client.log_out():
            raise MessengerError
    except UnauthorizedError:
        # The server has already invalidated this session.
        return
    finally:
        if client.is_connected():
            await client.disconnect()


async def async_import_telethon(hass: HomeAssistant) -> None:
    """Import Telethon in the executor (first import reads many files)."""

    def _import() -> None:
        import telethon
        import telethon.sessions  # noqa: F401

    await hass.async_add_executor_job(_import)


def _new_client(session: str, api_id: int, api_hash: str) -> Any:
    from telethon import TelegramClient
    from telethon.sessions import StringSession

    return TelegramClient(
        StringSession(session),
        api_id,
        api_hash,
        device_model=DEVICE_MODEL,
        system_version=APP_NAME,
        app_version=APP_NAME,
        receive_updates=True,
        raise_last_call_error=True,
    )


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _presence(status: Any) -> MessengerPresence | None:
    from telethon.tl import types

    if isinstance(status, types.UserStatusOnline) and isinstance(
        status.expires, datetime
    ):
        return MessengerPresence(True, online_until=status.expires)
    if isinstance(status, types.UserStatusOffline):
        return MessengerPresence(False, _iso(status.was_online))
    return None


IMAGE_MIMES = ("image/jpeg", "image/png", "image/webp")


def _image_document(msg: Any) -> bool:
    """A picture sent as file (not compressed) that the card can show."""
    doc = msg.document
    return bool(
        doc is not None
        and not msg.sticker
        and getattr(doc, "mime_type", "") in IMAGE_MIMES
        and (getattr(doc, "size", 0) or 0) <= MESSENGER_MEDIA_MAX_BYTES
    )


def _media_kind(msg: Any) -> str | None:
    if msg.media is None or msg.web_preview is not None:
        # Link previews are shown as a link card, not as an attachment
        return None
    if msg.photo or _image_document(msg):
        return "photo"
    if msg.sticker:
        return "sticker"
    if msg.voice:
        return "voice"
    if msg.video or msg.video_note or msg.gif:
        return "video"
    if msg.audio:
        return "audio"
    if msg.document:
        return "document"
    return "other"


def _link_preview(msg: Any) -> dict[str, Any] | None:
    page = msg.web_preview
    url = getattr(page, "url", None) if page is not None else None
    if not url or not str(url).startswith(("http://", "https://")):
        return None
    return {
        "url": str(url),
        "site": str(getattr(page, "site_name", "") or getattr(page, "display_url", "") or ""),
        "title": str(getattr(page, "title", "") or ""),
        "description": str(getattr(page, "description", "") or "")[:300],
        "image": getattr(page, "photo", None) is not None,
    }


def _text_links(msg: Any) -> list[dict[str, Any]]:
    """Links hidden behind text ("click here"); offsets count UTF-16 units."""
    from telethon.tl import types

    links = []
    for entity in msg.entities or []:
        if isinstance(entity, types.MessageEntityTextUrl) and str(entity.url).startswith(
            ("http://", "https://", "mailto:")
        ):
            links.append({"offset": entity.offset, "length": entity.length, "url": entity.url})
    return links


def _file_info(msg: Any) -> dict[str, Any] | None:
    """Name, size and type of an attachment (not for photos and stickers)."""
    if msg.document is None or msg.sticker or msg.web_preview is not None:
        return None
    file = msg.file
    return {
        "name": str(getattr(file, "name", "") or ""),
        "size": int(getattr(file, "size", 0) or 0),
        "mime": str(getattr(file, "mime_type", "") or ""),
    }


def _reply_id(msg: Any) -> int | None:
    header = getattr(msg, "reply_to", None)
    value = getattr(header, "reply_to_msg_id", None) if header is not None else None
    return int(value) if value else None


def _chat_kind(entity: Any) -> str:
    from telethon.tl import types

    if isinstance(entity, types.User):
        return "bot" if entity.bot else "user"
    if isinstance(entity, types.Channel) and entity.broadcast:
        return "channel"
    return "group"


def _display_name(entity: Any) -> str:
    from telethon import utils

    if entity is None:
        return ""
    return utils.get_display_name(entity) or ""


def _preview(msg: Any) -> str:
    if msg is None:
        return ""
    if msg.action is not None:
        return "ℹ️"
    text = msg.message or ""
    labels = {
        "photo": "📷",
        "sticker": "🙂",
        "voice": "🎤",
        "video": "🎬",
        "audio": "🎵",
        "document": "📎",
        "other": "📎",
    }
    kind = _media_kind(msg)
    if kind:
        return f"{labels[kind]} {text}".strip()
    return text


class TelegramLogin:
    """Interactive login used by the options flow (phone → code → password)."""

    def __init__(self, hass: HomeAssistant, api_id: int, api_hash: str) -> None:
        """Initialize the login helper."""
        self.hass = hass
        self._api_id = api_id
        self._api_hash = api_hash
        self._client: Any = None
        self._phone = ""
        self._phone_code_hash = ""

    async def async_send_code(self, phone: str) -> None:
        """Connect and ask Telegram to send a login code to the app."""
        await async_import_telethon(self.hass)
        self._client = _new_client("", self._api_id, self._api_hash)
        await self._client.connect()
        sent = await self._client.send_code_request(phone)
        self._phone = phone
        self._phone_code_hash = sent.phone_code_hash

    async def async_sign_in_code(self, code: str) -> bool:
        """Sign in with the code; False if a 2FA password is needed."""
        from telethon.errors import PhoneCodeEmptyError, SessionPasswordNeededError

        code = "".join(code.split())
        if not code:
            raise PhoneCodeEmptyError(None)
        try:
            await self._client.sign_in(
                phone=self._phone,
                code=code,
                phone_code_hash=self._phone_code_hash,
            )
        except SessionPasswordNeededError:
            return False
        if not await self._client.is_user_authorized():
            raise PhoneCodeEmptyError(None)
        return True

    async def async_sign_in_password(self, password: str) -> None:
        """Finish the login with the 2FA password."""
        await self._client.sign_in(password=password)
        if not await self._client.is_user_authorized():
            raise MessengerError

    def session_string(self) -> str:
        """Return the authorized session."""
        return str(self._client.session.save())

    async def async_close(self) -> None:
        """Disconnect the temporary client."""
        if self._client is not None:
            client, self._client = self._client, None
            await client.disconnect()


@dataclass(kw_only=True)
class _TelegramMessage(MessengerMessage):
    """Keep Telethon album metadata local to the Telegram adapter."""

    album_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Only expose the opaque grouping key on visible photos."""
        message = super().to_dict()
        if self.album_id and message.get("media") == "photo":
            message["album_id"] = self.album_id
        return message


class TelegramUserModule(MessengerModule):
    """The user's Telegram account."""

    key = KEY
    name = "Telegram"
    capabilities = frozenset(
        {"contact_send", "delete_for_all", "disappearing", "edit", "forward",
         "group_create", "location", "media_send", "member_tags", "mentions",
         "presence", "reactions", "read_receipts", "status", "status_photo",
         "sticker_send", "typing", "view_once", "voice_send"}
    )

    def __init__(
        self,
        hass: HomeAssistant,
        hub: MessengerHub,
        api_id: int,
        api_hash: str,
        session: str,
    ) -> None:
        """Initialize the module."""
        super().__init__()
        self.hass = hass
        self._hub = hub
        self._api_id = api_id
        self._api_hash = api_hash
        self._session = session
        self._connect_lock = asyncio.Lock()
        self._client: Any = None
        self._read_outbox: dict[str, int] = {}
        self._calls: dict[str, Any] = {}
        self._user_id: int | None = None
        self._edit_window = DEFAULT_EDIT_WINDOW
        self._delete_window = 2 * 24 * 60 * 60
        self._delete_private_window: int | None = None
        self._polls: OrderedDict[int, tuple[str, str, dict[str, Any]]] = OrderedDict()

    async def async_start(self) -> None:
        """Connect with the saved session and listen for messages."""
        self.status = STATUS_STARTING
        self.error = None
        if not self._session:
            self.status = STATUS_UNAUTHORIZED
            self.error = "not_logged_in"
            return
        await async_import_telethon(self.hass)
        from telethon.errors import (
            AuthKeyError,
            ServerError,
            TimedOutError,
            UnauthorizedError,
        )

        # The hub owns and cancels this startup task on unload.
        delay = 5
        while True:
            async with self._connect_lock:
                if self.status == STATUS_STOPPED:
                    return
                try:
                    await self._connect()
                except (UnauthorizedError, AuthKeyError):
                    self.status = STATUS_UNAUTHORIZED
                    self.error = "session_expired"
                except (OSError, ServerError, TimedOutError) as err:
                    if self.status != STATUS_ERROR:
                        self.status = STATUS_ERROR
                        self.error = type(err).__name__
                        self._hub.emit({"type": "status", **self.as_dict()})
                finally:
                    if self.status != STATUS_CONNECTED:
                        await self._disconnect()
                if self.status != STATUS_ERROR:
                    return
            await asyncio.sleep(delay)
            delay = min(delay * 2, 300)

    async def _connect(self) -> None:
        """Make one connection attempt with a fresh Telethon client."""
        from telethon import events
        from telethon.tl import functions, types

        self._client = _new_client(self._session, self._api_id, self._api_hash)
        await self._client.connect()
        # get_me distinguishes an expired login from a temporary RPC failure.
        me = await self._client.get_me()
        if me is None:
            self.status = STATUS_UNAUTHORIZED
            self.error = "session_expired"
            return

        self._client.add_event_handler(self._on_new_message, events.NewMessage())
        self._client.add_event_handler(self._on_edit, events.MessageEdited())
        self._client.add_event_handler(self._on_delete, events.MessageDeleted())
        self._client.add_event_handler(self._on_read, events.MessageRead())
        self._client.add_event_handler(self._on_read_inbox, events.MessageRead(inbox=True))
        self._client.add_event_handler(
            self._on_reactions, events.Raw(types=types.UpdateMessageReactions)
        )
        self._client.add_event_handler(
            self._on_poll_update, events.Raw(types=types.UpdateMessagePoll)
        )
        self._client.add_event_handler(
            self._on_phone_call, events.Raw(types=types.UpdatePhoneCall)
        )
        self._user_id = me.id
        self.account_ids = (str(me.id),)
        try:
            config = await asyncio.wait_for(
                self._client(functions.help.GetConfigRequest()), 10
            )
            if isinstance(config.edit_time_limit, int):
                self._edit_window = config.edit_time_limit
            if isinstance(config.revoke_time_limit, int):
                self._delete_window = config.revoke_time_limit
            if isinstance(config.revoke_pm_time_limit, int):
                self._delete_private_window = config.revoke_pm_time_limit
        except Exception as err:  # noqa: BLE001 - MTProto error types vary
            _LOGGER.debug(
                "Could not read the Telegram edit window (%s)", type(err).__name__
            )
        self._client.add_event_handler(
            self._on_activity,
            events.Raw(types=(
                types.UpdateUserTyping, types.UpdateChatUserTyping,
                types.UpdateChannelUserTyping, types.UpdateUserStatus,
            )),
        )
        # Fill the entity cache so chats can be addressed by id
        await self._client.get_dialogs(limit=100)

        session = str(self._client.session.save())
        if session != self._session:
            self._session = session
            await async_save_session(self.hass, session)
        self.status = STATUS_CONNECTED
        self.error = None

    async def _disconnect(self) -> None:
        if self._client is not None:
            client, self._client = self._client, None
            try:
                await client.disconnect()
            except OSError as err:
                _LOGGER.debug("Telegram disconnect failed (%s)", type(err).__name__)

    async def async_logout(self) -> None:
        """Revoke this session without racing a connection attempt."""
        async with self._connect_lock:
            if self._client is not None:
                if not await self._client.log_out():
                    raise MessengerError
                self._client = None
            elif self._session and self.status != STATUS_UNAUTHORIZED:
                await async_revoke_session(
                    self.hass, self._session, self._api_id, self._api_hash
                )
            self._session = ""
            self.status = STATUS_STOPPED

    async def async_stop(self) -> None:
        """Disconnect without signing out."""
        self.status = STATUS_STOPPED
        await self._disconnect()

    @property
    def account_id(self) -> int | None:
        """Bind sharing to the connected Telegram account."""
        return self._user_id if self.status == STATUS_CONNECTED else None

    async def async_child_contacts(self) -> dict[str, str]:
        """Offer saved personal contacts with an existing direct conversation."""
        from telethon.tl.types import User

        contacts = {}
        async for dialog in self._require_client().iter_dialogs(limit=200):
            peer = dialog.entity
            if (
                isinstance(peer, User)
                and peer.contact
                and not (peer.bot or peer.deleted or peer.support or peer.verified)
                and peer.id != self._user_id
                and peer.id > 0
            ):
                contacts[str(peer.id)] = dialog.name or str(peer.id)
        return contacts

    async def async_child_texts(
        self, chat_id: str, limit: int, before: int, text: str | None
    ) -> list[dict[str, Any]]:
        """Use a typed peer and plain text, without parsing links or fetching quotes."""
        from telethon.tl.types import PeerUser

        client = self._require_client()
        peer = PeerUser(int(chat_id))
        if text is not None:
            messages = [
                await client.send_message(
                    peer, text, parse_mode=None, link_preview=False
                )
            ]
        else:
            messages = await client.get_messages(peer, limit=limit, max_id=before)
        return [
            {
                "module": KEY,
                "chat_id": chat_id,
                "id": item.id,
                "text": item.message,
                "out": bool(item.out),
                "ts": _iso(item.date),
                "sort": item.id,
                "cursor": item.id,
            }
            for item in reversed(messages)
            if item.chat_id == peer.user_id
            and (item.out or item.sender_id == peer.user_id)
            and not item.fwd_from
            and not item.media
            and item.message
            and not self._hub.is_deleted(KEY, chat_id, item.id)
        ]

    def _require_client(self) -> Any:
        if self._client is None or self.status != STATUS_CONNECTED:
            raise MessengerError("Telegram is not connected")
        return self._client

    async def _entity(self, chat_id: str) -> Any:
        client = self._require_client()
        try:
            peer = int(chat_id)
        except ValueError as err:
            raise MessengerError("Invalid chat id") from err
        try:
            return await client.get_input_entity(peer)
        except ValueError:
            await client.get_dialogs(limit=200)
            try:
                return await client.get_input_entity(peer)
            except ValueError as err:
                raise MessengerError("Unknown chat") from err

    async def _chat_entity(self, chat_id: str) -> Any:
        """Resolve the full Telegram entity for chat metadata and type checks."""
        peer = await self._entity(chat_id)
        return await self._require_client().get_entity(peer)

    def _reply_dict(self, reply_id: int | None, quoted: Any) -> dict[str, Any] | None:
        if reply_id is None:
            return None
        if quoted is None:
            return {"id": reply_id, "text": "", "sender": ""}
        return {
            "id": reply_id,
            "text": _preview(quoted)[:200],
            "sender": home_text(self.hass, "messenger_you") if quoted.out else _display_name(quoted.sender),
        }

    def _message(
        self, msg: Any, chat_id: str, quoted: Any = None,
        reaction_peers: dict[int, Any] | None = None,
        *, channel: Any = None,
    ) -> MessengerMessage:
        read_max = self._read_outbox.get(chat_id, 0)
        text = msg.message or ""
        if msg.action is not None and not text:
            text = "ℹ️"
        edited_at = getattr(msg, "edit_date", None)
        edit_allowed, deadline = self._editability(msg, chat_id, channel)
        delete_allowed, delete_deadline = self._deleteability(msg, chat_id, channel)
        geo = getattr(msg, "geo", None)
        media_obj = getattr(msg, "media", None)
        location = (
            location_dict(
                getattr(geo, "lat", None),
                getattr(geo, "long", None),
                name=getattr(media_obj, "title", None),
                address=getattr(media_obj, "address", None),
                accuracy=getattr(geo, "accuracy_radius", None),
            )
            if geo is not None
            else None
        )
        from telethon.tl import types

        contact = None
        if isinstance(media_obj, getattr(types, "MessageMediaContact", ())):
            card = cast("_ContactMedia", media_obj)
            name = " ".join(filter(None, (card.first_name, card.last_name)))
            contact = contact_from_vcards([card.vcard]) or contact_card(
                name, [card.phone_number]
            )
            if contact and not text:
                text = contact["name"]
        mention_name_cls = getattr(types, "MessageEntityMentionName", None)
        mention_cls = getattr(types, "MessageEntityMention", None)
        mentions_list: list[dict[str, Any]] = []
        for entity in getattr(msg, "entities", None) or []:
            if mention_name_cls is not None and isinstance(entity, mention_name_cls):
                mentions_list.append(
                    mention_entry(
                        entity.user_id,
                        offset=entity.offset,
                        length=entity.length,
                        me=(entity.user_id == self._user_id),
                    )
                )
            elif mention_cls is not None and isinstance(entity, mention_cls):
                handle = text[entity.offset : entity.offset + entity.length]
                mentions_list.append(
                    mention_entry(
                        handle,
                        handle,
                        offset=entity.offset,
                        length=entity.length,
                    )
                )
        mentions = mentions_list or None
        mentioned_me = bool(getattr(msg, "mentioned", False)) or (
            any(m.get("me") for m in mentions) if mentions else False
        )
        poll: dict[str, Any] | None = None
        media_obj = getattr(msg, "media", None)
        if (tg_poll := getattr(media_obj, "poll", None)) is not None:
            tg_res = getattr(media_obj, "results", None)
            counts_by_opt: dict[str, tuple[int, bool]] = {}
            for r in getattr(tg_res, "results", None) or []:
                opt_b = getattr(r, "option", b"")
                key_opt = opt_b.hex() if isinstance(opt_b, (bytes, bytearray)) else str(opt_b)
                counts_by_opt[key_opt] = (int(getattr(r, "voters", 0) or 0), bool(getattr(r, "chosen", False)))
            q_obj = getattr(tg_poll, "question", "")
            q_text = getattr(q_obj, "text", q_obj) or ""
            opts_out = []
            for idx, ans in enumerate(getattr(tg_poll, "answers", None) or []):
                opt_b = getattr(ans, "option", b"")
                oid = opt_b.hex() if isinstance(opt_b, (bytes, bytearray)) else str(opt_b or idx)
                a_obj = getattr(ans, "text", "")
                a_text = getattr(a_obj, "text", a_obj) or ""
                v_count, v_chosen = counts_by_opt.get(oid, (0, False))
                opts_out.append({"id": oid, "text": str(a_text), "votes": v_count, "voted": v_chosen})
            tg_poll_id = getattr(tg_poll, "id", msg.id)
            poll = poll_dict(
                poll_id=tg_poll_id,
                question=str(q_text),
                options=opts_out,
                multiple_answers=bool(getattr(tg_poll, "multiple_choice", False)),
                closed=bool(getattr(tg_poll, "closed", False)),
                total_votes=getattr(tg_res, "total_voters", None),
            )
            if isinstance(tg_poll_id, int):
                self._remember_poll(tg_poll_id, chat_id, str(msg.id), poll)
            if not text:
                text = str(q_text)
        media_kind = _media_kind(msg)
        group_event: dict[str, Any] | None = None
        action = getattr(msg, "action", None)
        if action is not None:
            aname = type(action).__name__
            actor = _display_name(getattr(msg, "sender", None))
            if aname in ("MessageActionChatAddUser", "MessageActionChatJoinedByLink"):
                users = getattr(action, "users", None) or []
                group_event = group_event_dict(
                    "joined",
                    actor=actor,
                    target=", ".join(str(u) for u in users),
                )
            elif aname == "MessageActionChatDeleteUser":
                group_event = group_event_dict(
                    "left",
                    actor=actor,
                    target=str(getattr(action, "user_id", "") or ""),
                )
            elif aname in ("MessageActionChatEditTitle", "MessageActionChannelEditTitle"):
                title_val = str(getattr(action, "title", "") or "")
                group_event = group_event_dict("name_changed", actor=actor, value=title_val)
                if not text:
                    text = title_val
            elif aname in ("MessageActionChatEditAdmin", "MessageActionChannelEditAdmin"):
                group_event = group_event_dict("admin_changed", actor=actor)
        ttl_seconds = getattr(media_obj, "ttl_seconds", None)
        ttl_period = getattr(msg, "ttl_period", None)
        msg_ts = int(msg.date.timestamp()) if isinstance(getattr(msg, "date", None), datetime) else 0
        view_once: bool | None = None
        ephemeral: dict[str, int] | None = None
        if isinstance(ttl_seconds, int) and ttl_seconds > 0:
            view_once = True
            if ttl_seconds < 0x7FFFFFFF:
                ephemeral = ephemeral_dict(ttl_seconds, ts=msg_ts)
        elif isinstance(ttl_period, int) and ttl_period > 0:
            ephemeral = ephemeral_dict(ttl_period, ts=msg_ts)
        # Telethon uses 64-bit grouped_id. Scope it to the actual peer, even
        # when display names coincide, without sending sender IDs to the card.
        group = getattr(msg, "grouped_id", None)
        sender = getattr(msg, "sender_id", None)
        album_id = None
        if media_kind == "photo" and not view_once and group and sender:
            key = f"{chat_id}:{sender}:{group}".encode()
            album_id = blake2s(key, digest_size=16).hexdigest()
        return _TelegramMessage(
            album_id=album_id,
            module=KEY,
            chat_id=chat_id,
            id=msg.id,
            text=text,
            ts=_iso(msg.date),
            out=bool(msg.out),
            sender="" if msg.out else _display_name(msg.sender),
            media=single_message_media(media_kind, _file_info(msg)),
            forwarded=True if getattr(msg, "fwd_from", None) else None,
            edited_at=_iso(edited_at) if isinstance(edited_at, datetime) else None,
            edit_allowed=edit_allowed and contact is None,
            edit_until=deadline,
            delete_allowed=delete_allowed,
            delete_until=delete_deadline,
            deleted=self._hub.is_deleted(KEY, chat_id, msg.id) or None,
            link=_link_preview(msg),
            links=_text_links(msg),
            read=bool(msg.out and msg.id <= read_max),
            sort=msg.id,
            cursor=msg.id,
            anchor=msg.id + 1,
            reply=self._reply_dict(_reply_id(msg), quoted),
            location=location,
            mentions=mentions,
            mentioned_me=mentioned_me or None,
            reaction_state=self._reaction_state(
                getattr(msg, "reactions", None), reaction_peers
            ),
            poll=poll,
            contact=contact,
            kind=animation_kind(
                media_kind,
                str(getattr(getattr(msg, "document", None), "mime_type", "") or ""),
                animated=bool(getattr(msg, "gif", None)),
            ),
            group_event=group_event,
            ephemeral=ephemeral,
            view_once=view_once,
        )

    def _deleteability(
        self, msg: Any, chat_id: str, channel: Any = None
    ) -> tuple[bool, int | None]:
        if not msg.out or msg.action is not None or not isinstance(msg.date, datetime):
            return False, None
        if chat_id == str(self._user_id):
            return False, None  # Saved Messages has no other recipient.
        if telegram_channel(chat_id):
            channel = channel or getattr(msg, "chat", None)
            admin = getattr(channel, "admin_rights", None)
            if getattr(msg, "post", False) and not (
                getattr(channel, "creator", False)
                or getattr(admin, "post_messages", False)
                or getattr(admin, "delete_messages", False)
            ):
                return False, None
            return msg.id != 1, None
        window = (
            self._delete_window if chat_id.startswith("-") else self._delete_private_window
        )
        deadline = int((msg.date.timestamp() + window) * 1000) if window is not None else None
        return True, deadline

    def _editability(
        self, msg: Any, chat_id: str, channel: Any = None
    ) -> tuple[bool, int | None]:
        if (
            not msg.out or not msg.message or msg.action is not None
            or getattr(msg, "fwd_from", None) or getattr(msg, "via_bot_id", None)
        ):
            return False, None
        if self._user_id is not None and chat_id == str(self._user_id):
            return True, None
        channel = channel or getattr(msg, "chat", None)
        if channel is not None and not getattr(channel, "min", False):
            creator = getattr(channel, "creator", False)
            admin = getattr(channel, "admin_rights", None)
            if getattr(channel, "broadcast", False):
                if creator or getattr(admin, "edit_messages", False):
                    return True, None
                if not getattr(admin, "post_messages", False):
                    return False, None
            if getattr(channel, "megagroup", False):
                default = getattr(channel, "default_banned_rights", None)
                personal = getattr(channel, "banned_rights", None)
                members_can_pin = (
                    not getattr(channel, "left", False)
                    and not getattr(default, "pin_messages", False)
                    and not getattr(personal, "pin_messages", False)
                )
                if creator or getattr(admin, "pin_messages", False) or members_can_pin:
                    return True, None
        return True, int((msg.date.timestamp() + self._edit_window) * 1000)

    async def _edit_channel(self, entity: Any, messages: list[Any]) -> Any:
        """Resolve full channel permissions once if the message entities are partial."""
        for msg in messages:
            if msg is None or not msg.out or not getattr(msg, "is_channel", False):
                continue
            chat = getattr(msg, "chat", None)
            if chat is not None and not getattr(chat, "min", False):
                return chat
            try:
                return await self._require_client().get_entity(entity)
            except Exception as err:  # noqa: BLE001 - MTProto error types vary
                _LOGGER.debug(
                    "Could not read Telegram channel rights (%s)", type(err).__name__
                )
            break
        return None

    @staticmethod
    def _reaction_state(
        reactions: Any, entities: dict[int, Any] | None = None
    ) -> ReactionState | None:
        if reactions is None:
            return None
        from telethon import utils

        state = ReactionState()
        for result in reactions.results:
            if emoji := getattr(result.reaction, "emoticon", None):
                emoji = reaction_emoji(emoji)
                state.counts[emoji] = result.count
                if getattr(result, "chosen_order", None) is not None:
                    state.mine.append(emoji)
        for recent in reactions.recent_reactions or []:
            emoji = reaction_emoji(getattr(recent.reaction, "emoticon", ""))
            if emoji not in state.counts or getattr(recent, "my", False):
                continue
            peer = utils.get_peer_id(recent.peer_id)
            entity = (entities or {}).get(peer)
            name = utils.get_display_name(entity) if entity else str(peer)
            state.names.setdefault(emoji, []).append(name)
        return state

    def _remember_poll(
        self, poll_id: int, chat_id: str, msg_id: str, poll: dict[str, Any]
    ) -> None:
        self._polls[poll_id] = (chat_id, msg_id, poll)
        self._polls.move_to_end(poll_id)
        if len(self._polls) > 2000:
            self._polls.popitem(last=False)

    async def _on_poll_update(self, update: Any) -> None:
        poll_id = getattr(update, "poll_id", None)
        if not isinstance(poll_id, int) or poll_id not in self._polls:
            return
        chat_id, msg_id, prev = self._polls[poll_id]
        tg_poll = getattr(update, "poll", None)
        tg_res = getattr(update, "results", None)
        counts_by_opt: dict[str, tuple[int, bool]] = {}
        for r in getattr(tg_res, "results", None) or []:
            opt_b = getattr(r, "option", b"")
            key_opt = opt_b.hex() if isinstance(opt_b, (bytes, bytearray)) else str(opt_b)
            counts_by_opt[key_opt] = (
                int(getattr(r, "voters", 0) or 0),
                bool(getattr(r, "chosen", False)),
            )
        if tg_poll is not None:
            q_obj = getattr(tg_poll, "question", "")
            question = str(getattr(q_obj, "text", q_obj) or prev.get("question") or "")
            multiple_answers = bool(getattr(tg_poll, "multiple_choice", prev.get("multiple_answers")))
            closed = bool(getattr(tg_poll, "closed", prev.get("closed")))
            opts_out = []
            for idx, ans in enumerate(getattr(tg_poll, "answers", None) or []):
                opt_b = getattr(ans, "option", b"")
                oid = opt_b.hex() if isinstance(opt_b, (bytes, bytearray)) else str(opt_b or idx)
                a_obj = getattr(ans, "text", "")
                a_text = getattr(a_obj, "text", a_obj) or ""
                v_count, v_chosen = counts_by_opt.get(oid, (0, False))
                opts_out.append({"id": oid, "text": str(a_text), "votes": v_count, "voted": v_chosen})
        else:
            question = str(prev.get("question") or "")
            multiple_answers = bool(prev.get("multiple_answers"))
            closed = bool(prev.get("closed"))
            opts_out = []
            for opt in prev.get("options") or []:
                oid = str(opt.get("id", ""))
                v_count, v_chosen = counts_by_opt.get(
                    oid, (int(opt.get("votes") or 0), bool(opt.get("voted", False)))
                )
                opts_out.append(
                    {"id": oid, "text": str(opt.get("text") or ""), "votes": v_count, "voted": v_chosen}
                )
        updated = poll_dict(
            poll_id=poll_id,
            question=question,
            options=opts_out,
            multiple_answers=multiple_answers,
            closed=closed,
            total_votes=getattr(tg_res, "total_voters", None),
        )
        self._remember_poll(poll_id, chat_id, msg_id, updated)
        self._hub.emit_poll_update(KEY, chat_id, msg_id, updated)

    async def _on_reactions(self, update: Any) -> None:
        from telethon import utils

        self._hub.emit_reactions(
            KEY, str(utils.get_peer_id(update.peer)), update.msg_id,
            self._reaction_state(update.reactions, getattr(update, "_entities", None))
            or ReactionState(),
        )

    async def _on_activity(self, update: Any) -> None:
        from telethon import utils
        from telethon.tl import types

        if isinstance(update, types.UpdateUserStatus):
            if update.user_id != self._user_id:
                self._hub.emit_presence(
                    KEY, str(update.user_id), _presence(update.status)
                )
            return
        if isinstance(update, types.UpdateUserTyping):
            actor = chat = update.user_id
        else:
            actor = utils.get_peer_id(update.from_id)
            peer = (
                types.PeerChat(update.chat_id)
                if isinstance(update, types.UpdateChatUserTyping)
                else types.PeerChannel(update.channel_id)
            )
            chat = utils.get_peer_id(peer)
        if actor != self._user_id:
            self._hub.emit_typing(
                KEY, str(chat),
                {str(actor): isinstance(update.action, types.SendMessageTypingAction)},
                timeout=6,
            )

    async def async_poll_reactions(
        self, chat_id: str, message_ids: list[int]
    ) -> dict[int, ReactionState]:
        """Refresh visible messages whose reactions may not be pushed to us."""
        from telethon import utils
        from telethon.tl import functions, types

        client = self._require_client()
        entity = await self._entity(chat_id)
        ids = set(message_ids)
        result = await client(
            functions.messages.GetMessagesReactionsRequest(
                peer=entity, id=list(dict.fromkeys(message_ids))
            )
        )
        peers = {
            utils.get_peer_id(peer): peer
            for peer in [*getattr(result, "users", []), *getattr(result, "chats", [])]
        }
        updates = getattr(result, "updates", None)
        states: dict[int, ReactionState] = {}
        if updates is None:
            updates = [getattr(result, "update", None)]
        else:
            # A complete response can omit messages whose last reaction was removed.
            states = {message_id: ReactionState() for message_id in message_ids}
        for update in updates:
            if (
                isinstance(update, types.UpdateMessageReactions)
                and update.msg_id in ids
                and str(utils.get_peer_id(update.peer)) == chat_id
            ):
                state = self._reaction_state(update.reactions, peers)
                states[update.msg_id] = state or ReactionState()
        return states

    async def _quoted(self, entity: Any, messages: list[Any]) -> dict[int, Any]:
        """Fetch the messages that the given ones answer, in one request."""
        known = {m.id: m for m in messages if m is not None}
        wanted = {r for m in messages if m is not None and (r := _reply_id(m))}
        missing = [r for r in wanted if r not in known]
        if missing:
            try:
                fetched = await self._require_client().get_messages(entity, ids=missing)
            except Exception as err:  # noqa: BLE001 - quotes are optional
                _LOGGER.debug("Quoted Telegram messages not available: %s", err)
                fetched = []
            known.update({m.id: m for m in fetched if m is not None})
        return {r: known.get(r) for r in wanted}

    async def _dicts(
        self, entity: Any, messages: list[Any], chat_id: str
    ) -> list[dict[str, Any]]:
        quoted = await self._quoted(entity, messages)
        reaction_peers = await self._reaction_peers(messages)
        channel = await self._edit_channel(entity, messages)
        return [
            self._message(
                m, chat_id, quoted.get(_reply_id(m) or 0), reaction_peers,
                channel=channel,
            ).to_dict()
            for m in messages
        ]

    async def _reaction_peers(self, messages: list[Any]) -> dict[int, Any]:
        recent = [
            item
            for message in messages
            for item in (getattr(getattr(message, "reactions", None), "recent_reactions", None) or [])
            if not item.my
        ]
        if not recent:
            return {}
        from telethon import utils
        from telethon.errors import RPCError

        peers = {utils.get_peer_id(item.peer_id): item.peer_id for item in recent}
        try:
            entities = await asyncio.wait_for(
                self._require_client().get_entity(list(peers.values())), 5
            )
        except (RPCError, TimeoutError, ValueError):
            _LOGGER.debug("Telegram reaction sender names could not be resolved")
            return {}
        return {utils.get_peer_id(peer): peer for peer in entities}

    async def async_list_chats(self, limit: int) -> list[dict[str, Any]]:
        """Return the newest dialogs."""
        client = self._require_client()
        now = datetime.now().astimezone()
        observed_at = monotonic()
        chats: list[dict[str, Any]] = []
        async for dialog in client.iter_dialogs(limit=limit):
            chat_id = str(dialog.id)
            self._read_outbox[chat_id] = dialog.dialog.read_outbox_max_id or 0
            mute_until = getattr(dialog.dialog.notify_settings, "mute_until", None)
            last = dialog.message
            kind = _chat_kind(dialog.entity)
            if kind == "user":
                self._hub.emit_presence(
                    KEY, chat_id, _presence(getattr(dialog.entity, "status", None)),
                    observed_at=observed_at,
                )
            chats.append(
                {
                    "module": KEY,
                    "id": chat_id,
                    "name": dialog.name or "",
                    "unread": dialog.unread_count or 0,
                    "last_text": _preview(last),
                    "last_out": bool(last and last.out),
                    "last_ts": _iso(dialog.date),
                    "last_message_id": last.id if last else None,
                    "kind": kind,
                    "pinned": bool(dialog.pinned),
                    "muted": bool(mute_until and mute_until > now),
                }
            )
        return chats

    async def async_get_messages(
        self, chat_id: str, limit: int, before: int | str | None
    ) -> list[dict[str, Any]]:
        """Return messages oldest first."""
        client = self._require_client()
        entity = await self._entity(chat_id)
        try:
            max_id = int(before or 0)
        except (TypeError, ValueError) as err:
            raise MessengerError("Invalid cursor") from err
        messages = await client.get_messages(entity, limit=limit, max_id=max_id)
        return await self._dicts(entity, list(reversed(messages)), chat_id)

    async def async_list_media(
        self, chat_id: str, kind: str, limit: int, before: int | str | None
    ) -> dict[str, Any]:
        """Media, files or links of a chat, filtered on the Telegram server."""
        from telethon.tl import types

        filters = {
            "media": types.InputMessagesFilterPhotoVideo,
            "docs": types.InputMessagesFilterDocument,
            "links": types.InputMessagesFilterUrl,
        }
        if kind not in filters:
            raise MessengerError("Unknown media kind")
        client = self._require_client()
        entity = await self._entity(chat_id)
        try:
            max_id = int(before or 0)
        except (TypeError, ValueError) as err:
            raise MessengerError("Invalid cursor") from err
        messages = await client.get_messages(
            entity, limit=limit, max_id=max_id, filter=filters[kind]()
        )
        items = await self._dicts(entity, list(messages), chat_id)
        full = bool(messages) and len(messages) >= limit
        return {
            "items": items,
            "next": messages[-1].id if full else None,
            "scanned": len(items),
        }

    async def async_search(
        self, chat_id: str, query: str, limit: int
    ) -> list[dict[str, Any]]:
        """Search the chat on the Telegram server, newest first."""
        client = self._require_client()
        entity = await self._entity(chat_id)
        messages = await client.get_messages(entity, search=query, limit=limit)
        return [
            message for message in await self._dicts(entity, list(messages), chat_id)
            if not message.get("deleted")
        ]

    @staticmethod
    def _reply_int(reply_to: str | None) -> int | None:
        if reply_to is None or reply_to == "":
            return None
        if not str(reply_to).isdigit():
            raise MessengerError("Invalid message id")
        return int(reply_to)

    async def async_send_text(
        self,
        chat_id: str,
        text: str,
        reply_to: str | None = None,
        mentions: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Send a message as the user."""
        from telethon.tl import types

        client = self._require_client()
        entity = await self._entity(chat_id)
        formatting: list[Any] | None = None
        if mentions:
            entities: list[Any] = []
            for item in mentions:
                if not isinstance(item, dict) or not item.get("id"):
                    continue
                offset = item.get("offset")
                length = item.get("length")
                uid = str(item["id"])
                if (
                    isinstance(offset, int)
                    and isinstance(length, int)
                    and uid.lstrip("-").isdigit()
                ):
                    entities.append(
                        types.InputMessageEntityMentionName(
                            offset=offset,
                            length=length,
                            user_id=await client.get_input_entity(int(uid)),
                        )
                    )
            if entities:
                formatting = entities
        check_action_allowed()
        msg = await client.send_message(
            entity,
            text,
            reply_to=self._reply_int(reply_to),
            formatting_entities=formatting,
        )
        return (await self._dicts(entity, [msg], chat_id))[0]

    async def async_list_participants(self, chat_id: str) -> list[dict[str, Any]]:
        """Return group/channel participants for @mention selection."""
        client = self._require_client()
        entity = await self._entity(chat_id)
        try:
            users = await client.get_participants(entity, limit=100)
        except Exception:  # noqa: BLE001 - private chats or restricted channels
            return []
        return [
            {"id": str(user.id), "name": _display_name(user) or str(user.id)}
            for user in users
            if getattr(user, "id", None) and user.id != self._user_id
        ]

    async def async_chat_info(self, chat_id: str) -> dict[str, Any]:
        """Return chat metadata and members from Telegram."""
        client = self._require_client()
        entity = await self._chat_entity(chat_id)
        raw_kind = _chat_kind(entity)
        kind = "direct" if raw_kind in ("user", "bot") else raw_kind
        name = _display_name(entity) or chat_id
        info: dict[str, Any] = {
            "name": name,
            "kind": kind,
            "muted": False,
            "pinned": False,
        }
        about = getattr(entity, "about", None)
        if isinstance(about, str) and about.strip():
            info["description"] = about.strip()
        info["chat_timer"] = await self._chat_timer(entity)
        if kind == "direct":
            info["members"] = [{"id": str(getattr(entity, "id", chat_id)), "name": name}]
            info["is_admin"] = False
            info["can_manage"] = False
        else:
            is_admin = bool(
                getattr(entity, "creator", False)
                or getattr(entity, "admin_rights", None)
            )
            info["is_admin"] = is_admin
            info["can_manage"] = is_admin
            try:
                users = await client.get_participants(entity, limit=100)
            except Exception:  # noqa: BLE001 - restricted channels omit member list
                users = None
            if users is not None:
                members: list[dict[str, Any]] = []
                for user in users:
                    uid = getattr(user, "id", None)
                    if not uid:
                        continue
                    member: dict[str, Any] = {
                        "id": str(uid),
                        "name": _display_name(user) or str(uid),
                    }
                    participant = getattr(user, "participant", None)
                    if getattr(participant, "admin_rights", None) or getattr(
                        user, "is_admin", False
                    ):
                        member["admin"] = True
                    rank = str(getattr(participant, "rank", "") or "").strip()[:32]
                    if rank:
                        member["tag"] = rank
                    members.append(member)
                info["members"] = members
        return info

    async def async_group_update(
        self,
        chat_id: str,
        *,
        name: str | None = None,
        description: str | None = None,
        avatar: bytes | None = None,
    ) -> dict[str, Any]:
        """Update Telegram group/channel title, description, or photo."""
        from telethon.tl import functions, types

        client = self._require_client()
        entity = await self._chat_entity(chat_id)
        if _chat_kind(entity) in ("user", "bot"):
            raise GroupManagementUnsupportedError("Telegram group or channel required")
        updated: dict[str, Any] = {}
        if name is not None:
            if isinstance(entity, types.Channel):
                await client(functions.channels.EditTitleRequest(entity, name))
            else:
                await client(functions.messages.EditChatTitleRequest(entity.id, name))
            updated["name"] = name
        if description is not None:
            await client(functions.messages.EditChatAboutRequest(entity, description))
            updated["description"] = description
        if avatar is not None:
            uploaded = await client.upload_file(avatar, file_name="group.jpg")
            chat_photo = types.InputChatUploadedPhoto(file=uploaded)
            if isinstance(entity, types.Channel):
                await client(functions.channels.EditPhotoRequest(entity, chat_photo))
            else:
                await client(functions.messages.EditChatPhotoRequest(entity.id, chat_photo))
            updated["avatar"] = True
        return updated

    async def async_group_members(
        self, chat_id: str, action: str, member_ids: list[str]
    ) -> dict[str, Any]:
        """Add or remove members in a Telegram group/channel."""
        from telethon.tl import functions, types

        client = self._require_client()
        entity = await self._chat_entity(chat_id)
        if _chat_kind(entity) in ("user", "bot"):
            raise GroupManagementUnsupportedError("Telegram group or channel required")
        users = [
            await client.get_input_entity(int(mid) if mid.lstrip("-").isdigit() else mid)
            for mid in member_ids
        ]
        if action == "add":
            if isinstance(entity, types.Channel):
                await client(functions.channels.InviteToChannelRequest(entity, users))
            else:
                for user in users:
                    await client(
                        functions.messages.AddChatUserRequest(entity.id, user, fwd_limit=50)
                    )
        else:
            for user in users:
                await client.kick_participant(entity, user)
        return {"action": action, "member_ids": member_ids}

    async def async_group_admin(
        self, chat_id: str, member_id: str, admin: bool
    ) -> dict[str, Any]:
        """Promote or demote an admin in a Telegram group/channel."""
        client = self._require_client()
        entity = await self._chat_entity(chat_id)
        if _chat_kind(entity) in ("user", "bot"):
            raise GroupManagementUnsupportedError("Telegram group or channel required")
        user = await client.get_input_entity(
            int(member_id) if member_id.lstrip("-").isdigit() else member_id
        )
        await client.edit_admin(entity, user, is_admin=admin)
        return {"member_id": member_id, "admin": admin}

    async def async_set_member_tag(
        self, chat_id: str, member_id: str, tag: str
    ) -> dict[str, Any]:
        """Set or clear a Telegram admin custom title (rank) without promoting non-admins."""
        from telethon.errors import RPCError
        from telethon.tl import functions, types

        client = self._require_client()
        entity = await self._chat_entity(chat_id)
        if _chat_kind(entity) in ("user", "bot") or not isinstance(entity, types.Channel):
            raise MemberTagUnsupportedError("Telegram supergroup or channel required")
        user = await client.get_input_entity(
            int(member_id) if member_id.lstrip("-").isdigit() else member_id
        )
        try:
            perms = await client.get_permissions(entity, user)
        except (RPCError, TimeoutError, ValueError) as err:
            raise MemberTagUnsupportedError(
                f"Cannot inspect member permissions: {err}"
            ) from err
        participant = getattr(perms, "participant", None)
        admin_rights = getattr(participant, "admin_rights", None)
        if not getattr(perms, "is_admin", False) or admin_rights is None:
            raise MemberTagUnsupportedError(
                "Telegram custom titles are only available for admins",
                translation_key="messenger_member_tag_admin_only",
            )
        clean_tag = tag.strip()[:32]
        try:
            await client(
                functions.channels.EditAdminRequest(
                    channel=entity,
                    user_id=user,
                    admin_rights=admin_rights,
                    rank=clean_tag,
                )
            )
        except (RPCError, TimeoutError, ValueError) as err:
            raise MemberTagUnsupportedError(
                f"Cannot set member tag in this Telegram chat: {err}"
            ) from err
        return {"chat_id": chat_id, "member_id": member_id, "tag": clean_tag}

    async def async_group_leave(self, chat_id: str) -> None:
        """Leave a Telegram group or channel."""
        from telethon.tl import functions, types

        client = self._require_client()
        entity = await self._chat_entity(chat_id)
        if _chat_kind(entity) in ("user", "bot"):
            raise GroupManagementUnsupportedError("Telegram group or channel required")
        if isinstance(entity, types.Channel):
            await client(functions.channels.LeaveChannelRequest(entity))
        else:
            await client(functions.messages.DeleteChatUserRequest(entity.id, "me"))

    async def async_group_create(
        self,
        name: str,
        member_ids: list[str],
        *,
        description: str | None = None,
    ) -> dict[str, Any]:
        """Create a new Telegram group and optionally set its description."""
        from telethon import utils
        from telethon.tl import functions

        client = self._require_client()
        users = [
            await client.get_input_entity(int(mid) if mid.lstrip("-").isdigit() else mid)
            for mid in member_ids
        ]
        res = await client(functions.messages.CreateChatRequest(users=users, title=name))
        updates = getattr(res, "updates", res)
        chats = getattr(updates, "chats", None) or getattr(res, "chats", None) or []
        chat_id = ""
        if chats:
            chat = chats[0]
            try:
                chat_id = str(utils.get_peer_id(chat))
            except Exception:  # noqa: BLE001 - mock/non-TL objects in tests
                raw_id = getattr(chat, "id", "")
                chat_id = str(-abs(int(raw_id))) if isinstance(raw_id, int) else str(raw_id)
        if description and chat_id:
            peer = await client.get_input_entity(
                int(chat_id) if chat_id.lstrip("-").isdigit() else chat_id
            )
            await client(functions.messages.EditChatAboutRequest(peer, description))
        out: dict[str, Any] = {"chat_id": chat_id, "name": name}
        if description:
            out["description"] = description
        return out

    async def async_create_poll(
        self,
        chat_id: str,
        question: str,
        options: list[str],
        *,
        multiple_answers: bool = False,
    ) -> dict[str, Any]:
        """Create a Telegram poll via Telethon."""
        from telethon.tl import types

        client = self._require_client()
        entity = await self._entity(chat_id)
        tg_poll = types.Poll(
            id=0,
            hash=0,
            question=types.TextWithEntities(text=question, entities=[]),
            answers=[
                types.PollAnswer(
                    text=types.TextWithEntities(text=opt, entities=[]),
                    option=str(i).encode("utf-8"),
                )
                for i, opt in enumerate(options)
            ],
            multiple_choice=multiple_answers,
        )
        sent = await client.send_message(entity, file=types.InputMediaPoll(poll=tg_poll))
        msg_id = getattr(sent, "id", 0)
        sent_poll = getattr(getattr(sent, "media", None), "poll", None)
        real_poll_id = getattr(sent_poll, "id", None)
        poll = poll_dict(
            poll_id=real_poll_id if real_poll_id is not None else msg_id,
            question=question,
            options=[
                {"id": str(i).encode("utf-8").hex(), "text": opt, "votes": 0}
                for i, opt in enumerate(options)
            ],
            multiple_answers=multiple_answers,
        )
        if isinstance(real_poll_id, int):
            self._remember_poll(real_poll_id, chat_id, str(msg_id), poll)
        return MessengerMessage(
            module=KEY,
            chat_id=chat_id,
            id=msg_id,
            text=question,
            ts=_iso(getattr(sent, "date", None)),
            out=True,
            poll=poll,
        ).to_dict()

    async def async_vote_poll(
        self, chat_id: str, message_id: str, option_ids: list[str]
    ) -> dict[str, Any]:
        """Vote in a Telegram poll via Telethon SendVoteRequest."""
        from telethon.tl import functions

        client = self._require_client()
        entity = await self._entity(chat_id)
        mid = int(message_id)
        try:
            raw_options = [bytes.fromhex(str(oid)) for oid in option_ids]
        except ValueError as err:
            raise MessengerError(home_text(self.hass, "poll_invalid_option", error=err)) from err
        await client(
            functions.messages.SendVoteRequest(
                peer=entity,
                msg_id=mid,
                options=raw_options,
            )
        )
        return {"voted": True, "option_ids": option_ids}

    async def async_send_location(
        self,
        chat_id: str,
        lat: float,
        lon: float,
        name: str | None = None,
        address: str | None = None,
        reply_to: str | None = None,
    ) -> dict[str, Any]:
        """Send a geo point via Telethon."""
        from telethon.tl import types

        client = self._require_client()
        entity = await self._entity(chat_id)
        geo = types.InputMediaGeoPoint(types.InputGeoPoint(lat=lat, long=lon))
        msg = await client.send_file(
            entity,
            geo,
            caption=name or address or "",
            reply_to=self._reply_int(reply_to),
        )
        return (await self._dicts(entity, [msg], chat_id))[0]

    async def _chat_timer(self, entity: Any) -> int | None:
        """Read the timer; only the full chat information contains it."""
        from telethon.tl import functions, types

        client = self._require_client()
        request: Any
        if isinstance(entity, types.User):
            request = functions.users.GetFullUserRequest(entity)
        elif isinstance(entity, types.Channel):
            request = functions.channels.GetFullChannelRequest(entity)
        elif isinstance(entity, types.Chat):
            request = functions.messages.GetFullChatRequest(entity.id)
        else:
            return None
        try:
            result = await asyncio.wait_for(client(request), 10)
        except Exception as err:  # noqa: BLE001 - MTProto error types vary
            _LOGGER.debug("Telegram timer unavailable (%s)", type(err).__name__)
            return None
        full = getattr(result, "full_user", None) or getattr(result, "full_chat", None)
        ttl = getattr(full, "ttl_period", None)
        return ttl if isinstance(ttl, int) else 0

    async def async_set_chat_timer(
        self, chat_id: str, seconds: int
    ) -> dict[str, Any]:
        """Set or disable auto-delete for new messages of a chat."""
        from telethon.errors import RPCError
        from telethon.tl import functions

        client = self._require_client()
        entity = await self._entity(chat_id)
        try:
            await client(
                functions.messages.SetHistoryTTLRequest(peer=entity, period=seconds)
            )
        except RPCError as err:
            if "NOT_MODIFIED" not in str(getattr(err, "message", "")):
                raise DisappearingUnsupportedError(type(err).__name__) from err
        return {"chat_id": chat_id, "seconds": seconds}

    async def _on_phone_call(self, update: Any) -> None:
        """Announce a call; talking is only possible in the Telegram app."""
        from telethon.tl import types

        call = update.phone_call
        call_id = str(call.id)
        if not isinstance(call, types.PhoneCallRequested):
            if not isinstance(call, types.PhoneCallWaiting):
                self._calls.pop(call_id, None)
                self._hub.end_call(KEY, call_id)
            return
        if call.admin_id == self._user_id or (
            isinstance(call.date, datetime)
            and (datetime.now(UTC) - call.date).total_seconds() > CALL_RING_SECONDS
        ):
            return
        self._calls[call_id] = types.InputPhoneCall(call.id, call.access_hash)
        while len(self._calls) > 20:
            self._calls.pop(next(iter(self._calls)))
        name = ""
        try:
            name = _display_name(await self._require_client().get_entity(call.admin_id))
        except Exception as err:  # noqa: BLE001 - the name is optional
            _LOGGER.debug("Telegram caller unknown (%s)", type(err).__name__)
        if call_id in self._calls:
            self._hub.emit_call(
                self, call_id, str(call.admin_id), name,
                video=bool(call.video), can_reject=True,
            )

    async def async_reject_call(self, call_id: str) -> None:
        """Reject a ringing Telegram call on all devices."""
        from telethon.tl import functions, types

        client = self._require_client()
        if (peer := self._calls.get(call_id)) is None:
            raise CallRejectUnsupportedError("Unknown call")
        await client(
            functions.phone.DiscardCallRequest(
                peer=peer,
                duration=0,
                reason=types.PhoneCallDiscardReasonBusy(),
                connection_id=0,
            )
        )
        self._calls.pop(call_id, None)
        self._hub.end_call(KEY, call_id)

    async def async_list_status(self) -> list[dict[str, Any]]:
        """Read the active stories without marking them as seen."""
        from telethon import utils
        from telethon.tl import functions, types

        client = self._require_client()
        result = await client(functions.stories.GetAllStoriesRequest())
        groups = {
            utils.get_peer_id(group.peer): group.stories
            for group in getattr(result, "peer_stories", None) or []
        }
        entities = [
            *(getattr(result, "users", None) or []),
            *(getattr(result, "chats", None) or []),
        ]
        own = await client(
            functions.stories.GetPeerStoriesRequest(types.InputPeerSelf())
        )
        if self._user_id is not None:
            groups[self._user_id] = own.stories.stories
        names = {utils.get_peer_id(item): _display_name(item) for item in entities}
        items: list[dict[str, Any]] = []
        for peer_id, stories in list(groups.items())[:STORY_PEERS]:
            loaded = [item for item in stories if isinstance(item, types.StoryItem)]
            skipped = [
                item.id for item in stories if isinstance(item, types.StoryItemSkipped)
            ]
            if skipped:
                try:
                    more = await client(
                        functions.stories.GetStoriesByIDRequest(
                            await client.get_input_entity(peer_id), skipped
                        )
                    )
                except Exception as err:  # noqa: BLE001 - keep the other contacts
                    _LOGGER.debug("Telegram story missing (%s)", type(err).__name__)
                else:
                    loaded += [
                        item for item in more.stories if isinstance(item, types.StoryItem)
                    ]
            out = peer_id == self._user_id
            items += [
                {
                    "id": str(item.id),
                    "chat_id": f"{STORY_PREFIX}{peer_id}",
                    "author_id": "" if out else str(peer_id),
                    "author": "" if out else names.get(peer_id) or str(peer_id),
                    "out": out,
                    "ts": _iso(item.date),
                    "text": item.caption or "",
                    "media": "photo"
                    if isinstance(item.media, types.MessageMediaPhoto)
                    else "video",
                }
                for item in loaded
            ]
        items.sort(key=lambda item: str(item["ts"]), reverse=True)
        return items

    async def _story_media(self, chat_id: str, story_id: str) -> tuple[bytes, str]:
        """Download the photo or video of a story."""
        from telethon.tl import functions, types

        client = self._require_client()
        if not story_id.isdigit():
            raise MessengerError("Invalid story id")
        peer = await self._entity(chat_id.removeprefix(STORY_PREFIX))
        result = await client(
            functions.stories.GetStoriesByIDRequest(peer, [int(story_id)])
        )
        story = next(
            (item for item in result.stories if isinstance(item, types.StoryItem)), None
        )
        if story is None:
            raise MessengerError("No story")
        document = getattr(story.media, "document", None)
        if (getattr(document, "size", 0) or 0) > MESSENGER_MEDIA_MAX_BYTES:
            raise MessengerError("Too large")
        data = await client.download_media(story.media, file=bytes)
        if not data:
            raise MessengerError("No attachment")
        return data, getattr(document, "mime_type", "") or "image/jpeg"

    async def async_send_status(self, text: str, photo: OutgoingMedia | None) -> None:
        """Publish a photo as a story for the own contacts."""
        from telethon.tl import functions, types

        client = self._require_client()
        if photo is None:
            raise StatusUnsupportedError("Telegram stories need a photo")
        upload = io.BytesIO(photo.data)
        upload.name = photo.filename
        await client(
            functions.stories.SendStoryRequest(
                peer=types.InputPeerSelf(),
                media=types.InputMediaUploadedPhoto(await client.upload_file(upload)),
                privacy_rules=[types.InputPrivacyValueAllowContacts()],
                caption=text or None,
                period=24 * 60 * 60,
            )
        )

    async def async_delete_status(self, status_id: str) -> None:
        """Take back an own story."""
        from telethon.tl import functions, types

        client = self._require_client()
        if not status_id.isdigit():
            raise MessageDeleteNotAllowed
        await client(
            functions.stories.DeleteStoriesRequest(types.InputPeerSelf(), [int(status_id)])
        )

    async def async_edit_message(
        self, chat_id: str, message_id: str, text: str
    ) -> None:
        """Check the original and edit it via MTProto."""
        client = self._require_client()
        msg_id = self._reply_int(message_id)
        if msg_id is None:
            raise MessageEditNotAllowed
        entity = await self._entity(chat_id)
        original = await client.get_messages(entity, ids=msg_id)
        if original is None:
            raise MessageEditNotAllowed
        channel = await self._edit_channel(entity, [original])
        allowed, deadline = self._editability(original, chat_id, channel)
        if not allowed or not message_window_open(deadline):
            raise MessageEditNotAllowed
        msg = await client.edit_message(entity, msg_id, text, parse_mode=None)
        self._emit_edit(msg, chat_id, channel)

    def _emit_edit(self, msg: Any, chat_id: str, channel: Any = None) -> None:
        edited_at = _iso(getattr(msg, "edit_date", None))
        if edited_at is not None:
            message = self._message(msg, chat_id, channel=channel)
            self._hub.emit_edit(
                KEY, chat_id, msg.id, message.text, edited_at,
                link=message.link, links=message.links, message=message.to_dict(),
            )

    async def _on_edit(self, event: Any) -> None:
        if event.chat_id is not None:
            self._emit_edit(event.message, str(event.chat_id))

    async def async_delete_message(self, chat_id: str, message_id: str) -> None:
        """Check the target peer before using Telegram's account-wide delete API."""
        client = self._require_client()
        if not message_id.isdigit() or not (msg_id := int(message_id)):
            raise MessageDeleteNotAllowed
        entity = await self._entity(chat_id)
        original = await client.get_messages(entity, ids=msg_id)
        if (
            original is None or original.id != msg_id
            or str(original.chat_id) != chat_id
            or self._hub.is_deleted(KEY, chat_id, msg_id)
        ):
            raise MessageDeleteNotAllowed
        channel = await self._edit_channel(entity, [original])
        allowed, deadline = self._deleteability(original, chat_id, channel)
        if not allowed or not message_window_open(deadline):
            raise MessageDeleteNotAllowed
        snapshot = self._message(original, chat_id, channel=channel).to_dict()
        await client.delete_messages(entity, [msg_id], revoke=True)
        self._hub.emit_deleted(KEY, chat_id, msg_id, snapshot)

    async def _forward_original(self, chat_id: str, message_id: str) -> tuple[Any, Any]:
        """Resolve the original in its peer, including account-wide message IDs."""
        client = self._require_client()
        if (
            not message_id.isascii() or not message_id.isdecimal()
            or not 0 < (msg_id := int(message_id)) < 2**31
            or self._hub.is_deleted(KEY, chat_id, msg_id)
        ):
            raise MessageForwardNotAllowed
        entity = await self._entity(chat_id)
        original = await client.get_messages(entity, ids=msg_id)
        if (
            original is None or original.id != msg_id
            or str(original.chat_id) != chat_id or original.action is not None
            or getattr(original, "noforwards", False)
            or getattr(getattr(original, "media", None), "ttl_seconds", None)
            or self._hub.is_deleted(KEY, chat_id, msg_id)
        ):
            raise MessageForwardNotAllowed
        return entity, original

    async def async_forward_message(
        self, chat_id: str, message_id: str, target_chat_id: str
    ) -> dict[str, Any]:
        """Forward using Telegram's original message and source peer."""
        client = self._require_client()
        target = await self._entity(target_chat_id)
        source, original = await self._forward_original(chat_id, message_id)
        sent = await client.forward_messages(target, original.id, from_peer=source)
        if sent is None:
            raise MessageForwardNotAllowed
        return self._message(sent, target_chat_id).to_dict()

    async def async_get_forward_source(
        self, chat_id: str, message_id: str
    ) -> MessengerMessage:
        """Normalize the original only if its source chat allows forwarding."""
        entity, original = await self._forward_original(chat_id, message_id)
        if getattr(await self._require_client().get_entity(entity), "noforwards", False):
            raise MessageForwardNotAllowed
        return self._message(original, chat_id)

    async def _on_delete(self, event: Any) -> None:
        chat_id = str(event.chat_id) if event.chat_id is not None else None
        for message_id in event.deleted_ids:
            self._hub.emit_deleted(KEY, chat_id, message_id)

    async def async_missing_messages(self, chat_id: str, ids: list[str]) -> set[str]:
        """Look up archived IDs in one MTProto request."""
        client = self._require_client()
        numeric = [int(mid) for mid in ids if mid.isdigit()]
        if not numeric:
            return set()
        entity = await self._entity(chat_id)
        messages = await client.get_messages(entity, ids=numeric)
        return {
            str(mid) for mid, original in zip(numeric, messages) if original is None
        }

    async def async_send_typing(self, chat_id: str) -> None:
        """Send a single MTProto typing action."""
        from telethon.tl import functions, types

        client = self._require_client()
        await client(functions.messages.SetTypingRequest(
            peer=await self._entity(chat_id), action=types.SendMessageTypingAction()
        ))

    async def async_react(
        self, chat_id: str, message_id: str, emoji: str, *, remove: bool
    ) -> None:
        """Set a Telegram reaction through MTProto."""
        from telethon.tl import functions, types

        client = self._require_client()
        entity = await self._entity(chat_id)
        msg_id = self._reply_int(message_id)
        if msg_id is None:
            raise MessengerError
        native_emoji = "❤" if emoji == "❤️" else emoji
        if remove:
            message = await client.get_messages(entity, ids=msg_id)
            if message is None:
                raise MessengerError
            # Keep other chosen reactions in Telegram's required order.
            chosen = sorted(
                (item for item in getattr(message.reactions, "results", [])
                 if item.chosen_order is not None),
                key=lambda item: item.chosen_order,
            )
            reactions = [
                item.reaction for item in chosen
                if reaction_emoji(getattr(item.reaction, "emoticon", "")) != emoji
            ]
        else:
            # Use a single quick reaction, compatible with non-Premium accounts.
            reactions = [types.ReactionEmoji(emoticon=native_emoji)]
        result = await client(
            functions.messages.SendReactionRequest(
                peer=entity, msg_id=msg_id, reaction=reactions,
            )
        )
        for update in getattr(result, "updates", []):
            if isinstance(update, types.UpdateMessageReactions) and update.msg_id == msg_id:
                from telethon import utils

                peers = {
                    utils.get_peer_id(peer): peer
                    for peer in [*result.users, *result.chats]
                }
                state = self._reaction_state(update.reactions, peers)
                self._hub.emit_reactions(KEY, chat_id, msg_id, state or ReactionState())
                return
        refreshed = await client.get_messages(entity, ids=msg_id)
        state = self._reaction_state(getattr(refreshed, "reactions", None))
        self._hub.emit_reactions(KEY, chat_id, msg_id, state or ReactionState())

    async def async_send_contact(
        self, chat_id: str, contact: ContactCard, reply_to: str | None = None
    ) -> dict[str, Any]:
        """Send the MTProto equivalent of sendContact as the linked user."""
        from telethon.tl.types import InputMediaContact

        client = self._require_client()
        entity = await self._entity(chat_id)
        msg = await client.send_message(
            entity,
            file=InputMediaContact(
                phone_number=contact["numbers"][0],
                first_name=contact["name"],
                last_name="",
                vcard=contact_vcard(contact),
            ),
            reply_to=self._reply_int(reply_to),
        )
        return (await self._dicts(entity, [msg], chat_id))[0]

    async def async_send_sticker(
        self, chat_id: str, media: OutgoingMedia, reply_to: str | None = None
    ) -> dict[str, Any]:
        """Send a static WebP or animated TGS sticker as a sticker document."""
        if media.mime not in ("image/webp", TGS_MIME):
            raise messenger_action_error("messenger_sticker_format")
        return await self.async_send_media(
            chat_id, replace(media, kind="sticker"), "", reply_to
        )

    async def async_send_media(
        self,
        chat_id: str,
        media: OutgoingMedia,
        caption: str,
        reply_to: str | None = None,
    ) -> dict[str, Any]:
        """Send a photo, video, voice message or file as the user."""
        client = self._require_client()
        if media.view_once and (chat_id.startswith("-") or not chat_id.isdigit()):
            # Telegram offers this only in private chats.
            raise messenger_action_error("messenger_view_once_unsupported")
        if media.view_once and media.kind not in ("photo", "video", "voice"):
            raise messenger_action_error("messenger_view_once_media_only")
        entity = await self._entity(chat_id)
        if media.kind == "voice":
            converted = await async_convert_voice(self.hass, media, "ogg")
            media = converted or replace(media, kind="audio")
        upload = io.BytesIO(media.data)
        upload.name = media.filename
        attributes = None
        if media.kind == "voice":
            from telethon.tl.types import DocumentAttributeAudio

            attributes = [DocumentAttributeAudio(duration=media.duration, voice=True)]
        elif media.kind == "sticker":
            from telethon.tl.types import DocumentAttributeSticker, InputStickerSetEmpty

            attributes = [
                DocumentAttributeSticker(alt="", stickerset=InputStickerSetEmpty())
            ]
        elif media.mime == "image/gif":
            from telethon.tl.types import DocumentAttributeAnimated

            # Ensure Telethon uploads a document even if the filename claims JPEG.
            if not media.filename.lower().endswith(".gif"):
                upload.name = "animation.gif"
            attributes = [DocumentAttributeAnimated()]
        check_action_allowed()
        msg = await client.send_file(
            entity,
            upload,
            attributes=attributes,
            caption=caption or None,
            reply_to=self._reply_int(reply_to),
            voice_note=media.kind == "voice",
            force_document=media.kind == "document",
            mime_type=media.mime,
            ttl=VIEW_ONCE_TTL if media.view_once else None,
        )
        return (await self._dicts(entity, [msg], chat_id))[0]

    async def async_mark_read(self, chat_id: str) -> None:
        """Mark the chat as read (also on the phone)."""
        client = self._require_client()
        entity = await self._entity(chat_id)
        await client.send_read_acknowledge(entity)

    async def async_unread_count(self, chat_id: str) -> int | None:
        """Unread count of one dialog, without listing all of them."""
        from telethon import functions

        client = self._require_client()
        entity = await self._entity(chat_id)
        peer = await client.get_input_entity(entity)
        res = await client(
            functions.messages.GetPeerDialogsRequest(peers=[peer])
        )
        dialogs = getattr(res, "dialogs", None) or []
        return int(getattr(dialogs[0], "unread_count", 0) or 0) if dialogs else None

    async def async_get_media(self, chat_id: str, message_id: str) -> tuple[bytes, str]:
        """Download the photo, voice message, video or file of a message."""
        client = self._require_client()
        if chat_id.startswith(STORY_PREFIX):
            return await self._story_media(chat_id, message_id)
        if not str(message_id).isdigit() or self._hub.is_deleted(
            KEY, chat_id, message_id
        ):
            raise MessengerError("Invalid message id")
        entity = await self._entity(chat_id)
        msg = await client.get_messages(entity, ids=int(message_id))
        if msg is None or msg.media is None:
            raise MessengerError("No attachment")
        if msg.document is not None and not msg.sticker and msg.web_preview is None:
            size = getattr(msg.document, "size", 0) or 0
            if size > MESSENGER_MEDIA_MAX_BYTES:
                raise MessengerError("Too large")
            data = await client.download_media(msg, file=bytes)
            mime = getattr(msg.document, "mime_type", "") or "application/octet-stream"
            return data, mime
        if not (msg.photo or msg.sticker):
            raise MessengerError("No attachment")
        if msg.sticker:
            size = getattr(msg.document, "size", 0) or 0
            if size > MESSENGER_MEDIA_MAX_BYTES:
                raise MessengerError("Too large")
            data = await client.download_media(msg, file=bytes)
            mime = getattr(msg.document, "mime_type", "") or "image/webp"
            if mime not in ("image/webp", "image/png", "image/jpeg"):
                raise MessengerError("Unsupported sticker")
            return data, mime
        data = await client.download_media(msg, file=bytes)
        return data, "image/jpeg"

    async def _on_new_message(self, event: Any) -> None:
        msg = event.message
        chat_id = str(event.chat_id)
        sender = msg.sender
        if sender is None and not msg.out:
            try:
                sender = await event.get_sender()
            except Exception:  # noqa: BLE001 - name is optional
                _LOGGER.debug("Sender of a Telegram message could not be resolved")
        quoted = None
        if _reply_id(msg):
            try:
                quoted = await msg.get_reply_message()
            except Exception:  # noqa: BLE001 - quote is optional
                quoted = None
        chat = event.chat
        if chat is None:
            try:
                chat = await event.get_chat()
            except Exception:  # noqa: BLE001
                chat = None
        self._hub.emit(
            {
                "type": "message",
                "module": KEY,
                "chat": {
                    "module": KEY,
                    "id": chat_id,
                    "name": _display_name(chat),
                    "kind": _chat_kind(chat) if chat is not None else "unknown",
                    "last_text": _preview(msg),
                    "last_out": bool(msg.out),
                    "last_ts": _iso(msg.date),
                    "last_message_id": msg.id,
                },
                "message": {
                    **self._message(
                        msg, chat_id, quoted, getattr(event, "_entities", None),
                        channel=chat,
                    ).to_dict(),
                    "sender_bot": bool(getattr(sender, "bot", False)),
                    "sender_unknown": sender is None,
                },
            }
        )

    async def _on_read(self, event: Any) -> None:
        """The other side read our messages."""
        if not event.outbox:
            return
        chat_id = str(event.chat_id)
        self._read_outbox[chat_id] = max(self._read_outbox.get(chat_id, 0), event.max_id)
        self._hub.emit(
            {"type": "read", "module": KEY, "chat_id": chat_id, "max_id": event.max_id, "outbox": True}
        )

    async def _on_read_inbox(self, event: Any) -> None:
        """We read the chat on another device (e.g. the phone)."""
        self._hub.emit(
            {
                "type": "read",
                "module": KEY,
                "chat_id": str(event.chat_id),
                "max_id": event.max_id,
                "outbox": False,
            }
        )
