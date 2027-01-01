"""Transcription end to end in a real Home Assistant (v2.11.52).

Three cards connect over real websockets, register, join the house conference,
send transcription lines and a chat message, one leaves early, the rest hang up.
Checked: transcript files, the stored index, list/get/current/delete with their
permissions, events to the cards. Run (needs pytest-homeassistant-custom-component):
    pytest tests/ha -q
"""
from __future__ import annotations

from pathlib import Path
import shutil
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

DOMAIN = "chatassistant"


class Card:
    """One card: its own websocket connection and station."""

    def __init__(self, client: Any, station_id: str) -> None:
        self.ws = client
        self.station_id = station_id
        self.next_id = 1
        self.sub_id = 0
        self.events: list[dict[str, Any]] = []

    async def cmd(self, type_: str, **data: Any) -> dict[str, Any]:
        self.next_id += 1
        msg_id = self.next_id
        await self.ws.send_json({"id": msg_id, "type": type_, **data})
        while True:
            msg = await self.ws.receive_json()
            if msg.get("type") == "event":
                self.events.append(msg["event"])
                continue
            if msg["id"] == msg_id:
                return msg

    async def drain(self) -> None:
        """Collect events already sent to this card."""
        await self.cmd("chatassistant/get_conferences")

    def of(self, kind: str) -> list[dict[str, Any]]:
        return [e for e in self.events if e.get("event_type") == kind]


async def _card(hass_ws_client: Any, station_id: str, name: str, **client: Any) -> Card:
    card = Card(await hass_ws_client(**client), station_id)
    reg = await card.cmd("chatassistant/register", station_id=station_id, name=name)
    assert reg["success"], reg
    sub = await card.cmd("chatassistant/subscribe_events", station_id=station_id)
    assert sub["success"], sub
    return card


@pytest.mark.parametrize("save", [False, True])
@pytest.mark.parametrize("request_notice", [False, True])
@pytest.mark.parametrize("answer_notice", [False, True])
async def test_call_summary_requires_both_analysis_notices(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    save: bool,
    request_notice: bool,
    answer_notice: bool,
) -> None:
    """Automatic captions never authorize AI, even without transcript storage."""
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(
        domain=DOMAIN,
        options={"save_transcripts": save, "ai_summary_enabled": True},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    manager = hass.data[DOMAIN]["session_manager"]
    a = await _card(hass_ws_client, "st_a", "Station A")
    b = await _card(hass_ws_client, "st_b", "Station B")
    sdp = {"type": "offer", "sdp": "v=0"}
    offer = await a.cmd(
        "chatassistant/call_offer", caller_id="st_a", target_id="st_b", sdp=sdp
    )
    assert offer["success"]
    accepted = await b.cmd(
        "chatassistant/call_answer", callee_id="st_b", target_id="st_a", sdp=sdp
    )
    assert accepted["success"]
    for card, action, notice in (
        (a, "request", request_notice),
        (b, "accept", answer_notice),
    ):
        result = await card.cmd(
            "chatassistant/transcript_consent",
            station_id=card.station_id,
            action=action,
            analysis_notice=notice,
        )
        assert result["result"]["delivered"] == 1
    line = await a.cmd(
        "chatassistant/transcription",
        sender_id="st_a",
        target_id="st_b",
        text="Test",
        is_final=True,
    )
    assert line["success"]
    with patch.object(
        manager, "async_generate_call_summary", new_callable=AsyncMock
    ) as summary:
        ended = await a.cmd("chatassistant/call_end", sender_id="st_a", target_id="st_b")
        assert ended["success"]
        await hass.async_block_till_done()
        if request_notice and answer_notice:
            summary.assert_awaited_once()
        else:
            summary.assert_not_called()
    await a.drain()
    assert bool(a.of("call_transcript")) is save


async def test_conference_transcripts_live(
    hass: HomeAssistant, hass_ws_client: Any, hass_storage: dict[str, Any], freezer: Any
) -> None:
    folder = Path(hass.config.path("chatassistant"))
    shutil.rmtree(folder, ignore_errors=True)
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(domain=DOMAIN, data={}, options={"save_transcripts": True, "ai_summary": False, "show_user_name": False}, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    a = await _card(hass_ws_client, "st_a", "iPhone")
    b = await _card(hass_ws_client, "st_b", "Android-Tablet")
    c = await _card(hass_ws_client, "st_c", "Windows-PC")

    for card in (a, b, c):
        res = await card.cmd("chatassistant/conference_join", station_id=card.station_id)
        assert res["success"], res

    for card, text in ((a, "So wird erstmal Milchreis gekocht."), (b, "Das muss heute klappen.")):
        res = await card.cmd("chatassistant/transcription", sender_id=card.station_id, target_id="all", text=text, is_final=True)
        assert res["success"], res
    res = await c.cmd("chatassistant/chat_message", sender_id="st_c", target_id="all", text="Bin dabei", image=None, timestamp=1764675600123)
    assert res["success"], res

    cur = await b.cmd("chatassistant/transcript/current", station_id="st_b")
    assert cur["success"] and cur["result"]["active"], cur
    assert [e["sender"] for e in cur["result"]["entries"]] == ["iPhone", "Android-Tablet", "Windows-PC"]
    # another connection may not read b's live transcript
    assert not (await a.cmd("chatassistant/transcript/current", station_id="st_b"))["success"]

    assert (await a.cmd("chatassistant/conference_leave", station_id="st_a"))["success"]
    await hass.async_block_till_done()
    await a.drain()
    part = a.of("call_transcript")
    assert len(part) == 1 and part[0]["partial"] and part[0]["lines"] == 3, part

    await b.cmd("chatassistant/transcription", sender_id="st_b", target_id="all", text="Und noch ein Satz.", is_final=True)
    await b.cmd("chatassistant/conference_leave", station_id="st_b")
    await c.cmd("chatassistant/conference_leave", station_id="st_c")
    await hass.async_block_till_done()
    await c.drain()
    full = [e for e in c.of("call_transcript") if not e["partial"]]
    assert len(full) == 1 and full[0]["lines"] == 4, c.of("call_transcript")

    folder = folder / "transcripts"
    files = sorted(p.name for p in folder.glob("call_*.txt"))
    assert full[0]["filename"] in files and len(files) == 3, files

    # list: a sees its part and the whole one (test user is admin -> all 3)
    lst = await a.cmd("chatassistant/transcript/list", station_id="st_a")
    assert lst["success"], lst
    items = lst["result"]["transcripts"]
    assert len(items) == 3 and all("station_ids" not in i for i in items), items
    assert items[0]["preview"], items[0]

    got = await c.cmd("chatassistant/transcript/get", filename=full[0]["filename"])
    assert got["success"] and "Windows-PC: Bin dabei" in got["result"]["text"], got
    bad = await c.cmd("chatassistant/transcript/get", filename="../../secrets.yaml")
    assert not bad["success"]

    freezer.tick(5)  # let the delayed index save run
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    deleted = await c.cmd("chatassistant/transcript/delete", filename=full[0]["filename"])
    assert deleted["success"], deleted
    after = await a.cmd("chatassistant/transcript/list", station_id="st_a")
    items = after["result"]["transcripts"]
    assert len(items) == 2
    assert not Path(folder, full[0]["filename"]).exists()

    freezer.tick(5)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    # the index went through Home Assistant's real Store
    stored = hass_storage["chatassistant.call_transcripts"]["data"]["items"]
    assert len(stored) == 2 and stored[0]["station_ids"], stored

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    shutil.rmtree(folder.parent, ignore_errors=True)


async def test_non_admin_sees_only_own(
    hass: HomeAssistant, hass_ws_client: Any, hass_read_only_access_token: str
) -> None:
    folder = Path(hass.config.path("chatassistant"))
    shutil.rmtree(folder, ignore_errors=True)
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(domain=DOMAIN, data={}, options={"save_transcripts": True, "ai_summary": False, "show_user_name": False}, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    a = await _card(hass_ws_client, "st_a", "iPhone")
    b = await _card(hass_ws_client, "st_b", "Tablet")
    guest = Card(await hass_ws_client(hass, access_token=hass_read_only_access_token), "st_g")
    assert (await guest.cmd("chatassistant/register", station_id="st_g", name="Gast"))["success"]
    assert (await guest.cmd("chatassistant/subscribe_events", station_id="st_g"))["success"]

    for card in (a, b):
        await card.cmd("chatassistant/conference_join", station_id=card.station_id)
    await a.cmd("chatassistant/transcription", sender_id="st_a", target_id="all", text="Geheim.", is_final=True)
    await a.cmd("chatassistant/conference_leave", station_id="st_a")
    await b.cmd("chatassistant/conference_leave", station_id="st_b")
    await hass.async_block_till_done()

    mine = await guest.cmd("chatassistant/transcript/list", station_id="st_g")
    assert mine["success"] and mine["result"]["transcripts"] == [], mine
    # Full text: only for people who may read the transcript, and not the title line
    found = await a.cmd("chatassistant/transcript/search", query=" GEHEIM ")
    matches = found["result"]["matches"]
    assert matches and all(m["excerpt"].endswith("iPhone: Geheim.") for m in matches)
    title = matches[0]["title"].split()[0]
    for card, query in ((guest, "geheim"), (a, "nirgends"), (a, title)):
        res = await card.cmd("chatassistant/transcript/search", query=query)
        assert res["success"] and res["result"]["matches"] == [], res
    for query in (" ", "x" * 101):
        res = await a.cmd("chatassistant/transcript/search", query=query)
        assert not res["success"] and res["error"]["code"] == "invalid_format"
    index = hass.data[DOMAIN]["session_manager"].transcript_index
    with patch.object(index, "async_list", side_effect=OSError("private")):
        res = await a.cmd("chatassistant/transcript/search", query="geheim")
    assert res["error"]["code"] == "search_failed" and "private" not in str(res)
    filename = (await a.cmd("chatassistant/transcript/list", station_id="st_a"))["result"]["transcripts"][0]["filename"]
    assert not (await guest.cmd("chatassistant/transcript/delete", filename=filename))["success"]
    assert Path(folder, "transcripts", filename).exists()

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    shutil.rmtree(folder, ignore_errors=True)
