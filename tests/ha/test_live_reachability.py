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

    assert await setting() == {"global_reachability": True}
    browser = await _card(hass_ws_client, "test_station", "Teststation")
    for enabled in (False, True):
        menu = await hass.config_entries.options.async_init(entry.entry_id)
        assert "reachability" in menu["menu_options"]
        form = await hass.config_entries.options.async_configure(
            menu["flow_id"], {"next_step_id": "reachability"}
        )
        assert form["type"] is FlowResultType.FORM
        assert form["data_schema"]({}) == {"global_reachability": not enabled}
        saved = await hass.config_entries.options.async_configure(
            form["flow_id"], {"global_reachability": enabled}
        )
        assert saved["type"] is FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()
        assert await setting() == {"global_reachability": enabled}
        await browser.drain()
        assert browser.of("global_reachability")[-1]["enabled"] is enabled
        assert entry.options["ai_summary"] is False
        if not enabled:
            await _card(hass_ws_client, "test_other_station", "Zweite Teststation")
