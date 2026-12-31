"""Half-duplex Reolink camera audio transport for the autonomous door assistant."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
import logging
import math
import time

from homeassistant.components.camera import async_get_stream_source
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from .camera_talk import CameraTalk, Speaker, find_speaker
from .door_audio import RATE, Vad
from .privacy import redact_sensitive_text
from .transcription import _ffmpeg_binary

_LOGGER = logging.getLogger(__name__)

DEFAULT_ECHO_TAIL_S = 0.4
DEFAULT_STREAM_DELAY_S = 0.5
STREAM_CONNECT_TIMEOUT_S = 5.0
PCM_SAMPLE_BYTES = 4
PCM_CHUNK_BYTES = 4096
MAX_CONFIGURED_DELAY_S = 10.0


class CameraAudioError(HomeAssistantError):
    """Base error for Reolink camera door audio."""


class CameraUnavailableError(CameraAudioError):
    """The camera speaker or stream is unavailable or unloaded."""


class MissingAudioTrackError(CameraAudioError):
    """The camera stream ended without delivering any audio frames."""


@dataclass(frozen=True)
class CameraAudioMetrics:
    """Numeric latency measurements from a developer probe; no audio is saved."""

    time_to_first_audio_s: float
    stream_delay_s: float
    echo_tail_s: float


def _validate_delay(value: float, name: str) -> float:
    if not math.isfinite(value) or value < 0.0 or value > MAX_CONFIGURED_DELAY_S:
        raise ValueError(f"{name} must be between 0 and {MAX_CONFIGURED_DELAY_S} s")
    return float(value)


def _ffconcat_manifest(stream_url: str) -> bytes:
    """Encode the stream URL in an ffconcat manifest so it never enters argv."""
    if not stream_url or any(ch in stream_url for ch in ("\r", "\n", "\x00")):
        raise CameraUnavailableError("invalid camera stream source")
    escaped = stream_url.replace("'", "'\\''")
    return f"ffconcat version 1.0\nfile '{escaped}'\n".encode()


async def _terminate_process(proc: asyncio.subprocess.Process) -> None:
    if proc.returncode is None:
        proc.kill()
        await proc.wait()


async def _get_stream_url(hass: HomeAssistant, camera_entity: str) -> str:
    if "camera" not in hass.config.components:
        raise CameraUnavailableError("camera component is not loaded")
    try:
        async with asyncio.timeout(STREAM_CONNECT_TIMEOUT_S):
            url = await async_get_stream_source(hass, camera_entity)
    except TimeoutError as err:
        raise CameraUnavailableError("camera stream source timed out") from err
    except Exception as err:  # never log raw camera URLs
        _LOGGER.debug(
            "Camera stream source unavailable (%s)",
            redact_sensitive_text(type(err).__name__),
        )
        raise CameraUnavailableError("camera stream source unavailable") from err
    if not isinstance(url, str) or not url:
        raise CameraUnavailableError("camera stream has no source")
    return url


@asynccontextmanager
async def _open_stream_ffmpeg(
    hass: HomeAssistant, stream_url: str
) -> AsyncIterator[asyncio.subprocess.Process]:
    """Decode camera stream audio to 16 kHz mono f32le without credentials in argv."""
    manifest = _ffconcat_manifest(stream_url)
    proc = await asyncio.create_subprocess_exec(
        _ffmpeg_binary(hass),
        "-v",
        "error",
        "-protocol_whitelist",
        "pipe,rtsp,rtsps,tcp,udp,rtp,tls,http,https",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        "pipe:0",
        "-vn",
        "-sn",
        "-dn",
        "-ar",
        str(RATE),
        "-ac",
        "1",
        "-f",
        "f32le",
        "-flush_packets",
        "1",
        "pipe:1",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        if proc.stdin is None or proc.stdout is None:
            raise CameraAudioError("missing ffmpeg pipe")
        try:
            proc.stdin.write(manifest)
            await proc.stdin.drain()
            proc.stdin.close()
        except (BrokenPipeError, ConnectionResetError):
            pass
        yield proc
    finally:
        await _terminate_process(proc)


class CameraDoorAudio:
    """DoorAudio implementation backed by CameraTalk and HA's camera stream."""

    def __init__(
        self,
        hass: HomeAssistant,
        speaker: Speaker,
        camera_entity: str,
        *,
        echo_tail_s: float = DEFAULT_ECHO_TAIL_S,
        stream_delay_s: float = DEFAULT_STREAM_DELAY_S,
    ) -> None:
        self._hass = hass
        self._speaker = speaker
        self._camera_entity = camera_entity
        self._echo_tail_s = _validate_delay(echo_tail_s, "echo_tail_s")
        self._stream_delay_s = _validate_delay(stream_delay_s, "stream_delay_s")
        self._last_play_end = 0.0
        self._last_time_to_first_audio_s = 0.0
        self._last_stream_delay_s = self._stream_delay_s
        self._closed = False
        self._active_proc: asyncio.subprocess.Process | None = None

    def _ensure_ready(self) -> None:
        if self._closed or self._speaker.entry.state is not ConfigEntryState.LOADED:
            raise CameraUnavailableError("camera speaker unavailable")

    async def close(self) -> None:
        """Stop any active stream decoder and mark the channel closed."""
        self._closed = True
        proc = self._active_proc
        self._active_proc = None
        if proc is not None:
            await _terminate_process(proc)

    async def play(self, audio: bytes, started: Callable[[], None]) -> None:
        """Speak one TTS clip through CameraTalk and return after playback ends."""
        self._ensure_ready()
        call_at = time.monotonic()
        did_start = False

        def on_started() -> None:
            nonlocal did_start
            did_start = True
            self._last_time_to_first_audio_s = max(0.0, time.monotonic() - call_at)
            started()

        talk = CameraTalk(
            self._hass,
            self._speaker,
            started=on_started,
            raise_errors=True,
        )
        try:
            await talk.run(audio)
        finally:
            if did_start:
                self._last_play_end = time.monotonic()

    async def _read_chunk(self, reader: asyncio.StreamReader) -> bytes:
        chunk = await reader.readexactly(PCM_CHUNK_BYTES)
        self._ensure_ready()
        return chunk

    async def listen(self, seconds: int) -> tuple[bytes, float]:
        """Listen to the HA camera stream after the echo window and return PCM16."""
        if seconds <= 0:
            return b"", 0.0
        self._ensure_ready()
        stream_url = await _get_stream_url(self._hass, self._camera_entity)
        discard_until = (
            self._last_play_end + self._echo_tail_s + self._stream_delay_s
            if self._last_play_end > 0.0
            else 0.0
        )
        vad = Vad()
        async with _open_stream_ffmpeg(self._hass, stream_url) as proc:
            self._active_proc = proc
            try:
                assert proc.stdout is not None
                reader = proc.stdout
                open_at = time.monotonic()
                try:
                    async with asyncio.timeout(STREAM_CONNECT_TIMEOUT_S):
                        first_chunk = await self._read_chunk(reader)
                except asyncio.IncompleteReadError as err:
                    raise MissingAudioTrackError(
                        "camera stream has no audio track"
                    ) from err
                except TimeoutError as err:
                    raise CameraUnavailableError(
                        "camera stream timed out before audio"
                    ) from err

                first_at = time.monotonic()
                self._last_stream_delay_s = max(0.0, first_at - open_at)

                # Discard buffered or echoed audio until playback + echo tail + stream delay.
                chunk: bytes | None = first_chunk
                if first_at < discard_until:
                    chunk = None
                    try:
                        async with asyncio.timeout(
                            max(0.1, discard_until - first_at)
                            + STREAM_CONNECT_TIMEOUT_S
                        ):
                            while time.monotonic() < discard_until:
                                await self._read_chunk(reader)
                    except asyncio.IncompleteReadError as err:
                        raise CameraUnavailableError(
                            "camera stream ended during echo window"
                        ) from err
                    except TimeoutError as err:
                        raise CameraUnavailableError(
                            "camera stream stalled during echo window"
                        ) from err

                max_bytes = seconds * RATE * PCM_SAMPLE_BYTES
                try:
                    async with asyncio.timeout(seconds):
                        if chunk is not None and vad.feed(chunk):
                            chunk = None
                        else:
                            chunk = None
                            while len(vad.audio) < max_bytes:
                                if vad.feed(await self._read_chunk(reader)):
                                    break
                except TimeoutError:
                    pass
                except asyncio.IncompleteReadError as err:
                    raise CameraUnavailableError(
                        "camera stream lost during listen"
                    ) from err
            finally:
                self._active_proc = None

        pcm = await self._hass.async_add_executor_job(vad.normalized)
        return pcm, vad.end

    async def measure(self, audio: bytes) -> CameraAudioMetrics:
        """Measure time-to-first-audio, stream delay, and echo tail without saving audio."""
        self._ensure_ready()
        await self.play(audio, lambda: None)
        stream_url = await _get_stream_url(self._hass, self._camera_entity)
        async with _open_stream_ffmpeg(self._hass, stream_url) as proc:
            self._active_proc = proc
            try:
                assert proc.stdout is not None
                open_at = time.monotonic()
                try:
                    async with asyncio.timeout(STREAM_CONNECT_TIMEOUT_S):
                        await self._read_chunk(proc.stdout)
                except asyncio.IncompleteReadError as err:
                    raise MissingAudioTrackError(
                        "camera stream has no audio track"
                    ) from err
                except TimeoutError as err:
                    raise CameraUnavailableError(
                        "camera stream timed out before audio"
                    ) from err
                self._last_stream_delay_s = max(0.0, time.monotonic() - open_at)
            finally:
                self._active_proc = None
        return CameraAudioMetrics(
            time_to_first_audio_s=self._last_time_to_first_audio_s,
            stream_delay_s=self._last_stream_delay_s,
            echo_tail_s=self._echo_tail_s,
        )


@asynccontextmanager
async def open_camera_audio(
    hass: HomeAssistant,
    camera_entity: str,
    *,
    talk_entity: str | None = None,
    echo_tail_s: float = DEFAULT_ECHO_TAIL_S,
    stream_delay_s: float = DEFAULT_STREAM_DELAY_S,
) -> AsyncIterator[CameraDoorAudio]:
    """Open a half-duplex Reolink camera audio channel and clean up on exit."""
    camera_spec: dict[str, str] = {"camera_entity": camera_entity}
    if talk_entity:
        camera_spec["talk_entity"] = talk_entity
    speaker = find_speaker(hass, camera_spec)
    if speaker is None:
        raise CameraUnavailableError("camera speaker unavailable")
    await _get_stream_url(hass, camera_entity)
    channel = CameraDoorAudio(
        hass,
        speaker,
        camera_entity,
        echo_tail_s=echo_tail_s,
        stream_delay_s=stream_delay_s,
    )
    try:
        yield channel
    finally:
        await channel.close()


async def measure_camera_audio(
    hass: HomeAssistant,
    camera_entity: str,
    audio: bytes,
    *,
    talk_entity: str | None = None,
    echo_tail_s: float = DEFAULT_ECHO_TAIL_S,
    stream_delay_s: float = DEFAULT_STREAM_DELAY_S,
) -> CameraAudioMetrics:
    """Developer probe: return numeric timings only, never store recordings."""
    async with open_camera_audio(
        hass,
        camera_entity,
        talk_entity=talk_entity,
        echo_tail_s=echo_tail_s,
        stream_delay_s=stream_delay_s,
    ) as channel:
        return await channel.measure(audio)
