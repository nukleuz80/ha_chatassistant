"""Tests for Bronze PR 6a: ChatAssistantRuntimeData on ConfigEntry and reload safety (#122)."""

from __future__ import annotations

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.chatassistant.const import DOMAIN
from custom_components.chatassistant.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.chatassistant.runtime_data import ChatAssistantRuntimeData
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component


async def test_runtime_data_load_unload_and_reload_twice(hass: HomeAssistant) -> None:
    """Entry.runtime_data is populated on load and clean across two unload/reload cycles."""
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(domain=DOMAIN, data={}, options={}, unique_id=DOMAIN)
    entry.add_to_hass(hass)

    for _ in range(2):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.LOADED
        assert isinstance(entry.runtime_data, ChatAssistantRuntimeData)
        assert entry.runtime_data.session_manager is not None
        assert entry.runtime_data.messenger_hub is not None
        assert entry.runtime_data.transcriber is not None
        assert entry.runtime_data.weekly_review is not None
        assert entry.runtime_data.card_url == hass.data[DOMAIN]["card_url"]

        diag = await async_get_config_entry_diagnostics(hass, entry)
        assert "counts" in diag and "stations" in diag["counts"]

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.NOT_LOADED
        assert "weekly_review" not in hass.data[DOMAIN]
        assert "card_url" in hass.data[DOMAIN]
