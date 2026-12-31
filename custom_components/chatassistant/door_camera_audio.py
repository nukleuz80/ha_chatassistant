"""Half-duplex Reolink camera door audio composed from stream + Reolink adapters."""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
import time

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant

from .door.audio.base import (
    CameraAudioError,
    CameraUnavailableError,
    MissingAudioTrackError,
)
from .door.audio.reolink import ReolinkAudioSpeaker, Speaker, find_speaker
from .door.audio.stream import (
    AMBIENT_SAMPLE_S,
    AMBIENT_WINDOW_CHUNKS,
    DEFAULT_ECHO_TAIL_S,
    DEFAULT_STREAM_DELAY_S,
    FFMPEG_ANALYZEDURATION,
    FFMPEG_PROBESIZE,
    MAX_AMBIENT_RMS,
    MAX_BUFFER_CHUNKS,
    MAX_CAMERA_THRESHOLD,
    MAX_CONFIGURED_DELAY_S,
    MIN_CAMERA_THRESHOLD,
    NOISE_FACTOR,
    PCM_CHUNK_BYTES,
    PCM_SAMPLE_BYTES,
    STREAM_STALL_TIMEOUT_S,
    STREAM_START_TIMEOUT_S,
    VAD_THRESHOLD,
    StreamAudioListener,
    chunk_rms as _chunk_rms,
    ffconcat_manifest as _ffconcat_manifest,
    validate_delay as _validate_delay,
)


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
    expected_duration_s: float = 0.0
    packet_wait_median_s: float = 0.0
    packet_wait_max_s: float = 0.0
    ring_overflowed: bool = False


class CameraDoorAudio:
    """DoorAudio composed from StreamAudioListener (hear) and ReolinkAudioSpeaker (speak)."""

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
        self._reolink = ReolinkAudioSpeaker(hass, speaker)
        self._listener = StreamAudioListener(
            hass,
            camera_entity,
            echo_tail_s=self._echo_tail_s,
            stream_delay_s=self._stream_delay_s,
            ensure_active=self._ensure_loaded,
        )
        self._last_play_end = 0.0
        self._last_time_to_first_audio_s = 0.0

    def _ensure_loaded(self) -> None:
        if self._speaker.entry.state is not ConfigEntryState.LOADED:
            raise CameraUnavailableError("camera speaker unavailable")

    @property
    def _ambient_window(self) -> deque[float]:
        return self._listener._ambient_window

    @property
    def _ambient_rms(self) -> float:
        return self._listener._ambient_rms

    @property
    def _ring(self) -> deque[tuple[int, float, bytes]]:
        return self._listener._ring

    @property
    def _stream_error(self) -> Exception | None:
        return self._listener._stream_error

    def _camera_threshold(self, ambient_rms: float) -> float:
        return self._listener.camera_threshold(ambient_rms)

    async def start(self) -> None:
        await self._listener.start()

    async def close(self) -> None:
        await self._listener.close()

    async def play(self, audio: bytes, started: Callable[[], None]) -> None:
        """Speak one TTS clip through ReolinkAudioSpeaker and return after playback ends."""
        self._listener.ensure_ready()
        call_at = time.monotonic()
        did_start = False

        def on_started() -> None:
            nonlocal did_start
            did_start = True
            self._last_time_to_first_audio_s = max(0.0, time.monotonic() - call_at)
            started()

        self._listener.set_playing(True)
        try:
            await self._reolink.play(audio, on_started)
        finally:
            ended_at = (
                self._reolink.last_ended_at or time.monotonic() if did_start else 0.0
            )
            if ended_at > 0.0:
                self._last_play_end = ended_at
            self._listener.set_playing(False, ended_at=ended_at)

    async def listen(self, seconds: int) -> tuple[bytes, float]:
        return await self._listener.listen(seconds)

    async def measure(self, audio: bytes) -> CameraAudioMetrics:
        """Play a test tone on the running stream and measure latencies; save nothing."""
        self._listener.ensure_ready()
        ambient_rms = await self._listener.sample_ambient_rms()
        t_started: float | None = None

        def on_started() -> None:
            nonlocal t_started
            t_started = time.monotonic()

        self._listener.consume_ring_overflowed()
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
                    chunk_at, chunk = await self._listener.next_chunk()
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
            stream_start_s=self._listener._stream_start_s,
            stream_delay_s=stream_delay_s,
            echo_tail_s=echo_tail_s,
            time_to_first_audio_s=self._last_time_to_first_audio_s,
            ambient_rms=ambient_rms,
            speaking_peak_rms=speaking_peak_rms,
            post_speak_peak_rms=post_speak_peak_rms,
            threshold_rms=threshold,
            speaking_chunks=speaking_chunks,
            expected_duration_s=self._reolink.last_expected_duration_s,
            packet_wait_median_s=self._reolink.last_packet_wait_median_s,
            packet_wait_max_s=self._reolink.last_packet_wait_max_s,
            ring_overflowed=self._listener.consume_ring_overflowed(),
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


__all__ = [
    "AMBIENT_SAMPLE_S",
    "AMBIENT_WINDOW_CHUNKS",
    "DEFAULT_ECHO_TAIL_S",
    "DEFAULT_STREAM_DELAY_S",
    "FFMPEG_ANALYZEDURATION",
    "FFMPEG_PROBESIZE",
    "MAX_AMBIENT_RMS",
    "MAX_BUFFER_CHUNKS",
    "MAX_CAMERA_THRESHOLD",
    "MAX_CONFIGURED_DELAY_S",
    "MIN_CAMERA_THRESHOLD",
    "NOISE_FACTOR",
    "PCM_CHUNK_BYTES",
    "PCM_SAMPLE_BYTES",
    "STREAM_STALL_TIMEOUT_S",
    "STREAM_START_TIMEOUT_S",
    "VAD_THRESHOLD",
    "CameraAudioError",
    "CameraAudioMetrics",
    "CameraDoorAudio",
    "CameraUnavailableError",
    "MissingAudioTrackError",
    "_ffconcat_manifest",
    "measure_camera_audio",
    "open_camera_audio",
]
