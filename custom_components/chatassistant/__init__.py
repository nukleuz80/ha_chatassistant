"""ChatAssistant Custom Component."""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN
from .session_manager import SessionManager
from .stt_bridge import STTBridge
from .websocket import async_setup_websocket

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.empty_config_schema(DOMAIN)
PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.BINARY_SENSOR]


def _ensure_data(hass: HomeAssistant) -> None:
    """Ensure ChatAssistant data store and modules exist."""
    if DOMAIN not in hass.data:
        manager = SessionManager(hass)
        stt_bridge = STTBridge(hass)
        hass.data[DOMAIN] = {
            "session_manager": manager,
            "stt_bridge": stt_bridge,
        }
        async_setup_websocket(hass)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the ChatAssistant integration from YAML."""
    _ensure_data(hass)
    if not hass.config_entries.async_entries(DOMAIN):
        hass.async_create_task(
            hass.config_entries.flow.async_init(
                DOMAIN, context={"source": "import"}, data={}
            )
        )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up ChatAssistant from a config entry."""
    _ensure_data(hass)

    # Register platforms (Sensors, Binary Sensors)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    async def async_handle_call(call: ServiceCall) -> None:
        """Handle service call to trigger an intercom call."""
        caller_id = call.data.get("caller_id", "System")
        target_id = call.data.get("target_id")
        _LOGGER.info("ChatAssistant call requested to %s from %s", target_id, caller_id)

    hass.services.async_register(DOMAIN, "call", async_handle_call)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload ChatAssistant config entry."""
    hass.services.async_remove(DOMAIN, "call")
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
