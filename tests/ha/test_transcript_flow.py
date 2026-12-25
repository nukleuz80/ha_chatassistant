"""Who gets which part of a call transcript, during the call and after it."""

from __future__ import annotations

import time
from typing import Any

import pytest
from test_live_ai_agent import AGENT, _setup
from test_live_transcripts import _card

from custom_components.chatassistant import texts
from custom_components.chatassistant.const import DOMAIN, LEGACY_AI_PROMPT
from custom_components.chatassistant.telephony import PhoneCall
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.setup import async_setup_component


async def _manager(hass: HomeAssistant, **options: Any) -> Any:
    assert await async_setup_component(hass, "http", {})
    entry = await _setup(hass, AGENT)
    manager = hass.data[DOMAIN]["session_manager"]
    manager.update_config({**entry.options, "save_transcripts": True, **options})
    return manager


async def test_early_leaver_gets_the_whole_conference_later(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    manager = await _manager(hass)
    cards = [await _card(hass_ws_client, f"st_{n}", f"Gerät {n}") for n in "ab"]
    for card in cards:
        manager.join_conference(card.station_id)
    manager.forward_transcription("st_a", "all", "Erster Satz.", True)
    manager.leave_conference("st_a")
    await hass.async_block_till_done()
    manager.forward_transcription("st_b", "all", "Zweiter Satz.", True)
    manager.leave_conference("st_b")
    await hass.async_block_till_done()

    await cards[0].drain()
    got = cards[0].of("call_transcript")
    assert [(e["partial"], e["lines"]) for e in got] == [(True, 1), (False, 2)]
    assert got[0]["filename"] != got[1]["filename"]


async def test_live_history_is_for_the_two_in_the_call(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    manager = await _manager(hass)
    for name in "abc":
        await _card(hass_ws_client, f"st_{name}", f"Gerät {name}")
    for me, peer in (("st_a", "st_b"), ("st_b", "st_a")):
        station = manager.get_station(me)
        station.current_peer_id, station.status = peer, "busy"
    manager.forward_transcription("st_a", "st_b", "Hal", False)
    assert manager.current_transcript("st_b") == []
    manager.forward_transcription("st_a", "st_b", "Hallo?", True)
    assert [e["text"] for e in manager.current_transcript("st_b")] == ["Hallo?"]
    assert manager.current_transcript("st_c") is None


async def test_phone_transcript_finds_the_call_after_hanging_up(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    manager = await _manager(hass)
    await _card(hass_ws_client, "st_a", "Büro")
    started = time.time()
    call = PhoneCall(
        key="phone-1",
        direction="out",
        number="0305550100",
        name="Beispiel",
        started=started,
        answered=started + 1,
        station_id="st_a",
        line="siptrunk2",
    )
    manager.phone._remember_recent(call, started + 5)
    saved = await manager.async_save_phone_transcript(
        "st_a",
        call.number,
        call.direction,
        started * 1000,
        [{"sender": "Ich", "text": "Danke.", "time": started + 4}],
    )
    assert saved and call.transcript_filename == saved
    [listed] = await manager.transcript_index.async_list("st_a", everything=False)
    assert (listed["kind"], listed["phone_call_id"]) == ("phone", "phone-1")
    manager.call_log.add_phone(call, started + 5, "answered")
    [record] = manager.call_log.records("st_a", None, False)
    assert record["transcript_file"] == saved


async def test_own_question_needs_a_question(hass: HomeAssistant) -> None:
    manager = await _manager(hass)
    with pytest.raises(HomeAssistantError) as err:
        await manager.async_process_transcript("Mia: Hallo", "custom", " ")
    assert err.value.translation_key == "prompt_missing"


async def test_old_stored_prompt_becomes_the_preset(hass: HomeAssistant) -> None:
    manager = await _manager(hass, ai_prompt=LEGACY_AI_PROMPT)
    assert manager.ai_prompt == texts.home_text(hass, "default_ai_prompt")
    assert manager.ai_prompt != LEGACY_AI_PROMPT
