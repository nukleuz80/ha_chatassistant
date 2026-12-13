"""Runtime data container, typed ConfigEntry alias, and lookup helpers."""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError

from .const import DOMAIN

if TYPE_CHECKING:
    from .link_preview import LinkPreviewCache
    from .messenger import MessengerHub
    from .ringtones import RingtoneStore
    from .scheduled import ScheduledMessages
    from .session_manager import SessionManager
    from .starred import StarredStore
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
    starred_store: StarredStore | None = None
    link_preview_cache: LinkPreviewCache | None = None
    ringtones: RingtoneStore | None = None


ChatAssistantConfigEntry = ConfigEntry[ChatAssistantRuntimeData]


def get_runtime_data(hass: HomeAssistant) -> ChatAssistantRuntimeData | Any | None:
    """Return runtime_data of the active ChatAssistant entry, or None."""
    entries = hass.config_entries.async_entries(DOMAIN)
    if isinstance(entries, (list, tuple)):
        for entry in entries:
            if entry.state in (
                ConfigEntryState.LOADED,
                ConfigEntryState.SETUP_IN_PROGRESS,
                ConfigEntryState.UNLOADING,
            ):
                runtime_data = getattr(entry, "runtime_data", None)
                if runtime_data is not None:
                    return runtime_data
        return None
    # Bare MagicMock hass in isolated unit tests without ConfigEntries
    domain_data = hass.data.get(DOMAIN) if isinstance(getattr(hass, "data", None), dict) else None
    if isinstance(domain_data, dict):
        return ChatAssistantRuntimeData(
            session_manager=domain_data.get("session_manager"),  # type: ignore[arg-type]
            stt_bridge=domain_data.get("stt_bridge"),  # type: ignore[arg-type]
            messenger_hub=domain_data.get("messenger_hub"),  # type: ignore[arg-type]
            scheduled=domain_data.get("scheduled"),  # type: ignore[arg-type]
            transcriber=domain_data.get("transcriber"),  # type: ignore[arg-type]
            weekly_review=domain_data.get("weekly_review"),
            card_url=str(domain_data.get("card_url", "")),
            starred_store=domain_data.get("starred_store"),
            link_preview_cache=domain_data.get("link_preview_cache"),
            ringtones=domain_data.get("ringtones"),
        )
    return None


def require_runtime_data(hass: HomeAssistant) -> ChatAssistantRuntimeData:
    """Return runtime_data of the loaded entry or raise ServiceValidationError('not_loaded')."""
    data = get_runtime_data(hass)
    if data is None:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="not_loaded"
        )
    return data
