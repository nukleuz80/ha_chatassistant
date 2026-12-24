"""ChatAssistant WebSocket handlers: QR door sign, for the household only."""

from __future__ import annotations

from dataclasses import asdict
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.components.websocket_api import decorators as ws_decorators
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv

from ..door_sign import MAX_NAME, MAX_SDP, DoorSign
from ..door_view import DOOR_URL
from ..error_text import async_error_text
from ..friends import clean_url, invite_qr
from .common import _get_manager, _require_station


def _sign(hass: HomeAssistant, sign: DoorSign) -> dict[str, Any]:
    data = asdict(sign)
    path = f"{DOOR_URL}/{data.pop('code')}"
    base = clean_url(_get_manager(hass).get_my_nabu_url())
    url = f"{base}{path}" if base else ""
    return {**data, "path": path, "url": url, "qr": invite_qr(url) if url else None}


@ws_decorators.websocket_command({vol.Required("type"): "chatassistant/door_sign/list"})
@ws_decorators.require_admin
@callback
def ws_door_sign_list(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Signs with the address for their QR code."""
    signs = _get_manager(hass).door_signs
    connection.send_result(
        msg["id"],
        {
            "signs": [_sign(hass, sign) for sign in signs.signs.values()],
            "relay_only": signs.relay_only,
        },
    )


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/door_sign/save",
        vol.Optional("sign_id"): cv.string,
        vol.Required("name"): vol.All(cv.string, vol.Length(min=1, max=MAX_NAME)),
        vol.Optional("stations", default=list): vol.All([cv.string], vol.Length(max=100)),
        vol.Optional("paused", default=False): bool,
        # The first sign opens a page to strangers and shows the HA address.
        vol.Optional("accept_public", default=False): bool,
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
async def ws_door_sign_save(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Create or change a sign."""
    signs = _get_manager(hass).door_signs
    sign_id = msg.get("sign_id")
    if sign_id is None and not msg["accept_public"]:
        connection.send_error(msg["id"], "not_accepted", "The public page was not accepted")
        return
    if sign_id is not None and sign_id not in signs.signs:
        connection.send_error(msg["id"], "not_found", "Unknown sign")
        return
    try:
        sign = await signs.async_save_sign(sign_id, msg["name"], msg["stations"], msg["paused"])
    except HomeAssistantError as err:
        connection.send_error(
            msg["id"], str(err.translation_key), await async_error_text(hass, err)
        )
        return
    connection.send_result(msg["id"], _sign(hass, sign))


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/door_sign/change",
        vol.Required("sign_id"): cv.string,
        vol.Required("action"): vol.In(["new_code", "delete"]),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
async def ws_door_sign_change(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Make printed signs useless: new code or no sign at all."""
    signs = _get_manager(hass).door_signs
    if msg["sign_id"] not in signs.signs:
        connection.send_error(msg["id"], "not_found", "Unknown sign")
        return
    if msg["action"] == "delete":
        await signs.async_delete_sign(msg["sign_id"])
        connection.send_result(msg["id"], {})
        return
    connection.send_result(msg["id"], _sign(hass, await signs.async_rotate(msg["sign_id"])))


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/door_sign/call",
        vol.Required("station_id"): cv.string,
        vol.Required("visit_id"): cv.string,
        vol.Required("action"): vol.In(["accept", "offer", "end"]),
        vol.Optional("sdp"): vol.All(cv.string, vol.Length(min=1, max=MAX_SDP)),
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_door_sign_call(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Take a ring, send the connection data or hang up."""
    signs = _get_manager(hass).door_signs
    station_id, visit_id = msg["station_id"], msg["visit_id"]
    result: dict[str, Any] | None = {}
    error = None
    if msg["action"] == "accept":
        result = signs.accept(station_id, visit_id)
        error = "gone" if result is None else None
    elif msg["action"] == "offer":
        error = signs.offer(station_id, visit_id, msg.get("sdp", ""))
    else:
        signs.decline(station_id, visit_id)
    if error:
        connection.send_error(msg["id"], error, "The visitor cannot be reached")
        return
    connection.send_result(msg["id"], result)


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/door_sign/messages",
        vol.Optional("delete"): vol.Any(True, cv.string),
    }
)
@ws_decorators.async_response
async def ws_door_sign_messages(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Messages belong to the household. Deleting is for administrators."""
    signs = _get_manager(hass).door_signs
    if delete := msg.get("delete"):
        if not connection.user.is_admin:
            connection.send_error(msg["id"], "unauthorized", "Unauthorized")
            return
        await signs.async_delete_messages(None if delete is True else delete)
    connection.send_result(
        msg["id"],
        {
            "messages": [
                {
                    "id": m.id, "sign_name": m.sign_name, "created": m.created,
                    "text": m.text, "voice": bool(m.voice),
                }
                for m in signs.messages
            ]
        },
    )


COMMANDS = (
    ws_door_sign_list,
    ws_door_sign_save,
    ws_door_sign_change,
    ws_door_sign_call,
    ws_door_sign_messages,
)
