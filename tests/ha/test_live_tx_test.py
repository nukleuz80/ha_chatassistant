"""v2.60.0: simulated conversation from the settings is saved as a protocol."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from test_live_reconnect import _setup
from test_live_transcripts import DOMAIN, _card

from homeassistant.core import HomeAssistant

pytestmark = pytest.mark.usefixtures("german")

LINES = [
    {"sender": "Jan", "text": "Wer bringt morgen die Kinder?", "time": 1.0},
    {"sender": "Anna", "text": "Ich, um acht.", "time": 2.0},
    {"sender": "Ben", "text": "  ", "time": 3.0},
]


async def test_test_conversation_becomes_a_protocol(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """Saved with title and names, listed for the station, no call event."""
    await _setup(hass, save_transcripts=True)
    card = await _card(hass_ws_client, "st_a", "Handy")
    res = await card.cmd("chatassistant/transcript/save_test", station_id="st_a", lines=LINES)
    assert res["success"], res
    filename = res["result"]["filename"]
    assert filename
    await card.drain()
    assert not card.of("call_transcript")

    listed = await card.cmd("chatassistant/transcript/list", station_id="st_a")
    item = next(t for t in listed["result"]["transcripts"] if t["filename"] == filename)
    assert item["title"] == "Testgespräch: Jan, Anna"
    assert item["lines"] == 2 and item["test"] is True
    text = (await card.cmd("chatassistant/transcript/get", filename=filename))["result"]["text"]
    assert "Jan" in text and "Ich, um acht." in text

    # Nothing to save, too many lines
    empty = await card.cmd("chatassistant/transcript/save_test", station_id="st_a", lines=[])
    assert not empty["success"]
    huge = await card.cmd(
        "chatassistant/transcript/save_test", station_id="st_a",
        lines=[{"sender": "A", "text": "x"}] * 501,
    )
    assert not huge["success"]


async def test_test_conversation_respects_disabled_protocols(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """With saving turned off nothing is written."""
    await _setup(hass, save_transcripts=False)
    card = await _card(hass_ws_client, "st_a", "Handy")
    mgr = hass.data[DOMAIN]["session_manager"]
    before = len(await mgr.transcript_index.async_list("st_a", True))
    res = await card.cmd("chatassistant/transcript/save_test", station_id="st_a", lines=LINES)
    assert res["error"]["code"] == "transcripts_disabled"
    assert len(await mgr.transcript_index.async_list("st_a", True)) == before


def test_card_has_tx_test_and_last_protocol_at_bottom() -> None:
    """Settings dialog exists; the last protocol sits below friends."""
    card = (
        Path(__file__).parents[2]
        / "custom_components/chatassistant/cards/chatassistant-card.js"
    ).read_text(encoding="utf-8")
    assert 'id="btnTxTest"' in card
    assert "type: 'chatassistant/transcript/save_test'" in card
    assert "${this._friendsHtml(friends)}` : ''}\n      ${this._lastTranscriptHtml()}`;" in card
    assert card.count("${this._lastTranscriptHtml()}") == 1
