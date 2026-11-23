"""STT (Speech-to-Text) bridge for ChatAssistant live transcription."""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)


class STTBridge:
    """Handles speech-to-text processing and transcription event forwarding."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    async def async_process_transcription(
        self,
        sender_id: str,
        target_id: str,
        text: str,
        is_final: bool = True,
    ) -> dict[str, Any]:
        """Format and validate transcription payload."""
        return {
            "event_type": "transcription",
            "sender_id": sender_id,
            "target_id": target_id,
            "text": text.strip(),
            "is_final": is_final,
        }

    async def async_get_available_stt_engines(self) -> list[str]:
        """Return list of speech-to-text providers configured in Home Assistant."""
        providers = []
        if "stt" in self.hass.data:
            providers.append("stt")
        if "wyoming" in self.hass.data:
            providers.append("wyoming")
        return providers
