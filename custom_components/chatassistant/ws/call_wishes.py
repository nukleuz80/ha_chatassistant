"""ChatAssistant WebSocket handlers: waiting calls."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.components.websocket_api import decorators as ws_decorators
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.core import HomeAssistant

from ..call_wishes import ANSWERS, WishError
from ..const import MODE_AUDIO, MODE_VIDEO
from ..models import StationInfo
from ..session_manager import SessionManager
from .common import _get_manager, _require_station

_ID = vol.All(str, vol.Match(r"^[0-9a-f]{32}$"))


def _own(manager: SessionManager, msg: dict[str, Any]) -> StationInfo:
    """The station of this card; _require_station has checked the owner."""
    station = manager.get_station(msg["station_id"])
    if station is None:
        raise WishError("wish_not_possible")
    return station


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/call_wish/list",
        vol.Required("station_id"): str,
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_call_wish_list(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Send the open wishes of this station and a question waiting for it."""
    manager = _get_manager(hass)
    station = _own(manager, msg)
    connection.send_result(
        msg["id"],
        {
            "wishes": manager.call_wishes.listing(station),
            "question": manager.call_wishes.question(station),
        },
    )


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/call_wish/add",
        vol.Required("station_id"): str,
        vol.Required("target_id"): str,
        vol.Required("call_mode"): vol.In([MODE_VIDEO, MODE_AUDIO]),
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_call_wish_add(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Connect both stations as soon as they are free."""
    manager = _get_manager(hass)
    try:
        wish = manager.call_wishes.add(
            _own(manager, msg), msg["target_id"], msg["call_mode"]
        )
    except WishError as err:
        connection.send_error(msg["id"], err.code, "The wish was not taken")
        return
    connection.send_result(msg["id"], {"wish_id": wish.wish_id})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/call_wish/cancel",
        vol.Required("station_id"): str,
        vol.Required("wish_id"): _ID,
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_call_wish_cancel(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Withdraw an own wish."""
    manager = _get_manager(hass)
    cancelled = manager.call_wishes.cancel(_own(manager, msg), msg["wish_id"])
    connection.send_result(msg["id"], {"cancelled": cancelled})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/call_wish/answer",
        vol.Required("station_id"): str,
        vol.Required("wish_id"): _ID,
        vol.Required("answer"): vol.In(ANSWERS),
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_call_wish_answer(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Answer the question; "now" returns whom the card may call back."""
    manager = _get_manager(hass)
    try:
        wish = manager.call_wishes.answer(
            _own(manager, msg), msg["wish_id"], msg["answer"]
        )
    except WishError as err:
        connection.send_error(msg["id"], err.code, "The wish is not open")
        return
    connection.send_result(
        msg["id"],
        {"call": {"target_id": wish.caller_id, "call_mode": wish.mode}}
        if wish
        else {"call": None},
    )


COMMANDS = (
    ws_call_wish_list,
    ws_call_wish_add,
    ws_call_wish_cancel,
    ws_call_wish_answer,
)
