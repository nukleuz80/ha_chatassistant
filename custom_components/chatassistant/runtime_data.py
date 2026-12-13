"""Runtime data container and typed ConfigEntry alias for ChatAssistant."""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from homeassistant.config_entries import ConfigEntry

if TYPE_CHECKING:
    from .messenger import MessengerHub
    from .scheduled import ScheduledMessages
    from .session_manager import SessionManager
    from .stt_bridge import STTBridge
    from .transcription import Transcriber
    from .weekly_review import WeeklyReview


@dataclass(slots=True)
class ChatAssistantRuntimeData:
    """Entry-scoped runtime objects stored on ConfigEntry.runtime_data."""

    session_manager: SessionManager
    stt_bridge: STTBridge
    messenger_hub: MessengerHub
    scheduled: ScheduledMessages
    transcriber: Transcriber
    weekly_review: WeeklyReview | None = None
    card_url: str = ""


ChatAssistantConfigEntry = ConfigEntry[ChatAssistantRuntimeData]
