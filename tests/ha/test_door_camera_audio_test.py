"""Tests for the chatassistant.door_camera_audio_test admin service."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from contextlib import asynccontextmanager
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, MockUser
from test_camera_talk import FakeWire
from test_live_doorbell import _setup

from custom_components.chatassistant import camera_talk, door_camera_audio
from custom_components.chatassistant.const import CONF_CAMERAS, DOMAIN
from custom_components.chatassistant.door_camera_audio import CameraAudioMetrics
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import (
    HomeAssistantError,
    ServiceValidationError,
    Unauthorized,
)
from homeassistant.helpers import entity_registry as er

CAMERA_ENTITY = "camera.demo_door_view"


@pytest.fixture(autouse=True)
def camera_lookup(hass: HomeAssistant) -> Iterator[None]:
    """Provide the camera entity channel lookup for Reolink tests."""
    hass.config.components.add("camera")
    hass.data["camera"] = SimpleNamespace(
        get_entity=lambda _: SimpleNamespace(_channel=0)
    )
    yield
    for entry in hass.config_entries.async_entries("reolink"):
        entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def _setup_camera(
    hass: HomeAssistant,
    *,
    talk_pipeline: str = "cam_pipe",
    with_talk_entity: bool = True,
) -> tuple[MockConfigEntry, str, Any]:
    entry = MockConfigEntry(domain="reolink", state=ConfigEntryState.LOADED)
    entry.add_to_hass(hass)
    entry.runtime_data = SimpleNamespace(
        host=SimpleNamespace(api=SimpleNamespace(baichuan=FakeWire()))
    )
    talk_entity = (
        er.async_get(hass)
        .async_get_or_create("camera", "reolink", "demo_door_talk", config_entry=entry)
        .entity_id
    )
    cam: dict[str, str] = {
        "id": "door_cam",
        "camera_entity": CAMERA_ENTITY,
        "talk_pipeline": talk_pipeline,
    }
    if with_talk_entity:
        cam["talk_entity"] = talk_entity
    await _setup(hass, **{CONF_CAMERAS: [cam]})
    manager = hass.data[DOMAIN]["session_manager"]
    return entry, talk_entity, manager


async def test_three_measurements_and_median(hass: HomeAssistant) -> None:
    """Default repeat=3 synthesizes once, opens once, sleeps ~1s, and returns medians."""
    hass.config.language = "de"
    entry, talk_entity, manager = await _setup_camera(hass)
    metrics = [
        CameraAudioMetrics(0.414, 0.314, 0.126, 0.151, 0.0001, 0.003, 0.002, 0.0015, 4),
        CameraAudioMetrics(
            0.414, 0.354, 0.146, 0.171, 0.0001, 0.004, 0.0025, 0.0015, 5
        ),
        CameraAudioMetrics(0.414, 0.394, 0.186, 0.191, 0.0001, 0.005, 0.003, 0.0015, 6),
    ]
    opened: list[tuple[str, str | None]] = []
    sleeps: list[float] = []

    @asynccontextmanager
    async def fake_open(
        _hass: HomeAssistant, cam_entity: str, *, talk_entity: str | None = None
    ) -> Any:
        opened.append((cam_entity, talk_entity))
        yield SimpleNamespace(measure=AsyncMock(side_effect=metrics))

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    with (
        patch.object(
            camera_talk, "synthesize", AsyncMock(return_value=b"wav")
        ) as synth,
        patch.object(door_camera_audio, "open_camera_audio", side_effect=fake_open),
        patch.object(asyncio, "sleep", side_effect=fake_sleep),
    ):
        result = await hass.services.async_call(
            DOMAIN,
            "door_camera_audio_test",
            {"camera_entity": CAMERA_ENTITY},
            blocking=True,
            return_response=True,
        )

    synth.assert_awaited_once_with(hass, "Dies ist ein kurzer Sprachtest.", "cam_pipe")
    assert opened == [(CAMERA_ENTITY, talk_entity)]
    assert sleeps == [1.0, 1.0]
    assert result == {
        "stream_start_s": 0.41,
        "measurements": [
            {
                "time_to_first_audio_s": 0.15,
                "stream_delay_s": 0.31,
                "echo_tail_s": 0.13,
                "ambient_rms": 0.0001,
                "speaking_peak_rms": 0.003,
                "post_speak_peak_rms": 0.002,
                "threshold_rms": 0.0015,
                "speaking_chunks": 4,
                "expected_duration_s": 0.0,
                "packet_wait_median_s": 0.0,
                "packet_wait_max_s": 0.0,
                "ring_overflowed": False,
            },
            {
                "time_to_first_audio_s": 0.17,
                "stream_delay_s": 0.35,
                "echo_tail_s": 0.15,
                "ambient_rms": 0.0001,
                "speaking_peak_rms": 0.004,
                "post_speak_peak_rms": 0.0025,
                "threshold_rms": 0.0015,
                "speaking_chunks": 5,
                "expected_duration_s": 0.0,
                "packet_wait_median_s": 0.0,
                "packet_wait_max_s": 0.0,
                "ring_overflowed": False,
            },
            {
                "time_to_first_audio_s": 0.19,
                "stream_delay_s": 0.39,
                "echo_tail_s": 0.19,
                "ambient_rms": 0.0001,
                "speaking_peak_rms": 0.005,
                "post_speak_peak_rms": 0.003,
                "threshold_rms": 0.0015,
                "speaking_chunks": 6,
                "expected_duration_s": 0.0,
                "packet_wait_median_s": 0.0,
                "packet_wait_max_s": 0.0,
                "ring_overflowed": False,
            },
        ],
        "median": {
            "time_to_first_audio_s": 0.17,
            "stream_delay_s": 0.35,
            "echo_tail_s": 0.15,
        },
    }
    assert (entry.entry_id, 0) not in manager.camera_talks
    assert not manager.doorbells.dialog_tasks
    assert not manager.doorbells.listeners


async def test_partial_none_values_excluded_from_median(hass: HomeAssistant) -> None:
    """Unmeasured None values stay null and are excluded from the median."""
    await _setup_camera(hass, talk_pipeline="")
    metrics = [
        CameraAudioMetrics(0.5, 0.2, None, 0.1),
        CameraAudioMetrics(0.5, None, None, 0.2),
        CameraAudioMetrics(0.5, 0.4, None, 0.3),
    ]

    @asynccontextmanager
    async def fake_open(
        _hass: HomeAssistant, _cam: str, *, talk_entity: str | None = None
    ) -> Any:
        yield SimpleNamespace(measure=AsyncMock(side_effect=metrics))

    with (
        patch.object(camera_talk, "synthesize", AsyncMock(return_value=b"wav")),
        patch.object(door_camera_audio, "open_camera_audio", side_effect=fake_open),
        patch.object(asyncio, "sleep", AsyncMock()),
    ):
        result = await hass.services.async_call(
            DOMAIN,
            "door_camera_audio_test",
            {"camera_entity": CAMERA_ENTITY, "text": "Hallo", "repeat": 3},
            blocking=True,
            return_response=True,
        )

    assert result["measurements"][1]["stream_delay_s"] is None
    assert result["median"] == {
        "time_to_first_audio_s": 0.2,
        "stream_delay_s": 0.3,
        "echo_tail_s": None,
    }


async def test_non_admin_rejected(
    hass: HomeAssistant, hass_read_only_user: MockUser
) -> None:
    """Non-admin users are rejected even on a response-only service."""
    await _setup_camera(hass)
    with pytest.raises(Unauthorized):
        await hass.services.async_call(
            DOMAIN,
            "door_camera_audio_test",
            {"camera_entity": CAMERA_ENTITY},
            blocking=True,
            context=Context(user_id=hass_read_only_user.id),
            return_response=True,
        )


async def test_unknown_camera_rejected(hass: HomeAssistant) -> None:
    """An unconfigured or unloaded camera raises ServiceValidationError."""
    entry, _, _ = await _setup_camera(hass)
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(
            DOMAIN,
            "door_camera_audio_test",
            {"camera_entity": "camera.unknown"},
            blocking=True,
            return_response=True,
        )
    assert err.value.translation_key == "camera_audio_unknown"

    entry.mock_state(hass, ConfigEntryState.NOT_LOADED)
    with pytest.raises(ServiceValidationError) as err2:
        await hass.services.async_call(
            DOMAIN,
            "door_camera_audio_test",
            {"camera_entity": CAMERA_ENTITY},
            blocking=True,
            return_response=True,
        )
    assert err2.value.translation_key == "camera_audio_unknown"


async def test_busy_camera_and_lock_during_probe(hass: HomeAssistant) -> None:
    """Active visit, dialog, or camera talk blocks the probe; probe locks camera."""
    entry, _, manager = await _setup_camera(hass)
    doors = manager.doorbells

    doors.visit = object()
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(
            DOMAIN,
            "door_camera_audio_test",
            {"camera_entity": CAMERA_ENTITY},
            blocking=True,
            return_response=True,
        )
    assert err.value.translation_key == "camera_audio_busy"
    doors.visit = None

    started = asyncio.Event()
    release = asyncio.Event()

    @asynccontextmanager
    async def blocking_open(
        _hass: HomeAssistant, _cam: str, *, talk_entity: str | None = None
    ) -> Any:
        started.set()
        await release.wait()
        yield SimpleNamespace(
            measure=AsyncMock(return_value=CameraAudioMetrics(0.1, 0.2, 0.1, 0.1))
        )

    with (
        patch.object(camera_talk, "synthesize", AsyncMock(return_value=b"wav")),
        patch.object(door_camera_audio, "open_camera_audio", side_effect=blocking_open),
    ):
        task = asyncio.create_task(
            hass.services.async_call(
                DOMAIN,
                "door_camera_audio_test",
                {"camera_entity": CAMERA_ENTITY, "repeat": 1},
                blocking=True,
                return_response=True,
            )
        )
        await started.wait()
        assert (entry.entry_id, 0) in manager.camera_talks
        with pytest.raises(ServiceValidationError) as busy_err:
            await hass.services.async_call(
                DOMAIN,
                "door_camera_audio_test",
                {"camera_entity": CAMERA_ENTITY, "repeat": 1},
                blocking=True,
                return_response=True,
            )
        assert busy_err.value.translation_key == "camera_audio_busy"
        release.set()
        await task


async def test_failure_hides_confidential_details(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """Stream/TTS failures expose only the exception type, never URLs or secrets."""
    await _setup_camera(hass)
    secret_url = "rtsp://camuser:supersecret@192.0.2.10:554/sub"

    with (
        patch.object(
            camera_talk, "synthesize", AsyncMock(side_effect=RuntimeError(secret_url))
        ),
        pytest.raises(HomeAssistantError) as err,
    ):
        await hass.services.async_call(
            DOMAIN,
            "door_camera_audio_test",
            {"camera_entity": CAMERA_ENTITY, "repeat": 1},
            blocking=True,
            return_response=True,
        )
    assert err.value.translation_key == "camera_audio_test_failed"
    assert err.value.translation_placeholders == {"error": "RuntimeError"}
    assert "supersecret" not in caplog.text
    assert "192.0.2.10" not in caplog.text


async def test_unload_cancels_and_cleans_up(hass: HomeAssistant) -> None:
    """Unloading the Reolink entry cancels the running probe and clears locks."""
    entry, _, manager = await _setup_camera(hass)
    started = asyncio.Event()

    @asynccontextmanager
    async def hanging_open(
        _hass: HomeAssistant, _cam: str, *, talk_entity: str | None = None
    ) -> Any:
        started.set()
        await asyncio.sleep(60)
        yield SimpleNamespace()

    with (
        patch.object(camera_talk, "synthesize", AsyncMock(return_value=b"wav")),
        patch.object(door_camera_audio, "open_camera_audio", side_effect=hanging_open),
    ):
        task = asyncio.create_task(
            hass.services.async_call(
                DOMAIN,
                "door_camera_audio_test",
                {"camera_entity": CAMERA_ENTITY, "repeat": 1},
                blocking=True,
                return_response=True,
            )
        )
        await started.wait()
        entry.mock_state(hass, ConfigEntryState.UNLOAD_IN_PROGRESS)
        with pytest.raises(asyncio.CancelledError):
            await task

    assert (entry.entry_id, 0) not in manager.camera_talks
    assert not manager.doorbells.dialog_tasks
    assert not manager.doorbells.listeners
