"""Speech engines get the defaults Home Assistant would send."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from custom_components.chatassistant.speech import voice_options


@pytest.mark.parametrize(
    ("defaults", "voice", "expected"),
    [
        (None, None, {}),
        (None, "Katja", {"voice": "Katja"}),
        ({"audio_output": "mp3"}, None, {"audio_output": "mp3"}),
        (
            {"audio_output": "mp3", "voice": "Conrad"},
            "Katja",
            {"audio_output": "mp3", "voice": "Katja"},
        ),
    ],
)
def test_voice_options(
    defaults: dict[str, Any] | None, voice: str | None, expected: dict[str, Any]
) -> None:
    """The chosen voice wins and the engine's own defaults stay untouched."""
    engine = SimpleNamespace(default_options=defaults)
    before = dict(defaults) if defaults else defaults
    assert voice_options(engine, voice) == expected
    assert defaults == before
