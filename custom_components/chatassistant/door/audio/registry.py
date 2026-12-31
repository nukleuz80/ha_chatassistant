"""Registry that selects door audio adapters and exposes capabilities."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import asynccontextmanager
import time

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant

from .base import (
    AudioCapabilities,
    AudioListener,
    AudioSpeaker,
    CameraUnavailableError,
    DoorAudio,
)
from .eufy import LIVESTREAM_START_S, open_audio as open_eufy_audio
from .media_player import MediaPlayerAudioSpeaker, supports_announce
from .reolink import ReolinkAudioSpeaker, find_speaker
from .stream import DEFAULT_ECHO_TAIL_S, DEFAULT_STREAM_DELAY_S, open_stream_listener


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
                self._on_playback_end(time.monotonic() if did_start else 0.0)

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
