"""Thin re-exports for Eufy door audio; implementation lives in door.audio."""

from __future__ import annotations

from .door.audio.base import PIPE, RATE, DoorAudio, Vad, ffmpeg, pcm_frame
from .door.audio.eufy import (
    DEFAULT,
    LIVESTREAM_START_S,
    VARIANTS,
    CommandRejected,
    Eufy,
    Talkback,
    TalkbackStoppedBeforeStart,
    Turn,
    connection,
    encode,
    open_audio,
    subscribe_audio,
    watch_rings,
)

__all__ = [
    "DEFAULT",
    "LIVESTREAM_START_S",
    "PIPE",
    "RATE",
    "VARIANTS",
    "CommandRejected",
    "DoorAudio",
    "Eufy",
    "Talkback",
    "TalkbackStoppedBeforeStart",
    "Turn",
    "Vad",
    "connection",
    "encode",
    "ffmpeg",
    "open_audio",
    "pcm_frame",
    "subscribe_audio",
    "watch_rings",
]
