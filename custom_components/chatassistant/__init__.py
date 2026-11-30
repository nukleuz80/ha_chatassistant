"""ChatAssistant Custom Component."""
from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from . import websocket, websocket_messenger
from .const import DOMAIN
from .messenger import MessengerHub
from .services import async_setup_services
from .session_manager import SessionManager
from .snapshots import migrate_legacy_snapshots
from .stt_bridge import STTBridge
from .views import (
    ChatAssistantMessengerMediaView,
    ChatAssistantMessengerUploadView,
    ChatAssistantRemoteSignalView,
    ChatAssistantSnapshotView,
)

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.empty_config_schema(DOMAIN)
PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.BINARY_SENSOR]


def _ensure_data(hass: HomeAssistant) -> None:
    """Create the shared manager, websocket commands and views once."""
    if DOMAIN in hass.data:
        return
    manager = SessionManager(hass)
    hass.data[DOMAIN] = {
        "session_manager": manager,
        "stt_bridge": STTBridge(hass),
        "messenger_hub": MessengerHub(hass),
    }
    websocket.async_setup_websocket(hass)
    websocket_messenger.async_setup_messenger_websocket(hass)
    hass.http.register_view(ChatAssistantRemoteSignalView(hass, manager))
    hass.http.register_view(ChatAssistantSnapshotView(hass))
    hass.http.register_view(ChatAssistantMessengerMediaView(hass))
    hass.http.register_view(ChatAssistantMessengerUploadView(hass))
    # Fire and forget: move snapshots from the public www folder once
    hass.async_add_executor_job(migrate_legacy_snapshots, hass)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the ChatAssistant integration."""
    _ensure_data(hass)
    async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up ChatAssistant from a config entry."""
    _ensure_data(hass)

    manager: SessionManager = hass.data[DOMAIN]["session_manager"]
    options = {**entry.data, **entry.options}
    manager.update_config(options)
    await hass.data[DOMAIN]["messenger_hub"].async_start(options)

    # Forward entry setups to platforms
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Listen for options updates
    entry.async_on_unload(entry.add_update_listener(async_reload_entry))

    return True


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload ChatAssistant entry when options change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload ChatAssistant config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        await hass.data[DOMAIN]["messenger_hub"].async_stop()
        await hass.data[DOMAIN]["session_manager"].async_unload()
    return unload_ok
