"""Card on a dashboard or an own sidebar page, in a real Home Assistant (v2.54.0).

Checked: the installation ends with the question where the card should go;
only UI dashboards with views are offered; the card lands at the top of the
chosen view (as a section in section views) and never twice; the options
switch the own sidebar page on and off.
"""
from __future__ import annotations

from typing import Any

from homeassistant.components import frontend
from homeassistant.components.frontend import DATA_PANELS
from homeassistant.components.lovelace.const import LOVELACE_DATA
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.setup import async_setup_component

DOMAIN = "chatassistant"


async def _dashboard(hass: HomeAssistant, ws: Any, url: str, config: dict[str, Any]) -> None:
    await ws.send_json_auto_id(
        {"type": "lovelace/dashboards/create", "url_path": url, "title": url.title(), "mode": "storage"}
    )
    res = await ws.receive_json()
    assert res["success"], res
    await ws.send_json_auto_id({"type": "lovelace/config/save", "url_path": url, "config": config})
    assert (await ws.receive_json())["success"]


async def test_card_placement(hass: HomeAssistant, hass_ws_client: Any) -> None:
    assert await async_setup_component(hass, "http", {})
    assert await async_setup_component(hass, "frontend", {})
    assert await async_setup_component(hass, "panel_custom", {})
    assert await async_setup_component(hass, "lovelace", {})
    assert await async_setup_component(hass, DOMAIN, {})
    ws = await hass_ws_client()
    await _dashboard(hass, ws, "haus-tablet", {"views": [
        {"title": "Start", "cards": [{"type": "markdown", "content": "Hallo"}]},
        {"title": "Räume", "type": "sections", "sections": []},
    ]})
    await _dashboard(hass, ws, "mit-strategie", {"strategy": {"type": "areas"}})
    # A user dashboard at /chatassistant must survive (removed by v2.54.0)
    # (old dashboards may lack the hyphen new ones need), register it directly
    frontend.async_register_built_in_panel(
        hass,
        "lovelace",
        sidebar_title="ChatAssistant",
        frontend_url_path="chatassistant",
        config={"mode": "storage"},
    )

    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["step_id"] == "card", result
    assert result["data_schema"]({})["place"] == "panel"
    values = [o["value"] for o in result["data_schema"].schema["place"].config["options"]]
    assert values == ["panel", "dash:haus-tablet", "none"], values

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"place": "dash:haus-tablet"})
    assert result["step_id"] == "card_view"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"view": "0"})
    assert result["type"] is FlowResultType.CREATE_ENTRY, result
    await hass.async_block_till_done()
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    assert entry.options == {}
    assert "chatassistant" in hass.data[DATA_PANELS]

    config = await hass.data[LOVELACE_DATA].dashboards["haus-tablet"].async_load(False)
    assert config["views"][0]["cards"][0] == {"type": "custom:chatassistant-card"}
    assert config["views"][0]["cards"][1]["type"] == "markdown"

    # Options: section view gets a section; a second time is refused
    async def options(*steps: dict[str, Any]) -> dict[str, Any]:
        res = await hass.config_entries.options.async_init(entry.entry_id)
        res = await hass.config_entries.options.async_configure(
            res["flow_id"], {"next_step_id": "house"}
        )
        res = await hass.config_entries.options.async_configure(res["flow_id"], {"next_step_id": "card"})
        for step in steps:
            res = await hass.config_entries.options.async_configure(res["flow_id"], step)
        return res

    res = await options({"place": "dash:haus-tablet"}, {"view": "1"})
    assert res["type"] is FlowResultType.ABORT and res["reason"] == "card_added", res
    config = await hass.data[LOVELACE_DATA].dashboards["haus-tablet"].async_load(False)
    assert config["views"][1]["sections"][0]["cards"] == [{"type": "custom:chatassistant-card"}]

    res = await options({"place": "dash:haus-tablet"}, {"view": "0"})
    assert res["type"] is FlowResultType.FORM and res["errors"] == {"base": "card_exists"}, res

    # Own sidebar page on and off
    assert "chatassistant-app" not in hass.data[DATA_PANELS]
    res = await options({"place": "panel"})
    assert res["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options["sidebar_panel"] is True
    panel = hass.data[DATA_PANELS]["chatassistant-app"]
    assert panel.sidebar_title == "ChatAssistant"
    assert panel.config["_panel_custom"]["name"] == "chatassistant-panel"

    # Confirming the default must leave the existing page untouched.
    res = await options({})
    assert res["type"] is FlowResultType.ABORT
    assert res["reason"] == "card_unchanged"
    assert entry.options["sidebar_panel"] is True
    assert hass.data[DATA_PANELS]["chatassistant-app"] is panel

    res = await options({"place": "panel_off"})
    await hass.async_block_till_done()
    assert entry.options["sidebar_panel"] is False
    assert "chatassistant-app" not in hass.data[DATA_PANELS]
    assert hass.data[DATA_PANELS]["chatassistant"].component_name == "lovelace"
