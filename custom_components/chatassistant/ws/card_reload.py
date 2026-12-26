"""ChatAssistant WebSocket handlers: reload outdated cards from afar."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.components.websocket_api import decorators as ws_decorators
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.core import HomeAssistant, callback

from ..card_reload import REASONS, REPORTS
from .common import _get_manager, _require_station


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/card_reload",
        # Without: every station with an outdated card
        vol.Optional("station_ids"): vol.All([str], vol.Length(max=200), vol.Unique()),
    }
)
@ws_decorators.require_admin
@callback
def ws_card_reload(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Ask outdated stations to reload their page."""
    stations = _get_manager(hass).card_reload.request(msg.get("station_ids"))
    connection.send_result(msg["id"], {"stations": stations})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/card_reload/report",
        vol.Required("station_id"): str,
        vol.Required("state"): vol.In(REPORTS),
        vol.Optional("reason"): vol.In(REASONS),
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_card_reload_report(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """A card says that it waits, reloads now or has already tried."""
    _get_manager(hass).card_reload.report(
        msg["station_id"], msg["state"], msg.get("reason")
    )
    connection.send_result(msg["id"])


COMMANDS = (ws_card_reload, ws_card_reload_report)
