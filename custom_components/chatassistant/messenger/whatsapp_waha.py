"""WhatsApp as a linked device (like WhatsApp Web) through a local WAHA gateway."""
from __future__ import annotations

import asyncio
import base64
from collections import OrderedDict
from contextlib import suppress
from dataclasses import dataclass, replace
from datetime import UTC, datetime
import json
import logging
import re
from time import time
from typing import TYPE_CHECKING, Any
from urllib.parse import quote, urlparse

import aiohttp

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from ..const import MESSENGER_MEDIA_MAX_BYTES
from ..texts import home_text
from .base import (
    CALL_RING_SECONDS,
    QR_EXPIRED,
    STATUS_CONNECTED,
    STATUS_ERROR,
    STATUS_PAIRING,
    STATUS_STARTING,
    STATUS_STOPPED,
    STATUS_UNAUTHORIZED,
    CallRejectUnsupportedError,
    ContactCard,
    GroupManagementUnsupportedError,
    MemberTagUnsupportedError,
    MessageDeleteNotAllowed,
    MessageEditNotAllowed,
    MessageForwardNotAllowed,
    MessengerError,
    MessengerMessage,
    MessengerModule,
    MessengerPresence,
    MessengerSendUnconfirmedError,
    OutgoingMedia,
    ReactionState,
    animation_kind,
    contact_from_vcards,
    contact_vcard,
    ephemeral_dict,
    error_summary,
    group_event_dict,
    location_dict,
    mention_entry,
    message_window_open,
    messenger_action_error,
    poll_dict,
    reaction_emoji,
    single_message_media,
    text_matches,
)
from .media import async_convert_voice
from .whatsapp_avatars import AVATAR_PREFIX, AvatarUnavailableError, WhatsAppAvatars

if TYPE_CHECKING:
    from . import MessengerHub

_LOGGER = logging.getLogger(__name__)

KEY = "whatsapp"
STATUS_CHAT = "status@broadcast"
STATUS_SECONDS = 24 * 60 * 60
# Longer than this, a ringing call is shown without a name.
LID_LOOKUP_SECONDS = 3

EVENTS = (
    "session.status",
    "message.any",
    "message.ack",
    "message.reaction",
    "message.edited",
    "message.revoked",
    "presence.update",
    # Engine-dependent in WAHA (e.g. WEBJS/NOWEB/GOWS); handled when emitted.
    "poll.vote",
    "call.received",
    "call.accepted",
    "call.rejected",
    "group.v2.participants",
    "group.v2.update",
)
# An internal ID must not hold up the messages after it for long.
PHONE_LOOKUP_SECONDS = 3
PHONE_RETRY_SECONDS = 300
PHONE_PAUSE_SECONDS = 30
REACTION_CACHE = 2000
EDIT_WINDOW = 15 * 60
DELETE_WINDOW = 2 * 24 * 60 * 60
PRESENCE_CACHE = 512
ACK_READ = 3
SEARCH_SCAN = 1000
_SEND_PATHS = {
    "photo": "/api/sendImage",
    "video": "/api/sendVideo",
    "voice": "/api/sendVoice",
    "sticker": "/api/sendSticker",
}
_STATUS_MAP = {
    "WORKING": STATUS_CONNECTED,
    "SCAN_QR_CODE": STATUS_PAIRING,
    "STARTING": STATUS_STARTING,
    "STOPPED": STATUS_STOPPED,
    "FAILED": STATUS_ERROR,
    # WhatsApp asks for more than the QR code: finished in the WAHA dashboard
    "PASSKEY_REQUIRED": STATUS_UNAUTHORIZED,
    "PASSKEY_CONFIRMATION_REQUIRED": STATUS_UNAUTHORIZED,
}
_PASSKEY_ERRORS = {
    "PASSKEY_REQUIRED": "passkey_required",
    "PASSKEY_CONFIRMATION_REQUIRED": "passkey_confirmation",
}
_MEDIA_LABELS = {
    "photo": "📷",
    "sticker": "🙂",
    "voice": "🎤",
    "video": "🎬",
    "audio": "🎵",
    "document": "📎",
    "other": "📎",
}


class WahaNotFoundError(MessengerError):
    """The gateway answered 404."""


class WahaUnavailableError(MessengerError):
    """The gateway cannot be reached or has a problem of its own."""


def _iso(timestamp: Any) -> str | None:
    try:
        return datetime.fromtimestamp(float(timestamp), UTC).isoformat()
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _skip_chat(chat_id: str) -> bool:
    return not chat_id or chat_id == STATUS_CHAT


def _chat_kind(chat_id: str) -> str:
    if chat_id.endswith("@g.us"):
        return "group"
    if chat_id.endswith("@newsletter"):
        return "channel"
    return "user"


def _media_kind(payload: dict[str, Any]) -> str | None:
    if not payload.get("hasMedia"):
        return None
    media = payload.get("media") or {}
    mime = str(media.get("mimetype") or "")
    if mime == "image/webp":
        return "sticker"
    if mime.startswith("image/"):
        return "photo"
    if mime.startswith("video/"):
        return "video"
    if mime.startswith("audio/"):
        return "voice" if "ogg" in mime or "opus" in mime else "audio"
    if mime:
        return "document"
    return "other"


def _shared_contact(
    payload: dict[str, Any], raw_message: dict[str, Any]
) -> ContactCard | None:
    cards = payload.get("vCards")
    cards = list(cards) if isinstance(cards, list) else []
    body = payload.get("body")
    if isinstance(body, str) and body.lstrip().upper().startswith("BEGIN:VCARD"):
        cards.append(body)
    single = raw_message.get("contactMessage")
    if isinstance(single, dict):
        cards.append(single.get("vcard") or single.get("vCard"))
    group = raw_message.get("contactsArrayMessage")
    if isinstance(group, dict) and isinstance(group.get("contacts"), list):
        cards.extend(
            card.get("vcard") or card.get("vCard")
            for card in group["contacts"] if isinstance(card, dict)
        )
    return contact_from_vcards(cards)


def _is_forwarded(payload: dict[str, Any]) -> bool:
    """Read WEBJS flags and the current message's NOWEB/GOWS context."""
    raw = payload.get("_data")
    raw = raw if isinstance(raw, dict) else {}
    message = raw.get("message") or raw.get("Message")
    fields = [payload, raw]
    if isinstance(message, dict):
        fields.extend(
            context
            for content in message.values() if isinstance(content, dict)
            if isinstance(context := content.get("contextInfo"), dict)
        )
    return any(
        field.get("isForwarded") is True
        or (
            isinstance(score := field.get("forwardingScore"), int) and score > 0
        )
        for field in fields
    )


def _file_info(payload: dict[str, Any]) -> dict[str, Any] | None:
    media = payload.get("media") if payload.get("hasMedia") else None
    if not isinstance(media, dict):
        return None
    mime = str(media.get("mimetype") or "")
    if mime.startswith("image/"):
        return None
    return {"name": str(media.get("filename") or ""), "size": 0, "mime": mime}


def _reply(payload: dict[str, Any]) -> dict[str, Any] | None:
    quoted = payload.get("replyTo")
    if not isinstance(quoted, dict) or not quoted.get("id"):
        return None
    participant = str(quoted.get("participant") or "")
    return {
        "id": str(quoted["id"]),
        "text": str(quoted.get("body") or "")[:200],
        "sender": participant.split("@")[0],
    }


def _sender_name(payload: dict[str, Any]) -> str:
    """Best effort: engines put the push name in different places."""
    data = payload.get("_data") or {}
    info = data.get("Info") if isinstance(data, dict) else None
    for value in (
        payload.get("notifyName"),
        payload.get("pushName"),
        data.get("notifyName") if isinstance(data, dict) else None,
        data.get("pushName") if isinstance(data, dict) else None,
        info.get("PushName") if isinstance(info, dict) else None,
    ):
        if value:
            return str(value)
    author = payload.get("participant") or payload.get("author") or ""
    return str(author).split("@")[0]


def _reactor_id(jid: str) -> str:
    """Use the same phone JID for history and live reactions."""
    number, _, server = jid.partition("@")
    return f"{number}@c.us" if server == "s.whatsapp.net" else jid


def _event_chat(payload: dict[str, Any]) -> str:
    """Return the chat of a message event.

    GOWS has no recipient for own private messages, and names the own account
    as the recipient in groups. The message ID always contains the chat.
    """
    recipient = payload.get("to") if payload.get("fromMe") else None
    named = str(recipient or payload.get("from") or "")
    chat_id = _id_chat(str(payload.get("id") or ""))
    if not chat_id or (chat_id.endswith("@lid") and named.endswith("@c.us")):
        return named
    return chat_id


def _id_chat(message_id: str) -> str:
    """Return the chat inside a WAHA message ID."""
    parts = message_id.split("_", 2)
    return parts[1] if len(parts) == 3 and "@" in parts[1] else ""


def _alternative_id(payload: dict[str, Any], lid: str) -> str:
    """Return the phone number an engine names next to an internal ID."""
    raw = payload.get("_data")
    if not isinstance(raw, dict):
        return ""
    info, key = raw.get("Info"), raw.get("key")
    found: Any = None
    if isinstance(info, dict) and info.get("Chat") == lid:
        found = info.get("RecipientAlt" if info.get("IsFromMe") else "SenderAlt")
    elif isinstance(key, dict) and key.get("remoteJid") == lid:
        found = key.get("remoteJidAlt")
    return _phone_id(found)


def _phone_id(jid: Any) -> str:
    phone = re.sub(r":\d+(?=@)", "", _reactor_id(str(jid or "")))
    return phone if phone.endswith("@c.us") else ""


@dataclass(frozen=True, slots=True)
class _WahaReaction:
    emoji: str = ""
    name: str = ""
    revision: int = 0


def _preview(payload: dict[str, Any] | None) -> str:
    if not payload:
        return ""
    text = str(payload.get("body") or "")
    kind = _media_kind(payload)
    if kind:
        return f"{_MEDIA_LABELS[kind]} {text}".strip()
    return text


class WahaClient:
    """Small REST client for the WAHA gateway."""

    def __init__(self, hass: HomeAssistant, url: str, api_key: str) -> None:
        """Initialize the client."""
        self.hass = hass
        self.url = url.rstrip("/")
        self.api_key = api_key

    async def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: Any = None,
        timeout: float = 20,
        raw: bool = False,
        send: bool = False,
    ) -> Any:
        """Call the gateway and return JSON (or bytes and content type).

        With ``send``, an answer lost or unreadable after the request went
        out raises MessengerSendUnconfirmedError: WhatsApp may have the message.
        """
        session = async_get_clientsession(self.hass)
        try:
            async with session.request(
                method,
                f"{self.url}{path}",
                headers={
                    "X-Api-Key": self.api_key,
                    # Asked for JSON, WAHA wraps pictures such as the QR code in it
                    "Accept": "*/*" if raw else "application/json",
                },
                params=params,
                json=json_body,
                timeout=aiohttp.ClientTimeout(total=timeout),
            ) as resp:
                if resp.status == 401:
                    raise MessengerError("WAHA rejected the API key")
                if resp.status == 404:
                    raise WahaNotFoundError(f"Not found: {path}")
                if send and resp.status in (502, 504):
                    # A proxy lost the answer: WAHA may have sent the message
                    raise MessengerSendUnconfirmedError(f"WAHA error {resp.status}")
                if resp.status >= 400:
                    text = (await resp.text())[:200]
                    error = (
                        WahaUnavailableError
                        if resp.status == 429 or resp.status >= 500
                        else MessengerError
                    )
                    raise error(f"WAHA error {resp.status}: {text}")
                if raw:
                    if (resp.content_length or 0) > MESSENGER_MEDIA_MAX_BYTES:
                        raise MessengerError("File too large")
                    return await resp.read(), resp.content_type
                if resp.content_type == "application/json":
                    return await resp.json()
                return await resp.text()
        except (aiohttp.ClientConnectorError, aiohttp.ConnectionTimeoutError) as err:
            raise WahaUnavailableError(f"WAHA not reachable: {err}") from err
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            if send:
                raise MessengerSendUnconfirmedError(
                    f"WAHA answer lost: {type(err).__name__}"
                ) from err
            if isinstance(err, aiohttp.ClientError):
                raise WahaUnavailableError(f"WAHA not reachable: {err}") from err
            raise


async def async_test_connection(hass: HomeAssistant, url: str, api_key: str) -> None:
    """Raise MessengerError if the gateway cannot be used."""
    try:
        sessions = await WahaClient(hass, url, api_key).request(
            "GET", "/api/sessions", params={"all": "true"}, timeout=10
        )
    except (TimeoutError, ValueError) as err:
        # ValueError: an answer that claims JSON but cannot be decoded
        raise MessengerError(f"WAHA not reachable: {type(err).__name__}") from err
    if not isinstance(sessions, list):
        # Any other web page answering 200 is not the gateway
        raise MessengerError("No WAHA gateway at this address")


class WahaWhatsAppModule(MessengerModule):
    """The user's WhatsApp account, linked through WAHA."""

    key = KEY
    name = "WhatsApp"
    capabilities = frozenset(
        {"any_reaction", "contact_send",
         "delete_for_all", "edit", "forward",
         "group_create", "location", "media_send", "member_tags", "mentions",
         "presence", "reactions", "read_receipts", "status", "status_photo",
         "status_text", "sticker_send", "typing", "voice_send"}
    )

    def __init__(
        self,
        hass: HomeAssistant,
        hub: MessengerHub,
        url: str,
        api_key: str,
        session: str,
        *,
        subscribe_presence: bool = False,
    ) -> None:
        """Initialize the module."""
        super().__init__()
        self.hass = hass
        self._hub = hub
        self._client = WahaClient(hass, url, api_key)
        self._session = session
        self._avatars = WhatsAppAvatars(hass, self._async_renew_avatar)
        self._subscribe_presence = subscribe_presence
        self._presence_chats: tuple[str, ...] = ()
        self._presence_wakeup = asyncio.Event()
        self._presence_generation = 0
        self._names: dict[str, str] = {}
        # Chats as WAHA lists them, and phone numbers of internal IDs
        self._listed: set[str] = set()
        self._phones: dict[str, str] = {}
        self._phone_retry: dict[str, float] = {}
        self._phone_pause = 0.0
        self._own_jids: set[str] = set()
        self._callers: dict[str, str] = {}
        self._reactions: OrderedDict[str, dict[str, _WahaReaction]] = OrderedDict()
        self._reaction_revision = 0
        self._edits: OrderedDict[tuple[str, str, str], tuple[float, str]] = (
            OrderedDict()
        )
        self._message_ids: OrderedDict[tuple[str, str, str], str] = OrderedDict()
        self._polls: OrderedDict[tuple[str, str], dict[str, Any]] = OrderedDict()
        self._task: asyncio.Task[None] | None = None
        self._stopping = False
        self._restarted_failed = False
        # WAHA marks a QR code that nobody scanned in time as FAILED without a
        # reason. Only then, after a code this module saw by event and with no
        # sign of a linked account, the card offers a new code (qr_expired).
        self._qr_shown = False
        self._paired = False
        # This module created or (re)started the session: its history is known
        self._own_start = False
        self._account_conflict = False
        # Bumped by every status change: answers of older requests are dropped
        self._status_epoch = 0
        self._restart_lock = asyncio.Lock()
        self._restart_task: asyncio.Task[Any] | None = None

    @property
    def reply_scope(self) -> str:
        """Bind automatic replies to this gateway and session as well as the account."""
        if self._account_conflict:
            return ""
        return self._hub.chat_reference(KEY, f"{self._client.url}\0{self._session}")

    @property
    def _s(self) -> str:
        return quote(self._session, safe="")

    @staticmethod
    def _chat_path(chat_id: str) -> str:
        return quote(chat_id, safe="@.")

    async def async_start(self) -> None:
        """Start the event loop; it connects and keeps reconnecting."""
        self.status = STATUS_STARTING
        self._stopping = False
        self._task = self.hass.async_create_background_task(
            self._run(), name="chatassistant_waha_events"
        )

    async def async_stop(self) -> None:
        """Stop listening (the WhatsApp session in WAHA keeps running)."""
        self._stopping = True
        self.status = STATUS_STOPPED
        self._avatars.clear()
        if self._restart_task is not None:
            self._restart_task.cancel()
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    def _set_status(
        self, waha_status: str | None, *, seen: bool = True, reason: bool = False
    ) -> None:
        """Apply a WAHA session status.

        ``seen`` is False for answers of the session info, which tell nothing
        about how the session got there, unless this module started it.
        ``reason`` marks a FAILED status that names another cause than the QR code.
        """
        if self._stopping:
            return
        self._status_epoch += 1
        status = _STATUS_MAP.get(str(waha_status or ""), STATUS_STARTING)
        if status == STATUS_PAIRING:
            # Another account may be linked next
            self._avatars.clear()
            self.account_ids = ()
            self._own_jids = set()
            # A session info does not prove a new code, but does not
            # disprove one already known either
            if seen or self._own_start:
                self._qr_shown = True
        elif status == STATUS_CONNECTED:
            self._paired = True
            self._qr_shown = False
        elif status != STATUS_ERROR:
            # Only a code that was still shown right before FAILED ran out
            self._qr_shown = False
        error = _PASSKEY_ERRORS.get(str(waha_status or ""))
        if status == STATUS_ERROR:
            expired = self._qr_shown or self.error == QR_EXPIRED
            error = QR_EXPIRED if expired and not (self._paired or reason) else "failed"
            self._qr_shown = False
        if status == self.status and error == self.error:
            return
        self.status = status
        self.error = error
        if status == STATUS_CONNECTED:
            self._restarted_failed = False
            self._presence_wakeup.set()
        else:
            self._presence_generation += 1
        self._hub.emit({"type": "status", **self.as_dict()})

    @staticmethod
    def _account_identity(me: dict[str, Any]) -> tuple[str, ...]:
        """Ignore device numbers, which change with each new link."""
        return tuple(
            re.sub(r":\d+(?=@)", "", _reactor_id(str(me.get(key) or "")))
            for key in ("id", "lid")
        )

    def _note_account(self, me: Any, *, current: bool = True) -> None:
        """Take the linked account; an outdated answer only adds to a known one."""
        if isinstance(me, dict):
            self._paired = True
            if self.error == QR_EXPIRED and not self._stopping:
                # A linked account: the failure was not about the QR code
                self.error = "failed"
                self._hub.emit({"type": "status", **self.as_dict()})
            ids = self._account_identity(me)
            confirmed = current and any(ids) and self._account_conflict
            if confirmed:
                self._account_conflict = False
            jids = [
                _reactor_id(jid) if isinstance(jid := me.get(key), str) else ""
                for key in ("id", "lid")
            ]
            known_ids = (*self.account_ids, "", "")[:2]
            if current:
                # Without a common id nothing proves that it is still the same account
                same = next(
                    (
                        known == new
                        for known, new in zip(known_ids, ids, strict=True)
                        if known and new
                    ),
                    False,
                )
                if same:
                    ids = tuple(
                        new or known for known, new in zip(known_ids, ids, strict=True)
                    )
                elif any(ids) and any(known_ids):
                    self._avatars.clear()
                    self._own_jids = set()
                self._own_jids |= {jid for jid in jids if jid}
            else:
                if any(
                    known and known != new
                    for known, new in zip(known_ids, ids, strict=True)
                ):
                    return
                # Keep what a newer status gave (with its device number) and
                # only add what is still missing
                self._own_jids |= {
                    jid for known, jid in zip(known_ids, jids, strict=True)
                    if jid and not known
                }
                ids = tuple(
                    known or new for known, new in zip(known_ids, ids, strict=True)
                )
            if any(ids) and (confirmed or ids != self.account_ids):
                self.account_ids = ids
                if self.status == STATUS_CONNECTED and not self._stopping:
                    # The status itself may stay the same
                    self._hub.emit({"type": "status", **self.as_dict()})

    def _apply_info(self, info: Any, epoch: int) -> None:
        """Take a session info unless a newer status arrived meanwhile.

        While a restart runs, its own answer decides the status.
        """
        if not isinstance(info, dict):
            return
        self._note_account(info.get("me"), current=epoch == self._status_epoch)
        status = info.get("status")
        # A new code during a restart is newer than the restart's own answer
        locked = self._restart_lock.locked() and status != "SCAN_QR_CODE"
        if epoch == self._status_epoch and status and not locked:
            self._set_status(status, seen=False)

    async def _ensure_session(self) -> None:
        epoch = self._status_epoch
        try:
            info = await self._client.request("GET", f"/api/sessions/{self._s}")
        except WahaNotFoundError:
            self._own_start = True
            info = await self._client.request(
                "POST", "/api/sessions", json_body={"name": self._session, "start": True}
            )
        status = info.get("status") if isinstance(info, dict) else None
        if isinstance(info, dict):
            self._note_account(info.get("me"), current=epoch == self._status_epoch)
        if epoch != self._status_epoch:
            # A newer status (or the restart button) won meanwhile
            return
        # An expired QR code waits for the button, never restarts by itself,
        # also when the code ran out while the event connection was down
        expired = self.error == QR_EXPIRED or (self._qr_shown and not self._paired)
        if (
            status == "STOPPED"
            or (status == "FAILED" and not self._restarted_failed and not expired)
        ) and not self._restart_lock.locked():
            action = "start" if status == "STOPPED" else "restart"
            self._restarted_failed = status == "FAILED"
            self._own_start = True
            async with self._restart_lock:
                posted = await self._client.request(
                    "POST", f"/api/sessions/{self._s}/{action}"
                )
                if isinstance(posted, dict):
                    self._note_account(
                        posted.get("me"), current=epoch == self._status_epoch
                    )
                    if posted.get("status") == "WORKING":
                        self._paired = True
                info = await self._client.request("GET", f"/api/sessions/{self._s}")
        self._apply_info(info, epoch)

    async def async_restart_pairing(self) -> None:
        """Start the session again after its QR code ran out (admin button)."""
        if (
            self.status != STATUS_ERROR
            or self.error != QR_EXPIRED
            or self._paired
            or self._restart_lock.locked()
        ):
            raise MessengerError("WhatsApp is not waiting for a new QR code")
        async with self._restart_lock:
            self._restarted_failed = True
            self._own_start = True
            # Before the request: WAHA may report the new code while it runs
            self._set_status("STARTING")
            epoch = self._status_epoch
            # async_stop() cancels a request still running
            self._restart_task = asyncio.current_task()
            try:
                info = await self._client.request(
                    "POST", f"/api/sessions/{self._s}/restart"
                )
            except BaseException as err:
                if epoch == self._status_epoch:
                    # Nothing newer arrived: the code is still expired
                    self._qr_shown = True
                    self._set_status("FAILED")
                if self._stopping and isinstance(err, asyncio.CancelledError):
                    raise MessengerError("WhatsApp was stopped") from err
                raise
            finally:
                self._restart_task = None
        # Outside the lock, which keeps other session answers out meanwhile
        self._apply_info(info, epoch)

    async def _run(self) -> None:
        backoff = 2
        session = async_get_clientsession(self.hass)
        ws_url = self._client.url.replace("http", "ws", 1) + "/ws"
        params = [("session", self._session), ("x-api-key", self._client.api_key)]
        params += [("events", event) for event in EVENTS]
        while not self._stopping:
            try:
                await self._ensure_session()
                async with session.ws_connect(ws_url, params=params, heartbeat=30) as ws:
                    backoff = 2
                    # Changes during the handshake send no event: ask once
                    epoch = self._status_epoch
                    try:
                        info = await self._client.request(
                            "GET", f"/api/sessions/{self._s}"
                        )
                    except (
                        MessengerError, aiohttp.ClientError, TimeoutError, ValueError
                    ) as err:
                        # ValueError: an answer that cannot be decoded.
                        # The events still arrive; the next one brings the status
                        _LOGGER.debug(
                            "WAHA session status unavailable: %s", type(err).__name__
                        )
                    else:
                        self._apply_info(info, epoch)
                    await self._listen(ws)
                if self.status == STATUS_CONNECTED:
                    self._set_status("STARTING")
            except asyncio.CancelledError:
                raise
            except MessengerError as err:
                if "API key" in str(err):
                    self.status = STATUS_UNAUTHORIZED
                    self.error = "invalid_api_key"
                    self._hub.emit({"type": "status", **self.as_dict()})
                    break
                if self.error == QR_EXPIRED:
                    # The gateway outage must not turn the old code into a
                    # reason to restart by itself once it is back
                    self._qr_shown = True
                self.status = STATUS_ERROR
                self.error = error_summary(err)
                self._hub.emit({"type": "status", **self.as_dict()})
            except (aiohttp.ClientError, TimeoutError, ValueError) as err:
                # Handshake exceptions include the socket URL with the API key.
                _LOGGER.debug("WAHA event connection lost: %s", type(err).__name__)
                if self.status == STATUS_CONNECTED:
                    self.status = STATUS_STARTING
                    self._hub.emit({"type": "status", **self.as_dict()})
            if self._stopping:
                break
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 60)

    async def _listen(self, ws: aiohttp.ClientWebSocketResponse) -> None:
        task = None
        if self._subscribe_presence:
            self._presence_wakeup.set()
            task = self.hass.async_create_background_task(
                self._async_subscribe_presences(), name="chatassistant_waha_presence"
            )
        try:
            async for msg in ws:
                if msg.type == aiohttp.WSMsgType.TEXT:
                    await self._handle_event(json.loads(msg.data))
                elif msg.type in (aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.ERROR):
                    break
        finally:
            if task is not None:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task

    async def _async_subscribe_presences(self) -> None:
        """Subscribe once per contact and gateway connection."""
        subscribed: OrderedDict[str, None] = OrderedDict()
        generation = self._presence_generation
        while True:
            await self._presence_wakeup.wait()
            self._presence_wakeup.clear()
            if generation != self._presence_generation:
                subscribed.clear()
                generation = self._presence_generation
            for chat_id in self._presence_chats:
                if (
                    self.status != STATUS_CONNECTED
                    or generation != self._presence_generation
                ):
                    break
                if chat_id in subscribed:
                    subscribed.move_to_end(chat_id)
                    continue
                path = f"/api/{self._s}/presence/{self._chat_path(chat_id)}/subscribe"
                try:
                    await self._client.request("POST", path, timeout=5)
                except (MessengerError, TimeoutError):
                    _LOGGER.debug("Could not subscribe to WAHA contact presence")
                else:
                    subscribed[chat_id] = None
                    if len(subscribed) > PRESENCE_CACHE:
                        subscribed.popitem(last=False)

    async def _known_chat(
        self, chat_id: str, payload: dict[str, Any] | None = None, *, ask: bool = False
    ) -> str:
        """Return the listed chat for an internal WhatsApp ID.

        Events may name a person by "@lid" while the chat list uses the phone
        number. Without this, one conversation shows up as two chats.
        """
        if not chat_id.endswith("@lid"):
            return chat_id
        if phone := _alternative_id(payload or {}, chat_id):
            self._phones[chat_id] = phone
        elif chat_id not in self._phones and (ask or chat_id not in self._listed):
            await self._async_find_phone(chat_id, ask)
        phone = self._phones.get(chat_id, "")
        if not phone or (chat_id in self._listed and phone not in self._listed):
            return chat_id
        return phone

    async def _async_find_phone(self, lid: str, ask: bool) -> None:
        """Ask WAHA once; a gateway that does not answer gets a break."""
        now = time()
        if not ask and now < max(self._phone_pause, self._phone_retry.get(lid, 0)):
            return
        self._phone_retry[lid] = now + PHONE_RETRY_SECONDS
        try:
            async with asyncio.timeout(PHONE_LOOKUP_SECONDS):
                answer = await self._client.request(
                    "GET", f"/api/{self._s}/lids/{self._chat_path(lid)}"
                )
        except (MessengerError, TimeoutError, ValueError) as err:
            self._phone_pause = time() + PHONE_PAUSE_SECONDS
            _LOGGER.debug("No number for a WhatsApp ID: %s", type(err).__name__)
            return
        if isinstance(answer, dict) and (phone := _phone_id(answer.get("pn"))):
            self._phones[lid] = phone

    def canonical_chat_id(self, chat_id: str) -> str:
        """Use only known local aliases when grouping recipients."""
        return self._phones.get(chat_id, chat_id)

    def _same_chat(self, chat_id: str) -> tuple[str, ...]:
        """Return all IDs of a chat, the given one first."""
        phone = self.canonical_chat_id(chat_id)
        return tuple(dict.fromkeys(
            (chat_id, phone, *(lid for lid, pn in self._phones.items() if pn == phone))
        ))

    def _belongs(self, chat_id: str, message_id: str) -> bool:
        return _id_chat(message_id) in self._same_chat(chat_id)

    def _known_id(self, chat_id: str, message_id: str) -> str:
        """Return the ID under which this message is already known."""
        parts = message_id.split("_", 3)
        if len(parts) < 3:
            return message_id
        return self._message_ids.get((chat_id, parts[0], parts[2]), message_id)

    def _variants(self, chat_id: str, message_id: str) -> list[tuple[str, str]]:
        """Return a message under every ID of its chat, the given one first."""
        chats = self._same_chat(chat_id)
        parts = message_id.split("_", 2)
        ids = [message_id]
        if len(parts) == 3 and parts[1] in chats:
            ids += [
                f"{parts[0]}_{chat}_{parts[2]}" for chat in chats if chat != parts[1]
            ]
        return [(chat, item) for chat in chats for item in ids]

    def _is_deleted(self, chat_id: str, message_id: str) -> bool:
        return any(
            self._hub.is_deleted(KEY, chat, item)
            for chat, item in self._variants(chat_id, message_id)
        )

    async def _handle_event(self, event: dict[str, Any]) -> None:
        name = event.get("event")
        payload = event.get("payload") or {}
        if name == "session.status":
            if event.get("session", self._session) != self._session:
                return
            self._note_account(event.get("me"))
            statuses = payload.get("statuses")
            history = [
                item.get("status")
                for item in (statuses if isinstance(statuses, list) else [])
                if isinstance(item, dict)
            ]
            if "WORKING" in history:
                self._paired = True
            elif len(history) > 1:
                # WAHA's own history: was the code on screen right before?
                self._qr_shown = history[-2] == "SCAN_QR_CODE"
            data = payload.get("data")
            self._set_status(
                payload.get("status"),
                reason=isinstance(data, dict) and bool(data.get("reason")),
            )
        elif name == "presence.update":
            if event.get("session", self._session) == self._session:
                chat_id = await self._known_chat(str(payload.get("id") or ""))
                self._handle_presence({**payload, "id": chat_id})
        elif name == "message.edited":
            if event.get("session", self._session) == self._session:
                await self._handle_edit(payload)
        elif name == "message.revoked":
            if event.get("session", self._session) == self._session:
                await self._handle_revoked(payload)
        elif name == "message.reaction":
            reaction = payload.get("reaction") or {}
            message_id = str(reaction.get("messageId") or "")
            # The target ID contains the chat, including the group for reactions
            # whose sender is a participant.
            parts = message_id.split("_", 2)
            chat_id = parts[1] if len(parts) == 3 else ""
            own = payload.get("fromMe")
            actor = _reactor_id(
                str(payload.get("participant") or payload.get("from") or "")
            )
            chat_id = await self._known_chat(chat_id, payload)
            message_id = self._known_id(chat_id, message_id)
            if chat_id and not _skip_chat(chat_id) and (own or actor):
                self._apply_reaction(
                    chat_id, message_id, "" if own else actor,
                    str(reaction.get("text") or ""),
                    self._names.get(actor) or _sender_name(payload) or actor.split("@")[0],
                )
        elif name == "poll.vote":
            await self._handle_poll_vote(payload)
        elif name in ("call.received", "call.accepted", "call.rejected"):
            if event.get("session", self._session) == self._session:
                self._handle_call(name, payload)
        elif name in ("group.v2.participants", "group.v2.update"):
            self._handle_group_event(name, payload)
        elif name == "message.any":
            if event.get("session", self._session) != self._session:
                return
            # A delayed message cannot establish a new account. Suspend grants
            # on contradictory IDs until session information confirms the owner.
            me = event.get("me")
            if isinstance(me, dict) and self.account_ids and not self._account_conflict:
                ids = self._account_identity(me)
                matches = [
                    known == new
                    for known, new in zip(self.account_ids, ids, strict=False)
                    if known and new
                ]
                if any(ids) and (not matches or not all(matches)):
                    self._account_conflict = True
                    self._status_epoch += 1
                    self._hub.emit({"type": "status", **self.as_dict()})
            if "editedMessageId" in payload:
                await self._handle_edit(payload)
                return
            if "revokedMessageId" in payload:
                await self._handle_revoked({"after": payload, **payload})
                return
            chat_id = _event_chat(payload)
            if _skip_chat(chat_id):
                return
            # Keep the exclusion even if a status update arrives during lookup.
            conflict = self._account_conflict
            chat_id = await self._known_chat(chat_id, payload)
            message = self._message(payload, chat_id)
            if not payload.get("fromMe") and _chat_kind(chat_id) == "user" and chat_id not in self._names:
                self._names[chat_id] = message.sender or chat_id.split("@")[0]
            self._hub.emit(
                {
                    "type": "message",
                    **({"account_conflict": True} if conflict else {}),
                    "module": KEY,
                    "chat": {
                        "module": KEY,
                        "id": chat_id,
                        "name": self._names.get(chat_id, chat_id.split("@")[0]),
                        "kind": _chat_kind(chat_id),
                        "last_text": _preview(payload),
                        "last_out": bool(payload.get("fromMe")),
                        "last_ts": message.ts,
                        "last_message_id": message.id,
                    },
                    "message": message.to_dict(),
                }
            )
        elif (
            name == "message.ack"
            and payload.get("fromMe")
            and int(payload.get("ack") or 0) >= ACK_READ
        ):
            chat_id = await self._known_chat(_event_chat(payload), payload)
            self._hub.emit(
                {
                    "type": "read",
                    "module": KEY,
                    "chat_id": chat_id,
                    "ids": [self._known_id(chat_id, str(payload.get("id")))],
                    "outbox": True,
                }
            )

    def _handle_call(self, name: str, payload: dict[str, Any]) -> None:
        call_id = str(payload.get("id") or "")
        if name != "call.received":
            self._hub.end_call(KEY, call_id)
            return
        caller = str(payload.get("from") or "")
        started = payload.get("timestamp")
        if not caller or caller in self._own_jids or (
            isinstance(started, int | float) and time() - started > CALL_RING_SECONDS
        ):
            return
        known = call_id in self._callers
        self._callers[call_id] = caller
        while len(self._callers) > 20:
            self._callers.pop(next(iter(self._callers)))
        video, group = bool(payload.get("isVideo")), bool(payload.get("isGroup"))
        if caller.endswith("@lid") and caller not in self._names:
            if not known:  # gateways repeat the offer
                self.hass.async_create_background_task(
                    self._async_announce_lid(call_id, caller, video, group),
                    name="chatassistant_waha_lid",
                )
            return
        self._announce_call(call_id, caller, video, group)

    @callback
    def _announce_call(
        self, call_id: str, caller: str, video: bool, group: bool
    ) -> None:
        # The digits of a LID are no phone number, so they would only mislead.
        number = "" if caller.endswith("@lid") else caller.split("@")[0]
        self._hub.emit_call(
            self,
            call_id,
            caller,
            self._names.get(caller) or number,
            video=video,
            group=group,
            can_reject=True,
        )

    async def _async_announce_lid(
        self, call_id: str, lid: str, video: bool, group: bool
    ) -> None:
        """Announce a call from an internal id, with the phone number if known."""
        caller = lid
        try:
            async with asyncio.timeout(LID_LOOKUP_SECONDS):
                found = await self._client.request(
                    "GET", f"/api/{self._s}/lids/{self._chat_path(lid)}"
                )
        except (MessengerError, TimeoutError) as err:
            _LOGGER.debug("No phone number for a WhatsApp call: %s", type(err).__name__)
        else:
            if isinstance(found, dict) and isinstance(pn := found.get("pn"), str) and pn:
                caller = _reactor_id(pn)
        if self._stopping or caller in self._own_jids:
            return
        # An end that came in meanwhile is known to the hub, it stays quiet then.
        self._announce_call(call_id, caller, video, group)

    async def async_reject_call(self, call_id: str) -> None:
        """Reject a ringing WhatsApp call."""
        self._require_connected()
        if (caller := self._callers.get(call_id)) is None:
            raise CallRejectUnsupportedError("Unknown call")
        await self._client.request(
            "POST",
            f"/api/{self._s}/calls/reject",
            json_body={"from": caller, "id": call_id},
        )
        self._hub.end_call(KEY, call_id)

    async def async_list_status(self) -> list[dict[str, Any]]:
        """Read the status updates; this sends no "seen" to the contacts."""
        self._require_connected()
        rows = await self._client.request(
            "GET",
            f"/api/{self._s}/chats/{self._chat_path(STATUS_CHAT)}/messages",
            params={"limit": 100, "downloadMedia": "false"},
        )
        since = time() - STATUS_SECONDS
        items: list[dict[str, Any]] = []
        for row in rows or []:
            if (
                not isinstance(row, dict)
                or row.get("type") == "revoked"
                or not isinstance(stamp := row.get("timestamp"), int | float)
                or stamp < since
            ):
                continue
            own = bool(row.get("fromMe"))
            author = _reactor_id(str(row.get("participant") or ""))
            text = str(row.get("body") or "").strip()
            media = _media_kind(row)
            if not text and not media:
                continue
            items.append(
                {
                    "id": str(row.get("id") or ""),
                    "chat_id": STATUS_CHAT,
                    "author_id": "" if own else author,
                    "author": ""
                    if own
                    else self._names.get(author)
                    or _sender_name(row)
                    or author.split("@")[0],
                    "out": own,
                    "ts": _iso(stamp),
                    "text": text,
                    "media": media,
                }
            )
        items.sort(key=lambda item: str(item["ts"]), reverse=True)
        return items

    async def async_send_status(self, text: str, photo: OutgoingMedia | None) -> None:
        """Publish a text or photo for the contacts."""
        self._require_connected()
        if photo is None:
            await self._client.request(
                "POST",
                f"/api/{self._s}/status/text",
                json_body={"text": text, "backgroundColor": "#1f6f54", "font": 0},
                timeout=120,
            )
            return
        await self._client.request(
            "POST",
            f"/api/{self._s}/status/image",
            json_body={
                "file": {
                    "mimetype": photo.mime,
                    "filename": photo.filename,
                    "data": base64.b64encode(photo.data).decode(),
                },
                "caption": text,
            },
            timeout=120,
        )

    async def async_delete_status(self, status_id: str) -> None:
        """Take back an own status update."""
        self._require_connected()
        parts = status_id.split("_")
        if parts[:2] != ["true", STATUS_CHAT] or len(parts) < 3:
            raise MessageDeleteNotAllowed
        await self._client.request(
            "POST", f"/api/{self._s}/status/delete", json_body={"id": parts[2]}
        )

    def _handle_presence(self, payload: dict[str, Any]) -> None:
        chat_id = str(payload.get("id") or "")
        if _skip_chat(chat_id) or _chat_kind(chat_id) == "channel":
            return
        direct = _chat_kind(chat_id) == "user"
        actors = {}
        for item in payload.get("presences") or []:
            if not isinstance(item, dict):
                continue
            participant = _reactor_id(str(item.get("participant") or ""))
            status = item.get("lastKnownPresence")
            if not participant or participant in self._own_jids or item.get("fromMe"):
                continue
            if status in ("typing", "recording", "paused", "online", "offline"):
                actors[participant] = status == "typing"
            if direct and status in ("online", "offline"):
                stamp = item.get("lastSeen")
                last_seen = (
                    _iso(stamp) if type(stamp) is int and stamp > 0 else None
                )
                self._hub.emit_presence(
                    KEY, chat_id, MessengerPresence(status == "online", last_seen)
                )
        if actors:
            self._hub.emit_typing(KEY, chat_id, actors)

    async def _handle_revoked(self, payload: dict[str, Any]) -> None:
        before, after = payload.get("before") or {}, payload.get("after") or {}
        target = payload.get("revokedMessageId")
        original = str(before.get("id") or "")
        parts = (original or str(after.get("id") or "")).split("_", 3)
        if (
            len(parts) < 3 or _skip_chat(parts[1]) or not isinstance(target, str)
            or not target
        ):
            return
        chat_id = await self._known_chat(parts[1], after or before, ask=True)
        if original and parts[2] == target:
            snapshot = self._message(before, chat_id).to_dict()
            self._mark_deleted(chat_id, self._known_id(chat_id, original), snapshot)
            return
        # NOWEB exposes the original key from the action sender's perspective.
        protocol = ((payload.get("_data") or {}).get("message") or {}).get(
            "protocolMessage"
        ) or {}
        key = protocol.get("key") or {}
        from_me = (
            key.get("fromMe") if parts[0] == "true" and key.get("id") == target else None
        )
        if isinstance(from_me, bool):
            direction = str(from_me).lower()
            message_id = self._message_ids.get((chat_id, direction, target))
            self._mark_deleted(chat_id, message_id or f"{direction}_{parts[1]}_{target}")
        else:
            # after.id belongs to the revocation and can have the opposite direction.
            self._mark_deleted(chat_id, f"_{parts[1]}_{target}")

    def _mark_deleted(
        self, chat_id: str, message_id: str, snapshot: dict[str, Any] | None = None
    ) -> None:
        parts = message_id.split("_", 3)
        for direction in (parts[0],) if parts[0] else ("false", "true"):
            key = chat_id, direction, parts[2]
            self._edits.pop(key, None)
            self._reactions.pop(self._message_ids.get(key, message_id), None)
        for chat, item in self._variants(chat_id, message_id):
            self._hub.emit_deleted(KEY, chat, item, snapshot)
            snapshot = None

    async def _handle_edit(self, payload: dict[str, Any]) -> None:
        parts = str(payload.get("id") or "").split("_", 3)
        target = payload.get("editedMessageId")
        text = payload.get("body")
        if (
            len(parts) < 3 or _skip_chat(parts[1])
            or not isinstance(target, str) or not target or not isinstance(text, str)
        ):
            return
        key = (await self._known_chat(parts[1], payload), parts[0], target)
        message_id = self._message_ids.get(key) or "_".join(
            [*parts[:2], target, *parts[3:]]
        )
        raw = payload.get("_data") or {}
        edit_stamp = self._edit_timestamp(payload, raw)
        action_stamp = payload.get("timestamp") if parts[2] != target else None
        stamp = edit_stamp or float(action_stamp or time())
        self._apply_edit(key, message_id, text, stamp)

    @staticmethod
    def _edit_timestamp(payload: dict[str, Any], raw: Any) -> float:
        edited = payload.get("editedAt") or payload.get("editTimestamp")
        if isinstance(raw, dict):
            edited = edited or raw.get("latestEditSenderTimestampMs")
        stamp = int(edited) if edited is not None and str(edited).isdigit() else 0
        return stamp / 1000 if stamp > 10**12 else stamp

    def _apply_edit(
        self, key: tuple[str, str, str], message_id: str, text: str, stamp: float
    ) -> None:
        edited_at = _iso(stamp)
        if edited_at is None or self._is_deleted(key[0], message_id):
            return
        previous = self._edits.get(key)
        if previous is not None and (stamp < previous[0] or (stamp, text) == previous):
            return
        self._edits[key] = (stamp, text)
        self._edits.move_to_end(key)
        if len(self._edits) > REACTION_CACHE:
            self._edits.popitem(last=False)
        self._hub.emit_edit(KEY, key[0], message_id, text, edited_at)

    def _message(
        self,
        payload: dict[str, Any],
        chat_id: str,
        reaction_revision: int | None = None,
    ) -> MessengerMessage:
        timestamp = int(payload.get("timestamp") or 0)
        out = bool(payload.get("fromMe"))
        ack = payload.get("ack")
        message_id = str(payload.get("id"))
        raw = payload.get("_data")
        raw_fields = raw if isinstance(raw, dict) else {}
        wa_message = raw_fields.get("message") or raw_fields.get("Message")
        wa_message = wa_message if isinstance(wa_message, dict) else {}
        parts = message_id.split("_", 3)
        text = str(payload.get("body") or "")
        edited_stamp = self._edit_timestamp(payload, raw)
        revoked = payload.get("type") == "revoked"
        id_chat = _id_chat(message_id)
        if id_chat.endswith("@lid") and chat_id.endswith("@c.us"):
            # WAHA keeps the message under the internal ID of this chat
            self._phones[id_chat] = chat_id
        deleted = revoked or self._is_deleted(chat_id, message_id)
        if len(parts) >= 3:
            key = (chat_id, parts[0], parts[2])
            self._message_ids[key] = message_id
            self._message_ids.move_to_end(key)
            if len(self._message_ids) > REACTION_CACHE:
                self._message_ids.popitem(last=False)
            cached = self._edits.get(key)
            if cached is not None and cached[0] >= edited_stamp:
                edited_stamp, text = cached
        kind = _media_kind(payload)
        contact = _shared_contact(payload, wa_message)
        if contact and (not text or text.lstrip().upper().startswith("BEGIN:VCARD")):
            text = contact["name"]
        video = wa_message.get("videoMessage")
        mime = str((payload.get("media") or {}).get("mimetype") or "")
        is_sticker = payload.get("type") == "sticker" or "stickerMessage" in wa_message
        animation = animation_kind(
            "sticker" if is_sticker else kind,
            mime,
            animated=any(
                isinstance(fields, dict)
                and (fields.get("gifPlayback") is True or fields.get("isGif") is True)
                for fields in (payload, raw_fields, video)
            ),
        )
        loc_raw = payload.get("location")
        if not isinstance(loc_raw, dict):
            loc_raw = payload
        location = location_dict(
            loc_raw.get("latitude") if loc_raw.get("latitude") is not None else loc_raw.get("lat"),
            loc_raw.get("longitude") if loc_raw.get("longitude") is not None else loc_raw.get("lng"),
            name=loc_raw.get("name") or loc_raw.get("description"),
            address=loc_raw.get("address"),
            accuracy=loc_raw.get("accuracy"),
        )
        history = raw.get("reactions") if isinstance(raw, dict) else None
        if not deleted and isinstance(history, list):
            self._load_reactions(message_id, history, reaction_revision)
        raw_mentions: list[Any] = []
        if isinstance(payload.get("mentionedIds"), list):
            raw_mentions.extend(payload["mentionedIds"])
        if isinstance(raw, dict):
            if isinstance(raw.get("mentionedIds"), list):
                raw_mentions.extend(raw["mentionedIds"])
            ctx = raw.get("contextInfo")
            if isinstance(ctx, dict) and isinstance(ctx.get("mentionedJid"), list):
                raw_mentions.extend(ctx["mentionedJid"])
        mentions = [
            mention_entry(
                jid,
                self._names.get(_reactor_id(str(jid)), str(jid).split("@")[0]),
                me=(_reactor_id(str(jid)) in self._own_jids),
            )
            for jid in dict.fromkeys(str(j) for j in raw_mentions if j)
        ] or None
        group_event: dict[str, Any] | None = None
        raw_data = payload.get("_data")
        if not isinstance(raw_data, dict):
            raw_data = {}
        gp_sub = str(payload.get("subtype") or raw_data.get("subtype") or "").lower()
        if gp_sub in ("add", "invite", "join"):
            group_event = group_event_dict(
                "joined",
                actor=_sender_name(payload),
                target=str(payload.get("participant") or raw_data.get("recipient") or ""),
            )
        elif gp_sub in ("remove", "leave", "kick"):
            group_event = group_event_dict(
                "left",
                actor=_sender_name(payload),
                target=str(payload.get("participant") or raw_data.get("recipient") or ""),
            )
        elif gp_sub in ("promote", "demote"):
            group_event = group_event_dict(
                "admin_changed",
                actor=_sender_name(payload),
                target=str(payload.get("participant") or raw_data.get("recipient") or ""),
                value=gp_sub,
            )
        elif gp_sub == "subject":
            group_event = group_event_dict(
                "name_changed",
                actor=_sender_name(payload),
                value=str(text),
            )
        elif gp_sub == "description":
            group_event = group_event_dict(
                "description_changed",
                actor=_sender_name(payload),
                value=str(text),
            )
        raw_poll = payload.get("poll")
        if not isinstance(raw_poll, dict):
            wa_msg = ((payload.get("_data") or {}).get("message") or {})
            raw_poll = wa_msg.get("pollCreationMessage") or wa_msg.get("pollCreationMessageV3")
        poll: dict[str, Any] | None = None
        if isinstance(raw_poll, dict):
            q = raw_poll.get("name") or raw_poll.get("question") or ""
            opts = raw_poll.get("options") or []
            norm_opts = []
            for idx, opt in enumerate(opts):
                if isinstance(opt, dict):
                    opt_name = opt.get("optionName") or opt.get("text") or opt.get("name") or ""
                    votes = int(opt.get("votes") or 0)
                    voted = bool(opt.get("voted", False))
                    oid = opt.get("id") if opt.get("id") is not None else str(idx)
                else:
                    opt_name = str(opt)
                    votes = 0
                    voted = False
                    oid = str(idx)
                norm_opts.append({"id": oid, "text": opt_name, "votes": votes, "voted": voted})
            poll = poll_dict(
                poll_id=message_id,
                question=q,
                options=norm_opts,
                multiple_answers=bool(
                    raw_poll.get("multipleAnswers")
                    or int(raw_poll.get("selectableOptionsCount") or 1) != 1
                ),
            )
            self._remember_poll(chat_id, message_id, poll)
            if not text:
                text = str(q)
        is_view_once = bool(
            payload.get("isViewOnce")
            or payload.get("viewOnce")
            or raw_fields.get("isViewOnce")
            or raw_fields.get("IsViewOnce")
            or any(key.lower().startswith("viewoncemessage") for key in wa_message)
        )
        exp_seconds: Any = (
            payload.get("ephemeral")
            or raw_fields.get("ephemeralDuration")
            or raw_fields.get("expiration")
        )
        if not exp_seconds:
            raw_ctx = raw_fields.get("contextInfo")
            if isinstance(raw_ctx, dict) and raw_ctx.get("expiration"):
                exp_seconds = raw_ctx.get("expiration")
        if not exp_seconds:
            for val in wa_message.values():
                if isinstance(val, dict):
                    sub_ctx = val.get("contextInfo")
                    if isinstance(sub_ctx, dict) and sub_ctx.get("expiration"):
                        exp_seconds = sub_ctx.get("expiration")
                        break
        ephemeral = (
            ephemeral_dict(exp_seconds, ts=timestamp) if not is_view_once else None
        )
        message = MessengerMessage(
            module=KEY,
            chat_id=chat_id,
            id=message_id,
            text=text,
            ts=_iso(timestamp),
            out=out,
            sender="" if out else _sender_name(payload),
            media=single_message_media(kind, _file_info(payload)),
            forwarded=_is_forwarded(payload) or None,
            edited_at=_iso(edited_stamp) if edited_stamp else None,
            edit_allowed=bool(
                out and text and not contact
                and kind in (None, "photo", "video", "document")
            ),
            edit_until=(timestamp + EDIT_WINDOW) * 1000,
            delete_allowed=bool(
                out and timestamp and len(parts) >= 3 and parts[0] == "true"
                and self._belongs(chat_id, message_id)
            ),
            delete_until=(timestamp + DELETE_WINDOW) * 1000,
            deleted=deleted or None,
            read=bool(out and isinstance(ack, int) and ack >= ACK_READ),
            sort=timestamp * 1000,
            cursor=timestamp,
            anchor=timestamp,
            reply=self._visible_reply(payload, chat_id),
            location=location,
            mentions=mentions,
            mentioned_me=(
                any(m.get("me") for m in mentions) if mentions else None
            ),
            reaction_state=self._reaction_state(message_id),
            poll=poll,
            contact=contact,
            kind=animation,
            group_event=group_event,
            ephemeral=ephemeral,
            view_once=is_view_once or None,
        )
        if revoked and len(parts) >= 3:
            self._mark_deleted(chat_id, message_id, message.to_dict())
        return message

    def _handle_group_event(self, event_name: str, payload: dict[str, Any]) -> None:
        """Normalize WAHA group.v2.participants / group.v2.update events (F22)."""
        group = payload.get("group")
        if not isinstance(group, dict):
            group = {}
        chat_id = str(payload.get("chatId") or group.get("id") or payload.get("id") or "")
        if not chat_id or _skip_chat(chat_id):
            return
        actor = str(payload.get("author") or payload.get("actor") or "")
        ts_val = payload.get("timestamp") or time()
        if event_name == "group.v2.participants":
            raw_type = str(payload.get("type") or payload.get("action") or "").lower()
            mapped = {
                "join": "joined",
                "add": "joined",
                "leave": "left",
                "remove": "left",
                "promote": "admin_changed",
                "demote": "admin_changed",
            }.get(raw_type)
            if not mapped:
                return
            participants = payload.get("participants") or []
            target = ", ".join(
                str(p.get("id") if isinstance(p, dict) else p) for p in participants if p
            )
            ge = group_event_dict(mapped, actor=actor, target=target, value=raw_type)
        else:
            subject = group.get("subject") or payload.get("subject")
            desc = group.get("description") or payload.get("description")
            if subject is not None:
                ge = group_event_dict("name_changed", actor=actor, value=str(subject))
            elif desc is not None:
                ge = group_event_dict("description_changed", actor=actor, value=str(desc))
            else:
                return
        msg_id = str(payload.get("id") or f"grp_{int(float(ts_val) * 1000)}_{ge['type']}")
        message = MessengerMessage(
            module=KEY,
            chat_id=chat_id,
            id=msg_id,
            text=ge.get("value") or ge.get("target") or ge["type"],
            ts=_iso(ts_val),
            out=False,
            sender=actor,
            sort=int(float(ts_val) * 1000),
            group_event=ge,
        )
        self._hub.emit(
            {
                "type": "message",
                "module": KEY,
                "chat": {
                    "module": KEY,
                    "id": chat_id,
                    "name": self._names.get(chat_id, str(group.get("subject") or chat_id.split("@")[0])),
                    "kind": _chat_kind(chat_id),
                    "last_text": message.text,
                    "last_ts": message.ts,
                },
                "message": message.to_dict(),
            }
        )

    def _visible_reply(
        self, payload: dict[str, Any], chat_id: str,
    ) -> dict[str, Any] | None:
        reply = _reply(payload)
        if not reply:
            return None
        target = reply["id"]
        ids = (
            (target,) if target.startswith(("true_", "false_")) else
            (f"true_{chat_id}_{target}", f"false_{chat_id}_{target}")
        )
        if any(self._is_deleted(chat_id, candidate) for candidate in ids):
            reply.update(text="", deleted=True)
        return reply

    def _load_reactions(
        self, message_id: str, history: list[Any], reaction_revision: int | None
    ) -> None:
        """Seed the cache from NOWEB's stored reactions, including removals."""
        cached = self._reactions.get(message_id, {})
        actors: dict[str, _WahaReaction] = {}
        for reaction in history:
            if not isinstance(reaction, dict):
                continue
            key = reaction.get("key")
            if not isinstance(key, dict):
                continue
            jid = key.get("participant") or key.get("remoteJid") or ""
            actor = _reactor_id(str(jid))
            if key.get("fromMe"):
                actor = ""
            elif not actor:
                continue
            if emoji := reaction.get("text"):
                previous = cached.get(actor)
                name = self._names.get(actor) or (previous.name if previous else "")
                actors[actor] = _WahaReaction(
                    reaction_emoji(str(emoji)), name or actor.split("@")[0]
                )
            else:
                actors.pop(actor, None)
        if reaction_revision is not None:
            # A live update can arrive while the history request is in flight.
            actors.update(
                (actor, reaction)
                for actor, reaction in cached.items()
                if reaction.revision > reaction_revision
            )
        self._remember_reactions(message_id, actors)

    def _reaction_state(self, message_id: str) -> ReactionState | None:
        cached = self._reactions.get(message_id)
        if cached is None:
            return None
        return ReactionState.from_actors(
            (reaction.emoji, reaction.name, actor == "")
            for actor, reaction in cached.items() if reaction.emoji
        )

    def _remember_reactions(
        self, message_id: str, actors: dict[str, _WahaReaction]
    ) -> None:
        self._reactions[message_id] = actors
        self._reactions.move_to_end(message_id)
        if len(self._reactions) > REACTION_CACHE:
            self._reactions.popitem(last=False)

    def _apply_reaction(
        self, chat_id: str, message_id: str, actor: str, emoji: str, name: str
    ) -> None:
        actors = self._reactions.get(message_id, {})
        previous = actors.get(actor, _WahaReaction())
        emoji = reaction_emoji(emoji)
        self._reaction_revision += 1
        actors[actor] = _WahaReaction(
            emoji, name if emoji else "", self._reaction_revision
        )
        self._remember_reactions(message_id, actors)
        if previous.emoji != emoji or (emoji and previous.name != name):
            self._hub.emit_reactions(KEY, chat_id, message_id, self._reaction_state(message_id))

    async def async_react(
        self, chat_id: str, message_id: str, emoji: str, *, remove: bool
    ) -> None:
        """Set a WAHA reaction, with an empty reaction removing it."""
        self._require_connected()
        own = self._reactions.get(message_id, {}).get("")
        if remove and own is not None and own.emoji != emoji:
            return
        value = "" if remove else emoji
        await self._client.request(
            "PUT", "/api/reaction",
            json_body={"session": self._session, "messageId": message_id, "reaction": value},
        )
        self._apply_reaction(chat_id, message_id, "", value, "")

    def _require_connected(self) -> None:
        if self.status != STATUS_CONNECTED:
            raise MessengerError("WhatsApp is not connected")

    async def async_list_chats(self, limit: int) -> list[dict[str, Any]]:
        """Return the newest chats."""
        self._require_connected()
        number = self._avatars.start_list()
        items = await self._client.request(
            "GET", f"/api/{self._s}/chats/overview", params={"limit": limit, "offset": 0}
        )
        if not isinstance(items, list):
            raise MessengerError("WAHA returned no chat list")
        chats: list[dict[str, Any]] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            chat_id = str(item.get("id") or "")
            if _skip_chat(chat_id):
                continue
            raw = item.get("_chat") or {}
            last = item.get("lastMessage")
            if not isinstance(last, dict):
                last = None
            name = str(item.get("name") or chat_id.split("@")[0])
            self._names[chat_id] = name
            self._listed.add(chat_id)
            unread = raw.get("unreadCount", raw.get("unread_count", 0)) if isinstance(raw, dict) else 0
            chats.append(
                {
                    "module": KEY,
                    "id": chat_id,
                    "name": name,
                    "unread": int(unread or 0),
                    "last_text": _preview(last),
                    "last_out": bool(last and last.get("fromMe")),
                    "last_ts": _iso(last.get("timestamp")) if last else None,
                    "last_message_id": last.get("id") if last else None,
                    "kind": _chat_kind(chat_id),
                    "pinned": bool(isinstance(raw, dict) and raw.get("pinned")),
                    "muted": bool(isinstance(raw, dict) and raw.get("isMuted")),
                    # The gateway already knows the address, no extra request
                    "avatar_id": self._avatars.remember(
                        chat_id, item.get("picture"), number
                    ),
                }
            )
        if self._subscribe_presence:
            self._presence_chats = tuple(
                dict.fromkeys(chat["id"] for chat in chats if chat["kind"] != "channel")
            )
            self._presence_wakeup.set()
        return chats

    async def async_get_messages(
        self, chat_id: str, limit: int, before: int | str | None
    ) -> list[dict[str, Any]]:
        """Return messages oldest first."""
        self._require_connected()
        params: dict[str, Any] = {"limit": limit, "downloadMedia": "false"}
        if before:
            try:
                params["filter.timestamp.lte"] = int(before)
            except (TypeError, ValueError) as err:
                raise MessengerError("Invalid cursor") from err
        reaction_revision = self._reaction_revision
        items = await self._client.request(
            "GET", f"/api/{self._s}/chats/{self._chat_path(chat_id)}/messages", params=params
        )
        messages = [self._message(m, chat_id, reaction_revision) for m in items or []]
        messages.sort(key=lambda m: m.sort)
        return [message.to_dict() for message in messages]

    def _sent(
        self, result: Any, chat_id: str, text: str, reply_to: str | None
    ) -> dict[str, Any]:
        if isinstance(result, dict):
            # Even a receipt without a timestamp can identify the other alias.
            confirmed = _id_chat(str(result.get("id") or ""))
            if chat_id.endswith("@lid") and confirmed.endswith("@c.us"):
                self._phones[chat_id] = confirmed
            elif chat_id.endswith("@c.us") and confirmed.endswith("@lid"):
                self._phones[confirmed] = chat_id
        if isinstance(result, dict) and result.get("id") and result.get("timestamp"):
            message = self._message({**result, "fromMe": True}, chat_id)
            if reply_to and not message.reply:
                message.reply = {"id": reply_to, "text": "", "sender": ""}
        else:
            message = MessengerMessage(
                module=KEY, chat_id=chat_id, id=None, text=text, out=True
            )
        return message.to_dict()

    async def async_send_text(
        self,
        chat_id: str,
        text: str,
        reply_to: str | None = None,
        mentions: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Send a message as the user."""
        self._require_connected()
        body: dict[str, Any] = {"session": self._session, "chatId": chat_id, "text": text}
        if reply_to:
            body["reply_to"] = reply_to
        if mentions:
            jids = [str(m["id"]) for m in mentions if isinstance(m, dict) and m.get("id")]
            if jids:
                body["mentions"] = list(dict.fromkeys(jids))
        result = await self._client.request(
            "POST", "/api/sendText", json_body=body, send=True
        )
        if not isinstance(result, dict):
            # A login or proxy page: no proof that WhatsApp took the message
            raise MessengerSendUnconfirmedError("WAHA confirmed no message")
        return self._sent(result, chat_id, text, reply_to)

    async def async_list_participants(self, chat_id: str) -> list[dict[str, Any]]:
        """Return group participants from WAHA or the direct chat contact."""
        if _skip_chat(chat_id):
            return []
        if _chat_kind(chat_id) == "user":
            return [{"id": chat_id, "name": self._names.get(chat_id, chat_id.split("@")[0])}]
        if _chat_kind(chat_id) != "group" or self.status != STATUS_CONNECTED:
            return []
        try:
            rows = await self._client.request(
                "GET", f"/api/{self._session}/groups/{quote(chat_id, safe='')}/participants"
            )
        except MessengerError:
            return []
        if not isinstance(rows, list):
            return []
        result: list[dict[str, Any]] = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            jid = str(row.get("id") or row.get("jid") or "")
            if not jid or _reactor_id(jid) in self._own_jids:
                continue
            name = str(
                row.get("name")
                or row.get("pushName")
                or self._names.get(_reactor_id(jid), "")
            )
            result.append({"id": jid, "name": name or jid.split("@")[0]})
        return result

    async def async_chat_info(self, chat_id: str) -> dict[str, Any]:
        """Return chat metadata and group/direct members from WAHA."""
        self._require_connected()
        kind_raw = _chat_kind(chat_id)
        kind = "group" if kind_raw == "group" else "direct"
        name = self._names.get(chat_id, chat_id.split("@")[0])
        info: dict[str, Any] = {
            "name": name,
            "kind": kind,
            "muted": False,
            "pinned": False,
        }
        try:
            overview = await self._client.request(
                "GET", f"/api/{self._s}/chats/overview", params={"limit": 50, "offset": 0}
            )
            if isinstance(overview, list):
                for row in overview:
                    if isinstance(row, dict) and str(row.get("id") or "") == chat_id:
                        raw_chat = row.get("_chat")
                        if not isinstance(raw_chat, dict):
                            raw_chat = {}
                        info["name"] = str(row.get("name") or info["name"])
                        info["pinned"] = bool(raw_chat.get("pinned") or row.get("pinned"))
                        info["muted"] = bool(raw_chat.get("isMuted") or row.get("isMuted"))
                        pic = row.get("picture") or row.get("avatar")
                        if isinstance(pic, str) and pic:
                            info["avatar"] = pic
                        raw_timer = (
                            raw_chat.get("ephemeralDuration")
                            if raw_chat.get("ephemeralDuration") is not None
                            else row.get("ephemeralDuration")
                            or row.get("disappearing")
                        )
                        if isinstance(raw_timer, int) and raw_timer >= 0:
                            info["chat_timer"] = raw_timer
                        break
        except MessengerError:
            pass

        if kind == "group":
            try:
                group = await self._client.request(
                    "GET", f"/api/{self._session}/groups/{quote(chat_id, safe='')}"
                )
            except MessengerError:
                group = None
            if isinstance(group, dict):
                if group.get("subject") or group.get("name"):
                    info["name"] = str(group.get("subject") or group.get("name"))
                desc = group.get("description") or group.get("desc")
                if isinstance(desc, str) and desc.strip():
                    info["description"] = desc.strip()
                pic = group.get("picture") or group.get("avatar")
                if isinstance(pic, str) and pic:
                    info["avatar"] = pic
                raw_grp_timer = (
                    group.get("ephemeralDuration")
                    if group.get("ephemeralDuration") is not None
                    else group.get("ephemeral")
                )
                if isinstance(raw_grp_timer, int) and raw_grp_timer >= 0:
                    info["chat_timer"] = raw_grp_timer
                raw_parts = group.get("participants")
                if isinstance(raw_parts, list):
                    members: list[dict[str, Any]] = []
                    is_self_admin = False
                    tags = await self._member_tags(chat_id)
                    for row in raw_parts:
                        if not isinstance(row, dict):
                            continue
                        jid = str(row.get("id") or row.get("jid") or "")
                        if not jid:
                            continue
                        is_adm = bool(
                            row.get("isAdmin")
                            or row.get("isSuperAdmin")
                            or row.get("admin")
                        )
                        own = _reactor_id(jid) in self._own_jids
                        if own and is_adm:
                            is_self_admin = True
                        pname = str(
                            row.get("name")
                            or row.get("pushName")
                            or self._names.get(_reactor_id(jid), "")
                            or jid.split("@")[0]
                        )
                        member: dict[str, Any] = {"id": jid, "name": pname}
                        if is_adm:
                            member["admin"] = True
                        if own:
                            member["self"] = True
                        tag = str(row.get("tag") or tags.get(jid) or "").strip()[:32]
                        if tag:
                            member["tag"] = tag
                        members.append(member)
                    info["members"] = members
                    info["is_admin"] = is_self_admin
                    info["can_manage"] = is_self_admin
                    return info
            parts = await self.async_list_participants(chat_id)
            if parts:
                info["members"] = parts
        else:
            info["members"] = [{"id": chat_id, "name": info["name"]}]
        return info

    def _require_group_chat(self, chat_id: str) -> str:
        self._require_connected()
        if _chat_kind(chat_id) != "group":
            raise GroupManagementUnsupportedError("WhatsApp group required")
        return f"/api/{self._session}/groups/{quote(chat_id, safe='')}"

    async def async_group_update(
        self,
        chat_id: str,
        *,
        name: str | None = None,
        description: str | None = None,
        avatar: bytes | None = None,
    ) -> dict[str, Any]:
        """Update WhatsApp group subject, description, or picture via WAHA."""
        base_path = self._require_group_chat(chat_id)
        updated: dict[str, Any] = {}
        if name is not None:
            await self._client.request(
                "PUT", f"{base_path}/subject", json_body={"subject": name}
            )
            self._names[chat_id] = name
            updated["name"] = name
        if description is not None:
            await self._client.request(
                "PUT", f"{base_path}/description", json_body={"description": description}
            )
            updated["description"] = description
        if avatar is not None:
            await self._client.request(
                "PUT",
                f"{base_path}/picture",
                json_body={
                    "file": {
                        "mimetype": "image/jpeg",
                        "data": base64.b64encode(avatar).decode("ascii"),
                    }
                },
            )
            updated["avatar"] = True
        return updated

    async def async_group_members(
        self, chat_id: str, action: str, member_ids: list[str]
    ) -> dict[str, Any]:
        """Add or remove participants in a WhatsApp group via WAHA."""
        base_path = self._require_group_chat(chat_id)
        endpoint = "add" if action == "add" else "remove"
        participants = [{"id": mid} for mid in member_ids]
        await self._client.request(
            "POST",
            f"{base_path}/participants/{endpoint}",
            json_body={"participants": participants},
        )
        return {"action": action, "member_ids": member_ids}

    async def async_group_admin(
        self, chat_id: str, member_id: str, admin: bool
    ) -> dict[str, Any]:
        """Promote or demote an admin in a WhatsApp group via WAHA."""
        base_path = self._require_group_chat(chat_id)
        endpoint = "promote" if admin else "demote"
        await self._client.request(
            "POST",
            f"{base_path}/admin/{endpoint}",
            json_body={"participants": [{"id": member_id}]},
        )
        return {"member_id": member_id, "admin": admin}

    async def async_group_leave(self, chat_id: str) -> None:
        """Leave a WhatsApp group via WAHA."""
        base_path = self._require_group_chat(chat_id)
        await self._client.request("POST", f"{base_path}/leave", json_body={})

    async def async_group_create(
        self,
        name: str,
        member_ids: list[str],
        *,
        description: str | None = None,
    ) -> dict[str, Any]:
        """Create a new WhatsApp group via WAHA."""
        self._require_connected()
        participants = [{"id": mid} for mid in member_ids]
        res = await self._client.request(
            "POST",
            f"/api/{self._session}/groups",
            json_body={"name": name, "participants": participants},
        )
        raw_id: Any = ""
        if isinstance(res, dict):
            raw_id = res.get("id") or res.get("gid") or res.get("chatId") or ""
            if isinstance(raw_id, dict):
                raw_id = raw_id.get("_serialized") or raw_id.get("id") or ""
        chat_id = str(raw_id or "")
        if chat_id:
            self._names[chat_id] = name
            if description:
                await self._client.request(
                    "PUT",
                    f"/api/{self._session}/groups/{quote(chat_id, safe='')}/description",
                    json_body={"description": description},
                )
        out: dict[str, Any] = {"chat_id": chat_id, "name": name}
        if description:
            out["description"] = description
        return out

    async def _member_tags(self, chat_id: str) -> dict[str, str]:
        """Return the tags the members gave themselves."""
        try:
            rows = await self._client.request(
                "GET", f"{self._require_group_chat(chat_id)}/participants/v2/tags"
            )
        except MessengerError:
            return {}
        return {
            str(row["id"]): str(row["tag"])
            for row in rows or []
            if isinstance(row, dict) and row.get("id") and row.get("tag")
        }

    async def async_set_member_tag(
        self, chat_id: str, member_id: str, tag: str
    ) -> dict[str, Any]:
        """Set or clear the own member tag; WhatsApp allows no other."""
        base_path = self._require_group_chat(chat_id)
        if _reactor_id(member_id) not in self._own_jids:
            raise MemberTagUnsupportedError(
                "WhatsApp members can only tag themselves",
                translation_key="messenger_member_tag_self_only",
            )
        clean_tag = tag.strip()
        if clean_tag and (
            not 2 <= len(clean_tag) <= 30 or set(clean_tag) & set("@#$%/~\\")
        ):
            raise MemberTagUnsupportedError(
                "WhatsApp does not accept this tag",
                translation_key="messenger_member_tag_format",
            )
        try:
            await self._client.request(
                "PUT",
                f"{base_path}/participants/v2/tags/my",
                json_body={"tag": clean_tag},
            )
        except WahaNotFoundError as err:
            raise MemberTagUnsupportedError(
                "WAHA gateway does not support group member tags"
            ) from err
        return {"chat_id": chat_id, "member_id": member_id, "tag": clean_tag}

    async def async_create_poll(
        self,
        chat_id: str,
        question: str,
        options: list[str],
        *,
        multiple_answers: bool = False,
    ) -> dict[str, Any]:
        """Create a WhatsApp poll via WAHA."""
        self._require_connected()
        result = await self._client.request(
            "POST",
            "/api/sendPoll",
            json_body={
                "session": self._s,
                "chatId": chat_id,
                "poll": {
                    "name": question,
                    "options": options,
                    "multipleAnswers": multiple_answers,
                },
            },
        )
        msg_id = str((result or {}).get("id") or f"poll_{int(time() * 1000)}")
        poll = poll_dict(
            poll_id=msg_id,
            question=question,
            options=[{"id": str(i), "text": opt, "votes": 0} for i, opt in enumerate(options)],
            multiple_answers=multiple_answers,
        )
        self._remember_poll(chat_id, msg_id, poll)
        return MessengerMessage(
            module=KEY,
            chat_id=chat_id,
            id=msg_id,
            text=question,
            ts=_iso(time()),
            out=True,
            poll=poll,
        ).to_dict()

    def _remember_poll(self, chat_id: str, message_id: str, poll: dict[str, Any]) -> None:
        key = (chat_id, message_id)
        self._polls[key] = poll
        self._polls.move_to_end(key)
        if len(self._polls) > REACTION_CACHE:
            self._polls.popitem(last=False)

    async def _lookup_poll(self, chat_id: str, message_id: str) -> dict[str, Any] | None:
        cached = self._polls.get((chat_id, message_id))
        if cached is not None:
            return cached
        if self._hub.archive.enabled:
            archived = await self._hub.archive.async_get_poll(KEY, chat_id, message_id)
            if archived is not None:
                self._remember_poll(chat_id, message_id, archived)
                return archived
        return None

    async def _handle_poll_vote(self, payload: dict[str, Any]) -> None:
        """Normalize WAHA poll.vote webhook events and emit poll_update."""
        vote = payload.get("vote")
        if not isinstance(vote, dict):
            vote = payload
        parent = vote.get("parentMessage")
        if not isinstance(parent, dict):
            parent = {}
        poll_payload = payload.get("poll")
        if not isinstance(poll_payload, dict):
            poll_payload = {}
        poll_id = str(
            payload.get("pollId")
            or poll_payload.get("id")
            or parent.get("id")
            or vote.get("pollMessageId")
            or ""
        )
        if not poll_id:
            return
        chat_id = str(payload.get("chatId") or payload.get("from") or parent.get("chatId") or "")
        if not chat_id and "_" in poll_id:
            parts = poll_id.split("_", 2)
            chat_id = parts[1] if len(parts) == 3 else ""
        if not chat_id or _skip_chat(chat_id):
            return
        chat_id = await self._known_chat(chat_id)
        poll_id = self._known_id(chat_id, poll_id)
        existing = await self._lookup_poll(chat_id, poll_id)
        if existing is None:
            return
        from_me = bool(payload.get("fromMe") or vote.get("fromMe"))
        if isinstance(poll_payload.get("options"), list):
            new_opts = []
            for idx, opt in enumerate(poll_payload["options"]):
                if isinstance(opt, dict):
                    new_opts.append(
                        {
                            "id": str(opt.get("id") if opt.get("id") is not None else idx),
                            "text": str(opt.get("optionName") or opt.get("text") or opt.get("name") or ""),
                            "votes": int(opt.get("votes") or 0),
                            "voted": bool(opt.get("voted", False)),
                        }
                    )
            updated = poll_dict(
                poll_id=existing.get("id") or poll_id,
                question=str(existing.get("question") or ""),
                options=new_opts,
                multiple_answers=bool(existing.get("multiple_answers")),
                closed=bool(existing.get("closed")),
            )
        else:
            raw_selected = (
                vote.get("selectedOptions")
                or payload.get("selectedOptions")
                or payload.get("votes")
                or []
            )
            chosen: set[str] = set()
            for item in raw_selected:
                if isinstance(item, dict):
                    val = item.get("name") or item.get("text") or item.get("optionName") or item.get("localId") or item.get("id")
                    if val is not None:
                        chosen.add(str(val))
                elif item is not None:
                    chosen.add(str(item))
            new_opts = []
            for opt in existing.get("options") or []:
                oid = str(opt.get("id", ""))
                otext = str(opt.get("text", ""))
                matched = oid in chosen or otext in chosen
                votes = int(opt.get("votes") or 0) + (1 if matched else 0)
                voted = bool(opt.get("voted"))
                if from_me:
                    voted = matched
                new_opts.append({"id": oid, "text": otext, "votes": votes, "voted": voted})
            updated = poll_dict(
                poll_id=existing.get("id") or poll_id,
                question=str(existing.get("question") or ""),
                options=new_opts,
                multiple_answers=bool(existing.get("multiple_answers")),
                closed=bool(existing.get("closed")),
            )
        self._remember_poll(chat_id, poll_id, updated)
        self._hub.emit_poll_update(KEY, chat_id, poll_id, updated)

    async def async_vote_poll(
        self, chat_id: str, message_id: str, option_ids: list[str]
    ) -> dict[str, Any]:
        """Vote in a WhatsApp poll via WAHA (sending option texts as required by WAHA)."""
        self._require_connected()
        poll = await self._lookup_poll(chat_id, message_id)
        if poll is None:
            raise MessengerError(home_text(self.hass, "poll_not_found"))
        id_to_text = {
            str(opt.get("id")): str(opt.get("text") or "")
            for opt in (poll.get("options") or [])
            if opt.get("id") is not None
        }
        known_texts = set(id_to_text.values())
        vote_texts: list[str] = []
        for oid in option_ids:
            key = str(oid)
            if key in id_to_text:
                vote_texts.append(id_to_text[key])
            elif key in known_texts:
                vote_texts.append(key)
            else:
                raise MessengerError(home_text(self.hass, "poll_unknown_option", option=key))
        await self._client.request(
            "POST",
            "/api/sendPollVote",
            json_body={
                "session": self._s,
                "chatId": chat_id,
                "pollMessageId": message_id,
                "votes": vote_texts,
            },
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
        """Send a WhatsApp location pin via WAHA."""
        self._require_connected()
        body: dict[str, Any] = {
            "session": self._s,
            "chatId": chat_id,
            "latitude": lat,
            "longitude": lon,
        }
        title = name or address or ""
        if title:
            body["title"] = title
        if reply_to:
            body["reply_to"] = reply_to
        result = await self._client.request("POST", "/api/sendLocation", json_body=body)
        sent = self._sent(result, chat_id, title, reply_to)
        sent["location"] = location_dict(lat, lon, name=name, address=address)
        return sent

    async def async_edit_message(
        self, chat_id: str, message_id: str, text: str
    ) -> None:
        """Edit a verified outgoing WAHA message within WhatsApp's window."""
        self._require_connected()
        parts = message_id.split("_", 3)
        if (
            len(parts) < 3 or parts[0] != "true" or _skip_chat(chat_id)
            or not self._belongs(chat_id, message_id)
        ):
            raise MessageEditNotAllowed
        path = f"/api/{self._s}/chats/{quote(chat_id, safe='')}/messages"
        path += f"/{quote(message_id, safe='')}"
        original = await self._client.request(
            "GET", path, params={"downloadMedia": "false"}
        )
        if not isinstance(original, dict) or original.get("id") != message_id:
            raise MessageEditNotAllowed
        message = self._message(original, chat_id)
        if not message.edit_allowed or not message_window_open(message.edit_until):
            raise MessageEditNotAllowed
        key = chat_id, parts[0], parts[2]
        previous = self._edits.get(key)
        result = await self._client.request("PUT", path, json_body={"text": text})
        observed = self._edits.get(key)
        if observed != previous and observed is not None and observed[1] == text:
            return
        if not self._confirms_edit(result, message_id, text):
            # Some engines return no message. WEBJS can also return null on refusal.
            result = await self._client.request(
                "GET", path, params={"downloadMedia": "false"}
            )
            observed = self._edits.get(key)
            if observed != previous and observed is not None and observed[1] == text:
                return
            if message.text == text or not self._confirms_edit(
                result, message_id, text
            ):
                raise MessageEditNotAllowed
        edited_at = self._edit_timestamp(result, result.get("_data"))
        self._apply_edit(key, message_id, text, edited_at or time())

    @staticmethod
    def _confirms_edit(result: Any, message_id: str, text: str) -> bool:
        return (
            isinstance(result, dict) and result.get("id") == message_id
            and result.get("body") == text
        )

    async def async_delete_message(self, chat_id: str, message_id: str) -> None:
        """Revoke a verified outgoing message within WhatsApp's window."""
        self._require_connected()
        parts = message_id.split("_", 3)
        if (
            len(parts) < 3 or parts[0] != "true" or _skip_chat(chat_id)
            or not self._belongs(chat_id, message_id)
        ):
            raise MessageDeleteNotAllowed
        path = f"/api/{self._s}/chats/{quote(chat_id, safe='')}/messages"
        path += f"/{quote(message_id, safe='')}"
        original = await self._client.request(
            "GET", path, params={"downloadMedia": "false"}
        )
        if not isinstance(original, dict) or original.get("id") != message_id:
            raise MessageDeleteNotAllowed
        message = self._message(original, chat_id)
        if (
            message.deleted or not message.delete_allowed
            or not message_window_open(message.delete_until)
        ):
            raise MessageDeleteNotAllowed
        if await self._client.request("DELETE", path) is False:
            raise MessageDeleteNotAllowed
        self._mark_deleted(chat_id, message_id, message.to_dict())

    def _check_forward_id(self, chat_id: str, message_id: str) -> None:
        self._require_connected()
        if (
            _skip_chat(chat_id)
            or not message_id.startswith(("true_", "false_"))
            or not self._belongs(chat_id, message_id)
            or self._is_deleted(chat_id, message_id)
        ):
            raise MessageForwardNotAllowed

    async def async_forward_message(
        self, chat_id: str, message_id: str, target_chat_id: str
    ) -> dict[str, Any] | None:
        """Forward through WAHA and handle each engine's acknowledgement."""
        self._check_forward_id(chat_id, message_id)
        if _skip_chat(target_chat_id):
            raise MessageForwardNotAllowed
        result = await self._client.request(
            "POST", "/api/forwardMessage",
            json_body={
                "session": self._session, "chatId": target_chat_id,
                "messageId": message_id,
            },
        )
        if not isinstance(result, dict):
            raise MessageForwardNotAllowed
        if result.get("sent") is True:
            return None  # WEBJS ack
        if not result.get("id"):
            raise MessageForwardNotAllowed
        if not result.get("timestamp"):
            return None  # GOWS only returns the ID and raw data
        return self._sent(result, target_chat_id, str(result.get("body") or ""), None)

    async def async_get_forward_source(
        self, chat_id: str, message_id: str
    ) -> MessengerMessage:
        """Load the original without downloading media yet."""
        self._check_forward_id(chat_id, message_id)
        original = await self._client.request(
            "GET",
            f"/api/{self._s}/chats/{self._chat_path(chat_id)}/messages/"
            f"{quote(message_id, safe='@._')}",
            params={"downloadMedia": "false"},
        )
        if not isinstance(original, dict) or original.get("id") != message_id:
            raise MessageForwardNotAllowed
        raw = original.get("_data")
        if isinstance(raw, dict):
            message = raw.get("message") or raw.get("Message")
            if raw.get("isViewOnce") or raw.get("IsViewOnce") or (
                isinstance(message, dict)
                and any(key.lower().startswith("viewoncemessage") for key in message)
            ):
                raise MessageForwardNotAllowed
        return self._message(original, chat_id)

    async def async_send_typing(self, chat_id: str) -> None:
        """Send a WAHA chat presence update for typing."""
        self._require_connected()
        if _skip_chat(chat_id) or _chat_kind(chat_id) == "channel":
            raise MessengerError
        await self._client.request(
            "POST", f"/api/{self._s}/presence",
            json_body={"chatId": chat_id, "presence": "typing"},
        )

    async def async_send_contact(
        self, chat_id: str, contact: ContactCard, reply_to: str | None = None
    ) -> dict[str, Any]:
        """Send the contact with WAHA's native vCard endpoint."""
        self._require_connected()
        body = {
            "session": self._session,
            "chatId": chat_id,
            "contacts": [{"vcard": contact_vcard(contact)}],
        }
        if reply_to:
            body["reply_to"] = reply_to
        try:
            result = await self._client.request(
                "POST", "/api/sendContactVcard", json_body=body
            )
        except WahaNotFoundError as err:
            raise messenger_action_error("messenger_contact_unsupported") from err
        sent = self._sent(result, chat_id, contact["name"], reply_to)
        if not sent.get("deleted"):
            sent["contact"] = contact
            sent["text"] = contact["name"]
        return sent

    async def async_send_sticker(
        self, chat_id: str, media: OutgoingMedia, reply_to: str | None = None
    ) -> dict[str, Any]:
        """Upload a WebP sticker using the WAHA sticker endpoint."""
        if media.mime != "image/webp":
            raise messenger_action_error("messenger_sticker_format")
        try:
            return await self.async_send_media(
                chat_id, replace(media, kind="sticker"), "", reply_to
            )
        except WahaNotFoundError as err:
            raise messenger_action_error("messenger_sticker_unsupported") from err

    async def async_send_media(
        self,
        chat_id: str,
        media: OutgoingMedia,
        caption: str,
        reply_to: str | None = None,
    ) -> dict[str, Any]:
        """Send a photo, video, voice message or file through the gateway."""
        self._require_connected()
        if media.view_once:
            # WAHA has no such option and would send a permanent photo instead.
            raise messenger_action_error("messenger_view_once_unsupported")
        if media.kind == "voice":
            converted = await async_convert_voice(self.hass, media, "ogg")
            media = converted or replace(media, kind="audio")
        is_gif = media.mime == "image/gif"
        if is_gif:
            media = replace(media, kind="video")
        mime = "audio/ogg; codecs=opus" if media.kind == "voice" else media.mime
        body: dict[str, Any] = {
            "session": self._session,
            "chatId": chat_id,
            "file": {
                "mimetype": mime,
                "filename": media.filename,
                "data": base64.b64encode(media.data).decode(),
            },
        }
        if media.kind != "voice" and caption:
            body["caption"] = caption
        if media.kind == "voice" or is_gif:
            # NOWEB and GOWS set gifPlayback from the original MIME after
            # converting the attachment to MP4.
            body["convert"] = is_gif
        if reply_to:
            body["reply_to"] = reply_to
        result = await self._client.request(
            "POST", _SEND_PATHS.get(media.kind, "/api/sendFile"),
            json_body=body, timeout=120, send=True,
        )
        if not isinstance(result, dict) or not result.get("id"):
            raise MessengerSendUnconfirmedError("WAHA confirmed no media message")
        sent = self._sent(result, chat_id, caption, reply_to)
        if not sent.get("deleted"):
            if is_gif:
                sent["kind"] = "gif"
            elif media.kind == "sticker":
                sent["kind"] = "sticker"
        return sent

    async def async_search(
        self, chat_id: str, query: str, limit: int
    ) -> list[dict[str, Any]]:
        """Search the recent messages of a chat (WAHA has no text search)."""
        self._require_connected()
        reaction_revision = self._reaction_revision
        items = await self._client.request(
            "GET",
            f"/api/{self._s}/chats/{self._chat_path(chat_id)}/messages",
            params={"limit": SEARCH_SCAN, "downloadMedia": "false"},
            timeout=60,
        )
        messages = [
            self._message(m, chat_id, reaction_revision)
            for m in items or []
            if isinstance(m, dict)
        ]
        hits = [
            message for message in messages
            if not message.deleted and text_matches(message.text, query)
        ]
        hits.sort(key=lambda m: m.sort, reverse=True)
        return [message.to_dict() for message in hits[:limit]]

    async def async_mark_read(self, chat_id: str) -> None:
        """Mark the chat read (also on the phone)."""
        self._require_connected()
        await self._client.request(
            "POST", f"/api/{self._s}/chats/{self._chat_path(chat_id)}/messages/read", json_body={}
        )

    async def async_get_media(self, chat_id: str, message_id: str) -> tuple[bytes, str]:
        """Download the attachment of a message or the picture of a chat."""
        self._require_connected()
        if message_id.startswith(AVATAR_PREFIX):
            return await self._avatars.async_get(chat_id, message_id)
        if self._is_deleted(chat_id, message_id):
            raise MessengerError
        msg = await self._client.request(
            "GET",
            f"/api/{self._s}/chats/{self._chat_path(chat_id)}/messages/{quote(message_id, safe='@._')}",
            params={"downloadMedia": "true"},
            timeout=60,
        )
        if not isinstance(msg, dict) or not self._belongs(
            chat_id, str(msg.get("id", ""))
        ):
            raise MessengerError
        if (msg or {}).get("type") == "revoked":
            self._message(msg, chat_id)
            raise MessengerError
        media = (msg or {}).get("media") or {}
        mime = str(media.get("mimetype") or "")
        url = media.get("url")
        if not url:
            raise MessengerError("No attachment")
        # media.url carries WAHA's own base URL; fetch the path from our address
        data, content_type = await self._client.request(
            "GET", urlparse(str(url)).path, raw=True, timeout=60
        )
        if len(data) > MESSENGER_MEDIA_MAX_BYTES:
            raise MessengerError("File too large")
        return data, mime.split(";")[0].strip() or content_type

    async def _async_renew_avatar(self, chat_id: str) -> Any:
        """Ask WhatsApp for a fresh picture address, the old one has expired."""
        try:
            result = await self._client.request(
                "GET",
                f"/api/{self._s}/chats/{self._chat_path(chat_id)}/picture",
                params={"refresh": "true"},
            )
        except WahaUnavailableError as err:
            raise AvatarUnavailableError(str(err)) from err
        return result.get("url") if isinstance(result, dict) else None

    async def async_get_qr(self) -> str | None:
        """Return the pairing QR code as data URL."""
        if self.status != STATUS_PAIRING:
            return None
        data, content_type = await self._client.request(
            "GET", f"/api/{self._s}/auth/qr", params={"format": "image"}, raw=True
        )
        mime = content_type if content_type.startswith("image/") else "image/png"
        return f"data:{mime};base64,{base64.b64encode(data).decode()}"

    async def async_logout(self) -> None:
        """Unlink WhatsApp from the gateway."""
        self._avatars.clear()
        await self._client.request("POST", f"/api/sessions/{self._s}/logout")
