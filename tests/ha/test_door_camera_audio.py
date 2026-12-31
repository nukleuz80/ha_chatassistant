"""Tests for Reolink camera door audio against simulated camera and ffmpeg."""

from __future__ import annotations

from array import array
import asyncio
from collections.abc import Iterator
from contextlib import asynccontextmanager
import math
import struct
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_camera_talk import FakeWire

from custom_components.chatassistant import camera_talk, door_camera_audio
from custom_components.chatassistant.door_audio import RATE, DoorAudio
from custom_components.chatassistant.door_camera_audio import (
    CameraAudioMetrics,
    CameraDoorAudio,
    CameraUnavailableError,
    MissingAudioTrackError,
    measure_camera_audio,
    open_camera_audio,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

CAMERA_ENTITY = "camera.demo_door"
STREAM_URL = "rtsp://camuser:supersecret@192.0.2.10:554/h264Preview_01_sub"


def _f32_chunk(amplitude: float, samples: int = 1024) -> bytes:
    """Build one mono f32le PCM chunk (1024 samples = 4096 bytes)."""
    return struct.pack(
        f"<{samples}f",
        *(amplitude * math.sin(i * 2 * math.pi * 440 / RATE) for i in range(samples)),
    )


def _silence_chunk(samples: int = 1024) -> bytes:
    return b"\x00" * (samples * 4)


class FakeSubprocess:
    """In-memory subprocess stand-in for ffmpeg stream decoding."""

    def __init__(
        self,
        chunks: list[bytes] | None = None,
        *,
        delay_s: float = 0.0,
        hang: bool = False,
        broken_stdin: bool = False,
        missing_pipes: bool = False,
        after_delay: tuple[float, list[bytes]] | None = None,
    ) -> None:
        self.returncode: int | None = None
        self.killed = False
        self.waited = False
        self.written_stdin = bytearray()
        self.hang = hang
        self.stdin: Any = (
            None
            if missing_pipes
            else SimpleNamespace(
                write=self._write_stdin,
                drain=self._drain_stdin,
                close=lambda: None,
            )
        )
        self._broken_stdin = broken_stdin
        self.stdout: asyncio.StreamReader | None = (
            None if missing_pipes else asyncio.StreamReader()
        )
        self._chunks = list(chunks or [])
        self._delay_s = delay_s
        self._after_delay = after_delay
        self._feeder: asyncio.Task[None] | None = None

    def _write_stdin(self, data: bytes) -> None:
        if self._broken_stdin:
            raise BrokenPipeError("broken")
        self.written_stdin.extend(data)

    async def _drain_stdin(self) -> None:
        if self._broken_stdin:
            raise BrokenPipeError("broken")
        if self._feeder is None and self.stdout is not None:
            self._feeder = asyncio.create_task(self._feed())

    async def _feed(self) -> None:
        assert self.stdout is not None
        try:
            if self._delay_s:
                await asyncio.sleep(self._delay_s)
            for chunk in self._chunks:
                self.stdout.feed_data(chunk)
                await asyncio.sleep(0.01)
            if self._after_delay is not None:
                wait_s, extra = self._after_delay
                await asyncio.sleep(wait_s)
                for chunk in extra:
                    self.stdout.feed_data(chunk)
                    await asyncio.sleep(0.01)
            if self.hang:
                while True:
                    self.stdout.feed_data(_silence_chunk())
                    await asyncio.sleep(0.01)
            else:
                self.stdout.feed_eof()
                if self.returncode is None:
                    self.returncode = 0
        except asyncio.CancelledError:
            pass

    def kill(self) -> None:
        self.killed = True
        if self._feeder is not None and not self._feeder.done():
            self._feeder.cancel()
        if self.returncode is None:
            self.returncode = -9

    async def wait(self) -> int:
        self.waited = True
        if self._feeder is not None:
            await asyncio.gather(self._feeder, return_exceptions=True)
        if self.returncode is None:
            self.returncode = 0
        return self.returncode


@pytest.fixture(autouse=True)
def camera_component(hass: HomeAssistant) -> Iterator[None]:
    """Provide the camera component and entity lookup for Reolink tests."""
    hass.config.components.add("camera")
    hass.data["camera"] = SimpleNamespace(
        get_entity=lambda _: SimpleNamespace(_channel=0)
    )
    yield
    for entry in hass.config_entries.async_entries("reolink"):
        entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def _register_camera(
    hass: HomeAssistant,
    wire: FakeWire,
    state: ConfigEntryState = ConfigEntryState.LOADED,
) -> tuple[MockConfigEntry, str]:
    entry = MockConfigEntry(domain="reolink", state=state)
    entry.add_to_hass(hass)
    entry.runtime_data = SimpleNamespace(
        host=SimpleNamespace(api=SimpleNamespace(baichuan=wire))
    )
    entity_id = (
        er.async_get(hass)
        .async_get_or_create("camera", "reolink", "demo_door_sub", config_entry=entry)
        .entity_id
    )
    return entry, entity_id


@asynccontextmanager
async def _fake_talk_ffmpeg(*_args: Any, **_kwargs: Any) -> Any:
    pcm = array("h", [500] * 2048).tobytes()
    yield SimpleNamespace(communicate=AsyncMock(return_value=(pcm, None)))


async def test_normal_play_and_listen_flow(hass: HomeAssistant) -> None:
    """Protocol DoorAudio: play speaks via CameraTalk, listen decodes HA stream."""
    wire = FakeWire()
    _, entity_id = await _register_camera(hass, wire)
    speech = [_f32_chunk(0.25) for _ in range(4)] + [
        _silence_chunk() for _ in range(12)
    ]
    captured_argv: list[tuple[Any, ...]] = []

    async def fake_exec(*args: Any, **_kwargs: Any) -> FakeSubprocess:
        captured_argv.append(args)
        return FakeSubprocess(speech)

    started_calls: list[bool] = []
    with (
        patch.object(
            door_camera_audio, "async_get_stream_source", return_value=STREAM_URL
        ),
        patch.object(camera_talk, "ffmpeg", side_effect=_fake_talk_ffmpeg),
        patch.object(camera_talk, "SENTENCE_LEAD_S", 0.01),
        patch.object(camera_talk, "LEAD_S", 0.01),
        patch.object(asyncio, "create_subprocess_exec", side_effect=fake_exec),
    ):
        async with open_camera_audio(
            hass, entity_id, echo_tail_s=0.0, stream_delay_s=0.0
        ) as channel:
            assert isinstance(channel, CameraDoorAudio)
            door_audio_proto: DoorAudio = channel
            await door_audio_proto.play(b"tts-wav", lambda: started_calls.append(True))
            assert started_calls == [True]
            assert wire.commands == [
                camera_talk.STOP,
                camera_talk.ABILITY,
                camera_talk.CONFIG,
                camera_talk.STOP,
            ]
            assert len(wire.blocks) == 2

            pcm, stamp = await door_audio_proto.listen(3)
            assert pcm
            assert len(pcm) % 2 == 0
            assert stamp > 0.0

    assert len(captured_argv) == 1
    argv_text = " ".join(str(part) for part in captured_argv[0])
    assert "supersecret" not in argv_text
    assert "camuser" not in argv_text
    assert "pipe:0" in argv_text


async def test_listen_zero_seconds_and_silence(hass: HomeAssistant) -> None:
    """Zero seconds skips ffmpeg; pure silence returns empty bytes and 0.0."""
    wire = FakeWire()
    _, entity_id = await _register_camera(hass, wire)
    silence = [_silence_chunk() for _ in range(4)]

    with (
        patch.object(
            door_camera_audio, "async_get_stream_source", return_value=STREAM_URL
        ),
        patch.object(
            asyncio,
            "create_subprocess_exec",
            return_value=FakeSubprocess(silence, hang=True),
        ),
    ):
        async with open_camera_audio(hass, entity_id) as channel:
            assert await channel.listen(0) == (b"", 0.0)
            assert await channel.listen(1) == (b"", 0.0)


async def test_echo_window_discards_self_audio(hass: HomeAssistant) -> None:
    """Audio arriving before echo_tail + stream_delay is discarded."""
    wire = FakeWire()
    _, entity_id = await _register_camera(hass, wire)
    # Loud echo chunks arrive right away, followed by silence once window opens.
    chunks = [_f32_chunk(0.5) for _ in range(3)] + [_silence_chunk() for _ in range(6)]
    proc = FakeSubprocess(chunks, hang=True)

    with (
        patch.object(
            door_camera_audio, "async_get_stream_source", return_value=STREAM_URL
        ),
        patch.object(camera_talk, "ffmpeg", side_effect=_fake_talk_ffmpeg),
        patch.object(camera_talk, "SENTENCE_LEAD_S", 0.01),
        patch.object(camera_talk, "LEAD_S", 0.01),
        patch.object(asyncio, "create_subprocess_exec", return_value=proc),
    ):
        async with open_camera_audio(
            hass, entity_id, echo_tail_s=0.2, stream_delay_s=0.2
        ) as channel:
            await channel.play(b"tts-wav", lambda: None)
            pcm, stamp = await channel.listen(1)
            assert pcm == b""
            assert stamp == 0.0
    assert proc.killed
    assert proc.waited


async def test_echo_window_keeps_visitor_after_tail(hass: HomeAssistant) -> None:
    """Visitor speech arriving after echo_tail + stream_delay is captured."""
    wire = FakeWire()
    _, entity_id = await _register_camera(hass, wire)
    # First 2 chunks are echo, then 0.25s pause (>0.2s window), then visitor speech.
    echo = [_f32_chunk(0.5) for _ in range(2)]
    visitor = [_f32_chunk(0.3) for _ in range(4)] + [
        _silence_chunk() for _ in range(12)
    ]
    proc = FakeSubprocess(echo, hang=True, after_delay=(0.25, visitor))

    with (
        patch.object(
            door_camera_audio, "async_get_stream_source", return_value=STREAM_URL
        ),
        patch.object(camera_talk, "ffmpeg", side_effect=_fake_talk_ffmpeg),
        patch.object(camera_talk, "SENTENCE_LEAD_S", 0.01),
        patch.object(camera_talk, "LEAD_S", 0.01),
        patch.object(asyncio, "create_subprocess_exec", return_value=proc),
    ):
        async with open_camera_audio(
            hass, entity_id, echo_tail_s=0.1, stream_delay_s=0.1
        ) as channel:
            await channel.play(b"tts-wav", lambda: None)
            pcm, stamp = await channel.listen(2)
            assert pcm
            assert stamp > 0.0


async def test_measure_returns_numbers_without_saving(hass: HomeAssistant) -> None:
    """Developer probe returns numeric latencies and never saves audio."""
    wire = FakeWire()
    _, entity_id = await _register_camera(hass, wire)
    proc = FakeSubprocess([_f32_chunk(0.1)], delay_s=0.02)

    with (
        patch.object(
            door_camera_audio, "async_get_stream_source", return_value=STREAM_URL
        ),
        patch.object(camera_talk, "ffmpeg", side_effect=_fake_talk_ffmpeg),
        patch.object(camera_talk, "SENTENCE_LEAD_S", 0.01),
        patch.object(camera_talk, "LEAD_S", 0.01),
        patch.object(asyncio, "create_subprocess_exec", return_value=proc),
    ):
        metrics = await measure_camera_audio(
            hass, entity_id, b"tts-wav", echo_tail_s=0.35, stream_delay_s=0.25
        )

    assert isinstance(metrics, CameraAudioMetrics)
    assert metrics.time_to_first_audio_s >= 0.0
    assert metrics.stream_delay_s >= 0.01
    assert metrics.echo_tail_s == 0.35
    assert proc.killed
    assert proc.waited


async def test_cancel_during_play_and_listen_cleans_up(hass: HomeAssistant) -> None:
    """Cancellation during play or listen stops CameraTalk and kills ffmpeg."""
    wire = FakeWire()
    _, entity_id = await _register_camera(hass, wire)

    async def slow_send(
        cmd_id: int, channel: int | None = None, *, body: str = ""
    ) -> str:
        if cmd_id == camera_talk.CONFIG:
            await asyncio.sleep(10)
        return await FakeWire.send(wire, cmd_id, channel, body=body)

    wire.send = slow_send  # type: ignore[method-assign]
    with patch.object(
        door_camera_audio, "async_get_stream_source", return_value=STREAM_URL
    ):
        async with open_camera_audio(hass, entity_id) as channel:
            play_task = asyncio.create_task(channel.play(b"tts-wav", lambda: None))
            await asyncio.sleep(0.02)
            play_task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await play_task
            assert wire.commands[-1] == camera_talk.STOP

    proc = FakeSubprocess(hang=True)
    wire2 = FakeWire()
    _, entity_id2 = await _register_camera(hass, wire2)
    with (
        patch.object(
            door_camera_audio, "async_get_stream_source", return_value=STREAM_URL
        ),
        patch.object(asyncio, "create_subprocess_exec", return_value=proc),
    ):
        async with open_camera_audio(hass, entity_id2) as channel:
            listen_task = asyncio.create_task(channel.listen(5))
            await asyncio.sleep(0.03)
            listen_task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await listen_task
    assert proc.killed
    assert proc.waited


async def test_missing_audio_track_raises_and_cleans_up(hass: HomeAssistant) -> None:
    """An RTSP stream with no audio track raises MissingAudioTrackError."""
    wire = FakeWire()
    _, entity_id = await _register_camera(hass, wire)
    proc = FakeSubprocess(chunks=[])

    with (
        patch.object(
            door_camera_audio, "async_get_stream_source", return_value=STREAM_URL
        ),
        patch.object(asyncio, "create_subprocess_exec", return_value=proc),
    ):
        async with open_camera_audio(hass, entity_id) as channel:
            with pytest.raises(MissingAudioTrackError):
                await channel.listen(2)
    assert proc.returncode == 0


async def test_camera_failures_and_reload(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """Unload, missing stream, mid-stream drop, and talk faults fail cleanly."""
    wire = FakeWire()
    entry, entity_id = await _register_camera(hass, wire)

    # Unloaded entry cannot open
    entry.mock_state(hass, ConfigEntryState.NOT_LOADED)
    with pytest.raises(CameraUnavailableError):
        async with open_camera_audio(hass, entity_id):
            pass

    entry.mock_state(hass, ConfigEntryState.LOADED)
    # Stream source errors never leak credentials into logs
    with (
        patch.object(
            door_camera_audio,
            "async_get_stream_source",
            side_effect=RuntimeError(STREAM_URL),
        ),
        pytest.raises(CameraUnavailableError),
    ):
        async with open_camera_audio(hass, entity_id):
            pass
    assert "supersecret" not in caplog.text
    assert "camuser" not in caplog.text

    # Stream drop mid-listen cleans up ffmpeg
    proc = FakeSubprocess([_f32_chunk(0.2)])
    with (
        patch.object(
            door_camera_audio, "async_get_stream_source", return_value=STREAM_URL
        ),
        patch.object(asyncio, "create_subprocess_exec", return_value=proc),
    ):
        async with open_camera_audio(
            hass, entity_id, echo_tail_s=0.0, stream_delay_s=0.0
        ) as channel:
            with pytest.raises(CameraUnavailableError):
                await channel.listen(2)
    assert proc.returncode == 0

    # Entry unload mid-dialog blocks further play/listen
    with patch.object(
        door_camera_audio, "async_get_stream_source", return_value=STREAM_URL
    ):
        async with open_camera_audio(hass, entity_id) as channel:
            entry.mock_state(hass, ConfigEntryState.UNLOAD_IN_PROGRESS)
            with pytest.raises(CameraUnavailableError):
                await channel.play(b"tts-wav", lambda: None)
            with pytest.raises(CameraUnavailableError):
                await channel.listen(1)

    # Play error propagates from CameraTalk
    entry.mock_state(hass, ConfigEntryState.LOADED)
    wire.broken = True
    with (
        patch.object(
            door_camera_audio, "async_get_stream_source", return_value=STREAM_URL
        ),
        patch.object(camera_talk, "ffmpeg", side_effect=_fake_talk_ffmpeg),
    ):
        async with open_camera_audio(hass, entity_id) as channel:
            with pytest.raises(ConnectionError):
                await channel.play(b"tts-wav", lambda: None)


def test_delay_validation() -> None:
    """Negative or non-finite delay values are rejected."""
    with pytest.raises(ValueError):
        door_camera_audio._validate_delay(-0.1, "echo_tail_s")
    with pytest.raises(ValueError):
        door_camera_audio._validate_delay(math.nan, "stream_delay_s")
    with pytest.raises(CameraUnavailableError):
        door_camera_audio._ffconcat_manifest("rtsp://host/path\ninjected")


async def test_edge_cases_and_timeouts(hass: HomeAssistant) -> None:
    """Cover talk_entity, missing camera component, timeouts, and pipe errors."""
    wire = FakeWire()
    _, entity_id = await _register_camera(hass, wire)

    # Missing camera component
    hass.config.components.discard("camera")
    with pytest.raises(CameraUnavailableError):
        async with open_camera_audio(hass, entity_id, talk_entity=entity_id):
            pass
    hass.config.components.add("camera")

    # Empty stream source and TimeoutError from stream source
    with (
        patch.object(door_camera_audio, "async_get_stream_source", return_value=""),
        pytest.raises(CameraUnavailableError),
    ):
        async with open_camera_audio(hass, entity_id, talk_entity=entity_id):
            pass

    with (
        patch.object(
            door_camera_audio,
            "async_get_stream_source",
            side_effect=TimeoutError,
        ),
        pytest.raises(CameraUnavailableError),
    ):
        async with open_camera_audio(hass, entity_id):
            pass

    # Missing pipes in ffmpeg subprocess
    with (
        patch.object(
            door_camera_audio, "async_get_stream_source", return_value=STREAM_URL
        ),
        patch.object(
            asyncio,
            "create_subprocess_exec",
            return_value=FakeSubprocess(missing_pipes=True),
        ),
    ):
        async with open_camera_audio(hass, entity_id) as channel:
            with pytest.raises(door_camera_audio.CameraAudioError):
                await channel.listen(1)

    # Broken stdin + timeout before first chunk
    broken_proc = FakeSubprocess(broken_stdin=True, hang=True)
    with (
        patch.object(
            door_camera_audio, "async_get_stream_source", return_value=STREAM_URL
        ),
        patch.object(door_camera_audio, "STREAM_CONNECT_TIMEOUT_S", 0.05),
        patch.object(asyncio, "create_subprocess_exec", return_value=broken_proc),
    ):
        async with open_camera_audio(hass, entity_id) as channel:
            with pytest.raises(CameraUnavailableError):
                await channel.listen(1)

    # Measure with missing audio track
    with (
        patch.object(
            door_camera_audio, "async_get_stream_source", return_value=STREAM_URL
        ),
        patch.object(camera_talk, "ffmpeg", side_effect=_fake_talk_ffmpeg),
        patch.object(camera_talk, "SENTENCE_LEAD_S", 0.01),
        patch.object(camera_talk, "LEAD_S", 0.01),
        patch.object(
            asyncio, "create_subprocess_exec", return_value=FakeSubprocess([])
        ),
        pytest.raises(MissingAudioTrackError),
    ):
        await measure_camera_audio(hass, entity_id, b"tts-wav")
