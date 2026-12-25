from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

import pytest

from custom_components.chatassistant import long_transcripts, transcripts as files
from custom_components.chatassistant.session import transcript_manager as tm
from homeassistant.exceptions import HomeAssistantError


def test_pruning_and_unlink_failures(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    hass = Mock()
    directory = tmp_path / "calls"
    hass.config.path.return_value = str(directory)
    monkeypatch.setattr(files, "TRANSCRIPT_MAX_FILES", 1)
    assert files.clear_transcripts(hass) == 0
    assert not files.delete_transcript(hass, "bad")
    old = files.save_transcript(hass, "old")
    os.utime(directory / old, (1, 1))
    with patch.object(Path, "unlink", side_effect=PermissionError):
        new = files.save_transcript(hass, "new")
        assert not files.delete_transcript(hass, old)
        assert not files.prune_transcripts(hass, 1)
        assert files.clear_transcripts(hass) == 0
    assert files.prune_transcripts(hass, 0) == [old]
    assert files.read_transcript(hass, new) == "new"


async def test_disabled_and_failed_saves() -> None:
    mgr = Mock(save_transcripts=False)
    coordinator = tm.TranscriptCoordinator(mgr)
    assert not await coordinator.async_save_external_transcript("desk", "peer", [])
    assert await coordinator.async_save_test_transcript("desk", []) is None
    mgr.save_transcripts = True
    assert await coordinator.async_save_test_transcript("desk", [{"text": " "}]) is None
    mgr.hass.async_add_executor_job = AsyncMock(side_effect=OSError)
    assert (
        await coordinator._async_save_transcript([], {"desk"}, "peer", "title", set())
        is None
    )
    mgr.send_to_station.assert_not_called()
    mgr.get_station.side_effect = [None, Mock(conference_id=None, current_peer_id=None)]
    for _ in range(2):
        assert coordinator.forward_transcript_consent("desk", "request") == 0


@pytest.mark.usefixtures("german_texts")
async def test_analysis_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    mgr = Mock(ai_vocabulary=[])
    coordinator = tm.TranscriptCoordinator(mgr)
    with pytest.raises(HomeAssistantError) as err:
        await coordinator.async_process_transcript(" ", "custom")
    assert err.value.translation_key == "transcript_empty"
    analyze = AsyncMock(return_value=" ok ")
    monkeypatch.setattr(long_transcripts, "async_analyze_transcript", analyze)
    assert (
        await coordinator.async_process_transcript("abc123xyz", "custom", "test")
        == "ok"
    )
    assert analyze.call_args.args[2].endswith("\nabc123xyz")
    analyze.assert_awaited_once()
    monkeypatch.setattr(tm.brainstorm_bridge, "available", lambda hass: False)
    with pytest.raises(HomeAssistantError) as err:
        await coordinator.async_brainstorm_extract("test")
    assert err.value.translation_key == "brainstorm_missing"
    monkeypatch.setattr(
        tm.brainstorm_bridge,
        "privacy_enabled",
        Mock(side_effect=RuntimeError("secret")),
    )
    await coordinator._async_suggest_brainstorm("test", "text", set(), set())
    mgr.push.async_transcript_suggestions.assert_not_called()
