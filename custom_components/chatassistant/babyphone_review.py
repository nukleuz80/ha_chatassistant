"""Alarms of a baby monitor that wait for a rating."""

from __future__ import annotations

from array import array
import asyncio
from dataclasses import dataclass, field
from importlib import import_module
from pathlib import Path
from typing import Any
from uuid import uuid4

# Sounds people can judge. Each one learns on its own.
RATED = ("baby", "dog")
# So much quiet separates two incidents.
INCIDENT_GAP = 120
MAX_INCIDENTS = 50

YAMNET = Path(__file__).parent / "cards/babyphone/yamnet.tflite"
YAMNET_DIGEST = "4d8b4a53282dc83ef04e3e7dbc4fbc98082e34e44ed798e16c3a0cdd4c584faf"
# The rows of the card's dog profile in the last layer, and how to read them.
DOG_CLASSES = (70, 72, 74, 75)
DOG_CUTOFF = 0.2
KERNEL_SCALE = 0.02734142355620861
BIAS_SCALE = 0.0006104888743720949
# Learning may make the detection only a little more sensitive. Ratings for
# real barks alone would otherwise turn every loud sound into a dog.
DOG_LIMIT = 0.7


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
                "embedding": [round(value, 4) for value in frame],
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


def fit_dog(
    examples: list[dict[str, Any]], previous: dict[str, Any] | None
) -> tuple[str, dict[str, Any] | None]:
    """Learn a small correction to what the model already knows about dogs."""
    label = {row["timestamp"]: bool(row["label"]) for row in examples}
    real, false = (
        [key for key in label if label[key] is kind] for kind in (True, False)
    )
    if min(len(real), len(false)) < 3:
        return "insufficient", previous
    try:
        np = import_module("numpy")
    except ImportError:
        return "unavailable", previous
    model = YAMNET.read_bytes()
    kernel = np.frombuffer(model, np.int8, 521 * 1024, 3652).reshape(521, 1024)
    bias = np.frombuffer(model, "<i4", 521, 1556)
    rows = list(DOG_CLASSES)
    x = np.array([row["embedding"] for row in examples])
    group = np.array([row["timestamp"] for row in examples])
    y = np.array([row["label"] for row in examples], dtype=float)
    known = np.einsum("ij,kj->ik", x, kernel[rows] * KERNEL_SCALE)
    # Zero is where the detection decides today.
    known = (known + bias[rows] * BIAS_SCALE).max(axis=1)
    known -= np.log(DOG_CUTOFF / (1 - DOG_CUTOFF))
    # A bark is short. The pauses around it are no example of a dog.
    keep = np.ones(len(x), dtype=bool)
    for key in real:
        part = group == key
        keep &= ~part | (known >= np.median(known[part]))
    x, group, y, known = x[keep], group[keep], y[keep], known[keep]
    # The newest and every fifth earlier incident of both kinds only validate.
    test = np.isin(group, real[::-5] + false[::-5])

    def weights(used: Any) -> Any:
        """Each kind counts the same, and within it each incident."""
        result = np.zeros(len(x))
        for keys in (real, false):
            parts = [part for key in keys if (part := used & (group == key)).any()]
            for part in parts:
                result[part] = 0.5 / len(parts) / part.sum()
        return result

    def shift(head: tuple[Any, float]) -> Any:
        return np.einsum("ij,j->i", x, head[0]) + head[1]

    learned, offset = np.zeros(1024), 0.0
    share = weights(~test)
    penalty = 3 / (len(real) + len(false))
    step = 1 / (penalty + 0.25 * (1 + np.mean(np.sum(x * x, axis=1))))
    for _ in range(300):
        logits = np.clip(known + shift((learned, offset)), -60, 60)
        error = (1 / (1 + np.exp(-logits)) - y) * share
        learned -= step * (np.einsum("ij,i->j", x, error) + penalty * learned)
        offset -= step * (error.sum() + penalty * offset)
    share = weights(test)

    def loss(head: tuple[Any, float]) -> float:
        logits = known + np.minimum(shift(head), DOG_LIMIT)
        return float(np.sum(share * (np.logaddexp(0, logits) - y * logits)))

    current = (
        (np.array(previous["kernel"]), previous["bias"])
        if previous
        else (np.zeros(1024), 0.0)
    )
    if loss((learned, offset)) > loss(current):
        return "rejected", previous
    return "accepted", {
        "model": YAMNET_DIGEST,
        "kernel": [round(value, 5) for value in learned.tolist()],
        "bias": round(float(offset), 5),
        "limit": DOG_LIMIT,
    }
