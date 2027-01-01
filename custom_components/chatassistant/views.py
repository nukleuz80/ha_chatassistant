"""HTTP views for ChatAssistant (remote signaling and visitor snapshots)."""
from __future__ import annotations

import asyncio
from collections import defaultdict, deque
import logging
from pathlib import Path
import re
import secrets
import time
from typing import TYPE_CHECKING, Any, cast
from urllib.parse import unquote

from aiohttp import BodyPartReader, ClientError, ClientWSTimeout, WSMsgType, web

from homeassistant.components.http.ban import process_wrong_login
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.http import HomeAssistantView

from .access import CALLS, CAMERAS, CHAT, HISTORY, PHONE, get_access
from .const import (
    HEADER_AUTH_KEY,
    MESSENGER_UPLOAD_MAX_BYTES,
    MESSENGER_UPLOAD_URL,
    PHONE_WS_PATH,
    SNAPSHOT_DIR,
    SNAPSHOT_FILENAME_RE,
)
from .privacy import redact_sensitive_text
from .remote_payload import sanitize_remote_payload
from .runtime_data import get_runtime_data

if TYPE_CHECKING:
    from .session_manager import SessionManager

_LOGGER = logging.getLogger(__name__)

_MIN_SECRET_LENGTH = 12
# Telegram: numeric ids; WhatsApp: 4912345@c.us / true_4912345@c.us_3EB0…;
# Matrix: !room:server.org / $event_id
_MEDIA_CHAT_RE = re.compile(r"^[A-Za-z0-9@._:!-]{1,255}$")
_MEDIA_ID_RE = re.compile(r"^[A-Za-z0-9@._:$-]{1,255}$")
# Content types the browser may render inline; everything else is a download
# so a received file can never run as a page on the Home Assistant origin
_INLINE_TYPES = re.compile(
    r"^(image/(jpeg|png|webp|gif)|audio/[a-z0-9.+-]+|video/[a-z0-9.+-]+)$"
)
_UPLOAD_MIME_RE = re.compile(r"^[a-z]+/[a-z0-9.+-]{1,100}$")
_MAX_CAPTION = 1024

_RATE_FAIL_WINDOW = 60.0
_RATE_FAIL_MAX = 30
_RATE_BURST_WINDOW = 10.0
_RATE_BURST_MAX = 120


def _may_use(hass: HomeAssistant, request: web.Request, *areas: str) -> bool:
    """Check the areas of the user, also behind a signed path."""
    user = request.get("hass_user")
    return user is None or get_access(hass).allows(user.id, *areas)


class _RemoteRateLimiter:
    """Sliding-window per-IP throttle for the unauthenticated remote endpoint."""

    def __init__(self) -> None:
        self._failures: dict[str, deque[float]] = defaultdict(deque)
        self._burst: dict[str, deque[float]] = defaultdict(deque)

    @staticmethod
    def _prune(bucket: deque[float], now: float, window: float) -> None:
        cutoff = now - window
        while bucket and bucket[0] < cutoff:
            bucket.popleft()

    def allow(self, ip: str, now: float | None = None) -> bool:
        """Return False when the IP exceeded failure or burst limits."""
        stamp = now if now is not None else time.monotonic()
        fails = self._failures.get(ip)
        if fails is not None:
            self._prune(fails, stamp, _RATE_FAIL_WINDOW)
            if len(fails) >= _RATE_FAIL_MAX:
                return False
            if not fails:
                self._failures.pop(ip, None)
        burst = self._burst[ip]
        self._prune(burst, stamp, _RATE_BURST_WINDOW)
        if len(burst) >= _RATE_BURST_MAX:
            return False
        burst.append(stamp)
        return True

    def record_failure(self, ip: str, now: float | None = None) -> None:
        """Count a failed auth/invite attempt against the IP."""
        stamp = now if now is not None else time.monotonic()
        fails = self._failures[ip]
        self._prune(fails, stamp, _RATE_FAIL_WINDOW)
        fails.append(stamp)
        if len(self._failures) > 2048:
            self._failures.clear()
        if len(self._burst) > 2048:
            self._burst.clear()


class ChatAssistantRemoteSignalView(HomeAssistantView):
    """Handle incoming signaling from a paired remote Home Assistant instance."""

    url = "/api/chatassistant/remote_signal"
    name = "api:chatassistant:remote_signal"
    requires_auth = False

    def __init__(self, hass: HomeAssistant, manager: SessionManager) -> None:
        """Initialize the view."""
        self.hass = hass
        self.manager = manager
        self._limiter = _RemoteRateLimiter()

    async def post(self, request: web.Request) -> web.Response:
        """Handle a signal from the configured partner or from a friend."""
        client_ip = request.remote or "unknown"
        if not self._limiter.allow(client_ip):
            _LOGGER.warning("ChatAssistant remote signal rate-limited")
            return web.json_response(
                {"error": "rate_limited", "message": "Too many requests"},
                status=429,
            )
        try:
            data = await request.json()
        except ValueError:
            return web.json_response(
                {"error": "bad_request", "message": "Malformed JSON"}, status=400
            )
        if not isinstance(data, dict):
            return web.json_response(
                {"error": "bad_request", "message": "Expected a JSON object"},
                status=400,
            )

        if data.get("action") == "friend_request":
            # Authenticated by the one-time invite token instead of a secret (v2.14.0)
            answer = self.manager.handle_friend_request(data)
            if answer is None:
                _LOGGER.warning("ChatAssistant friend request rejected: unknown or expired invite")
                self._limiter.record_failure(client_ip)
                await process_wrong_login(request)
                return web.json_response(
                    {"error": "unauthorized", "message": "Unauthorized"},
                    status=401,
                )
            return web.json_response(answer)

        provided = request.headers.get(HEADER_AUTH_KEY) or data.get("secret") or ""
        if not isinstance(provided, str):
            provided = ""
        friend = self.manager.friends.by_secret(provided) if provided else None

        if friend is None:
            configured_secret = self.manager.shared_secret
            if not self.manager.remote_enabled or not configured_secret:
                if not provided:
                    return web.json_response(
                        {"error": "unauthorized", "message": "Unauthorized"},
                        status=403,
                    )
                configured_secret = ""
            elif len(configured_secret) < _MIN_SECRET_LENGTH:
                _LOGGER.warning(
                    "ChatAssistant remote signaling rejected: the shared secret must be "
                    "at least %d characters long",
                    _MIN_SECRET_LENGTH,
                )
                return web.json_response(
                    {"error": "unauthorized", "message": "Unauthorized"},
                    status=403,
                )
            if not configured_secret or not secrets.compare_digest(
                provided.encode("utf-8"), configured_secret.encode("utf-8")
            ):
                _LOGGER.debug(
                    "ChatAssistant remote signaling rejected: invalid shared secret"
                )
                self._limiter.record_failure(client_ip)
                # Counts towards Home Assistant's IP ban (http: ip_ban_enabled)
                await process_wrong_login(request)
                return web.json_response(
                    {"error": "unauthorized", "message": "Unauthorized"},
                    status=401,
                )

        try:
            result = await self.manager.async_handle_remote_signal(
                sanitize_remote_payload(data), friend
            )
        except Exception:
            _LOGGER.exception("Error processing ChatAssistant remote signal")
            return web.json_response(
                {"error": "internal_error", "message": "Internal error"}, status=500
            )
        return web.json_response(result)


class ChatAssistantSnapshotView(HomeAssistantView):
    """Serve visitor snapshots to authenticated users (or signed paths)."""

    url = "/api/chatassistant/snapshot/{filename}"
    name = "api:chatassistant:snapshot"
    requires_auth = True

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the view."""
        self.hass = hass

    async def get(self, request: web.Request, filename: str) -> web.StreamResponse:
        """Return the snapshot file."""
        if not re.match(SNAPSHOT_FILENAME_RE, filename):
            return web.Response(status=404)
        restricted = filename.startswith(("door_", "cam_"))
        user = request.get("hass_user")
        if restricted and (user is None or not user.is_admin):
            return web.Response(status=403)
        if not _may_use(self.hass, request, CAMERAS, CALLS, HISTORY):
            return web.Response(status=403)
        path = Path(self.hass.config.path(*SNAPSHOT_DIR, filename))
        exists = await self.hass.async_add_executor_job(path.is_file)
        if not exists:
            return web.Response(status=404)
        query = getattr(request, "query", None)
        if restricted and query is not None and query.get("thumb") == "1":
            from .snapshots import make_preview_bytes

            preview = await self.hass.async_add_executor_job(
                make_preview_bytes, self.hass, filename
            )
            if preview is None:
                return web.Response(status=404)
            return web.Response(
                body=preview,
                headers={
                    "Cache-Control": "no-store",
                    "Content-Type": "image/jpeg",
                    "X-Content-Type-Options": "nosniff",
                },
            )
        return web.FileResponse(
            path,
            headers={
                "Cache-Control": "no-store" if restricted else "private, max-age=3600",
                "Content-Type": (
                    "image/png" if filename.endswith(".png") else "image/jpeg"
                ),
                "X-Content-Type-Options": "nosniff",
            },
        )


class ChatAssistantMessengerMediaView(HomeAssistantView):
    """Serve photos of messenger messages to admin users (or signed paths)."""

    url = "/api/chatassistant/messenger/media/{module}/{chat_id}/{message_id}"
    name = "api:chatassistant:messenger_media"
    requires_auth = True

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the view."""
        self.hass = hass

    async def get(
        self, request: web.Request, module: str, chat_id: str, message_id: str
    ) -> web.StreamResponse:
        """Download the photo from the messenger and return it."""
        user = request.get("hass_user")
        if user is None or not user.is_admin:
            return web.Response(status=403)
        if not _MEDIA_CHAT_RE.match(chat_id) or not _MEDIA_ID_RE.match(message_id):
            return web.Response(status=404)
        runtime_data = get_runtime_data(self.hass)
        if runtime_data is None or runtime_data.messenger_hub is None:
            return web.Response(status=503)
        hub = runtime_data.messenger_hub
        try:
            data, content_type = await hub.async_get_media(module, chat_id, message_id)
        except Exception as err:  # noqa: BLE001 - not found / not connected
            _LOGGER.debug("Messenger media not available (%s)", type(err).__name__)
            return web.Response(status=404, headers={"Cache-Control": "no-store"})
        content_type = (content_type or "").split(";")[0].strip().lower()
        headers = {
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; sandbox",
        }
        if not _INLINE_TYPES.match(content_type):
            content_type = "application/octet-stream"
            headers["Content-Disposition"] = "attachment"
        return web.Response(body=data, content_type=content_type, headers=headers)


class ChatAssistantMessengerUploadView(HomeAssistantView):
    """Send a photo, video, voice message or file from the card (admins only)."""

    url = MESSENGER_UPLOAD_URL
    name = "api:chatassistant:messenger_upload"
    requires_auth = True

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the view."""
        self.hass = hass

    async def post(
        self, request: web.Request, module: str, chat_id: str
    ) -> web.Response:
        """Read the multipart upload and hand it to the messenger module."""
        from .error_text import async_error_text
        from .messenger.base import (
            MessengerError,
            MessengerSendUnconfirmedError,
            OutgoingMedia,
            media_kind_for_mime,
            messenger_action_error,
        )

        data = b""
        mime = "application/octet-stream"

        def reject(message: str | None, *, status_code: int) -> web.Response:
            # Multipart parsing may fail before the file size is known.
            safe_mime = mime if _UPLOAD_MIME_RE.fullmatch(mime) else "unknown"
            _LOGGER.warning(
                "Messenger upload rejected: status=%d file_bytes=%s "
                "request_bytes=%s mime=%s",
                status_code,
                len(data) if data else "unknown",
                getattr(request, "content_length", None),
                safe_mime,
            )
            if message is None:
                return web.Response(status=status_code)
            return self.json_message(message, status_code=status_code)

        user = request.get("hass_user")
        if user is None or not user.is_admin:
            return reject(None, status_code=403)
        if not _MEDIA_CHAT_RE.match(chat_id):
            return reject(None, status_code=404)
        if not request.content_type.startswith("multipart/"):
            return reject("Expected multipart/form-data", status_code=400)
        runtime_data = get_runtime_data(self.hass)
        if runtime_data is None or runtime_data.messenger_hub is None:
            return reject("ChatAssistant is not loaded", status_code=503)
        hub = runtime_data.messenger_hub
        # Taken before the upload is read: an account swapped meanwhile
        # (Signal) must not send it, its old instance refuses instead
        try:
            target = hub.get(module)
        except MessengerError as err:
            return reject(redact_sensitive_text(str(err)), status_code=400)
        fields: dict[str, str] = {}
        filename = "file"
        try:
            reader = await request.multipart()
            while (raw_part := await reader.next()) is not None:
                part = cast(BodyPartReader, raw_part)
                if part.name == "file":
                    filename = re.sub(
                        r"[^\w.() -]", "_", unquote(part.filename or "file")
                    )[:100]
                    mime = (part.headers.get("Content-Type") or mime).split(";")[0].lower()
                    data = await part.read(decode=False)
                    if len(data) > MESSENGER_UPLOAD_MAX_BYTES:
                        return reject("File too large", status_code=413)
                elif part.name is not None and part.name in (
                    "caption",
                    "reply_to",
                    "voice",
                    "view_once",
                    "status",
                ):
                    fields[part.name] = (await part.text())[:_MAX_CAPTION]
        except web.HTTPRequestEntityTooLarge:
            return reject("File too large", status_code=413)
        except ValueError:
            return reject("Invalid upload", status_code=400)
        if not data:
            return reject("No file", status_code=400)
        if not _UPLOAD_MIME_RE.match(mime):
            mime = "application/octet-stream"
        kind = "voice" if fields.get("voice") == "1" else media_kind_for_mime(mime)
        view_once = fields.get("view_once", "").strip().lower() in ("1", "true", "yes")
        reply_to = fields.get("reply_to") or None
        if reply_to is not None and not _MEDIA_ID_RE.match(reply_to):
            return reject("Invalid reply", status_code=400)
        try:
            if fields.get("status") == "1":
                # A status goes to all contacts, never into the chat of the URL.
                if "status_photo" not in target.capabilities or mime not in (
                    "image/jpeg",
                    "image/png",
                ):
                    return reject(
                        await async_error_text(
                            self.hass,
                            messenger_action_error("messenger_status_photo_only"),
                        ),
                        status_code=400,
                    )
                await asyncio.wait_for(
                    target.async_send_status(
                        fields.get("caption", "").strip(),
                        OutgoingMedia(
                            data=data, filename=filename, mime=mime, kind="photo"
                        ),
                    ),
                    180,
                )
                return self.json({"message": None})
            if view_once:
                if "view_once" not in target.capabilities:
                    return reject(
                        await async_error_text(
                            self.hass,
                            messenger_action_error("messenger_view_once_unsupported"),
                        ),
                        status_code=400,
                    )
                if kind not in ("photo", "video", "voice", "audio"):
                    return reject(
                        await async_error_text(
                            self.hass,
                            messenger_action_error("messenger_view_once_media_only"),
                        ),
                        status_code=400,
                    )
            sent = await asyncio.wait_for(
                target.async_send_media(
                    chat_id,
                    OutgoingMedia(
                        data=data,
                        filename=filename,
                        mime=mime,
                        kind=kind,
                        view_once=view_once,
                    ),
                    fields.get("caption", "").strip(),
                    reply_to,
                ),
                180,
            )
        except HomeAssistantError as err:
            return reject(
                await async_error_text(self.hass, err), status_code=400
            )
        except MessengerSendUnconfirmedError as err:
            # Maybe sent after all: the text says so instead of the gateway's
            return reject(
                await async_error_text(
                    self.hass, messenger_action_error(err.translation_key)
                ),
                status_code=400,
            )
        except MessengerError as err:
            return reject(redact_sensitive_text(str(err)), status_code=400)
        except TimeoutError:
            return reject("Messenger did not answer", status_code=504)
        except Exception as err:  # noqa: BLE001 - library errors (flood wait, …)
            return reject(type(err).__name__, status_code=502)
        if sent.get("id") is not None:
            hub.emit({"type": "sent", "module": target.key, "message": sent})
            sent = hub.visible_message({
                "module": target.key, "chat_id": chat_id, **sent,
            })
        return self.json({"message": sent})


class ChatAssistantCallMediaUploadView(HomeAssistantView):
    """Take a video or voice message for an intercom chat."""

    url = "/api/chatassistant/call_media"
    name = "api:chatassistant:call_media_upload"
    requires_auth = True

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the view."""
        self.hass = hass

    async def post(self, request: web.Request) -> web.Response:
        """Store an upload for a call or an explicitly selected direct chat."""
        from .call_media import CALL_MEDIA_MAX_BYTES, normalize_mime, save_media

        user = request.get("hass_user")
        if user is None:
            return web.Response(status=403)
        if not request.content_type.startswith("multipart/"):
            return self.json_message("Expected multipart/form-data", status_code=400)
        fields: dict[str, str] = {}
        data = b""
        mime = ""
        try:
            reader = await request.multipart()
            while (raw_part := await reader.next()) is not None:
                part = cast(BodyPartReader, raw_part)
                if part.name == "file":
                    mime = part.headers.get("Content-Type") or ""
                    data = await part.read(decode=False)
                    if len(data) > CALL_MEDIA_MAX_BYTES:
                        return self.json_message("File too large", status_code=413)
                elif part.name is not None and part.name in (
                    "station_id",
                    "target_id",
                    "direct",
                    "encrypted",
                    "original_mime",
                    "voice",
                ):
                    fields[part.name] = (await part.text())[:100]
        except ValueError:
            return self.json_message("Invalid upload", status_code=400)
        runtime_data = get_runtime_data(self.hass)
        if runtime_data is None or runtime_data.session_manager is None:
            return self.json_message("ChatAssistant is not loaded", status_code=503)
        manager = runtime_data.session_manager
        station = manager.get_station(fields.get("station_id", ""))
        connection = station.connection if station else None
        if (
            station is None
            or station.is_remote
            or connection is None
            or getattr(connection, "user", None) is None
            or connection.user.id != user.id
        ):
            return web.Response(status=403)
        if not _may_use(
            self.hass, request, CHAT if fields.get("direct") == "1" else CALLS
        ):
            return web.Response(status=403)
        if fields.get("direct") == "1":
            if not manager.can_direct_chat(
                station.station_id, fields.get("target_id", "")
            ):
                return self.json_message("Chat target unavailable", status_code=409)
            if fields.get("encrypted") != "1":
                return self.json_message(
                    "End-to-end encryption required", status_code=400
                )
        elif not (station.current_peer_id or station.conference_id):
            return self.json_message("Not in a call", status_code=409)
        plain = normalize_mime(
            fields.get("original_mime", "")
            if fields.get("encrypted") == "1"
            else mime
        )
        if not data or plain is None:
            return self.json_message("Unsupported file", status_code=415)
        kind = "voice" if fields.get("voice") == "1" else plain.split("/")[0]
        try:
            media = await self.hass.async_add_executor_job(
                save_media, self.hass, data, plain, kind
            )
        except (OSError, ValueError) as err:
            _LOGGER.warning("Could not store call media: %s", err)
            return self.json_message("Could not store", status_code=500)
        return self.json(
            {"id": media.media_id, "kind": media.kind, "mime": media.mime, "size": media.size}
        )


class ChatAssistantCallMediaView(HomeAssistantView):
    """Serve a call chat video or voice message (unguessable id, v2.12.0)."""

    url = "/api/chatassistant/call_media/{media_id}"
    name = "api:chatassistant:call_media"
    requires_auth = True

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the view."""
        self.hass = hass

    async def get(self, request: web.Request, media_id: str) -> web.StreamResponse:
        """Return the file."""
        from .call_media import find_media

        if request.get("hass_user") is None or not _may_use(
            self.hass, request, CHAT, CALLS
        ):
            return web.Response(status=403)
        found = await self.hass.async_add_executor_job(find_media, self.hass, media_id)
        if found is None:
            return web.Response(status=404)
        path, media = found
        return web.FileResponse(
            path,
            headers={
                "Content-Type": media.mime,
                "Cache-Control": "private, max-age=86400",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "default-src 'none'; sandbox",
            },
        )


class ChatAssistantRingtoneUploadView(HomeAssistantView):
    """Upload an own ringtone (v2.34.0)."""

    url = "/api/chatassistant/ringtones"
    name = "api:chatassistant:ringtone_upload"
    requires_auth = True

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the view."""
        self.hass = hass

    async def post(self, request: web.Request) -> web.Response:
        """Store the file for every device of this Home Assistant."""
        from .ringtones import RINGTONE_MAX_BYTES, async_get_ringtones, mime_for_upload

        user = request.get("hass_user")
        if user is None:
            return web.Response(status=403)
        if not request.content_type.startswith("multipart/"):
            return self.json_message("Expected multipart/form-data", status_code=400)
        data = b""
        mime = ""
        filename = ""
        name = ""
        try:
            reader = await request.multipart()
            while (raw_part := await reader.next()) is not None:
                part = cast(BodyPartReader, raw_part)
                if part.name == "file":
                    mime = part.headers.get("Content-Type") or ""
                    filename = part.filename or ""
                    data = await part.read(decode=False)
                    if len(data) > RINGTONE_MAX_BYTES:
                        return self.json_message("File too large", status_code=413)
                elif part.name == "name":
                    name = (await part.text())[:100]
        except ValueError:
            return self.json_message("Invalid upload", status_code=400)
        plain = mime_for_upload(mime, filename)
        if not data or plain is None:
            return self.json_message("Unsupported file", status_code=415)
        store = await async_get_ringtones(self.hass)
        try:
            tone = await store.async_add(data, plain, name or filename, user.id)
        except ValueError as err:
            return self.json_message(str(err), status_code=409)
        except OSError as err:
            _LOGGER.warning("Could not store ringtone: %s", err)
            return self.json_message("Could not store", status_code=500)
        return self.json({"id": tone.tone_id, "name": tone.name, "size": tone.size})


class ChatAssistantRingtoneView(HomeAssistantView):
    """Serve an own ringtone (v2.34.0)."""

    url = "/api/chatassistant/ringtones/{tone_id}"
    name = "api:chatassistant:ringtone"
    requires_auth = True

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the view."""
        self.hass = hass

    async def get(self, request: web.Request, tone_id: str) -> web.StreamResponse:
        """Return the file."""
        from .ringtones import async_get_ringtones

        if request.get("hass_user") is None:
            return web.Response(status=403)
        found = (await async_get_ringtones(self.hass)).path(tone_id)
        if found is None:
            return web.Response(status=404)
        path, tone = found
        return web.FileResponse(
            path,
            headers={
                "Content-Type": tone.mime,
                "Cache-Control": "private, max-age=604800, immutable",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "default-src 'none'; sandbox",
            },
        )


class ChatAssistantPhoneSocketView(HomeAssistantView):
    """Tunnel the cards' SIP websocket to the Asterisk app (v2.32.0).

    The browser cannot reach ws://<app>:8188 from an HTTPS page or through
    Nabu Casa, so Home Assistant passes the frames through. The card opens
    a signed path (chatassistant/phone/config), as browsers cannot send an
    Authorization header on a websocket.
    """

    url = PHONE_WS_PATH
    name = "api:chatassistant:phone_ws"
    requires_auth = True

    def __init__(self, hass: HomeAssistant, manager: SessionManager) -> None:
        """Initialize the view."""
        self.hass = hass
        self._manager = manager

    async def get(self, request: web.Request) -> web.StreamResponse:
        """Upgrade and relay both directions until one side closes."""
        phone = self._manager.phone
        user = request.get("hass_user")
        if user is None or not _may_use(self.hass, request, PHONE):
            return web.Response(status=403)
        if not phone.enabled:
            return web.Response(status=404)
        with phone.track_tunnel():
            return await self._relay(request, user.id)

    async def _relay(self, request: web.Request, user_id: str) -> web.StreamResponse:
        """Keep both sockets within the lifetime of the tracked request."""
        phone = self._manager.phone
        session = async_get_clientsession(self.hass)
        try:
            upstream = await session.ws_connect(
                phone.ws_target,
                protocols=("sip",),
                timeout=ClientWSTimeout(ws_close=5),
                heartbeat=30,
            )
        except (ClientError, TimeoutError) as err:
            _LOGGER.debug("Telefon-App nicht erreichbar: %s", type(err).__name__)
            return web.Response(status=502)

        async def pump(src: Any, dst: Any) -> None:
            async for msg in src:
                if msg.type == WSMsgType.TEXT:
                    await dst.send_str(msg.data)
                elif msg.type == WSMsgType.BINARY:
                    await dst.send_bytes(msg.data)
                else:
                    break

        client = web.WebSocketResponse(
            protocols=("sip",), heartbeat=30, max_msg_size=256 * 1024
        )
        try:
            if not phone.enabled or not self._manager.access.allows(user_id, PHONE):
                return web.Response(status=403)
            await client.prepare(request)
            # Permissions may change during either handshake.
            if not phone.enabled or not self._manager.access.allows(user_id, PHONE):
                return client
            forget = self._manager.access.async_track_tunnel(user_id, client)
            tasks = [
                asyncio.create_task(pump(client, upstream)),
                asyncio.create_task(pump(upstream, client)),
            ]
            try:
                await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            finally:
                forget()
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
        finally:
            try:
                await upstream.close()
            finally:
                if client.prepared:
                    await client.close()
        return client
