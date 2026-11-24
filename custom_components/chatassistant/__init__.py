"""ChatAssistant Custom Component."""
from __future__ import annotations

import importlib
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from . import websocket
from .const import DOMAIN
from .session_manager import SessionManager
from .stt_bridge import STTBridge
from .views import ChatAssistantRemoteSignalView

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.empty_config_schema(DOMAIN)
PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.BINARY_SENSOR]


def _ensure_data(hass: HomeAssistant) -> None:
    """Ensure ChatAssistant data store and modules exist."""
    import sys
    for mod_name in list(sys.modules.keys()):
        if mod_name.startswith("custom_components.chatassistant") and mod_name != __name__:
            try:
                importlib.reload(sys.modules[mod_name])
            except Exception:
                pass

    importlib.reload(websocket)
    websocket.async_setup_websocket(hass)

    if DOMAIN not in hass.data:
        manager = SessionManager(hass)
        stt_bridge = STTBridge(hass)
        hass.data[DOMAIN] = {
            "session_manager": manager,
            "stt_bridge": stt_bridge,
            "view_registered": False,
        }

    if not hass.data[DOMAIN].get("view_registered", False):
        manager = hass.data[DOMAIN]["session_manager"]
        hass.http.register_view(ChatAssistantRemoteSignalView(hass, manager))
        hass.data[DOMAIN]["view_registered"] = True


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

    manager: SessionManager = hass.data[DOMAIN]["session_manager"]
    manager.update_config({**entry.data, **entry.options})

    # Forward entry setups to platforms
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Listen for options updates
    entry.async_on_unload(entry.add_update_listener(async_reload_entry))

    async def async_handle_call(call: ServiceCall) -> None:
        """Handle service call to trigger an intercom call."""
        caller_id = call.data.get("caller_id", "System")
        target_id = call.data.get("target_id")
        _LOGGER.info("ChatAssistant call requested to %s from %s", target_id, caller_id)

    async def async_handle_set_dnd(call: ServiceCall) -> None:
        """Handle service call to set Do-Not-Disturb (Ruhemodus)."""
        station_id = call.data.get("station_id")
        dnd = call.data.get("dnd", True)
        if station_id:
            manager.set_station_dnd(station_id, dnd)

    async def async_handle_broadcast_message(call: ServiceCall) -> None:
        """Handle service call to inject a message into active chat drawers."""
        text = call.data.get("message") or call.data.get("text", "")
        if not text:
            return
        sender = call.data.get("sender") or "System"
        platform = call.data.get("platform", "system")
        manager.broadcast_chat_message(text=text, sender_name=sender, platform=platform)

    async def async_handle_generate_summary(call: ServiceCall) -> None:
        """Handle service call to generate an AI summary for a transcript."""
        text = call.data.get("text", "")
        caller = call.data.get("caller", "Besucher")
        if text:
            await manager.async_generate_call_summary(text, caller)

    hass.services.async_register(DOMAIN, "call", async_handle_call)
    hass.services.async_register(DOMAIN, "set_dnd", async_handle_set_dnd)
    hass.services.async_register(DOMAIN, "send_broadcast_message", async_handle_broadcast_message)
    hass.services.async_register(DOMAIN, "generate_summary", async_handle_generate_summary)
    return True


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload ChatAssistant entry when options change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload ChatAssistant config entry."""
    manager = hass.data.get(DOMAIN, {}).get("session_manager")
    if manager is not None:
        await manager.async_unload()

    hass.services.async_remove(DOMAIN, "call")
    hass.services.async_remove(DOMAIN, "set_dnd")
    hass.services.async_remove(DOMAIN, "send_broadcast_message")
    hass.services.async_remove(DOMAIN, "generate_summary")
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
