"""Alarms of a baby monitor that wait for a rating."""

from __future__ import annotations

from array import array
import asyncio
from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

# Sounds people can judge. Only crying is trained so far, dogs are collected.
RATED = ("baby", "dog")
# So much quiet separates two incidents.
INCIDENT_GAP = 120
MAX_INCIDENTS = 50


@dataclass
class Incident:
    """One stretch of a sound, however many alarms it caused."""

    profile: str
    started: float
    first: float
    last: float
    id: str = field(default_factory=lambda: uuid4().hex)
    # Abstract features in memory only. A rating saves them, never audio.
    frames: list[array[float]] | None = field(default=None, repr=False)
    timer: asyncio.TimerHandle | None = field(default=None, repr=False)

    def close(self) -> None:
        """The sound is over, or the monitor is."""
        if self.timer:
            self.timer.cancel()
            self.timer = None

    def payload(self) -> dict[str, Any]:
        """What a rating device shows."""
        return {
            "id": self.id,
            "profile": self.profile,
            "started": self.started,
            "seconds": max(1, round(self.last - self.first)),
            "open": self.timer is not None,
        }

    def rows(self, room: str, label: bool) -> list[dict[str, Any]]:
        """Training examples. One incident is one group for the validation."""
        return [
            {
                "room": room,
                "timestamp": self.started,
                "label": label,
                "embedding": list(frame),
            }
            for frame in self.frames or []
        ]


def valid_frames(frames: Any) -> bool:
    """Pooled YAMNet features as the card sends them."""
    return (
        isinstance(frames, list)
        and 1 <= len(frames) <= 20
        and all(
            isinstance(frame, list)
            and len(frame) == 1024
            and all(type(v) in (float, int) and 0 <= v <= 5.7 for v in frame)
            for frame in frames
        )
    )
