"""Options for speech engines that ChatAssistant calls directly."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from homeassistant.components.tts.entity import TextToSpeechEntity


def voice_options(
    speaker: TextToSpeechEntity, voice: str | None = None
) -> dict[str, Any]:
    """Add the defaults Home Assistant itself would send with every request.

    Some engines, such as Home Assistant Cloud, fail without them.
    """
    defaults = speaker.default_options
    options = dict(defaults) if isinstance(defaults, Mapping) else {}
    if voice:
        options["voice"] = voice
    return options
