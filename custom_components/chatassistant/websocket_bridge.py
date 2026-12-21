"""WebSocket commands for the family group bridges (#439)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.components.websocket_api import decorators as ws_decorators
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError

from .messenger.bridge import FamilyBridge
from .runtime_data import get_runtime_data

_MEMBER = vol.Schema(
    {
        vol.Required("module"): str,
        vol.Required("chat_id"): str,
        vol.Optional("title", default=""): str,
        vol.Optional("enabled", default=True): bool,
        vol.Optional("reinvite"): bool,
    }
)


def _bridge(
    hass: HomeAssistant, connection: ActiveConnection, msg_id: int
) -> FamilyBridge | None:
    runtime = get_runtime_data(hass)
    if runtime is None or runtime.family_bridge is None:
        connection.send_error(msg_id, "not_loaded", "ChatAssistant is not loaded")
        return None
    return runtime.family_bridge


@ws_decorators.websocket_command({vol.Required("type"): "chatassistant/bridge/list"})
@ws_decorators.require_admin
@callback
def ws_list(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """List the family group bridges."""
    if (bridge := _bridge(hass, connection, msg["id"])) is not None:
        connection.send_result(msg["id"], bridge.as_list())


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/bridge/save",
        vol.Optional("bridge_id"): str,
        vol.Required("name"): vol.All(str, vol.Length(min=1, max=40)),
        vol.Required("members"): vol.All([_MEMBER], vol.Length(min=2, max=8)),
        vol.Optional("media", default=True): bool,
        vol.Optional("self_name", default=""): vol.All(str, vol.Length(max=40)),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
async def ws_save(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Create or update a bridge."""
    if (bridge := _bridge(hass, connection, msg["id"])) is None:
        return
    data = {k: msg[k] for k in ("name", "members", "media", "self_name")}
    if msg.get("bridge_id"):
        data["id"] = msg["bridge_id"]
    try:
        result = await bridge.async_set(
            data, connection.user.id if connection.user else None
        )
    except ValueError as err:
        connection.send_error(msg["id"], "invalid_format", str(err))
        return
    connection.send_result(msg["id"], result)


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/bridge/delete",
        vol.Required("bridge_id"): str,
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
async def ws_delete(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Remove a bridge."""
    if (bridge := _bridge(hass, connection, msg["id"])) is None:
        return
    if not await bridge.async_delete(msg["bridge_id"]):
        connection.send_error(msg["id"], "not_found", "bridge_not_found")
        return
    connection.send_result(msg["id"], {"deleted": True})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/bridge/send",
        vol.Required("bridge_id"): str,
        vol.Required("text"): vol.All(str, vol.Length(min=1, max=4000)),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
async def ws_send(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Send a message from the card to active chats of a bridge."""
    if (bridge := _bridge(hass, connection, msg["id"])) is None:
        return
    try:
        sent = await bridge.async_send(msg["bridge_id"], msg["text"])
    except HomeAssistantError as err:
        connection.send_error(msg["id"], "not_found", str(err))
        return
    connection.send_result(msg["id"], {"sent": sent})


@callback
def async_setup_bridge_websocket(hass: HomeAssistant) -> None:
    """Register the bridge commands."""
    for command in (ws_list, ws_save, ws_delete, ws_send):
        websocket_api.async_register_command(hass, command)
