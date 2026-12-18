"""Setup, options menu, services and entities in a real Home Assistant."""
from __future__ import annotations

from typing import Any

import pytest

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component

DOMAIN = "chatassistant"


async def _register(hass_ws_client: Any, station_id: str, name: str) -> Any:
    ws = await hass_ws_client()
    await ws.send_json({"id": 1, "type": "chatassistant/register", "station_id": station_id, "name": name})
    assert (await ws.receive_json())["success"]
    await ws.send_json({"id": 2, "type": "chatassistant/subscribe_events", "station_id": station_id})
    while True:
        msg = await ws.receive_json()
        if msg.get("id") == 2 and msg.get("type") == "result":
            assert msg["success"]
            return ws


async def test_setup_options_services_entities(hass: HomeAssistant, hass_ws_client: Any) -> None:
    assert await async_setup_component(hass, "http", {})

    # config flow: one entry, a second one is refused
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    if result["type"] is FlowResultType.FORM:
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    if result.get("step_id") == "card":  # v2.54.0: where the card goes
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"place": "none"})
    assert result["type"] is FlowResultType.CREATE_ENTRY, result
    await hass.async_block_till_done()
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    again = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert again["type"] is FlowResultType.ABORT

    # options: WashData-like menu, every page opens
    for step in ("remote", "transcription", "ai", "telegram", "whatsapp", "signal", "matrix", "discord"):
        flow = await hass.config_entries.options.async_init(entry.entry_id)
        if step != "remote":
            group = "intelligence" if step in ("transcription", "ai") else "messengers"
            flow = await hass.config_entries.options.async_configure(
                flow["flow_id"], {"next_step_id": group}
            )
        assert flow["type"] is FlowResultType.MENU and step in flow["menu_options"], flow
        page = await hass.config_entries.options.async_configure(flow["flow_id"], {"next_step_id": step})
        assert page["type"] is FlowResultType.FORM, (step, page)
        hass.config_entries.options.async_abort(page["flow_id"])

    # entities with translation keys and unique ids
    reg = er.async_get(hass)
    ours = [e for e in reg.entities.values() if e.config_entry_id == entry.entry_id]
    assert len(ours) >= 4 and all(e.unique_id and e.translation_key for e in ours), ours
    online = next(e.entity_id for e in ours if e.translation_key == "online_stations")
    assert hass.states.get(online).state == "0"

    a = await _register(hass_ws_client, "st_a", "Küche")
    await _register(hass_ws_client, "st_b", "Büro")
    await hass.async_block_till_done()
    assert hass.states.get(online).state == "2"

    # services
    await hass.services.async_call(DOMAIN, "set_dnd", {"station_id": "st_b", "dnd": True}, blocking=True)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "set_dnd", {"station_id": "nope", "dnd": True}, blocking=True)
    await hass.services.async_call(DOMAIN, "call", {"caller_id": "st_a", "target_id": "st_b", "call_mode": "audio"}, blocking=True)
    while True:
        msg = await a.receive_json()
        if msg.get("type") == "event" and msg["event"].get("event_type") == "dial_request":
            assert msg["event"]["target_id"] == "st_b"
            break
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "call", {"caller_id": "st_a", "target_id": "st_a", "call_mode": "audio"}, blocking=True)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "transcribe", {"file": "/etc/passwd"}, blocking=True, return_response=True)

    # services live in async_setup (quality rule action-setup); after unloading
    # they refuse cleanly instead of crashing
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "set_dnd", {"station_id": "st_a", "dnd": True}, blocking=True)
