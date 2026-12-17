"""Helpers for media sent from the card (voice conversion with ffmpeg)."""
from __future__ import annotations

import asyncio
import logging
import os
import re
import tempfile

from homeassistant.core import HomeAssistant

from .base import OutgoingMedia

_LOGGER = logging.getLogger(__name__)

CONVERT_TIMEOUT = 60

# Messenger apps only show a voice message with a player and waveform for
# their own codec: Opus in Ogg for Telegram and WhatsApp, AAC for Signal.
_TARGETS: dict[str, tuple[list[str], str, str]] = {
    "ogg": (
        ["-c:a", "libopus", "-b:a", "32k", "-ac", "1", "-ar", "48000", "-f", "ogg"],
        "audio/ogg",
        "voice.ogg",
    ),
    "aac": (
        ["-c:a", "aac", "-b:a", "64k", "-ac", "1", "-f", "adts"],
        "audio/aac",
        "voice.aac",
    ),
}


def _ffmpeg_binary(hass: HomeAssistant) -> str:
    try:
        from homeassistant.components.ffmpeg import get_ffmpeg_manager

        return get_ffmpeg_manager(hass).binary
    except Exception:  # noqa: BLE001 - fall back to the default binary name
        return "ffmpeg"


async def async_convert_voice(
    hass: HomeAssistant, media: OutgoingMedia, target: str
) -> OutgoingMedia | None:
    """Convert a browser recording (WebM/MP4) to a messenger voice format.

    Returns None when ffmpeg is missing or fails; the caller then sends the
    recording as a normal audio file.
    """
    args, mime, filename = _TARGETS[target]
    # A file instead of a pipe: MP4 recordings (Safari) need a seekable input
    path = await hass.async_add_executor_job(_write_temp, media.data)
    try:
        return await _async_run(hass, path, args, mime, filename)
    finally:
        await hass.async_add_executor_job(_remove, path)


def _write_temp(data: bytes) -> str:
    fd, path = tempfile.mkstemp(prefix="chatassistant_voice_")
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)
    return path


def _remove(path: str) -> None:
    try:
        os.remove(path)
    except OSError:
        pass


async def _async_run(
    hass: HomeAssistant, path: str, args: list[str], mime: str, filename: str
) -> OutgoingMedia | None:
    try:
        proc = await asyncio.create_subprocess_exec(
            _ffmpeg_binary(hass),
            "-hide_banner",
            "-loglevel",
            "error",
            "-stats",
            "-i",
            path,
            "-vn",
            *args,
            "pipe:1",
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
    except OSError as err:
        _LOGGER.warning("ffmpeg not available, sending the recording as file: %s", err)
        return None
    try:
        out, err_out = await asyncio.wait_for(
            proc.communicate(), CONVERT_TIMEOUT
        )
    except TimeoutError:
        proc.kill()
        await proc.wait()
        _LOGGER.warning("Voice conversion took too long")
        return None
    log = err_out.decode(errors="replace")
    if proc.returncode != 0 or not out:
        _LOGGER.warning("Voice conversion failed: %s", log[-300:])
        return None
    return OutgoingMedia(
        data=out, filename=filename, mime=mime, kind="voice", duration=_duration(log)
    )


def _duration(log: str) -> int:
    """Last progress time ffmpeg printed (time=00:00:07.48) in whole seconds."""
    times = re.findall(r"time=(\d+):(\d+):(\d+(?:\.\d+)?)", log)
    if not times:
        return 0
    hours, minutes, seconds = times[-1]
    return round(int(hours) * 3600 + int(minutes) * 60 + float(seconds))
