"""ChatAssistant WebSocket handlers: the night shift of the baby monitor."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.components.websocket_api import decorators as ws_decorators
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import Unauthorized

from .common import _get_manager


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/night_shift",
        vol.Required("action"): vol.In(["status", "start", "end", "go"]),
    }
)
@ws_decorators.async_response
async def ws_night_shift(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Take or end the shift, confirm an alarm, or read who is on duty."""
    # Read before anybody may take or end a shift
    night = await _get_manager(hass).babyphones.night_shift()
    user = connection.user
    action = msg["action"]
    if action == "start":
        night.start(user.id)
    elif action == "end" and not night.end(user.id, user.is_admin):
        raise Unauthorized
    elif action == "go":
        night.acknowledge(user.id)
    connection.send_result(msg["id"], night.status(user.id))


COMMANDS = (ws_night_shift,)
