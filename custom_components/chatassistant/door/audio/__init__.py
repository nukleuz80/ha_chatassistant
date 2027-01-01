"""Audio transport protocols, capabilities, and adapters for doors."""

from __future__ import annotations

from .base import (
    PIPE,
    RATE,
    AudioCapabilities,
    AudioListener,
    AudioSpeaker,
    CameraAudioError,
    CameraUnavailableError,
    DoorAudio,
    DoorAudioError,
    MediaPlayerUnavailableError,
    MissingAudioTrackError,
    Vad,
    ffmpeg,
    pcm_frame,
)

__all__ = [
    "PIPE",
    "RATE",
    "AudioCapabilities",
    "AudioListener",
    "AudioSpeaker",
    "CameraAudioError",
    "CameraUnavailableError",
    "DoorAudio",
    "DoorAudioError",
    "MediaPlayerUnavailableError",
    "MissingAudioTrackError",
    "Vad",
    "ffmpeg",
    "pcm_frame",
]
