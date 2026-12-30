"""Optional PlayStation chat. Protocol references (independent implementation):

https://github.com/achievements-app/psn-api/tree/main/src/authenticate
https://github.com/isFakeAccount/psnawp/tree/master/src/psnawp_api/models/group
"""

from __future__ import annotations

import asyncio
from collections import OrderedDict
from datetime import UTC, datetime
from hashlib import sha256
import logging
import re
from time import monotonic, time
from typing import TYPE_CHECKING, TypedDict
from urllib.parse import parse_qs

import aiohttp

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.storage import Store

from ..const import DOMAIN
from . import check_action_allowed
from .base import (
    STATUS_CONNECTED,
    STATUS_ERROR,
    STATUS_STARTING,
    STATUS_STOPPED,
    STATUS_UNAUTHORIZED,
    MessageMedia,
    MessengerCapability,
    MessengerError,
    MessengerMessage,
    MessengerModule,
    MessengerSendUnconfirmedError,
    OutgoingMedia,
)

if TYPE_CHECKING:
    from . import MessengerHub

_LOGGER = logging.getLogger(__name__)

KEY = "playstation"
_AUTH = "https://ca.account.sony.com/api/authz/v3/oauth"
_ACCOUNT = "https://dms.api.playstation.com/api/v1/devices/accounts/me"
_GROUPS = "https://m.np.playstation.com/api/gamingLoungeGroups/v1"
_REDIRECT = "com.scee.psxandroid.scecompcall://redirect"
_SCOPE = "psn:mobile.v2.core psn:clientapp"
_JWT_FORMAT = "jwt"
# Public OAuth client identifier and HTTP Basic value documented by psn-api.
_CLIENT_ID = "09515159-7237-4370-9b40-3806e67c0891"
_BASIC = (
    "Basic MDk1MTUxNTktNzIzNy00MzcwLTliNDAtMzgwNmU2N2MwODkxOnVjUGprYTV0bnRCMktxc1A="
)
# Direct chats look like "~<hex>.<hex>". Single dots are fine, ".." never is.
_SEGMENT = re.compile(r"(?=.{1,255}\Z)[A-Za-z0-9_~-]+(?:\.[A-Za-z0-9_~-]+)*")
_UID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_:#-]{0,199}")
_MAX_IMAGE = 1024 * 1024
_IDLE = 180
_ACTIVE = 20
type Row = dict[str, object]


class Session(TypedDict):
    """Only the account identifier and renewable credentials survive setup."""

    account: str
    access: str
    refresh: str
    expires: float


def _store(hass: HomeAssistant) -> Store[Session]:
    return Store(hass, 1, f"{DOMAIN}.playstation_session", private=True)


async def async_load_session(hass: HomeAssistant) -> Session | None:
    """Load a usable session without exposing its contents in options."""
    session = await _store(hass).async_load()
    if (
        isinstance(session, dict)
        and all(
            isinstance(session.get(k), str) and session.get(k)
            for k in ("account", "access", "refresh")
        )
        and isinstance(session.get("expires"), (int, float))
    ):
        return session
    return None


def _store_lock(hass: HomeAssistant) -> asyncio.Lock:
    """Serialize refresh writes with replacement and removal in the options flow."""
    lock: asyncio.Lock = hass.data.setdefault(f"{DOMAIN}.psn_lock", asyncio.Lock())
    return lock


async def async_remove_session(hass: HomeAssistant) -> None:
    """Forget local credentials."""
    async with _store_lock(hass):
        await _store(hass).async_remove()


class PlayStationError(HomeAssistantError, MessengerError):
    """A translated failure without gateway data, also caught by scheduled sends."""

    def __init__(self, key: str = "playstation_unavailable") -> None:
        super().__init__(translation_domain=DOMAIN, translation_key=key)


def _row(value: object) -> Row:
    return value if isinstance(value, dict) else {}


def _rows(value: object) -> list[Row]:
    if not isinstance(value, list):
        raise PlayStationError()
    return [_row(item) for item in value if isinstance(item, dict)]


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""


def _image_type(data: bytes) -> str:
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    raise PlayStationError("playstation_image")


class _Client:
    """One serialized request stream per account, including token rotation."""

    def __init__(self, hass: HomeAssistant, session: Session | None = None) -> None:
        self.hass = hass
        self.session = session
        self.lock = asyncio.Lock()
        self.retry_at = 0.0
        self.failures = 0
        self.refused = False
        # Shown in the card. Only a status code or error class, never a body.
        self.problem = ""

    def _backoff(self, retry: str = "") -> None:
        self.failures = min(self.failures + 1, 6)
        delay = 30 * 2 ** (self.failures - 1)
        if retry.isdecimal() and len(retry) <= 9:
            delay = max(delay, int(retry))
        self.retry_at = monotonic() + delay

    async def _request(
        self,
        url: str,
        headers: dict[str, str],
        *,
        params: dict[str, str] | None = None,
        form: dict[str, str] | None = None,
        message: Row | None = None,
        upload: bytes | None = None,
        download: bool = False,
    ) -> Row:
        # Keep Set-Cookie out of HA's shared cookie jar. HA owns the connector.
        http = async_create_clientsession(
            self.hass, auto_cleanup=False, cookie_jar=aiohttp.DummyCookieJar()
        )
        posting = form is not None or message is not None or upload is not None
        try:
            async with http.request(
                "POST" if posting else "GET",
                url,
                headers=headers,
                allow_redirects=False,
                timeout=aiohttp.ClientTimeout(total=15),
                params=params,
                data=form if form is not None else upload,
                json=message,
            ) as response:
                status = response.status
                self.problem = f"HTTP {status}"
                if status == 429 or status >= 500 or status == 408:
                    self._backoff(response.headers.get("Retry-After", ""))
                    if message is not None and status != 429:
                        raise MessengerSendUnconfirmedError()
                    raise PlayStationError()
                if (
                    status == 401
                    or (url.startswith(_AUTH) and status in (400, 403))
                    or (
                        status == 403
                        and url in (_ACCOUNT, f"{_GROUPS}/members/me/groups")
                    )
                ):
                    self.refused = True
                    raise PlayStationError("playstation_invalid_token")
                if url == f"{_AUTH}/authorize":
                    location = response.headers.get("Location", "")
                    target, _, query = location.partition("?")
                    code = parse_qs(query).get("code", [""])[0]
                    if status == 302 and target.rstrip("/") == _REDIRECT and code:
                        return {"code": code}
                    raise PlayStationError("playstation_invalid_token")
                if message is not None and 300 <= status < 400:
                    raise MessengerSendUnconfirmedError()
                if not 200 <= status < 300:
                    raise PlayStationError("playstation_denied")
                if download:
                    data = bytearray()
                    async for chunk in response.content.iter_chunked(65536):
                        data.extend(chunk)
                        if len(data) > _MAX_IMAGE:
                            raise PlayStationError("playstation_image")
                    return {"data": bytes(data)}
                raw: object = await response.json(content_type=None)
                if isinstance(raw, dict):
                    return raw
        except (aiohttp.ClientError, OSError, ValueError, TimeoutError) as err:
            self.problem = type(err).__name__
            # Leave the exception handler before raising. Even __context__ must
            # never contain request headers, redirect codes or response bodies.
            self._backoff()
        finally:
            http.detach()
        if message is not None:
            raise MessengerSendUnconfirmedError()
        raise PlayStationError()

    async def _tokens(self, grant: dict[str, str], account: str) -> Session:
        data = await self._request(
            f"{_AUTH}/token",
            {"Authorization": _BASIC},
            form={**grant, "scope": _SCOPE, "token_format": _JWT_FORMAT},
        )
        access = _text(data.get("access_token"))
        refresh = _text(data.get("refresh_token"))
        lifetime = data.get("expires_in")
        if not access or not refresh or not isinstance(lifetime, int) or lifetime <= 0:
            raise PlayStationError()
        return Session(
            account=account, access=access, refresh=refresh, expires=time() + lifetime
        )

    async def login(self, npsso: str) -> Session:
        """Exchange a single-use input without ever following a redirect."""
        if not re.fullmatch(r"[A-Za-z0-9_-]{64}", npsso):
            raise PlayStationError("playstation_invalid_token")
        result = await self._request(
            f"{_AUTH}/authorize",
            {"Cookie": f"npsso={npsso}"},
            params={
                "client_id": _CLIENT_ID,
                "access_type": "offline",
                "redirect_uri": _REDIRECT,
                "response_type": "code",
                "scope": _SCOPE,
            },
        )
        session = await self._tokens(
            {
                "grant_type": "authorization_code",
                "code": _text(result["code"]),
                "redirect_uri": _REDIRECT,
            },
            "",
        )
        profile = await self._request(
            _ACCOUNT, {"Authorization": f"Bearer {session['access']}"}
        )
        session["account"] = _text(profile.get("accountId"))
        if not session["account"]:
            raise PlayStationError()
        return session

    async def request(
        self,
        path: str,
        *,
        params: dict[str, str] | None = None,
        message: Row | None = None,
        upload: bytes | None = None,
        download: bool = False,
    ) -> Row:
        """Refresh before expiry, never replay a request."""
        async with self.lock:
            session = self.session
            if not session or self.refused:
                raise PlayStationError("playstation_invalid_token")
            if monotonic() < self.retry_at:
                raise PlayStationError()
            if session["expires"] <= time() + 60:
                fresh = await self._tokens(
                    {
                        "grant_type": "refresh_token",
                        "refresh_token": session["refresh"],
                    },
                    session["account"],
                )
                async with _store_lock(self.hass):
                    if await async_load_session(self.hass) != session:
                        raise PlayStationError()
                    await _store(self.hass).async_save(fresh)
                    self.session = session = fresh
            headers = {
                "Authorization": f"Bearer {session['access']}",
                # The chat gateway answers HTTP 400 without a language.
                "Accept-Language": "en-US",
            }
            if upload is not None:
                headers["Content-Type"] = _image_type(upload)
            check_action_allowed()
            result = await self._request(
                _GROUPS + path,
                headers,
                params=params,
                message=message,
                upload=upload,
                download=download,
            )
            self.failures = 0
            return result


async def async_login(
    hass: HomeAssistant, token: str, *, reauth: bool = False
) -> str | None:
    """Validate before replacing credentials. Return a form error key on failure."""
    if not token:
        return "playstation_missing_token"
    try:
        session = await _Client(hass).login(token)
    except PlayStationError as err:
        if err.translation_key == "playstation_invalid_token":
            return "playstation_invalid_token"
        return "playstation_cannot_connect"
    async with _store_lock(hass):
        if (
            reauth
            and (old := await async_load_session(hass))
            and old["account"] != session["account"]
        ):
            return "playstation_wrong_account"
        await _store(hass).async_save(session)
    return None


def _timestamp(value: object) -> int:
    stamp = str(value)
    return int(stamp) if stamp.isdecimal() and len(stamp) <= 14 else 0


def _iso(ms: int) -> str | None:
    return datetime.fromtimestamp(ms / 1000, UTC).isoformat() if ms else None


class PlayStationModule(MessengerModule):
    """Existing direct conversations and groups, with a cached chat index."""

    key = KEY
    name = "PlayStation"
    capabilities: frozenset[MessengerCapability] = frozenset({"media_send"})

    def __init__(
        self, hass: HomeAssistant, hub: MessengerHub, session: Session | None
    ) -> None:
        super().__init__()
        self.hass = hass
        self._hub = hub
        self._client = _Client(hass, session)
        self._account = session["account"] if session else ""
        self.account_ids = (self._account,)
        self._chats: dict[str, Row] = {}
        self._members: dict[str, list[Row]] = {}
        self._media: OrderedDict[tuple[str, str], str] = OrderedDict()
        self._read: dict[str, object] = {}
        self._task: asyncio.Task[None] | None = None
        # Sending moves the preview, but must not skip intervening incoming messages.
        self._seen: dict[str, tuple[object, str]] = {}
        self._sent: OrderedDict[tuple[str, object], None] = OrderedDict()
        self._next_active: dict[str, float] = {}
        self._polling = asyncio.Lock()
        self._skipped = 0

    def _status(self, status: str, error: str | None = None) -> None:
        if self.status != STATUS_STOPPED and (self.status, self.error) != (
            status,
            error,
        ):
            self.status, self.error = status, error
            self._hub.emit({"type": "status", **self.as_dict()})

    async def async_start(self) -> None:
        """Let the hub finish setup before any network I/O."""
        if self._task is not None:
            return
        self.status = STATUS_STARTING
        if not self._account:
            self._status(STATUS_UNAUTHORIZED, "session_expired")
            return
        self._task = self.hass.async_create_background_task(
            self._run(), name="chatassistant_playstation"
        )

    async def async_stop(self) -> None:
        """Stop background work and prevent queued requests after unload."""
        self.status = STATUS_STOPPED
        self._client.refused = True
        if self._task:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
            self._task = None

    async def _run(self) -> None:
        while self.status in (STATUS_STARTING, STATUS_CONNECTED, STATUS_ERROR):
            try:
                async with self._polling:
                    await self._refresh()
            except PlayStationError:
                if self._client.refused:
                    return
                problem = self._client.problem
                if (self.status, self.error) != (STATUS_ERROR, problem):
                    _LOGGER.warning("PlayStation chat list failed: %s", problem)
                self._status(STATUS_ERROR, problem)
            delay = _IDLE * 2 ** min(self._client.failures, 3)
            await asyncio.sleep(max(delay, self._client.retry_at - monotonic()))

    async def _api(
        self,
        path: str,
        *,
        params: dict[str, str] | None = None,
        message: Row | None = None,
        upload: bytes | None = None,
        download: bool = False,
    ) -> Row:
        try:
            return await self._client.request(
                path, params=params, message=message, upload=upload, download=download
            )
        except OSError:
            # A local Store write may fail while rotating the credentials.
            raise PlayStationError() from None
        except PlayStationError:
            if self._client.refused:
                self._status(STATUS_UNAUTHORIZED, "session_expired")
                if self._task and self._task is not asyncio.current_task():
                    self._task.cancel()
            raise

    def _chat(self, cid: str) -> Row:
        if self.status != STATUS_CONNECTED or cid not in self._chats:
            raise PlayStationError()
        return self._chats[cid]

    def _remember(self, cid: str, mid: str, resource: str) -> None:
        self._media[cid, mid] = resource
        self._media.move_to_end((cid, mid))
        if len(self._media) > 1024:
            self._media.popitem(last=False)

    def _message(self, cid: str, raw: Row) -> MessengerMessage:
        sender = _row(raw.get("sender"))
        stamp = _timestamp(raw.get("createdTimestamp"))
        uid = _text(raw.get("messageUid"))
        # A hash in PSN's UID would be a URL fragment in the HA media view.
        mid = uid.replace("#", ":")
        message = MessengerMessage(
            module=KEY,
            chat_id=cid,
            id=mid,
            cursor=uid,
            text=_text(raw.get("body")),
            sender=_text(sender.get("onlineId")),
            out=sender.get("accountId") == self._account,
            sort=stamp,
            ts=_iso(stamp),
            reaction_allowed=False,
        )
        if raw.get("messageType") == 3:
            detail = _row(_row(raw.get("messageDetail")).get("imageMessageDetail"))
            resource = _text(detail.get("resourceId"))
            if _SEGMENT.fullmatch(resource):
                self._remember(cid, mid, resource)
                message.media = [MessageMedia("photo")]
        if not message.media and not message.text:
            message.media = [MessageMedia("other")]
        return message

    @staticmethod
    def _preview(chat: Row, message: MessengerMessage) -> None:
        chat.update(
            last_message_id=message.id,
            last_ts=message.ts,
            last_text=message.text,
            last_out=message.out,
        )

    def _group(self, cid: str, raw: Row) -> Row:
        members: list[Row] = []
        peers = []
        peer_icon = ""
        for member in _rows(raw.get("members", [])):
            uid = _text(member.get("accountId"))
            name = _text(member.get("onlineId")) or uid
            members.append({"id": uid, "name": name, "me": uid == self._account})
            if uid != self._account:
                peers.append(name)
                peer_icon = _text(_row(member.get("avatar")).get("resourceId"))
        self._members[cid] = members
        direct = raw.get("groupType") == 0 and len(peers) == 1
        chat: Row = {
            "module": KEY,
            "id": cid,
            "kind": "user" if direct else "group",
            "name": _text(_row(raw.get("groupName")).get("value"))
            or ", ".join(peers)
            or cid,
            "muted": bool(_row(raw.get("notificationSetting")).get("isMute")),
            "pinned": bool(raw.get("isFavorite")),
            "unread": 0,
            "last_text": "",
            "last_ts": _iso(_timestamp(raw.get("modifiedTimestamp"))),
        }
        icon = _text(_row(raw.get("groupIcon")).get("resourceId"))
        if direct and not icon:
            icon = peer_icon
        if _SEGMENT.fullmatch(icon):
            avatar = "avatar-" + sha256(icon.encode()).hexdigest()[:24]
            self._remember(cid, avatar, icon)
            chat["avatar_id"] = avatar
        last = _row(_row(raw.get("mainThread")).get("latestMessage"))
        if _UID.fullmatch(_text(last.get("messageUid"))):
            message = self._message(cid, last)
            self._preview(chat, message)
            if not message.out and self._read.get(cid) != message.id:
                chat["unread"] = int(bool(raw.get("existsNewArrival")))
        return chat

    async def _refresh(self) -> None:
        """Only fetch a history page for chats whose latest UID changed."""
        result = await self._api(
            "/members/me/groups",
            params={
                "limit": "200",
                "offset": "0",
                "includeFields": "groupName,groupIcon,members,mainThread,"
                "modifiedTimestamp,isFavorite,existsNewArrival,notificationSetting",
            },
        )
        groups = _rows(result.get("groups"))
        chats: dict[str, Row] = {}
        skipped = 0
        for group in groups:
            cid = _text(group.get("groupId"))
            if not _SEGMENT.fullmatch(cid):
                skipped += 1
                continue
            chat = self._group(cid, group)
            old = self._chats.get(cid)
            latest = chat.get("last_message_id")
            if cid not in self._seen:
                self._seen[cid] = latest, str(chat.get("last_ts") or "")
                if self.status == STATUS_CONNECTED and latest:
                    last = _row(_row(group.get("mainThread")).get("latestMessage"))
                    self._emit(chat, self._message(cid, last))
            elif (
                latest
                and latest != self._seen[cid][0]
                and str(chat.get("last_ts") or "") >= self._seen[cid][1]
            ):
                await self._updates(cid, chat)
            if (
                old
                and old.get("last_ts")
                and str(old["last_ts"]) > str(chat.get("last_ts") or "")
            ):
                chat = old
            chats[cid] = chat
        if skipped != self._skipped:
            self._skipped = skipped
            if skipped:
                _LOGGER.warning("PlayStation chats with an unknown ID: %s", skipped)
        for cid in self._chats.keys() - chats.keys():
            self._seen.pop(cid, None)
            self._next_active.pop(cid, None)
            self._read.pop(cid, None)
        changed = chats.keys() != self._chats.keys()
        self._chats = chats
        self._members = {key: self._members[key] for key in chats}
        if changed and self.status == STATUS_CONNECTED:
            self._hub.emit({"type": "status", **self.as_dict()})
        self._status(STATUS_CONNECTED)

    def _emit(self, chat: Row, message: MessengerMessage) -> None:
        self._hub.emit(
            {
                "type": "message",
                "module": KEY,
                "chat": dict(chat),
                "message": message.to_dict(),
            }
        )

    async def _updates(self, cid: str, chat: Row) -> None:
        messages = await self._history(cid, 40, None)
        last_id, cutoff = self._seen[cid]
        start = next((i + 1 for i, msg in enumerate(messages) if msg.id == last_id), 0)
        for message in messages[start:]:
            if not start and (message.ts or "") <= cutoff:
                continue
            self._seen[cid] = message.id, message.ts or ""
            self._preview(chat, message)
            if (cid, message.id) in self._sent:
                del self._sent[cid, message.id]
                continue
            if not message.out:
                chat["unread"] = 1
            self._emit(chat, message)

    async def async_poll_open_chat(self, chat_id: str) -> None:
        """Only a visible card requests this. Coalesce multiple displays."""
        chat = self._chat(chat_id)
        if self._polling.locked() or monotonic() < self._next_active.get(chat_id, 0):
            return
        async with self._polling:
            self._next_active[chat_id] = monotonic() + _ACTIVE
            await self._updates(chat_id, chat)

    async def async_list_chats(self, limit: int) -> list[Row]:
        """Serve the cached list even when many cards request unread counts."""
        return [
            dict(chat)
            for chat in sorted(
                self._chats.values(),
                key=lambda c: str(c["last_ts"] or ""),
                reverse=True,
            )[:limit]
        ]

    async def async_chat_info(self, chat_id: str) -> Row:
        """Expose members, without providing group management."""
        chat = self._chat(chat_id)
        return {
            **chat,
            "kind": "direct" if chat["kind"] == "user" else "group",
            "members": self._members[chat_id],
        }

    async def async_mark_read(self, chat_id: str) -> None:
        """Local marker only. No PSN read receipts."""
        chat = self._chat(chat_id)
        chat["unread"] = 0
        self._read[chat_id] = chat.get("last_message_id")

    async def _history(
        self, cid: str, limit: int, before: int | str | None
    ) -> list[MessengerMessage]:
        params = {"limit": str(min(limit, 100))}
        if before is not None:
            params["before"] = str(before)
        result = await self._api(
            f"/members/me/groups/{cid}/threads/{cid}/messages", params=params
        )
        messages = [
            self._message(cid, item)
            for item in _rows(result.get("messages"))
            if _UID.fullmatch(_text(item.get("messageUid")))
            and item["messageUid"] != before
        ]
        messages.sort(key=lambda msg: msg.sort)
        if messages and (cursor := _text(result.get("previous"))):
            messages[0].cursor = cursor
        return messages

    async def async_get_messages(
        self, chat_id: str, limit: int, before: int | str | None
    ) -> list[Row]:
        """Return the thread in chronological order."""
        self._chat(chat_id)
        page = await self._history(chat_id, limit, before)
        return [message.to_dict() for message in page]

    async def _send(self, cid: str, body: Row) -> Row:
        chat = self._chat(cid)
        ack = await self._api(f"/groups/{cid}/threads/{cid}/messages", message=body)
        if not _UID.fullmatch(_text(ack.get("messageUid"))) or not _timestamp(
            ack.get("createdTimestamp")
        ):
            raise MessengerSendUnconfirmedError()
        message = self._message(
            cid, {**body, **ack, "sender": {"accountId": self._account}}
        )
        self._sent[cid, message.id] = None
        if len(self._sent) > 256:
            self._sent.popitem(last=False)
        self._preview(chat, message)
        return message.to_dict()

    async def async_send_text(
        self,
        chat_id: str,
        text: str,
        reply_to: str | None = None,
        mentions: list[Row] | None = None,
    ) -> Row:
        """Send a single plain message to an existing conversation."""
        return await self._send(chat_id, {"messageType": 1, "body": text})

    async def async_send_media(
        self,
        chat_id: str,
        media: OutgoingMedia,
        caption: str,
        reply_to: str | None = None,
    ) -> Row:
        """Upload one image, then publish its resource exactly once."""
        self._chat(chat_id)
        if (
            media.kind != "photo"
            or media.view_once
            or caption
            or len(media.data) > _MAX_IMAGE
            or _image_type(media.data) != media.mime
        ):
            raise PlayStationError("playstation_image")
        result = await self._api(f"/groups/{chat_id}/resources", upload=media.data)
        resource = _text(result.get("resourceId"))
        if not _SEGMENT.fullmatch(resource):
            raise PlayStationError()
        return await self._send(
            chat_id,
            {
                "messageType": 3,
                "messageDetail": {"imageMessageDetail": {"resourceId": resource}},
            },
        )

    async def async_get_media(self, chat_id: str, message_id: str) -> tuple[bytes, str]:
        """Resolve only previously observed resources on the fixed PSN host."""
        self._chat(chat_id)
        resource = self._media.get((chat_id, message_id))
        if not resource:
            raise PlayStationError()
        result = await self._api(
            f"/groups/{chat_id}/resources/{resource}", download=True
        )
        data = result.get("data")
        if not isinstance(data, bytes):
            raise PlayStationError("playstation_image")
        return data, _image_type(data)
