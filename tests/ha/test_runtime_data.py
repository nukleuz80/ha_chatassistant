"""Tests for Bronze PR 6a: ChatAssistantRuntimeData on ConfigEntry and reload safety (#122)."""

from __future__ import annotations

from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.chatassistant.const import DOMAIN
from custom_components.chatassistant.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.chatassistant.runtime_data import ChatAssistantRuntimeData
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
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


async def test_services_and_websocket_reject_when_not_loaded(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """Services and WebSocket commands refuse cleanly when no ConfigEntry is loaded."""
    assert await async_setup_component(hass, "http", {})
    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()

    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(
            DOMAIN, "set_dnd", {"station_id": "st_a", "dnd": True}, blocking=True
        )
    assert err.value.translation_key == "not_loaded"

    ws = await hass_ws_client()
    await ws.send_json({"id": 1, "type": "chatassistant/messenger/modules"})
    res_mod = await ws.receive_json()
    assert res_mod["success"] is False
    assert res_mod["error"]["code"] == "not_loaded"

    await ws.send_json({"id": 2, "type": "chatassistant/stt/info"})
    res_stt = await ws.receive_json()
    assert res_stt["success"] is False
    assert res_stt["error"]["code"] == "not_loaded"

    await ws.send_json({"id": 3, "type": "chatassistant/set_presence", "presence": "online"})
    res_pres = await ws.receive_json()
    assert res_pres["success"] is False
