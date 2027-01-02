"""Persistent Home Assistant camera stream listener for door dialogs."""

from __future__ import annotations

from array import array
import asyncio
from collections import deque
from collections.abc import AsyncIterator, Callable, Iterable
from contextlib import asynccontextmanager
import logging
import math
import sys
import time

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from ...privacy import redact_sensitive_text
from ...transcription import _ffmpeg_binary
from .base import (
    RATE,
    CameraAudioError,
    CameraUnavailableError,
    MissingAudioTrackError,
    Vad,
)

_LOGGER = logging.getLogger(__name__)

DEFAULT_ECHO_TAIL_S = 0.4
DEFAULT_STREAM_DELAY_S = 0.5
STREAM_START_TIMEOUT_S = 15.0
STREAM_STALL_TIMEOUT_S = 5.0
PCM_SAMPLE_BYTES = 4
PCM_CHUNK_BYTES = 4096
MAX_CONFIGURED_DELAY_S = 10.0
MAX_BUFFER_CHUNKS = 1000
VAD_THRESHOLD = 0.01
MIN_CAMERA_THRESHOLD = 0.0004
MAX_CAMERA_THRESHOLD = VAD_THRESHOLD
MIN_SPEECH_ACTIVE_SAMPLES = 128 * RATE // 1000
AMBIENT_SAMPLE_S = 0.5
AMBIENT_WINDOW_CHUNKS = 78
NOISE_FACTOR = 3.0
MAX_AMBIENT_RMS = 0.2
FFMPEG_PROBESIZE = "32768"
FFMPEG_ANALYZEDURATION = "500000"


def validate_delay(value: float, name: str) -> float:
    """Validate a configured delay in seconds."""
    if not math.isfinite(value) or value < 0.0 or value > MAX_CONFIGURED_DELAY_S:
        raise ValueError(f"{name} must be between 0 and {MAX_CONFIGURED_DELAY_S} s")
    return float(value)


def ffconcat_manifest(stream_url: str) -> bytes:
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


def ambient_percentile(samples: Iterable[float]) -> float:
    """Return a low (20th) percentile RMS so short voices do not raise the floor."""
    ordered = sorted(samples)
    if not ordered:
        return 0.0
    return ordered[len(ordered) // 5]


def chunk_rms(chunk: bytes) -> float:
    """Return the RMS amplitude of one mono f32le PCM chunk."""
    samples = array("f", chunk)
    if sys.byteorder != "little":
        samples.byteswap()
    if not samples:
        return 0.0
    return math.sqrt(sum(sample * sample for sample in samples) / len(samples))


async def terminate_process(proc: asyncio.subprocess.Process) -> None:
    """Kill and reap a subprocess if still running."""
    if proc.returncode is None:
        proc.kill()
        await proc.wait()


async def get_stream_url(hass: HomeAssistant, camera_entity: str) -> str:
    """Fetch the camera stream source from Home Assistant without logging URLs."""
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
async def open_stream_ffmpeg(
    hass: HomeAssistant, stream_url: str
) -> AsyncIterator[tuple[asyncio.subprocess.Process, asyncio.StreamReader]]:
    """Decode camera stream audio to 16 kHz mono f32le without credentials in argv."""
    manifest = ffconcat_manifest(stream_url)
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
        await terminate_process(proc)


class StreamAudioListener:
    """AudioListener reading from a persistent HA camera stream."""

    def __init__(
        self,
        hass: HomeAssistant,
        camera_entity: str,
        *,
        echo_tail_s: float = DEFAULT_ECHO_TAIL_S,
        stream_delay_s: float = DEFAULT_STREAM_DELAY_S,
        ensure_active: Callable[[], None] | None = None,
    ) -> None:
        self._hass = hass
        self._camera_entity = camera_entity
        self._echo_tail_s = validate_delay(echo_tail_s, "echo_tail_s")
        self._stream_delay_s = validate_delay(stream_delay_s, "stream_delay_s")
        self._ensure_active = ensure_active
        self._last_play_end = 0.0
        self._stream_start_s = 0.0
        self._ambient_rms = 0.0
        self._ambient_window: deque[float] = deque(maxlen=AMBIENT_WINDOW_CHUNKS)
        self._playing = False
        self._closed = False
        self._active_proc: asyncio.subprocess.Process | None = None
        self._ring: deque[tuple[int, float, bytes]] = deque(maxlen=MAX_BUFFER_CHUNKS)
        self._ring_overflowed = False
        self._seq = 0
        self._consumed_seq = 0
        self._cond = asyncio.Condition()
        self._ready = asyncio.Event()
        self._stream_error: Exception | None = None
        self._reader_task: asyncio.Task[None] | None = None
        self._bound_entry_id: str | None = None
        self._bound_channel: int | None = None
        self._capture_camera_identity()

    def _camera_channel(self) -> int | None:
        """Read the camera entity's channel if exposed by the platform."""
        cam_comp = self._hass.data.get("camera")
        get_entity = getattr(cam_comp, "get_entity", None)
        if not callable(get_entity):
            return None
        entity = get_entity(self._camera_entity)
        channel = getattr(entity, "_channel", None)
        return channel if isinstance(channel, int) else None

    def _capture_camera_identity(self) -> None:
        """Pin the original camera config entry and channel when available."""
        known = er.async_get(self._hass).async_get(self._camera_entity)
        if known is not None and known.config_entry_id:
            self._bound_entry_id = known.config_entry_id
        self._bound_channel = self._camera_channel()

    def _check_camera_identity(self) -> None:
        """Abort if the camera entity moved to a different config entry or channel."""
        if self._bound_entry_id is not None:
            known = er.async_get(self._hass).async_get(self._camera_entity)
            if known is None or known.config_entry_id != self._bound_entry_id:
                raise CameraUnavailableError("camera stream entry changed")
        if self._bound_channel is not None:
            channel = self._camera_channel()
            if channel is not None and channel != self._bound_channel:
                raise CameraUnavailableError("camera stream channel changed")

    def ensure_ready(self) -> None:
        """Raise if the listener is closed, failed, or its owner is inactive."""
        if self._closed:
            raise CameraUnavailableError("camera stream closed")
        self._check_camera_identity()
        if self._ensure_active is not None:
            self._ensure_active()
        if self._stream_error is not None:
            raise self._stream_error

    def consume_ring_overflowed(self) -> bool:
        """Return and clear whether unconsumed chunks were evicted from the ring."""
        overflowed = self._ring_overflowed
        self._ring_overflowed = False
        return overflowed

    def set_playing(self, playing: bool, *, ended_at: float = 0.0) -> None:
        """Track playback state so ambient sampling pauses and echo window updates."""
        self._playing = playing
        if ended_at > 0.0:
            self._last_play_end = ended_at

    def camera_threshold(self, ambient_rms: float) -> float:
        """Derive a capped VAD threshold from the measured ambient RMS."""
        return min(
            MAX_CAMERA_THRESHOLD,
            max(MIN_CAMERA_THRESHOLD, ambient_rms * NOISE_FACTOR),
        )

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
                self.ensure_ready()
                stream_url = await get_stream_url(self._hass, self._camera_entity)
                self.ensure_ready()
                open_at = time.monotonic()
                got_first = False
                dropped = False
                async with open_stream_ffmpeg(self._hass, stream_url) as (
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
                            self.ensure_ready()
                            chunk_at = time.monotonic()
                            echo_until = (
                                self._last_play_end
                                + self._echo_tail_s
                                + self._stream_delay_s
                                if self._last_play_end > 0.0
                                else 0.0
                            )
                            if not self._playing and chunk_at >= echo_until:
                                self._ambient_window.append(chunk_rms(chunk))
                                self._ambient_rms = ambient_percentile(
                                    self._ambient_window
                                )
                            async with self._cond:
                                if (
                                    self._ring.maxlen is not None
                                    and len(self._ring) >= self._ring.maxlen
                                    and self._ring[0][0] > self._consumed_seq
                                ):
                                    self._ring_overflowed = True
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
        except Exception as err:  # noqa: BLE001 - never log raw URLs or arguments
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
            await terminate_process(proc)
        async with self._cond:
            self._cond.notify_all()

    async def next_chunk(self) -> tuple[float, bytes]:
        """Wait for and return the next unconsumed (timestamp, f32le chunk)."""
        async with self._cond:
            while True:
                self.ensure_ready()
                for seq, chunk_at, chunk in self._ring:
                    if seq > self._consumed_seq:
                        self._consumed_seq = seq
                        return chunk_at, chunk
                await self._cond.wait()

    async def sample_ambient_rms(self) -> float:
        """Sample ambient stream noise over a quiet window before playing."""
        samples: list[float] = []
        try:
            async with asyncio.timeout(AMBIENT_SAMPLE_S):
                for _ in range(8):
                    _, chunk = await self.next_chunk()
                    samples.append(chunk_rms(chunk))
        except TimeoutError:
            pass
        if samples:
            ambient_rms = ambient_percentile(samples)
            self._ambient_rms = ambient_rms
            return ambient_rms
        return self._ambient_rms

    async def listen(self, seconds: int) -> tuple[bytes, float]:
        """Read from the running stream after the echo window and return PCM16."""
        if seconds <= 0:
            return b"", 0.0
        self.ensure_ready()
        discard_until = (
            self._last_play_end + self._echo_tail_s + self._stream_delay_s
            if self._last_play_end > 0.0
            else 0.0
        )
        vad = Vad(
            threshold=self.camera_threshold(self._ambient_rms),
            min_active_samples=MIN_SPEECH_ACTIVE_SAMPLES,
        )
        max_bytes = seconds * RATE * PCM_SAMPLE_BYTES
        pending: bytes | None = None

        if discard_until > 0.0:
            try:
                async with asyncio.timeout(
                    max(0.1, discard_until - time.monotonic()) + STREAM_START_TIMEOUT_S
                ):
                    while True:
                        chunk_at, chunk = await self.next_chunk()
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
                        _, chunk = await self.next_chunk()
                        if vad.feed(chunk):
                            break
        except TimeoutError:
            pass

        self.ensure_ready()
        pcm = await self._hass.async_add_executor_job(vad.normalized)
        return pcm, vad.end


@asynccontextmanager
async def open_stream_listener(
    hass: HomeAssistant,
    camera_entity: str,
    *,
    echo_tail_s: float = DEFAULT_ECHO_TAIL_S,
    stream_delay_s: float = DEFAULT_STREAM_DELAY_S,
    ensure_active: Callable[[], None] | None = None,
) -> AsyncIterator[StreamAudioListener]:
    """Open a persistent camera stream listener and clean up on exit."""
    listener = StreamAudioListener(
        hass,
        camera_entity,
        echo_tail_s=echo_tail_s,
        stream_delay_s=stream_delay_s,
        ensure_active=ensure_active,
    )
    try:
        await listener.start()
        yield listener
    finally:
        await listener.close()
