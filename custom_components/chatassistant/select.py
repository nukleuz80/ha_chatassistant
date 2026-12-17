"""Select platform for ChatAssistant: hub presence mode (v2.35.2)."""
from __future__ import annotations

from typing import Any

from homeassistant.components.select import SelectEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import PRESENCE_MODES, SIGNAL_PRESENCE_UPDATED
from .entity import ChatAssistantEntity
from .runtime_data import ChatAssistantConfigEntry
from .session_manager import SessionManager

# Serialize actions that change the shared hub presence.
PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ChatAssistantConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up ChatAssistant select entities."""
    manager: SessionManager = entry.runtime_data.session_manager
    async_add_entities([ChatAssistantHubPresenceSelect(manager, entry.entry_id)])


class ChatAssistantHubPresenceSelect(ChatAssistantEntity, SelectEntity):
    """Select entity controlling hub-wide visibility and availability."""

    _attr_translation_key = "hub_presence"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:account-eye-outline"
    _attr_should_poll = False

    def __init__(self, manager: SessionManager, entry_id: str) -> None:
        """Attach to the hub device."""
        super().__init__(manager, entry_id, "hub_presence")
        self._attr_options = list(PRESENCE_MODES)

    @property
    def current_option(self) -> str:
        """Return the active hub presence mode."""
        return self._manager.presence.hub()

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose optional expiry timestamp."""
        until = self._manager.presence.hub_until_ts()
        return {"until": until} if until is not None else {}

    async def async_select_option(self, option: str) -> None:
        """Switch hub presence mode."""
        self._manager.set_hub_presence(option)

    async def async_added_to_hass(self) -> None:
        """Listen for presence updates."""
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass, SIGNAL_PRESENCE_UPDATED, self.async_write_ha_state
            )
        )
