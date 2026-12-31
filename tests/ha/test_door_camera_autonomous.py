"""Tests for Step 3: autonomous mode for cameras via the door audio registry."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

from custom_components.chatassistant.door.audio import registry
from custom_components.chatassistant.door.audio.base import (
    AudioCapabilities,
    MissingAudioTrackError,
)
from custom_components.chatassistant.door_flow import valid_assistant
from homeassistant.core import HomeAssistant


def test_valid_assistant_eufy_and_camera() -> None:
    """Eufy requires WS URL + serial; cameras require a passed audio check."""
    pipelines = ["p1"]
    assert valid_assistant(
        {"url": "ws://example.invalid", "serial": "abc", "pipeline": "p1"},
        pipelines,
    )
    assert not valid_assistant(
        {"camera_entity": "camera.front", "pipeline": "p1"},
        pipelines,
    )
    assert valid_assistant(
        {
            "camera_entity": "camera.front",
            "pipeline": "p1",
            "audio_check_passed": True,
        },
        pipelines,
    )
    assert not valid_assistant(
        {
            "camera_entity": "camera.front",
            "pipeline": "other",
            "audio_check_passed": True,
        },
        pipelines,
    )


async def test_check_door_audio_refuses_missing_track_and_speaker(
    hass: HomeAssistant,
) -> None:
    """Setup check refuses autonomous mode when audio track or speaker is missing."""
    with patch.object(
        registry,
        "capabilities_for",
        return_value=AudioCapabilities(can_hear=False, can_speak=True),
    ):
        res = await registry.check_door_audio(
            hass, {"camera_entity": "camera.front"}, pipeline="p1"
        )
        assert not res.ok
        assert res.error_key == "dialog_no_audio_track"

    with patch.object(
        registry,
        "capabilities_for",
        return_value=AudioCapabilities(can_hear=True, can_speak=False),
    ):
        res = await registry.check_door_audio(
            hass, {"camera_entity": "camera.front"}, pipeline="p1"
        )
        assert not res.ok
        assert res.error_key == "dialog_no_speaker"


async def test_check_door_audio_refuses_high_delay_and_stretch(
    hass: HomeAssistant,
) -> None:
    """Setup check refuses mode when stream delay or speech stretching is too high."""
    fake_speaker = SimpleNamespace(
        play=AsyncMock(),
        last_ended_at=10.0,
        last_expected_duration_s=2.0,
    )

    @asynccontextmanager
    async def fake_listener_ctx(
        _hass: HomeAssistant, _cam: str, **_kw: object
    ) -> AsyncIterator[Any]:
        yield MagicMock()

    with (
        patch.object(
            registry,
            "capabilities_for",
            return_value=AudioCapabilities(can_hear=True, can_speak=True),
        ),
        patch(
            "custom_components.chatassistant.camera_talk.synthesize",
            AsyncMock(return_value=b"wav"),
        ),
        patch.object(registry, "_build_speaker", return_value=(fake_speaker, None)),
        patch.object(registry, "open_stream_listener", side_effect=fake_listener_ctx),
        patch.object(
            registry,
            "_probe_listener",
            AsyncMock(
                return_value=registry.AudioCheckResult(
                    ok=False, error_key="dialog_delay_too_high"
                )
            ),
        ),
    ):
        res = await registry.check_door_audio(
            hass, {"camera_entity": "camera.front"}, pipeline="p1"
        )
        assert not res.ok
        assert res.error_key == "dialog_delay_too_high"

    with (
        patch.object(
            registry,
            "capabilities_for",
            return_value=AudioCapabilities(can_hear=True, can_speak=True),
        ),
        patch(
            "custom_components.chatassistant.camera_talk.synthesize",
            AsyncMock(return_value=b"wav"),
        ),
        patch.object(registry, "_build_speaker", return_value=(fake_speaker, None)),
        patch.object(
            registry,
            "open_stream_listener",
            side_effect=MissingAudioTrackError("none"),
        ),
    ):
        res = await registry.check_door_audio(
            hass, {"camera_entity": "camera.front"}, pipeline="p1"
        )
        assert not res.ok
        assert res.error_key == "dialog_no_audio_track"


async def test_check_door_audio_passes_and_returns_delays(
    hass: HomeAssistant,
) -> None:
    """Passing check returns measured stream_delay_s and echo_tail_s."""
    fake_speaker = SimpleNamespace(
        play=AsyncMock(),
        last_ended_at=10.0,
        last_expected_duration_s=2.0,
    )

    @asynccontextmanager
    async def fake_listener_ctx(
        _hass: HomeAssistant, _cam: str, **_kw: object
    ) -> AsyncIterator[Any]:
        yield MagicMock()

    with (
        patch.object(
            registry,
            "capabilities_for",
            return_value=AudioCapabilities(can_hear=True, can_speak=True),
        ),
        patch(
            "custom_components.chatassistant.camera_talk.synthesize",
            AsyncMock(return_value=b"wav"),
        ),
        patch.object(registry, "_build_speaker", return_value=(fake_speaker, None)),
        patch.object(registry, "open_stream_listener", side_effect=fake_listener_ctx),
        patch.object(
            registry,
            "_probe_listener",
            AsyncMock(
                return_value=registry.AudioCheckResult(
                    ok=True, stream_delay_s=1.75, echo_tail_s=0.35
                )
            ),
        ),
    ):
        res = await registry.check_door_audio(
            hass, {"camera_entity": "camera.front"}, pipeline="p1"
        )
        assert res.ok
        assert res.stream_delay_s == 1.75
        assert res.echo_tail_s == 0.35
