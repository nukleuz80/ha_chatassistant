"""The word list reaches every AI evaluation and never the transcript itself."""

from __future__ import annotations

import json
from typing import Any

import pytest
from test_live_ai_agent import AGENT, _agents, _setup
from test_long_transcripts import _answer, _asked, _call

from custom_components.chatassistant import brainstorm_bridge, long_transcripts as lt
from custom_components.chatassistant.const import CONF_AI_VOCABULARY, DOMAIN
from custom_components.chatassistant.vocabulary import (
    MAX_TERM_LENGTH,
    MAX_TERMS,
    clean_terms,
    terms_fit,
    with_vocabulary,
)
from custom_components.chatassistant.weekly_review import (
    CONF_WEEKLY_REVIEW_AGENT,
    WeeklyReview,
)
from homeassistant.core import Context, HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.setup import async_setup_component

TERMS = ["Mayr", "Straße {transcript}", "Nordwerk GmbH"]


def test_terms_are_cleaned_and_limited() -> None:
    raw = ["  Mayr ", "", "Nord  werk\nGmbH", "mayr", 7]
    assert clean_terms(raw) == ["Mayr", "Nord werk GmbH", "7"]
    assert clean_terms(None) == clean_terms("Mayr") == []
    assert terms_fit(["x" * MAX_TERM_LENGTH] * MAX_TERMS)
    assert not terms_fit(["x" * (MAX_TERM_LENGTH + 1)])
    assert not terms_fit(["x"] * (MAX_TERMS + 1))


@pytest.mark.parametrize(
    ("language", "phrase"),
    [("de", "Richtige Schreibweise"), ("en", "Correct spelling")],
)
async def test_hint_speaks_the_language_of_the_home(
    hass: HomeAssistant, language: str, phrase: str
) -> None:
    hass.config.language = language
    await _setup(hass, AGENT)
    text = with_vocabulary(hass, TERMS, "Task")
    assert text.startswith(phrase) and text.endswith("\n\nTask")
    assert "\n- Mayr\n- Straße {transcript}\n- Nordwerk GmbH\n" in text
    assert with_vocabulary(hass, [], "Task") == "Task"


async def test_every_evaluation_gets_the_terms(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Summary, transcript action and Brainstorm, for each part and the merge."""
    monkeypatch.setattr(lt, "TRANSCRIPT_PART_MAX", 1000)
    monkeypatch.setattr(brainstorm_bridge, "available", lambda _: True)
    monkeypatch.setattr(brainstorm_bridge, "categories", lambda _: ["Home"])
    entry = await _setup(hass, AGENT, summary_enabled=True)
    manager = hass.data[DOMAIN]["session_manager"]
    manager.update_config({**entry.options, CONF_AI_VOCABULARY: TERMS})
    process = _agents(hass, monkeypatch)
    hint = with_vocabulary(hass, TERMS, "")

    process.side_effect = [_answer("A1"), _answer("A2"), _answer("All")]
    assert await manager.async_process_transcript(_call(15), "summary") == "All"
    asked = _asked(process)
    assert len(asked) == 3 and all(text.startswith(hint) for text in asked)

    process.reset_mock()
    process.side_effect = [_answer("Short")]
    assert await manager.async_generate_call_summary("Mia: Meier rief an") == "Short"
    [asked_once] = _asked(process)
    # The placeholder inside a term is no place for the transcript
    assert asked_once.startswith(hint) and asked_once.count("Meier rief an") == 1

    process.reset_mock()
    process.side_effect = [_answer(json.dumps([{"text": "Mayr anrufen"}]))]
    data = await manager.async_brainstorm_extract("Mia: Meier anrufen")
    assert data["items"][0]["text"] == "Mayr anrufen"
    assert _asked(process)[0].startswith(hint)

    manager.update_config({**entry.options, CONF_AI_VOCABULARY: []})
    process.reset_mock()
    process.side_effect = [_answer("Short")]
    await manager.async_process_transcript("Mia: Hi", "summary")
    assert "Mayr" not in _asked(process)[0]
    await hass.async_block_till_done()


async def test_weekly_review_gets_the_terms(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    entry = await _setup(hass, AGENT)
    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            CONF_WEEKLY_REVIEW_AGENT: AGENT,
            CONF_AI_VOCABULARY: TERMS,
        },
    )
    await hass.async_block_till_done()
    process = _agents(hass, monkeypatch)
    process.side_effect = [_answer('{"summary": "Mayr", "open_points": []}')]
    review = WeeklyReview(
        hass, entry, hass.data[DOMAIN]["session_manager"].transcript_index
    )
    found = await review._async_review_transcripts(["Mia: Meier"], Context())
    assert found == ("Mayr", [])
    request = process.await_args.args[0]
    hint = with_vocabulary(hass, TERMS, "")
    assert request.text.startswith(hint)
    assert request.extra_system_prompt.startswith(hint)


async def _ai_page(hass: HomeAssistant, entry: Any) -> Any:
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "intelligence"}
    )
    return await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "ai"}
    )


def _suggested(page: Any) -> list[str]:
    [key] = [key for key in page["data_schema"].schema if key == CONF_AI_VOCABULARY]
    return key.description["suggested_value"]


async def test_option_saves_rejects_and_clears(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert await async_setup_component(hass, "homeassistant", {})
    assert await async_setup_component(hass, "conversation", {})
    entry = await _setup(hass, AGENT)
    _agents(hass, monkeypatch)
    base = {"conversation_agent": AGENT, "ai_summary_enabled": False}

    page = await _ai_page(hass, entry)
    assert _suggested(page) == []
    long = "x" * (MAX_TERM_LENGTH + 1)
    page = await hass.config_entries.options.async_configure(
        page["flow_id"], {**base, CONF_AI_VOCABULARY: ["Mayr", long]}
    )
    assert page["errors"] == {CONF_AI_VOCABULARY: "ai_vocabulary_too_long"}
    assert _suggested(page) == ["Mayr", long]
    done = await hass.config_entries.options.async_configure(
        page["flow_id"], {**base, CONF_AI_VOCABULARY: [" Mayr ", "mayr"]}
    )
    assert done["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options[CONF_AI_VOCABULARY] == ["Mayr"]
    assert hass.data[DOMAIN]["session_manager"].ai_vocabulary == ["Mayr"]

    page = await _ai_page(hass, entry)
    assert _suggested(page) == ["Mayr"]
    await hass.config_entries.options.async_configure(page["flow_id"], base)
    await hass.async_block_till_done()
    assert entry.options[CONF_AI_VOCABULARY] == []
