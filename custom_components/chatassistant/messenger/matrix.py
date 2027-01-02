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
from collections.abc import Callable, Iterator
from dataclasses import replace
from datetime import UTC, datetime
from functools import partial
from hashlib import sha256
import json
import logging
import math
import re
import time
from typing import TYPE_CHECKING, Any, cast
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
    MESSENGER_UPLOAD_MAX_BYTES,
)
from ..texts import home_text
from . import ACTION_ALLOWED, check_action_allowed
from .base import (
    STATUS_CONNECTED,
    STATUS_ERROR,
    STATUS_STARTING,
    STATUS_STOPPED,
    STATUS_UNAUTHORIZED,
    ContactCard,
    GroupManagementUnsupportedError,
    MessageDeleteNotAllowed,
    MessageEditNotAllowed,
    MessageForwardNotAllowed,
    MessengerError,
    MessengerMessage,
    MessengerModule,
    MessengerPresence,
    MessengerSendUnconfirmedError,
    OutgoingMedia,
    PollUnsupportedError,
    ReactionState,
    animation_kind,
    geo_uri_coords,
    group_event_dict,
    location_dict,
    mention_entry,
    messenger_action_error,
    poll_dict,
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
EDIT_HISTORY_LIMIT = 20
MESSAGE_TYPES = [
    "m.room.message",
    "m.room.encrypted",
    "m.sticker",
    "m.poll.start",
    "org.matrix.msc3381.poll.start",
]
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
LIVE_TIMELINE_LIMIT = 30
LIVE_FILTER = _filter(LIVE_TIMELINE_LIMIT)
TIMELINE_FILTER = json.dumps(
    {
        "types": [
            *MESSAGE_TYPES,
            "m.reaction",
            "m.room.redaction",
            "m.poll.response",
            "org.matrix.msc3381.poll.response",
            "m.poll.end",
            "org.matrix.msc3381.poll.end",
        ],
        "lazy_load_members": True,
    },
    separators=(",", ":"),
)


def _matrix_group_event(event: dict[str, Any], actor: str) -> dict[str, Any] | None:
    """Normalize Matrix room state events into group_event dicts (F22)."""
    kind = event.get("type")
    content = event.get("content")
    if not isinstance(content, dict):
        return None
    if kind == "m.room.name":
        return group_event_dict("name_changed", actor=actor, value=str(content.get("name") or ""))
    if kind == "m.room.topic":
        return group_event_dict("description_changed", actor=actor, value=str(content.get("topic") or ""))
    if kind == "m.room.power_levels":
        return group_event_dict("admin_changed", actor=actor)
    if kind == "m.room.member":
        membership = str(content.get("membership") or "").lower()
        target = str(event.get("state_key") or "")
        if membership == "join":
            return group_event_dict("joined", actor=actor, target=target)
        if membership in ("leave", "ban"):
            return group_event_dict("left", actor=actor, target=target, value=membership)
    return None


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


def _edit_target(event: Any) -> str | None:
    if not isinstance(event, dict) or event.get("type") != "m.room.message":
        return None
    content = event.get("content") or {}
    relation = content.get("m.relates_to")
    new_content = content.get("m.new_content")
    if (
        isinstance(relation, dict) and relation.get("rel_type") == "m.replace"
        and isinstance(new_content, dict) and isinstance(new_content.get("body"), str)
        and "state_key" not in event and isinstance(event.get("origin_server_ts"), int)
    ):
        return relation.get("event_id") or None
    return None


def _edit_order(event: dict[str, Any]) -> tuple[int, str]:
    return int(event.get("origin_server_ts") or 0), str(event.get("event_id") or "")


def _edit_redaction(event: Any) -> tuple[str | None, int]:
    if not isinstance(event, dict):
        return None, 0
    if event.get("type") == "m.room.redaction":
        target = (event.get("content") or {}).get("redacts") or event.get("redacts")
        return target, _edit_order(event)[0]
    cause = (event.get("unsigned") or {}).get("redacted_because")
    if event.get("type") in MESSAGE_TYPES and isinstance(cause, dict):
        return event.get("event_id"), _edit_order(cause)[0]
    return None, 0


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
    info = content.get("info")
    if not isinstance(info, dict):
        info = {}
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

    def __init__(
        self, hass: HomeAssistant, homeserver: str, token: str | None = None
    ) -> None:
        """Initialize the client."""
        self.hass = hass
        self.homeserver = homeserver.rstrip("/")
        self.token = token or ""
        self.local_bridge = False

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
        send: bool = False,
    ) -> Any:
        """Call the homeserver and return JSON (or bytes and content type).

        With ``send``, an answer lost or unreadable after the request went
        out raises MessengerSendUnconfirmedError: the event may exist.
        """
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
                allow_redirects=not self.local_bridge,
                params=params,
                json=json_body,
                data=data,
                timeout=aiohttp.ClientTimeout(total=timeout),
            ) as resp:
                if (
                    self.local_bridge
                    and resp.status >= 300
                    and path not in ("/whoami", "/_matrix/client/v3/sync")
                ):
                    if resp.status == 429:
                        _LOGGER.debug("Local bridge request throttled (HTTP 429)")
                    else:
                        _LOGGER.warning(
                            "Local bridge request failed (HTTP %d)", resp.status
                        )
                if send and resp.status in (502, 504):
                    # A proxy lost the answer: the event may exist
                    raise MessengerSendUnconfirmedError(f"Matrix error {resp.status}")
                if resp.status >= 400 or (self.local_bridge and resp.status >= 300):
                    try:
                        err = await resp.json(content_type=None)
                    except ValueError:
                        err = {}
                    code = str(err.get("errcode") or "") if isinstance(err, dict) else ""
                    text = str(err.get("error") or "") if isinstance(err, dict) else ""
                    raw_retry = (
                        err.get("retry_after_ms") if isinstance(err, dict) else None
                    )
                    retry_after_ms: int | None = None
                    if (
                        isinstance(raw_retry, (int, float))
                        and not isinstance(raw_retry, bool)
                        and (isinstance(raw_retry, int) or math.isfinite(raw_retry))
                    ):
                        retry_after_ms = max(0, min(int(raw_retry), 300_000))
                    if self.local_bridge:
                        raise MatrixApiError(
                            resp.status, code, "", retry_after_ms=retry_after_ms
                        )
                    raise MatrixApiError(
                        resp.status,
                        code,
                        text or f"HTTP {resp.status}",
                        retry_after_ms=retry_after_ms,
                    )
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
                try:
                    return await resp.json(content_type=None)
                except ValueError as err:
                    if send:
                        raise MessengerSendUnconfirmedError(
                            "Matrix answer unreadable"
                        ) from err
                    raise MatrixDiscoveryError from err
        except (aiohttp.ClientError, TimeoutError) as err:
            if send and not isinstance(
                err, aiohttp.ClientConnectorError | aiohttp.ConnectionTimeoutError
            ):
                raise MessengerSendUnconfirmedError(
                    f"Matrix answer lost: {type(err).__name__}"
                ) from err
            if self.local_bridge:
                raise MessengerError(type(err).__name__) from None
            raise MessengerError(
                f"Matrix server not reachable: {err or type(err).__name__}"
            ) from err


class MatrixApiError(MessengerError):
    """The homeserver answered with an error."""

    def __init__(
        self,
        status: int,
        errcode: str,
        message: str,
        *,
        retry_after_ms: int | None = None,
    ) -> None:
        """Keep status, Matrix error code, and optional rate-limit delay."""
        super().__init__(f"{errcode or status}: {message}" if message else f"HTTP {status}")
        self.status = status
        self.errcode = errcode
        self.retry_after_ms = retry_after_ms


class MatrixDiscoveryError(MessengerError):
    """The supplied server did not resolve to a valid Matrix API."""


def _server_url(value: Any, *, allow_http: bool = False) -> str:
    """Accept an absolute API base, including an optional path prefix."""
    if not isinstance(value, str) or any(c.isspace() for c in value):
        raise MatrixDiscoveryError
    try:
        url = urlparse(value)
        if (
            url.scheme not in (("https", "http") if allow_http else ("https",))
            or not url.hostname
            or url.port == 0
            or url.username is not None
            or url.query
            or url.fragment
            or "\\" in value
        ):
            raise MatrixDiscoveryError
    except ValueError as err:
        raise MatrixDiscoveryError from err
    return value.rstrip("/")


def _delegated_url(base: str, data: Any) -> str:
    """Extract the API address from a discovery or login response."""
    server = data.get("m.homeserver") if isinstance(data, dict) else None
    if not isinstance(server, dict):
        raise MatrixDiscoveryError
    return _server_url(server.get("base_url"), allow_http=base.startswith("http://"))


async def _validated_server(hass: HomeAssistant, url: str) -> str:
    """Check the Matrix API before sending credentials to it."""
    try:
        response = await MatrixClient(hass, url).request(
            "GET", "/_matrix/client/versions", timeout=10
        )
    except (MessengerError, ValueError) as err:
        raise MatrixDiscoveryError from err
    versions = response.get("versions") if isinstance(response, dict) else None
    if not isinstance(versions, list) or not any(
        isinstance(v, str) and v.strip() for v in versions
    ):
        raise MatrixDiscoveryError
    return url


async def async_discover_homeserver(hass: HomeAssistant, value: str) -> str:
    """Prefer a verified delegation, falling back to the verified input."""
    base = _server_url(normalize_homeserver(value), allow_http=True)
    parsed = urlparse(base)
    try:
        data = await MatrixClient(hass, f"{parsed.scheme}://{parsed.netloc}").request(
            "GET", "/.well-known/matrix/client", timeout=10
        )
        url = _delegated_url(base, data)
        if url != base:
            return await _validated_server(hass, url)
    except (MessengerError, ValueError) as err:
        _LOGGER.debug("Checking supplied Matrix server after %s", type(err).__name__)
    return await _validated_server(hass, base)


async def async_login(
    hass: HomeAssistant, homeserver: str, user: str, password: str, token: str
) -> dict[str, Any]:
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
        if not isinstance(result, dict) or not result.get("access_token"):
            raise MatrixDiscoveryError
        client.token = str(result["access_token"])
        if "well_known" in result:
            client.homeserver = await _validated_server(
                hass, _delegated_url(base, result["well_known"])
            )
    who = await client.request("GET", "/_matrix/client/v3/account/whoami")
    if not isinstance(who, dict) or not who.get("user_id"):
        raise MatrixDiscoveryError
    return {
        "owns_session": not token,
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


async def async_save_session(hass: HomeAssistant, session: dict[str, Any]) -> None:
    """Store the login (access token) outside the config entry."""
    await _store(hass).async_save(session)


async def async_remove_session(hass: HomeAssistant, logout: bool = True) -> None:
    """Only revoke devices created here. Legacy tokens have unknown origin."""
    session = await async_load_session(hass)
    if session and logout and session.get("owns_session") is True:
        try:
            await MatrixClient(hass, session["homeserver"], session["access_token"]).request(
                "POST", "/_matrix/client/v3/logout", json_body={}, timeout=10
            )
        except MessengerError as err:
            _LOGGER.debug("Matrix logout failed (%s)", type(err).__name__)
    await _store(hass).async_remove()


class _Room:
    """What we know about a room from /sync."""

    __slots__ = (
        "alias",
        "avatar",
        "direct",
        "encrypted",
        "encryption_lock",
        "heroes",
        "invite",
        "inviter",
        "joined",
        "last_event",
        "member_avatars",
        "members",
        "name",
        "power_levels",
        "presence",
        "read_event_id",
        "read_ts",
        "topic",
        "unread",
    )

    def __init__(self) -> None:
        self.name = ""
        self.avatar = ""
        self.alias = ""
        self.topic = ""
        self.heroes: list[str] = []
        self.joined = 0
        self.unread = 0
        self.encrypted: bool | None = False
        self.encryption_lock = asyncio.Lock()
        self.direct = False
        self.invite = False
        self.inviter = ""
        self.last_event: dict[str, Any] | None = None
        self.members: dict[str, str] = {}
        self.presence: tuple[str, MessengerPresence] | None = None
        self.power_levels: dict[str, Any] = {}
        self.member_avatars: dict[str, str] = {}
        self.read_event_id: str | None = None
        self.read_ts = 0  # newest message someone else has read


class MatrixModule(MessengerModule):
    """The user's Matrix account."""

    key = KEY
    name = "Matrix"
    capabilities = frozenset(
        {"any_reaction", "contact_send",
         "delete_for_all", "edit", "group_create", "location",
         "media_send", "mentions", "presence", "reactions", "read_receipts",
         "sticker_send", "typing", "voice_send"}
    )

    def __init__(self, hass: HomeAssistant, hub: MessengerHub, session: dict[str, Any]) -> None:
        """Initialize the module."""
        super().__init__()
        self.hass = hass
        self._hub = hub
        self._client = MatrixClient(
            hass, session.get("homeserver", ""), session.get("access_token")
        )
        self.user_id = str(session.get("user_id") or "")
        self.account_ids = (self.user_id,)
        self._upload_limit = MESSENGER_UPLOAD_MAX_BYTES
        self._limit_expires = 0.0
        self._limit_lock = asyncio.Lock()
        self._rooms: dict[str, _Room] = {}
        self._direct: dict[str, list[str]] = {}
        self._events: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self._edits: OrderedDict[
            tuple[str, str, str], dict[str, dict[str, Any]]
        ] = OrderedDict()
        self._redacted_edits: OrderedDict[tuple[str, str], bool] = OrderedDict()
        self._edit_restorations: OrderedDict[tuple[str, str], int] = OrderedDict()
        self._reaction_events: OrderedDict[str, tuple[str, str, str, str] | None] = (
            OrderedDict()
        )
        self._polls: OrderedDict[tuple[str, str], dict[str, Any]] = OrderedDict()
        self._poll_votes: dict[tuple[str, str], dict[str, tuple[int, list[str]]]] = {}
        self._poll_closed: set[tuple[str, str]] = set()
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
            self._run(), name=f"chatassistant_{self.key}_sync"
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

    async def _before_sync(self) -> bool:
        """A bridge may need to wait for its upstream account."""
        return True

    async def _prepare_sync(self, data: dict[str, object]) -> None:
        """Let bridges restrict the batch before edit lookup, archive and events."""

    async def _run(self) -> None:
        backoff = 2
        while not self._stopping:
            try:
                if not await self._before_sync():
                    await asyncio.sleep(30)
                    continue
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
                next_batch = data.get("next_batch") if isinstance(data, dict) else None
                if not isinstance(next_batch, str) or not next_batch:
                    # Keep the previous cursor and initial history semantics on retry.
                    raise MessengerError("Invalid Matrix sync response")
                await self._prepare_sync(data)
                initial = self._since is None
                if not initial or self._hub.archive.enabled:
                    await self._fetch_edit_targets(data)
                self._apply_sync(data, emit=not initial)
                self._since = next_batch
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
            except (
                AttributeError, KeyError, TypeError, ValueError, OverflowError
            ) as err:
                # A malformed nested field must not kill the listener. Keep the
                # cursor and never include the offending value in diagnostics.
                _LOGGER.debug("Invalid Matrix sync data (%s)", type(err).__name__)
                if self._client.local_bridge:
                    self._set_status(STATUS_ERROR, "bridge_offline")
                elif self.status == STATUS_CONNECTED:
                    self._set_status(STATUS_STARTING)
            except (MessengerError, TimeoutError) as err:
                if self._client.local_bridge:
                    self._set_status(STATUS_ERROR, "app_missing")
                _LOGGER.debug("Matrix sync failed: %s", err)
                if self.status == STATUS_CONNECTED:
                    self._set_status(STATUS_STARTING)
            if self._stopping:
                break
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 60)

    def _room(self, room_id: str, *, pending: bool = False) -> _Room:
        room = self._rooms.get(room_id)
        if room is None:
            room = self._rooms[room_id] = _Room()
            if pending:
                room.encrypted = None
        return room

    def _apply_state(self, room: _Room, events: list[Any]) -> None:
        for event in events:
            if not isinstance(event, dict):
                continue
            etype = event.get("type")
            content = event.get("content") or {}
            if etype == "m.room.name":
                room.name = str(content.get("name") or "")
            elif etype == "m.room.topic":
                room.topic = str(content.get("topic") or "")
            elif etype == "m.room.avatar" and event.get("state_key") == "":
                room.avatar = str(content.get("url") or "")
            elif etype == "m.room.canonical_alias":
                room.alias = str(content.get("alias") or "")
            elif etype == "m.room.encryption":
                room.encrypted = True
            elif etype == "m.room.power_levels":
                room.power_levels = content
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
            if not room.encrypted:
                room.encrypted = None
            self._apply_state(room, (info.get("invite_state") or {}).get("events") or [])
            self._clear_changed_presence(room_id, room)
            if emit:
                self._hub.emit(
                    {"type": "message", "module": self.key, "chat": self._chat_dict(room_id, room)}
                )
        for room_id in (rooms.get("leave") or {}):
            self._rooms.pop(room_id, None)
            self._hub.emit_typing(self.key, room_id, {}, replace=True)
            self._hub.emit_presence(self.key, room_id, None)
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
                self._hub.emit_presence(self.key, room_id, contacts[peer])

    def _clear_changed_presence(self, room_id: str, room: _Room) -> None:
        if room.presence and room.presence[0] != self._presence_peer(room_id, room):
            room.presence = None
            self._hub.emit_presence(self.key, room_id, None)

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

    def _publish_change(
        self, room_id: str, publish: Callable[[], None], *,
        message_id: str | None = None, deleted: str | None = None,
    ) -> None:
        """Allow bridges to defer side effects until portal validation succeeds."""
        publish()

    def _publish_message(
        self, room_id: str, room: _Room, message: MessengerMessage
    ) -> None:
        event = {
            "type": "message",
            "module": self.key,
            "chat": self._chat_dict(room_id, room),
            "message": message.to_dict(),
        }
        self._publish_change(
            room_id, partial(self._hub.emit, event),
            message_id=str(message.id) if message.id else None,
        )

    def _is_deleted(self, room_id: str, event_id: str) -> bool:
        return self._hub.is_deleted(self.key, room_id, event_id)

    def _apply_joined(
        self, room_id: str, info: dict[str, Any], emit: bool, direct_rooms: set[str],
        *, receipt: str | None = None,
    ) -> None:
        room = self._room(room_id)
        room.invite = False
        room.direct = room.direct or room_id in direct_rooms
        summary = info.get("summary") or {}
        if "m.heroes" in summary:
            room.heroes = [str(h) for h in summary.get("m.heroes") or []]
        if "m.joined_member_count" in summary:
            room.joined = int(summary.get("m.joined_member_count") or 0)
        state = (info.get("state") or {}).get("events") or []
        self._apply_state(room, state)
        timeline = (info.get("timeline") or {}).get("events") or []
        self._apply_state(room, [e for e in timeline if isinstance(e, dict) and "state_key" in e])
        # A partial delta without the creation event leaves the check to send.
        if room.encrypted is None and any(
            isinstance(event, dict)
            and event.get("type") == "m.room.create"
            and event.get("state_key") == ""
            for event in (*state, *timeline)
        ):
            room.encrypted = False
        self._clear_changed_presence(room_id, room)
        # Commit the marker alongside unread, before decoding message metadata.
        if receipt:
            room.read_event_id = receipt
        notifications = info.get("unread_notifications") or {}
        if "notification_count" in notifications:
            unread = int(notifications.get("notification_count") or 0)
            if emit and room.unread and not unread:
                self._hub.emit({"type": "read", "module": self.key, "chat_id": room_id})
            room.unread = unread
        self._apply_ephemeral(room_id, room, info, emit)
        edited = self._apply_edits(room_id, timeline)
        changed = self._apply_reactions(room_id, timeline)
        poll_changed = self._apply_polls(room_id, timeline)
        for event in self._usable(timeline, room_id):
            self._remember(event, room_id)
            room.last_event = self._events.get(cast(str, event.get("event_id")), event)
            # A previous hidden-media marker must never mask a newer message.
            room.read_event_id = receipt
            if emit:
                message = self._message(event, room_id)
                if message.deleted:
                    continue
                self._publish_message(room_id, room, message)
        if emit:
            for event in timeline:
                if not isinstance(event, dict) or event.get("type") in MESSAGE_TYPES:
                    continue
                if ge := _matrix_group_event(event, self._sender_name(room, str(event.get("sender") or ""))):
                    msg_obj = self._message(event, room_id)
                    msg_obj.group_event = ge
                    if not msg_obj.text:
                        msg_obj.text = ge.get("value") or ge.get("target") or ge["type"]
                    self._publish_message(room_id, room, msg_obj)
        if emit or self._hub.archive.enabled:
            for event_id in edited:
                self._emit_edit(room_id, event_id)
            for event_id in poll_changed:
                if updated := self._polls.get((room_id, event_id)):
                    self._hub.emit_poll_update(self.key, room_id, event_id, updated)
        if emit:
            for event_id in changed:
                self._hub.emit_reactions(
                    self.key, room_id, event_id,
                    self._reaction_state(room_id, event_id) or ReactionState(),
                )

    def _apply_edits(self, room_id: str, events: list[Any]) -> set[str]:
        changed: set[str] = set()
        for event in events:
            if target := self._cache_edit(room_id, event):
                changed.add(target)
        for event in events:
            redacted, stamp = _edit_redaction(event)
            if isinstance(redacted, str) and (
                target := self._redact_edit(room_id, redacted, stamp)
            ):
                changed.add(target)
        self._apply_deletions(room_id, events)
        return changed

    def _apply_deletions(self, room_id: str, events: list[Any]) -> None:
        known = {
            event.get("event_id"): event for event in events
            if isinstance(event, dict) and event.get("event_id")
        }
        for event in events:
            target, _ = _edit_redaction(event)
            if (
                not isinstance(target, str) or not target
                or self._redacted_edits.get((room_id, target))
                or self._reaction_events.get(target) is not None
            ):
                continue
            original = known.get(target) or self._events.get(target)
            if original and (
                original.get("type") not in MESSAGE_TYPES or "state_key" in original
                or original.get("room_id", room_id) != room_id
            ):
                continue
            self._mark_deleted(room_id, target, original)

    def _mark_deleted(
        self, room_id: str, target: str, original: dict[str, Any] | None
    ) -> None:
        snapshot = self._message(original, room_id).to_dict() if original else None
        for key in [key for key in self._edits if key[:2] == (room_id, target)]:
            del self._edits[key]
        self._edit_restorations.pop((room_id, target), None)
        self._publish_change(
            room_id,
            partial(self._hub.emit_deleted, self.key, room_id, target, snapshot),
            deleted=target,
        )
        if original:
            self._remember(original, room_id)
            room = self._rooms.get(room_id)
            if room and (room.last_event or {}).get("event_id") == target:
                room.last_event = self._events.get(target)

    def _cache_edit(self, room_id: str, event: Any) -> str | None:
        target = _edit_target(event)
        if not isinstance(target, str):
            return None
        edit_id = event.get("event_id")
        sender = event.get("sender")
        if (
            not isinstance(edit_id, str) or not sender
            or event.get("room_id", room_id) != room_id
            or (room_id, edit_id) in self._redacted_edits
            or self._is_deleted(room_id, target)
        ):
            return None
        original = self._events.get(target)
        if original and original.get("sender") != sender:
            return None
        key = room_id, target, sender
        revisions = self._edits.setdefault(key, {})
        if edit_id in revisions:
            return None
        revisions[edit_id] = event
        if len(revisions) > EDIT_HISTORY_LIMIT:
            oldest = min(
                revisions, key=lambda candidate: _edit_order(revisions[candidate])
            )
            del revisions[oldest]
        self._edits.move_to_end(key)
        if len(self._edits) > EVENT_CACHE:
            self._edits.popitem(last=False)
        return target

    def _edit_key(self, room_id: str, edit_id: str) -> tuple[str, str, str] | None:
        return next(
            (key for key, revisions in self._edits.items()
             if key[0] == room_id and edit_id in revisions),
            None,
        )

    def _redact_edit(self, room_id: str, edit_id: str, stamp: int) -> str | None:
        redaction = room_id, edit_id
        key = self._edit_key(room_id, edit_id)
        self._redacted_edits[redaction] = key is not None or self._redacted_edits.get(
            redaction, False
        )
        self._redacted_edits.move_to_end(redaction)
        if len(self._redacted_edits) > EVENT_CACHE:
            self._redacted_edits.popitem(last=False)
        if key is None:
            return None
        revisions = self._edits[key]
        removed = revisions.pop(edit_id)
        target = room_id, key[1]
        self._edit_restorations[target] = max(
            self._edit_restorations.get(target, 0), stamp, _edit_order(removed)[0] + 1,
        )
        self._edit_restorations.move_to_end(target)
        if len(self._edit_restorations) > EVENT_CACHE:
            self._edit_restorations.popitem(last=False)
        return key[1]

    def _replacement(
        self, event: dict[str, Any], room_id: str
    ) -> dict[str, Any] | None:
        if (
            event.get("type") != "m.room.message" or "state_key" in event
            or _is_edit_or_redacted(event) or event.get("room_id", room_id) != room_id
        ):
            return None
        target = event.get("event_id")
        sender = event.get("sender")
        if not target or not sender:
            return None
        revisions = self._edits.get((room_id, target, sender), {})
        cached = max(revisions.values(), key=_edit_order, default=None)
        relations = (event.get("unsigned") or {}).get("m.relations") or {}
        bundled = relations.get("m.replace")
        if (
            isinstance(bundled, dict)
            and _edit_target(bundled) == target
            and bundled.get("sender") == sender
            and bundled.get("room_id", room_id) == room_id
            and (room_id, bundled.get("event_id")) not in self._redacted_edits
            and (cached is None or _edit_order(bundled) > _edit_order(cached))
        ):
            return bundled
        return cached

    def _emit_edit(self, room_id: str, target: str) -> None:
        original = self._events.get(target)
        if (
            original is None or original.get("room_id") != room_id
            or _is_edit_or_redacted(original)
        ):
            return
        self._remember(original, room_id)
        message = self._message(original, room_id)
        if message.edited_at is not None or message.edit_updated_at is not None:
            self._publish_change(
                room_id,
                partial(
                    self._hub.emit_edit, self.key, room_id, target, message.text,
                    message.edited_at, edit_updated_at=message.edit_updated_at,
                    edit_allowed=message.edit_allowed, message=message.to_dict(),
                ),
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
                if not (
                    isinstance(event_id, str) and event_id
                    and isinstance(sender, str) and sender
                    and isinstance(target, str) and target
                    and isinstance(emoji, str) and emoji
                ):
                    continue
                if len(emoji) > 128 or event_id in self._reaction_events:
                    continue
                self._reaction_events[event_id] = (room_id, target, sender, emoji)
                changed.add(target)
            if len(self._reaction_events) > EVENT_CACHE:
                self._reaction_events.popitem(last=False)
        return changed

    def _remember_poll(self, room_id: str, event_id: str, poll: dict[str, Any]) -> None:
        key = (room_id, event_id)
        self._polls[key] = poll
        self._polls.move_to_end(key)
        if len(self._polls) > EVENT_CACHE:
            self._polls.popitem(last=False)

    def _recompute_poll(self, room_id: str, event_id: str) -> dict[str, Any] | None:
        key = (room_id, event_id)
        base = self._polls.get(key)
        if base is None:
            return None
        votes_by_sender = self._poll_votes.get(key, {})
        max_sel = len(base.get("options") or []) if base.get("multiple_answers") else 1
        counts: dict[str, int] = {}
        own_answers: set[str] = set()
        for sender, (_, answers) in votes_by_sender.items():
            chosen = answers[:max_sel]
            for ans_id in chosen:
                counts[ans_id] = counts.get(ans_id, 0) + 1
            if sender == self.user_id:
                own_answers = set(chosen)
        new_opts: list[dict[str, Any]] = []
        for opt in base.get("options") or []:
            oid = str(opt.get("id", ""))
            new_opts.append(
                {
                    "id": oid,
                    "text": str(opt.get("text") or ""),
                    "votes": counts.get(oid, 0),
                    "voted": oid in own_answers,
                }
            )
        updated = poll_dict(
            poll_id=base.get("id") or event_id,
            question=str(base.get("question") or ""),
            options=new_opts,
            multiple_answers=bool(base.get("multiple_answers")),
            closed=key in self._poll_closed or bool(base.get("closed")),
            total_votes=sum(o["votes"] for o in new_opts),
        )
        self._remember_poll(room_id, event_id, updated)
        return updated

    def _apply_polls(self, room_id: str, events: list[Any]) -> set[str]:
        changed: set[str] = set()
        for event in events:
            if not isinstance(event, dict):
                continue
            kind = event.get("type")
            content = event.get("content") or {}
            if not isinstance(content, dict):
                continue
            if kind in ("m.poll.response", "org.matrix.msc3381.poll.response"):
                rel = content.get("m.relates_to") or {}
                target = rel.get("event_id") if isinstance(rel, dict) and rel.get("rel_type") == "m.reference" else None
                sender = str(event.get("sender") or "")
                if not isinstance(target, str) or not target or not sender:
                    continue
                resp_obj = content.get("m.poll.response") or content.get("org.matrix.msc3381.poll.response") or {}
                answers = [str(a) for a in (resp_obj.get("answers") or [])] if isinstance(resp_obj, dict) else []
                stamp = int(event.get("origin_server_ts") or 0)
                by_sender = self._poll_votes.setdefault((room_id, target), {})
                prev = by_sender.get(sender)
                if prev is None or stamp >= prev[0]:
                    by_sender[sender] = (stamp, answers)
                    changed.add(target)
            elif kind in ("m.poll.end", "org.matrix.msc3381.poll.end"):
                rel = content.get("m.relates_to") or {}
                target = rel.get("event_id") if isinstance(rel, dict) and rel.get("rel_type") == "m.reference" else None
                if isinstance(target, str) and target:
                    self._poll_closed.add((room_id, target))
                    changed.add(target)
        for target in list(changed):
            if self._recompute_poll(room_id, target) is None:
                changed.discard(target)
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
                self._hub.emit_typing(self.key, room_id, actors, timeout=30, replace=True)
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
                    {"type": "read", "module": self.key, "chat_id": room_id, "ids": ids, "outbox": True}
                )

    def _remember(
        self, event: dict[str, Any], room_id: str, *, index_bundle: bool = True
    ) -> None:
        event_id = event.get("event_id")
        if not event_id:
            return
        if self._is_deleted(room_id, event_id):
            event = {
                key: event[key]
                for key in ("event_id", "sender", "type", "origin_server_ts")
                if key in event
            }
        self._events[str(event_id)] = {**event, "room_id": room_id}
        if index_bundle:
            relations = (event.get("unsigned") or {}).get("m.relations") or {}
            bundled = relations.get("m.replace")
            if _edit_target(bundled) == event_id:
                self._cache_edit(room_id, bundled)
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

    def _is_own_sender(self, sender: object) -> bool:
        """Map outgoing messages without rewriting the identity used for edits."""
        return sender == self.user_id

    def _chat_dict(self, room_id: str, room: _Room) -> dict[str, Any]:
        last = room.last_event
        name = self._room_name(room_id, room)
        if room.encrypted:
            name = f"🔒 {name}"
        presence = room.presence[1].to_dict() if room.presence else None
        return {
            "module": self.key,
            "id": room_id,
            "upload_max_bytes": self._upload_limit,
            "name": name,
            "invite": room.invite,
            "unread": 1 if room.invite else room.unread,
            "last_text": home_text(self.hass, "matrix_invite") if room.invite else self._preview(last),
            "last_out": bool(last and self._is_own_sender(last.get("sender"))),
            "last_ts": _iso(last.get("origin_server_ts")) if last else None,
            "last_message_id": last.get("event_id") if last else None,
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
        original_content = event.get("content") or {}
        replacement = self._replacement(event, room_id)
        content = (
            replacement["content"]["m.new_content"] if replacement else original_content
        )
        sender = str(event.get("sender") or "")
        stamp = int(event.get("origin_server_ts") or 0)
        out = self._is_own_sender(sender)
        effective = {**event, "content": content}
        kind = _media_kind(effective)
        info = content.get("info")
        mime = str(info.get("mimetype") or "") if isinstance(info, dict) else ""
        location = None
        if event.get("type") == "m.room.encrypted":
            text = home_text(self.hass, "matrix_encrypted")
        elif content.get("msgtype") == "m.location":
            coords = geo_uri_coords(content.get("geo_uri"))
            body = str(content.get("body") or "")
            if coords:
                location = location_dict(
                    coords[0],
                    coords[1],
                    name=None if body.startswith("geo:") else body,
                )
            text = "" if body.startswith("geo:") else body
        elif kind:
            text = _caption(content)
        else:
            text = _strip_reply_fallback(str(content.get("body") or ""))
            if content.get("msgtype") == "m.emote":
                text = f"* {self._sender_name(room, sender)} {text}"
        reply_id = self._reply_ref(original_content)
        reply: dict[str, Any] | None = None
        if reply_id:
            quoted = self._events.get(reply_id)
            if quoted and quoted.get("room_id") != room_id:
                quoted = None
            deleted = self._is_deleted(room_id, reply_id)
            reply = {
                "id": reply_id,
                "text": self._preview(quoted) if quoted and not deleted else "",
                "sender": (
                    self._sender_name(room, str(quoted.get("sender") or "")) if quoted else ""
                ),
            }
            if deleted:
                reply["deleted"] = True
        event_id = str(event.get("event_id") or "")
        edit_stamp = _edit_order(replacement)[0] if replacement else 0
        restoration = self._edit_restorations.get((room_id, event_id))
        raw_mentions = content.get("m.mentions")
        mentions: list[dict[str, Any]] | None = None
        if isinstance(raw_mentions, dict) and isinstance(
            user_ids := raw_mentions.get("user_ids"), list
        ):
            parsed_mentions = [
                mention_entry(
                    uid,
                    self._sender_name(room, str(uid)),
                    me=(str(uid) == self.user_id),
                )
                for uid in user_ids
                if isinstance(uid, str) and uid
            ]
            if parsed_mentions:
                mentions = parsed_mentions
        poll: dict[str, Any] | None = None
        if event.get("type") in ("m.poll.start", "org.matrix.msc3381.poll.start"):
            poll_obj = content.get("m.poll") or content.get("org.matrix.msc3381.poll.start") or {}
            q_raw = poll_obj.get("question") or {}
            q_text = str(q_raw.get("m.text") or q_raw.get("org.matrix.msc1767.text") or q_raw.get("body") or "")
            ans_list = []
            for idx, ans in enumerate(poll_obj.get("answers") or []):
                if not isinstance(ans, dict):
                    continue
                ans_text = str(ans.get("m.text") or ans.get("org.matrix.msc1767.text") or "")
                ans_list.append({"id": str(ans.get("id") or idx), "text": ans_text, "votes": 0, "voted": False})
            max_sel = int(poll_obj.get("max_selections") or 1)
            poll = poll_dict(
                poll_id=event_id,
                question=q_text,
                options=ans_list,
                multiple_answers=max_sel != 1,
                closed=(room_id, event_id) in self._poll_closed,
            )
            self._remember_poll(room_id, event_id, poll)
            if (room_id, event_id) in self._poll_votes or (room_id, event_id) in self._poll_closed:
                poll = self._recompute_poll(room_id, event_id) or poll
            if not text:
                text = q_text
        group_event = _matrix_group_event(
            event, self._sender_name(room, sender)
        )
        if group_event and not text:
            text = group_event.get("value") or group_event.get("target") or group_event["type"]
        return MessengerMessage(
            module=self.key,
            chat_id=room_id,
            id=event_id,
            text=text,
            ts=_iso(stamp),
            out=out,
            sender="" if out else self._sender_name(room, sender),
            media=single_message_media(kind, _file_info(effective, kind)),
            edited_at=_iso(edit_stamp) if replacement else None,
            edit_updated_at=_iso(max(restoration, edit_stamp)) if restoration else None,
            delete_allowed=self._can_delete(event, room),
            deleted=self._is_deleted(room_id, event_id) or None,
            edit_allowed=bool(
                out and self.user_id and room
                and room.encrypted is False and not room.invite
                and event.get("type") == "m.room.message"
                and not _is_edit_or_redacted(event)
                and content.get("msgtype") == "m.text"
            ),
            read=bool(out and room and stamp <= room.read_ts),
            sort=stamp,
            cursor=cursor,
            anchor=f"ev:{event_id}",
            reply=reply,
            location=location,
            mentions=mentions,
            mentioned_me=(
                any(m.get("me") for m in mentions) if mentions else None
            ),
            reaction_state=self._reaction_state(room_id, event_id),
            poll=poll,
            kind=animation_kind(kind, mime),
            reaction_allowed=(
                False
                if (room and room.encrypted is not False)
                or event.get("type") == "m.room.encrypted"
                else None
            ),
            group_event=group_event,
        )

    # ------------------------------------------------------------ interface

    def _require_connected(self) -> None:
        if self.status != STATUS_CONNECTED:
            raise MessengerError(f"{self.name} is not connected")

    @staticmethod
    def _r(room_id: str) -> str:
        return quote(room_id, safe="")

    async def _refresh_upload_limit(self) -> None:
        """Cache Matrix media config per account, including legacy homeservers."""
        async with self._limit_lock:
            if self._stopping or time.monotonic() < self._limit_expires:
                return
            for path in ("/_matrix/client/v1/media/config", "/_matrix/media/v3/config"):
                try:
                    config = await self._client.request("GET", path, timeout=3)
                except (MessengerError, ValueError):
                    continue
                size = config.get("m.upload.size") if isinstance(config, dict) else None
                if type(size) is int and size > 0:
                    self._upload_limit = min(size, MESSENGER_UPLOAD_MAX_BYTES)
                    self._limit_expires = time.monotonic() + 3600
                    return
            # Keep the last known bound on transient failures.
            _LOGGER.debug("Matrix upload limit unavailable, retrying in five minutes")
            self._limit_expires = time.monotonic() + 300

    async def async_list_chats(self, limit: int) -> list[dict[str, Any]]:
        """Return the rooms, invites first, then by last message."""
        self._require_connected()
        await self._refresh_upload_limit()
        chats = [self._chat_dict(room_id, room) for room_id, room in self._rooms.items()]
        chats.sort(key=lambda c: (c["invite"], c["last_ts"] or ""), reverse=True)
        return chats[:limit]

    @property
    def reply_scope(self) -> str:
        """Keep approvals on the homeserver where they were granted."""
        return self._hub.chat_reference(self.key, self._client.homeserver)

    def can_auto_reply(self, room_id: str, kind: str) -> bool:
        """Never auto-join or treat an expanded direct room as a private chat."""
        room = self._rooms.get(room_id)
        return (
            room is not None
            and self.can_send_automation(room_id)
            and self._kind(room) == kind
            and (kind == "group" or room.joined == 2)
        )

    def can_send_automation(self, room_id: str) -> bool:
        """Allow only joined rooms known to be unencrypted."""
        room = self._rooms.get(room_id)
        return room is not None and not room.invite and room.encrypted is False

    async def _ensure_joined(self, room_id: str) -> None:
        room = self._rooms.get(room_id)
        if room is None or not room.invite:
            return
        # Mark pending before awaiting the join so a concurrent sync wins.
        if not room.encrypted:
            room.encrypted = None
        await self._client.request(
            "POST", f"/_matrix/client/v3/join/{self._r(room_id)}", json_body={}
        )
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

        await asyncio.gather(*(self._fetch_event(room_id, e) for e in missing[:10]))

    async def _fetch_event(
        self, room_id: str, event_id: str, *, index_bundle: bool = True
    ) -> None:
        try:
            event = await self._client.request(
                "GET",
                f"/_matrix/client/v3/rooms/{self._r(room_id)}/event/"
                f"{self._r(event_id)}",
                timeout=10,
            )
        except (MessengerError, TimeoutError):
            return
        if (
            isinstance(event, dict) and event.get("event_id") == event_id
            and event.get("room_id", room_id) == room_id
        ):
            if _edit_redaction(event)[0]:
                for target in self._apply_edits(room_id, [event]):
                    self._emit_edit(room_id, target)
            self._remember(event, room_id, index_bundle=index_bundle)

    async def _fetch_edit_targets(self, sync: dict[str, Any]) -> None:
        missing: dict[tuple[str, str], None] = {}
        for room_id, room in ((sync.get("rooms") or {}).get("join") or {}).items():
            timeline = (room.get("timeline") or {}).get("events") or []
            existing = {
                event.get("event_id") for event in timeline if isinstance(event, dict)
            }
            for event in timeline:
                target = _edit_target(event)
                if target and target not in existing and target not in self._events:
                    missing[room_id, target] = None
                redacted, _ = _edit_redaction(event)
                if (
                    isinstance(redacted, str)
                    and (key := self._edit_key(room_id, redacted))
                    and key[1] not in existing
                ):
                    missing[room_id, key[1]] = None
        targets = list(missing)
        for offset in range(0, len(targets), 10):
            await asyncio.gather(*(
                self._fetch_event(*key, index_bundle=False)
                for key in targets[offset:offset + 10]
            ))

    def _usable(self, events: list[Any], room_id: str) -> list[dict[str, Any]]:
        return [
            e
            for e in events
            if isinstance(e, dict)
            and e.get("type") in MESSAGE_TYPES
            and "state_key" not in e
            and (
                not _is_edit_or_redacted(e)
                or (
                    self._is_deleted(room_id, e.get("event_id", ""))
                    and not self._redacted_edits.get(
                        (room_id, cast(str, e.get("event_id")))
                    )
                    and not _edit_target(e)
                )
            )
        ]

    def _check_history_access(self, chat_id: str, room: _Room | None) -> None:
        """Revalidate access after each network wait before using history."""
        self._require_connected()

    async def async_get_messages(
        self, chat_id: str, limit: int, before: int | str | None
    ) -> list[dict[str, Any]]:
        """Return messages oldest first; opening an invite accepts it."""
        self._require_connected()
        await self._ensure_joined(chat_id)
        room = self._rooms.get(chat_id)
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
            self._check_history_access(chat_id, room)
            self._apply_members(chat_id, data.get("state") or [])
            events = list(reversed(data.get("events_before") or [])) + [data.get("event")]
            related = [*events, *(data.get("events_after") or [])]
            self._apply_edits(chat_id, related)
            self._apply_reactions(chat_id, related)
            events = self._usable(events, chat_id)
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
                self._check_history_access(chat_id, room)
                self._apply_members(chat_id, data.get("state") or [])
                chunk = data.get("chunk") or []
                self._apply_edits(chat_id, chunk)
                self._apply_reactions(chat_id, chunk)
                events.extend(self._usable(chunk, chat_id))
                next_token = data.get("end")
                if len(events) >= limit or not next_token or next_token == token:
                    token = next_token
                    break
                token = next_token
            events.reverse()
        for event in events:
            self._remember(event, chat_id)
        await self._fetch_quotes(chat_id, events)
        self._check_history_access(chat_id, room)
        cursor = str(token) if token else None
        messages = [self._message(e, chat_id, cursor) for e in events]
        messages.sort(key=lambda m: m.sort)
        if messages and cursor is None:
            messages[0].cursor = messages[0].id  # "$…": nothing older
        return [message.to_dict() for message in messages]

    def _apply_members(self, room_id: str, events: list[Any]) -> None:
        self._apply_state(self._room(room_id, pending=True), events)

    async def _prepare_send(self, chat_id: str) -> None:
        """Resolve missing room state before sending or uploading content."""
        self._require_connected()
        await self._ensure_joined(chat_id)
        room = self._rooms.get(chat_id)
        if room is not None and room.encrypted is None:
            async with room.encryption_lock:
                if room.encrypted is None:
                    await self._resolve_encryption(chat_id, room)
        self._check_writable(chat_id)

    async def _resolve_encryption(self, chat_id: str, room: _Room) -> None:
        """Only a missing Matrix state event confirms an unencrypted room."""
        try:
            await self._client.request(
                "GET",
                f"/_matrix/client/v3/rooms/{self._r(chat_id)}/state/m.room.encryption",
            )
        except MessengerError as err:
            if (
                not isinstance(err, MatrixApiError)
                or err.status != 404
                or err.errcode != "M_NOT_FOUND"
            ):
                raise messenger_action_error("matrix_encryption_pending") from err
            # A concurrent sync may already have confirmed encryption.
            if room.encrypted is None:
                room.encrypted = False
        else:
            room.encrypted = True

    def _check_writable(self, chat_id: str) -> _Room:
        self._require_connected()
        room = self._rooms.get(chat_id)
        if room is None:
            raise MessengerError("Unknown room")
        if room.encrypted is None:
            raise messenger_action_error("matrix_encryption_pending")
        if room.encrypted:
            raise MessengerError(
                "This room is end-to-end encrypted; ChatAssistant cannot send there"
            )
        return room

    async def _send_event(
        self, chat_id: str, content: dict[str, Any], reply_to: str | None,
        *, event_type: str = "m.room.message",
    ) -> dict[str, Any]:
        if reply_to:
            content["m.relates_to"] = {"m.in_reply_to": {"event_id": reply_to}}
        event = await self._post_message_event(chat_id, content, event_type=event_type)
        self._remember(event, chat_id)
        return self._message(event, chat_id).to_dict()

    async def _post_message_event(
        self, chat_id: str, content: dict[str, Any], *,
        event_type: str = "m.room.message",
    ) -> dict[str, Any]:
        self._check_writable(chat_id)
        check_action_allowed()
        txn = uuid.uuid4().hex
        path = f"/_matrix/client/v3/rooms/{self._r(chat_id)}/send/{event_type}/{txn}"
        try:
            result = await self._client.request(
                "PUT", path, json_body=content, send=True
            )
        except MessengerSendUnconfirmedError:
            if ACTION_ALLOWED.get() is not None:
                raise
            # Same transaction ID: the homeserver keeps at most one event
            try:
                self._check_writable(chat_id)
                result = await self._client.request(
                    "PUT", path, json_body=content, send=True
                )
            except MessengerError as err:
                raise MessengerSendUnconfirmedError(str(err)) from err
        if not isinstance(result, dict):
            raise MessengerSendUnconfirmedError("Matrix confirmed no event")
        return {
            "type": event_type,
            "event_id": str(result.get("event_id") or ""),
            "sender": self.user_id,
            "origin_server_ts": int(time.time() * 1000),
            "content": content,
        }

    async def async_send_text(
        self,
        chat_id: str,
        text: str,
        reply_to: str | None = None,
        mentions: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Send a text message."""
        await self._prepare_send(chat_id)
        content: dict[str, Any] = {"msgtype": "m.text", "body": text}
        if mentions:
            user_ids = [
                str(m["id"]) for m in mentions if isinstance(m, dict) and m.get("id")
            ]
            if user_ids:
                content["m.mentions"] = {"user_ids": list(dict.fromkeys(user_ids))}
        return await self._send_event(chat_id, content, reply_to)

    async def async_list_participants(self, chat_id: str) -> list[dict[str, Any]]:
        """Return known room members for @mention selection."""
        room = self._rooms.get(chat_id)
        if room is None:
            return []
        return [
            {"id": uid, "name": name or _localpart(uid)}
            for uid, name in room.members.items()
            if uid != self.user_id
        ]

    async def async_send_location(
        self,
        chat_id: str,
        lat: float,
        lon: float,
        name: str | None = None,
        address: str | None = None,
        reply_to: str | None = None,
    ) -> dict[str, Any]:
        """Send an m.location message."""
        await self._prepare_send(chat_id)
        label = name or address or f"{lat:.5f}, {lon:.5f}"
        content = {
            "msgtype": "m.location",
            "body": label,
            "geo_uri": f"geo:{lat},{lon}",
        }
        return await self._send_event(chat_id, content, reply_to)

    async def async_edit_message(
        self, chat_id: str, message_id: str, text: str
    ) -> None:
        """Publish an m.replace event for an outgoing unencrypted text message."""
        self._require_connected()
        self._check_writable(chat_id)
        if not message_id.startswith("$"):
            raise MessageEditNotAllowed
        original = await self._client.request(
            "GET",
            f"/_matrix/client/v3/rooms/{self._r(chat_id)}/event/{self._r(message_id)}",
        )
        if (
            not isinstance(original, dict) or original.get("event_id") != message_id
            or original.get("room_id", chat_id) != chat_id
            or not self._message(original, chat_id).edit_allowed
        ):
            raise MessageEditNotAllowed
        self._remember(original, chat_id)
        event = await self._post_message_event(chat_id, {
            "msgtype": "m.text", "body": f"* {text}",
            "m.new_content": {"msgtype": "m.text", "body": text},
            "m.relates_to": {"rel_type": "m.replace", "event_id": message_id},
        })
        if self._apply_edits(chat_id, [event]):
            self._emit_edit(chat_id, message_id)

    async def async_get_forward_source(
        self, chat_id: str, message_id: str
    ) -> MessengerMessage:
        """Load a readable message and account for any bundled replacement."""
        self._require_connected()
        if not message_id.startswith("$") or self._check_writable(chat_id).invite:
            raise MessageForwardNotAllowed
        original = await self._client.request(
            "GET",
            f"/_matrix/client/v3/rooms/{self._r(chat_id)}/event/{self._r(message_id)}",
        )
        if (
            not isinstance(original, dict) or original.get("event_id") != message_id
            or original.get("room_id", chat_id) != chat_id
            or original.get("type") not in ("m.room.message", "m.sticker")
            or _is_edit_or_redacted(original)
        ):
            raise MessageForwardNotAllowed
        self._remember(original, chat_id)
        return self._message(original, chat_id)

    def _can_delete(self, event: dict[str, Any], room: _Room | None) -> bool:
        if (
            not self.user_id or event.get("sender") != self.user_id or room is None
            or room.invite or event.get("type") not in MESSAGE_TYPES
            or "state_key" in event or _is_edit_or_redacted(event)
        ):
            return False
        return self._can_redact_own(room)

    def can_redact_own(self, chat_id: str) -> bool:
        """Check room permissions before sending a text that needs redaction."""
        room = self._rooms.get(chat_id)
        return bool(
            self.user_id and room and not room.invite and self._can_redact_own(room)
        )

    def _can_redact_own(self, room: _Room) -> bool:
        levels = room.power_levels
        users = levels.get("users") or {}
        events = levels.get("events") or {}
        allowed: bool = users.get(
            self.user_id, levels.get("users_default", 0)
        ) >= events.get("m.room.redaction", levels.get("events_default", 0))
        return allowed

    async def async_delete_message(self, chat_id: str, message_id: str) -> None:
        """Redact one message sent by the connected Matrix user."""
        self._require_connected()
        if not message_id.startswith("$") or self._hub.is_deleted(
            self.key, chat_id, message_id
        ):
            raise MessageDeleteNotAllowed
        base = f"/_matrix/client/v3/rooms/{self._r(chat_id)}"
        target = self._r(message_id)
        original = await self._client.request("GET", f"{base}/event/{target}")
        if (
            not isinstance(original, dict) or original.get("event_id") != message_id
            or original.get("room_id", chat_id) != chat_id
            or not self._can_delete(original, self._rooms.get(chat_id))
        ):
            raise MessageDeleteNotAllowed
        await self._client.request(
            "PUT", f"{base}/redact/{target}/{uuid.uuid4().hex}", json_body={}
        )
        self._mark_deleted(chat_id, message_id, original)

    async def async_send_typing(self, chat_id: str) -> None:
        """Renew typing in an already joined Matrix room."""
        self._require_connected()
        room = self._rooms.get(chat_id)
        if room is None or room.invite or room.encrypted is not False:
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
            self.key, chat_id, message_id,
            self._reaction_state(chat_id, message_id) or ReactionState(),
        )

    async def async_send_contact(
        self, chat_id: str, contact: ContactCard, reply_to: str | None = None
    ) -> dict[str, Any]:
        """Send the contact as an m.file attachment."""
        return await self._async_send_contact_file(chat_id, contact, reply_to)

    async def async_send_sticker(
        self, chat_id: str, media: OutgoingMedia, reply_to: str | None = None
    ) -> dict[str, Any]:
        """Upload a WebP image and publish it as an m.sticker event."""
        if media.mime != "image/webp":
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
        """Upload a file to the media repository and post it."""
        if media.view_once:
            raise messenger_action_error("messenger_view_once_unsupported")
        await self._prepare_send(chat_id)
        await self._refresh_upload_limit()
        if len(media.data) > self._upload_limit:
            raise messenger_action_error("messenger_upload_too_large")
        if media.kind == "voice":
            converted = await async_convert_voice(self.hass, media, "ogg")
            media = (
                converted
                if converted and len(converted.data) <= self._upload_limit
                else replace(media, kind="audio")
            )
        self._check_writable(chat_id)
        check_action_allowed()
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
        if media.kind == "sticker":
            del content["msgtype"]
            return await self._send_event(
                chat_id, content, reply_to, event_type="m.sticker"
            )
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
            raw = [r.get("result") for r in results if isinstance(r, dict)]
            self._apply_deletions(chat_id, raw)
            events = self._usable(raw, chat_id)
            original_ids = {event["event_id"] for event in events}
            edited_ids = {target for event in raw if (target := _edit_target(event))}
            missing = edited_ids - original_ids - self._events.keys()
            await asyncio.gather(*(self._fetch_event(chat_id, e) for e in missing))
            self._apply_edits(chat_id, raw)
            events += [
                event for event_id in edited_ids - original_ids
                if (event := self._events.get(event_id))
                and event.get("room_id") == chat_id
            ]
        except MatrixApiError as err:
            _LOGGER.debug("Matrix server search failed, scanning instead: %s", err)
            events = await self._scan(chat_id, query, limit)
        for event in events:
            self._remember(event, chat_id)
        hits = {}
        for event in events:
            message = self._message(event, chat_id)
            revised = message.edited_at or message.edit_updated_at or (
                message.reply and message.reply.get("deleted")
            )
            if not message.deleted and (
                not revised or text_matches(message.text, query)
            ):
                hits[message.id] = message
        # A recently edited message can be visible before the search index catches up.
        for room, target, _ in self._edits:
            event = self._events.get(target)
            if room != chat_id or target in hits or event is None:
                continue
            message = self._message(event, chat_id)
            if (message.edited_at or message.edit_updated_at) and text_matches(
                message.text, query
            ):
                hits[target] = message
        ordered = sorted(hits.values(), key=lambda message: message.sort, reverse=True)
        return [message.to_dict() for message in ordered[:limit]]

    async def _scan(self, chat_id: str, query: str, limit: int) -> list[dict[str, Any]]:
        base = f"/_matrix/client/v3/rooms/{self._r(chat_id)}/messages"
        token: str | None = None
        found: list[dict[str, Any]] = []
        scanned = 0
        while scanned < SEARCH_SCAN and len(found) < limit:
            params: dict[str, Any] = {
                "dir": "b", "limit": 100, "filter": TIMELINE_FILTER,
            }
            if token:
                params["from"] = token
            data = await self._client.request("GET", base, params=params, timeout=60)
            chunk = data.get("chunk") or []
            self._apply_edits(chat_id, chunk)
            scanned += len(chunk)
            found += [
                e
                for e in self._usable(chunk, chat_id)
                if text_matches(self._message(e, chat_id).text, query)
            ]
            token = data.get("end")
            if not token or not chunk:
                break
        return found

    async def async_mark_read(self, chat_id: str) -> None:
        """Set the read marker to the newest message (also read on other devices)."""
        self._require_connected()
        room = self._rooms.get(chat_id)
        if room is None or room.invite:
            return
        event_id = room.read_event_id or (room.last_event or {}).get("event_id")
        if not event_id:
            return
        await self._client.request(
            "POST",
            f"/_matrix/client/v3/rooms/{self._r(chat_id)}/read_markers",
            json_body={"m.fully_read": event_id, "m.read": event_id},
        )
        # A newer sync may have arrived while the receipt was in flight.
        if event_id == (room.read_event_id or (room.last_event or {}).get("event_id")):
            room.unread = 0

    async def async_get_media(self, chat_id: str, message_id: str) -> tuple[bytes, str]:
        """Download the attachment of a message (authenticated media)."""
        self._require_connected()
        if self._hub.is_deleted(self.key, chat_id, message_id):
            raise MessengerError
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
        if event.get("room_id", chat_id) != chat_id or _is_edit_or_redacted(event):
            self._apply_deletions(chat_id, [event])
            raise MessengerError
        content = (event or {}).get("content") or {}
        data, content_type = await self._download_media(content.get("url"))
        info = content.get("info")
        if not isinstance(info, dict):
            info = {}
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
        await self._refresh_upload_limit()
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
        room = self._room(room_id, pending=True)
        room.direct = True
        room.heroes = [user_id]
        room.joined = 1
        await self._add_direct(user_id, room_id)
        return self._chat_dict(room_id, room)

    async def async_chat_info(self, chat_id: str) -> dict[str, Any]:
        """Return room metadata and known members from Matrix."""
        self._require_connected()
        room = self._rooms.get(chat_id)
        if room is None:
            raise MessengerError("Unknown Matrix room")
        chat_dict = self._chat_dict(chat_id, room)
        levels = room.power_levels if isinstance(room.power_levels, dict) else {}
        users_levels = levels.get("users")
        if not isinstance(users_levels, dict):
            users_levels = {}
        default_level = int(levels.get("users_default", 0) or 0)
        own_level = int(users_levels.get(self.user_id, default_level) or 0)
        is_admin = own_level >= 50
        info: dict[str, Any] = {
            "name": str(chat_dict.get("name") or chat_id),
            "kind": "direct" if room.direct else "group",
            "muted": False,
            "pinned": False,
            "is_admin": is_admin,
            "can_manage": not room.direct and room.encrypted is False and is_admin,
            "members": [
                {
                    "id": uid,
                    "name": uname or _localpart(uid),
                    **(
                        {"admin": True}
                        if int(users_levels.get(uid, default_level) or 0) >= 50
                        else {}
                    ),
                    **(
                        {"tag": "Admin"}
                        if int(users_levels.get(uid, default_level) or 0) >= 100
                        else (
                            {"tag": "Moderator"}
                            if int(users_levels.get(uid, default_level) or 0) >= 50
                            else {}
                        )
                    ),
                }
                for uid, uname in room.members.items()
            ],
        }
        topic = getattr(room, "topic", None)
        if isinstance(topic, str) and topic.strip():
            info["description"] = topic.strip()
        return info

    def _require_unencrypted_room(self, chat_id: str) -> _Room:
        self._require_connected()
        room = self._rooms.get(chat_id)
        if room is None:
            raise MessengerError("Unknown Matrix room")
        if room.encrypted is not False or room.direct:
            raise GroupManagementUnsupportedError(
                "Group management requires an unencrypted Matrix group room"
            )
        return room

    async def async_group_update(
        self,
        chat_id: str,
        *,
        name: str | None = None,
        description: str | None = None,
        avatar: bytes | None = None,
    ) -> dict[str, Any]:
        """Update unencrypted Matrix room name, topic, or avatar."""
        room = self._require_unencrypted_room(chat_id)
        room_q = quote(chat_id, safe="")
        updated: dict[str, Any] = {}
        if name is not None:
            await self._client.request(
                "PUT",
                f"/_matrix/client/v3/rooms/{room_q}/state/m.room.name",
                json_body={"name": name},
            )
            room.name = name
            updated["name"] = name
        if description is not None:
            await self._client.request(
                "PUT",
                f"/_matrix/client/v3/rooms/{room_q}/state/m.room.topic",
                json_body={"topic": description},
            )
            room.topic = description
            updated["description"] = description
        if avatar is not None:
            upload = await self._client.request(
                "POST",
                "/_matrix/media/v3/upload",
                data=avatar,
                content_type="image/jpeg",
            )
            mxc_url = str((upload or {}).get("content_uri") or "")
            if mxc_url:
                await self._client.request(
                    "PUT",
                    f"/_matrix/client/v3/rooms/{room_q}/state/m.room.avatar",
                    json_body={"url": mxc_url},
                )
                room.avatar = mxc_url
                updated["avatar"] = True
        return updated

    async def async_group_members(
        self, chat_id: str, action: str, member_ids: list[str]
    ) -> dict[str, Any]:
        """Invite or kick members in an unencrypted Matrix room."""
        self._require_unencrypted_room(chat_id)
        room_q = quote(chat_id, safe="")
        endpoint = "invite" if action == "add" else "kick"
        for uid in member_ids:
            await self._client.request(
                "POST",
                f"/_matrix/client/v3/rooms/{room_q}/{endpoint}",
                json_body={"user_id": uid},
            )
        return {"action": action, "member_ids": member_ids}

    async def async_group_admin(
        self, chat_id: str, member_id: str, admin: bool
    ) -> dict[str, Any]:
        """Set or clear Matrix moderator power level (50) for a room member."""
        room = self._require_unencrypted_room(chat_id)
        room_q = quote(chat_id, safe="")
        levels = await self._client.request(
            "GET", f"/_matrix/client/v3/rooms/{room_q}/state/m.room.power_levels"
        )
        payload = dict(levels) if isinstance(levels, dict) else {}
        users = dict(payload.get("users") or {})
        users[member_id] = 50 if admin else 0
        payload["users"] = users
        await self._client.request(
            "PUT",
            f"/_matrix/client/v3/rooms/{room_q}/state/m.room.power_levels",
            json_body=payload,
        )
        room.power_levels = payload
        return {"member_id": member_id, "admin": admin}

    async def async_group_leave(self, chat_id: str) -> None:
        """Leave an unencrypted Matrix room."""
        self._require_unencrypted_room(chat_id)
        room_q = quote(chat_id, safe="")
        await self._client.request(
            "POST", f"/_matrix/client/v3/rooms/{room_q}/leave", json_body={}
        )

    async def async_group_create(
        self,
        name: str,
        member_ids: list[str],
        *,
        description: str | None = None,
    ) -> dict[str, Any]:
        """Create a new Matrix group room."""
        self._require_connected()
        body: dict[str, Any] = {
            "name": name,
            "invite": member_ids,
            "preset": "private_chat",
        }
        if description:
            body["topic"] = description
        res = await self._client.request(
            "POST", "/_matrix/client/v3/createRoom", json_body=body
        )
        room_id = str((res or {}).get("room_id") or "")
        if room_id:
            room = self._room(room_id, pending=True)
            room.name = name
            room.topic = description or ""
            room.direct = False
            room.joined = 1
        out: dict[str, Any] = {"chat_id": room_id, "name": name}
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
        """Create an MSC3381 m.poll.start event in an unencrypted Matrix room."""
        self._require_connected()
        room = self._rooms.get(chat_id)
        if room is None:
            raise MessengerError("Unknown Matrix room")
        if room.encrypted is not False:
            raise PollUnsupportedError("Polls require an unencrypted Matrix room")
        room_q = quote(chat_id, safe="")
        txn = uuid.uuid4().hex
        answers = [{"id": str(i), "m.text": opt} for i, opt in enumerate(options)]
        res = await self._client.request(
            "PUT",
            f"/_matrix/client/v3/rooms/{room_q}/send/m.poll.start/{txn}",
            json_body={
                "m.poll": {
                    "question": {"m.text": question},
                    "kind": "m.poll.disclosed",
                    "max_selections": len(options) if multiple_answers else 1,
                    "answers": answers,
                },
                "m.text": question,
            },
        )
        event_id = str((res or {}).get("event_id") or txn)
        poll = poll_dict(
            poll_id=event_id,
            question=question,
            options=[{"id": str(i), "text": opt, "votes": 0} for i, opt in enumerate(options)],
            multiple_answers=multiple_answers,
        )
        self._remember_poll(chat_id, event_id, poll)
        return MessengerMessage(
            module=self.key,
            chat_id=chat_id,
            id=event_id,
            text=question,
            ts=_iso(int(time.time() * 1000)),
            out=True,
            poll=poll,
        ).to_dict()

    async def async_vote_poll(
        self, chat_id: str, message_id: str, option_ids: list[str]
    ) -> dict[str, Any]:
        """Send an m.poll.response vote in an unencrypted Matrix room."""
        self._require_connected()
        room = self._rooms.get(chat_id)
        if room is None:
            raise MessengerError("Unknown Matrix room")
        if room.encrypted is not False:
            raise PollUnsupportedError("Polls require an unencrypted Matrix room")
        room_q = quote(chat_id, safe="")
        txn = uuid.uuid4().hex
        await self._client.request(
            "PUT",
            f"/_matrix/client/v3/rooms/{room_q}/send/m.poll.response/{txn}",
            json_body={
                "m.poll.response": {"answers": option_ids},
                "m.relates_to": {"rel_type": "m.reference", "event_id": message_id},
            },
        )
        return {"voted": True, "option_ids": option_ids}

    async def async_logout(self) -> None:
        """Log this device out on the server."""
        await async_remove_session(self.hass)
