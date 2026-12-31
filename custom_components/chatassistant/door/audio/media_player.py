"""Home Assistant media_player speaker adapter for the door assistant."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from io import BytesIO
import logging
import time
import wave

from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.network import NoURLAvailableError, get_url

from ...call_media import save_media
from ...privacy import redact_sensitive_text
from .base import RATE, MediaPlayerUnavailableError, ffmpeg

_LOGGER = logging.getLogger(__name__)

SUPPORT_ANNOUNCE = 1 << 20
DEFAULT_RESERVE_S = 0.5
MAX_PLAY_TIMEOUT_S = 60.0


def supports_announce(hass: HomeAssistant, entity_id: str) -> bool:
    """Return whether a media_player advertises MediaPlayerEntityFeature.ANNOUNCE."""
    state = hass.states.get(entity_id)
    if state is None:
        return False
    raw = state.attributes.get("supported_features", 0)
    try:
        features = int(raw)
    except (TypeError, ValueError):
        return False
    return bool(features & SUPPORT_ANNOUNCE)


async def _audio_duration_s(hass: HomeAssistant, audio: bytes) -> float:
    """Measure WAV duration directly, else decode via ffmpeg to estimate length."""
    if audio[:4] == b"RIFF" and audio[8:12] == b"WAVE":
        try:
            with wave.open(BytesIO(audio), "rb") as stream:
                rate = stream.getframerate()
                if rate > 0:
                    return stream.getnframes() / rate
        except wave.Error:
            pass
    async with ffmpeg(
        hass,
        "-i",
        "pipe:0",
        "-ar",
        str(RATE),
        "-ac",
        "1",
        "-f",
        "s16le",
    ) as proc:
        pcm, _ = await proc.communicate(audio)
    if not pcm:
        raise ValueError("no speech")
    return len(pcm) / (2 * RATE)


def _media_url(hass: HomeAssistant, media_id: str) -> str:
    path = f"/api/chatassistant/call_media/{media_id}"
    try:
        base = get_url(hass, allow_internal=True, prefer_external=False)
        return f"{base.rstrip('/')}{path}"
    except NoURLAvailableError:
        return path


class MediaPlayerAudioSpeaker:
    """AudioSpeaker using a Home Assistant media_player (announce where supported)."""

    def __init__(
        self,
        hass: HomeAssistant,
        entity_id: str,
        *,
        reserve_s: float = DEFAULT_RESERVE_S,
    ) -> None:
        self._hass = hass
        self._entity_id = entity_id
        self._reserve_s = max(0.0, reserve_s)

    def _ensure_available(self) -> bool:
        state = self._hass.states.get(self._entity_id)
        if state is None or state.state in ("unavailable", "unknown"):
            raise MediaPlayerUnavailableError("media player unavailable")
        return supports_announce(self._hass, self._entity_id)

    async def play(self, audio: bytes, started: Callable[[], None]) -> None:
        """Play audio via media_player.play_media and wait for speech to finish."""
        if not audio:
            raise ValueError("no speech")
        use_announce = self._ensure_available()
        duration_s = await _audio_duration_s(self._hass, audio)
        media = await self._hass.async_add_executor_job(
            save_media, self._hass, audio, "audio/wav", "door_tts"
        )
        url = _media_url(self._hass, media.media_id)

        did_start = False
        saw_playing = False
        done = asyncio.Event()

        def mark_started() -> None:
            nonlocal did_start
            if not did_start:
                did_start = True
                started()

        @callback
        def on_state(event: Event[EventStateChangedData]) -> None:
            nonlocal saw_playing
            new_state = event.data.get("new_state")
            if new_state is None:
                return
            if new_state.state in ("unavailable", "unknown"):
                done.set()
            elif new_state.state == "playing":
                saw_playing = True
                mark_started()
            elif saw_playing and new_state.state in (
                "idle",
                "off",
                "paused",
                "standby",
            ):
                done.set()

        unsub = async_track_state_change_event(self._hass, [self._entity_id], on_state)
        service_data: dict[str, object] = {
            "entity_id": self._entity_id,
            "media_content_id": url,
            "media_content_type": "music",
        }
        if use_announce:
            service_data["announce"] = True

        try:
            call_at = time.monotonic()
            try:
                async with asyncio.timeout(min(MAX_PLAY_TIMEOUT_S, duration_s + 15.0)):
                    await self._hass.services.async_call(
                        "media_player",
                        "play_media",
                        service_data,
                        blocking=True,
                    )
            except Exception as err:
                _LOGGER.warning(
                    "Media player speech failed (%s)",
                    redact_sensitive_text(type(err).__name__),
                )
                raise MediaPlayerUnavailableError("media player speech failed") from err

            mark_started()
            if done.is_set():
                self._ensure_available()
                return
            if saw_playing:
                try:
                    async with asyncio.timeout(
                        min(MAX_PLAY_TIMEOUT_S, duration_s + self._reserve_s + 5.0)
                    ):
                        await done.wait()
                except TimeoutError:
                    pass
                self._ensure_available()
            else:
                remaining = (duration_s + self._reserve_s) - (
                    time.monotonic() - call_at
                )
                if remaining > 0:
                    await asyncio.sleep(remaining)
        finally:
            unsub()
