"""Runtime data container, typed ConfigEntry alias, and lookup helpers."""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError

from .const import DOMAIN

if TYPE_CHECKING:
    from .archived_chats import ArchivedChats
    from .away_reply import AwayReply
    from .link_preview import LinkPreviewCache
    from .messenger import MessengerHub
    from .messenger.bridge import FamilyBridge
    from .ringtones import RingtoneStore
    from .scheduled import ScheduledMessages
    from .session_manager import SessionManager
    from .starred import StarredStore
    from .stt_bridge import STTBridge
    from .transcription import Transcriber
    from .translation import Translator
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
    starred_store: StarredStore | None = None
    link_preview_cache: LinkPreviewCache | None = None
    ringtones: RingtoneStore | None = None
    family_bridge: FamilyBridge | None = None
    translator: Translator | None = None
    archived_chats: ArchivedChats | None = None
    away_reply: AwayReply | None = None


ChatAssistantConfigEntry = ConfigEntry[ChatAssistantRuntimeData]


def get_runtime_data(hass: HomeAssistant) -> ChatAssistantRuntimeData | None:
    """Return runtime_data from an active ConfigEntry (None if not loaded)."""
    config_entries = getattr(hass, "config_entries", None)
    if config_entries is None:
        return None
    entries = config_entries.async_entries(DOMAIN)
    if not isinstance(entries, (list, tuple)):
        return None
    for entry in entries:
        if entry.state in (
            ConfigEntryState.LOADED,
            ConfigEntryState.SETUP_IN_PROGRESS,
        ):
            runtime_data: ChatAssistantRuntimeData | None = getattr(
                entry, "runtime_data", None
            )
            if runtime_data is not None:
                return runtime_data
    return None


def require_runtime_data(hass: HomeAssistant) -> ChatAssistantRuntimeData:
    """Return runtime_data of the active entry or raise ServiceValidationError('not_loaded')."""
    data = get_runtime_data(hass)
    if data is None:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="not_loaded"
        )
    return data
