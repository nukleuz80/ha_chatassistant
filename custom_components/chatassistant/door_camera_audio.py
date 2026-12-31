"""Half-duplex Reolink camera audio transport for the autonomous door assistant."""

from __future__ import annotations

from array import array
import asyncio
from collections import deque
from collections.abc import AsyncIterator, Callable, Iterable
from contextlib import asynccontextmanager
from dataclasses import dataclass
import logging
import math
import sys
import time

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
STREAM_START_TIMEOUT_S = 15.0
STREAM_STALL_TIMEOUT_S = 5.0
PCM_SAMPLE_BYTES = 4
PCM_CHUNK_BYTES = 4096
MAX_CONFIGURED_DELAY_S = 10.0
MAX_BUFFER_CHUNKS = 250
VAD_THRESHOLD = 0.01
MIN_CAMERA_THRESHOLD = 0.0015
MAX_CAMERA_THRESHOLD = VAD_THRESHOLD
AMBIENT_SAMPLE_S = 0.5
AMBIENT_WINDOW_CHUNKS = 78
NOISE_FACTOR = 3.0
MAX_AMBIENT_RMS = 0.2
FFMPEG_PROBESIZE = "32768"
FFMPEG_ANALYZEDURATION = "500000"


class CameraAudioError(HomeAssistantError):
    """Base error for Reolink camera door audio."""


class CameraUnavailableError(CameraAudioError):
    """The camera speaker or stream is unavailable or unloaded."""


class MissingAudioTrackError(CameraAudioError):
    """The camera stream ended without delivering any audio frames."""


@dataclass(frozen=True)
class CameraAudioMetrics:
    """Numeric latency and level measurements from a probe; no audio is saved."""

    stream_start_s: float
    stream_delay_s: float | None
    echo_tail_s: float | None
    time_to_first_audio_s: float
    ambient_rms: float = 0.0
    speaking_peak_rms: float = 0.0
    post_speak_peak_rms: float = 0.0
    threshold_rms: float = MIN_CAMERA_THRESHOLD
    speaking_chunks: int = 0


def _validate_delay(value: float, name: str) -> float:
    if not math.isfinite(value) or value < 0.0 or value > MAX_CONFIGURED_DELAY_S:
        raise ValueError(f"{name} must be between 0 and {MAX_CONFIGURED_DELAY_S} s")
    return float(value)


def _ffconcat_manifest(stream_url: str) -> bytes:
    """Encode the stream URL and input options in an ffconcat manifest."""
    if not stream_url or any(ch in stream_url for ch in ("\r", "\n", "\x00")):
        raise CameraUnavailableError("invalid camera stream source")
    escaped = stream_url.replace("'", "'\\''")
    lines = ["ffconcat version 1.0", f"file '{escaped}'"]
    if stream_url.lower().startswith(("rtsp://", "rtsps://")):
        lines.append("option rtsp_transport tcp")
    lines.append(f"option probesize {FFMPEG_PROBESIZE}")
    lines.append(f"option analyzeduration {FFMPEG_ANALYZEDURATION}")
    return ("\n".join(lines) + "\n").encode()


def _ambient_percentile(samples: Iterable[float]) -> float:
    """Return a low (20th) percentile RMS so short voices do not raise the floor."""
    ordered = sorted(samples)
    if not ordered:
        return 0.0
    return ordered[len(ordered) // 5]


def _chunk_rms(chunk: bytes) -> float:
    samples = array("f", chunk)
    if sys.byteorder != "little":
        samples.byteswap()
    if not samples:
        return 0.0
    return math.sqrt(sum(sample * sample for sample in samples) / len(samples))


async def _terminate_process(proc: asyncio.subprocess.Process) -> None:
    if proc.returncode is None:
        proc.kill()
        await proc.wait()


async def _get_stream_url(hass: HomeAssistant, camera_entity: str) -> str:
    if "camera" not in hass.config.components:
        raise CameraUnavailableError("camera component is not loaded")
    try:
        from homeassistant.components.camera import async_get_stream_source

        async with asyncio.timeout(STREAM_START_TIMEOUT_S):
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
) -> AsyncIterator[tuple[asyncio.subprocess.Process, asyncio.StreamReader]]:
    """Decode camera stream audio to 16 kHz mono f32le without credentials in argv."""
    manifest = _ffconcat_manifest(stream_url)
    proc = await asyncio.create_subprocess_exec(
        _ffmpeg_binary(hass),
        "-v",
        "error",
        "-protocol_whitelist",
        "pipe,file,rtsp,rtsps,tcp,udp,rtp,tls,http,https",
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
        yield proc, proc.stdout
    finally:
        await _terminate_process(proc)


class CameraDoorAudio:
    """DoorAudio implementation with a persistent HA camera stream reader."""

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
        self._stream_start_s = 0.0
        self._ambient_rms = 0.0
        self._ambient_window: deque[float] = deque(maxlen=AMBIENT_WINDOW_CHUNKS)
        self._playing = False
        self._closed = False
        self._active_proc: asyncio.subprocess.Process | None = None
        self._ring: deque[tuple[int, float, bytes]] = deque(maxlen=MAX_BUFFER_CHUNKS)
        self._seq = 0
        self._consumed_seq = 0
        self._cond = asyncio.Condition()
        self._ready = asyncio.Event()
        self._stream_error: Exception | None = None
        self._reader_task: asyncio.Task[None] | None = None

    def _ensure_ready(self) -> None:
        if self._closed or self._speaker.entry.state is not ConfigEntryState.LOADED:
            raise CameraUnavailableError("camera speaker unavailable")
        if self._stream_error is not None:
            raise self._stream_error

    async def start(self) -> None:
        """Start the persistent stream reader and wait for the first audio chunk."""
        if self._reader_task is not None:
            return
        self._reader_task = self._hass.async_create_background_task(
            self._reader_loop(),
            "door camera audio stream",
            eager_start=False,
        )
        try:
            async with asyncio.timeout(STREAM_START_TIMEOUT_S):
                await self._ready.wait()
        except TimeoutError as err:
            await self.close()
            raise CameraUnavailableError(
                "camera stream timed out before audio"
            ) from err
        if self._stream_error is not None:
            stream_err = self._stream_error
            await self.close()
            raise stream_err

    async def _reader_loop(self) -> None:
        reconnected = False
        try:
            while not self._closed:
                stream_url = await _get_stream_url(self._hass, self._camera_entity)
                open_at = time.monotonic()
                got_first = False
                dropped = False
                async with _open_stream_ffmpeg(self._hass, stream_url) as (
                    proc,
                    reader,
                ):
                    self._active_proc = proc
                    try:
                        while not self._closed:
                            if not got_first:
                                try:
                                    async with asyncio.timeout(STREAM_START_TIMEOUT_S):
                                        chunk = await reader.readexactly(
                                            PCM_CHUNK_BYTES
                                        )
                                except asyncio.IncompleteReadError as err:
                                    if self._ready.is_set() and not reconnected:
                                        dropped = True
                                        break
                                    if self._ready.is_set():
                                        raise CameraUnavailableError(
                                            "camera stream lost after reconnect"
                                        ) from err
                                    raise MissingAudioTrackError(
                                        "camera stream has no audio track"
                                    ) from err
                                except TimeoutError as err:
                                    raise CameraUnavailableError(
                                        "camera stream timed out before audio"
                                    ) from err
                                got_first = True
                                self._stream_start_s = max(
                                    0.0, time.monotonic() - open_at
                                )
                                self._ready.set()
                            else:
                                try:
                                    async with asyncio.timeout(STREAM_STALL_TIMEOUT_S):
                                        chunk = await reader.readexactly(
                                            PCM_CHUNK_BYTES
                                        )
                                except (asyncio.IncompleteReadError, TimeoutError):
                                    dropped = True
                                    break
                            chunk_at = time.monotonic()
                            echo_until = (
                                self._last_play_end
                                + self._echo_tail_s
                                + self._stream_delay_s
                                if self._last_play_end > 0.0
                                else 0.0
                            )
                            if not self._playing and chunk_at >= echo_until:
                                self._ambient_window.append(_chunk_rms(chunk))
                                self._ambient_rms = _ambient_percentile(
                                    self._ambient_window
                                )
                            async with self._cond:
                                self._seq += 1
                                self._ring.append((self._seq, chunk_at, chunk))
                                self._cond.notify_all()
                    finally:
                        self._active_proc = None
                if self._closed:
                    break
                if dropped and not reconnected:
                    reconnected = True
                    continue
                raise CameraUnavailableError("camera stream lost after reconnect")
        except CameraAudioError as err:
            self._stream_error = err
            self._ready.set()
            async with self._cond:
                self._cond.notify_all()
        except Exception as err:  # noqa: BLE001 - never log raw URLs or subprocess arguments
            _LOGGER.debug(
                "Camera stream reader failed (%s)",
                redact_sensitive_text(type(err).__name__),
            )
            self._stream_error = CameraUnavailableError("camera stream failed")
            self._ready.set()
            async with self._cond:
                self._cond.notify_all()

    async def close(self) -> None:
        """Stop the persistent stream reader and any active ffmpeg process."""
        self._closed = True
        task = self._reader_task
        self._reader_task = None
        if task is not None and not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        proc = self._active_proc
        self._active_proc = None
        if proc is not None:
            await _terminate_process(proc)
        async with self._cond:
            self._cond.notify_all()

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
        self._playing = True
        try:
            await talk.run(audio)
        finally:
            self._playing = False
            if did_start:
                self._last_play_end = time.monotonic()

    async def _next_chunk(self) -> tuple[float, bytes]:
        async with self._cond:
            while True:
                self._ensure_ready()
                for seq, chunk_at, chunk in self._ring:
                    if seq > self._consumed_seq:
                        self._consumed_seq = seq
                        return chunk_at, chunk
                await self._cond.wait()

    def _camera_threshold(self, ambient_rms: float) -> float:
        return min(
            MAX_CAMERA_THRESHOLD,
            max(MIN_CAMERA_THRESHOLD, ambient_rms * NOISE_FACTOR),
        )

    async def listen(self, seconds: int) -> tuple[bytes, float]:
        """Read from the running stream after the echo window and return PCM16."""
        if seconds <= 0:
            return b"", 0.0
        self._ensure_ready()
        discard_until = (
            self._last_play_end + self._echo_tail_s + self._stream_delay_s
            if self._last_play_end > 0.0
            else 0.0
        )
        vad = Vad(threshold=self._camera_threshold(self._ambient_rms))
        max_bytes = seconds * RATE * PCM_SAMPLE_BYTES
        pending: bytes | None = None

        if discard_until > 0.0:
            try:
                async with asyncio.timeout(
                    max(0.1, discard_until - time.monotonic()) + STREAM_START_TIMEOUT_S
                ):
                    while True:
                        chunk_at, chunk = await self._next_chunk()
                        if chunk_at >= discard_until:
                            pending = chunk
                            break
            except TimeoutError as err:
                raise CameraUnavailableError(
                    "camera stream stalled during echo window"
                ) from err

        try:
            async with asyncio.timeout(seconds):
                if pending is not None and vad.feed(pending):
                    pending = None
                else:
                    pending = None
                    while len(vad.audio) < max_bytes:
                        _, chunk = await self._next_chunk()
                        if vad.feed(chunk):
                            break
        except TimeoutError:
            pass

        self._ensure_ready()
        pcm = await self._hass.async_add_executor_job(vad.normalized)
        return pcm, vad.end

    async def _measure_ambient_rms(self) -> float:
        """Sample ambient stream noise over a quiet window before playing."""
        samples: list[float] = []
        try:
            async with asyncio.timeout(AMBIENT_SAMPLE_S):
                for _ in range(8):
                    _, chunk = await self._next_chunk()
                    samples.append(_chunk_rms(chunk))
        except TimeoutError:
            pass
        if samples:
            ambient_rms = _ambient_percentile(samples)
            self._ambient_rms = ambient_rms
            return ambient_rms
        return self._ambient_rms

    async def measure(self, audio: bytes) -> CameraAudioMetrics:
        """Play a test tone on the running stream and measure latencies; save nothing."""
        self._ensure_ready()
        ambient_rms = await self._measure_ambient_rms()
        t_started: float | None = None

        def on_started() -> None:
            nonlocal t_started
            t_started = time.monotonic()

        await self.play(audio, on_started)
        if t_started is None:
            raise CameraAudioError("playback did not start")
        t_play_end = self._last_play_end
        threshold = self._camera_threshold(ambient_rms)
        too_loud = ambient_rms >= MAX_AMBIENT_RMS

        speaking_chunks = 0
        speaking_peak_rms = 0.0
        post_speak_peak_rms = 0.0
        t_stream_first: float | None = None
        t_stream_last: float | None = None
        quiet_chunks = 0
        probe_window_s = max(1.5, self._stream_delay_s + self._echo_tail_s + 1.0)
        try:
            async with asyncio.timeout(probe_window_s):
                while True:
                    chunk_at, chunk = await self._next_chunk()
                    if chunk_at < t_started:
                        continue
                    rms = _chunk_rms(chunk)
                    if chunk_at <= t_play_end:
                        speaking_chunks += 1
                        speaking_peak_rms = max(speaking_peak_rms, rms)
                    elif chunk_at <= t_play_end + 1.0:
                        post_speak_peak_rms = max(post_speak_peak_rms, rms)
                    if not too_loud and rms >= threshold:
                        if t_stream_first is None:
                            t_stream_first = chunk_at
                        t_stream_last = chunk_at
                        quiet_chunks = 0
                    elif t_stream_first is not None:
                        quiet_chunks += 1
                        if quiet_chunks >= 8 and time.monotonic() >= t_play_end + 1.0:
                            break
                    elif time.monotonic() >= t_play_end + 1.0 and too_loud:
                        break
        except TimeoutError:
            pass

        if too_loud or t_stream_first is None or t_stream_last is None:
            stream_delay_s: float | None = None
            echo_tail_s: float | None = None
        else:
            stream_delay_s = max(0.0, t_stream_first - t_started)
            echo_tail_s = max(0.0, (t_stream_last - t_play_end) - stream_delay_s)

        return CameraAudioMetrics(
            stream_start_s=self._stream_start_s,
            stream_delay_s=stream_delay_s,
            echo_tail_s=echo_tail_s,
            time_to_first_audio_s=self._last_time_to_first_audio_s,
            ambient_rms=ambient_rms,
            speaking_peak_rms=speaking_peak_rms,
            post_speak_peak_rms=post_speak_peak_rms,
            threshold_rms=threshold,
            speaking_chunks=speaking_chunks,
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
    """Open a persistent half-duplex Reolink audio channel and clean up on exit."""
    camera_spec: dict[str, str] = {"camera_entity": camera_entity}
    if talk_entity:
        camera_spec["talk_entity"] = talk_entity
    speaker = find_speaker(hass, camera_spec)
    if speaker is None:
        raise CameraUnavailableError("camera speaker unavailable")
    channel = CameraDoorAudio(
        hass,
        speaker,
        camera_entity,
        echo_tail_s=echo_tail_s,
        stream_delay_s=stream_delay_s,
    )
    try:
        await channel.start()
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
