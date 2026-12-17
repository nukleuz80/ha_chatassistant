"""ChatAssistant WebSocket handlers: common."""
from __future__ import annotations

from collections.abc import Awaitable, Callable
import functools
import logging
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.core import HomeAssistant

from ..runtime_data import require_runtime_data
from ..session_manager import SessionManager
from ..stt_bridge import STTBridge

_LOGGER = logging.getLogger("custom_components.chatassistant.websocket")
_ROOM_CONSENT_ID = vol.All(str, vol.Match(r"^[0-9a-f]{32}$"))


_WsHandler = Callable[
    [HomeAssistant, ActiveConnection, dict[str, Any]], Awaitable[None]
]


def _get_manager(hass: HomeAssistant) -> SessionManager:
    """Retrieve the active SessionManager instance."""
    return require_runtime_data(hass).session_manager


def _get_stt_bridge(hass: HomeAssistant) -> STTBridge:
    """Retrieve the STTBridge instance."""
    return require_runtime_data(hass).stt_bridge


def _require_station(field: str) -> Callable[[_WsHandler], _WsHandler]:
    """Reject commands for a station that belongs to another connection.

    Station ids come from the client, so a command may only act for a
    station registered on the same websocket connection.
    """

    def decorator(func: _WsHandler) -> _WsHandler:
        @functools.wraps(func)
        async def wrapper(
            hass: HomeAssistant,
            connection: ActiveConnection,
            msg: dict[str, Any],
        ) -> None:
            station = _get_manager(hass).get_station(msg[field])
            if station is None or station.is_remote or station.connection is not connection:
                connection.send_error(
                    msg["id"], "not_owner", "Station is not registered on this connection"
                )
                return
            await func(hass, connection, msg)

        return wrapper

    return decorator
