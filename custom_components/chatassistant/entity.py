"""Shared base entity for ChatAssistant platforms."""
from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity
from homeassistant.loader import IntegrationNotFound, async_get_loaded_integration

from .const import DOMAIN
from .session_manager import SessionManager


class ChatAssistantEntity(Entity):
    """Common base entity for ChatAssistant sensors, binary sensors, selects, and switches."""

    _attr_has_entity_name = True

    def __init__(
        self,
        manager: SessionManager,
        entry_id: str,
        unique_suffix: str,
    ) -> None:
        """Initialize shared hub reference, device link, and unique ID."""
        self._manager = manager
        self._entry_id = entry_id
        self._attr_unique_id = f"{entry_id}_{unique_suffix}"

    @property
    def device_info(self) -> DeviceInfo:
        """Return shared ChatAssistant Hub device registry info."""
        sw_version: str | None = None
        if self.hass is not None:
            try:
                sw_version = str(async_get_loaded_integration(self.hass, DOMAIN).version)
            except IntegrationNotFound:
                sw_version = self._manager.version or None
        return DeviceInfo(
            identifiers={(DOMAIN, self._entry_id)},
            name="ChatAssistant Hub",
            manufacturer="Home Assistant Community",
            model="ChatAssistant E2EE Intercom",
            sw_version=sw_version,
        )
