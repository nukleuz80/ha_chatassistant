"""Protocols, capabilities, shared PCM/VAD helpers, and common errors."""

from __future__ import annotations

from array import array
import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
import sys
import time
from typing import Protocol

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from ...transcription import _ffmpeg_binary

RATE = 16000
PIPE = asyncio.subprocess.PIPE


class DoorAudioError(HomeAssistantError):
    """Base error for autonomous door audio transports."""


class CameraAudioError(DoorAudioError):
    """Base error for camera door audio."""


class CameraUnavailableError(CameraAudioError):
    """The camera speaker or stream is unavailable or unloaded."""


class MissingAudioTrackError(CameraAudioError):
    """The camera stream ended without delivering any audio frames."""


class MediaPlayerUnavailableError(DoorAudioError):
    """The configured media_player speaker is unavailable."""


@dataclass(frozen=True)
class AudioCapabilities:
    """What a door audio setup can do without opening a live session."""

    can_hear: bool
    can_speak: bool
    half_duplex: bool = True
    supports_announce: bool = False


class AudioListener(Protocol):
    """Hear visitor speech from a door."""

    async def listen(self, seconds: int) -> tuple[bytes, float]: ...


class AudioSpeaker(Protocol):
    """Play synthesized speech to a door."""

    async def play(self, audio: bytes, started: Callable[[], None]) -> None: ...


class DoorAudio(AudioSpeaker, AudioListener, Protocol):
    """Combined half-duplex door audio interface."""


@asynccontextmanager
async def ffmpeg(
    hass: HomeAssistant, *args: str
) -> AsyncIterator[asyncio.subprocess.Process]:
    """Run ffmpeg on pipe:0 -> pipe:1 and terminate cleanly on exit."""
    proc = await asyncio.create_subprocess_exec(
        _ffmpeg_binary(hass),
        "-v",
        "error",
        "-protocol_whitelist",
        "pipe",
        *args,
        "pipe:1",
        stdin=PIPE,
        stdout=PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        yield proc
    finally:
        if proc.returncode is None:
            proc.kill()
            await proc.communicate()


def pcm_frame(chunk: bytes) -> bytes:
    """Convert one 64 ms float frame to signed little-endian PCM for live STT."""
    samples = array("f", chunk)
    if sys.byteorder != "little":
        samples.byteswap()
    pcm = array("h", (max(-32768, min(32767, int(x * 32768))) for x in samples))
    if sys.byteorder != "little":
        pcm.byteswap()
    return pcm.tobytes()


class Vad:
    """Track the last active frame and normalize only after speech ends."""

    def __init__(
        self, threshold: float = 0.01, *, min_active_samples: int = 0
    ) -> None:
        self.threshold = threshold
        self._min_active_samples = max(0, min_active_samples)
        self._active_samples = 0
        self.end = self.monotonic_end = self.peak = 0.0
        self.quiet = 0
        self.audio = bytearray()

    def feed(self, chunk: bytes) -> bool:
        self.audio.extend(chunk)
        samples = array("f", chunk)
        if sys.byteorder != "little":
            samples.byteswap()
        if sum(x * x for x in samples) >= len(samples) * self.threshold**2:
            self._active_samples += len(samples)
            self.quiet = 0
            if self._active_samples >= self._min_active_samples:
                self.peak = max(self.peak, max(map(abs, samples)))
                self.monotonic_end = time.monotonic()
                self.end = time.time()
        else:
            self.quiet += len(samples)
            if (
                not self.end
                and self._min_active_samples > 0
                and self.quiet >= 200 * RATE // 1000
            ):
                self._active_samples = 0
        # Energy cannot distinguish "yes" from "yes ... but" or a parcel
        # from "parcel ... with customs". Keep the full pause on every path.
        return bool(self.end and self.quiet >= 700 * RATE // 1000)

    def normalized(self) -> bytes:
        if not self.end:
            return b""
        audio = array("f", self.audio)
        if sys.byteorder != "little":
            audio.byteswap()
        gain = 30000 / max(map(abs, audio))
        pcm = array("h", (int(sample * gain) for sample in audio))
        if sys.byteorder != "little":
            pcm.byteswap()
        return pcm.tobytes()
