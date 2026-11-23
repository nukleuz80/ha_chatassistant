"""Data models for ChatAssistant."""
from __future__ import annotations

import time
from dataclasses import asdict, dataclass
from typing import Any

from homeassistant.components import websocket_api

from .const import STATUS_IDLE


@dataclass
class StationInfo:
    """Represents a registered ChatAssistant station/dashboard."""

    station_id: str
    name: str
    connection: websocket_api.ActiveConnection
    subscription_id: int | None = None
    status: str = STATUS_IDLE
    current_peer_id: str | None = None
    last_seen: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        """Convert to JSON-serializable dictionary."""
        return {
            "station_id": self.station_id,
            "name": self.name,
            "status": self.status,
            "current_peer_id": self.current_peer_id,
            "last_seen": self.last_seen or time.time(),
        }


@dataclass
class CallSession:
    """Represents an active call between two stations."""

    session_id: str
    caller_id: str
    callee_id: str
    call_mode: str
    state: str
    created_at: float = 0.0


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
