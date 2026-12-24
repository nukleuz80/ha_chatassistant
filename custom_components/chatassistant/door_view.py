"""Public page of the QR door sign (no Home Assistant account).

Everything a stranger can do is in ``_ACTIONS``. A wrong code, a paused sign
and a switched-off feature all answer with the same empty 404.
"""

from __future__ import annotations

from html import escape
import json
from pathlib import Path
import re
import secrets
from typing import TYPE_CHECKING, Any

from aiohttp import web

from homeassistant.core import HomeAssistant
from homeassistant.helpers.http import HomeAssistantView

from .access import CAMERAS, get_access
from .door_sign import (
    MAX_SDP,
    MAX_TEXT,
    MAX_VOICE_BYTES,
    MEDIA,
    VOICE_MIME,
    DoorSign,
    DoorSigns,
    LimitReached,
    Visit,
)

if TYPE_CHECKING:
    from .session_manager import SessionManager

DOOR_URL = "/api/chatassistant/door"
PAGE = Path(__file__).parent / "door_page" / "index.html"
# Session descriptions are ASCII. Lone surrogates would break the websocket.
_SDP_RE = re.compile(r"v=0[\r\n\x20-\x7e]*")
_ACTIONS = ("ring", "poll", "answer", "leave", "text", "voice")
_HEADERS = {
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "X-Robots-Tag": "noindex, nofollow",
}


def _gone() -> web.Response:
    return web.Response(status=404, headers=_HEADERS)


def _json(data: dict[str, Any], status: int = 200) -> web.Response:
    return web.json_response(data, status=status, headers=_HEADERS)


class DoorPageView(HomeAssistantView):
    """The page behind the QR code."""

    url = DOOR_URL + "/{code}"
    name = "api:chatassistant:door"
    requires_auth = False

    def __init__(self, hass: HomeAssistant, manager: SessionManager) -> None:
        self._hass = hass
        self._signs = manager.door_signs
        self._page: str | None = None

    async def get(self, request: web.Request, code: str) -> web.Response:
        """Show the name on the sign and nothing else."""
        sign = self._signs.by_code(code)
        if sign is None:
            return _gone()
        if self._page is None:
            self._page = await self._hass.async_add_executor_job(PAGE.read_text, "utf-8")
        nonce = secrets.token_urlsafe(16)
        return web.Response(
            text=self._page.replace("{{nonce}}", nonce).replace("{{name}}", escape(sign.name)),
            content_type="text/html",
            headers={
                **_HEADERS,
                "Content-Security-Policy": (
                    f"default-src 'none'; script-src 'nonce-{nonce}'; "
                    f"style-src 'nonce-{nonce}'; connect-src 'self'; media-src blob:; "
                    "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
                ),
                "Permissions-Policy": "camera=(self), microphone=(self), geolocation=()",
            },
        )


class DoorActionView(HomeAssistantView):
    """The fixed list of things the page can ask for."""

    url = DOOR_URL + "/{code}/{action}"
    name = "api:chatassistant:door_action"
    requires_auth = False

    def __init__(self, manager: SessionManager) -> None:
        self._signs: DoorSigns = manager.door_signs

    async def post(self, request: web.Request, code: str, action: str) -> web.Response:
        """Check code, action, size and visit before anything else happens."""
        sign = self._signs.by_code(code)
        if sign is None or action not in _ACTIONS:
            return _gone()
        voice = action == "voice"
        limit = MAX_VOICE_BYTES if voice else 2 * MAX_SDP
        if request.content_length is None or request.content_length > limit:
            return _json({"error": "size"}, 413)
        # Other websites cannot send JSON or audio here without a preflight.
        if not voice and request.content_type != "application/json":
            return _json({"error": "format"}, 400)
        visit = None
        if action != "ring":
            visit = self._signs.by_token(sign, request.headers.get("X-Visit", ""))
            if visit is None:
                return _gone()
        body = await request.read()
        try:
            if visit is None:
                return self._ring(request, sign, self._object(body))
            if voice:
                return self._saved(
                    await self._signs.async_voice(
                        visit, body, request.headers.get("Content-Type", "")
                    )
                )
            return await self._act(action, visit, self._object(body))
        except LimitReached:
            return _json({"error": "limit"}, 429)
        except ValueError:
            return _json({"error": "format"}, 400)

    @staticmethod
    def _object(body: bytes) -> dict[str, Any]:
        try:
            data = json.loads(body)
        except RecursionError as err:
            raise ValueError from err
        if not isinstance(data, dict):
            raise ValueError  # noqa: TRY004 - bad input, not a bug
        return data

    @staticmethod
    def _saved(kept: bool) -> web.Response:
        return _json({}) if kept else _json({"error": "format"}, 400)

    def _ring(self, request: web.Request, sign: DoorSign, data: dict[str, Any]) -> web.Response:
        media = data.get("media")
        if media not in MEDIA:
            raise ValueError
        return _json({"visit": self._signs.ring(sign, media, request.remote).token})

    async def _act(self, action: str, visit: Visit, data: dict[str, Any]) -> web.Response:
        if action == "poll":
            return _json(self._signs.poll(visit))
        if action == "leave":
            self._signs.leave(visit)
            return _json({})
        value = data.get("sdp" if action == "answer" else "text")
        if not isinstance(value, str) or not value:
            raise ValueError
        if action == "answer":
            if len(value) > MAX_SDP or not _SDP_RE.fullmatch(value):
                raise ValueError
            return _json({}) if self._signs.answer(visit, value) else _json({"error": "state"}, 409)
        # Characters, not bytes: emoji and umlauts count once.
        if len(value) > MAX_TEXT:
            return _json({"error": "size"}, 413)
        return self._saved(await self._signs.async_text(visit, value))


class DoorVoiceView(HomeAssistantView):
    """Voice messages for the household (account or signed path)."""

    url = "/api/chatassistant/door_message/{message_id}"
    name = "api:chatassistant:door_message"
    requires_auth = True

    def __init__(self, hass: HomeAssistant, manager: SessionManager) -> None:
        self._hass = hass
        self._signs = manager.door_signs

    async def get(self, request: web.Request, message_id: str) -> web.StreamResponse:
        """Play a recording a visitor left."""
        user = request.get("hass_user")
        if user is None or not get_access(self._hass).allows(user.id, CAMERAS):
            return web.Response(status=403)
        path = self._signs.voice_path(message_id)
        if path is None or not await self._hass.async_add_executor_job(path.is_file):
            return web.Response(status=404)
        return web.FileResponse(
            path,
            headers={
                "Cache-Control": "private, no-store",
                "Content-Type": VOICE_MIME[path.suffix[1:]],
                "Content-Security-Policy": "default-src 'none'; sandbox",
                "X-Content-Type-Options": "nosniff",
            },
        )


