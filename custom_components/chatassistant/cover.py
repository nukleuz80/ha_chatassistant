from __future__ import annotations

from homeassistant.components.cover import CoverEntity, CoverEntityFeature, CoverState
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .runtime_data import ChatAssistantConfigEntry
from .shared_entities import ControlMirror

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ChatAssistantConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Register incoming household covers."""
    if sharing := entry.runtime_data.session_manager.remote.sharing:
        sharing.platforms["cover"] = (SharedCover, async_add_entities)


class SharedCover(ControlMirror, CoverEntity):
    """Report movement only when confirmed by the source."""

    _attr_icon = "mdi:window-shutter"

    @property
    def supported_features(self) -> CoverEntityFeature:
        return CoverEntityFeature(self.reading.cover_features)

    @property
    def is_closed(self) -> bool | None:
        value = self.reading.value
        return None if value is None else value == CoverState.CLOSED

    @property
    def is_opening(self) -> bool:
        return self.reading.value == CoverState.OPENING

    @property
    def is_closing(self) -> bool:
        return self.reading.value == CoverState.CLOSING

    async def async_open_cover(self, **kwargs: object) -> None:
        await self.command("open")

    async def async_close_cover(self, **kwargs: object) -> None:
        await self.command("close")

    async def async_stop_cover(self, **kwargs: object) -> None:
        await self.command("stop")
