from __future__ import annotations

import asyncio
import base64
from contextlib import asynccontextmanager
import json
from pathlib import Path
import shutil
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockUser
from pytest_homeassistant_custom_component.components.recorder.common import (
    async_wait_recording_done,
)
from test_live_doorbell import _setup
from test_live_transcripts import Card, _card

from custom_components.chatassistant import door_audio
from custom_components.chatassistant.const import (
    CONF_CAMERAS,
    CONF_DOORBELL_PROFILES,
    DOMAIN,
)
from custom_components.chatassistant.doorbell import EVENT_DOORBELL, DoorVisit
from homeassistant.core import HomeAssistant, ServiceCall, callback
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

    await edit_camera(
        name="Hofkamera",
        stream="demo_yard",
        talk_entity=DOORBELL,
        talk_pipeline="quiet",
    )
    assert entry.options[CONF_CAMERAS][0]["talk_entity"] == DOORBELL
    assert entry.options[CONF_CAMERAS][0]["talk_pipeline"] == "quiet"
    assert entry.options[CONF_CAMERAS][0]["id"] == camera_id
    assert {item["id"]: item["name"] for item in await _cameras(card)}[camera_id] == (
        "Hofkamera"
    )
    await edit_camera()
    assert not {"talk_entity", "talk_pipeline"} & set(entry.options[CONF_CAMERAS][0])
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
                    ring_message={"link": True},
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
        EVENT_DOORBELL, callback(lambda event: events.append(event.data["action"]))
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
    """Keep the latest ten rings and their outcomes for one allowed doorbell."""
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
    from custom_components.chatassistant.snapshots import save_door_snapshot

    ring = "a" * 32
    url = await hass.async_add_executor_job(save_door_snapshot, hass, ring, b"photo")
    for stations in range(12):
        hass.bus.async_fire(
            EVENT_DOORBELL,
            {
                "profile_id": RESTRICTED,
                "action": "ring",
                "stations": stations,
                "ring_id": ring if stations == 11 else "",
            },
            time_fired=fired_at,
        )
    for profile_id, action, extra in [
        ("other", "ring", {}),
        (RESTRICTED, "unlock", {}),
        *[(RESTRICTED, "push", {"ring_id": ring, "result": "sent"})] * 9,
        (RESTRICTED, "messenger", {"ring_id": ring, "results": ["sent", "private"]}),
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
    from custom_components.chatassistant.ws.calls import _camera_history

    assert await hass.async_add_executor_job(_camera_history, hass, "empty") == []
    public = await hass.async_add_executor_job(_camera_history, hass, RESTRICTED, False)
    assert all("snapshot" not in event for event in public)
    assert events[12]["snapshot"] == url
    assert events[2]["results"] == ["sent", "failed"]
    assert len(events) == 21
    assert [event["action"] for event in events] == [
        "push",
        "test_ring",
        "messenger",
        *["push"] * 9,
        *["ring"] * 9,
    ]
    assert [event["stations"] for event in events if "stations" in event] == [
        3,
        *range(11, 2, -1),
    ]
    assert events[0]["ring_id"] == "demo"
    assert events[0]["result"] == "failed"
    assert all(event["timestamp"] == fired_at for event in events)
    assert "private" not in json.dumps(events)


async def test_camera_history_rechecks_access_after_read(
    hass: HomeAssistant, hass_ws_client: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A pending Recorder response must not outlive profile access."""
    from homeassistant.helpers.recorder import DATA_INSTANCE

    entry = await _setup(hass, **{CONF_DOORBELL_PROFILES: [_profile(RESTRICTED)]})
    card = await _card(hass_ws_client, "st_demo_history", "Teststation")
    ready = hass.loop.create_future()
    ready.set_result(True)

    async def read(*args: object) -> list[dict[str, str]]:
        entry.runtime_data.session_manager.doorbells.profiles.clear()
        return [{"snapshot_reason": "pending"}]

    recorder = SimpleNamespace(async_db_ready=ready, async_add_executor_job=read)
    monkeypatch.setitem(hass.data, DATA_INSTANCE, recorder)
    response = await card.cmd(
        "chatassistant/camera_history",
        station_id=card.station_id,
        profile_id=RESTRICTED,
    )
    assert not response["success"]
    assert "result" not in response


async def test_camera_history_snapshot_reasons_admin_only(
    hass: HomeAssistant, tmp_path: Path
) -> None:
    """Missing ring snapshots expose a concise reason only to administrators."""
    async_initialize_recorder(hass)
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
    from custom_components.chatassistant.ws.calls import _camera_history

    now = 1_767_000_000.0
    for idx, (action, ring_id, extra) in enumerate(
        [
            ("test_ring", "t" * 32, {}),
            ("ring", "d" * 32, {"ring_picture": False}),
            ("ring", "l" * 32, {}),
            ("ring", "o" * 32, {"ring_picture": True}),
            ("snapshot", "o" * 32, {"status": "timeout"}),
            ("ring", "r" * 32, {"ring_picture": True}),
            ("snapshot", "r" * 32, {"status": "saved"}),
            ("ring", "f" * 32, {"ring_picture": True}),
            ("snapshot", "f" * 32, {"status": "save_failed"}),
        ]
    ):
        hass.bus.async_fire(
            EVENT_DOORBELL,
            {"profile_id": RESTRICTED, "action": action, "ring_id": ring_id, **extra},
            time_fired=now + idx,
        )
    await async_wait_recording_done(hass)

    admin_rows = await hass.async_add_executor_job(_camera_history, hass, RESTRICTED, True)
    reasons = {row["ring_id"]: row.get("snapshot_reason") for row in admin_rows}
    assert reasons == {
        "t" * 32: "test_ring",
        "d" * 32: "disabled",
        "l" * 32: "unavailable",
        "o" * 32: "timeout",
        "r" * 32: "removed",
        "f" * 32: "save_failed",
    }
    assert all(row["action"] != "snapshot" for row in admin_rows)

    from custom_components.chatassistant.logbook import async_describe_events
    from homeassistant.core import Event

    described = {}
    async_describe_events(hass, lambda _d, event_name, fn: described.__setitem__(event_name, fn))
    entry = described[EVENT_DOORBELL](
        Event(
            EVENT_DOORBELL,
            {"action": "snapshot", "profile_name": "Door", "status": "no_camera"},
        )
    )
    assert "no_camera" not in entry["message"] and "camera" not in entry["message"].lower()

    public_rows = await hass.async_add_executor_job(
        _camera_history, hass, RESTRICTED, False
    )
    assert all(
        "snapshot" not in row and "snapshot_reason" not in row for row in public_rows
    )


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


async def test_eufy_talkback(
    hass: HomeAssistant, hass_ws_client: Any, hass_read_only_access_token: str
) -> None:
    """Direct admin audio works without a station and replaces the dialog."""
    profile = _profile(
        RESTRICTED,
        adapter="eufy",
        assistant={
            "mode": "autonomous",
            "serial": "demo-device",
            "url": "ws://example.test",
            "pipeline": "demo",
            "replies": {"de": ["Einen Moment bitte"]},
        },
    )
    entry = await _setup(hass, door_ai=False, **{CONF_DOORBELL_PROFILES: [profile]})
    doors = entry.runtime_data.session_manager.doorbells
    admin = await _card(hass_ws_client, "st_demo_admin", "Test")
    guest = Card(
        await hass_ws_client(access_token=hass_read_only_access_token), "st_guest"
    )
    assert (
        await guest.cmd(
            "chatassistant/register", station_id=guest.station_id, name="Gast"
        )
    )["success"]

    async def prepare(card: Card, **data: Any) -> bool:
        result = await card.cmd(
            "chatassistant/camera_prepare",
            station_id=card.station_id,
            profile_id=RESTRICTED,
            **data,
        )
        return bool(result["success"])

    guest_camera = (await _cameras(guest))[0]
    assert not guest_camera.get("can_talk")
    assert "quick" not in guest_camera
    with patch(
        "custom_components.chatassistant.door_dialog.get_pipeline", side_effect=KeyError
    ):
        camera = (await _cameras(admin))[0]
        assert camera["can_talk"] and not camera["quick"]
        assert not await prepare(admin, talkback="quick", index=0)
    assert not await prepare(guest, talkback="live")
    assert not await prepare(guest, talkback="quick", index=0)
    pipeline = SimpleNamespace(
        language="de", tts_language="de-DE", tts_engine="demo", tts_voice="test"
    )
    speaker = AsyncMock()
    speaker.async_get_tts_audio.return_value = ("wav", b"speech")
    audio = AsyncMock()
    ready = asyncio.Event()
    packets = asyncio.Queue()

    async def live(queue: Any, started: Any) -> None:
        started()
        ready.set()
        while True:
            packets.put_nowait(await queue.get())

    audio.live.side_effect = live

    @asynccontextmanager
    async def opened(*args: Any) -> Any:
        yield audio

    releasing = asyncio.Event()
    released = asyncio.Event()

    async def dialog() -> None:
        try:
            await asyncio.Event().wait()
        finally:
            releasing.set()
            await released.wait()

    root = "custom_components.chatassistant."
    with (
        patch(root + "door_dialog.get_pipeline", return_value=pipeline) as resolve,
        patch(root + "door_dialog.get_speaker", return_value=speaker),
        patch(root + "door_audio.open_audio", opened),
    ):
        camera = (await _cameras(admin))[0]
        assert camera["can_talk"] and camera["talkback"]
        assert "demo-device" not in json.dumps(camera)
        assert camera["quick"][0] == "Einen Moment bitte"
        assert not await prepare(admin, talkback="quick", index=11)
        old = doors.visit = DoorVisit(doors, doors.profiles[0], "ring")
        old.phase = "autonomous"
        old.task = hass.async_create_background_task(dialog(), "dialog")
        assert await prepare(admin, talkback="quick", index=0)
        await asyncio.wait_for(releasing.wait(), 2)
        speaker.async_get_tts_audio.assert_not_awaited()
        audio.play.assert_not_awaited()
        released.set()
        await asyncio.gather(*doors.dialog_tasks)
        assert old.task.cancelled()
        assert doors.visit is None
        resolve.assert_called_with(hass, "demo")
        speaker.async_get_tts_audio.assert_awaited_once_with(
            "Einen Moment bitte", "de-DE", {"voice": "test"}
        )
        assert audio.play.await_args.args[0] == b"speech"
        assert await prepare(admin, talkback="live")
        subscription = admin.next_id
        await asyncio.wait_for(ready.wait(), 2)
        assert not await prepare(admin, talkback="live")
        await admin.drain()
        event = admin.events[-1]
        assert event["speaking"]
        for packet in (b"bad", bytes(4096)):
            result = await admin.cmd(
                "chatassistant/door_visit",
                station_id=admin.station_id,
                event_id=event["event_id"],
                action="relay",
                pcm=base64.b64encode(packet).decode(),
            )
            assert result["success"] == (len(packet) == 4096)
        assert await asyncio.wait_for(packets.get(), 2) == bytes(4096)
        assert (await admin.cmd("unsubscribe_events", subscription=subscription))[
            "success"
        ]
        assert doors.visit is None
        speaker.async_get_tts_audio.return_value = ("wav", b"")
        assert await prepare(admin, talkback="quick", index=0)
        await asyncio.gather(*doors.dialog_tasks)
        await admin.drain()
        assert admin.events[-1]["phase"] == "failed"
        assert doors.visit is None
        assert audio.play.await_count == 1

        speaker.async_get_tts_audio.reset_mock()
        for field in ("tts_engine", "tts_language"):
            # The pipeline can change between reply selection and playback.
            changed = SimpleNamespace(**{**vars(pipeline), field: None})
            resolve.side_effect = [pipeline, changed]
            assert await prepare(admin, talkback="quick", index=0)
            await asyncio.gather(*doors.dialog_tasks)
            await admin.drain()
            assert admin.events[-1]["phase"] == "failed"
            assert doors.visit is None
        speaker.async_get_tts_audio.assert_not_awaited()
        assert audio.live.await_count == 1


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="requires FFmpeg")
async def test_live_eufy_encoder(hass: HomeAssistant) -> None:
    """One talkback session sends AAC before microphone capture finishes."""
    device = door_audio.Eufy(hass, SimpleNamespace(closed=False), "demo")
    packets: asyncio.Queue[bytes] = asyncio.Queue()
    frames: asyncio.Queue[bytes] = asyncio.Queue()
    started = asyncio.Event()

    async def request(command: str, *args: Any, **kwargs: Any) -> dict[str, Any]:
        if command == "device.talkback_audio_data":
            frames.put_nowait(bytes(kwargs["buffer"]))
        return {}

    with patch.object(device, "request", side_effect=request) as send:
        task = hass.async_create_background_task(
            device.live(packets, started.set), "live encoder"
        )
        try:
            async with asyncio.timeout(5):
                await started.wait()
                for _ in range(5):
                    packets.put_nowait(bytes(4096))
                for _ in range(4):
                    frame = await frames.get()
                    assert frame[:2] == b"\xff\xf1"
                    assert len(frame) == (int.from_bytes(frame[3:6]) >> 5) & 8191
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        assert task.cancelled()
        commands = [call.args[0] for call in send.await_args_list]
        assert commands.count("device.start_talkback") == 1
        assert commands[-1] == "device.stop_talkback"


async def test_ring_link_requires_login_and_respects_expiry(
    hass: HomeAssistant, hass_client_no_auth: Any, hass_ws_client: Any
) -> None:
    profile = _profile(
        RESTRICTED, trigger={"kind": "card"}, ring_message={"link": True}
    )
    entry = await _setup(hass, **{CONF_DOORBELL_PROFILES: [profile]})
    client = await hass_client_no_auth()
    async with client.ws_connect(
        "/api/websocket?ca_tab=cam%3Ademo_entry&ca_ring=a"
    ) as ws:
        assert (await ws.receive_json())["type"] == "auth_required"
    response = await client.get(
        "/api/chatassistant/snapshot/door_demo.jpg?ca_tab=cam%3Ademo_entry&ca_ring=a"
    )
    assert response.status == 401

    outside = await _card(hass_ws_client, "outside", "Outside")
    assert (
        await outside.cmd(
            "chatassistant/camera_ring", station_id="outside", profile_id=RESTRICTED
        )
    )["success"]
    doors = entry.runtime_data.session_manager.doorbells
    doors._last_rings[RESTRICTED]["ring_changed_at"] -= 600
    inside = await _card(hass_ws_client, "inside", "Inside")
    assert (await _cameras(inside))[0]["id"] == RESTRICTED
    denied = await inside.cmd(
        "chatassistant/camera_unlock", station_id="inside", profile_id=RESTRICTED
    )
    assert denied["error"]["code"] == "not_ringing"
    await outside.ws.close()
    await inside.ws.close()
