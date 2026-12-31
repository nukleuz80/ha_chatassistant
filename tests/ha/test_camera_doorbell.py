from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest
from test_config_flow_coverage import _add_entry, _open_step
from test_doorbell_setup import (
    ASSISTANT,
    BUTTON,
    CAMERA,
    CARD_ONLY,
    LOCK,
    _calls,
    _profile,
    _rings,
    _unlock,
)
from test_live_camera_tabs import _cameras
from test_live_doorbell import _setup
from test_live_transcripts import _card

from custom_components.chatassistant import camera_talk, config_flow
from custom_components.chatassistant.doorbell import DoorbellManager, DoorbellProfile
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import Context, CoreState, HomeAssistant, ServiceCall
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError

SWITCH = "switch.demo_opener"
RING = "input_boolean.demo_bell"


async def camera_form(hass, entry, edit=False):
    page = await _open_step(hass, entry.entry_id, "cameras")
    submit = hass.config_entries.options.async_configure
    fid = page["flow_id"]
    if edit:
        await submit(fid, {"next_step_id": "camera_choose"})
        return await submit(fid, {"camera_id": entry.options["cameras"][0]["id"]})
    return await submit(fid, {"next_step_id": "camera_add"})


async def test_camera_doorbell_lifecycle(hass: HomeAssistant) -> None:
    """Only an owned profile is deleted, even after disabling and relinking."""
    entry = _add_entry(hass)
    submit = hass.config_entries.options.async_configure
    page = await camera_form(hass, entry)
    fid = page["flow_id"]
    assert page["data_schema"]({"camera_entity": CAMERA})["use_doorbell"] is False
    page = await submit(fid, {"camera_entity": CAMERA, "use_doorbell": True})
    assert page["step_id"] == "camera_doorbell"
    assert "trigger_kind" not in page["data_schema"].schema
    assert (await submit(fid, {}))["errors"]["trigger_entity"] == "doorbell_incomplete"
    assert not entry.options
    saved = await submit(fid, {"trigger_entity": RING, "unlock_script": SWITCH})
    assert saved["type"] is FlowResultType.CREATE_ENTRY
    (camera,) = entry.options["cameras"]
    (raw,) = entry.options["doorbell_profiles"]
    assert camera["doorbell_id"] == raw["id"]
    assert camera["doorbell_created"]
    assert not {"actions", "trigger", "push", "presentation", "enabled"} & camera.keys()
    assert raw["trigger"]["kind"] == "input_boolean"
    assert raw["actions"]["pulse_s"] == 3
    page = await camera_form(hass, entry, True)
    assert page["data_schema"]({})["use_doorbell"]
    assert (await submit(page["flow_id"], {"camera_entity": "camera.other"}))["errors"]
    await submit(page["flow_id"], {"use_doorbell": False})
    assert entry.options["doorbell_profiles"] == [{**raw, "enabled": False}]
    page = await camera_form(hass, entry, True)
    fid = page["flow_id"]
    page = await submit(fid, {"use_doorbell": True})
    assert "link_profile" not in page["data_schema"].schema
    await submit(
        fid, {"trigger_entity": BUTTON, "unlock_script": LOCK, "lock_open": True}
    )
    (updated,) = entry.options["doorbell_profiles"]
    assert updated["id"] == raw["id"] and updated["enabled"]
    assert updated["actions"] == {
        "unlock_lock": LOCK,
        "lock_action": "open",
        "unlock_script": "",
    }
    page = await camera_form(hass, entry)
    assert (
        await submit(page["flow_id"], {"camera_entity": CAMERA, "use_doorbell": True})
    )["errors"]
    page = await camera_form(hass, entry, True)
    await submit(page["flow_id"], {"delete": True})
    assert entry.options["cameras"] == entry.options["doorbell_profiles"] == []


async def test_link_existing(hass: HomeAssistant) -> None:
    """Read the real profile on each edit and keep its advanced fields."""
    raw = _profile(
        trigger={"entity_id": "event.demo", "kind": "event", "event_type": "ding"},
        assistant={"mode": "off", "pipeline": "demo"},
        ring_message={"cooldown": 300},
        actions={"prepare_script": "script.wake", "unlock_script": "script.demo"},
        presentation={"timeout_s": 60, "target_stations": ["away"]},
        push={"targets": ["mobile_app_demo"], "unlock": True},
    )
    entry = _add_entry(hass, doorbell_profiles=[raw])
    submit = hass.config_entries.options.async_configure
    fid = (await camera_form(hass, entry))["flow_id"]
    page = await submit(fid, {"camera_entity": CAMERA, "use_doorbell": True})
    assert page["data_schema"]({})["link_profile"] == "door"
    assert (
        await submit(
            fid, {"trigger_entity": "event.demo", "unlock_script": "script.wake"}
        )
    )["errors"]
    await submit(fid, {"trigger_entity": "event.demo", "unlock_script": "script.demo"})
    assert entry.options["doorbell_profiles"] == [raw]
    assert "doorbell_created" not in entry.options["cameras"][0]
    fid = (await _open_step(hass, entry.entry_id, "doorbell"))["flow_id"]
    editor = await submit(fid, {"profile_action": "door"})
    advanced = editor["data_schema"]({})["advanced"]
    assert advanced["unlock_script"] == "script.demo"
    advanced.update(unlock_script=SWITCH, pulse_s=8)
    saved = await submit(fid, {"advanced": advanced})
    assert saved["type"] is FlowResultType.CREATE_ENTRY
    fid = (await camera_form(hass, entry, True))["flow_id"]
    page = await submit(fid, {})
    assert page["data_schema"]({})["pulse_s"] == 8
    suggestions = {
        str(k): k.description["suggested_value"]
        for k in page["data_schema"].schema
        if k.description
    }
    assert suggestions["unlock_script"] == SWITCH
    await submit(fid, {"trigger_entity": "event.demo", "unlock_script": SWITCH})
    before = entry.options["doorbell_profiles"]
    assert before[0]["actions"]["pulse_s"] == 8
    assert before[0]["trigger"]["event_type"] == "ding"
    fid = (await camera_form(hass, entry, True))["flow_id"]
    await submit(fid, {"delete": True})
    assert entry.options["doorbell_profiles"] == before


async def test_link_selection_and_admin(hass: HomeAssistant) -> None:
    other = _profile(id="other", trigger=CARD_ONLY)
    entry = _add_entry(hass, doorbell_profiles=[_profile(), other])
    submit = hass.config_entries.options.async_configure
    values = {"camera_entity": CAMERA, "use_doorbell": True}
    fid = (await camera_form(hass, entry))["flow_id"]
    with patch.object(config_flow, "is_admin_request", return_value=False):
        assert (await submit(fid, values))["type"] is FlowResultType.ABORT
    fid = (await camera_form(hass, entry))["flow_id"]
    await submit(fid, values)
    page = await submit(fid, {"link_profile": "other", "trigger_entity": BUTTON})
    assert page["data_schema"]({})["link_profile"] == "other"
    with patch.object(config_flow, "is_admin_request", return_value=False):
        assert (await submit(fid, {}))["type"] is FlowResultType.ABORT
    assert "cameras" not in entry.options
    fid = (await camera_form(hass, entry))["flow_id"]
    await submit(fid, values)
    await submit(fid, {"link_profile": "other"})
    await submit(fid, {})
    assert entry.options["cameras"][0]["doorbell_id"] == "other"
    assert entry.options["doorbell_profiles"][1]["trigger"] == CARD_ONLY
    fid = (await _open_step(hass, entry.entry_id, "doorbell"))["flow_id"]
    await submit(fid, {"profile_action": "other"})
    await submit(fid, {"advanced": {"delete": True}})
    assert "doorbell_id" not in entry.options["cameras"][0]


@pytest.mark.parametrize("kind", ["input_boolean", "switch"])
async def test_switch_ring_edges(hass: HomeAssistant, kind: str) -> None:
    entity = f"{kind}.demo"
    trigger = {"entity_id": entity, "kind": kind}
    manager = DoorbellManager(hass, lambda *_: 0)
    rings = _rings(hass)
    options = {"doorbell_profiles": [_profile(trigger=trigger)]}
    manager.configure(options)

    async def change(value, **attrs):
        hass.states.async_set(entity, value, attrs)
        await hass.async_block_till_done()

    try:
        await change("on")
        manager.configure(options)
        await change("on", renamed=True)
        for inactive in ("unavailable", "unknown"):
            await change(inactive)
            await change("on")
        await change("off", restored=True)
        await change("on")
        await change("off")
        await change("on", restored=True)
        await change("on")
        hass.set_state(CoreState.starting)
        await change("off")
        await change("on")
        hass.set_state(CoreState.running)
        assert not rings
        await change("off")
        await change("on")
        await change("on", renamed=True)
        assert len(rings) == 1
    finally:
        hass.set_state(CoreState.running)
        await manager.unload()


@pytest.mark.parametrize("kind", ["button", "input_button"])
async def test_first_press_after_unknown(hass: HomeAssistant, kind: str) -> None:
    entity = f"{kind}.demo"
    trigger = {"entity_id": entity, "kind": kind}
    rings = _rings(hass)
    await _setup(hass, doorbell_profiles=[_profile(trigger=trigger)])
    hass.states.async_set(entity, "unknown")
    hass.states.async_set(entity, "2026-01-01T10:00:00+00:00")
    await hass.async_block_till_done()
    assert len(rings) == 1


@pytest.mark.parametrize("assistant", [{}, ASSISTANT], ids=["card", "autonomous"])
async def test_binary_sensor_recovery(
    hass: HomeAssistant, assistant: dict[str, str]
) -> None:
    """Only autonomous mode needs a known previous binary sensor state."""
    entity = "binary_sensor.demo"
    trigger = {"entity_id": entity, "kind": "binary_sensor", "state": "off"}
    rings = _rings(hass)
    profile = _profile(trigger=trigger, assistant=assistant)
    await _setup(hass, doorbell_profiles=[profile])
    with patch("custom_components.chatassistant.doorbell.Dialog.run"):
        for state in ("off", "unknown", "off", "unavailable", "off"):
            hass.states.async_set(entity, state)
            await hass.async_block_till_done()
        assert len(rings) == (0 if assistant else 3)
        hass.states.async_set(entity, "on")
        hass.states.async_set(entity, "off")
        await hass.async_block_till_done()
        assert len(rings) == (1 if assistant else 4)


@pytest.mark.parametrize(
    "domain,service",
    [
        ("button", "press"),
        ("input_button", "press"),
        ("script", "turn_on"),
        ("lock", "unlock"),
    ],
)
async def test_manual_opener(
    hass, hass_ws_client, hass_read_only_access_token, domain, service
):
    entity = f"{domain}.demo"
    key = {"lock": "unlock_lock", "script": "unlock_script"}.get(
        domain, "unlock_device"
    )
    actions = {key: entity}
    if domain == "script":
        actions["prepare_script"] = entity
    raw = _profile(
        actions=actions, push={"targets": ["mobile_app_demo"], "unlock": True}
    )
    calls = _calls(hass, domain, service)
    pushes = _calls(hass, "notify", "mobile_app_demo")
    await _setup(hass, doorbell_profiles=[raw])
    card = await _card(hass_ws_client, "inside", "Inside")
    guest = await _card(
        hass_ws_client, "guest", "Guest", access_token=hass_read_only_access_token
    )
    assert (await _unlock(guest))["error"]["code"] == "unauthorized"
    hass.states.async_set(BUTTON, "old")
    hass.states.async_set(BUTTON, "new")
    await hass.async_block_till_done()
    assert not calls
    assert ("UNLOCK" in str(pushes[0].data)) == (domain == "script")
    await card.drain()
    if key == "unlock_device":
        assert card.of("doorbell_incoming")[0]["unlock_device"] is True
        assert (await _cameras(card))[0]["unlock_device"] is True
    assert (await _unlock(card))["success"]
    assert len(calls) == 1 and calls[0].context.user_id
    assert calls[0].data["entity_id"] == entity


def test_pulse_bounds() -> None:
    for value, expected in ((None, 3), ("bad", 3), (0, 1), (12, 10)):
        model = DoorbellProfile.from_dict(
            _profile(actions={"unlock_device": SWITCH, "pulse_s": value})
        )
        assert model.pulse_s == expected
        assert DoorbellProfile.from_dict(model.as_dict()) == model
    assert not DoorbellProfile.from_dict(
        _profile(actions={"unlock_script": SWITCH})
    ).opener


@pytest.mark.parametrize(
    "end",
    [
        "timeout",
        "disconnect",
        "reload",
        "unload",
        "failed_on",
        "failed_off",
        "retry",
    ],
)
async def test_switch_pulse(hass, hass_ws_client, end, caplog):
    """Use real WebSocket connections and simulated HA services."""
    calls = []
    started, finished = asyncio.Event(), asyncio.Event()

    async def record(call: ServiceCall):
        assert call.data["entity_id"] == SWITCH and call.context.user_id
        calls.append(call.service)
        if call.service == "turn_on":
            started.set()
            if end == "failed_on":
                raise RuntimeError("private failure")
        elif end == "failed_off" or (end == "retry" and len(calls) == 2):
            raise HomeAssistantError("private failure")
        else:
            finished.set()

    seconds = 1 if end in ("timeout", "failed_on", "failed_off", "retry") else 10
    raw = _profile(actions={"unlock_device": SWITCH, "pulse_s": seconds})
    entry = await _setup(hass, doorbell_profiles=[raw])
    for service in ("turn_on", "turn_off"):
        hass.services.async_register("switch", service, record)
    doors = entry.runtime_data.session_manager.doorbells
    card = await _card(hass_ws_client, "inside", "Inside")
    second = await _card(hass_ws_client, "second", "Second")
    await card.ws.send_json(
        {
            "id": 100,
            "type": "chatassistant/camera_unlock",
            "station_id": "inside",
            "profile_id": "door",
        }
    )
    await asyncio.wait_for(started.wait(), 3)
    if end == "timeout":
        pulse = doors._pulses[SWITCH]
        deadline = pulse._timer.when()
        assert (await _unlock(second))["success"]
        assert calls == ["turn_on"] and pulse._timer.when() == deadline
    elif end == "disconnect":
        await card.ws.close()
    elif end == "reload":
        assert await hass.config_entries.async_reload(entry.entry_id)
    elif end == "unload":
        assert await hass.config_entries.async_unload(entry.entry_id)
    if end != "failed_off":
        await asyncio.wait_for(finished.wait(), 3)
    if end not in ("disconnect", "unload", "reload"):
        async with asyncio.timeout(4):
            while (reply := await card.ws.receive_json()).get("id") != 100:
                pass
        assert reply["success"] == (end not in ("failed_on", "failed_off"))
        assert "private failure" not in str(reply)
        if end == "failed_off":
            assert "failed to turn off" in caplog.text
            assert (
                "chatassistant_opener_off_failed"
                in hass.data["persistent_notification"]
            )
            assert reply["error"]["translation_key"] == "opener_off_failed"
    assert calls == ["turn_on"] + ["turn_off"] * {"failed_off": 3, "retry": 2}.get(
        end, 1
    )
    await hass.async_block_till_done()
    assert not doors._pulses


async def test_switch_safety(hass, hass_ws_client, hass_read_only_access_token):
    raw = _profile(trigger=CARD_ONLY, actions={"unlock_device": SWITCH})
    entry = await _setup(hass, doorbell_profiles=[raw])
    card = await _card(hass_ws_client, "outside", "Outside")
    guest = await _card(
        hass_ws_client, "guest", "Guest", access_token=hass_read_only_access_token
    )
    assert (await _unlock(guest))["error"]["code"] == "unauthorized"
    assert (await _unlock(card))["error"]["code"] == "not_ringing"
    doors = entry.runtime_data.session_manager.doorbells
    doors.async_card_ring(doors.profiles[0], "outside")
    assert (await _unlock(card))["error"]["code"] == "not_ringing"
    await doors.unload()
    with pytest.raises(HomeAssistantError):
        await doors.async_pulse(doors.profiles[0], Context(), {})


async def test_single_tab_and_speech(hass, hass_ws_client):
    camera = {
        "id": "yard",
        "camera_entity": CAMERA,
        "doorbell_id": "door",
        "stream": "demo",
        "talk_entity": "camera.demo_speaker",
        "talk_pipeline": "demo_voice",
    }
    raw = _profile(presentation={"target_stations": ["inside"]})
    await _setup(hass, cameras=[camera], doorbell_profiles=[raw])
    card = await _card(hass_ws_client, "inside", "Inside")
    other = await _card(hass_ws_client, "other", "Other")
    speaker = SimpleNamespace(entity_id=camera["talk_entity"], channel=0, entry=Mock())
    speech = AsyncMock(return_value=b"demo")
    with (
        patch.object(camera_talk, "find_speaker", return_value=speaker) as find,
        patch.object(camera_talk, "synthesize", speech),
        patch.object(camera_talk.CameraTalk, "run", new_callable=AsyncMock) as run,
    ):
        (tab,) = await _cameras(card)
        assert tab["kind"] == "doorbell" and tab["id"] == "door"
        assert tab["linked_camera"]
        assert tab["speech_camera_id"] == "yard" and tab["stream"] == "demo"
        assert await _cameras(other) == []
        for client, expected in ((other, False), (card, True)):
            reply = await client.cmd(
                "chatassistant/camera_talk",
                station_id=client.station_id,
                camera_id="yard",
                text="Demo",
            )
            assert reply["success"] == expected
        assert find.call_args.args[1]["talk_entity"] == camera["talk_entity"]
        speech.assert_awaited_once_with(hass, "Demo", "demo_voice")
        run.assert_awaited_once_with(b"demo")


@pytest.mark.parametrize("interrupt", ["stop", "reconfigure", "cancel", "slow_on"])
async def test_interrupt_switch(hass: HomeAssistant, interrupt: str) -> None:
    """A shutdown also interrupts an outstanding turn_on service call."""
    manager = DoorbellManager(hass, lambda *_: 0)
    options = {
        "doorbell_profiles": [
            _profile(actions={"unlock_device": SWITCH, "pulse_s": 10})
        ]
    }
    (profile,) = manager.configure(options)
    started = asyncio.Event()

    async def turn_on(call: ServiceCall) -> None:
        started.set()
        if interrupt == "slow_on":
            await asyncio.Event().wait()

    hass.services.async_register("switch", "turn_on", turn_on)
    off = _calls(hass, "switch", "turn_off")
    subscriptions = {}
    task = hass.async_create_background_task(
        manager.async_pulse(profile, Context(), subscriptions), "Open"
    )
    await asyncio.wait_for(started.wait(), 2)
    if interrupt == "cancel":
        task.cancel()
    elif interrupt == "reconfigure":
        manager.configure(options)
    else:
        hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    async with asyncio.timeout(2):
        if interrupt == "cancel":
            with pytest.raises(asyncio.CancelledError):
                await task
        elif interrupt == "slow_on":
            with pytest.raises(TimeoutError):
                await task
        else:
            await task
        await manager.unload()
    assert len(off) == 1
    assert not subscriptions


async def test_profile_changes_while_editing(hass: HomeAssistant) -> None:
    raw = _profile()
    entry = _add_entry(hass, doorbell_profiles=[raw])
    fid = (await camera_form(hass, entry))["flow_id"]
    submit = hass.config_entries.options.async_configure
    await submit(fid, {"camera_entity": CAMERA, "use_doorbell": True})
    changed = {**raw, "actions": {"unlock_device": SWITCH, "pulse_s": 6}}
    hass.config_entries.async_update_entry(
        entry, options={"doorbell_profiles": [changed]}
    )
    page = await submit(fid, {"trigger_entity": BUTTON})
    assert page["errors"] == {"base": "camera_profile_changed"}
    assert page["data_schema"]({})["pulse_s"] == 6
    assert entry.options["doorbell_profiles"] == [changed]
    hass.config_entries.async_update_entry(entry, options={"doorbell_profiles": []})
    assert (await submit(fid, {"trigger_entity": BUTTON}))["step_id"] == "cameras"
    assert "cameras" not in entry.options


async def test_removed_camera_does_not_reappear(hass: HomeAssistant) -> None:
    """Never recreate a tab or an opener deleted while the form was open."""
    entry = _add_entry(hass, cameras=[{"id": "yard", "camera_entity": CAMERA}])
    fid = (await camera_form(hass, entry, True))["flow_id"]
    submit = hass.config_entries.options.async_configure
    await submit(fid, {"use_doorbell": True})
    hass.config_entries.async_update_entry(entry, options={"cameras": []})
    result = await submit(fid, {"trigger_entity": RING, "unlock_script": SWITCH})
    assert result["step_id"] == "cameras"
    assert entry.options == {"cameras": []}


async def test_preparation_cannot_use_the_opener(hass: HomeAssistant) -> None:
    entry = _add_entry(hass, doorbell_profiles=[_profile()])
    fid = (await _open_step(hass, entry.entry_id, "doorbell"))["flow_id"]
    submit = hass.config_entries.options.async_configure
    await submit(fid, {"profile_action": "door"})
    result = await submit(
        fid,
        {"advanced": {"prepare_script": "script.demo", "unlock_script": "script.demo"}},
    )
    assert result["errors"] == {"unlock_script": "opener_prepare"}


async def test_disconnect_before_start(hass: HomeAssistant) -> None:
    """The socket can close before the queued service call even begins."""
    manager = DoorbellManager(hass, lambda *_: 0)
    (profile,) = manager.configure(
        {"doorbell_profiles": [_profile(actions={"unlock_device": SWITCH})]}
    )
    on = _calls(hass, "switch", "turn_on")
    subscriptions = {}
    task = hass.async_create_task(
        manager.async_pulse(profile, Context(), subscriptions), eager_start=True
    )
    (stop,) = subscriptions.values()
    stop()
    await task
    await manager.unload()
    assert not on and not subscriptions


async def test_event_filter(hass: HomeAssistant) -> None:
    """Other activity at the same camera must not count as a ring."""
    manager = DoorbellManager(hass, lambda *_: 0)
    trigger = {"entity_id": "event.demo", "kind": "event", "event_type": "ring"}
    rings = _rings(hass)
    manager.configure({"doorbell_profiles": [_profile(trigger=trigger)]})
    hass.states.async_set("event.demo", "unknown")
    events = [("ring", 1), ("motion", 1), ("ring", 2)]
    for minute, (kind, expected) in enumerate(events):
        hass.states.async_set(
            "event.demo", f"2026-01-01T10:0{minute}:00+00:00", {"event_type": kind}
        )
        await hass.async_block_till_done()
        assert len(rings) == expected
    await manager.unload()


async def test_multiple_matches_share_one_tab(hass, hass_ws_client):
    """Selecting one profile never deletes another or gives it the selected opener."""
    profiles = [
        _profile(id="first"),
        _profile(id="selected", actions={"unlock_lock": LOCK}),
    ]
    camera = {"id": "yard", "camera_entity": CAMERA, "doorbell_id": "selected"}
    entry = await _setup(hass, cameras=[camera], doorbell_profiles=profiles)
    card = await _card(hass_ws_client, "inside", "Inside")
    (tab,) = await _cameras(card)
    assert tab["id"] == "selected" and tab["unlock_lock"]
    assert entry.options["doorbell_profiles"] == profiles
    fid = (await camera_form(hass, entry, True))["flow_id"]
    await hass.config_entries.options.async_configure(fid, {"use_doorbell": False})
    await hass.async_block_till_done()
    inventory = {item["id"]: item for item in await _cameras(card)}
    assert set(inventory) == {"first", "yard"}
    assert inventory["yard"]["kind"] == "camera"
    assert not inventory["first"]["has_unlock"]


async def test_camera_detects_ring_event(hass: HomeAssistant) -> None:
    """The camera form recognises a ring among motion events."""
    entry = _add_entry(hass)
    hass.states.async_set("event.demo", "old", {"event_types": ["motion", "ring"]})
    submit = hass.config_entries.options.async_configure
    fid = (await camera_form(hass, entry))["flow_id"]
    await submit(fid, {"camera_entity": CAMERA, "use_doorbell": True})
    await submit(fid, {"trigger_entity": "event.demo"})
    (profile,) = entry.options["doorbell_profiles"]
    assert profile["trigger"]["kind"] == "event"
    assert profile["trigger"]["event_type"] == "ring"


async def test_link_conflict(hass: HomeAssistant) -> None:
    """Check both editors before saving a second link to the same camera."""
    entry = _add_entry(hass)
    submit = hass.config_entries.options.async_configure
    fid = (await camera_form(hass, entry))["flow_id"]
    await submit(fid, {"camera_entity": CAMERA, "use_doorbell": True})
    options = {
        "cameras": [{"id": "yard", "camera_entity": CAMERA, "doorbell_id": "door"}],
        "doorbell_profiles": [
            _profile(),
            _profile(id="other", live={"camera_entity": "camera.other"}),
        ],
    }
    hass.config_entries.async_update_entry(entry, options=options)
    assert (await submit(fid, {"trigger_entity": BUTTON}))["step_id"] == "cameras"
    assert entry.options == options
    hass.config_entries.options.async_abort(fid)
    fid = (await _open_step(hass, entry.entry_id, "doorbell"))["flow_id"]
    await submit(fid, {"profile_action": "other"})
    result = await submit(fid, {"advanced": {"camera_entity": CAMERA}})
    assert result["errors"] == {"camera_entity": "camera_already_linked"}
    assert entry.options == options
