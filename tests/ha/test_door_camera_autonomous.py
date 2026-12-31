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
    CameraUnavailableError,
    MissingAudioTrackError,
)
from custom_components.chatassistant.door_flow import valid_assistant
from homeassistant.core import HomeAssistant


def test_valid_assistant_eufy_and_camera() -> None:
    """Eufy requires WS URL + serial; cameras with empty url/serial require audio check."""
    pipelines = ["p1"]
    assert valid_assistant(
        {"url": "ws://example.invalid", "serial": "abc", "pipeline": "p1"},
        pipelines,
    )
    assert not registry.is_eufy_settings(
        {"url": "", "serial": "", "camera_entity": "camera.front"}
    )
    assert not valid_assistant(
        {"url": "", "serial": "", "camera_entity": "camera.front", "pipeline": "p1"},
        pipelines,
    )
    assert valid_assistant(
        {
            "url": "",
            "serial": "",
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


async def test_check_door_audio_refuses_missing_track_speaker_and_errors(
    hass: HomeAssistant,
) -> None:
    """Setup check refuses missing track/speaker and shields unexpected errors."""
    with patch.object(
        registry,
        "capabilities_for",
        return_value=AudioCapabilities(can_hear=False, can_speak=True),
    ):
        res = await registry.check_door_audio(
            hass,
            {"url": "", "serial": "", "camera_entity": "camera.front"},
            pipeline="p1",
        )
        assert not res.ok
        assert res.error_key == "dialog_no_audio_track"

    with patch.object(
        registry,
        "capabilities_for",
        return_value=AudioCapabilities(can_hear=True, can_speak=False),
    ):
        res = await registry.check_door_audio(
            hass,
            {"url": "", "serial": "", "camera_entity": "camera.front"},
            pipeline="p1",
        )
        assert not res.ok
        assert res.error_key == "dialog_no_speaker"

    with (
        patch.object(
            registry,
            "capabilities_for",
            return_value=AudioCapabilities(can_hear=True, can_speak=True),
        ),
        patch.object(
            registry.camera_talk,
            "synthesize",
            AsyncMock(side_effect=RuntimeError("tts boom")),
        ),
    ):
        res = await registry.check_door_audio(
            hass,
            {"url": "", "serial": "", "camera_entity": "camera.front"},
            pipeline="p1",
        )
        assert not res.ok
        assert res.error_key == "dialog_audio_check_failed"


async def test_probe_listener_refuses_unheard_sentence(hass: HomeAssistant) -> None:
    """_probe_listener refuses when the test sentence was not heard or too loud."""
    probe_fn: Any = registry._probe_listener
    fake_listener = SimpleNamespace(
        sample_ambient_rms=AsyncMock(return_value=0.0001),
        consume_ring_overflowed=MagicMock(return_value=False),
        set_playing=MagicMock(),
        camera_threshold=MagicMock(return_value=0.0015),
        next_chunk=AsyncMock(side_effect=TimeoutError),
    )
    fake_speaker = SimpleNamespace(
        play=AsyncMock(side_effect=lambda _a, started: started()),
        last_ended_at=0.0,
        last_expected_duration_s=1.0,
    )
    res = await probe_fn(fake_listener, fake_speaker, b"wav")
    assert not res.ok
    assert res.error_key == "dialog_not_heard"

    loud_listener = SimpleNamespace(
        sample_ambient_rms=AsyncMock(return_value=0.5),
        consume_ring_overflowed=MagicMock(return_value=False),
        set_playing=MagicMock(),
        camera_threshold=MagicMock(return_value=0.01),
        next_chunk=AsyncMock(side_effect=TimeoutError),
    )
    res_loud = await probe_fn(loud_listener, fake_speaker, b"wav")
    assert not res_loud.ok
    assert res_loud.error_key == "dialog_too_loud"


async def test_camera_open_door_audio_uses_saved_delays_not_eufy(
    hass: HomeAssistant,
) -> None:
    """Empty url/serial opens StreamAudioListener with stored delays, never Eufy."""
    opened_delays: list[tuple[float, float]] = []

    @asynccontextmanager
    async def fake_listener(
        _hass: HomeAssistant,
        _cam: str,
        *,
        echo_tail_s: float = 0.4,
        stream_delay_s: float = 0.5,
        **_kw: object,
    ) -> AsyncIterator[Any]:
        opened_delays.append((stream_delay_s, echo_tail_s))
        yield MagicMock()

    with (
        patch.object(registry, "_build_speaker", return_value=(MagicMock(), None)),
        patch.object(registry, "open_stream_listener", side_effect=fake_listener),
    ):
        async with registry.open_door_audio(
            hass,
            {
                "url": "",
                "serial": "",
                "camera_entity": "camera.front",
                "stream_delay_s": 1.85,
                "echo_tail_s": 0.45,
            },
        ) as pair:
            assert isinstance(pair, registry.DoorAudioPair)
    assert opened_delays == [(1.85, 0.45)]


async def test_autonomous_visit_failure_falls_back_to_normal_ringing(
    hass: HomeAssistant,
) -> None:
    """If camera audio fails during an autonomous visit, ringing still fires."""
    from custom_components.chatassistant import doorbell
    from custom_components.chatassistant.door import dialog as _dialog

    events: list[dict[str, Any]] = []
    hass.bus.async_listen(
        doorbell.EVENT_DOORBELL, lambda ev: events.append(dict(ev.data))
    )
    profile = doorbell.DoorbellProfile.from_dict(
        {
            "id": "cam1",
            "enabled": True,
            "name": "Front",
            "trigger": {"entity_id": "binary_sensor.ring", "kind": "state"},
            "live": {"camera_entity": "camera.front"},
            "assistant": {
                "mode": "autonomous",
                "url": "",
                "serial": "",
                "pipeline": "p1",
                "audio_check_passed": True,
            },
        }
    )
    deliver = MagicMock(return_value=1)
    manager = doorbell.DoorbellManager(hass, deliver)
    manager._profiles = [profile]

    with patch.object(
        _dialog,
        "open_audio",
        side_effect=CameraUnavailableError("mic lost"),
    ):
        manager._ring(profile, {"event_id": "ev1"}, test=False)
        await hass.async_block_till_done()

    deliver.assert_called_once()
    assert len(events) == 1
    assert events[0]["action"] == "ring"
    assert events[0]["camera_entity"] == "camera.front"
    assert manager.dialog is None


async def test_dialog_run_through_real_open_door_audio(
    hass: HomeAssistant,
) -> None:
    """Complete Dialog.run() passes through real open_door_audio for Eufy and camera."""
    from collections import defaultdict

    from custom_components.chatassistant import door_audio, door_dialog, doorbell
    from custom_components.chatassistant.door import dialog as _dialog

    pipeline = SimpleNamespace(
        id="p1",
        language="en",
        tts_engine="tts.test",
        tts_language="en",
        tts_voice=None,
        stt_engine="stt.test",
        stt_language="en",
    )
    speaker_entity = MagicMock()
    speaker_entity.async_get_tts_audio = AsyncMock(return_value=("wav", b"tts"))
    vocab: dict[str, str] = defaultdict(lambda: "Prompt")
    vocab["title"] = "Door"

    class _FakeAudio:
        async def play(self, _audio: bytes, started: Any) -> None:
            started()

        async def listen(self, _seconds: int) -> tuple[bytes, float]:
            return b"\x01\x00" * 160, 1.0

    for kind in ("eufy", "camera"):
        assistant: dict[str, Any] = (
            {
                "mode": "autonomous",
                "url": "ws://example.invalid",
                "serial": "s1",
                "pipeline": "p1",
            }
            if kind == "eufy"
            else {
                "mode": "autonomous",
                "url": "",
                "serial": "",
                "pipeline": "p1",
                "audio_check_passed": True,
                "stream_delay_s": 1.2,
                "echo_tail_s": 0.3,
            }
        )
        profile = doorbell.DoorbellProfile.from_dict(
            {
                "id": f"p_{kind}",
                "enabled": True,
                "name": "Front",
                "trigger": {"entity_id": "binary_sensor.ring", "kind": "state"},
                "live": {"camera_entity": "camera.front"},
                "assistant": assistant,
            }
        )
        manager = doorbell.DoorbellManager(hass, MagicMock(return_value=1))
        visit = doorbell.DoorVisit(manager, profile, f"ev_{kind}")
        visit.stop = MagicMock(wraps=visit.stop)
        manager.visit = visit
        dialog = door_dialog.Dialog(visit)
        manager.dialog = dialog

        @asynccontextmanager
        async def fake_eufy(*_a: Any, **_kw: Any) -> AsyncIterator[Any]:
            yield _FakeAudio()

        @asynccontextmanager
        async def fake_listener(*_a: Any, **_kw: Any) -> AsyncIterator[Any]:
            yield SimpleNamespace(
                set_playing=MagicMock(),
                listen=AsyncMock(return_value=(b"\x01\x00" * 160, 1.0)),
            )

        with (
            patch.object(_dialog, "get_pipeline", return_value=pipeline),
            patch.object(_dialog, "vocabulary", AsyncMock(return_value=vocab)),
            patch.object(_dialog, "get_speaker", return_value=speaker_entity),
            patch.object(_dialog, "Transcriber") as transcriber,
            patch.object(door_audio, "encode", AsyncMock(return_value=[b"f"])),
            patch.object(
                registry, "open_eufy_audio", side_effect=fake_eufy
            ) as eufy_ctx,
            patch.object(registry, "_build_speaker", return_value=(_FakeAudio(), None)),
            patch.object(
                registry, "open_stream_listener", side_effect=fake_listener
            ) as stream_ctx,
        ):
            transcriber.return_value.async_transcribe_stream = AsyncMock(
                return_value="No"
            )
            await dialog.run()
            if kind == "eufy":
                eufy_ctx.assert_called_once()
                stream_ctx.assert_not_called()
            else:
                stream_ctx.assert_called_once()
                eufy_ctx.assert_not_called()
            visit.stop.assert_called_once_with("ended")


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
