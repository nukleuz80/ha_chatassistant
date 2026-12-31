"""Speak through a camera that Home Assistant's Reolink integration runs.

Thin re-exports for Reolink speaker transport in ``door.audio.reolink`` plus
``synthesize()`` using the configured door pipeline.
"""

from __future__ import annotations

import asyncio

from homeassistant.core import HomeAssistant

from . import door_dialog
from .door.audio.reolink import (
    ABILITY,
    AUDIO,
    CONFIG,
    EXTENSION,
    HEADER,
    INDEX,
    LEAD_S,
    MAX_TALK_S,
    MAX_TEXT,
    PACKET,
    SENTENCE_LEAD_S,
    SETUP,
    SILENCE_S,
    SPOKEN_S,
    STEPS,
    STOP,
    WARM,
    CameraTalk,
    Speaker,
    encode_block,
    find_speaker,
)
from .speech import voice_options


async def synthesize(hass: HomeAssistant, text: str, pipeline_id: str) -> bytes:
    """Speak a sentence with the door pipeline, else Home Assistant's default."""
    pipeline = door_dialog.get_pipeline(
        hass, None if pipeline_id in ("", "preferred") else pipeline_id
    )
    if not pipeline.tts_engine or not pipeline.tts_language:
        raise ValueError("no speech output")
    engine = door_dialog.get_speaker(hass, pipeline.tts_engine)
    options = voice_options(engine, pipeline.tts_voice)
    async with asyncio.timeout(15):
        _, audio = await engine.async_get_tts_audio(
            text, pipeline.tts_language, options
        )
    if not audio:
        raise ValueError("no speech")
    return audio


__all__ = [
    "ABILITY",
    "AUDIO",
    "CONFIG",
    "EXTENSION",
    "HEADER",
    "INDEX",
    "LEAD_S",
    "MAX_TALK_S",
    "MAX_TEXT",
    "PACKET",
    "SENTENCE_LEAD_S",
    "SETUP",
    "SILENCE_S",
    "SPOKEN_S",
    "STEPS",
    "STOP",
    "WARM",
    "CameraTalk",
    "Speaker",
    "encode_block",
    "find_speaker",
    "synthesize",
]
