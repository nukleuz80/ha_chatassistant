from __future__ import annotations

import asyncio
import base64
import json
from pathlib import Path
from typing import Any
from unittest.mock import patch

from pytest_homeassistant_custom_component.common import MockUser
from pytest_homeassistant_custom_component.components.recorder.common import (
    async_wait_recording_done,
)
from test_live_doorbell import _setup
from test_live_transcripts import Card, _card

from custom_components.chatassistant.const import (
    CONF_CAMERAS,
    CONF_DOORBELL_PROFILES,
    DOMAIN,
)
from custom_components.chatassistant.doorbell import EVENT_DOORBELL
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.recorder import async_initialize_recorder
from homeassistant.setup import async_setup_component

DOORBELL = "camera.demo_door"
CAMERA = "camera.demo_yard"
IMAGE = "image.demo_door"
UNLOCK = "script.demo_unlock"
RESTRICTED = "demo_entry"


def _profile(profile_id: str, **extra: Any) -> dict[str, Any]:
    return {
        "id": profile_id,
        "name": profile_id,
        "enabled": True,
        "trigger": {"entity_id": "binary_sensor.demo_door", "kind": "binary_sensor"},
        "live": {"camera_entity": DOORBELL, "go2rtc_stream": "demo_door"},
        "poster": {"image_entity": IMAGE},
        "actions": {"unlock_script": UNLOCK, "prepare_script": "script.demo_wake"},
        **extra,
    }


async def _cameras(card: Card) -> list[dict[str, Any]]:
    reply = await card.cmd("chatassistant/cameras", station_id=card.station_id)
    assert reply["success"], reply
    return reply["result"]["cameras"]


async def test_camera_options_round_trip(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """Add, edit and delete camera tabs on a connected station via the options flow."""
    entry = await _setup(hass)
    hass.states.async_set(CAMERA, "idle", {"friendly_name": "Demo-Hof"})
    card = await _card(hass_ws_client, "st_camera_options", "Teststation")
    configure = hass.config_entries.options.async_configure

    async def open_cameras() -> str:
        flow = await hass.config_entries.options.async_init(entry.entry_id)
        flow = await hass.config_entries.options.async_configure(
            flow["flow_id"], {"next_step_id": "house"}
        )
        flow_id = flow["flow_id"]
        menu = await configure(flow_id, {"next_step_id": "cameras"})
        assert menu["step_id"] == "cameras"
        return flow_id

    flow_id = await open_cameras()
    assert (await configure(flow_id, {"next_step_id": "camera_add"}))["type"] is (
        FlowResultType.FORM
    )
    invalid = await configure(
        flow_id, {"camera_entity": CAMERA, "stream": "https://example.test/?token=demo"}
    )
    assert invalid["errors"] == {"stream": "camera_stream_name"}
    saved = await configure(flow_id, {"camera_entity": CAMERA, "stream": "demo_yard"})
    assert saved["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    (camera,) = entry.options[CONF_CAMERAS]
    camera_id = camera["id"]
    inventory = {item["id"]: item for item in await _cameras(card)}
    assert card.of("cameras_updated")
    assert inventory[camera_id]["name"] == "Demo-Hof"
    assert inventory[camera_id]["stream"] == "demo_yard"

    async def edit_camera(**values: Any) -> None:
        flow_id = await open_cameras()
        menu = await configure(flow_id, {"next_step_id": "camera_choose"})
        assert menu["step_id"] == "camera_choose"
        form = await configure(flow_id, {"camera_id": camera_id})
        assert form["step_id"] == "camera_choose_edit"
        result = await configure(flow_id, {"camera_entity": CAMERA, **values})
        assert result["type"] is FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()

    await edit_camera(name="Hofkamera", stream="demo_yard")
    assert entry.options[CONF_CAMERAS][0]["id"] == camera_id
    assert {item["id"]: item["name"] for item in await _cameras(card)}[camera_id] == (
        "Hofkamera"
    )
    await edit_camera()
    assert entry.options[CONF_CAMERAS][0]["id"] == camera_id
    updated = {item["id"]: item for item in await _cameras(card)}[camera_id]
    assert updated["name"] == "Demo-Hof"
    assert updated["stream"] == ""
    await edit_camera(delete=True)
    assert entry.options[CONF_CAMERAS] == []
    assert all(item["id"] != camera_id for item in await _cameras(card))
    assert len(card.of("cameras_updated")) == 4


async def test_camera_inventory_and_permissions(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_user: MockUser,
    hass_read_only_access_token: str,
) -> None:
    """Inventory is station scoped and only exposes a local stream name."""
    await _setup(
        hass,
        **{
            CONF_CAMERAS: [{"id": "demo_yard", "camera_entity": CAMERA}],
            CONF_DOORBELL_PROFILES: [
                _profile(
                    RESTRICTED,
                    presentation={"target_stations": ["st_demo_guest"]},
                    live={
                        "camera_entity": DOORBELL,
                        "go2rtc_stream": "https://example.test/stream?token=private",
                    },
                ),
                _profile("demo_everywhere"),
                _profile("demo_disabled", enabled=False),
            ],
        },
    )
    hass_read_only_user.mock_policy(
        {"entities": {"entity_ids": {DOORBELL: {"read": True}, CAMERA: {"read": True}}}}
    )
    guest = Card(
        await hass_ws_client(access_token=hass_read_only_access_token), "st_demo_guest"
    )
    register = await guest.cmd(
        "chatassistant/register", station_id=guest.station_id, name="Gast"
    )
    assert register["success"]
    other = await _card(hass_ws_client, "st_demo_elsewhere", "Teststation")
    listed = {item["id"]: item for item in await _cameras(guest)}
    assert set(listed) == {RESTRICTED, "demo_everywhere", "demo_yard"}
    assert listed[RESTRICTED] == {
        "id": RESTRICTED,
        "kind": "doorbell",
        "name": RESTRICTED,
        "camera_entity": DOORBELL,
        "image_entity": "",
        "stream": "",
        "has_unlock": False,
    }
    assert listed["demo_everywhere"]["stream"] == "demo_door"
    assert listed["demo_yard"]["kind"] == "camera"
    assert "private" not in json.dumps(listed)
    assert "script." not in json.dumps(listed)
    assert {item["id"] for item in await _cameras(other)} == {
        "demo_everywhere",
        "demo_yard",
    }
    assert (await other.cmd("chatassistant/cameras", station_id=guest.station_id))[
        "error"
    ]["code"] == "not_owner"
    denied = await guest.cmd(
        "chatassistant/camera_unlock",
        station_id=guest.station_id,
        profile_id=RESTRICTED,
    )
    assert denied["error"]["code"] == "unauthorized"
    prepare = await guest.cmd(
        "chatassistant/camera_prepare",
        station_id=guest.station_id,
        profile_id=RESTRICTED,
    )
    assert prepare["error"]["code"] == "unauthorized"


async def test_camera_prepare_is_limited_and_does_not_ring(
    hass: HomeAssistant,
    hass_ws_client: Any,
) -> None:
    """Prepare once per profile across stations, with no ring, push or replay."""
    await _setup(
        hass,
        **{
            CONF_DOORBELL_PROFILES: [
                _profile(RESTRICTED, presentation={"target_stations": ["st_demo_a"]}),
                _profile("demo_other"),
            ],
        },
    )
    a = await _card(hass_ws_client, "st_demo_a", "Station A")
    b = await _card(hass_ws_client, "st_demo_b", "Station B")
    calls: list[str] = []
    events: list[str] = []

    async def prepare(call: ServiceCall) -> None:
        calls.append(call.data["entity_id"])

    hass.services.async_register("script", "turn_on", prepare)
    hass.bus.async_listen(
        EVENT_DOORBELL, lambda event: events.append(event.data["action"])
    )

    async def wake(card: Card, profile_id: str) -> dict[str, Any]:
        return await card.cmd(
            "chatassistant/camera_prepare",
            station_id=card.station_id,
            profile_id=profile_id,
        )

    with patch("custom_components.chatassistant.doorbell.time") as clock:
        clock.monotonic.return_value = 100
        assert (await wake(a, RESTRICTED))["result"]["prepared"]
        assert not (await wake(a, RESTRICTED))["result"]["prepared"]
        assert (await wake(b, RESTRICTED))["error"]["code"] == "not_found"
        assert (await wake(b, "demo_other"))["result"]["prepared"]
        assert not (await wake(a, "demo_other"))["result"]["prepared"]
        clock.monotonic.return_value = 130
        assert (await wake(a, RESTRICTED))["result"]["prepared"]
    await hass.async_block_till_done()
    await a.drain()
    await b.drain()
    assert calls == ["script.demo_wake"] * 3
    assert events == []
    assert a.of("doorbell_incoming") == b.of("doorbell_incoming") == []


async def test_ring_and_camera_view_share_one_preparation(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """Opening a ringing camera does not duplicate its pending wake-up."""
    await _setup(hass, **{CONF_DOORBELL_PROFILES: [_profile(RESTRICTED)]})
    card = await _card(hass_ws_client, "st_demo_ring", "Teststation")
    manager = hass.data[DOMAIN]["session_manager"].doorbells
    started = asyncio.Event()
    release = asyncio.Event()

    async def prepare(call: ServiceCall) -> None:
        started.set()
        await release.wait()

    hass.services.async_register("script", "turn_on", prepare)
    with patch("custom_components.chatassistant.doorbell.time") as clock:
        clock.time.return_value = 1_767_000_000
        clock.monotonic.return_value = 100
        try:
            await manager.async_test_ring(RESTRICTED, push=False)
            await asyncio.wait_for(started.wait(), timeout=5)
            clock.monotonic.return_value = 131
            response = await asyncio.wait_for(
                card.cmd(
                    "chatassistant/camera_prepare",
                    station_id=card.station_id,
                    profile_id=RESTRICTED,
                ),
                timeout=5,
            )
            assert response["result"] == {"prepared": False}
        finally:
            release.set()
        await hass.async_block_till_done()


async def test_camera_history_is_filtered_and_bounded(
    hass: HomeAssistant,
    hass_ws_client: Any,
    tmp_path: Path,
) -> None:
    """Expose the latest ten persisted actions for one allowed doorbell."""
    async_initialize_recorder(hass)
    # Commit each event as it is processed. async_wait_recording_done can
    # request a commit before the recorder has processed the first event.
    assert await async_setup_component(
        hass,
        "recorder",
        {
            "recorder": {
                "db_url": f"sqlite:///{tmp_path / 'history.db'}",
                "commit_interval": 0,
            }
        },
    )
    await _setup(hass, **{CONF_DOORBELL_PROFILES: [_profile(RESTRICTED)]})
    card = await _card(hass_ws_client, "st_demo_history", "Teststation")
    # Equal timestamps exercise the event ID tie-breaker.
    fired_at = 1_767_000_000.0
    for stations in range(12):
        hass.bus.async_fire(
            EVENT_DOORBELL,
            {"profile_id": RESTRICTED, "action": "ring", "stations": stations},
            time_fired=fired_at,
        )
    for profile_id, action, extra in [
        ("other", "ring", {}),
        (RESTRICTED, "unlock", {}),
        (RESTRICTED, "test_ring", {"stations": 3}),
        (
            RESTRICTED,
            "push",
            {
                "result": "failed",
                "error": "private",
                "target": "private",
                "ring_id": "demo",
            },
        ),
    ]:
        hass.bus.async_fire(
            EVENT_DOORBELL,
            {"profile_id": profile_id, "action": action, **extra},
            time_fired=fired_at,
        )
    await async_wait_recording_done(hass)
    response = await card.cmd(
        "chatassistant/camera_history",
        station_id=card.station_id,
        profile_id=RESTRICTED,
    )
    assert response["success"], response
    events = response["result"]["events"]
    assert len(events) == 10
    assert [event["action"] for event in events] == ["push", "test_ring", *["ring"] * 8]
    assert [event["stations"] for event in events[1:]] == [3, *range(11, 3, -1)]
    assert events[0]["ring_id"] == "demo"
    assert events[0]["result"] == "failed"
    assert all(event["timestamp"] == fired_at for event in events)
    assert "private" not in json.dumps(events)


async def test_live_speech_without_ring(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """Only the configured door speaker receives audio, never the reverse."""
    entry = await _setup(
        hass,
        door_ai=True,
        door_pipeline="local",
        **{CONF_DOORBELL_PROFILES: [_profile(RESTRICTED)]},
    )
    doors = entry.runtime_data.session_manager.doorbells
    caller = await _card(hass_ws_client, "st_caller", "Caller")
    speaker = await _card(hass_ws_client, "st_speaker", "Speaker")
    other = await _card(hass_ws_client, "st_other", "Other")
    event_id = ""

    async def act(card: Card, action: str, **data: str) -> bool:
        reply = await card.cmd(
            "chatassistant/door_visit",
            station_id=card.station_id,
            event_id=event_id,
            action=action,
            **data,
        )
        return bool(reply["success"])

    assert not (await _cameras(caller))[0].get("can_talk")
    assert not await act(caller, "live", profile_id=RESTRICTED)
    await doors.settings.async_save(
        {"enabled": True, "auto_station": speaker.station_id}
    )
    assert (await _cameras(caller))[0]["can_talk"]
    assert not (await _cameras(speaker))[0].get("can_talk")
    assert not await act(caller, "live", profile_id="unknown")
    assert await act(caller, "live", profile_id=RESTRICTED)
    assert not await act(other, "live", profile_id=RESTRICTED)
    await speaker.drain()
    event_id = speaker.of("door_speaker")[0]["event_id"]
    assert not speaker.of("doorbell_incoming")
    assert not await act(other, "watch")
    assert await act(speaker, "watch")
    await caller.drain()
    assert caller.events[-1]["event_id"] == event_id
    assert caller.events[-1]["speaking"]
    pcm = base64.b64encode(bytes(4096)).decode()
    assert not await act(caller, "switch")
    assert not await act(speaker, "relay", pcm=pcm)
    assert await act(caller, "relay", pcm=pcm)
    await speaker.drain()
    assert speaker.events[-1] == {"pcm": pcm}
    assert await act(caller, "stop")
    assert doors.visit is None
