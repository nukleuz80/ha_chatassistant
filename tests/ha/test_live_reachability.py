"""Integration options and browser reachability through a real HA WebSocket."""
from __future__ import annotations

from typing import Any

from test_live_call_log import _setup
from test_live_transcripts import Card, _card

from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType


async def test_global_reachability_option(
    hass: HomeAssistant, hass_ws_client: Any, hass_read_only_access_token: str
) -> None:
    """Existing entries enable reachability, and station registration stays open."""
    entry = await _setup(hass)
    reader = Card(await hass_ws_client(hass, hass_read_only_access_token), "")

    async def setting() -> dict[str, Any]:
        result = await reader.cmd(
            "chatassistant/privacy/overview", reachability_only=True
        )
        assert result["success"]
        return result["result"]

    assert await setting() == {"global_reachability": True, "auto_register": False}
    browser = await _card(hass_ws_client, "test_station", "Teststation")
    for enabled in (False, True):
        menu = await hass.config_entries.options.async_init(entry.entry_id)
        menu = await hass.config_entries.options.async_configure(
            menu["flow_id"], {"next_step_id": "house"}
        )
        assert "reachability" in menu["menu_options"]
        form = await hass.config_entries.options.async_configure(
            menu["flow_id"], {"next_step_id": "reachability"}
        )
        assert form["type"] is FlowResultType.FORM
        assert form["data_schema"]({}) == {
            "back": False,
            "global_reachability": not enabled,
            "auto_register": False,
        }
        saved = await hass.config_entries.options.async_configure(
            form["flow_id"], {"global_reachability": enabled}
        )
        assert saved["type"] is FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()
        assert await setting() == {
            "global_reachability": enabled,
            "auto_register": False,
        }
        await browser.drain()
        assert browser.of("global_reachability")[-1]["enabled"] is enabled
        assert entry.options["ai_summary"] is False
        if not enabled:
            await _card(hass_ws_client, "test_other_station", "Zweite Teststation")


async def test_passive_station(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """Passive tabs share one row without taking over a card's connection."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    browser = await _card(hass_ws_client, "observer", "Observer")
    first = Card(await hass_ws_client(), "tablet")
    second = Card(await hass_ws_client(), "tablet")

    async def configure(enabled: bool) -> None:
        menu = await hass.config_entries.options.async_init(entry.entry_id)
        menu = await hass.config_entries.options.async_configure(
            menu["flow_id"], {"next_step_id": "house"}
        )
        form = await hass.config_entries.options.async_configure(
            menu["flow_id"], {"next_step_id": "reachability"}
        )
        await hass.config_entries.options.async_configure(
            form["flow_id"], {"auto_register": enabled, "global_reachability": False}
        )
        await hass.async_block_till_done()
        response = await first.cmd(
            "chatassistant/privacy/overview", reachability_only=True
        )
        assert response["result"] == {
            "auto_register": enabled,
            "global_reachability": False,
        }

    async def register(tab: Card) -> bool:
        result = await tab.cmd(
            "chatassistant/register", station_id="tablet", name="Tablet", passive=True
        )
        assert result["success"]
        return result["result"]["success"]

    def rows() -> list[dict[str, Any]]:
        return [s for s in manager.list_stations() if s["station_id"] == "tablet"]

    assert not await register(first)
    assert not rows()
    await configure(True)
    assert await register(first)
    await browser.drain()
    observer = manager.get_station(browser.station_id)
    assert observer is not None
    assert browser.of("stations_updated")[-1]["stations"] == manager.list_stations(
        observer.user_id
    )
    assert rows()[0]["name"] == "Tablet"
    assert rows()[0]["status"] == "offline"
    assert manager.get_station("tablet") is None
    active = await _card(hass_ws_client, "tablet", "Card")
    assert await register(second)
    assert len(rows()) == 1
    assert rows()[0]["name"] == "Card"
    assert rows()[0]["status"] == "idle"
    await active.ws.close()
    await hass.async_block_till_done()
    assert len(rows()) == 1
    assert rows()[0]["status"] == "offline"
    await second.ws.close()
    await hass.async_block_till_done()
    assert len(rows()) == 1
    await configure(False)
    assert not rows()
    await configure(True)
    assert await register(first)
    await first.ws.close()
    await hass.async_block_till_done()
    assert not rows()
