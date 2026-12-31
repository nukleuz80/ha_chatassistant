"""Registry that selects door audio adapters and exposes capabilities."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass
import time

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant

from .base import (
    AudioCapabilities,
    AudioListener,
    AudioSpeaker,
    CameraAudioError,
    CameraUnavailableError,
    DoorAudio,
    MissingAudioTrackError,
)
from .eufy import LIVESTREAM_START_S, open_audio as open_eufy_audio
from .media_player import MediaPlayerAudioSpeaker, supports_announce
from .reolink import ReolinkAudioSpeaker, find_speaker
from .stream import (
    DEFAULT_ECHO_TAIL_S,
    DEFAULT_STREAM_DELAY_S,
    MAX_AMBIENT_RMS,
    StreamAudioListener,
    chunk_rms,
    open_stream_listener,
)

MAX_CHECK_DELAY_S = 5.0
MAX_STRETCH_FACTOR = 2.0


@dataclass(frozen=True)
class AudioCheckResult:
    """Result of probing a door's camera audio track and speaker."""

    ok: bool
    error_key: str | None = None
    stream_delay_s: float = DEFAULT_STREAM_DELAY_S
    echo_tail_s: float = DEFAULT_ECHO_TAIL_S


class DoorAudioPair:
    """Combine any AudioSpeaker and AudioListener into a half-duplex DoorAudio."""

    def __init__(
        self,
        speaker: AudioSpeaker,
        listener: AudioListener,
        *,
        on_playback_end: Callable[[float], None] | None = None,
        on_playback_start: Callable[[], None] | None = None,
    ) -> None:
        self._speaker = speaker
        self._listener = listener
        self._on_playback_end = on_playback_end
        self._on_playback_start = on_playback_start

    async def play(self, audio: bytes, started: Callable[[], None]) -> None:
        did_start = False

        def on_started() -> None:
            nonlocal did_start
            did_start = True
            started()

        if self._on_playback_start is not None:
            self._on_playback_start()
        try:
            await self._speaker.play(audio, on_started)
        finally:
            if self._on_playback_end is not None:
                ended_at = getattr(self._speaker, "last_ended_at", 0.0)
                self._on_playback_end(
                    (ended_at or time.monotonic()) if did_start else 0.0
                )

    async def listen(self, seconds: int) -> tuple[bytes, float]:
        return await self._listener.listen(seconds)


def capabilities_for(
    hass: HomeAssistant, settings: Mapping[str, object]
) -> AudioCapabilities:
    """Report what a door configuration can hear and speak.

    For non-Eufy cameras, ``can_hear`` is a fast structural guess (an audio
    track is only verified when the stream is probed in setup).
    """
    adapter = settings.get("adapter")
    if adapter == "eufy" or ("url" in settings and "serial" in settings):
        return AudioCapabilities(can_hear=True, can_speak=True, half_duplex=True)

    camera_entity = str(settings.get("camera_entity") or "")
    speaker_entity = str(settings.get("speaker_entity") or "")
    talk_entity = str(settings.get("talk_entity") or "")
    can_hear = bool(camera_entity and "camera" in hass.config.components)

    if speaker_entity.startswith("media_player."):
        state = hass.states.get(speaker_entity)
        can_speak = state is not None and state.state not in ("unavailable", "unknown")
        return AudioCapabilities(
            can_hear=can_hear,
            can_speak=can_speak,
            half_duplex=True,
            supports_announce=supports_announce(hass, speaker_entity),
        )

    if camera_entity:
        spec: dict[str, str] = {"camera_entity": camera_entity}
        if talk_entity:
            spec["talk_entity"] = talk_entity
        can_speak = find_speaker(hass, spec) is not None
        return AudioCapabilities(
            can_hear=can_hear, can_speak=can_speak, half_duplex=True
        )

    return AudioCapabilities(can_hear=False, can_speak=False, half_duplex=True)


@asynccontextmanager
async def open_door_audio(
    hass: HomeAssistant,
    settings: Mapping[str, object],
    *,
    start_s: float = LIVESTREAM_START_S,
) -> AsyncIterator[DoorAudio]:
    """Open the configured DoorAudio transport for a door."""
    adapter = settings.get("adapter")
    if adapter == "eufy" or ("url" in settings and "serial" in settings):
        async with open_eufy_audio(hass, dict(settings), start_s) as eufy:
            yield eufy
        return

    camera_entity = str(settings.get("camera_entity") or "")
    if not camera_entity:
        raise CameraUnavailableError("camera entity missing")

    speaker_entity = str(settings.get("speaker_entity") or "")
    echo_raw = settings.get("echo_tail_s", DEFAULT_ECHO_TAIL_S)
    delay_raw = settings.get("stream_delay_s", DEFAULT_STREAM_DELAY_S)
    echo_tail_s = (
        float(echo_raw) if isinstance(echo_raw, (int, float)) else DEFAULT_ECHO_TAIL_S
    )
    stream_delay_s = (
        float(delay_raw)
        if isinstance(delay_raw, (int, float))
        else DEFAULT_STREAM_DELAY_S
    )

    speaker: AudioSpeaker
    ensure_active: Callable[[], None] | None = None
    if speaker_entity.startswith("media_player."):
        speaker = MediaPlayerAudioSpeaker(hass, speaker_entity)
    else:
        talk_entity = str(settings.get("talk_entity") or "")
        spec: dict[str, str] = {"camera_entity": camera_entity}
        if talk_entity:
            spec["talk_entity"] = talk_entity
        reolink_speaker = find_speaker(hass, spec)
        if reolink_speaker is None:
            raise CameraUnavailableError("camera speaker unavailable")

        def _ensure_loaded() -> None:
            if reolink_speaker.entry.state is not ConfigEntryState.LOADED:
                raise CameraUnavailableError("camera speaker unavailable")

        ensure_active = _ensure_loaded
        speaker = ReolinkAudioSpeaker(hass, reolink_speaker)

    async with open_stream_listener(
        hass,
        camera_entity,
        echo_tail_s=echo_tail_s,
        stream_delay_s=stream_delay_s,
        ensure_active=ensure_active,
    ) as listener:

        def on_start() -> None:
            listener.set_playing(True)

        def on_end(ended_at: float) -> None:
            listener.set_playing(False, ended_at=ended_at)

        yield DoorAudioPair(
            speaker,
            listener,
            on_playback_start=on_start,
            on_playback_end=on_end,
        )


def _build_speaker(
    hass: HomeAssistant, settings: Mapping[str, object]
) -> tuple[AudioSpeaker, Callable[[], None] | None]:
    """Instantiate the configured AudioSpeaker and optional liveness guard."""
    speaker_entity = str(settings.get("speaker_entity") or "")
    if speaker_entity.startswith("media_player."):
        return MediaPlayerAudioSpeaker(hass, speaker_entity), None
    camera_entity = str(settings.get("camera_entity") or "")
    talk_entity = str(settings.get("talk_entity") or "")
    spec: dict[str, str] = {"camera_entity": camera_entity}
    if talk_entity:
        spec["talk_entity"] = talk_entity
    reolink_speaker = find_speaker(hass, spec)
    if reolink_speaker is None:
        raise CameraUnavailableError("camera speaker unavailable")
    from homeassistant.config_entries import ConfigEntryState

    def _ensure_loaded() -> None:
        if reolink_speaker.entry.state is not ConfigEntryState.LOADED:
            raise CameraUnavailableError("camera speaker unavailable")

    return ReolinkAudioSpeaker(hass, reolink_speaker), _ensure_loaded


async def check_door_audio(
    hass: HomeAssistant,
    settings: Mapping[str, object],
    *,
    pipeline: str,
) -> AudioCheckResult:
    """Verify audio track, speaker, latency, and stretching for autonomous mode."""
    adapter = settings.get("adapter")
    if adapter == "eufy" or ("url" in settings and "serial" in settings):
        return AudioCheckResult(ok=True)
    capabilities = capabilities_for(hass, settings)
    if not capabilities.can_hear:
        return AudioCheckResult(ok=False, error_key="dialog_no_audio_track")
    if not capabilities.can_speak:
        return AudioCheckResult(ok=False, error_key="dialog_no_speaker")

    camera_entity = str(settings.get("camera_entity") or "")
    test_text = (
        "Dies ist ein kurzer Sprachtest."
        if (hass.config.language or "").lower().startswith("de")
        else "This is a short audio test."
    )
    try:
        from ... import camera_talk

        audio = await camera_talk.synthesize(hass, test_text, pipeline)
        speaker, ensure_active = _build_speaker(hass, settings)
        async with open_stream_listener(
            hass,
            camera_entity,
            ensure_active=ensure_active,
        ) as listener:
            return await _probe_listener(listener, speaker, audio)
    except MissingAudioTrackError:
        return AudioCheckResult(ok=False, error_key="dialog_no_audio_track")
    except (CameraAudioError, TimeoutError, ValueError):
        return AudioCheckResult(ok=False, error_key="dialog_audio_check_failed")


async def _probe_listener(
    listener: StreamAudioListener,
    speaker: AudioSpeaker,
    audio: bytes,
) -> AudioCheckResult:
    """Play one test clip on the running stream and validate delay/stretching."""
    import asyncio

    ambient_rms = await listener.sample_ambient_rms()
    listener.consume_ring_overflowed()
    t_started: float | None = None

    def on_started() -> None:
        nonlocal t_started
        t_started = time.monotonic()

    listener.set_playing(True)
    try:
        await speaker.play(audio, on_started)
    finally:
        ended_at = (
            getattr(speaker, "last_ended_at", 0.0) or time.monotonic()
            if t_started is not None
            else 0.0
        )
        listener.set_playing(False, ended_at=ended_at)

    if t_started is None or ended_at <= 0.0:
        return AudioCheckResult(ok=False, error_key="dialog_audio_check_failed")

    expected_duration_s = float(getattr(speaker, "last_expected_duration_s", 0.0))
    actual_play_s = max(0.0, ended_at - t_started)
    if expected_duration_s > 0.5 and actual_play_s > (
        expected_duration_s * MAX_STRETCH_FACTOR
    ):
        return AudioCheckResult(ok=False, error_key="dialog_stretch_too_high")

    threshold = listener.camera_threshold(ambient_rms)
    too_loud = ambient_rms >= MAX_AMBIENT_RMS
    t_stream_first: float | None = None
    t_stream_last: float | None = None
    quiet_chunks = 0
    try:
        async with asyncio.timeout(MAX_CHECK_DELAY_S + 2.0):
            while True:
                chunk_at, chunk = await listener.next_chunk()
                if chunk_at < t_started:
                    continue
                rms = chunk_rms(chunk)
                if not too_loud and rms >= threshold:
                    if t_stream_first is None:
                        t_stream_first = chunk_at
                    t_stream_last = chunk_at
                    quiet_chunks = 0
                elif t_stream_first is not None:
                    quiet_chunks += 1
                    if quiet_chunks >= 8 and time.monotonic() >= ended_at + 1.0:
                        break
                elif time.monotonic() >= ended_at + 1.0 and too_loud:
                    break
    except TimeoutError:
        pass

    if listener.consume_ring_overflowed():
        return AudioCheckResult(ok=False, error_key="dialog_stretch_too_high")

    if too_loud or t_stream_first is None or t_stream_last is None:
        return AudioCheckResult(
            ok=True,
            stream_delay_s=DEFAULT_STREAM_DELAY_S,
            echo_tail_s=DEFAULT_ECHO_TAIL_S,
        )

    stream_delay_s = max(0.0, t_stream_first - t_started)
    if stream_delay_s > MAX_CHECK_DELAY_S:
        return AudioCheckResult(ok=False, error_key="dialog_delay_too_high")
    echo_tail_s = max(0.0, (t_stream_last - ended_at) - stream_delay_s)
    return AudioCheckResult(
        ok=True,
        stream_delay_s=round(stream_delay_s, 2),
        echo_tail_s=round(echo_tail_s, 2),
    )
