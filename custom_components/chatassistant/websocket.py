"""WebSocket API for ChatAssistant."""
from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv

from .const import DOMAIN, MODE_AUDIO, MODE_VIDEO
from .session_manager import SessionManager
from .stt_bridge import STTBridge

_LOGGER = logging.getLogger(__name__)


def _get_manager(hass: HomeAssistant) -> SessionManager:
    """Retrieve the active SessionManager instance."""
    return hass.data[DOMAIN]["session_manager"]


def _get_stt_bridge(hass: HomeAssistant) -> STTBridge:
    """Retrieve the STTBridge instance."""
    return hass.data[DOMAIN]["stt_bridge"]


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/set_dnd",
        vol.Required("station_id"): cv.string,
        vol.Required("dnd"): cv.boolean,
    }
)
@websocket_api.async_response
async def ws_set_dnd(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Set Do-Not-Disturb status for a station."""
    manager: SessionManager = hass.data[DOMAIN]["session_manager"]
    success = manager.set_station_dnd(msg["station_id"], msg["dnd"])
    connection.send_result(msg["id"], {"success": success, "dnd": msg["dnd"]})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/register",
        vol.Required("station_id"): str,
        vol.Required("name"): str,
    }
)
@websocket_api.async_response
async def ws_register_station(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Register a client station with ChatAssistant."""
    manager = _get_manager(hass)
    station_id = msg["station_id"]
    name = msg["name"]

    station = manager.register_station(station_id, name, connection)

    @callback
    def on_disconnect() -> None:
        manager.unregister_station(station_id)

    connection.on_close(on_disconnect)
    connection.send_result(
        msg["id"],
        {
            "success": True,
            "station_id": station_id,
            "stations": manager.list_stations(),
            "my_nabu_url": manager.get_my_nabu_url(),
            "remote_enabled": manager.remote_enabled,
            "remote_name": manager.remote_name,
            "room_id": manager.room_id,
            "room_name": manager.room_name,
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/subscribe_events",
        vol.Required("station_id"): str,
    }
)
@websocket_api.async_response
async def ws_subscribe_events(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Subscribe a station to real-time events (calls, chat, signaling)."""
    manager = _get_manager(hass)
    station_id = msg["station_id"]
    manager.set_station_subscription(station_id, msg["id"])
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/call_offer",
        vol.Required("caller_id"): str,
        vol.Required("target_id"): str,
        vol.Required("sdp"): dict,
        vol.Optional("call_mode", default=MODE_VIDEO): vol.In([MODE_VIDEO, MODE_AUDIO]),
    }
)
@websocket_api.async_response
async def ws_call_offer(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Dispatch a call offer to a target station (local or remote)."""
    manager = _get_manager(hass)
    success, result = manager.initiate_call_offer(
        caller_id=msg["caller_id"],
        callee_id=msg["target_id"],
        call_mode=msg["call_mode"],
        sdp=msg["sdp"],
    )

    if not success:
        connection.send_error(msg["id"], "call_failed", result)
        return

    connection.send_result(msg["id"], {"status": "ringing", "session_id": result})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/call_answer",
        vol.Required("callee_id"): str,
        vol.Required("target_id"): str,
        vol.Required("sdp"): dict,
        vol.Optional("accepted_mode", default=MODE_VIDEO): vol.In([MODE_VIDEO, MODE_AUDIO]),
    }
)
@websocket_api.async_response
async def ws_call_answer(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Accept an incoming call with SDP answer."""
    manager = _get_manager(hass)
    success = manager.accept_call(
        callee_id=msg["callee_id"],
        caller_id=msg["target_id"],
        accepted_mode=msg["accepted_mode"],
        sdp=msg["sdp"],
    )

    if not success:
        connection.send_error(
            msg["id"], "caller_disconnected", "Caller is no longer available"
        )
        return

    connection.send_result(msg["id"], {"status": "connected"})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/call_reject",
        vol.Required("callee_id"): str,
        vol.Required("target_id"): str,
        vol.Optional("reason", default="declined"): str,
    }
)
@websocket_api.async_response
async def ws_call_reject(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Reject an incoming call offer."""
    manager = _get_manager(hass)
    manager.reject_call(
        callee_id=msg["callee_id"],
        caller_id=msg["target_id"],
        reason=msg["reason"],
    )
    connection.send_result(msg["id"], {"status": "rejected"})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/ice_candidate",
        vol.Required("sender_id"): str,
        vol.Required("target_id"): str,
        vol.Required("candidate"): dict,
    }
)
@websocket_api.async_response
async def ws_ice_candidate(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Forward an ICE candidate between peers (local or remote)."""
    manager = _get_manager(hass)
    manager.forward_ice_candidate(
        sender_id=msg["sender_id"],
        target_id=msg["target_id"],
        candidate=msg["candidate"],
    )
    connection.send_result(msg["id"], {"success": True})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/call_end",
        vol.Required("sender_id"): str,
        vol.Required("target_id"): str,
    }
)
@websocket_api.async_response
async def ws_call_end(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Terminate an active call session."""
    manager = _get_manager(hass)
    manager.end_call(msg["sender_id"], reason="hangup")
    connection.send_result(msg["id"], {"status": "ended"})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/chat_message",
        vol.Required("sender_id"): str,
        vol.Required("target_id"): str,
        vol.Optional("text"): str,
        vol.Optional("image"): str,
        vol.Required("timestamp"): vol.Coerce(float),
    }
)
@websocket_api.async_response
async def ws_chat_message(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Forward chat messages and images between stations (local or remote)."""
    manager = _get_manager(hass)
    manager.forward_chat_message(
        sender_id=msg["sender_id"],
        target_id=msg["target_id"],
        text=msg.get("text"),
        image=msg.get("image"),
        timestamp=msg["timestamp"],
    )
    connection.send_result(msg["id"], {"success": True})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/transcription",
        vol.Required("sender_id"): str,
        vol.Required("target_id"): str,
        vol.Required("text"): str,
        vol.Optional("is_final", default=True): bool,
    }
)
@websocket_api.async_response
async def ws_transcription(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Relay transcription subtitles to call peer (local or remote)."""
    manager = _get_manager(hass)
    stt_bridge = _get_stt_bridge(hass)

    await stt_bridge.async_process_transcription(
        sender_id=msg["sender_id"],
        target_id=msg["target_id"],
        text=msg["text"],
        is_final=msg.get("is_final", True),
    )
    manager.forward_transcription(
        sender_id=msg["sender_id"],
        target_id=msg["target_id"],
        text=msg["text"],
        is_final=msg.get("is_final", True),
    )
    connection.send_result(msg["id"], {"success": True})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/ping_remote",
    }
)
@websocket_api.async_response
async def ws_ping_remote(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Ping the configured remote partner instance."""
    manager = _get_manager(hass)
    is_online = await manager.async_ping_remote()
    connection.send_result(
        msg["id"],
        {
            "success": is_online,
            "remote_enabled": manager.remote_enabled,
            "remote_name": manager.remote_name,
            "stations": manager.list_stations(),
        },
    )


def async_setup_websocket(hass: HomeAssistant) -> None:
    """Register all ChatAssistant WebSocket commands."""
    websocket_api.async_register_command(hass, ws_register_station)
    websocket_api.async_register_command(hass, ws_set_dnd)
    websocket_api.async_register_command(hass, ws_subscribe_events)
    websocket_api.async_register_command(hass, ws_call_offer)
    websocket_api.async_register_command(hass, ws_call_answer)
    websocket_api.async_register_command(hass, ws_call_reject)
    websocket_api.async_register_command(hass, ws_call_end)
    websocket_api.async_register_command(hass, ws_ice_candidate)
    websocket_api.async_register_command(hass, ws_chat_message)
    websocket_api.async_register_command(hass, ws_transcription)
    websocket_api.async_register_command(hass, ws_ping_remote)
