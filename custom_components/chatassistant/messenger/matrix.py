"""Matrix account (any homeserver) through the client-server API.

Works without extra libraries: login, /sync for live messages, history,
media, replies and server-side search. End-to-end encrypted rooms cannot be
read here (that needs a crypto store); they are listed with a lock and
sending into them is refused, so nothing is ever sent unencrypted by mistake.
Rooms of bridges (Discord, Slack, IRC …) are normal rooms and just work.
"""
from __future__ import annotations

import asyncio
from collections import OrderedDict
from collections.abc import Iterator
from dataclasses import replace
from datetime import UTC, datetime
from hashlib import sha256
import json
import logging
import re
import time
from typing import TYPE_CHECKING, Any
from urllib.parse import quote, urlparse
import uuid

import aiohttp

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store

from ..const import (
    MATRIX_SESSION_STORE_KEY,
    MATRIX_SESSION_STORE_VERSION,
    MESSENGER_MEDIA_MAX_BYTES,
)
from .base import (
    STATUS_CONNECTED,
    STATUS_ERROR,
    STATUS_STARTING,
    STATUS_STOPPED,
    STATUS_UNAUTHORIZED,
    MessengerError,
    MessengerMessage,
    MessengerModule,
    MessengerPresence,
    OutgoingMedia,
    ReactionState,
    reaction_emoji,
    single_message_media,
    text_matches,
)
from .media import async_convert_voice

if TYPE_CHECKING:
    from . import MessengerHub

_LOGGER = logging.getLogger(__name__)

KEY = "matrix"
DEVICE_NAME = "Home Assistant (ChatAssistant)"
SYNC_TIMEOUT_MS = 30000
SEARCH_SCAN = 1000
EVENT_CACHE = 2000
MESSAGE_TYPES = ["m.room.message", "m.room.encrypted", "m.sticker"]
ENCRYPTED_TEXT = "🔒 Verschlüsselte Nachricht – in ChatAssistant nicht lesbar"
INVITE_TEXT = "📩 Einladung – Öffnen nimmt sie an"
AVATAR_PREFIX = "avatar-"
AVATAR_MAX_BYTES = 2 * 1024 * 1024
AVATAR_TYPES = frozenset({"image/jpeg", "image/png", "image/webp", "image/gif"})
USER_ID_RE = re.compile(r"^@[^:\s]{1,200}:[A-Za-z0-9.:\-\[\]]{1,250}$")
_MEDIA_LABELS = {
    "photo": "📷",
    "sticker": "🙂",
    "voice": "🎤",
    "video": "🎬",
    "audio": "🎵",
    "document": "📎",
}
_MSGTYPE_KIND = {
    "m.image": "photo",
    "m.video": "video",
    "m.audio": "audio",
    "m.file": "document",
}
_KIND_MSGTYPE = {
    "photo": "m.image",
    "video": "m.video",
    "voice": "m.audio",
    "audio": "m.audio",
    "document": "m.file",
}


def _filter(timeline_limit: int) -> str:
    return json.dumps(
        {
            "presence": {"types": ["m.presence"]},
            "account_data": {"types": ["m.direct"]},
            "room": {
                "state": {"lazy_load_members": True},
                "timeline": {"limit": timeline_limit, "lazy_load_members": True},
                "ephemeral": {"types": ["m.receipt", "m.typing"]},
                "account_data": {"types": []},
            },
        },
        separators=(",", ":"),
    )


INITIAL_FILTER = _filter(1)
LIVE_FILTER = _filter(30)
HISTORY_FILTER = json.dumps(
    {"types": MESSAGE_TYPES, "lazy_load_members": True}, separators=(",", ":")
)
TIMELINE_FILTER = json.dumps(
    {"types": [*MESSAGE_TYPES, "m.reaction", "m.room.redaction"], "lazy_load_members": True},
    separators=(",", ":"),
)


def _iso(ms: Any) -> str | None:
    try:
        return datetime.fromtimestamp(int(ms) / 1000, UTC).isoformat()
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _localpart(user_id: str) -> str:
    return user_id[1:].split(":", 1)[0] if user_id.startswith("@") else user_id


def normalize_homeserver(value: str) -> str:
    """Accept 'matrix.org', 'https://matrix.org/' or '@me:matrix.org'."""
    value = value.strip()
    if value.startswith("@") and ":" in value:
        value = value.split(":", 1)[1]
    if not value.startswith(("http://", "https://")):
        value = f"https://{value}"
    return value.rstrip("/")


def _strip_reply_fallback(body: str) -> str:
    """Remove the '> <@user> quoted text' lines older clients put in front."""
    if not body.startswith("> "):
        return body
    lines = body.split("\n")
    index = 0
    while index < len(lines) and lines[index].startswith(">"):
        index += 1
    if index < len(lines) and lines[index] == "":
        index += 1
    return "\n".join(lines[index:])


def _is_edit_or_redacted(event: dict[str, Any]) -> bool:
    content = event.get("content")
    if not isinstance(content, dict) or not content:
        return True  # redacted
    relates = content.get("m.relates_to")
    return isinstance(relates, dict) and relates.get("rel_type") == "m.replace"


def _media_kind(event: dict[str, Any]) -> str | None:
    if event.get("type") == "m.sticker":
        return "sticker"
    content = event.get("content") or {}
    kind = _MSGTYPE_KIND.get(str(content.get("msgtype") or ""))
    if kind == "audio" and (
        "org.matrix.msc3245.voice" in content or "m.voice" in content
    ):
        return "voice"
    return kind


def _caption(content: dict[str, Any]) -> str:
    """Media body is the file name unless a separate filename is set."""
    body = str(content.get("body") or "")
    filename = content.get("filename")
    if filename and filename != body:
        return body
    return ""


def _file_info(event: dict[str, Any], kind: str | None) -> dict[str, Any] | None:
    if kind in (None, "photo", "sticker"):
        return None
    content = event.get("content") or {}
    info = content.get("info") if isinstance(content.get("info"), dict) else {}
    try:
        size = int(info.get("size") or 0)
    except (TypeError, ValueError):
        size = 0
    return {
        "name": str(content.get("filename") or content.get("body") or ""),
        "size": size,
        "mime": str(info.get("mimetype") or ""),
    }


def _mxc_parts(url: Any) -> tuple[str, str]:
    parsed = urlparse(str(url or ""))
    media_id = parsed.path.lstrip("/")
    if parsed.scheme != "mxc" or not parsed.netloc or not media_id or "/" in media_id:
        raise MessengerError("No attachment")
    return parsed.netloc, media_id


class MatrixClient:
    """Small client-server API client."""

    def __init__(self, hass: HomeAssistant, homeserver: str, token: str = "") -> None:
        """Initialize the client."""
        self.hass = hass
        self.homeserver = homeserver.rstrip("/")
        self.token = token

    async def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: Any = None,
        data: bytes | None = None,
        content_type: str | None = None,
        timeout: float = 30,
        raw: bool = False,
        max_bytes: int = MESSENGER_MEDIA_MAX_BYTES,
    ) -> Any:
        """Call the homeserver and return JSON (or bytes and content type)."""
        headers = {"Accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        if content_type:
            headers["Content-Type"] = content_type
        session = async_get_clientsession(self.hass)
        try:
            async with session.request(
                method,
                f"{self.homeserver}{path}",
                headers=headers,
                params=params,
                json=json_body,
                data=data,
                timeout=aiohttp.ClientTimeout(total=timeout),
            ) as resp:
                if resp.status >= 400:
                    try:
                        err = await resp.json(content_type=None)
                    except ValueError:
                        err = {}
                    code = str(err.get("errcode") or "") if isinstance(err, dict) else ""
                    text = str(err.get("error") or "") if isinstance(err, dict) else ""
                    raise MatrixApiError(resp.status, code, text or f"HTTP {resp.status}")
                if raw:
                    if (getattr(resp, "content_length", None) or 0) > max_bytes:
                        raise MessengerError("File too large")
                    reader = getattr(resp, "content", None)
                    if isinstance(reader, aiohttp.StreamReader):
                        # Bounded read: chunked answers carry no length
                        try:
                            body = await reader.readexactly(max_bytes + 1)
                        except asyncio.IncompleteReadError as err:
                            body = err.partial
                    else:
                        body = await resp.read()
                    if len(body) > max_bytes:
                        raise MessengerError("File too large")
                    return body, resp.content_type
                return await resp.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError) as err:
            raise MessengerError(
                f"Matrix server not reachable: {err or type(err).__name__}"
            ) from err


class MatrixApiError(MessengerError):
    """The homeserver answered with an error."""

    def __init__(self, status: int, errcode: str, message: str) -> None:
        """Keep status and Matrix error code."""
        super().__init__(f"{errcode or status}: {message}")
        self.status = status
        self.errcode = errcode


async def async_discover_homeserver(hass: HomeAssistant, value: str) -> str:
    """Resolve the client API base URL (.well-known), fall back to the input."""
    base = normalize_homeserver(value)
    parsed = urlparse(base)
    try:
        data = await MatrixClient(hass, f"{parsed.scheme}://{parsed.netloc}").request(
            "GET", "/.well-known/matrix/client", timeout=10
        )
        url = (data.get("m.homeserver") or {}).get("base_url") if isinstance(data, dict) else None
        if isinstance(url, str) and url.startswith(("http://", "https://")):
            return url.rstrip("/")
    except MessengerError:
        pass
    return base


async def async_login(
    hass: HomeAssistant, homeserver: str, user: str, password: str, token: str
) -> dict[str, str]:
    """Log in with password or check an access token; return the session."""
    base = await async_discover_homeserver(hass, homeserver or user)
    client = MatrixClient(hass, base)
    if token:
        client.token = token
    else:
        identifier = user if user.startswith("@") else _localpart(user)
        result = await client.request(
            "POST",
            "/_matrix/client/v3/login",
            json_body={
                "type": "m.login.password",
                "identifier": {"type": "m.id.user", "user": identifier},
                "password": password,
                "initial_device_display_name": DEVICE_NAME,
            },
        )
        client.token = str(result.get("access_token") or "")
        if result.get("well_known", {}).get("m.homeserver", {}).get("base_url"):
            client.homeserver = str(result["well_known"]["m.homeserver"]["base_url"]).rstrip("/")
    who = await client.request("GET", "/_matrix/client/v3/account/whoami")
    return {
        "homeserver": client.homeserver,
        "user_id": str(who.get("user_id") or ""),
        "device_id": str(who.get("device_id") or ""),
        "access_token": client.token,
    }


def _store(hass: HomeAssistant) -> Store[dict[str, Any]]:
    return Store(hass, MATRIX_SESSION_STORE_VERSION, MATRIX_SESSION_STORE_KEY, private=True)


async def async_load_session(hass: HomeAssistant) -> dict[str, Any] | None:
    """Return the stored login or None."""
    data = await _store(hass).async_load()
    if isinstance(data, dict) and data.get("access_token") and data.get("homeserver"):
        return data
    return None


async def async_save_session(hass: HomeAssistant, session: dict[str, str]) -> None:
    """Store the login (access token) outside the config entry."""
    await _store(hass).async_save(session)


async def async_remove_session(hass: HomeAssistant, logout: bool = True) -> None:
    """Log the device out on the server and forget the token."""
    session = await async_load_session(hass)
    if session and logout:
        try:
            await MatrixClient(hass, session["homeserver"], session["access_token"]).request(
                "POST", "/_matrix/client/v3/logout", json_body={}, timeout=10
            )
        except MessengerError as err:
            _LOGGER.debug("Matrix logout failed: %s", err)
    await _store(hass).async_remove()


class _Room:
    """What we know about a room from /sync."""

    __slots__ = (
        "avatar",
        "direct",
        "encrypted",
        "heroes",
        "invite",
        "inviter",
        "joined",
        "last_event",
        "member_avatars",
        "members",
        "name",
        "alias",
        "presence",
        "read_ts",
        "unread",
    )

    def __init__(self) -> None:
        self.name = ""
        self.avatar = ""
        self.alias = ""
        self.heroes: list[str] = []
        self.joined = 0
        self.unread = 0
        self.encrypted = False
        self.direct = False
        self.invite = False
        self.inviter = ""
        self.last_event: dict[str, Any] | None = None
        self.members: dict[str, str] = {}
        self.presence: tuple[str, MessengerPresence] | None = None
        self.member_avatars: dict[str, str] = {}
        self.read_ts = 0  # newest message someone else has read


class MatrixModule(MessengerModule):
    """The user's Matrix account."""

    key = KEY
    name = "Matrix"
    capabilities = frozenset(
        {"media_send", "presence", "reactions", "read_receipts", "typing", "voice_send"}
    )

    def __init__(self, hass: HomeAssistant, hub: MessengerHub, session: dict[str, Any]) -> None:
        """Initialize the module."""
        super().__init__()
        self.hass = hass
        self._hub = hub
        self._client = MatrixClient(hass, session["homeserver"], session["access_token"])
        self.user_id = str(session.get("user_id") or "")
        self._rooms: dict[str, _Room] = {}
        self._direct: dict[str, list[str]] = {}
        self._events: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self._reaction_events: OrderedDict[str, tuple[str, str, str, str] | None] = (
            OrderedDict()
        )
        self._since: str | None = None
        self._task: asyncio.Task[None] | None = None
        self._stopping = False

    @property
    def can_new_chat(self) -> bool:
        """Chats can be started with a Matrix ID."""
        return True

    # ------------------------------------------------------------------ sync

    async def async_start(self) -> None:
        """Start the sync loop; it connects and keeps reconnecting."""
        self.status = STATUS_STARTING
        self._stopping = False
        self._task = self.hass.async_create_background_task(
            self._run(), name="chatassistant_matrix_sync"
        )

    async def async_stop(self) -> None:
        """Stop syncing (the login stays valid)."""
        self._stopping = True
        self.status = STATUS_STOPPED
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    def _set_status(self, status: str, error: str | None = None) -> None:
        if status == self.status and error == self.error:
            return
        self.status = status
        self.error = error
        self._hub.emit({"type": "status", **self.as_dict()})

    async def _run(self) -> None:
        backoff = 2
        while not self._stopping:
            try:
                params: dict[str, Any] = {
                    "filter": LIVE_FILTER if self._since else INITIAL_FILTER,
                    "set_presence": "offline",
                    "timeout": SYNC_TIMEOUT_MS if self._since else 0,
                }
                if self._since:
                    params["since"] = self._since
                data = await self._client.request(
                    "GET",
                    "/_matrix/client/v3/sync",
                    params=params,
                    timeout=SYNC_TIMEOUT_MS / 1000 + 30 if self._since else 120,
                )
                initial = self._since is None
                self._since = str(data.get("next_batch") or self._since or "")
                self._apply_sync(data, emit=not initial)
                self._set_status(STATUS_CONNECTED)
                backoff = 2
                continue
            except asyncio.CancelledError:
                raise
            except MatrixApiError as err:
                if err.status == 401 or err.errcode == "M_UNKNOWN_TOKEN":
                    self._set_status(STATUS_UNAUTHORIZED, "token_invalid")
                    return  # needs a new login in the options
                self._set_status(STATUS_ERROR, str(err))
            except (MessengerError, TimeoutError, ValueError) as err:
                _LOGGER.debug("Matrix sync failed: %s", err)
                if self.status == STATUS_CONNECTED:
                    self._set_status(STATUS_STARTING)
            if self._stopping:
                break
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 60)

    def _room(self, room_id: str) -> _Room:
        room = self._rooms.get(room_id)
        if room is None:
            room = self._rooms[room_id] = _Room()
        return room

    def _apply_state(self, room: _Room, events: list[Any]) -> None:
        for event in events:
            if not isinstance(event, dict):
                continue
            etype = event.get("type")
            content = event.get("content") or {}
            if etype == "m.room.name":
                room.name = str(content.get("name") or "")
            elif etype == "m.room.avatar" and event.get("state_key") == "":
                room.avatar = str(content.get("url") or "")
            elif etype == "m.room.canonical_alias":
                room.alias = str(content.get("alias") or "")
            elif etype == "m.room.encryption":
                room.encrypted = True
            elif etype == "m.room.member" and event.get("state_key"):
                user = str(event["state_key"])
                if content.get("displayname"):
                    room.members[user] = str(content["displayname"])
                avatar = content.get("avatar_url")
                if (
                    isinstance(avatar, str)
                    and avatar
                    and content.get("membership") == "join"
                ):
                    room.member_avatars[user] = avatar
                else:
                    room.member_avatars.pop(user, None)
                if user == self.user_id and content.get("membership") == "invite":
                    room.inviter = str(event.get("sender") or "")
                    room.direct = room.direct or bool(content.get("is_direct"))

    def _apply_sync(self, data: dict[str, Any], emit: bool) -> None:
        for event in (data.get("account_data") or {}).get("events") or []:
            if isinstance(event, dict) and event.get("type") == "m.direct":
                content = event.get("content") or {}
                self._direct = {k: list(v) for k, v in content.items() if isinstance(v, list)}
                direct_rooms = {r for rooms in self._direct.values() for r in rooms}
                for room_id, room in self._rooms.items():
                    room.direct = room_id in direct_rooms or room.direct
                    self._clear_changed_presence(room_id, room)
        rooms = data.get("rooms") or {}
        for room_id, info in (rooms.get("invite") or {}).items():
            room = self._room(room_id)
            room.invite = True
            self._apply_state(room, (info.get("invite_state") or {}).get("events") or [])
            self._clear_changed_presence(room_id, room)
            if emit:
                self._hub.emit(
                    {"type": "message", "module": KEY, "chat": self._chat_dict(room_id, room)}
                )
        for room_id in (rooms.get("leave") or {}):
            self._rooms.pop(room_id, None)
            self._hub.emit_typing(KEY, room_id, {}, replace=True)
            self._hub.emit_presence(KEY, room_id, None)
        direct_rooms = {r for rooms_ in self._direct.values() for r in rooms_}
        for room_id, info in (rooms.get("join") or {}).items():
            self._apply_joined(room_id, info, emit, direct_rooms)
        self._apply_presence((data.get("presence") or {}).get("events") or [])

    def _apply_presence(self, events: list[dict[str, Any]]) -> None:
        contacts: dict[str, MessengerPresence] = {}
        now = time.time() * 1000
        for event in events:
            if not isinstance(event, dict) or event.get("type") != "m.presence":
                continue
            sender = event.get("sender")
            content = event.get("content")
            if (
                not isinstance(content, dict)
                or not isinstance(sender, str) or sender == self.user_id
            ):
                continue
            status = content.get("presence")
            if status in ("online", "offline", "unavailable"):
                ago = content.get("last_active_ago")
                last_seen = (
                    _iso(now - ago) if type(ago) is int and 0 <= ago < now else None
                )
                contacts[sender] = MessengerPresence(status == "online", last_seen)
        if not contacts:
            return
        for room_id, room in self._rooms.items():
            peer = self._presence_peer(room_id, room)
            if peer in contacts:
                room.presence = (peer, contacts[peer])
                self._hub.emit_presence(KEY, room_id, contacts[peer])

    def _clear_changed_presence(self, room_id: str, room: _Room) -> None:
        if room.presence and room.presence[0] != self._presence_peer(room_id, room):
            room.presence = None
            self._hub.emit_presence(KEY, room_id, None)

    def _presence_peer(self, room_id: str, room: _Room) -> str:
        if room.invite or room.joined > 2 or self._kind(room) != "user":
            return ""
        peers = [user for user in room.heroes if user != self.user_id]
        if not peers and room.direct:
            peers = [
                user for user, rooms in self._direct.items()
                if user != self.user_id and room_id in rooms
            ]
        return peers[0] if len(peers) == 1 else ""

    def _apply_joined(
        self, room_id: str, info: dict[str, Any], emit: bool, direct_rooms: set[str]
    ) -> None:
        room = self._room(room_id)
        room.invite = False
        room.direct = room.direct or room_id in direct_rooms
        summary = info.get("summary") or {}
        if "m.heroes" in summary:
            room.heroes = [str(h) for h in summary.get("m.heroes") or []]
        if "m.joined_member_count" in summary:
            room.joined = int(summary.get("m.joined_member_count") or 0)
        self._apply_state(room, (info.get("state") or {}).get("events") or [])
        timeline = (info.get("timeline") or {}).get("events") or []
        self._apply_state(room, [e for e in timeline if isinstance(e, dict) and "state_key" in e])
        self._clear_changed_presence(room_id, room)
        notifications = info.get("unread_notifications") or {}
        if "notification_count" in notifications:
            unread = int(notifications.get("notification_count") or 0)
            if emit and room.unread and not unread:
                self._hub.emit({"type": "read", "module": KEY, "chat_id": room_id})
            room.unread = unread
        self._apply_ephemeral(room_id, room, info, emit)
        changed = self._apply_reactions(room_id, timeline)
        for event in timeline:
            if not isinstance(event, dict) or event.get("type") not in MESSAGE_TYPES:
                continue
            if _is_edit_or_redacted(event):
                continue
            self._remember(event, room_id)
            room.last_event = event
            if emit:
                message = self._message(event, room_id)
                self._hub.emit(
                    {
                        "type": "message",
                        "module": KEY,
                        "chat": self._chat_dict(room_id, room),
                        "message": message.to_dict(),
                    }
                )
        if emit:
            for event_id in changed:
                self._hub.emit_reactions(
                    KEY, room_id, event_id,
                    self._reaction_state(room_id, event_id) or ReactionState(),
                )

    def _apply_reactions(self, room_id: str, events: list[Any]) -> set[str]:
        changed: set[str] = set()
        for event in events:
            if not isinstance(event, dict):
                continue
            content = event.get("content") or {}
            if not isinstance(content, dict):
                continue
            kind = event.get("type")
            unsigned = event.get("unsigned") or {}
            if kind == "m.room.redaction" or (
                kind == "m.reaction" and isinstance(unsigned, dict)
                and unsigned.get("redacted_because")
            ):
                if kind == "m.reaction":
                    redacted = event.get("event_id")
                else:
                    redacted = content.get("redacts") or event.get("redacts")
                if not isinstance(redacted, str) or not redacted:
                    continue
                previous = self._reaction_events.get(redacted)
                if previous is not None:
                    if previous[0] != room_id:
                        continue
                    changed.add(previous[1])
                self._reaction_events[redacted] = None
                self._reaction_events.move_to_end(redacted)
            elif kind == "m.reaction":
                event_id = event.get("event_id")
                sender = event.get("sender")
                relation = content.get("m.relates_to") or {}
                if not isinstance(relation, dict) or relation.get("rel_type") != "m.annotation":
                    continue
                target, emoji = relation.get("event_id"), relation.get("key")
                if not all(isinstance(v, str) and v for v in (event_id, sender, target, emoji)):
                    continue
                if len(emoji) > 128 or event_id in self._reaction_events:
                    continue
                self._reaction_events[event_id] = (room_id, target, sender, emoji)
                changed.add(target)
            if len(self._reaction_events) > EVENT_CACHE:
                self._reaction_events.popitem(last=False)
        return changed

    def _reaction_state(self, room_id: str, event_id: str) -> ReactionState | None:
        reactions = {
            (reaction_emoji(emoji), sender)
            for _, (room, target, sender, emoji) in self._matching_reactions(room_id, event_id)
        }
        if not reactions:
            return None
        room = self._rooms.get(room_id)
        return ReactionState.from_actors(
            (emoji, self._sender_name(room, sender), sender == self.user_id)
            for emoji, sender in sorted(reactions)
        )

    def _matching_reactions(
        self, room_id: str, event_id: str
    ) -> Iterator[tuple[str, tuple[str, str, str, str]]]:
        return (
            (reaction_id, item) for reaction_id, item in self._reaction_events.items()
            if item is not None and item[:2] == (room_id, event_id)
        )

    def _apply_ephemeral(
        self, room_id: str, room: _Room, info: dict[str, Any], emit: bool
    ) -> None:
        newest = room.read_ts
        for event in (info.get("ephemeral") or {}).get("events") or []:
            if not isinstance(event, dict):
                continue
            content = event.get("content") or {}
            if event.get("type") == "m.typing":
                actors = {
                    user: True for user in content.get("user_ids") or []
                    if isinstance(user, str) and user != self.user_id
                }
                self._hub.emit_typing(KEY, room_id, actors, timeout=30, replace=True)
                continue
            if event.get("type") != "m.receipt":
                continue
            for event_id, receipts in content.items():
                readers = {
                    **((receipts or {}).get("m.read") or {}),
                    **((receipts or {}).get("m.read.private") or {}),
                }
                if not any(user != self.user_id for user in readers):
                    continue
                cached = self._events.get(event_id)
                stamp = int(cached.get("origin_server_ts") or 0) if cached else max(
                    (int((r or {}).get("ts") or 0) for u, r in readers.items() if u != self.user_id),
                    default=0,
                )
                newest = max(newest, stamp)
        if newest <= room.read_ts:
            return
        room.read_ts = newest
        if emit:
            ids = [
                event_id
                for event_id, event in self._events.items()
                if event.get("room_id") == room_id
                and event.get("sender") == self.user_id
                and int(event.get("origin_server_ts") or 0) <= newest
            ]
            if ids:
                self._hub.emit(
                    {"type": "read", "module": KEY, "chat_id": room_id, "ids": ids, "outbox": True}
                )

    def _remember(self, event: dict[str, Any], room_id: str) -> None:
        event_id = event.get("event_id")
        if not event_id:
            return
        self._events[str(event_id)] = {**event, "room_id": room_id}
        self._events.move_to_end(str(event_id))
        while len(self._events) > EVENT_CACHE:
            self._events.popitem(last=False)

    # --------------------------------------------------------------- mapping

    def _sender_name(self, room: _Room | None, user_id: str) -> str:
        if room and user_id in room.members:
            return room.members[user_id]
        return _localpart(user_id)

    def _room_name(self, room_id: str, room: _Room) -> str:
        if room.name:
            return room.name
        heroes = [h for h in room.heroes if h != self.user_id]
        if heroes:
            return ", ".join(self._sender_name(room, h) for h in heroes[:3])
        if room.alias:
            return room.alias
        if room.invite and room.inviter:
            return self._sender_name(room, room.inviter)
        return room_id

    def _kind(self, room: _Room) -> str:
        if room.direct or (room.joined and room.joined <= 2 and not room.name):
            return "user"
        return "group"

    def _avatar_source(self, room_id: str, room: _Room) -> str:
        if room.avatar.startswith("mxc://"):
            return room.avatar
        if self._kind(room) != "user":
            return ""
        peer = next(
            (
                user
                for user, rooms in self._direct.items()
                if user != self.user_id and room_id in rooms
            ),
            "",
        )
        if not peer:
            peer = next((user for user in room.heroes if user != self.user_id), room.inviter)
        avatar = room.member_avatars.get(peer, "")
        if avatar.startswith("mxc://"):
            return avatar
        return peer if USER_ID_RE.fullmatch(peer) else ""

    @staticmethod
    def _avatar_id(source: str) -> str:
        return AVATAR_PREFIX + sha256(source.encode()).hexdigest()[:24] if source else ""

    def _preview(self, event: dict[str, Any] | None) -> str:
        if not event:
            return ""
        if event.get("type") == "m.room.encrypted":
            return "🔒"
        content = event.get("content") or {}
        kind = _media_kind(event)
        if kind:
            return f"{_MEDIA_LABELS.get(kind, '📎')} {_caption(content)}".strip()
        return _strip_reply_fallback(str(content.get("body") or ""))[:200]

    def _chat_dict(self, room_id: str, room: _Room) -> dict[str, Any]:
        last = room.last_event
        name = self._room_name(room_id, room)
        if room.encrypted:
            name = f"🔒 {name}"
        presence = room.presence[1].to_dict() if room.presence else None
        return {
            "module": KEY,
            "id": room_id,
            "name": name,
            "unread": 1 if room.invite else room.unread,
            "last_text": INVITE_TEXT if room.invite else self._preview(last),
            "last_out": bool(last and last.get("sender") == self.user_id),
            "last_ts": _iso(last.get("origin_server_ts")) if last else None,
            "kind": self._kind(room),
            "avatar_id": self._avatar_id(self._avatar_source(room_id, room)),
            "pinned": False,
            "muted": False,
            **({"presence": presence} if presence is not None else {}),
        }

    def _reply_ref(self, content: dict[str, Any]) -> str | None:
        relates = content.get("m.relates_to")
        if not isinstance(relates, dict):
            return None
        reply = relates.get("m.in_reply_to")
        if isinstance(reply, dict) and reply.get("event_id"):
            return str(reply["event_id"])
        return None

    def _message(
        self, event: dict[str, Any], room_id: str, cursor: str | None = None
    ) -> MessengerMessage:
        room = self._rooms.get(room_id)
        content = event.get("content") or {}
        sender = str(event.get("sender") or "")
        stamp = int(event.get("origin_server_ts") or 0)
        out = sender == self.user_id
        kind = _media_kind(event)
        if event.get("type") == "m.room.encrypted":
            text = ENCRYPTED_TEXT
        elif kind:
            text = _caption(content)
        else:
            text = _strip_reply_fallback(str(content.get("body") or ""))
            if content.get("msgtype") == "m.emote":
                text = f"* {self._sender_name(room, sender)} {text}"
        reply_id = self._reply_ref(content)
        reply = None
        if reply_id:
            quoted = self._events.get(reply_id)
            reply = {
                "id": reply_id,
                "text": self._preview(quoted) if quoted else "",
                "sender": (
                    self._sender_name(room, str(quoted.get("sender") or "")) if quoted else ""
                ),
            }
        event_id = str(event.get("event_id") or "")
        return MessengerMessage(
            module=KEY,
            chat_id=room_id,
            id=event_id,
            text=text,
            ts=_iso(stamp),
            out=out,
            sender="" if out else self._sender_name(room, sender),
            media=single_message_media(kind, _file_info(event, kind)),
            read=bool(out and room and stamp <= room.read_ts),
            sort=stamp,
            cursor=cursor,
            anchor=f"ev:{event_id}",
            reply=reply,
            reaction_state=self._reaction_state(room_id, event_id),
            reaction_allowed=(
                False
                if (room and room.encrypted) or event.get("type") == "m.room.encrypted"
                else None
            ),
        )

    # ------------------------------------------------------------ interface

    def _require_connected(self) -> None:
        if self.status != STATUS_CONNECTED:
            raise MessengerError("Matrix is not connected")

    @staticmethod
    def _r(room_id: str) -> str:
        return quote(room_id, safe="")

    async def async_list_chats(self, limit: int) -> list[dict[str, Any]]:
        """Return the rooms, invites first, then by last message."""
        self._require_connected()
        chats = [self._chat_dict(room_id, room) for room_id, room in self._rooms.items()]
        chats.sort(key=lambda c: (c["last_text"] == INVITE_TEXT, c["last_ts"] or ""), reverse=True)
        return chats[:limit]

    async def _ensure_joined(self, room_id: str) -> None:
        room = self._rooms.get(room_id)
        if room is None or not room.invite:
            return
        await self._client.request("POST", f"/_matrix/client/v3/join/{self._r(room_id)}", json_body={})
        room.invite = False
        if room.direct and room.inviter:
            await self._add_direct(room.inviter, room_id)

    async def _fetch_quotes(self, room_id: str, events: list[dict[str, Any]]) -> None:
        """Load quoted messages that are not in the cache (at most 10)."""
        missing = []
        for event in events:
            ref = self._reply_ref(event.get("content") or {})
            if ref and ref not in self._events and ref not in missing:
                missing.append(ref)

        async def fetch(event_id: str) -> None:
            try:
                event = await self._client.request(
                    "GET",
                    f"/_matrix/client/v3/rooms/{self._r(room_id)}/event/{quote(event_id, safe='')}",
                    timeout=10,
                )
            except MessengerError:
                return
            if isinstance(event, dict):
                self._remember(event, room_id)

        await asyncio.gather(*(fetch(e) for e in missing[:10]))

    def _usable(self, events: list[Any]) -> list[dict[str, Any]]:
        return [
            e
            for e in events
            if isinstance(e, dict)
            and e.get("type") in MESSAGE_TYPES
            and not _is_edit_or_redacted(e)
        ]

    async def async_get_messages(
        self, chat_id: str, limit: int, before: int | str | None
    ) -> list[dict[str, Any]]:
        """Return messages oldest first; opening an invite accepts it."""
        self._require_connected()
        await self._ensure_joined(chat_id)
        base = f"/_matrix/client/v3/rooms/{self._r(chat_id)}"
        before = str(before) if before is not None else None
        if before and before.startswith("$"):
            return []  # no older page left
        if before and before.startswith("ev:"):
            data = await self._client.request(
                "GET",
                f"{base}/context/{quote(before[3:], safe='')}",
                params={"limit": limit * 2, "filter": TIMELINE_FILTER},
            )
            self._apply_members(chat_id, data.get("state") or [])
            events = list(reversed(data.get("events_before") or [])) + [data.get("event")]
            self._apply_reactions(chat_id, [*events, *(data.get("events_after") or [])])
            events = self._usable(events)
            token = data.get("start")
        else:
            events, token = [], before
            for _ in range(20):  # extra pages can contain only reactions or redactions
                params: dict[str, Any] = {
                    "dir": "b", "limit": limit - len(events), "filter": TIMELINE_FILTER
                }
                if token:
                    params["from"] = token
                data = await self._client.request("GET", f"{base}/messages", params=params)
                self._apply_members(chat_id, data.get("state") or [])
                chunk = data.get("chunk") or []
                self._apply_reactions(chat_id, chunk)
                events.extend(self._usable(chunk))
                next_token = data.get("end")
                if len(events) >= limit or not next_token or next_token == token:
                    token = next_token
                    break
                token = next_token
            events.reverse()
        for event in events:
            self._remember(event, chat_id)
        await self._fetch_quotes(chat_id, events)
        cursor = str(token) if token else None
        messages = [self._message(e, chat_id, cursor) for e in events]
        messages.sort(key=lambda m: m.sort)
        if messages and cursor is None:
            messages[0].cursor = messages[0].id  # "$…": nothing older
        return [message.to_dict() for message in messages]

    def _apply_members(self, room_id: str, events: list[Any]) -> None:
        self._apply_state(self._room(room_id), events)

    def _check_writable(self, chat_id: str) -> _Room:
        room = self._rooms.get(chat_id)
        if room is None:
            raise MessengerError("Unknown room")
        if room.encrypted:
            raise MessengerError(
                "This room is end-to-end encrypted; ChatAssistant cannot send there"
            )
        return room

    async def _send_event(
        self, chat_id: str, content: dict[str, Any], reply_to: str | None
    ) -> dict[str, Any]:
        if reply_to:
            content["m.relates_to"] = {"m.in_reply_to": {"event_id": reply_to}}
        txn = uuid.uuid4().hex
        result = await self._client.request(
            "PUT",
            f"/_matrix/client/v3/rooms/{self._r(chat_id)}/send/m.room.message/{txn}",
            json_body=content,
        )
        event = {
            "type": "m.room.message",
            "event_id": str(result.get("event_id") or ""),
            "sender": self.user_id,
            "origin_server_ts": int(time.time() * 1000),
            "content": content,
        }
        self._remember(event, chat_id)
        return self._message(event, chat_id).to_dict()

    async def async_send_text(
        self, chat_id: str, text: str, reply_to: str | None = None
    ) -> dict[str, Any]:
        """Send a text message."""
        self._require_connected()
        await self._ensure_joined(chat_id)
        self._check_writable(chat_id)
        return await self._send_event(chat_id, {"msgtype": "m.text", "body": text}, reply_to)

    async def async_send_typing(self, chat_id: str) -> None:
        """Renew typing in an already joined Matrix room."""
        self._require_connected()
        room = self._rooms.get(chat_id)
        if room is None or room.invite or room.encrypted:
            raise MessengerError
        user = quote(self.user_id, safe="")
        await self._client.request(
            "PUT", f"/_matrix/client/v3/rooms/{self._r(chat_id)}/typing/{user}",
            json_body={"typing": True, "timeout": 8000},
        )

    async def async_react(
        self, chat_id: str, message_id: str, emoji: str, *, remove: bool
    ) -> None:
        """Send an annotation or redact the account's existing annotation."""
        self._require_connected()
        self._check_writable(chat_id)
        if not message_id.startswith("$"):
            raise MessengerError
        base = f"/_matrix/client/v3/rooms/{self._r(chat_id)}"
        if remove:
            # Relations also finds annotations outside the cached timeline.
            params: dict[str, Any] = {}
            path = f"{base}/relations/{quote(message_id, safe='')}/m.annotation/m.reaction"
            while True:
                page = await self._client.request("GET", path, params=params)
                self._apply_reactions(chat_id, page.get("chunk") or [])
                if not (token := page.get("next_batch")) or token == params.get("from"):
                    break
                params["from"] = token
            for reaction_id, (_, _, sender, key) in list(
                self._matching_reactions(chat_id, message_id)
            ):
                if sender == self.user_id and reaction_emoji(key) == emoji:
                    await self._client.request(
                        "PUT",
                        f"{base}/redact/{quote(reaction_id, safe='')}/{uuid.uuid4().hex}",
                        json_body={},
                    )
                    self._reaction_events[reaction_id] = None
        else:
            relation = {"rel_type": "m.annotation", "event_id": message_id, "key": emoji}
            result = await self._client.request(
                "PUT", f"{base}/send/m.reaction/{uuid.uuid4().hex}",
                json_body={"m.relates_to": relation},
            )
            self._apply_reactions(
                chat_id,
                [{
                    "type": "m.reaction", "sender": self.user_id,
                    "event_id": result.get("event_id"), "content": {"m.relates_to": relation},
                }],
            )
        self._hub.emit_reactions(
            KEY, chat_id, message_id,
            self._reaction_state(chat_id, message_id) or ReactionState(),
        )

    async def async_send_media(
        self,
        chat_id: str,
        media: OutgoingMedia,
        caption: str,
        reply_to: str | None = None,
    ) -> dict[str, Any]:
        """Upload a file to the media repository and post it."""
        self._require_connected()
        await self._ensure_joined(chat_id)
        self._check_writable(chat_id)
        if media.kind == "voice":
            converted = await async_convert_voice(self.hass, media, "ogg")
            media = converted or replace(media, kind="audio")
        upload = await self._client.request(
            "POST",
            "/_matrix/media/v3/upload",
            params={"filename": media.filename},
            data=media.data,
            content_type=media.mime,
            timeout=120,
        )
        info: dict[str, Any] = {"mimetype": media.mime, "size": len(media.data)}
        if media.duration:
            info["duration"] = media.duration * 1000
        content: dict[str, Any] = {
            "msgtype": _KIND_MSGTYPE.get(media.kind, "m.file"),
            "body": caption or media.filename,
            "filename": media.filename,
            "url": str(upload.get("content_uri") or ""),
            "info": info,
        }
        if media.kind == "voice":
            content["org.matrix.msc3245.voice"] = {}
            content["org.matrix.msc1767.audio"] = {"duration": media.duration * 1000}
        return await self._send_event(chat_id, content, reply_to)

    async def async_search(
        self, chat_id: str, query: str, limit: int
    ) -> list[dict[str, Any]]:
        """Server-side search; falls back to scanning recent messages."""
        self._require_connected()
        try:
            data = await self._client.request(
                "POST",
                "/_matrix/client/v3/search",
                json_body={
                    "search_categories": {
                        "room_events": {
                            "search_term": query,
                            "filter": {"rooms": [chat_id], "limit": limit},
                            "order_by": "recent",
                        }
                    }
                },
                timeout=60,
            )
            results = (
                (data.get("search_categories") or {}).get("room_events") or {}
            ).get("results") or []
            events = self._usable([r.get("result") for r in results if isinstance(r, dict)])
        except MatrixApiError as err:
            _LOGGER.debug("Matrix server search failed, scanning instead: %s", err)
            events = await self._scan(chat_id, query, limit)
        for event in events:
            self._remember(event, chat_id)
        hits = [self._message(e, chat_id) for e in events]
        hits.sort(key=lambda m: m.sort, reverse=True)
        return [message.to_dict() for message in hits[:limit]]

    async def _scan(self, chat_id: str, query: str, limit: int) -> list[dict[str, Any]]:
        base = f"/_matrix/client/v3/rooms/{self._r(chat_id)}/messages"
        token: str | None = None
        found: list[dict[str, Any]] = []
        scanned = 0
        while scanned < SEARCH_SCAN and len(found) < limit:
            params: dict[str, Any] = {"dir": "b", "limit": 100, "filter": HISTORY_FILTER}
            if token:
                params["from"] = token
            data = await self._client.request("GET", base, params=params, timeout=60)
            chunk = data.get("chunk") or []
            scanned += len(chunk)
            found += [
                e
                for e in self._usable(chunk)
                if text_matches((e.get("content") or {}).get("body"), query)
            ]
            token = data.get("end")
            if not token or not chunk:
                break
        return found

    async def async_mark_read(self, chat_id: str) -> None:
        """Set the read marker to the newest message (also read on other devices)."""
        self._require_connected()
        room = self._rooms.get(chat_id)
        if room is None or room.invite or not room.last_event:
            return
        event_id = room.last_event.get("event_id")
        if not event_id:
            return
        await self._client.request(
            "POST",
            f"/_matrix/client/v3/rooms/{self._r(chat_id)}/read_markers",
            json_body={"m.fully_read": event_id, "m.read": event_id},
        )
        room.unread = 0

    async def async_get_media(self, chat_id: str, message_id: str) -> tuple[bytes, str]:
        """Download the attachment of a message (authenticated media)."""
        self._require_connected()
        if message_id.startswith(AVATAR_PREFIX):
            room = self._rooms.get(chat_id)
            source = self._avatar_source(chat_id, room) if room else ""
            if not source or self._avatar_id(source) != message_id:
                raise MessengerError("No avatar")
            if source.startswith("@"):
                profile = await self._client.request(
                    "GET", f"/_matrix/client/v3/profile/{quote(source, safe='')}/avatar_url"
                )
                source = profile.get("avatar_url", "")
            data, mime = await self._download_media(source, AVATAR_MAX_BYTES)
            if mime not in AVATAR_TYPES:
                raise MessengerError("Unsupported avatar image")
            return data, mime
        event = self._events.get(message_id)
        if event is None:
            event = await self._client.request(
                "GET",
                f"/_matrix/client/v3/rooms/{self._r(chat_id)}/event/{quote(message_id, safe='')}",
            )
        content = (event or {}).get("content") or {}
        data, content_type = await self._download_media(content.get("url"))
        info = content.get("info") if isinstance(content.get("info"), dict) else {}
        mime = str(info.get("mimetype") or "").split(";")[0].strip()
        return data, mime or content_type

    async def _download_media(
        self, url: Any, max_bytes: int = MESSENGER_MEDIA_MAX_BYTES
    ) -> tuple[bytes, str]:
        server, media_id = _mxc_parts(url)
        path = f"{quote(server, safe='')}/{quote(media_id, safe='')}"
        try:
            data, content_type = await self._client.request(
                "GET", f"/_matrix/client/v1/media/download/{path}",
                raw=True, timeout=60, max_bytes=max_bytes,
            )
        except MatrixApiError as err:
            if err.status not in (400, 404, 405):
                raise
            # Servers before Matrix 1.11 only have the unauthenticated endpoint
            data, content_type = await self._client.request(
                "GET", f"/_matrix/media/v3/download/{path}",
                raw=True, timeout=60, max_bytes=max_bytes,
            )
        return data, content_type

    async def _add_direct(self, user_id: str, room_id: str) -> None:
        rooms = self._direct.setdefault(user_id, [])
        if room_id in rooms:
            return
        rooms.append(room_id)
        try:
            await self._client.request(
                "PUT",
                f"/_matrix/client/v3/user/{quote(self.user_id, safe='')}/account_data/m.direct",
                json_body=self._direct,
            )
        except MessengerError as err:
            _LOGGER.debug("Could not update m.direct: %s", err)

    async def async_open_chat(self, address: str) -> dict[str, Any]:
        """Open the direct chat with a Matrix ID, creating it if needed."""
        self._require_connected()
        user_id = address.strip()
        if not USER_ID_RE.match(user_id):
            raise MessengerError("Use a Matrix ID like @name:matrix.org")
        for room_id in self._direct.get(user_id, []):
            room = self._rooms.get(room_id)
            if room is not None and not room.invite:
                return self._chat_dict(room_id, room)
        result = await self._client.request(
            "POST",
            "/_matrix/client/v3/createRoom",
            json_body={"is_direct": True, "invite": [user_id], "preset": "trusted_private_chat"},
        )
        room_id = str(result.get("room_id") or "")
        if not room_id:
            raise MessengerError("The server did not create the room")
        room = self._room(room_id)
        room.direct = True
        room.heroes = [user_id]
        room.joined = 1
        await self._add_direct(user_id, room_id)
        return self._chat_dict(room_id, room)

    async def async_logout(self) -> None:
        """Log this device out on the server."""
        await async_remove_session(self.hass)
