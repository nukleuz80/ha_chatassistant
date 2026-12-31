"""Fast doorbell overlays in ChatAssistant (v2.45.0)."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from pathlib import Path
import re
from time import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, Mock

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_live_transcripts import _card
import voluptuous as vol

from custom_components.chatassistant import doorbell
from custom_components.chatassistant.const import (
    CONF_DOORBELL_CAMERA_ENTITY,
    CONF_DOORBELL_ENABLED,
    CONF_DOORBELL_IMAGE_ENTITY,
    CONF_DOORBELL_PROFILES,
    CONF_DOORBELL_RING_ENTITY,
    CONF_DOORBELL_STREAM,
    CONF_DOORBELL_TIMEOUT,
    CONF_DOORBELL_UNLOCK_SCRIPT,
)
from custom_components.chatassistant.doorbell import discovery_candidates
from custom_components.chatassistant.notify_channels import CONF_XPLORA_NOTIFY_TARGETS
from homeassistant.config_entries import ConfigEntryState, ConfigSubentryData
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse, callback
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.setup import async_setup_component

DOMAIN = "chatassistant"
RING = "binary_sensor.turklingel_eltern_ringing"
CAMERA = "camera.turklingel_eltern"
IMAGE = "image.turklingel_eltern_event_image"
UNLOCK = "script.tursummer_mama_oeffnen"


async def _setup(hass: HomeAssistant, **extra: Any) -> MockConfigEntry:
    assert await async_setup_component(hass, "http", {})
    options = {
        "ai_summary": False,
        "show_user_name": False,
        CONF_DOORBELL_ENABLED: True,
        CONF_DOORBELL_RING_ENTITY: RING,
        CONF_DOORBELL_CAMERA_ENTITY: CAMERA,
        CONF_DOORBELL_IMAGE_ENTITY: IMAGE,
        CONF_DOORBELL_STREAM: "turklingel_eltern",
        CONF_DOORBELL_UNLOCK_SCRIPT: UNLOCK,
        CONF_DOORBELL_TIMEOUT: 45,
        **extra,
    }
    entry = MockConfigEntry(domain=DOMAIN, data={}, options=options, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


@pytest.mark.usefixtures("german")
async def test_doorbell_broadcast_replay_and_deduplication(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """All subscribed stations receive one event; late stations get replay."""
    hass.states.async_set(RING, "off")
    hass.states.async_set(CAMERA, "idle")
    hass.states.async_set(IMAGE, "2026-12-05T12:00:00+00:00")
    starts: list[str] = []
    bus_events: list[dict[str, Any]] = []
    hass.bus.async_listen(
        "chatassistant_doorbell_event",
        callback(lambda event: bus_events.append(dict(event.data))),
    )

    async def start_stream(call: ServiceCall) -> None:
        entity_id = call.data.get("entity_id")
        if isinstance(entity_id, list):
            starts.extend(entity_id)
        elif entity_id:
            starts.append(str(entity_id))

    hass.services.async_register("eufy_security", "start_p2p_livestream", start_stream)
    entry = await _setup(hass)
    migrated = entry.options[CONF_DOORBELL_PROFILES]
    assert len(migrated) == 1
    assert migrated[0]["id"] == "doorbell_primary"
    assert migrated[0]["live"]["camera_entity"] == CAMERA

    first = await _card(hass_ws_client, "st_kitchen", "Küche")
    second = await _card(hass_ws_client, "st_hall", "Flur")

    hass.states.async_set(RING, "on")
    await hass.async_block_till_done()
    await first.drain()
    await second.drain()

    first_events = first.of("doorbell_incoming")
    second_events = second.of("doorbell_incoming")
    assert len(first_events) == len(second_events) == 1
    assert first_events[0] == second_events[0]
    event = first_events[0]
    assert starts == [CAMERA]
    assert event["camera_entity"] == CAMERA
    assert event["image_entity"] == IMAGE
    assert event["stream"] == "turklingel_eltern"
    assert event["unlock_script"] == UNLOCK
    assert event["timeout_seconds"] == 45
    assert event["profile_id"] == "doorbell_primary"
    assert event["adapter"] == "eufy"
    assert bus_events == [
        {
            "action": "ring",
            "profile_id": "doorbell_primary",
            "profile_name": "Türklingel",
            "adapter": "eufy",
            "ring_entity": RING,
            "camera_entity": CAMERA,
            "stations": 2,
            "push_targets": [],
        }
    ]

    # Updating the already-on sensor must not create a duplicate ring.
    hass.states.async_set(RING, "on")
    await hass.async_block_till_done()
    await first.drain()
    assert len(first.of("doorbell_incoming")) == 1

    # A station that connects while the button remains pressed gets one replay.
    late = await _card(hass_ws_client, "st_tablet", "Tablet")
    await late.drain()
    replay = late.of("doorbell_incoming")
    assert len(replay) == 1
    assert replay[0]["event_id"] == event["event_id"]


async def test_doorbell_options_and_frontend_contract(
    hass: HomeAssistant,
) -> None:
    """Options expose only selectors plus the secure script service contract."""
    entry = MockConfigEntry(domain=DOMAIN, data={}, options={}, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    flow = await hass.config_entries.options.async_init(entry.entry_id)
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "doors"}
    )
    assert "doorbell" in flow["menu_options"]
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "doorbell"}
    )
    assert flow["step_id"] == "doorbell"
    hass.states.async_set(CAMERA, "idle")
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"profile_action": "add"}
    )
    assert flow["step_id"] == "doorbell_camera"
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {CONF_DOORBELL_CAMERA_ENTITY: CAMERA}
    )
    assert flow["step_id"] == "doorbell_edit"
    result = await hass.config_entries.options.async_configure(
        flow["flow_id"],
        {
            "enabled": True,
            "name": "Haustür Eltern",
            "adapter": "eufy",
            "trigger_entity": RING,
            "trigger_kind": "binary_sensor",
            "trigger_state": "on",
            "camera_entity": CAMERA,
            "image_entity": IMAGE,
            "stream": "turklingel_eltern",
            "unlock_script": UNLOCK,
            "timeout_s": 45,
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    (profile,) = entry.options[CONF_DOORBELL_PROFILES]
    assert profile["actions"]["unlock_script"] == UNLOCK
    assert profile["live"]["camera_entity"] == CAMERA

    card = (
        Path(__file__).resolve().parents[2]
        / "custom_components/chatassistant/cards/chatassistant-card.js"
    )
    source = card.read_text(encoding="utf-8")
    await hass.async_block_till_done()
    await hass.config_entries.async_unload(entry.entry_id)
    assert "doorbell_incoming" in source
    assert "hass.callService('script', 'turn_on'" in source
    assert "type: 'chatassistant/camera_unlock', station_id" in source
    assert "{ entity_id: event.unlock_script }" in source
    assert re.search(r"confirmText: caT\('Tür öffnen'\)", source)
    assert "caLoadWebRtcCamera" in source
    assert "dock-doorbell-layer.compact" in source
    assert "entity: this._doorbell.camera_entity" in source
    assert "doorbell-tab" in source
    assert "chatassistant_global_doorbell_" in source
    assert "caScheduleGlobalDoorbellRuntime();" in source
    assert "caStartGlobalDoorbellRuntime(this._hass)" in source
    assert "refreshGlobalHass()" in source
    assert "!hasLocalCard && !hasGlobalOptIn" not in source
    assert "Türklingel auf allen HA-Seiten" in source
    assert "document.querySelector('home-assistant')" in source
    assert "this._mountDoorbellPlayer(true)" in source
    assert "CA_DOORBELL_FALLBACK_MS = 15000" in source
    # v2.63.4: fallback follows the ring window, invites close in the dock,
    # ring focus survives re-renders, only local avatar paths
    assert "this._doorbellDelays = caDoorbellDelays(event.timeout_seconds);" in source
    assert "const dialogRoot = (this._uiRoot && this._uiRoot()) || root;" in source
    assert "this._ringFocusSet !== this._ringKey" in source
    assert "picture: caLocalImagePath(event.caller_picture)," in source
    assert "caLocalImagePath(call.picture)" in source
    assert "switch.tasmota_shelly_tuersummer_mama" not in source


async def test_multiple_profiles_ring_independently(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """Two profiles can use different trigger kinds and keep separate identities."""
    second_ring = "event.side_door_button"
    hass.states.async_set(RING, "off")
    hass.states.async_set(CAMERA, "idle")
    hass.states.async_set(second_ring, "old", {"event_type": "ring"})
    profiles = [
        {
            "id": "front",
            "enabled": True,
            "name": "Vordertür",
            "adapter": "generic",
            "trigger": {
                "entity_id": RING,
                "kind": "binary_sensor",
                "state": "on",
                "event_type": "",
            },
            "poster": {"image_entity": "", "fallback_camera": CAMERA},
            "live": {"camera_entity": CAMERA, "go2rtc_stream": ""},
            "actions": {"prepare_script": "", "unlock_script": ""},
            "presentation": {"timeout_s": 45, "target_stations": []},
        },
        {
            "id": "side",
            "enabled": True,
            "name": "Seiteneingang",
            "adapter": "generic",
            "trigger": {
                "entity_id": second_ring,
                "kind": "event",
                "state": "on",
                "event_type": "ring",
            },
            "poster": {"image_entity": "", "fallback_camera": CAMERA},
            "live": {"camera_entity": CAMERA, "go2rtc_stream": "side_door"},
            "actions": {"prepare_script": "", "unlock_script": ""},
            "presentation": {"timeout_s": 45, "target_stations": ["st_kitchen"]},
        },
    ]
    await _setup(hass, **{CONF_DOORBELL_PROFILES: profiles})
    kitchen = await _card(hass_ws_client, "st_kitchen", "Küche")
    hall = await _card(hass_ws_client, "st_hall", "Flur")

    hass.states.async_set(RING, "on")
    hass.states.async_set(second_ring, "new", {"event_type": "ring"})
    await hass.async_block_till_done()
    await kitchen.drain()
    await hall.drain()

    kitchen_rings = kitchen.of("doorbell_incoming")
    assert {event["profile_id"] for event in kitchen_rings} == {"front", "side"}
    hall_rings = hall.of("doorbell_incoming")
    assert [event["profile_id"] for event in hall_rings] == ["front"]
    assert (
        next(event for event in kitchen_rings if event["profile_id"] == "side")[
            "stream"
        ]
        == "side_door"
    )


async def test_discovery_prefers_same_device_event_and_image(
    hass: HomeAssistant,
) -> None:
    """The wizard explains same-device Eufy matches instead of guessing silently."""
    entry = MockConfigEntry(domain=DOMAIN, data={}, options={}, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    device_registry = dr.async_get(hass)
    entity_registry = er.async_get(hass)
    device = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={("test", "doorbell-1")},
        manufacturer="Eufy Security",
        model="T8200",
    )
    entity_registry.async_get_or_create(
        "camera",
        "eufy_security",
        "camera-1",
        suggested_object_id="front_door",
        config_entry=entry,
        device_id=device.id,
        original_name="Front Door",
    )
    entity_registry.async_get_or_create(
        "event",
        "eufy_security",
        "ring-1",
        suggested_object_id="front_door_ring",
        config_entry=entry,
        device_id=device.id,
        original_name="Front Door Ring",
    )
    entity_registry.async_get_or_create(
        "image",
        "eufy_security",
        "event-image-1",
        suggested_object_id="front_door_event_image",
        config_entry=entry,
        device_id=device.id,
        original_name="Front Door Event Image",
    )

    candidates = discovery_candidates(hass)
    candidate = next(
        item for item in candidates if item["camera_entity"] == "camera.front_door"
    )
    assert candidate["adapter"] == "eufy"
    assert candidate["trigger_entity"] == "event.front_door_ring"
    assert candidate["trigger_kind"] == "event"
    assert candidate["image_entity"] == "image.front_door_event_image"
    assert candidate["trigger_reason"] == "same device, doorbell name, event entity"
    assert candidate["confidence"] > 90


async def test_prepare_survives_provider_exceptions(
    hass: HomeAssistant, caplog: Any
) -> None:
    """A provider error (Eufy: stream already running) must not escape (v2.62.1)."""
    from custom_components.chatassistant.doorbell import (
        ADAPTER_EUFY,
        DoorbellManager,
        DoorbellProfile,
    )

    class FailedCommandException(Exception):
        """Stand-in for eufy_security's own exception type."""

    message = {"value": "{'errorCode': 'device_livestream_already_running'}"}

    async def start(call: ServiceCall) -> None:
        raise FailedCommandException(message["value"])

    hass.services.async_register("eufy_security", "start_p2p_livestream", start)
    hass.states.async_set(CAMERA, "idle")
    manager = DoorbellManager(hass, lambda *_: None)
    profile = DoorbellProfile(
        id="front",
        name="Haustür",
        adapter=ADAPTER_EUFY,
        trigger_entity=RING,
        trigger_kind="binary",
        trigger_state="on",
        trigger_event_type="",
        camera_entity=CAMERA,
    )
    await manager._async_prepare(profile)
    assert "could not prepare" not in caplog.text

    signed_url = "https://stream.example.invalid/live?sig=synthetic-signature"
    message["value"] = f"device_offline: {signed_url}"
    await manager._async_prepare(profile)
    assert "Haustür could not prepare" in caplog.text
    assert "device_offline" in caplog.text
    assert "stream.example.invalid" not in caplog.text
    assert "synthetic-signature" not in caplog.text


async def test_eufy_stream_status_restart_and_reload(
    hass: HomeAssistant, caplog: Any, monkeypatch: Any
) -> None:
    """Eufy adapter reuses active stream, restarts stuck stream, and reloads broken add-on (#157)."""
    from custom_components.chatassistant.doorbell import (
        ADAPTER_EUFY,
        ADAPTER_REGISTRY,
        DoorbellManager,
        DoorbellProfile,
    )

    eufy_entry = MockConfigEntry(domain="eufy_security", title="Eufy Security", data={})
    eufy_entry.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=eufy_entry.entry_id,
        identifiers={("eufy_security", "doorbell_dev_1")},
        name="Haustür",
    )
    ent_reg = er.async_get(hass)
    ent_reg.async_get_or_create(
        "camera",
        "eufy_security",
        "doorbell_cam",
        suggested_object_id="turklingel_eltern",
        device_id=device.id,
        config_entry=eufy_entry,
    )
    status_reg = ent_reg.async_get_or_create(
        "sensor",
        "eufy_security",
        "doorbell_stream_status",
        suggested_object_id="turklingel_stream_status",
        device_id=device.id,
        config_entry=eufy_entry,
    )

    calls: list[str] = []
    start_behavior: list[Any] = []

    class EufyError(Exception):
        pass

    async def fake_start(call: ServiceCall) -> None:
        calls.append("start")
        if start_behavior:
            action = start_behavior.pop(0)
            if isinstance(action, Exception):
                raise action

    async def fake_stop(call: ServiceCall) -> None:
        calls.append("stop")

    hass.services.async_register("eufy_security", "start_p2p_livestream", fake_start)
    hass.services.async_register("eufy_security", "stop_p2p_livestream", fake_stop)
    hass.states.async_set(CAMERA, "idle")

    profile = DoorbellProfile(
        id="front_157",
        name="Haustür",
        adapter=ADAPTER_EUFY,
        trigger_entity=RING,
        trigger_kind="binary",
        trigger_state="on",
        trigger_event_type="",
        camera_entity=CAMERA,
    )
    manager = DoorbellManager(hass, lambda *_: None)
    ADAPTER_REGISTRY[ADAPTER_EUFY]._last_reload_at.clear()

    # 1. Stream is already STREAMING according to sensor -> do NOT call start
    hass.states.async_set(status_reg.entity_id, "StreamStatus.STREAMING")
    await manager._async_prepare(profile)
    assert calls == []

    # 2. "already running" while sensor is idle -> stop once + start once
    hass.states.async_set(status_reg.entity_id, "StreamStatus.IDLE")
    start_behavior.extend([EufyError("device_livestream_already_running"), None])
    await manager._async_prepare(profile)
    assert calls == ["start", "stop", "start"]

    # 3. Broken add-on connection -> reload eufy_security once + retry start
    calls.clear()
    reload_mock = AsyncMock(return_value=True)
    monkeypatch.setattr(hass.config_entries, "async_reload", reload_mock)
    start_behavior.extend([EufyError("Connection to add-on was broken. please reload the integration!"), None])
    await manager._async_prepare(profile)
    assert reload_mock.await_count == 1
    assert reload_mock.await_args.args == (eufy_entry.entry_id,)
    assert calls == ["start", "start"]

    # Second broken-connection error within 10 min -> no further reload, clear warning
    calls.clear()
    start_behavior.extend([EufyError("Connection to add-on was broken. please reload the integration!")])
    await manager._async_prepare(profile)
    assert reload_mock.await_count == 1
    assert calls == ["start"]
    assert "cooldown active" in caplog.text


@pytest.mark.parametrize(
    ("stop_error", "second_start_error", "expected_error", "expected_calls"),
    [
        ("device_livestream_not_running", None, None, ["start", "stop", "start"]),
        ("device_not_found", None, "device_not_found", ["start", "stop"]),
        (
            "device_livestream_not_running",
            "device_livestream_already_running",
            "device_livestream_already_running",
            ["start", "stop", "start"],
        ),
    ],
)
async def test_eufy_stream_ended_before_stop(
    hass: HomeAssistant,
    stop_error: str,
    second_start_error: str | None,
    expected_error: str | None,
    expected_calls: list[str],
) -> None:
    """A stream that ended by itself is started again exactly once."""
    from custom_components.chatassistant.doorbell import (
        ADAPTER_EUFY,
        DoorbellProfile,
        EufyDoorbellAdapter,
    )

    class EufyError(Exception):
        pass

    calls: list[str] = []
    start_errors = ["device_livestream_already_running", second_start_error]

    async def fake_start(call: ServiceCall) -> None:
        calls.append("start")
        if error := start_errors.pop(0):
            raise EufyError(f"{{'errorCode': '{error}'}}")

    async def fake_stop(call: ServiceCall) -> None:
        calls.append("stop")
        raise EufyError(f"{{'errorCode': '{stop_error}'}}")

    hass.services.async_register("eufy_security", "start_p2p_livestream", fake_start)
    hass.services.async_register("eufy_security", "stop_p2p_livestream", fake_stop)
    hass.states.async_set("camera.test_door", "idle")
    profile = DoorbellProfile(
        id="test_door",
        name="Test",
        adapter=ADAPTER_EUFY,
        trigger_entity="binary_sensor.test_ring",
        trigger_kind="binary",
        trigger_state="on",
        trigger_event_type="",
        camera_entity="camera.test_door",
    )

    prepare = EufyDoorbellAdapter().async_prepare(hass, profile)
    if expected_error is None:
        await prepare
    else:
        with pytest.raises(EufyError, match=expected_error):
            await prepare
    assert calls == expected_calls


async def test_visit_manual_and_takeover(
    hass: HomeAssistant, hass_ws_client: Any, monkeypatch: Any
) -> None:
    """A second station may claim a real visit even while start is pending."""
    hass.states.async_set(RING, "off")
    entry = await _setup(hass, door_ai=True, door_pipeline="local")
    doors = entry.runtime_data.session_manager.doorbells
    first = await _card(hass_ws_client, "st_first", "First")
    second = await _card(hass_ws_client, "st_second", "Second")
    settings = {"enabled": True, "knowledge": "No advertising.", "quick": "Thanks."}
    saved = await first.cmd("chatassistant/door_settings", settings=settings)
    assert saved["result"]["available"]
    loaded = await first.cmd("chatassistant/door_settings")
    assert loaded["result"]["knowledge"] == settings["knowledge"]
    await doors.async_test_ring(push=False)
    assert doors.visit is None
    hass.states.async_set(RING, "on")
    await hass.async_block_till_done()
    visit = doors.visit
    assert visit.phase == "ready" and visit.task is None
    command = "chatassistant/door_visit"
    args = {"event_id": visit.event_id}
    for card in (first, second):
        result = await card.cmd(
            command, **args, station_id=card.station_id, action="watch"
        )
        assert result["success"]
    monkeypatch.setattr(visit, "run", lambda: setattr(visit, "phase", "notice"))
    for card, expected in ((first, True), (second, False)):
        result = await card.cmd(
            command, **args, station_id=card.station_id, action="start"
        )
        assert result["success"] is expected
    hass.states.async_set(RING, "off")
    await hass.async_block_till_done()
    hass.states.async_set(RING, "on")
    await hass.async_block_till_done()
    assert doors.visit is visit
    run = Mock()
    monkeypatch.setattr(visit, "run", run)
    visit.phase = "play"
    owner = {**args, "station_id": first.station_id}
    other = {**args, "station_id": second.station_id}
    assert not (await second.cmd(command, **other, action="played"))["success"]
    assert (await second.cmd(command, **other, action="quick", index=0))["success"]
    run.assert_not_called()
    assert (await first.cmd(command, **owner, action="played"))["success"]
    run.assert_called_once_with(reply="Thanks.")
    assert (await first.cmd(command, **owner, action="played"))["success"]
    assert not (await second.cmd(command, **other, action="audio", pcm="AAA="))[
        "success"
    ]
    assert not (await first.cmd(command, **owner, action="audio", pcm="!"))["success"]
    assert (await first.cmd(command, **owner, action="audio", pcm="AAA="))["success"]
    run.assert_called_with(bytes(2))
    assert (await second.cmd(command, **other, action="quick", index=0))["success"]
    run.assert_called_with(reply="Thanks.")
    result = await second.cmd(
        command, **args, station_id=second.station_id, action="accept"
    )
    assert result["success"]
    await first.drain()
    assert any(e.get("phase") == "accepted" for e in first.events)
    assert doors.visit is None
    assert not (
        await first.cmd(command, **args, station_id=first.station_id, action="start")
    )["success"]
    await hass.config_entries.async_unload(entry.entry_id)


async def test_door_pipeline_options(hass: HomeAssistant, monkeypatch: Any) -> None:
    """No implicit pipeline or opt-in."""
    entry = await _setup(hass)
    assert not entry.runtime_data.session_manager.doorbells.pipeline
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "doors"}
    )
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "door_assistant"}
    )
    assert flow["step_id"] == "door_assistant"
    result = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"door_ai": True, "advanced": {"door_keep": False}}
    )
    assert result["errors"]["base"] == "door_pipeline_missing"
    from homeassistant import components

    pipelines = SimpleNamespace(
        async_get_pipelines=lambda _: [SimpleNamespace(id="local", name="Local")]
    )
    monkeypatch.setattr(components, "assist_pipeline", pipelines, raising=False)
    hass.config.components.add("assist_pipeline")
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "doors"}
    )
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "door_assistant"}
    )
    result = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"door_ai": True, "advanced": {"door_keep": False}, "door_pipeline": "local"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options["door_pipeline"] == "local"
    hass.config.components.remove("assist_pipeline")
    await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize(
    "interrupt",
    [
        "stt",
        "agent",
        "tts",
        "unload",
        "reply",
        "unsafe",
        "cloud",
        "no_audio",
        "voice_stop",
        "profiles",
        "contact",
        "appointment",
        "privacy",
    ],
)
async def test_local_door_turns(
    hass: HomeAssistant, monkeypatch: Any, interrupt: str, caplog: Any
) -> None:
    """Run real state transitions with controlled provider boundaries."""
    import sys

    assist_pipeline = SimpleNamespace(async_get_pipeline=None)
    monkeypatch.setitem(
        sys.modules, "homeassistant.components.assist_pipeline.pipeline", assist_pipeline
    )
    monkeypatch.setitem(
        sys.modules,
        "homeassistant.components.tts.const",
        SimpleNamespace(DATA_COMPONENT="tts"),
    )

    hass.states.async_set(RING, "off")
    entry = await _setup(hass, door_ai=True, door_pipeline="local", door_keep=True)
    doors = entry.runtime_data.session_manager.doorbells
    hass.states.async_set(RING, "on")
    await hass.async_block_till_done()
    visit = doors.visit
    pipeline = SimpleNamespace(
        conversation_engine="conversation.local",
        language="de",
        stt_engine="stt.local",
        stt_language="de",
        tts_engine="tts.local",
        tts_language="de",
        tts_voice=None,
    )
    monkeypatch.setattr(assist_pipeline, "async_get_pipeline", lambda *_: pipeline)
    for domain, platform in (
        ("conversation", "ollama"),
        ("stt", "wyoming"),
        ("tts", "wyoming"),
    ):
        er.async_get(hass).async_get_or_create(
            domain, platform, "local", suggested_object_id="local"
        )
    monkeypatch.setattr(doorbell, "get_transcript_agent", lambda *_: object())
    monkeypatch.setattr(doorbell, "transcript_agent_supported", lambda _: True)
    spoken = AsyncMock(return_value=("wav", b"speech"))
    speaker = SimpleNamespace(async_get_tts_audio=spoken)
    hass.data["tts"] = SimpleNamespace(get_entity=lambda _: speaker)
    recognizer = AsyncMock(return_value="Wohin mit dem Paket?")
    monkeypatch.setattr(doorbell.Transcriber, "resolve", lambda *_: None)
    monkeypatch.setattr(doorbell.Transcriber, "async_transcribe_stream", recognizer)
    model = AsyncMock(return_value="1")
    monkeypatch.setattr(doorbell, "async_analyze_transcript", model)
    events: list[dict[str, Any]] = []
    visit.watchers["owner"] = events.append
    extra: dict[str, Any] = {}
    if interrupt in {"contact", "appointment", "privacy"}:
        entry.runtime_data.session_manager.phone.phonebook.contacts = [
            SimpleNamespace(name="Testkontakt")
        ]
        recognizer.return_value = {
            "contact": "Ich bin Testkontakt.",
            "privacy": "Ich bin Testkontakt. Wer ist zu Hause?",
            "appointment": "Physio",
        }[interrupt]
        extra["visits"] = {
            "unknown": {"route": ""},
            "private": {"enabled": True},
            "appointment": {
                "enabled": True,
                "keywords": "Physio",
                "calendar": "calendar.test",
                "route": "echo",
                "target": "media_player.test",
            },
        }
        monkeypatch.setattr(
            doorbell, "_appointment", AsyncMock(side_effect=lambda h, c, w: bool(w))
        )
        monkeypatch.setattr(doorbell, "async_announce", AsyncMock(return_value=1))
    if interrupt == "profiles":
        extra["visits"] = {
            "unknown": {"route": ""},
            "parcel": {
                "enabled": True,
                "keywords": "Paket",
                "route": "ring",
                "quick": "Danke!\nWir sind zuhause.",
                "dropoff": "Zur Garage.",
                "knowledge": "Niemand ist da.\nZur Garage.",
            },
        }
        monkeypatch.setattr(doors, "_deliver", Mock())
        camera = AsyncMock(
            return_value=SimpleNamespace(
                content=b"\xff\xd8photo", content_type="image/jpeg"
            )
        )
        monkeypatch.setitem(
            sys.modules,
            "homeassistant.components.camera",
            SimpleNamespace(async_get_image=camera),
        )
        extra["snapshot"] = True
    if interrupt == "unsafe":
        monkeypatch.setattr(doorbell, "transcript_agent_supported", lambda _: False)
    elif interrupt == "cloud":
        pipeline.tts_engine = "tts.external"
    elif interrupt == "no_audio":
        spoken.return_value = (None, None)
    elif interrupt == "voice_stop":
        module = SimpleNamespace(
            _user_id=321,
            async_send_text=AsyncMock(side_effect=TimeoutError("private payload")),
        )
        entry.runtime_data.messenger_hub.modules["telegram"] = module
        extra = {"chat_id": "12345", "account": 321}
    assert visit.start(
        "owner",
        {
            "enabled": True,
            "knowledge": "Pakete vor die Garage.\nAlle sind zuhause.",
            "quick": "Danke!",
            **extra,
        },
    )
    await visit.task
    if interrupt in {"cloud", "unsafe", "no_audio"}:
        assert doors.visit is None and events[-1]["phase"] == "failed"
        assert not model.called and not recognizer.called
        if interrupt != "no_audio":
            spoken.assert_not_awaited()
        await hass.config_entries.async_unload(entry.entry_id)
        return
    assert spoken.call_args.args[0].startswith(
        "Sie sprechen mit einem digitalen Assistenten."
    )
    assert visit.phase == "play"
    visit.played()
    if interrupt in {"contact", "appointment", "privacy"}:
        assert "externe Dienste" in spoken.call_args.args[0]
        visit.run(b"audio")
        await visit.task
        assert (
            spoken.call_args.args[0]
            == {
                "contact": "Hallo Testkontakt!",
                "privacy": "Ich richte das aus.",
                "appointment": "Einen Moment, ich sage Bescheid.",
            }[interrupt]
        )
        assert not model.called
        if interrupt == "appointment":
            await hass.async_block_till_done()
            doorbell.async_announce.assert_awaited_once_with(
                hass, ["media_player.test"], visit.title(), private_message=True
            )
        visit.stop()
        await hass.config_entries.async_unload(entry.entry_id)
        return
    if interrupt == "profiles":
        assert "Foto" in spoken.call_args.args[0]
        camera.assert_not_awaited()
        visit.run(b"audio")
        await visit.task
        assert visit.image == b"\xff\xd8photo"
        camera.assert_awaited_once()
        assert visit.title().endswith("Paket")
        assert visit.quick == ["Danke!"] and visit.knowledge == ["Zur Garage."]
        assert spoken.call_args.args[0] == "Zur Garage."
        doors._deliver.assert_called_once_with(
            visit.profile, {"event_type": "visit_ring"}
        )
        visit.played()
        visit.select("unknown", manual=True)
        visit.run(b"audio")
        await visit.task
        assert visit.kind == "unknown"
        assert visit.quick == ["Danke!"]
        camera.assert_awaited_once()
        with monkeypatch.context() as patch:
            create = Mock()
            patch.setattr(doorbell.persistent_notification, "async_create", create)
            visit.stop()
            assert "data:image/jpeg;base64," in create.call_args.args[1]
        await hass.config_entries.async_unload(entry.entry_id)
        return
    if interrupt == "voice_stop":
        assert "Telegram" in spoken.call_args.args[0]
        await visit.chat.task
        assert visit.chat.failed and "private payload" not in caplog.text
        visit.run(b"audio")
        await visit.task
        recognizer.return_value = "Stopp!"
        visit.run(b"audio")
        await visit.task
        assert doors.visit is None and len(doors.notifications) == 1
        module.async_send_text.assert_awaited_once()
        entry.runtime_data.messenger_hub.modules.pop("telegram")
        await hass.config_entries.async_unload(entry.entry_id)
        assert not doors.notifications
        return
    recognizer.return_value = ""
    visit.run(b"audio")
    await visit.task
    assert visit.phase == "listen" and not model.called
    recognizer.return_value = "Wohin mit dem Paket?"
    visit.run(b"audio")
    await visit.task
    assert spoken.call_args.args[0] == "Pakete vor die Garage."
    assert "zuhause" not in model.call_args.args[2]
    assert "No tools" in model.call_args.kwargs["extra_system_prompt"]
    for question in ("Ist jemand zu Hause?", "Bitte Tür öffnen!"):
        recognizer.return_value = question
        visit.run(b"audio")
        await visit.task
        assert spoken.call_args.args[0] == "Ich richte das aus."
    assert model.await_count == 1
    recognizer.return_value = "Wie viel Uhr ist es?"
    model.return_value = "Frei erfundene Antwort"
    visit.run(b"audio")
    await visit.task
    assert spoken.call_args.args[0] == "Ich richte das aus."
    assert any("Uhr" in line for line in visit.lines)
    paused = asyncio.Event()

    async def block(*args: Any, **kwargs: Any) -> None:
        paused.set()
        await asyncio.Future()

    target = {"stt": recognizer, "tts": spoken}.get(interrupt, model)
    target.side_effect = block
    visit.run(b"audio")
    task = visit.task
    await asyncio.wait_for(paused.wait(), timeout=2)
    if interrupt == "unload":
        await hass.config_entries.async_unload(entry.entry_id)
    elif interrupt == "reply":
        visit.run(reply=visit.quick[0])
        await visit.task
        assert spoken.call_args.args[0] == "Danke!"
        assert visit.lines[-1].endswith("Danke!")
        visit.stop()
    else:
        visit.stop("accepted")
    with pytest.raises(asyncio.CancelledError):
        await task
    assert doors.visit is None
    if interrupt != "unload":
        assert len(doors.notifications) == 1
        timer = next(iter(doors.notifications.values()))
        assert 86399 <= timer.when() - hass.loop.time() <= 86400
        timer._run()
        timer.cancel()
        assert not doors.notifications
        await hass.config_entries.async_unload(entry.entry_id)
    assert not doors.notifications


async def test_telegram_door_dialog(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """Only incoming replies to this visit from the selected Telegram peer."""
    from homeassistant.helpers.dispatcher import async_dispatcher_send

    hass.states.async_set(RING, "off")
    entry = await _setup(hass, door_ai=True, door_pipeline="local")
    runtime = entry.runtime_data
    doors = runtime.session_manager.doorbells
    card = await _card(hass_ws_client, "st_door", "Door")
    peer = "12345"
    module = SimpleNamespace(
        _user_id=321,
        async_list_chats=AsyncMock(return_value=[{"kind": "user", "id": peer}]),
        async_send_text=AsyncMock(
            return_value={"out": True, "id": 41, "chat_id": peer}
        ),
        async_edit_message=AsyncMock(),
    )
    runtime.messenger_hub.modules["telegram"] = module
    settings = {"enabled": True, "knowledge": "", "quick": "Danke!", "chat_id": "77"}
    command = "chatassistant/door_settings"
    assert not (await card.cmd(command, settings=settings))["success"]
    module.async_list_chats.side_effect = TimeoutError("private")
    assert not (await card.cmd(command, settings=settings))["success"]
    module.async_list_chats.side_effect = None
    settings["chat_id"] = peer
    result = await card.cmd(command, settings=settings)
    assert result["success"] and "account" not in result["result"]
    saved = await doors.settings.async_load()
    assert saved["account"] == 321
    hass.states.async_set(RING, "on")
    await hass.async_block_till_done()
    visit = doors.visit
    chat = visit.chat = doorbell.DoorChat(visit, peer, saved["account"])
    visit.lines = ["Hello"]
    visit.quick = ["Danke!"]
    visit.words = {"visit": "Visit", "reply": "Reply", "closed": "Closed"}
    chat.update()
    assert not chat.task
    visit.played()
    await chat.task
    assert "1. Danke!" in module.async_send_text.call_args.args[1]
    incoming = {
        "module": "telegram",
        "chat_id": peer,
        "out": False,
        "id": 42,
        "reply": {"id": 41},
        "text": "1",
    }
    event = {
        "module": "telegram",
        "type": "message",
        "chat": {"kind": "user", "id": peer},
        "message": incoming,
    }
    visit.phase = "play"
    for patch in (
        {"id": 45, "text": "9"},
        {"out": True},
        {"reply": {"id": 40}},
        {"chat_id": "77"},
        {"forwarded": True},
        {"edited_at": "later"},
        {"module": "other"},
        {"id": 44, "text": "Wir sind zuhause."},
    ):
        chat.receive({**event, "message": {**incoming, **patch}})
    chat.receive({**event, "chat": {"kind": "group", "id": peer}})
    module._user_id = 123
    chat.receive(event)
    assert not visit.queue
    module._user_id = 321
    async_dispatcher_send(hass, doorbell.SIGNAL_MESSENGER_EVENT, event)
    await hass.async_block_till_done()
    chat.receive(event)
    assert visit.queue == ["Danke!"]
    chat.receive({**event, "message": {**incoming, "id": 43, "text": "Bitte warten."}})
    assert visit.queue == ["Danke!", "Bitte warten."]
    visit.request = "Question"
    visit.lines.append("Question")
    chat.update()
    await chat.task
    visit.stop()
    await chat.task
    assert not chat.unsubscribe
    module.async_send_text.assert_awaited_once()
    assert module.async_edit_message.call_args.args[:2] == (peer, "41")
    assert "Closed" in module.async_edit_message.call_args.args[2]
    assert "Question" in module.async_edit_message.call_args.args[2]
    visit.respond("late")
    assert len(visit.queue) == 2
    runtime.messenger_hub.modules.pop("telegram")
    await hass.config_entries.async_unload(entry.entry_id)


async def test_visit_signals(hass: HomeAssistant, monkeypatch: Any) -> None:
    """Speech takes precedence over indirect signals. Never disclose a face label."""
    now = doorbell.dt_util.now()
    monkeypatch.setattr(doorbell.dt_util, "now", lambda: now)
    monkeypatch.setattr(
        doorbell.dt_util, "utcnow", lambda: doorbell.dt_util.as_utc(now)
    )
    profiles = {
        "parcel": {
            "keywords": "UPS, DHL",
            "label_sensor": "sensor.logo",
            "labels": "package,dpd",
            "shipment": "binary_sensor.delivery",
        },
        "appointment": {"calendar": "calendar.visits", "keywords": "Physio, Massage"},
        "shopping": {"keywords": "Einkauf"},
        "private": {"face_sensor": "sensor.face", "trained": "Testgast"},
    }

    async def match(text: str = "Hallo") -> tuple[str, str]:
        return await doorbell.visit_type(hass, profiles, text)

    assert await match("Groups") == ("unknown", "")
    assert await match("Einkauf") == ("shopping", "")
    hass.states.async_set(
        "person.test_guest", "not_home", {"friendly_name": "Testgast"}
    )
    assert await match("Ich bin Testgast") == ("private", "Testgast")
    assert await match("Ist Testgast da?") == ("unknown", "")
    hass.states.async_set("sensor.face", "Testgast")
    assert await match() == ("unknown", "")
    profiles["private"]["faces"] = True
    assert await match() == ("private", "")
    hass.states.async_set("sensor.face", "Other")
    assert await match() == ("unknown", "")
    profiles["shopping"].update(start="00:00", end="23:59")
    assert await match() == ("shopping", "")
    hass.states.async_set("binary_sensor.delivery", "on")
    assert await match() == ("parcel", "")
    hass.states.async_set("binary_sensor.delivery", "off")
    hass.states.async_set("sensor.logo", "DPD")
    assert await match() == ("parcel", "")
    hass.states.async_set("sensor.logo", "unknown")
    profiles["shopping"].clear()
    assert await match("Physio") == ("unknown", "")
    event = {"summary": "Physio"}
    service = AsyncMock(return_value={"calendar.visits": {"events": [event]}})
    monkeypatch.setattr(type(hass.services), "async_call", service)
    for minutes in (-31, -30, 0, 30, 31):
        event["start"] = (now + timedelta(minutes=minutes)).isoformat()
        assert await match("Physio") == (
            "appointment" if abs(minutes) <= 30 else "unknown",
            "",
        )
        assert await match("Massage") == ("unknown", "")
        assert await match("DHL Physio") == ("parcel", "")
    assert service.await_count == 10
    for response in (None, {"events": 1}, {"events": [None, {"summary": 42}]}):
        service.return_value = {"calendar.visits": response}
        assert await match("Physio") == ("unknown", "")
    service.return_value = {"calendar.visits": {"events": [event]}}
    event["start"] = "2026-01-01"
    assert await match("Physio") == ("unknown", "")
    hass.states.async_set("sensor.face", "Testgast")
    monkeypatch.setattr(doorbell.dt_util, "utcnow", lambda: now + timedelta(minutes=5))
    assert await match() == ("unknown", "")


async def test_profile_routes(
    hass: HomeAssistant, hass_ws_client: Any, monkeypatch: Any
) -> None:
    entry = await _setup(hass, door_ai=True, door_pipeline="local")
    doors = entry.runtime_data.session_manager.doorbells
    card = await _card(hass_ws_client, "st_visit", "Visit")
    settings = {
        "enabled": True,
        "knowledge": "",
        "quick": "",
        "visits": {
            "unknown": {"route": ""},
            "parcel": {
                "enabled": True,
                "route": "push",
                "target": "script.invalid",
                "knowledge": "",
                "quick": "",
            },
        },
    }
    command = "chatassistant/door_settings"
    assert not (await card.cmd(command, settings=settings))["success"]
    settings["visits"]["parcel"]["target"] = "mobile_app_test"
    assert (await card.cmd(command, settings=settings))["success"]
    visit = doors.visit = doorbell.DoorVisit(doors, doors.profiles[0], "test")
    visit.words = {"visit": "Visit", **{kind: kind for kind in doorbell.VISIT_TYPES}}
    visit.profiles = settings["visits"]
    visit.phase = "listen"
    visit.introduced = True
    args = {"event_id": "test", "station_id": card.station_id}
    action = "chatassistant/door_visit"
    assert (await card.cmd(action, **args, action="watch"))["success"]
    assert not (await card.cmd(action, **args, action="select", kind="private"))[
        "success"
    ]
    with monkeypatch.context() as patch:
        alert = AsyncMock()
        patch.setattr(visit, "alert", alert)
        for kind in ("parcel", "unknown", "parcel"):
            assert (await card.cmd(action, **args, action="select", kind=kind))[
                "success"
            ]
            assert visit.manual and visit.kind == kind
        await hass.async_block_till_done()
        alert.assert_awaited_once_with("parcel", "push", "mobile_app_test")
    await visit.alert("unknown", "push", "mobile_app_test")
    visit.lines = ["private speech"]
    visit.profiles = {
        kind: {"knowledge": "Nobody is home.", "quick": "Keiner ist da."}
        for kind in doorbell.VISIT_TYPES
    }
    for kind in doorbell.VISIT_TYPES:
        visit.select(kind)
        assert not visit.quick and not visit.knowledge
    with monkeypatch.context() as patch:
        service = AsyncMock()
        patch.setattr(type(hass.services), "async_call", service)
        patch.setattr(
            type(hass.services),
            "has_service",
            lambda _, domain, name: name == "alexa_media",
        )
        await visit.alert("private", "echo", "media_player.test")
        service.assert_awaited_once_with(
            "notify",
            "alexa_media",
            {
                "message": "Visit · private",
                "target": ["media_player.test"],
                "data": {"type": "announce"},
            },
            blocking=True,
        )
        await visit.alert("private", "push", "mobile_app_test")
        service.assert_awaited_with(
            "notify", "mobile_app_test", {"message": "Visit · private"}, blocking=True
        )
        patch.setattr(type(hass.services), "has_service", lambda *_: False)
        await visit.alert("private", "echo", "media_player.test")
        assert visit.route_failed
        visit.route_failed = False
        service.side_effect = TimeoutError
        await visit.alert("private", "push", "mobile_app_test")
        assert visit.route_failed
    visit.stop()
    await hass.config_entries.async_unload(entry.entry_id)


async def test_visit_chat_correction(hass: HomeAssistant) -> None:
    entry = await _setup(hass, door_ai=True, door_pipeline="local")
    runtime = entry.runtime_data
    doors = runtime.session_manager.doorbells
    module = SimpleNamespace(
        _user_id=321,
        async_send_text=AsyncMock(
            return_value={"out": True, "id": 41, "chat_id": "123"}
        ),
        async_edit_message=AsyncMock(),
    )
    runtime.messenger_hub.modules["telegram"] = module
    visit = doors.visit = doorbell.DoorVisit(doors, doors.profiles[0], "test")
    visit.profiles = {
        "unknown": {"route": ""},
        "private": {"route": "chat", "quick": "Danke!"},
    }
    visit.dialog = doorbell.DoorChat(visit, "123", 321)
    visit.image = b"private image"
    visit.words = {
        "visit": "Visit",
        "private": "Private",
        "unknown": "Unknown",
        "reply": "Reply",
        "closed": "Closed",
    }
    visit.introduced = True
    visit.lines = ["local only", "new question"]
    visit.request = "local only"
    visit.select("private")
    await visit.chat.task
    text = module.async_send_text.call_args.args[1]
    assert "Private" in text and "local only" not in text and "new question" in text
    visit.select("unknown", manual=True)
    await visit.dialog.task
    assert visit.chat is None and visit.dialog.unsubscribe is None
    runtime.messenger_hub.modules.pop("telegram")
    visit.stop()
    await hass.config_entries.async_unload(entry.entry_id)


async def test_visit_timer_and_audio_link(
    hass: HomeAssistant, hass_ws_client: Any, monkeypatch: Any
) -> None:
    """Only the designated station gets the timer and only two peers get PCM."""
    import base64

    hass.states.async_set(RING, "off")
    entry = await _setup(hass, door_ai=True, door_pipeline="local")
    doors = entry.runtime_data.session_manager.doorbells
    first = await _card(hass_ws_client, "st_first", "First")
    second = await _card(hass_ws_client, "st_second", "Second")
    settings = {
        "enabled": True,
        "knowledge": "",
        "quick": "",
        "auto_station": first.station_id,
    }
    assert (await first.cmd("chatassistant/door_settings", settings=settings))[
        "success"
    ]
    hass.states.async_set(RING, "on")
    await hass.async_block_till_done()
    visit = doors.visit
    command = "chatassistant/door_visit"

    async def act(card: Any, action: str, **data: Any) -> bool:
        result = await card.cmd(
            command,
            event_id=visit.event_id,
            station_id=card.station_id,
            action=action,
            **data,
        )
        return bool(result["success"])

    for card in (first, second):
        assert await act(card, "watch")
    assert 10 < visit.auto.when() - hass.loop.time() <= 15
    visit.automatic()
    for card in (first, second):
        await card.drain()
        assert any(e.get("automatic") for e in card.events) == (card is first)
    monkeypatch.setattr(visit, "run", lambda: setattr(visit, "phase", "notice"))
    assert await act(first, "start")
    assert visit.auto.cancelled()
    visit.task = asyncio.create_task(asyncio.sleep(60))
    task = visit.task
    assert await act(second, "talk")
    assert task.cancelled() and visit.phase == "intercom"
    assert not await act(first, "quick", index=0)
    pcm = base64.b64encode(bytes(4096)).decode()
    assert not await act(second, "relay", pcm=pcm)
    assert not await act(first, "relay", pcm="!")
    assert not await act(first, "relay", pcm="AAAA")
    assert not await act(first, "relay", pcm="")
    assert await act(first, "relay", pcm=pcm)
    await second.drain()
    assert any(e.get("pcm") == pcm for e in second.events)
    assert not await act(first, "switch")
    assert await act(second, "switch")
    assert await act(second, "relay", pcm=pcm)
    await first.drain()
    assert any(e.get("pcm") == pcm for e in first.events)
    assert await act(second, "stop")
    assert not await act(first, "relay", pcm=pcm)
    await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize("bot", [True, False])
@pytest.mark.parametrize("photo", [True, False])
async def test_visit_group(
    hass: HomeAssistant, hass_ws_client: Any, monkeypatch: Any, bot: bool, photo: bool, tmp_path: Path
) -> None:
    """Bind buttons and numeric replies to the active profile and approved sender."""
    hass.states.async_set(RING, "off")
    entry = await _setup(hass, door_ai=True, door_pipeline="local")
    runtime = entry.runtime_data
    doors = runtime.session_manager.doorbells
    card = await _card(hass_ws_client, "st_door", "Door")
    app = Mock()
    actions: list[ServiceCall] = []
    folder = tmp_path / "media"
    folder.mkdir()
    (folder / ".chatassistant-door-old.jpg").write_bytes(b"crashed")
    hass.config.media_dirs = {"missing": str(tmp_path / "none"), "local": str(folder)}
    hass.config.allowlist_external_dirs = {str(folder)}
    pictures: list[bytes] = []

    async def bot_action(call: ServiceCall) -> dict[str, Any] | None:
        actions.append(call)
        if call.service == "answer_callback_query":
            raise HomeAssistantError("private")
        if "file" in call.data:
            pictures.append(Path(call.data["file"]).read_bytes())
        return (
            {"chats": [{"chat_id": -55, "message_id": 42}]}
            if call.return_response
            else None
        )

    for name in (
        "send_photo", "send_message", "edit_message", "edit_caption",
        "answer_callback_query",
    ):
        hass.services.async_register(
            "telegram_bot", name, bot_action, supports_response=SupportsResponse.OPTIONAL
        )
    telegram = MockConfigEntry(
        domain="telegram_bot",
        title="Demo bot",
        entry_id="bot",
        state=ConfigEntryState.LOADED,
        subentries_data=[
            ConfigSubentryData(
                data={"chat_id": -55}, subentry_type="allowed_chat_ids",
                title="Family", unique_id="-55",
            )
        ],
    )
    telegram.add_to_hass(hass)
    runtime.session_manager.telegram_enabled = True
    runtime.session_manager._setup_telegram_listeners()
    relayed = Mock()
    monkeypatch.setattr(runtime.session_manager, "send_to_station", relayed)
    sent = {"out": True, "chat_id": "-55", "id": 42}
    module = SimpleNamespace(
        _user_id=321,
        _require_client=lambda: app,
        async_list_chats=AsyncMock(return_value=[{"kind": "group", "id": "-55"}]),
        async_send_media=AsyncMock(return_value=sent),
        async_send_text=AsyncMock(return_value=sent),
        async_edit_message=AsyncMock(),
    )
    runtime.messenger_hub.modules["telegram"] = module
    settings = {
        "enabled": True,
        "knowledge": "",
        "quick": "",
        "chat_id": "-55",
        "bot": "bot" if bot else "",
    }
    command = "chatassistant/door_settings"
    assert not (await card.cmd(command, settings=settings))["success"]
    settings["senders"] = ["77"]
    if bot:
        assert not (await card.cmd(command, settings={**settings, "bot": "missing"}))[
            "success"
        ]
    answer = await card.cmd(command, settings=settings)
    assert answer["success"]
    assert answer["result"]["bots"] == {"bot/-55": "Demo bot"}
    hass.states.async_set(RING, "on")
    await hass.async_block_till_done()
    v = doors.visit
    monkeypatch.setattr(v, "run", Mock())
    assert v.start("owner", await doors.settings.async_load())
    v.phase = "play"
    v.words = {
        "visit": "Visit",
        "reply": "Reply",
        "closed": "Closed",
        "parcel": "Parcel",
        "unknown": "Unknown",
    }
    v.profiles = {
        "unknown": {"route": "chat", "quick": "Wait"},
        "parcel": {"route": "chat", "quick": "Garage"},
    }
    v.introduced = True
    v.snapshot = photo
    v.lines = ["Hello"]
    if photo:
        v.chat.update()
        assert not v.chat.task
    v.request = "Parcel"
    v.lines.append("Parcel")
    v.request_line = 1
    v.dialog = v.chat
    v.chat = None
    if photo:
        v.image = b"jpeg"
    chat = v.dialog
    v.select("unknown")
    await chat.task
    old = next(iter(chat.buttons), "")
    v.select("parcel")
    await chat.task
    if bot:
        first, edit = actions
        assert first.service == ("send_photo" if photo else "send_message")
        assert first.data["config_entry_id"] == "bot" and first.data["chat_id"] == -55
        assert first.data["parse_mode"] == "plain_text"
        assert first.data["inline_keyboard"] == [[["Wait", old]]]
        assert pictures == ([b"jpeg"] if photo else [])
        if photo:
            assert not list(folder.iterdir()), "the borrowed picture is gone"
        assert edit.service == ("edit_caption" if photo else "edit_message")
        token = next(iter(chat.buttons))
        assert edit.data["message_id"] == 42
        assert edit.data["inline_keyboard"] == [[["Garage", token]]]

        async def fire(kind: str, **data: Any) -> None:
            hass.bus.async_fire(
                f"telegram_{kind}",
                {"bot": {"config_entry_id": "bot"}, "chat_id": -55, "user_id": 77, **data},
            )
            await hass.async_block_till_done(wait_background_tasks=True)

        press = {"id": "7", "data": token, "message": {"message_id": 42}}
        for change in (
            {"data": old}, {"user_id": 78}, {"chat_id": -56},
            {"bot": {"config_entry_id": "other"}}, {"message": None}, {}, {},
        ):
            await fire("callback", **{**press, **change})
        assert v.queue == ["Garage"]
        answers = [c for c in actions if c.service == "answer_callback_query"]
        assert len(answers) == 5 and answers[0].data["callback_query_id"] == "7"
        await fire("callback", id="8", data="/other")
        reply = {"id": 43, "reply_to_message_id": 42, "text": "1"}
        for change in ({"user_id": 78}, {"reply_to_message_id": 41}, {}, {}):
            await fire("text", **{**reply, **change})
        assert v.queue == ["Garage", "Garage"]
        bridged = [
            c for c in relayed.call_args_list
            if c.args[1].get("event_type") == "chat_message"
        ]
        assert len(bridged) == 1, "only the unrelated reply reaches the chat bridge"
    else:
        call = (module.async_send_media if photo else module.async_send_text).call_args
        assert "1. Wait" in call.args[-1]
        assert "1. Garage" in module.async_edit_message.call_args.args[-1]
        event = SimpleNamespace(
            chat_id=-55,
            message=SimpleNamespace(
                out=False,
                fwd_from=None,
                edit_date=None,
                media=None,
                id=43,
                reply_to_msg_id=42,
                message="1",
            ),
        )
        for sender in (78, 77, 77):
            event.sender_id = sender
            await chat.group_reply(event)
        assert v.queue == ["Garage"]
        v.quick = ["Ä" * 200] * 12
        chat.update()
        await chat.task
        caption = module.async_edit_message.call_args.args[-1]
        assert "12. " in caption and len(caption) <= (1024 if photo else 4096)
    chat.update()
    await chat.task
    v.stop()
    await chat.task
    assert not chat.active()
    if bot:
        assert "inline_keyboard" not in actions[-1].data
        before = list(v.queue)
        await fire("callback", **{**press, "id": "9"})
        assert v.queue == before, "nothing listens after the visit"
        assert chat.bound()
    else:
        app.remove_event_handler.assert_called_once()
    telegram.mock_state(hass, ConfigEntryState.NOT_LOADED)
    if bot:
        assert not chat.bound(), "a removed or stopped bot ends the chat"
    runtime.messenger_hub.modules.pop("telegram")
    await hass.config_entries.async_unload(entry.entry_id)


async def test_visit_camera_and_group_unavailable(
    hass: HomeAssistant, monkeypatch: Any, caplog: Any
) -> None:
    """A missing JPEG or disconnected group still permits a local text summary."""
    import sys

    entry = await _setup(hass, door_ai=True, door_pipeline="local", door_keep=True)
    runtime = entry.runtime_data
    doors = runtime.session_manager.doorbells
    visit = doors.visit = doorbell.DoorVisit(doors, doors.profiles[0], "test")
    camera = AsyncMock(side_effect=TimeoutError("private camera details"))
    monkeypatch.setitem(
        sys.modules,
        "homeassistant.components.camera",
        SimpleNamespace(async_get_image=camera),
    )
    await visit.capture()
    assert not visit.image
    module = SimpleNamespace(
        _user_id=321, _require_client=Mock(side_effect=RuntimeError("private group"))
    )
    runtime.messenger_hub.modules["telegram"] = module
    assert not doorbell.DoorChat(visit, "-55", 321).bound()
    chat = visit.chat = doorbell.DoorChat(visit, "-55", 321, senders=("77",))
    visit.words = {"visit": "Visit", "reply": "Reply", "closed": "Closed"}
    visit.lines = ["Hello"]
    visit.introduced = True
    visit.snapshot = True
    chat.update()
    assert chat.failed and not chat.task
    visit.stop()
    assert len(doors.notifications) == 1
    assert "private camera details" not in caplog.text
    assert "private group" not in caplog.text
    runtime.messenger_hub.modules.pop("telegram")
    await hass.config_entries.async_unload(entry.entry_id)


async def test_offline_selections_can_be_saved_and_removed(
    hass: HomeAssistant,
) -> None:
    """Keep offline devices selectable instead of rejecting the whole form."""
    hass.states.async_set(CAMERA, "idle")
    hass.states.async_set(RING, "off")
    profile = {
        "id": "door",
        "enabled": True,
        "name": "Door",
        "adapter": "generic",
        "trigger": {"entity_id": RING, "kind": "binary_sensor", "state": "on"},
        "live": {"camera_entity": CAMERA},
        "presentation": {"timeout_s": 45, "target_stations": ["st_phone", "st_gone"]},
    }
    entry = await _setup(
        hass,
        **{
            CONF_DOORBELL_PROFILES: [profile],
            CONF_XPLORA_NOTIFY_TARGETS: ["mobile_app_old"],
        },
    )
    api = hass.config_entries.options

    async def edit() -> tuple[dict[str, Any], dict[str, Any]]:
        manager = hass.data[DOMAIN]["session_manager"]
        manager.quiet.stations["st_phone"] = {
            "name": "Phone",
            "label": "Phone (Sam)",
            "seen": time(),
            "manual": True,
        }
        flow = await api.async_init(entry.entry_id)
        for step in ("doors", "doorbell"):
            flow = await api.async_configure(flow["flow_id"], {"next_step_id": step})
        flow = await api.async_configure(flow["flow_id"], {"profile_action": "door"})
        assert flow["step_id"] == "doorbell_edit"
        fields = {
            str(key): (key, value) for key, value in flow["data_schema"].schema.items()
        }
        selector = fields["target_stations"][1]
        data = {
            name: marker.default()
            for name, (marker, _) in fields.items()
            if marker.default is not vol.UNDEFINED
        }
        return flow, {"data": data, "options": selector.config["options"]}

    def saved() -> list[str]:
        (current,) = entry.options[CONF_DOORBELL_PROFILES]
        return current["presentation"]["target_stations"]

    flow, form = await edit()
    assert form["options"] == [
        {"value": "st_phone", "label": "Phone (Sam)"},
        {"value": "st_gone", "label": "st_gone"},
    ]
    await api.async_configure(flow["flow_id"], form["data"])
    await hass.async_block_till_done()
    assert saved() == ["st_phone", "st_gone"]

    for choice in (["st_phone"], []):
        flow, form = await edit()
        await api.async_configure(
            flow["flow_id"], {**form["data"], "target_stations": choice}
        )
        await hass.async_block_till_done()
        assert saved() == choice

    flow = await api.async_init(entry.entry_id)
    for step in ("notifications", "push"):
        flow = await api.async_configure(flow["flow_id"], {"next_step_id": step})
    fields = {str(key): value for key, value in flow["data_schema"].schema.items()}
    assert fields[CONF_XPLORA_NOTIFY_TARGETS].config["options"] == [
        {"value": "mobile_app_old", "label": "mobile_app_old"}
    ]
    await hass.config_entries.async_unload(entry.entry_id)
