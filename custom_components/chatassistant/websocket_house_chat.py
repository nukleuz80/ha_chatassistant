"""WebSocket commands for the house as a chat partner (administrators only)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.components.websocket_api import decorators as ws_decorators
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError

from .access import async_register_command
from .house_agent import agents
from .house_chat import HouseChat
from .house_devices import area_name, control_block, readable
from .runtime_data import get_runtime_data


def _house(
    hass: HomeAssistant, connection: ActiveConnection, msg_id: int
) -> HouseChat | None:
    runtime = get_runtime_data(hass)
    if runtime is None or runtime.house_chat is None:
        connection.send_error(msg_id, "not_loaded", "ChatAssistant is not loaded")
        return None
    return runtime.house_chat


@ws_decorators.websocket_command({vol.Required("type"): "chatassistant/house_chat/get"})
@ws_decorators.require_admin
@callback
def ws_get(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Return the setting and everything that can be chosen."""
    if (house := _house(hass, connection, msg["id"])) is None:
        return
    devices = [
        {
            "entity_id": state.entity_id,
            "name": state.name,
            "area": area_name(hass, state.entity_id),
            "blocked": control_block(hass, state.entity_id),
        }
        for state in hass.states.async_all()
        if readable(hass, state.entity_id)
    ]
    devices.sort(key=lambda d: (d["area"] is None, d["area"] or "", str(d["name"])))
    connection.send_result(
        msg["id"],
        {"setting": house.describe(), "devices": devices, "agents": agents(hass)},
    )


@ws_decorators.websocket_command(
    {vol.Required("type"): "chatassistant/house_chat/set", vol.Required("setting"): dict}
)
@ws_decorators.require_admin
@callback
def ws_set(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Store the setting."""
    if (house := _house(hass, connection, msg["id"])) is None:
        return
    try:
        house.set(msg["setting"])
    except vol.Invalid as err:
        connection.send_error(msg["id"], "invalid_format", str(err))
        return
    except HomeAssistantError as err:
        connection.send_error(msg["id"], err.translation_key or "not_allowed", str(err))
        return
    connection.send_result(msg["id"], {"setting": house.describe()})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/house_chat/people",
        vol.Required("module"): vol.All(str, vol.Length(min=1, max=256)),
        vol.Required("chat_id"): vol.All(str, vol.Length(min=1, max=256)),
        vol.Optional("name", default=""): vol.All(str, vol.Length(max=200)),
        vol.Optional("direct", default=False): bool,
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
async def ws_people(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """List the people of a chat with their messenger ids."""
    if (house := _house(hass, connection, msg["id"])) is None:
        return
    people = await house.async_people(
        msg["module"], msg["chat_id"], msg["name"], direct=msg["direct"]
    )
    connection.send_result(msg["id"], {"people": people})


@callback
def async_setup_house_chat_websocket(hass: HomeAssistant) -> None:
    """Register the commands."""
    for command in (ws_get, ws_set, ws_people):
        async_register_command(hass, command)
