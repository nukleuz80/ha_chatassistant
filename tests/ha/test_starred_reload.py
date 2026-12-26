"""Starred messages survive a quick entry reload (M1)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from pytest_homeassistant_custom_component.common import async_fire_time_changed
from test_live_reconnect import _setup

from custom_components.chatassistant.starred import STARRED_STORE_KEY, starred_store
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util


def _stored(hass_storage: dict[str, Any]) -> set[str]:
    users = hass_storage[STARRED_STORE_KEY]["data"]["users"]
    return {item["message_id"] for item in users.get("user-1", [])}


async def test_star_before_reload_is_kept(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """A star and an unstar made just before a reload are not lost."""
    entry = await _setup(hass)
    store = starred_store(hass)
    store.star("user-1", module="matrix", chat_id="!r", message_id="$gone")
    store.star("user-1", module="matrix", chat_id="!r", message_id="$first")
    store.unstar("user-1", module="matrix", chat_id="!r", message_id="$gone")

    # Reload inside the delayed-save window: the old store writes on unload.
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert _stored(hass_storage) == {"$first"}

    fresh = starred_store(hass)
    assert fresh is not store
    fresh.star("user-1", module="matrix", chat_id="!r", message_id="$second")
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=10))
    await hass.async_block_till_done()
    assert _stored(hass_storage) == {"$first", "$second"}
