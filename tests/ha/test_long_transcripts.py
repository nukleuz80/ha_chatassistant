"""Long conversations are evaluated completely, or say what is missing."""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import AsyncMock

import pytest
from test_live_ai_agent import AGENT, _agents, _setup

from custom_components.chatassistant import brainstorm_bridge, long_transcripts as lt
from custom_components.chatassistant.const import DOMAIN
from custom_components.chatassistant.long_transcripts import split_transcript
from homeassistant.components import conversation
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.intent import IntentResponse


def _answer(text: str) -> conversation.ConversationResult:
    response = IntentResponse(language="en")
    response.async_set_speech(text)
    return conversation.ConversationResult(response=response)


def _call(minutes: int) -> str:
    """One line per minute, 100 characters each."""
    return "\n".join(
        f"[{8 + m // 60:02}:{m % 60:02}:00] {'Mia' if m % 2 else 'Ben'}: word{m} ".ljust(
            99, "x"
        )
        for m in range(minutes)
    )


def _asked(process: AsyncMock) -> list[str]:
    return [call.args[0].text for call in process.await_args_list]


@pytest.fixture
def small_parts(monkeypatch: pytest.MonkeyPatch) -> None:
    """Parts of 10 lines, at most 4 of them."""
    monkeypatch.setattr(lt, "TRANSCRIPT_PART_MAX", 1000)
    monkeypatch.setattr(lt, "TRANSCRIPT_MAX_PARTS", 4)


def test_split_keeps_lines_order_and_speakers() -> None:
    text = _call(35)
    parts = split_transcript(text, 1000)
    assert len(parts) == 4
    assert "\n".join(parts) == text
    assert all(len(part) <= 1000 for part in parts)
    assert split_transcript("short", 1000) == ["short"]

    words = [f"w{number}" for number in range(400)]
    parts = split_transcript("Ben: Hi\n[08:00:00] Mia: " + " ".join(words), 300)
    assert all(len(part) <= 300 for part in parts)
    lines = "\n".join(parts).split("\n")
    assert lines[0] == "Ben: Hi"
    assert all(line.startswith("[08:00:00] Mia: ") for line in lines[1:])
    spoken = " ".join(line.removeprefix("[08:00:00] Mia: ") for line in lines[1:])
    assert spoken.split() == words

    solid = split_transcript("y" * 950, 300)
    assert "".join(solid) == "y" * 950


@pytest.mark.usefixtures("small_parts")
async def test_question_reads_every_part(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    await _setup(hass, AGENT)
    manager = hass.data[DOMAIN]["session_manager"]
    process = _agents(hass, monkeypatch)
    text = _call(25)
    process.side_effect = [_answer("A1"), _answer("A2"), _answer("A3"), _answer("All")]

    assert await manager.async_process_transcript(text, "custom", "Who paid?") == "All"
    *parts, merge = _asked(process)
    assert len(parts) == 3
    for minute in range(25):
        assert sum(f"word{minute} " in part for part in parts) == 1
    assert all("Who paid?" in prompt for prompt in (*parts, merge))
    assert "part 2 of 3" in parts[1]
    assert merge.index("A1") < merge.index("A2") < merge.index("A3")
    assert "word1 " not in merge

    process.reset_mock()
    process.side_effect = [_answer("One")]
    assert await manager.async_process_transcript(_call(5), "summary") == "One"
    [prompt] = _asked(process)
    assert "part 1" not in prompt


@pytest.mark.usefixtures("small_parts")
async def test_translation_is_joined_without_another_request(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    await _setup(hass, AGENT)
    process = _agents(hass, monkeypatch)
    process.side_effect = [_answer("One"), _answer("Two")]
    manager = hass.data[DOMAIN]["session_manager"]
    assert await manager.async_process_transcript(_call(15), "translate") == "One\nTwo"


@pytest.mark.usefixtures("small_parts")
async def test_missing_parts_are_named(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    await _setup(hass, AGENT)
    manager = hass.data[DOMAIN]["session_manager"]
    process = _agents(hass, monkeypatch)
    # 7 parts: 1, 2, 3 and the last one are read, 2 fails
    process.side_effect = [
        _answer("A1"),
        RuntimeError("private"),
        _answer("A3"),
        _answer("A7"),
        _answer("All"),
    ]
    result = await manager.async_process_transcript(_call(65), "minutes")
    skipped, failed, _, answer = result.split("\n")
    assert "3 of 7 parts were not evaluated (08:30–08:59)" in skipped
    assert "1 of 7 parts (08:10–08:19)" in failed
    assert answer == "All"
    assert process.await_count == 5

    process.side_effect = RuntimeError("private")
    with pytest.raises(HomeAssistantError) as error:
        await manager.async_process_transcript(_call(15), "summary")
    assert error.value.translation_key == "ai_analysis_failed"


@pytest.mark.usefixtures("small_parts")
@pytest.mark.parametrize("merge", [RuntimeError("private"), None])
async def test_unmerged_results_are_kept(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, merge: Exception | None
) -> None:
    await _setup(hass, AGENT)
    process = _agents(hass, monkeypatch)
    second = "A2" if merge else "A2" + "z" * 1000
    process.side_effect = [_answer("A1"), _answer(second), merge]
    manager = hass.data[DOMAIN]["session_manager"]
    result = await manager.async_process_transcript(_call(15), "summary")
    assert "could not be merged" in result
    assert result.endswith(f"Part 1 of 2:\nA1\n\nPart 2 of 2:\n{second}")


@pytest.mark.usefixtures("small_parts")
async def test_automatic_summary_with_own_prompt(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    await _setup(hass, AGENT, summary_enabled=True)
    manager = hass.data[DOMAIN]["session_manager"]
    process = _agents(hass, monkeypatch)
    for own_prompt in ("Before {transcript} after", "Only the prompt"):
        manager.ai_prompt = own_prompt
        process.reset_mock()
        process.side_effect = [
            _answer("A1"),
            _answer("Sorry, I had a problem talking to the model"),
            _answer("A3"),
            _answer("All"),
        ]
        summary = await manager.async_generate_call_summary(_call(25))
        assert summary.endswith("\n\nAll")
        assert "1 of 3 parts" in summary
        assert manager.last_call_summary["summary"] == summary
        assert all(
            prompt.startswith(own_prompt.split("{")[0]) for prompt in _asked(process)
        )
    process.reset_mock()
    process.side_effect = [_answer("Short")]
    assert await manager.async_generate_call_summary("Mia: Hello") == "Short"
    assert _asked(process) == ["Only the prompt\n\nMia: Hello"]
    await hass.async_block_till_done()


@pytest.mark.usefixtures("small_parts")
async def test_brainstorm_collects_from_every_part(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    await _setup(hass, AGENT)
    process = _agents(hass, monkeypatch)
    monkeypatch.setattr(brainstorm_bridge, "available", lambda _: True)
    monkeypatch.setattr(brainstorm_bridge, "categories", lambda _: ["Home"])

    def found(*texts: str) -> conversation.ConversationResult:
        entries: list[dict[str, Any]] = [{"text": t, "kind": "task"} for t in texts]
        return _answer(json.dumps(entries))

    process.side_effect = [found("Milk", "Bread"), _answer("no list"), found("Milk")]
    manager = hass.data[DOMAIN]["session_manager"]
    data = await manager.async_brainstorm_extract(_call(25))
    assert [item["text"] for item in data["items"]] == ["Milk", "Bread"]
    assert "1 of 3 parts (08:10–08:19)" in data["incomplete"]

    process.side_effect = [found(*(f"Task {n}" for n in range(45)))]
    data = await manager.async_brainstorm_extract(_call(5))
    assert len(data["items"]) == brainstorm_bridge.MAX_ITEMS
    assert "first 40" in data["incomplete"]

    with pytest.raises(HomeAssistantError) as error:
        await manager.async_brainstorm_extract("\n" * 1200)
    assert error.value.translation_key == "transcript_empty"

    process.side_effect = [_answer("no list")] * 2
    with pytest.raises(HomeAssistantError) as error:
        await manager.async_brainstorm_extract(_call(15))
    assert error.value.translation_key == "ai_no_list"
