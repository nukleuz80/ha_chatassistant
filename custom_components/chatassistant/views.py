"""HTTP Views for ChatAssistant remote signaling."""
from __future__ import annotations

import logging
import secrets
from typing import TYPE_CHECKING, Any

from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.core import HomeAssistant

from .const import HEADER_AUTH_KEY

if TYPE_CHECKING:
    from .session_manager import SessionManager

_LOGGER = logging.getLogger(__name__)


class ChatAssistantRemoteSignalView(HomeAssistantView):
    """View to handle incoming signaling from remote Home Assistant instances."""

    url = "/api/chatassistant/remote_signal"
    name = "api:chatassistant:remote_signal"
    requires_auth = False

    def __init__(self, hass: HomeAssistant, manager: SessionManager) -> None:
        """Initialize the view."""
        self.hass = hass
        self.manager = manager

    async def post(self, request: web.Request) -> web.Response:
        """Handle incoming remote signaling request."""
        configured_secret = self.manager.shared_secret
        if not configured_secret:
            _LOGGER.warning(
                "ChatAssistant remote signaling rejected: no shared secret configured"
            )
            return web.json_response(
                {
                    "error": "not_configured",
                    "message": "Remote pairing secret is not configured",
                },
                status=403,
            )

        auth_header = request.headers.get(HEADER_AUTH_KEY, "")
        try:
            data: dict[str, Any] = await request.json()
        except Exception:
            return web.json_response(
                {"error": "bad_request", "message": "Malformed JSON"},
                status=400,
            )

        provided_secret = auth_header or data.get("secret", "")
        if not secrets.compare_digest(provided_secret, configured_secret):
            _LOGGER.warning(
                "ChatAssistant remote signaling rejected: invalid shared secret"
            )
            return web.json_response(
                {"error": "unauthorized", "message": "Invalid authentication secret"},
                status=401,
            )

        try:
            result = await self.manager.async_handle_remote_signal(data)
            return web.json_response(result)
        except Exception as err:
            _LOGGER.exception("Error processing ChatAssistant remote signal: %s", err)
            return web.json_response(
                {"error": "internal_error", "message": str(err)},
                status=500,
            )
