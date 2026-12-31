"""Data models for ChatAssistant."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import time
from typing import TYPE_CHECKING, Any

from .const import PRESENCE_ONLINE, STATUS_IDLE

if TYPE_CHECKING:
    from homeassistant.components.websocket_api.connection import ActiveConnection


@dataclass
class StationInfo:
    """Represents a registered ChatAssistant station or remote partner."""

    station_id: str
    name: str
    connection: ActiveConnection | None = None
    subscription_id: int | None = None
    status: str = STATUS_IDLE
    current_peer_id: str | None = None
    last_seen: float = 0.0
    is_remote: bool = False
    remote_url: str | None = None
    remote_provider: str | None = None
    dnd: bool = False
    conference_id: str | None = None
    # Home Assistant user behind the connection, shown next to the device (v2.13.0)
    user_name: str | None = None
    show_user: bool = True
    # Home Assistant user id (local stations) or owner of a personal friend (v2.14.0)
    user_id: str | None = None
    friend_id: str | None = None
    public_key: dict[str, Any] | None = None
    online: bool = True
    friend_error: str | None = None
    presence: str = PRESENCE_ONLINE
    availability: str = PRESENCE_ONLINE
    # ChatAssistant version of the partner or of the card in the browser (v2.49.0)
    version: str | None = None
    protocol: int | None = None
    min_protocol: int | None = None
    features: list[str] | None = None

    @property
    def label(self) -> str:
        """Device name with the user, e.g. "Windows-PC (Alex)"."""
        user = (self.user_name or "").strip()
        if not self.show_user or not user or user.lower() in self.name.lower():
            return self.name
        return f"{self.name} ({user})"

    def to_dict(self) -> dict[str, Any]:
        """Convert to JSON-serializable dictionary."""
        return {
            "station_id": self.station_id,
            "name": self.label,
            "device_name": self.name,
            "user_name": self.user_name if self.show_user else None,
            "status": self.status,
            "current_peer_id": self.current_peer_id,
            "last_seen": self.last_seen or time.time(),
            "is_remote": self.is_remote,
            "remote_provider": self.remote_provider,
            "dnd": self.dnd,
            "conference_id": self.conference_id,
            "friend_id": self.friend_id,
            "public_key": self.public_key,
            "shared": self.friend_id is not None and self.user_id is None,
            "online": self.online,
            "friend_error": self.friend_error,
            "presence": self.presence,
            "availability": self.availability,
            "version": self.version,
            "protocol": self.protocol,
            "min_protocol": self.min_protocol,
            "features": self.features,
        }

    def visible_to(self, user_id: str | None) -> bool:
        """Personal friends are listed only for their owner."""
        return self.friend_id is None or self.user_id is None or self.user_id == user_id


@dataclass
class CallSession:
    """Represents an active call between two stations."""

    session_id: str
    caller_id: str
    callee_id: str
    call_mode: str
    state: str
    created_at: float = 0.0
    is_remote: bool = False
    remote_url: str | None = None
    remote_provider: str | None = None
    dnd: bool = False


@dataclass
class ChatMessage:
    """Represents a text or image message exchanged during a session."""

    sender_id: str
    target_id: str
    timestamp: float
    text: str | None = None
    image: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Convert to dict."""
        return asdict(self)
