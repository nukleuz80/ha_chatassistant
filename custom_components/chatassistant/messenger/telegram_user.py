"""Telegram as the user's own account (like the phone app), via Telethon."""
from __future__ import annotations

from datetime import datetime
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from ..const import (
    MESSENGER_MEDIA_MAX_BYTES,
    TELEGRAM_SESSION_STORE_KEY,
    TELEGRAM_SESSION_STORE_VERSION,
)
from .base import (
    STATUS_CONNECTED,
    STATUS_STARTING,
    STATUS_STOPPED,
    STATUS_UNAUTHORIZED,
    MessengerError,
    MessengerModule,
)

if TYPE_CHECKING:
    from . import MessengerHub

_LOGGER = logging.getLogger(__name__)

KEY = "telegram"
DEVICE_MODEL = "Home Assistant"
APP_NAME = "ChatAssistant"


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


async def async_import_telethon(hass: HomeAssistant) -> None:
    """Import Telethon in the executor (first import reads many files)."""

    def _import() -> None:
        import telethon  # noqa: F401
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
    )


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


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
        from telethon.errors import SessionPasswordNeededError

        try:
            await self._client.sign_in(
                phone=self._phone,
                code=code.replace(" ", ""),
                phone_code_hash=self._phone_code_hash,
            )
        except SessionPasswordNeededError:
            return False
        return True

    async def async_sign_in_password(self, password: str) -> None:
        """Finish the login with the 2FA password."""
        await self._client.sign_in(password=password)

    def session_string(self) -> str:
        """Return the authorized session."""
        return str(self._client.session.save())

    async def async_close(self) -> None:
        """Disconnect the temporary client."""
        if self._client is not None:
            client, self._client = self._client, None
            await client.disconnect()


class TelegramUserModule(MessengerModule):
    """The user's Telegram account."""

    key = KEY
    name = "Telegram"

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
        self._client: Any = None
        self._read_outbox: dict[str, int] = {}

    async def async_start(self) -> None:
        """Connect with the saved session and listen for messages."""
        self.status = STATUS_STARTING
        self.error = None
        if not self._session:
            self.status = STATUS_UNAUTHORIZED
            self.error = "not_logged_in"
            return
        await async_import_telethon(self.hass)
        from telethon import events

        self._client = _new_client(self._session, self._api_id, self._api_hash)
        await self._client.connect()
        if not await self._client.is_user_authorized():
            self.status = STATUS_UNAUTHORIZED
            self.error = "session_expired"
            await self._client.disconnect()
            self._client = None
            return

        self._client.add_event_handler(self._on_new_message, events.NewMessage())
        self._client.add_event_handler(self._on_read, events.MessageRead())
        self._client.add_event_handler(self._on_read_inbox, events.MessageRead(inbox=True))
        # Fill the entity cache so chats can be addressed by id
        await self._client.get_dialogs(limit=100)

        session = str(self._client.session.save())
        if session != self._session:
            self._session = session
            await async_save_session(self.hass, session)
        self.status = STATUS_CONNECTED

    async def async_stop(self) -> None:
        """Disconnect."""
        self.status = STATUS_STOPPED
        if self._client is not None:
            client, self._client = self._client, None
            await client.disconnect()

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

    def _message_dict(self, msg: Any, chat_id: str) -> dict[str, Any]:
        read_max = self._read_outbox.get(chat_id, 0)
        text = msg.message or ""
        if msg.action is not None and not text:
            text = "ℹ️"
        return {
            "module": KEY,
            "chat_id": chat_id,
            "id": msg.id,
            "text": text,
            "ts": _iso(msg.date),
            "out": bool(msg.out),
            "sender": "" if msg.out else _display_name(msg.sender),
            "media": _media_kind(msg),
            "link": _link_preview(msg),
            "links": _text_links(msg),
            "read": bool(msg.out and msg.id <= read_max),
            "sort": msg.id,
            "cursor": msg.id,
        }

    async def async_list_chats(self, limit: int) -> list[dict[str, Any]]:
        """Return the newest dialogs."""
        client = self._require_client()
        now = datetime.now().astimezone()
        chats: list[dict[str, Any]] = []
        async for dialog in client.iter_dialogs(limit=limit):
            chat_id = str(dialog.id)
            self._read_outbox[chat_id] = dialog.dialog.read_outbox_max_id or 0
            mute_until = getattr(dialog.dialog.notify_settings, "mute_until", None)
            last = dialog.message
            chats.append(
                {
                    "module": KEY,
                    "id": chat_id,
                    "name": dialog.name or "",
                    "unread": dialog.unread_count or 0,
                    "last_text": _preview(last),
                    "last_out": bool(last and last.out),
                    "last_ts": _iso(dialog.date),
                    "kind": _chat_kind(dialog.entity),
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
        return [self._message_dict(m, chat_id) for m in reversed(messages)]

    async def async_send_text(self, chat_id: str, text: str) -> dict[str, Any]:
        """Send a message as the user."""
        client = self._require_client()
        entity = await self._entity(chat_id)
        msg = await client.send_message(entity, text)
        return self._message_dict(msg, chat_id)

    async def async_mark_read(self, chat_id: str) -> None:
        """Mark the chat as read (also on the phone)."""
        client = self._require_client()
        entity = await self._entity(chat_id)
        await client.send_read_acknowledge(entity)

    async def async_get_media(self, chat_id: str, message_id: str) -> tuple[bytes, str]:
        """Download the photo of a message."""
        client = self._require_client()
        if not str(message_id).isdigit():
            raise MessengerError("Invalid message id")
        entity = await self._entity(chat_id)
        msg = await client.get_messages(entity, ids=int(message_id))
        if msg is None or not (msg.photo or msg.sticker or _image_document(msg)):
            raise MessengerError("No photo")
        if _image_document(msg):
            data = await client.download_media(msg, file=bytes)
            return data, msg.document.mime_type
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
        if msg.sender is None and not msg.out:
            try:
                await event.get_sender()
            except Exception:  # noqa: BLE001 - name is optional
                _LOGGER.debug("Sender of a Telegram message could not be resolved")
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
                    "kind": _chat_kind(chat) if chat is not None else "user",
                    "last_text": _preview(msg),
                    "last_out": bool(msg.out),
                    "last_ts": _iso(msg.date),
                },
                "message": self._message_dict(msg, chat_id),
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
