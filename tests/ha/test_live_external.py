"""Transcripts with external partners in a real Home Assistant (v2.11.56).

* Room-code call: the card hands its lines over at the end; the transcript is
  saved, announced to the card and listed under Protokolle. Another
  connection may not save for this station.
* Nabu Casa partner: consent steps go to the paired Home Assistant, and the
  partner's answers reach the local card.
"""
from __future__ import annotations

from pathlib import Path
import shutil
from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_live_transcripts import DOMAIN, _card

from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component


async def _setup(hass: HomeAssistant) -> None:
    shutil.rmtree(Path(hass.config.path("chatassistant")), ignore_errors=True)
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(domain=DOMAIN, data={}, options={"save_transcripts": True, "ai_summary": False, "show_user_name": False}, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


@pytest.mark.usefixtures("german")
async def test_room_transcript_saved(hass: HomeAssistant, hass_ws_client: Any) -> None:
    await _setup(hass)
    a = await _card(hass_ws_client, "st_a", "iPhone")
    other = await _card(hass_ws_client, "st_x", "Fremd")
    lines = [
        {"sender": "iPhone", "text": "Hallo Tom, hörst du mich?", "time": 1764680000.0},
        {"sender": "Tom", "text": "Ja, laut und deutlich.", "time": 1764680004.5},
        {"sender": "Tom", "text": "   ", "time": 1764680005.0},
    ]
    denied = await other.cmd("chatassistant/transcript/save_external", station_id="st_a", partner_name="Tom", lines=lines)
    assert not denied["success"], denied

    res = await a.cmd("chatassistant/transcript/save_external", station_id="st_a", partner_name="Tom", lines=lines)
    assert res["success"] and res["result"]["saved"], res
    await hass.async_block_till_done()
    await a.drain()
    ev = a.of("call_transcript")
    assert len(ev) == 1 and ev[0]["lines"] == 2 and ev[0]["peer_name"] == "Tom", ev

    lst = (await a.cmd("chatassistant/transcript/list", station_id="st_a"))["result"]["transcripts"]
    assert lst[0]["title"] == "Raum-Anruf mit Tom" and lst[0]["preview"][1] == "Tom: Ja, laut und deutlich.", lst
    text = (await a.cmd("chatassistant/transcript/get", filename=ev[0]["filename"]))["result"]["text"]
    assert "Tom: Ja, laut und deutlich." in text and "iPhone: Hallo Tom" in text, text

    empty = await a.cmd("chatassistant/transcript/save_external", station_id="st_a", partner_name="Tom", lines=[])
    assert empty["success"] and not empty["result"]["saved"], empty
    shutil.rmtree(Path(hass.config.path("chatassistant")), ignore_errors=True)


async def test_remote_partner_consent(hass: HomeAssistant, hass_ws_client: Any) -> None:
    from custom_components.chatassistant.models import StationInfo
    from custom_components.chatassistant.session_manager import REMOTE_PARTNER_ID

    await _setup(hass)
    manager = hass.data[DOMAIN]["session_manager"]
    sent: list[tuple[str, dict[str, Any]]] = []

    async def fake_send(action: str, payload: dict[str, Any], target_url: str | None = None) -> dict[str, Any]:
        sent.append((action, payload))
        return {"status": "ok"}

    manager.async_send_to_remote = fake_send
    a = await _card(hass_ws_client, "st_a", "iPhone")
    manager._stations[REMOTE_PARTNER_ID] = StationInfo(
        station_id=REMOTE_PARTNER_ID, name="Tom (Nabu Casa)", is_remote=True,
        remote_url="https://partner.example", current_peer_id="st_a", status="busy",
    )
    station = manager.get_station("st_a")
    station.current_peer_id, station.status = REMOTE_PARTNER_ID, "busy"

    res = await a.cmd("chatassistant/transcript_consent", station_id="st_a", action="request")
    assert res["success"] and res["result"]["delivered"] == 1, res
    await hass.async_block_till_done()
    assert sent == [("transcript_consent", {"consent": "request", "sender_name": "iPhone"})], sent

    answer = await manager.async_handle_remote_signal({"action": "transcript_consent", "consent": "accept", "sender_name": "Tom"})
    assert answer == {"status": "ok"}, answer
    bad = await manager.async_handle_remote_signal({"action": "transcript_consent", "consent": "hack"})
    assert bad.get("error") == "bad_request", bad
    await a.drain()
    got = a.of("transcript_consent")
    assert got and got[-1]["action"] == "accept" and got[-1]["sender_name"] == "Tom", got
