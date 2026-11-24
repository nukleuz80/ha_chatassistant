"""Service actions for ChatAssistant."""
from __future__ import annotations

import voluptuous as vol

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv

from .const import DOMAIN, MODE_AUDIO, MODE_VIDEO
from .session_manager import SessionManager

SERVICE_CALL = "call"
SERVICE_SET_DND = "set_dnd"
SERVICE_BROADCAST = "send_broadcast_message"
SERVICE_SUMMARY = "generate_summary"

CALL_SCHEMA = vol.Schema(
    {
        vol.Required("caller_id"): cv.string,
        vol.Required("target_id"): cv.string,
        vol.Optional("call_mode", default=MODE_VIDEO): vol.In([MODE_VIDEO, MODE_AUDIO]),
    }
)
SET_DND_SCHEMA = vol.Schema(
    {
        vol.Required("station_id"): cv.string,
        vol.Optional("dnd", default=True): cv.boolean,
    }
)
BROADCAST_SCHEMA = vol.Schema(
    {
        vol.Required("message"): vol.All(cv.string, vol.Length(min=1, max=2000)),
        vol.Optional("sender", default="System"): vol.All(cv.string, vol.Length(max=64)),
        vol.Optional("platform", default="system"): vol.In(
            ["whatsapp", "signal", "telegram", "system"]
        ),
    }
)
SUMMARY_SCHEMA = vol.Schema(
    {
        vol.Required("text"): vol.All(cv.string, vol.Length(min=1)),
        vol.Optional("caller", default="Besucher"): cv.string,
    }
)


def _manager(hass: HomeAssistant) -> SessionManager:
    return hass.data[DOMAIN]["session_manager"]


def _local_station(manager: SessionManager, station_id: str) -> None:
    station = manager.get_station(station_id)
    if station is None or station.is_remote:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="unknown_station",
            translation_placeholders={"station_id": station_id},
        )


def async_setup_services(hass: HomeAssistant) -> None:
    """Register the service actions (once, in async_setup)."""

    async def handle_call(call: ServiceCall) -> None:
        """Ask a dashboard station to dial (WebRTC offers come from browsers)."""
        manager = _manager(hass)
        caller_id = call.data["caller_id"]
        target_id = call.data["target_id"]
        _local_station(manager, caller_id)
        if target_id != "all" and manager.get_station(target_id) is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="unknown_station",
                translation_placeholders={"station_id": target_id},
            )
        manager.send_to_station(
            caller_id,
            {
                "event_type": "dial_request",
                "target_id": target_id,
                "call_mode": call.data["call_mode"],
            },
        )

    async def handle_set_dnd(call: ServiceCall) -> None:
        manager = _manager(hass)
        _local_station(manager, call.data["station_id"])
        manager.set_station_dnd(call.data["station_id"], call.data["dnd"])

    async def handle_broadcast(call: ServiceCall) -> None:
        _manager(hass).broadcast_chat_message(
            text=call.data["message"],
            sender_name=call.data["sender"],
            platform=call.data["platform"],
        )

    async def handle_summary(call: ServiceCall) -> None:
        await _manager(hass).async_generate_call_summary(
            call.data["text"], call.data["caller"]
        )

    hass.services.async_register(DOMAIN, SERVICE_CALL, handle_call, CALL_SCHEMA)
    hass.services.async_register(DOMAIN, SERVICE_SET_DND, handle_set_dnd, SET_DND_SCHEMA)
    hass.services.async_register(
        DOMAIN, SERVICE_BROADCAST, handle_broadcast, BROADCAST_SCHEMA
    )
    hass.services.async_register(DOMAIN, SERVICE_SUMMARY, handle_summary, SUMMARY_SCHEMA)
