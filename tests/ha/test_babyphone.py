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
    assert start["cry_sensitivity"] == "medium" and start["cry_prefilter"] == "auto"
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
    assert sound.extra_state_attributes == {"source": "level"}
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


@pytest.mark.parametrize("mode", ["confirm", "trigger"])
async def test_frigate(hass: HomeAssistant, hass_ws_client: Any, mode: str) -> None:
    sensor = "binary_sensor.test_audio"
    hass.states.async_set(sensor, "off")
    entry = await _setup(hass, babyphone={"sensor": sensor, "mode": mode})
    manager = entry.runtime_data.session_manager
    sound = BabyphoneSensor(manager, entry.entry_id, "babyphone_noise")
    active = BabyphoneSensor(manager, entry.entry_id, "babyphone_active")
    assert active.extra_state_attributes == {}
    calls = []
    hass.services.async_register("notify", "mobile_app_test", calls.append)
    a = await _card(hass_ws_client, "st_a", "A")
    b = await _card(hass_ws_client, "st_b", "B")
    await hass.services.async_call(
        "chatassistant",
        "babyphone",
        {
            "station_id": "st_a",
            "active": True,
            "targets": ["st_b"],
            "phones": ["mobile_app_test"],
            "duration": 3,
            "cry_sensitivity": "low",
            "cry_prefilter": 95,
        },
        blocking=True,
    )
    await a.drain()
    start = a.of("babyphone")[-1]
    assert start["cry_sensitivity"] == "low" and start["cry_prefilter"] == 95
    token = start["token"]
    assert await command(a, "ready", token=token)
    detection = {"token": token, "trigger": "yamnet", "seconds": 3, "score": 0.30}
    for bad in ({"score": 0.299}, {"seconds": 2}, {"seconds": 5}):
        assert not await command(a, "noise", **(detection | bad))
    assert not sound.is_on
    if mode == "confirm":
        assert await command(a, "noise", **detection) == "unconfirmed"
        hass.states.async_set(sensor, "on")
        await hass.async_block_till_done()
        assert not sound.is_on
        assert await command(a, "noise", **detection)
        expected = "yamnet"
    else:
        hass.states.async_set(sensor, "off", {"test": True})
        await hass.async_block_till_done()
        assert not sound.is_on
        manager.unregister_station("st_a")
        assert not active.is_on and await command(b, "list") == {}
        hass.states.async_set(sensor, "on")
        await hass.async_block_till_done()
        expected = "frigate"
    assert sound.is_on and sound.extra_state_attributes == {"source": expected}
    await b.drain()
    alert = b.of("babyphone")[-1]
    assert alert["trigger"] == expected and alert["live"] == (mode == "confirm")
    assert expected in calls[0].data["message"].lower()
    hass.states.async_set(sensor, "off")
    hass.states.async_set(sensor, "on")
    await hass.async_block_till_done()
    assert len(calls) == 1
    await hass.services.async_call(
        "chatassistant",
        "babyphone",
        {"station_id": "st_a", "active": False},
        blocking=True,
    )
    assert not sound.is_on and sound.extra_state_attributes == {"source": None}
    assert await hass.config_entries.async_unload(entry.entry_id)
    hass.states.async_set(sensor, "off")
    hass.states.async_set(sensor, "on")
    await hass.async_block_till_done()
    assert len(calls) == 1


async def test_frigate_options(hass: HomeAssistant) -> None:
    entry = await _setup(hass)
    api = hass.config_entries.options
    flow = await api.async_init(entry.entry_id)
    key = flow["flow_id"]
    await api.async_configure(key, {"next_step_id": "house"})
    form = await api.async_configure(key, {"next_step_id": "babyphone"})
    assert form["data_schema"]({})["mode"] == "off"
    error = await api.async_configure(key, {"mode": "confirm"})
    assert error["errors"] == {"sensor": "babyphone_sensor_required"}
    settings = {"mode": "trigger", "sensor": "binary_sensor.test"}
    await api.async_configure(key, settings)
    await hass.async_block_till_done()
    assert entry.options["babyphone"] == settings


async def test_local_classifier_files(hass: HomeAssistant, hass_client: Any) -> None:
    """The card's route serves the model and scripts with matching cache policy."""
    await _setup(hass)
    client = await hass_client()
    root = "/chatassistant_card/"
    card = await client.get(root + "chatassistant-card.js?v=test")
    assert card.status == 200
    await card.read()
    for name in (
        "classifier.js",
        "pcm.js",
        "audio_bundle.mjs",
        "audio_wasm_nosimd_internal.js",
        "audio_wasm_nosimd_internal.wasm",
        "yamnet.tflite",
        "LICENSE",
        "NOTICE",
    ):
        response = await client.get(f"{root}babyphone/{name}?v=test")
        assert response.status == 200
        assert response.headers.get("Cache-Control") == card.headers.get(
            "Cache-Control"
        )
        content = await response.read()
        if name.endswith(".wasm"):
            assert content.startswith(b"\0asm")
        if name.endswith(".tflite"):
            assert content[4:8] == b"TFL3" and b"Baby cry, infant cry" in content
        if name.endswith((".js", ".mjs")):
            assert "javascript" in response.content_type
            assert b"https://" not in content


@pytest.mark.parametrize(("level", "threshold"), [("medium", 0.20), ("high", 0.15)])
async def test_cry_window(
    hass: HomeAssistant, hass_ws_client: Any, level: str, threshold: float
) -> None:
    await _setup(hass)
    card = await _card(hass_ws_client, "st_a", "A")
    assert await command(card, "start", token="cry", duration=1, cry_sensitivity=level)
    assert await command(card, "ready", token="cry")
    event = {"token": "cry", "trigger": "yamnet", "seconds": 2, "score": threshold}
    for bad in ({"score": threshold - 0.001}, {"seconds": 1}, {"seconds": 4}):
        assert not await command(card, "noise", **(event | bad))
    assert await command(card, "noise", **event)
    assert await command(card, "stop", token="cry")
