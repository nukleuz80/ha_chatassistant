"""User names next to device names and Echo announcements, in a real Home Assistant (v2.13.0)."""
from __future__ import annotations

from datetime import datetime
from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_live_transcripts import DOMAIN, _card

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.setup import async_setup_component

pytestmark = pytest.mark.usefixtures("german")

SDP = {"type": "offer", "sdp": "v=0\r\n"}


async def _setup(hass: HomeAssistant, **options: Any) -> MockConfigEntry:
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(domain=DOMAIN, data={}, options={"ai_summary": False, **options}, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_user_name_and_announcement(hass: HomeAssistant, hass_ws_client: Any, hass_admin_user: Any) -> None:
    said: list[dict[str, Any]] = []

    async def fake_alexa(call: ServiceCall) -> None:
        said.append({"service": call.service, **call.data})

    hass.services.async_register("notify", "alexa_media_echo_kuche", fake_alexa)
    hass.services.async_register("notify", "alexa_media", fake_alexa)
    await _setup(
        hass,
        announce_echos=["media_player.echo_kuche", "media_player.echo_bad"],
        announce_text="{art} von {anrufer} für {ziel} {unbekannt}",
    )
    a = await _card(hass_ws_client, "st_a", "Windows-PC")
    b = await _card(hass_ws_client, "st_b", "Küche")
    user = hass_admin_user.name

    reg = await a.cmd("chatassistant/register", station_id="st_a", name="Windows-PC")
    assert reg["result"]["my_label"] == f"Windows-PC ({user})", reg
    names = {s["station_id"]: s for s in reg["result"]["stations"]}
    assert names["st_b"]["name"] == f"Küche ({user})" and names["st_b"]["device_name"] == "Küche"

    res = await a.cmd("chatassistant/call_offer", caller_id="st_a", target_id="st_b", sdp=SDP, call_mode="video")
    assert res["success"], res
    await hass.async_block_till_done()
    await b.drain()
    ring = b.of("incoming_call")[-1]
    assert ring["caller_name"] == f"Windows-PC ({user})", ring
    # one per-device service, the rest through the generic one
    assert {s["service"] for s in said} == {"alexa_media_echo_kuche", "alexa_media"}, said
    generic = next(s for s in said if s["service"] == "alexa_media")
    assert generic["target"] == ["media_player.echo_bad"] and generic["data"] == {"type": "announce"}
    assert said[0]["message"] == f"Videoanruf von Windows-PC ({user}) für Küche ({user}) {{unbekannt}}", said
    await a.cmd("chatassistant/call_end", station_id="st_a")
    await hass.async_block_till_done()

    # conference: only the first one in is announced
    said.clear()
    for card in (a, b):
        assert (await card.cmd("chatassistant/conference_join", station_id=card.station_id))["success"]
    await hass.async_block_till_done()
    assert [s["message"] for s in said if s["service"] == "alexa_media_echo_kuche"] == [
        f"Windows-PC ({user}) startet eine Hauskonferenz"
    ], said


async def test_announcement_quiet_and_no_user(hass: HomeAssistant, hass_ws_client: Any, monkeypatch: Any) -> None:
    from types import SimpleNamespace

    from custom_components.chatassistant import announce
    from custom_components.chatassistant.announce import in_quiet_time, render_text

    said: list[ServiceCall] = []
    hass.services.async_register("notify", "alexa_media_echo_kuche", lambda call: said.append(call))
    monkeypatch.setattr(announce, "dt_util", SimpleNamespace(now=lambda: datetime(2026, 12, 2, 23, 30)))
    await _setup(
        hass,
        show_user_name=False,
        announce_echos=["media_player.echo_kuche"],
        announce_quiet_from="22:00:00",
        announce_quiet_to="07:00:00",
    )
    a = await _card(hass_ws_client, "st_a", "Windows-PC")
    await _card(hass_ws_client, "st_b", "Küche")
    reg = await a.cmd("chatassistant/register", station_id="st_a", name="Windows-PC")
    assert reg["result"]["my_label"] == "Windows-PC"
    assert (await a.cmd("chatassistant/call_offer", caller_id="st_a", target_id="st_b", sdp=SDP))["success"]
    await hass.async_block_till_done()
    assert said == []

    assert in_quiet_time("22:00:00", "07:00:00", datetime(2026, 1, 1, 6, 59))
    assert not in_quiet_time("22:00:00", "07:00:00", datetime(2026, 1, 1, 7, 0))
    assert in_quiet_time("12:00", "13:00", datetime(2026, 1, 1, 12, 30))
    assert not in_quiet_time("", "07:00", datetime(2026, 1, 1, 3, 0))
    assert render_text("{anrufer", {"anrufer": "x"}) == "{anrufer"


async def test_options_step(hass: HomeAssistant) -> None:
    entry = await _setup(hass)
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "notifications"}
    )
    assert "announce" in flow["menu_options"]
    flow = await hass.config_entries.options.async_configure(flow["flow_id"], {"next_step_id": "announce"})
    assert flow["type"] is FlowResultType.FORM and flow["step_id"] == "announce"
    done = await hass.config_entries.options.async_configure(
        flow["flow_id"],
        {"show_user_name": False, "announce_echos": [], "announce_text": "  ", "advanced": {"announce_conference_text": "Konferenz"}},
    )
    assert done["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["show_user_name"] is False
    assert entry.options["announce_text"] == "{art} von {anrufer} für {ziel}"
    assert entry.options["announce_conference_text"] == "Konferenz"
