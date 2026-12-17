from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace
from typing import Any

import pytest
from test_announce_volume import ECHO, OPTIONS
from test_live_call_log import _setup
from test_live_transcripts import _card

from custom_components.chatassistant import announce
from homeassistant.components.media_player import MediaPlayerEntityFeature
from homeassistant.core import HomeAssistant, ServiceCall


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="#264 speech interval")
async def test_same_level_serializes_announcements(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A successful notify only confirms submission, even at the target volume."""
    entry = await _setup(hass, **OPTIONS)
    queue = entry.runtime_data.session_manager.scheduled_announcements
    events = []

    async def notify(call: ServiceCall) -> None:
        events.append(call.data["message"])

    async def wait_for_speech(message, stopped) -> None:
        events.append(f"wait {message}")

    monkeypatch.setattr(
        announce, "dt_util", SimpleNamespace(now=lambda: datetime(2026, 1, 1, 19))
    )
    monkeypatch.setattr(announce, "_wait_for_speech", wait_for_speech)
    hass.services.async_register("notify", "alexa_media", notify)
    hass.states.async_set(
        ECHO,
        "idle",
        {
            "volume_level": 0.4,
            "is_volume_muted": False,
            "supported_features": MediaPlayerEntityFeature.VOLUME_SET,
        },
    )
    for message in ("first", "second"):
        queue.submit([ECHO], message, lambda: True)
    await hass.async_block_till_done()
    assert events[:3] == ["first", "wait first", "second"]


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="#265 room permissions")
async def test_open_card_receives_external_revocation(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """Direct room calls use the card's cached grants without a WS preflight."""
    entry = await _setup(hass, screen_share={"external": True})
    card = await _card(hass_ws_client, "tablet", "Tablet")
    await card.drain()
    card.events.clear()
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "screen_share": {"external": False}}
    )
    await hass.async_block_till_done()
    await card.drain()
    assert any(
        event.get("screen_share", {}).get("external") is False for event in card.events
    )
