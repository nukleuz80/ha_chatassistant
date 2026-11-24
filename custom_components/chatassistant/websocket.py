"""WebSocket API for ChatAssistant."""
from __future__ import annotations

import base64
import logging
import os
import re
import time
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
        vol.Optional("dnd", default=False): cv.boolean,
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

    station = manager.register_station(
        station_id, name, connection, dnd=msg["dnd"]
    )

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
            "remote_provider": manager.remote_provider,
            "ice_servers": manager.get_ice_servers(),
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
            "remote_provider": manager.remote_provider,
            "stations": manager.list_stations(),
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/save_snapshot",
        vol.Required("image"): cv.string,
        vol.Optional("timestamp"): vol.Any(int, float),
        vol.Optional("peer_name"): cv.string,
    }
)
@websocket_api.async_response
async def ws_save_snapshot(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Save visitor snapshot to www/chatassistant/history/."""
    image_str = msg["image"]
    timestamp = int(msg.get("timestamp") or time.time())

    # Strip base64 data prefix if present (e.g. data:image/jpeg;base64,...)
    if "," in image_str:
        image_str = image_str.split(",", 1)[1]

    try:
        image_data = base64.b64decode(image_str)
    except Exception as err:
        connection.send_error(
            msg["id"], "invalid_image", f"Base64 decode failed: {err}"
        )
        return

    def _save_and_prune() -> str:
        history_dir = hass.config.path("www", "chatassistant", "history")
        os.makedirs(history_dir, exist_ok=True)
        filename = f"snap_{timestamp}.jpg"
        filepath = os.path.join(history_dir, filename)
        with open(filepath, "wb") as f:
            f.write(image_data)

        # Auto-prune to keep max 50 snapshots
        try:
            files = [
                os.path.join(history_dir, f)
                for f in os.listdir(history_dir)
                if f.startswith("snap_") and f.endswith(".jpg")
            ]
            if len(files) > 50:
                files.sort(key=lambda x: os.path.getmtime(x))
                for old_file in files[:-50]:
                    try:
                        os.remove(old_file)
                    except OSError:
                        pass
        except Exception as prune_err:
            _LOGGER.warning("Error pruning old snapshots: %s", prune_err)

        return f"/local/chatassistant/history/{filename}"

    url = await hass.async_add_executor_job(_save_and_prune)
    filename = f"snap_{timestamp}.jpg"
    connection.send_result(
        msg["id"],
        {"success": True, "url": url, "filename": filename},
    )

    # Relay snapshot to messenger bridges if configured
    try:
        manager = _get_manager(hass)
        peer_name = msg.get("peer_name") or "Besucher"
        history_dir = hass.config.path("www", "chatassistant", "history")
        filepath = os.path.join(history_dir, filename)
        if manager.telegram_enabled and manager.telegram_send_snapshot:
            hass.async_create_task(
                manager.async_send_telegram_snapshot(filepath, peer_name)
            )
        if manager.whatsapp_enabled and manager.whatsapp_send_snapshot:
            hass.async_create_task(
                manager.async_send_whatsapp_snapshot(filepath, peer_name)
            )
        if manager.signal_enabled and manager.signal_send_snapshot:
            hass.async_create_task(
                manager.async_send_signal_snapshot(filepath, peer_name)
            )
    except Exception as err:
        _LOGGER.debug("Snapshot messenger relay error: %s", err)


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/delete_snapshot",
        vol.Required("filename"): cv.string,
    }
)
@websocket_api.async_response
async def ws_delete_snapshot(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Delete a visitor snapshot file from www/chatassistant/history/."""
    filename = msg["filename"]
    # Sanitize filename: only alphanumeric, underscore, hyphen, and ends with .jpg
    if not re.match(r"^snap_[a-zA-Z0-9_\-]+\.jpg$", filename):
        connection.send_error(msg["id"], "invalid_filename", "Ungültiger Dateiname")
        return

    def _delete_file() -> bool:
        history_dir = hass.config.path("www", "chatassistant", "history")
        filepath = os.path.join(history_dir, filename)
        if os.path.isfile(filepath):
            try:
                os.remove(filepath)
                return True
            except OSError as err:
                _LOGGER.warning("Could not delete snapshot %s: %s", filepath, err)
                return False
        return False

    success = await hass.async_add_executor_job(_delete_file)
    connection.send_result(msg["id"], {"success": success})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/conference_join",
        vol.Required("station_id"): cv.string,
        vol.Optional("conference_id", default="hauskonferenz"): cv.string,
    }
)
@websocket_api.async_response
async def ws_conference_join(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Join a multi-party conference mesh."""
    manager = _get_manager(hass)
    station_id = msg["station_id"]
    conference_id = msg.get("conference_id", "hauskonferenz")
    success, peers = manager.join_conference(station_id, conference_id)
    connection.send_result(
        msg["id"],
        {"success": success, "conference_id": conference_id, "peers": peers},
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/conference_leave",
        vol.Required("station_id"): cv.string,
    }
)
@websocket_api.async_response
async def ws_conference_leave(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Leave an active conference."""
    manager = _get_manager(hass)
    manager.leave_conference(msg["station_id"])
    connection.send_result(msg["id"], {"success": True})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/get_conferences",
    }
)
@websocket_api.async_response
async def ws_get_conferences(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Retrieve active conferences and their participant counts."""
    manager = _get_manager(hass)
    confs = [
        {"conference_id": conf_id, "participants": len(members)}
        for conf_id, members in manager._conferences.items()
    ]
    connection.send_result(msg["id"], {"conferences": confs})


def async_setup_websocket(hass: HomeAssistant) -> None:
    """Register all ChatAssistant WebSocket commands."""
    commands = [
        ws_register_station,
        ws_set_dnd,
        ws_subscribe_events,
        ws_call_offer,
        ws_call_answer,
        ws_call_reject,
        ws_call_end,
        ws_ice_candidate,
        ws_chat_message,
        ws_transcription,
        ws_ping_remote,
        ws_save_snapshot,
        ws_delete_snapshot,
        ws_conference_join,
        ws_conference_leave,
        ws_get_conferences,
    ]
    for cmd in commands:
        try:
            websocket_api.async_register_command(hass, cmd)
        except Exception:
            pass
