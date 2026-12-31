"""Home Assistant media_player speaker adapter for the door assistant."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from io import BytesIO
import logging
import secrets
import time
import wave

from aiohttp import web

from homeassistant.components.http import HomeAssistantView
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.network import NoURLAvailableError, get_url

from ...privacy import redact_sensitive_text
from .base import RATE, MediaPlayerUnavailableError, ffmpeg

_LOGGER = logging.getLogger(__name__)

SUPPORT_ANNOUNCE = 1 << 20
DEFAULT_RESERVE_S = 0.5
MAX_PLAY_TIMEOUT_S = 60.0
_CLIPS_KEY = "chatassistant_door_tts_clips"
_VIEW_KEY = "chatassistant_door_tts_view"
_CLIP_PATH = "/api/chatassistant/door_tts/"


class _DoorTtsClipView(HomeAssistantView):
    """Serve one short-lived door TTS WAV clip to a media_player without login."""

    url = "/api/chatassistant/door_tts/{token}"
    name = "api:chatassistant:door_tts"
    requires_auth = False

    async def get(self, request: web.Request, token: str) -> web.Response:
        hass: HomeAssistant = request.app["hass"]
        clips: dict[str, tuple[bytes, str, float]] = hass.data.get(_CLIPS_KEY, {})
        entry = clips.get(token)
        if entry is None:
            return web.Response(status=404)
        audio, content_type, expires_at = entry
        if time.monotonic() > expires_at:
            clips.pop(token, None)
            return web.Response(status=404)
        return web.Response(body=audio, content_type=content_type)


def _ensure_clip_view(hass: HomeAssistant) -> dict[str, tuple[bytes, str, float]]:
    """Register the temporary clip view once per Home Assistant instance."""
    clips: dict[str, tuple[bytes, str, float]] = hass.data.setdefault(_CLIPS_KEY, {})
    if not hass.data.get(_VIEW_KEY) and getattr(hass, "http", None) is not None:
        hass.http.register_view(_DoorTtsClipView())
        hass.data[_VIEW_KEY] = True
    return clips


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


async def _to_wav_and_duration(
    hass: HomeAssistant, audio: bytes
) -> tuple[bytes, float]:
    """Ensure audio is WAV and return (wav_bytes, duration_s)."""
    if audio[:4] == b"RIFF" and audio[8:12] == b"WAVE":
        try:
            with wave.open(BytesIO(audio), "rb") as stream:
                rate = stream.getframerate()
                if rate > 0:
                    return audio, stream.getnframes() / rate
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
        "wav",
    ) as proc:
        wav_bytes, _ = await proc.communicate(audio)
    if not wav_bytes:
        raise ValueError("no speech")
    if wav_bytes[:4] == b"RIFF" and wav_bytes[8:12] == b"WAVE":
        try:
            with wave.open(BytesIO(wav_bytes), "rb") as stream:
                rate = stream.getframerate()
                if rate > 0:
                    return wav_bytes, stream.getnframes() / rate
        except wave.Error:
            pass
    return wav_bytes, len(wav_bytes) / (2 * RATE)


def _clip_url(hass: HomeAssistant, token: str) -> str:
    try:
        base = get_url(hass, allow_internal=True, prefer_external=False)
    except NoURLAvailableError as err:
        raise MediaPlayerUnavailableError(
            "no internal URL available for media player"
        ) from err
    return f"{base.rstrip('/')}{_CLIP_PATH}{token}"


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
        wav_audio, duration_s = await _to_wav_and_duration(self._hass, audio)
        clips = _ensure_clip_view(self._hass)
        token = secrets.token_urlsafe(24)
        url = _clip_url(self._hass, token)
        clips[token] = (
            wav_audio,
            "audio/wav",
            time.monotonic() + MAX_PLAY_TIMEOUT_S + 10.0,
        )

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
            clips.pop(token, None)
