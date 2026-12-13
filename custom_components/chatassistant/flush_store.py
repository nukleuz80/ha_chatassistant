"""Store with delayed saves that can be written immediately before a backup."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any
from weakref import WeakSet

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

_INSTANCES: WeakSet[FlushableStore] = WeakSet()


class FlushableStore(Store[dict[str, Any]]):
    """Store that remembers its pending delayed save so it can be flushed.

    Only the public Store API is used: async_delay_save is extended to keep
    the data callback, async_flush writes it at once via async_save (which
    also cancels the pending timer).
    """

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._ca_pending: Callable[[], dict[str, Any]] | None = None
        _INSTANCES.add(self)

    def async_delay_save(
        self, data_func: Callable[[], dict[str, Any]], delay: float = 0
    ) -> None:
        """Schedule a delayed save and remember what it would write."""
        self._ca_pending = data_func
        super().async_delay_save(data_func, delay)

    async def async_save(self, data: dict[str, Any]) -> None:
        """Save now; a pending delayed save is superseded."""
        self._ca_pending = None
        await super().async_save(data)

    async def async_flush(self) -> None:
        """Write a pending delayed save immediately."""
        data_func = self._ca_pending
        if data_func is not None:
            await self.async_save(data_func())


async def async_flush_all(hass: HomeAssistant) -> None:
    """Flush every pending delayed save of this Home Assistant instance."""
    for store in list(_INSTANCES):
        if store.hass is hass:
            await store.async_flush()
