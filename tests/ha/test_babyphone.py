"""Local monitor service and authenticated signaling."""

from __future__ import annotations

from typing import Any
from unittest.mock import patch

import pytest
from test_live_call_log import _setup
from test_live_transcripts import Card, _card

from custom_components.chatassistant.binary_sensor import BabyphoneSensor
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError

WS = "chatassistant/babyphone"


async def command(card: Card, action: str, **data: Any) -> Any:
    response = await card.cmd(WS, station_id=card.station_id, action=action, **data)
    assert response["success"], response
    return response["result"]


async def test_monitor(hass: HomeAssistant, hass_ws_client: Any) -> None:
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    active = BabyphoneSensor(manager, entry.entry_id, "babyphone_active")
    sound = BabyphoneSensor(manager, entry.entry_id, "babyphone_noise")
    a, b, c, d = [
        await _card(hass_ws_client, key, key)
        for key in ("st_a", "st_b", "st_c", "st_d")
    ]
    calls = []
    for domain, service in (
        ("notify", "mobile_app_test"),
        ("notify", "alexa_media_test"),
        ("xplora_watch", "send_message"),
    ):
        hass.services.async_register(domain, service, calls.append)

    async def control(enabled: bool, **opts: Any) -> None:
        await hass.services.async_call(
            "chatassistant",
            "babyphone",
            dict(station_id="st_a", active=enabled, **opts),
            blocking=True,
        )

    with pytest.raises(ServiceValidationError):
        await control(True, targets=["absent"])
    with pytest.raises(ServiceValidationError):
        await control(True, targets=["st_a"])
    await control(
        True,
        targets=["st_b", "st_c"],
        phones=["mobile_app_test"],
        watch="sensor.test",
        echo=["media_player.test"],
    )
    with pytest.raises(ServiceValidationError):
        await control(True)
    await a.drain()
    start = a.of("babyphone")[-1]
    assert start["action"] == "start" and start["duration"] == 2
    token = start["token"]
    assert not active.is_on and not sound.is_on
    assert not await command(a, "noise", token=token)
    assert await command(a, "ready", token=token)
    assert active.is_on
    assert await command(b, "list") == {"st_a": token}
    assert await command(d, "list") == {}
    assert not await command(d, "watch", source="st_a", token=token)
    assert not (await d.cmd(WS, station_id="st_a", action="noise", token=token))[
        "success"
    ]
    assert await command(b, "watch", source="st_a", token=token)
    assert not await command(a, "offer", peer="st_b", token=token)
    assert await command(a, "offer", peer="st_b", token=token, sdp="offer")
    assert await command(b, "answer", source="st_a", token=token, sdp="answer")
    assert not await command(a, "offer", peer="st_d", token=token)
    with patch(
        "custom_components.chatassistant.babyphone.monotonic", side_effect=[1, 60, 61]
    ):
        for _ in range(3):
            assert await command(a, "noise", token=token)
    await hass.async_block_till_done()
    assert sound.is_on
    assert len(calls) == 6
    for card, count in ((b, 2), (c, 2), (d, 0)):
        await card.drain()
        assert sum(e["action"] == "alert" for e in card.of("babyphone")) == count
    manager.unregister_station("st_b")
    replacement = await _card(hass_ws_client, "st_b", "new")
    assert await command(replacement, "list") == {}
    await control(False)
    assert not active.is_on and not sound.is_on
    assert not await command(a, "ready", token=token)
    assert await command(a, "start", token="new")
    assert await command(a, "ready", token="new")
    assert await command(a, "noise", token="new")
    assert len(calls) == 6
    assert await command(a, "stop", token="new")


async def test_monitor_disconnect(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """Reject stale and forged commands and drop pending media on disconnect."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    monitors = manager.babyphones
    a = await _card(hass_ws_client, "st_a", "A")
    b = await _card(hass_ws_client, "st_b", "B")
    assert not await command(a, "start")
    assert await command(a, "start", token="one", targets=["st_b"])
    assert not await command(b, "start", token="one")
    assert await command(b, "list") == {}
    pending = monitors.sessions["st_a"].pending
    manager.unregister_station("st_a")
    assert pending.cancelled() and not monitors.sessions
    await hass.services.async_call(
        "chatassistant",
        "babyphone",
        {"station_id": "st_b", "active": True, "phones": ["mobile_app_missing"]},
        blocking=True,
    )
    token = monitors.sessions["st_b"].token
    assert await command(b, "ready", token=token)
    assert await command(b, "noise", token=token)
    monitors.noise.cancel()
    monitors._clear_noise()
    assert monitors.noise is None
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert not monitors.sessions
