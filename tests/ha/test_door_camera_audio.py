"""Tests for Reolink camera door audio against simulated camera and ffmpeg."""

from __future__ import annotations

from array import array
import asyncio
from collections.abc import Iterator
from contextlib import asynccontextmanager
import math
from pathlib import Path
import shutil
import struct
import sys
import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch
import wave

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_camera_talk import FakeWire

from custom_components.chatassistant import camera_talk, door_camera_audio
from custom_components.chatassistant.door.audio import reolink, stream
from custom_components.chatassistant.door_audio import RATE, DoorAudio
from custom_components.chatassistant.door_camera_audio import (
    MAX_BUFFER_CHUNKS,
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

STREAM_URL = "rtsp://camuser:supersecret@192.0.2.10:554/h264Preview_01_sub"


def _f32_chunk(amplitude: float, samples: int = 1024) -> bytes:
    """Build one mono f32le PCM chunk (1024 samples = 4096 bytes)."""
    return struct.pack(
        f"<{samples}f",
        *(amplitude * math.sin(i * 2 * math.pi * 440 / RATE) for i in range(samples)),
    )


def _silence_chunk(samples: int = 1024) -> bytes:
    return b"\x00" * (samples * 4)


def _stream_source(**kwargs: Any) -> Any:
    return patch.dict(
        "sys.modules",
        {
            "homeassistant.components.camera": SimpleNamespace(
                async_get_stream_source=AsyncMock(**kwargs)
            )
        },
    )


class FakeSubprocess:
    """In-memory subprocess stand-in for a persistent ffmpeg stream."""

    def __init__(
        self,
        chunks: list[bytes] | None = None,
        *,
        delay_s: float = 0.0,
        chunk_delay_s: float = 0.01,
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
        self._chunk_delay_s = chunk_delay_s
        self._after_delay = after_delay
        self._feeder: asyncio.Task[None] | None = None
        self.live_queue: asyncio.Queue[bytes] | None = None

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
                if self._chunk_delay_s:
                    await asyncio.sleep(self._chunk_delay_s)
            if self._after_delay is not None:
                wait_s, extra = self._after_delay
                await asyncio.sleep(wait_s)
                for chunk in extra:
                    self.stdout.feed_data(chunk)
                    await asyncio.sleep(0.01)
            if self.live_queue is not None:
                while True:
                    item = await self.live_queue.get()
                    if not item:
                        break
                    self.stdout.feed_data(item)
            elif self.hang:
                while True:
                    self.stdout.feed_data(_silence_chunk())
                    await asyncio.sleep(0.01)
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


async def test_two_turns_reuse_single_ffmpeg_process(hass: HomeAssistant) -> None:
    """Two announcements and two replies share one persistent ffmpeg process."""
    wire = FakeWire()
    _, entity_id = await _register_camera(hass, wire)
    live_queue: asyncio.Queue[bytes] = asyncio.Queue()
    proc = FakeSubprocess([_silence_chunk()], hang=False)
    proc.live_queue = live_queue
    captured_argv: list[tuple[Any, ...]] = []

    async def fake_exec(*args: Any, **_kwargs: Any) -> FakeSubprocess:
        captured_argv.append(args)
        return proc

    started_calls: list[bool] = []
    with (
        _stream_source(return_value=STREAM_URL),
        patch.object(reolink, "ffmpeg", side_effect=_fake_talk_ffmpeg),
        patch.object(reolink, "SENTENCE_LEAD_S", 0.01),
        patch.object(reolink, "LEAD_S", 0.01),
        patch.object(asyncio, "create_subprocess_exec", side_effect=fake_exec),
    ):
        async with open_camera_audio(
            hass, entity_id, echo_tail_s=0.0, stream_delay_s=0.0
        ) as channel:
            assert isinstance(channel, CameraDoorAudio)
            door_audio_proto: DoorAudio = channel

            # Turn 1
            await door_audio_proto.play(b"tts-1", lambda: started_calls.append(True))
            for _ in range(3):
                live_queue.put_nowait(_f32_chunk(0.25))
            for _ in range(12):
                live_queue.put_nowait(_silence_chunk())
            pcm1, stamp1 = await door_audio_proto.listen(2)
            assert pcm1
            assert stamp1 > 0.0

            # Turn 2
            await door_audio_proto.play(b"tts-2", lambda: started_calls.append(True))
            for _ in range(3):
                live_queue.put_nowait(_f32_chunk(0.35))
            for _ in range(12):
                live_queue.put_nowait(_silence_chunk())
            pcm2, stamp2 = await door_audio_proto.listen(2)
            assert pcm2
            assert stamp2 > 0.0

    assert started_calls == [True, True]
    assert len(captured_argv) == 1
    argv_text = " ".join(str(part) for part in captured_argv[0])
    assert "supersecret" not in argv_text
    assert "camuser" not in argv_text
    assert "-rtsp_transport" not in argv_text
    assert "-probesize" not in argv_text
    assert "-analyzeduration" not in argv_text
    assert "pipe:0" in argv_text
    manifest = proc.written_stdin.decode("utf-8")
    assert "option rtsp_transport tcp" in manifest
    assert "option probesize 32768" in manifest
    assert "option analyzeduration 500000" in manifest
    assert proc.killed
    assert proc.waited


async def test_listen_zero_seconds_and_silence(hass: HomeAssistant) -> None:
    """Zero seconds returns empty; pure silence returns empty bytes and 0.0."""
    wire = FakeWire()
    _, entity_id = await _register_camera(hass, wire)
    proc = FakeSubprocess([_silence_chunk() for _ in range(4)], hang=True)

    with (
        _stream_source(return_value=STREAM_URL),
        patch.object(asyncio, "create_subprocess_exec", return_value=proc),
    ):
        async with open_camera_audio(hass, entity_id) as channel:
            assert await channel.listen(0) == (b"", 0.0)
            assert await channel.listen(1) == (b"", 0.0)


async def test_echo_window_and_immediate_visitor_speech(hass: HomeAssistant) -> None:
    """Audio in echo window is discarded; speech right after arrives intact."""
    wire = FakeWire()
    _, entity_id = await _register_camera(hass, wire)
    live_queue: asyncio.Queue[bytes] = asyncio.Queue()
    proc = FakeSubprocess([_silence_chunk()], hang=False)
    proc.live_queue = live_queue

    with (
        _stream_source(return_value=STREAM_URL),
        patch.object(reolink, "ffmpeg", side_effect=_fake_talk_ffmpeg),
        patch.object(reolink, "SENTENCE_LEAD_S", 0.01),
        patch.object(reolink, "LEAD_S", 0.01),
        patch.object(asyncio, "create_subprocess_exec", return_value=proc),
    ):
        async with open_camera_audio(
            hass, entity_id, echo_tail_s=0.1, stream_delay_s=0.1
        ) as channel:
            await channel.play(b"tts-wav", lambda: None)
            # Push echo inside the 0.2s window, wait past window, then push visitor speech.
            live_queue.put_nowait(_f32_chunk(0.5))
            await asyncio.sleep(0.25)
            # Visitor speaks immediately after echo window before listen() is even called.
            for _ in range(4):
                live_queue.put_nowait(_f32_chunk(0.3))
            for _ in range(12):
                live_queue.put_nowait(_silence_chunk())
            pcm, stamp = await channel.listen(2)
            assert len(pcm) >= 4 * 1024 * 2
            assert stamp > 0.0


async def test_measure_finds_delay_and_echo_and_none_without_echo(
    hass: HomeAssistant,
) -> None:
    """Measure detects stream_delay_s and echo_tail_s; returns None if unheard."""
    wire = FakeWire()
    _, entity_id = await _register_camera(hass, wire)
    live_queue: asyncio.Queue[bytes] = asyncio.Queue()
    proc = FakeSubprocess([_silence_chunk()], delay_s=0.03)
    proc.live_queue = live_queue

    async def delayed_echo(channel: CameraDoorAudio) -> CameraAudioMetrics:
        async def emit() -> None:
            for _ in range(8):
                live_queue.put_nowait(_silence_chunk())
                await asyncio.sleep(0.02)
            # Wait for the 0.5s ambient window + play() start, then emit delayed echo.
            await asyncio.sleep(0.45)
            for _ in range(4):
                live_queue.put_nowait(_f32_chunk(0.4))
                await asyncio.sleep(0.02)
            for _ in range(10):
                live_queue.put_nowait(_silence_chunk())
                await asyncio.sleep(0.01)

        emitter = asyncio.create_task(emit())
        try:
            return await channel.measure(b"tts-wav")
        finally:
            await emitter

    with (
        _stream_source(return_value=STREAM_URL),
        patch.object(reolink, "ffmpeg", side_effect=_fake_talk_ffmpeg),
        patch.object(reolink, "SENTENCE_LEAD_S", 0.01),
        patch.object(reolink, "LEAD_S", 0.01),
        patch.object(asyncio, "create_subprocess_exec", return_value=proc),
    ):
        async with open_camera_audio(hass, entity_id) as channel:
            metrics = await delayed_echo(channel)
            assert metrics.stream_start_s >= 0.02
            assert metrics.stream_delay_s is not None
            assert metrics.stream_delay_s >= 0.1
            assert metrics.echo_tail_s is not None
            assert metrics.time_to_first_audio_s >= 0.0

    # Without any echo in stream, stream_delay_s and echo_tail_s are None.
    silent_proc = FakeSubprocess([_silence_chunk()], hang=True)
    with (
        _stream_source(return_value=STREAM_URL),
        patch.object(reolink, "ffmpeg", side_effect=_fake_talk_ffmpeg),
        patch.object(reolink, "SENTENCE_LEAD_S", 0.01),
        patch.object(reolink, "LEAD_S", 0.01),
        patch.object(door_camera_audio, "DEFAULT_ECHO_TAIL_S", 0.05),
        patch.object(door_camera_audio, "DEFAULT_STREAM_DELAY_S", 0.05),
        patch.object(asyncio, "create_subprocess_exec", return_value=silent_proc),
    ):
        metrics_none = await measure_camera_audio(
            hass, entity_id, b"tts-wav", echo_tail_s=0.05, stream_delay_s=0.05
        )
        assert metrics_none.stream_delay_s is None
        assert metrics_none.echo_tail_s is None


async def test_stream_reconnect_once_and_bounded_buffer(hass: HomeAssistant) -> None:
    """A single stream drop reconnects; a second drop fails cleanly; buffer is bounded."""
    wire = FakeWire()
    _, entity_id = await _register_camera(hass, wire)
    first_proc = FakeSubprocess(
        [_silence_chunk() for _ in range(3)], chunk_delay_s=0.0, hang=False
    )
    second_proc = FakeSubprocess(
        [_silence_chunk() for _ in range(MAX_BUFFER_CHUNKS + 20)],
        chunk_delay_s=0.0,
        hang=False,
    )
    procs = iter([first_proc, second_proc])

    with (
        _stream_source(return_value=STREAM_URL),
        patch.object(
            asyncio, "create_subprocess_exec", side_effect=lambda *_a, **_k: next(procs)
        ),
    ):
        async with open_camera_audio(hass, entity_id) as channel:
            for _ in range(100):
                if channel._stream_error is not None:
                    break
                await asyncio.sleep(0.02)
            assert channel._stream_error is not None
            assert len(channel._ring) <= MAX_BUFFER_CHUNKS
            with pytest.raises(CameraUnavailableError):
                await channel.listen(1)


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
    proc1 = FakeSubprocess([_silence_chunk()], hang=True)
    with (
        _stream_source(return_value=STREAM_URL),
        patch.object(asyncio, "create_subprocess_exec", return_value=proc1),
    ):
        async with open_camera_audio(hass, entity_id) as channel:
            play_task = asyncio.create_task(channel.play(b"tts-wav", lambda: None))
            await asyncio.sleep(0.02)
            play_task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await play_task
            assert wire.commands[-1] == camera_talk.STOP
    assert proc1.killed
    assert proc1.waited

    proc2 = FakeSubprocess([_silence_chunk()], hang=True)
    wire2 = FakeWire()
    _, entity_id2 = await _register_camera(hass, wire2)
    with (
        _stream_source(return_value=STREAM_URL),
        patch.object(asyncio, "create_subprocess_exec", return_value=proc2),
    ):
        async with open_camera_audio(hass, entity_id2) as channel:
            listen_task = asyncio.create_task(channel.listen(5))
            await asyncio.sleep(0.03)
            listen_task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await listen_task
    assert proc2.killed
    assert proc2.waited


async def test_missing_audio_track_raises_and_cleans_up(hass: HomeAssistant) -> None:
    """An RTSP stream with no audio track raises MissingAudioTrackError."""
    wire = FakeWire()
    _, entity_id = await _register_camera(hass, wire)
    proc = FakeSubprocess(chunks=[])

    with (
        _stream_source(return_value=STREAM_URL),
        patch.object(asyncio, "create_subprocess_exec", return_value=proc),
        pytest.raises(MissingAudioTrackError),
    ):
        async with open_camera_audio(hass, entity_id):
            pass
    assert proc.returncode == 0


async def test_camera_failures_and_reload(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """Unload, missing stream, and talk faults fail cleanly without leaking URLs."""
    wire = FakeWire()
    entry, entity_id = await _register_camera(hass, wire)

    entry.mock_state(hass, ConfigEntryState.NOT_LOADED)
    with pytest.raises(CameraUnavailableError):
        async with open_camera_audio(hass, entity_id):
            pass

    entry.mock_state(hass, ConfigEntryState.LOADED)
    with (
        _stream_source(side_effect=RuntimeError(STREAM_URL)),
        pytest.raises(CameraUnavailableError),
    ):
        async with open_camera_audio(hass, entity_id):
            pass
    assert "supersecret" not in caplog.text
    assert "camuser" not in caplog.text

    proc = FakeSubprocess([_silence_chunk()], hang=True)
    with (
        _stream_source(return_value=STREAM_URL),
        patch.object(asyncio, "create_subprocess_exec", return_value=proc),
    ):
        async with open_camera_audio(hass, entity_id) as channel:
            entry.mock_state(hass, ConfigEntryState.UNLOAD_IN_PROGRESS)
            with pytest.raises(CameraUnavailableError):
                await channel.play(b"tts-wav", lambda: None)
            with pytest.raises(CameraUnavailableError):
                await channel.listen(1)

    entry.mock_state(hass, ConfigEntryState.LOADED)
    wire.broken = True
    proc2 = FakeSubprocess([_silence_chunk()], hang=True)
    with (
        _stream_source(return_value=STREAM_URL),
        patch.object(reolink, "ffmpeg", side_effect=_fake_talk_ffmpeg),
        patch.object(asyncio, "create_subprocess_exec", return_value=proc2),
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

    hass.config.components.remove("camera")
    with pytest.raises(CameraUnavailableError):
        async with open_camera_audio(hass, entity_id, talk_entity=entity_id):
            pass
    hass.config.components.add("camera")

    with (
        _stream_source(return_value=""),
        pytest.raises(CameraUnavailableError),
    ):
        async with open_camera_audio(hass, entity_id, talk_entity=entity_id):
            pass

    with (
        _stream_source(side_effect=TimeoutError),
        pytest.raises(CameraUnavailableError),
    ):
        async with open_camera_audio(hass, entity_id):
            pass

    with (
        _stream_source(return_value=STREAM_URL),
        patch.object(
            asyncio,
            "create_subprocess_exec",
            return_value=FakeSubprocess(missing_pipes=True),
        ),
        pytest.raises(door_camera_audio.CameraAudioError),
    ):
        async with open_camera_audio(hass, entity_id):
            pass

    broken_proc = FakeSubprocess(broken_stdin=True, hang=True)
    with (
        _stream_source(return_value=STREAM_URL),
        patch.object(stream, "STREAM_START_TIMEOUT_S", 0.05),
        patch.object(asyncio, "create_subprocess_exec", return_value=broken_proc),
        pytest.raises(CameraUnavailableError),
    ):
        async with open_camera_audio(hass, entity_id):
            pass


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")
async def test_real_ffmpeg_with_local_wav_ffconcat(
    hass: HomeAssistant, tmp_path: Path
) -> None:
    """Exercise real ffmpeg invocation and ffconcat stdin manifest on a local WAV."""
    wav_path = tmp_path / "tone.wav"
    samples = array(
        "h",
        (int(12000 * math.sin(i * 2 * math.pi * 440 / RATE)) for i in range(RATE)),
    )
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(RATE)
        wf.writeframes(samples.tobytes())

    wire = FakeWire()
    _, entity_id = await _register_camera(hass, wire)
    with _stream_source(return_value=str(wav_path)):
        async with open_camera_audio(hass, entity_id) as channel:
            pcm, stamp = await channel.listen(1)
            assert pcm
            assert stamp > 0.0


def test_ffconcat_manifest_options() -> None:
    """Manifest puts rtsp_transport only on RTSP and keeps probe options."""
    rtsp_manifest = door_camera_audio._ffconcat_manifest(STREAM_URL).decode("utf-8")
    assert "option rtsp_transport tcp" in rtsp_manifest
    assert "option probesize 32768" in rtsp_manifest
    assert "option analyzeduration 500000" in rtsp_manifest

    http_manifest = door_camera_audio._ffconcat_manifest(
        "http://192.0.2.10/stream"
    ).decode("utf-8")
    assert "rtsp_transport" not in http_manifest
    assert "option probesize 32768" in http_manifest


async def test_reader_oserror_fails_fast_without_leaking(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """OSError starting ffmpeg fails immediately as CameraUnavailableError."""
    wire = FakeWire()
    _, entity_id = await _register_camera(hass, wire)

    with (
        _stream_source(return_value=STREAM_URL),
        patch.object(
            asyncio,
            "create_subprocess_exec",
            side_effect=OSError(STREAM_URL),
        ),
        pytest.raises(CameraUnavailableError),
    ):
        async with open_camera_audio(hass, entity_id):
            pass
    assert "supersecret" not in caplog.text
    assert "camuser" not in caplog.text


async def test_stream_stall_triggers_reconnect_then_fails(hass: HomeAssistant) -> None:
    """A stalled stream with no chunks triggers one reconnect, then fails."""
    wire = FakeWire()
    _, entity_id = await _register_camera(hass, wire)
    # Emit one chunk so got_first=True, then stall (no EOF, no more chunks).
    q1: asyncio.Queue[bytes] = asyncio.Queue()
    q2: asyncio.Queue[bytes] = asyncio.Queue()
    proc1 = FakeSubprocess([_silence_chunk()], chunk_delay_s=0.0)
    proc1.live_queue = q1
    proc2 = FakeSubprocess([_silence_chunk()], chunk_delay_s=0.0)
    proc2.live_queue = q2
    procs = iter([proc1, proc2])

    with (
        _stream_source(return_value=STREAM_URL),
        patch.object(stream, "STREAM_STALL_TIMEOUT_S", 0.05),
        patch.object(
            asyncio, "create_subprocess_exec", side_effect=lambda *_a, **_k: next(procs)
        ),
    ):
        async with open_camera_audio(hass, entity_id) as channel:
            for _ in range(100):
                if channel._stream_error is not None:
                    break
                await asyncio.sleep(0.02)
            assert isinstance(channel._stream_error, CameraUnavailableError)
            with pytest.raises(CameraUnavailableError):
                await channel.listen(1)


async def test_measure_adaptive_ambient_noise_and_too_loud(
    hass: HomeAssistant,
) -> None:
    """Measure adapts threshold above moderate noise and returns None if too loud."""
    wire = FakeWire()
    _, entity_id = await _register_camera(hass, wire)
    q1: asyncio.Queue[bytes] = asyncio.Queue()
    proc1 = FakeSubprocess([_f32_chunk(0.004)], chunk_delay_s=0.0)
    proc1.live_queue = q1

    async def run_with_moderate_noise(channel: CameraDoorAudio) -> CameraAudioMetrics:
        async def emit() -> None:
            for _ in range(8):
                q1.put_nowait(_f32_chunk(0.004))
                await asyncio.sleep(0.02)
            await asyncio.sleep(0.45)
            for _ in range(4):
                q1.put_nowait(_f32_chunk(0.5))
                await asyncio.sleep(0.02)
            for _ in range(10):
                q1.put_nowait(_f32_chunk(0.004))
                await asyncio.sleep(0.01)

        emitter = asyncio.create_task(emit())
        try:
            return await channel.measure(b"tts-wav")
        finally:
            await emitter

    with (
        _stream_source(return_value=STREAM_URL),
        patch.object(reolink, "ffmpeg", side_effect=_fake_talk_ffmpeg),
        patch.object(reolink, "SENTENCE_LEAD_S", 0.01),
        patch.object(reolink, "LEAD_S", 0.01),
        patch.object(asyncio, "create_subprocess_exec", return_value=proc1),
    ):
        async with open_camera_audio(hass, entity_id) as channel:
            metrics = await run_with_moderate_noise(channel)
            assert metrics.stream_delay_s is not None
            assert metrics.stream_delay_s >= 0.05
            assert metrics.echo_tail_s is not None

    # Very loud ambient noise (>= MAX_AMBIENT_RMS) returns None instead of guessing.
    q2: asyncio.Queue[bytes] = asyncio.Queue()
    proc2 = FakeSubprocess([_f32_chunk(0.35)], chunk_delay_s=0.0)
    proc2.live_queue = q2
    for _ in range(15):
        q2.put_nowait(_f32_chunk(0.35))

    with (
        _stream_source(return_value=STREAM_URL),
        patch.object(reolink, "ffmpeg", side_effect=_fake_talk_ffmpeg),
        patch.object(reolink, "SENTENCE_LEAD_S", 0.01),
        patch.object(reolink, "LEAD_S", 0.01),
        patch.object(asyncio, "create_subprocess_exec", return_value=proc2),
    ):
        metrics_loud = await measure_camera_audio(hass, entity_id, b"tts-wav")
        assert metrics_loud.stream_delay_s is None
        assert metrics_loud.echo_tail_s is None
        assert metrics_loud.ambient_rms >= door_camera_audio.MAX_AMBIENT_RMS
        assert metrics_loud.threshold_rms == door_camera_audio.MAX_CAMERA_THRESHOLD


async def test_loud_start_does_not_block_visitor(hass: HomeAssistant) -> None:
    """A loud transient on the first chunk is smoothed out and capped."""
    wire = FakeWire()
    _, entity_id = await _register_camera(hass, wire)
    q: asyncio.Queue[bytes] = asyncio.Queue()
    # First chunk is a loud passing car (0.5), followed by quiet baseline (0.0001).
    proc = FakeSubprocess([_f32_chunk(0.5)], chunk_delay_s=0.0)
    proc.live_queue = q
    for _ in range(12):
        q.put_nowait(_f32_chunk(0.0001))

    with (
        _stream_source(return_value=STREAM_URL),
        patch.object(asyncio, "create_subprocess_exec", return_value=proc),
    ):
        async with open_camera_audio(hass, entity_id) as channel:
            # Wait for quiet baseline chunks to enter the rolling ambient window.
            for _ in range(50):
                if len(channel._ambient_window) >= 10:
                    break
                await asyncio.sleep(0.01)
            assert (
                channel._camera_threshold(channel._ambient_rms)
                == door_camera_audio.MIN_CAMERA_THRESHOLD
            )
            # Even if ambient_rms were high, threshold is capped at MAX_CAMERA_THRESHOLD.
            assert (
                channel._camera_threshold(0.5) == door_camera_audio.MAX_CAMERA_THRESHOLD
            )
            for _ in range(4):
                q.put_nowait(_f32_chunk(0.005))
            for _ in range(12):
                q.put_nowait(_f32_chunk(0.0001))
            pcm, stamp = await channel.listen(2)
            assert pcm
            assert stamp > 0.0


async def test_quiet_stream_and_muted_stream(hass: HomeAssistant) -> None:
    """Quiet -50 dBFS speech is detected via MIN_CAMERA_THRESHOLD; muted stays None."""
    wire = FakeWire()
    _, entity_id = await _register_camera(hass, wire)
    # Ambient ~ -84 dBFS (0.00009), quiet echo ~ -50 dBFS (0.0045, below Eufy's 0.01).
    q_quiet: asyncio.Queue[bytes] = asyncio.Queue()
    proc_quiet = FakeSubprocess([_f32_chunk(0.00009)], chunk_delay_s=0.0)
    proc_quiet.live_queue = q_quiet

    async def run_quiet(channel: CameraDoorAudio) -> CameraAudioMetrics:
        async def emit() -> None:
            for _ in range(5):
                q_quiet.put_nowait(_f32_chunk(0.00009))
                await asyncio.sleep(0.02)
            await asyncio.sleep(0.22)
            for _ in range(4):
                q_quiet.put_nowait(_f32_chunk(0.0045))
                await asyncio.sleep(0.02)
            for _ in range(10):
                q_quiet.put_nowait(_f32_chunk(0.00009))
                await asyncio.sleep(0.01)

        emitter = asyncio.create_task(emit())
        try:
            return await channel.measure(b"tts-wav")
        finally:
            await emitter

    with (
        _stream_source(return_value=STREAM_URL),
        patch.object(reolink, "ffmpeg", side_effect=_fake_talk_ffmpeg),
        patch.object(reolink, "SENTENCE_LEAD_S", 0.01),
        patch.object(reolink, "LEAD_S", 0.01),
        patch.object(asyncio, "create_subprocess_exec", return_value=proc_quiet),
    ):
        async with open_camera_audio(hass, entity_id) as channel:
            metrics = await run_quiet(channel)
            assert metrics.threshold_rms == door_camera_audio.MIN_CAMERA_THRESHOLD
            assert metrics.stream_delay_s is not None
            assert metrics.echo_tail_s is not None
            assert metrics.speaking_peak_rms > 0.0

            # Also verify listen() detects quiet visitor speech (-50 dBFS).
            for _ in range(4):
                q_quiet.put_nowait(_f32_chunk(0.0045))
            for _ in range(12):
                q_quiet.put_nowait(_f32_chunk(0.00009))
            pcm, stamp = await channel.listen(2)
            assert pcm
            assert stamp > 0.0

    # Eufy's default Vad(0.01) is unchanged and ignores -50 dBFS.
    from custom_components.chatassistant.door_audio import Vad

    eufy_vad = Vad()
    assert not eufy_vad.feed(_f32_chunk(0.0045))
    assert eufy_vad.end == 0.0

    # Muted stream: chunks arrive during speech, but all are 0.0.
    q_muted: asyncio.Queue[bytes] = asyncio.Queue()
    proc_muted = FakeSubprocess([_silence_chunk()], chunk_delay_s=0.0, hang=True)
    proc_muted.live_queue = q_muted

    async def run_muted(channel: CameraDoorAudio) -> CameraAudioMetrics:
        async def emit() -> None:
            for _ in range(30):
                q_muted.put_nowait(_silence_chunk())
                await asyncio.sleep(0.05)

        emitter = asyncio.create_task(emit())
        try:
            return await channel.measure(b"tts-wav")
        finally:
            emitter.cancel()
            await asyncio.gather(emitter, return_exceptions=True)

    with (
        _stream_source(return_value=STREAM_URL),
        patch.object(reolink, "ffmpeg", side_effect=_fake_talk_ffmpeg),
        patch.object(reolink, "SENTENCE_LEAD_S", 0.01),
        patch.object(reolink, "LEAD_S", 0.01),
        patch.object(asyncio, "create_subprocess_exec", return_value=proc_muted),
    ):
        async with open_camera_audio(hass, entity_id) as channel:
            muted = await run_muted(channel)
            assert muted.stream_delay_s is None
            assert muted.echo_tail_s is None
            assert muted.speaking_chunks >= 1
            assert muted.speaking_peak_rms == 0.0
            assert muted.post_speak_peak_rms == 0.0


async def test_pipelined_packets_and_end_before_close(hass: HomeAssistant) -> None:
    """Slow ACKs use send_without_wait in order and record end before _close."""
    import time as _time

    ack_calls = 0
    no_wait_calls = 0
    key_locks: dict[tuple[int, int], asyncio.Lock] = {}
    stop_finished_at = 0.0

    class SlowWire(FakeWire):
        def __init__(self) -> None:
            super().__init__()
            self._connection = SimpleNamespace(
                send=self._slow_send,
                send_without_wait=self._send_no_wait,
            )

        async def _slow_send(
            self,
            data: bytes,
            cmd_id: int,
            full_mess_id: int,
            channel: int | None = None,
        ) -> None:
            nonlocal ack_calls
            # Model reolink-aio 0.23.4: same (cmd_id, full_mess_id) serializes.
            lock = key_locks.setdefault((cmd_id, full_mess_id), asyncio.Lock())
            async with lock:
                ack_calls += 1
                await asyncio.sleep(0.25)

        async def _send_no_wait(
            self,
            data: bytes,
            cmd_id: int | None = None,
            timeout: float = 5.0,
        ) -> None:
            nonlocal no_wait_calls
            no_wait_calls += 1

        async def send(
            self, cmd_id: int, channel: int | None = None, *, body: str = ""
        ) -> str:
            nonlocal stop_finished_at
            if cmd_id == reolink.STOP and self.commands:
                await asyncio.sleep(0.2)
                stop_finished_at = _time.monotonic()
            return await super().send(cmd_id, channel, body=body)

    wire = SlowWire()
    _, entity_id = await _register_camera(hass, wire)
    q: asyncio.Queue[bytes] = asyncio.Queue()
    proc = FakeSubprocess([_silence_chunk()], chunk_delay_s=0.0, hang=True)
    proc.live_queue = q

    @asynccontextmanager
    async def long_pcm(_hass: HomeAssistant, *_args: object) -> Any:
        # 12 blocks = 6 packets at 16 kHz (48960 bytes ~ 1.53 s)
        yield SimpleNamespace(
            communicate=AsyncMock(return_value=(b"\x01\x00" * 24480, b""))
        )

    async def run_measure(channel: CameraDoorAudio) -> CameraAudioMetrics:
        async def emit() -> None:
            for _ in range(12):
                q.put_nowait(_silence_chunk())
                await asyncio.sleep(0.02)

        emitter = asyncio.create_task(emit())
        try:
            return await channel.measure(b"tts-wav")
        finally:
            emitter.cancel()
            await asyncio.gather(emitter, return_exceptions=True)

    with (
        _stream_source(return_value=STREAM_URL),
        patch.object(reolink, "ffmpeg", side_effect=long_pcm),
        patch.object(reolink, "SENTENCE_LEAD_S", 0.01),
        patch.object(reolink, "LEAD_S", 0.01),
        patch.object(asyncio, "create_subprocess_exec", return_value=proc),
    ):
        async with open_camera_audio(hass, entity_id) as channel:
            metrics = await run_measure(channel)
            assert ack_calls == 2
            assert no_wait_calls == 10
            assert stop_finished_at > 0.0
            assert channel._last_play_end < stop_finished_at
            assert metrics.expected_duration_s > 1.0
            assert metrics.packet_wait_median_s >= 0.2
            assert metrics.packet_wait_max_s >= 0.2
            assert metrics.ring_overflowed is False


async def test_pipelined_send_error_and_cancel_cleanup(hass: HomeAssistant) -> None:
    """In-flight send errors and cancellations clean up remaining tasks cleanly."""
    calls = 0

    class FailingWire(FakeWire):
        def __init__(self) -> None:
            super().__init__()
            self._connection = SimpleNamespace(
                send=self._send_err,
                send_without_wait=self._send_err_no_wait,
            )

        async def _send_err_no_wait(
            self,
            data: bytes,
            cmd_id: int | None = None,
            timeout: float = 5.0,
        ) -> None:
            nonlocal calls
            calls += 1
            if calls == 2:
                raise ConnectionError("lost")
            await asyncio.sleep(0.05)

        async def _send_err(
            self,
            data: bytes,
            cmd_id: int,
            full_mess_id: int,
            channel: int | None = None,
        ) -> None:
            nonlocal calls
            calls += 1
            if calls == 2:
                raise ConnectionError("lost")
            await asyncio.sleep(0.05)

    wire = FailingWire()
    _, entity_id = await _register_camera(hass, wire)
    proc = FakeSubprocess([_silence_chunk()], chunk_delay_s=0.0, hang=True)
    proc.live_queue = asyncio.Queue()

    @asynccontextmanager
    async def long_pcm(_hass: HomeAssistant, *_args: object) -> Any:
        yield SimpleNamespace(
            communicate=AsyncMock(return_value=(b"\x01\x00" * 16320, b""))
        )

    with (
        _stream_source(return_value=STREAM_URL),
        patch.object(reolink, "ffmpeg", side_effect=long_pcm),
        patch.object(reolink, "SENTENCE_LEAD_S", 0.01),
        patch.object(reolink, "LEAD_S", 0.01),
        patch.object(asyncio, "create_subprocess_exec", return_value=proc),
    ):
        async with open_camera_audio(hass, entity_id) as channel:
            with pytest.raises(ConnectionError):
                await channel.play(b"tts-wav", lambda: None)


async def test_ring_buffer_overflow_reported(hass: HomeAssistant) -> None:
    """Evicting unconsumed chunks from the ring buffer sets ring_overflowed."""
    wire = FakeWire()
    _, entity_id = await _register_camera(hass, wire)
    q: asyncio.Queue[bytes] = asyncio.Queue()
    proc = FakeSubprocess([_silence_chunk()], chunk_delay_s=0.0, hang=True)
    proc.live_queue = q
    with (
        _stream_source(return_value=STREAM_URL),
        patch.object(asyncio, "create_subprocess_exec", return_value=proc),
    ):
        async with open_camera_audio(hass, entity_id) as channel:
            for _ in range(MAX_BUFFER_CHUNKS + 10):
                q.put_nowait(_silence_chunk())
            await asyncio.sleep(0.05)
            assert channel._listener.consume_ring_overflowed() is True
            assert channel._listener.consume_ring_overflowed() is False


async def test_voice_at_0011_detected_after_loud_start(hass: HomeAssistant) -> None:
    """Threshold cap at VAD_THRESHOLD lets a 0.011 voice pass even after a loud start."""
    wire = FakeWire()
    _, entity_id = await _register_camera(hass, wire)
    q: asyncio.Queue[bytes] = asyncio.Queue()
    proc = FakeSubprocess([_f32_chunk(0.08)], chunk_delay_s=0.0, hang=True)
    proc.live_queue = q
    for _ in range(10):
        q.put_nowait(_f32_chunk(0.08))

    with (
        _stream_source(return_value=STREAM_URL),
        patch.object(asyncio, "create_subprocess_exec", return_value=proc),
    ):
        async with open_camera_audio(hass, entity_id) as channel:
            for _ in range(30):
                if len(channel._ambient_window) >= 5:
                    break
                await asyncio.sleep(0.01)
            assert (
                channel._camera_threshold(channel._ambient_rms)
                == door_camera_audio.VAD_THRESHOLD
            )
            for _ in range(4):
                q.put_nowait(_f32_chunk(0.011))
            for _ in range(12):
                q.put_nowait(_f32_chunk(0.0001))
            pcm, stamp = await channel.listen(2)
            assert pcm
            assert stamp > 0.0


async def test_visitor_still_speaking_on_timeout_heard_next_listen(
    hass: HomeAssistant,
) -> None:
    """A visitor speaking past listen() timeout is still heard in the next listen()."""
    wire = FakeWire()
    _, entity_id = await _register_camera(hass, wire)
    q: asyncio.Queue[bytes] = asyncio.Queue()
    proc = FakeSubprocess([_f32_chunk(0.0001)], chunk_delay_s=0.0, hang=True)
    proc.live_queue = q
    for _ in range(10):
        q.put_nowait(_f32_chunk(0.0001))

    with (
        _stream_source(return_value=STREAM_URL),
        patch.object(asyncio, "create_subprocess_exec", return_value=proc),
    ):
        async with open_camera_audio(
            hass, entity_id, echo_tail_s=0.0, stream_delay_s=0.0
        ) as channel:
            for _ in range(30):
                if len(channel._ambient_window) >= 5:
                    break
                await asyncio.sleep(0.01)

            async def continuous_talk() -> None:
                for _ in range(30):
                    q.put_nowait(_f32_chunk(0.015))
                    await asyncio.sleep(0.04)

            talker = asyncio.create_task(continuous_talk())
            pcm1, _ = await channel.listen(1)
            await talker
            assert pcm1

            for _ in range(4):
                q.put_nowait(_f32_chunk(0.015))
            for _ in range(12):
                q.put_nowait(_f32_chunk(0.0001))
            pcm2, stamp2 = await channel.listen(2)
            assert pcm2
            assert stamp2 > 0.0


async def test_late_echo_after_play_does_not_raise_threshold(
    hass: HomeAssistant,
) -> None:
    """Late echo chunks during play_end + stream_delay_s + echo_tail_s are skipped."""
    wire = FakeWire()
    _, entity_id = await _register_camera(hass, wire)
    q: asyncio.Queue[bytes] = asyncio.Queue()
    proc = FakeSubprocess([_f32_chunk(0.0001)], chunk_delay_s=0.0, hang=True)
    proc.live_queue = q
    for _ in range(5):
        q.put_nowait(_f32_chunk(0.0001))

    with (
        _stream_source(return_value=STREAM_URL),
        patch.object(reolink, "ffmpeg", side_effect=_fake_talk_ffmpeg),
        patch.object(reolink, "SENTENCE_LEAD_S", 0.01),
        patch.object(reolink, "LEAD_S", 0.01),
        patch.object(asyncio, "create_subprocess_exec", return_value=proc),
    ):
        async with open_camera_audio(
            hass, entity_id, echo_tail_s=0.15, stream_delay_s=0.15
        ) as channel:
            for _ in range(30):
                if len(channel._ambient_window) >= 5:
                    break
                await asyncio.sleep(0.01)
            await channel.play(b"tts-wav", lambda: None)
            for _ in range(6):
                q.put_nowait(_f32_chunk(0.08))
            await asyncio.sleep(0.05)
            assert channel._ambient_rms < 0.001
            assert (
                channel._camera_threshold(channel._ambient_rms)
                == door_camera_audio.MIN_CAMERA_THRESHOLD
            )


async def test_quiet_speech_on_quiet_background_detected(
    hass: HomeAssistant,
) -> None:
    """Quiet -64 dBFS speech on a -105 dBFS background is detected."""
    wire = FakeWire()
    _, entity_id = await _register_camera(hass, wire)
    q: asyncio.Queue[bytes] = asyncio.Queue()
    proc = FakeSubprocess([_f32_chunk(0.0000056)], chunk_delay_s=0.0, hang=True)
    proc.live_queue = q
    for _ in range(8):
        q.put_nowait(_f32_chunk(0.0000056))
    with (
        _stream_source(return_value=STREAM_URL),
        patch.object(asyncio, "create_subprocess_exec", return_value=proc),
    ):
        async with open_camera_audio(
            hass, entity_id, echo_tail_s=0.0, stream_delay_s=0.0
        ) as channel:
            for _ in range(30):
                if len(channel._ambient_window) >= 5:
                    break
                await asyncio.sleep(0.01)
            assert channel._camera_threshold(channel._ambient_rms) == pytest.approx(0.0004)
            for _ in range(4):
                q.put_nowait(_f32_chunk(0.00063))
            for _ in range(14):
                q.put_nowait(_f32_chunk(0.0000056))
            pcm, end = await channel.listen(2)
            assert pcm
            assert end > 0.0


async def test_quiet_speech_on_loud_background_ignored(
    hass: HomeAssistant,
) -> None:
    """On a noisy background (-46 dBFS), -64 dBFS sound stays below threshold."""
    wire = FakeWire()
    _, entity_id = await _register_camera(hass, wire)
    q: asyncio.Queue[bytes] = asyncio.Queue()
    proc = FakeSubprocess([_f32_chunk(0.005)], chunk_delay_s=0.0, hang=True)
    proc.live_queue = q
    for _ in range(8):
        q.put_nowait(_f32_chunk(0.005))
    with (
        _stream_source(return_value=STREAM_URL),
        patch.object(asyncio, "create_subprocess_exec", return_value=proc),
    ):
        async with open_camera_audio(
            hass, entity_id, echo_tail_s=0.0, stream_delay_s=0.0
        ) as channel:
            for _ in range(30):
                if len(channel._ambient_window) >= 5:
                    break
                await asyncio.sleep(0.01)
            assert (
                channel._camera_threshold(channel._ambient_rms)
                == door_camera_audio.MAX_CAMERA_THRESHOLD
            )
            for _ in range(5):
                q.put_nowait(_f32_chunk(0.00063))
            pcm, end = await channel.listen(1)
            assert pcm == b""
            assert end == 0.0


async def test_short_click_ignored_while_eufy_vad_unchanged(
    hass: HomeAssistant,
) -> None:
    """A single 64 ms click does not count as speech; default Vad() is unchanged."""
    from custom_components.chatassistant.door.audio.base import Vad

    eufy_vad = Vad()
    eufy_vad.feed(_f32_chunk(0.05))
    assert eufy_vad.end > 0.0

    wire = FakeWire()
    _, entity_id = await _register_camera(hass, wire)
    q: asyncio.Queue[bytes] = asyncio.Queue()
    proc = FakeSubprocess([_f32_chunk(0.0000056)], chunk_delay_s=0.0, hang=True)
    proc.live_queue = q
    for _ in range(8):
        q.put_nowait(_f32_chunk(0.0000056))
    with (
        _stream_source(return_value=STREAM_URL),
        patch.object(asyncio, "create_subprocess_exec", return_value=proc),
    ):
        async with open_camera_audio(
            hass, entity_id, echo_tail_s=0.0, stream_delay_s=0.0
        ) as channel:
            for _ in range(30):
                if len(channel._ambient_window) >= 5:
                    break
                await asyncio.sleep(0.01)
            q.put_nowait(_f32_chunk(0.05))
            for _ in range(10):
                q.put_nowait(_f32_chunk(0.0000056))
            pcm, end = await channel.listen(1)
            assert pcm == b""
            assert end == 0.0


def _click_boundary_chunks(amplitude: float = 1.0) -> tuple[bytes, bytes]:
    """One 1 ms click (16 samples) split across a 64 ms (1024-sample) boundary."""
    tail = array("f", [0.0] * 1016 + [amplitude] * 8)
    head = array("f", [amplitude] * 8 + [0.0] * 1016)
    if sys.byteorder != "little":
        tail.byteswap()
        head.byteswap()
    return tail.tobytes(), head.tobytes()


def test_1ms_click_across_block_boundary_ignored_and_quiet_speech_kept() -> None:
    """A 1 ms click split over two 64 ms blocks is neither speech nor extends a reply."""
    from custom_components.chatassistant.door.audio.base import Vad
    from custom_components.chatassistant.door.audio.stream import (
        MIN_CAMERA_THRESHOLD,
        MIN_SPEECH_ACTIVE_SAMPLES,
    )

    chunk_a, chunk_b = _click_boundary_chunks(1.0)
    vad = Vad(threshold=MIN_CAMERA_THRESHOLD, min_active_samples=MIN_SPEECH_ACTIVE_SAMPLES)
    assert vad.feed(chunk_a) is False
    assert vad.feed(chunk_b) is False
    assert vad.end == 0.0

    # Quiet continuous speech just above threshold must still be recognized
    quiet_vad = Vad(
        threshold=MIN_CAMERA_THRESHOLD, min_active_samples=MIN_SPEECH_ACTIVE_SAMPLES
    )
    sine = array(
        "f",
        [
            0.0007 * math.sin(2.0 * math.pi * 400.0 * i / 16000)
            for i in range(1024)
        ],
    )
    if sys.byteorder != "little":
        sine.byteswap()
    sine_chunk = sine.tobytes()
    for _ in range(5):
        quiet_vad.feed(sine_chunk)
    assert quiet_vad.end > 0.0

    # A 1 ms click across a block boundary after speech must not extend end or reset quiet
    saved_end = quiet_vad.end
    saved_mono = quiet_vad.monotonic_end
    quiet_vad.feed(chunk_a)
    assert quiet_vad.quiet == 1024
    quiet_vad.feed(chunk_b)
    assert quiet_vad.quiet == 2048
    assert quiet_vad.end == saved_end
    assert quiet_vad.monotonic_end == saved_mono


async def test_setup_audio_check_rejects_1ms_click_across_block_boundary() -> None:
    """Setup sound check (_probe_listener) must not pass on a single 1 ms click."""
    from custom_components.chatassistant.door.audio.registry import _probe_listener

    chunk_a, chunk_b = _click_boundary_chunks(1.0)
    silence = _silence_chunk()
    base = time.monotonic()
    chunks = iter(
        [
            (base + 0.05, silence),
            (base + 0.11, chunk_a),
            (base + 0.17, chunk_b),
            *((base + 0.23 + i * 0.064, silence) for i in range(30)),
        ]
    )

    class FakeListener:
        async def sample_ambient_rms(self) -> float:
            return 0.0000056

        def consume_ring_overflowed(self) -> bool:
            return False

        def set_playing(self, playing: bool, *, ended_at: float = 0.0) -> None:
            pass

        def camera_threshold(self, ambient_rms: float) -> float:
            return 0.0004

        async def next_chunk(self) -> tuple[float, bytes]:
            try:
                return next(chunks)
            except StopIteration:
                await asyncio.sleep(5.0)
                return time.monotonic(), silence

    class FakeSpeaker:
        last_ended_at = 0.0
        last_expected_duration_s = 0.5

        async def play(self, audio: bytes, started) -> None:
            started()
            self.last_ended_at = time.monotonic()

    res = await _probe_listener(FakeListener(), FakeSpeaker(), b"test")  # type: ignore[arg-type]
    assert res.ok is False
    assert res.error_key == "dialog_not_heard"
