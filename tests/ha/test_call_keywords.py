"""Own keywords only shape the answer for the person who wrote them."""

from __future__ import annotations

import logging
from pathlib import Path
import time
from typing import Any

import pytest
from test_live_ai_agent import AGENT, _agents, _setup
from test_long_transcripts import _answer, _asked, _call

from custom_components.chatassistant import long_transcripts as lt
from custom_components.chatassistant.const import DOMAIN
from homeassistant.core import HomeAssistant

NOTE = "Geheimstichwort {transcript} {0}"


@pytest.mark.parametrize(
    ("language", "phrase"),
    [("de", "Diese Stichworte"), ("en", "One participant noted")],
)
async def test_keywords_reach_every_part_and_the_merge(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, language: str, phrase: str
) -> None:
    monkeypatch.setattr(lt, "TRANSCRIPT_PART_MAX", 1000)
    hass.config.language = language
    await _setup(hass, AGENT)
    manager = hass.data[DOMAIN]["session_manager"]
    process = _agents(hass, monkeypatch)
    process.side_effect = [_answer("A1"), _answer("A2"), _answer("All")]
    answer = await manager.async_process_transcript(
        _call(15), "summary", keywords=f" {NOTE}\n"
    )
    assert answer == "All"
    asked = _asked(process)
    assert len(asked) == 3
    assert all(phrase in text and f":\n{NOTE}\n" in text for text in asked)

    process.side_effect = [_answer("Short")]
    process.reset_mock()
    await manager.async_process_transcript("Mia: Hi", "summary", keywords=" \n")
    assert phrase not in _asked(process)[0]


async def test_only_the_author_gets_an_answer_with_the_keywords(
    hass: HomeAssistant,
    hass_ws_client: Any,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The shared summary, files, index, events and logs know nothing of them."""
    entry = await _setup(hass, AGENT, summary_enabled=True)
    manager = hass.data[DOMAIN]["session_manager"]
    manager.update_config(entry.options)
    process = _agents(hass, monkeypatch)
    caplog.set_level(logging.DEBUG)
    # With debug logging Home Assistant itself logs every message of a connection
    caplog.set_level(logging.INFO, "homeassistant.components.websocket_api")
    events: list[Any] = []
    hass.bus.async_listen("*", lambda event: events.append(event.as_dict()))
    sent: list[Any] = []
    monkeypatch.setattr(
        manager, "send_to_station", lambda _, event: sent.append(event) or True
    )

    process.side_effect = [_answer("Gemeinsam")]
    await manager.async_generate_call_summary("Mia: Hallo", "Mia", {"desk"})
    shared = dict(manager.last_call_summary)
    saved = await manager._async_save_transcript(
        [{"sender": "Mia", "text": "Hallo", "time": time.time()}],
        {"desk"},
        "Mia",
        "Test",
        set(),
    )

    client = await hass_ws_client(hass)
    request = {
        "type": "chatassistant/transcript/process",
        "filename": saved,
        "action": "summary",
    }
    process.side_effect = [_answer(f"Privat {NOTE}")]
    await client.send_json_auto_id({**request, "keywords": NOTE})
    assert (await client.receive_json())["result"] == {"text": f"Privat {NOTE}"}
    process.side_effect = [_answer("Ohne")]
    await client.send_json_auto_id(request)
    assert (await client.receive_json())["result"] == {"text": "Ohne"}
    assert [NOTE in text for text in _asked(process)] == [False, True, False]

    await client.send_json_auto_id({**request, "keywords": "x" * 1001})
    assert (await client.receive_json())["error"]["code"] == "invalid_format"
    await hass.async_block_till_done(wait_background_tasks=True)

    assert manager.last_call_summary == shared
    path = Path(hass.config.path("chatassistant", "transcripts", saved))
    assert "Hallo" in await hass.async_add_executor_job(path.read_text)
    traces = [
        await hass.async_add_executor_job(path.read_text),
        str(await manager.transcript_index.async_list(None, True)),
        str(await manager.async_anonymized_diagnostics()),
        str(events),
        str(sent),
        str(hass.states.async_all()),
        caplog.text,
    ]
    assert not any("Geheimstichwort" in trace for trace in traces)
