"""Doorbells for any camera: setup in the card, ring button, buttons and locks."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, MockUser
from test_live_doorbell import _setup
from test_live_transcripts import Card, _card

from custom_components.chatassistant.const import CONF_DOORBELL_PROFILES
from custom_components.chatassistant.doorbell import (
    EVENT_DOORBELL,
    DoorbellProfile,
    discovery_candidates,
)
from homeassistant.core import Event, HomeAssistant, ServiceCall, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util

CAMERA = "camera.demo_door"
LOCK = "lock.demo_door"
BUTTON = "input_button.demo_bell"


def _profile(**extra: Any) -> dict[str, Any]:
    return {
        "id": "door",
        "name": "Demo door",
        "enabled": True,
        "trigger": {"entity_id": BUTTON, "kind": "input_button"},
        "live": {"camera_entity": CAMERA},
        **extra,
    }


CARD_ONLY = {"entity_id": "", "kind": "card", "card_button": True}
ANSWERS = {
    "name": "Demo door",
    "camera_entity": CAMERA,
    "trigger_entity": BUTTON,
    "card_button": False,
    "opener": "",
    "stations": [],
}


@callback
def _rings(hass: HomeAssistant) -> list[dict[str, Any]]:
    rings: list[dict[str, Any]] = []

    @callback
    def keep(event: Event) -> None:
        rings.append(dict(event.data))

    hass.bus.async_listen(EVENT_DOORBELL, keep)
    return rings


def _calls(hass: HomeAssistant, domain: str, service: str) -> list[ServiceCall]:
    calls: list[ServiceCall] = []

    async def record(call: ServiceCall) -> None:
        calls.append(call)

    hass.services.async_register(domain, service, record)
    return calls


async def _ring(card: Card) -> dict[str, Any]:
    return await card.cmd(
        "chatassistant/camera_ring", station_id=card.station_id, profile_id="door"
    )


async def _unlock(card: Card) -> dict[str, Any]:
    return await card.cmd(
        "chatassistant/camera_unlock", station_id=card.station_id, profile_id="door"
    )


def test_existing_profiles_are_stored_unchanged() -> None:
    """New keys only appear when somebody uses them."""
    stored = DoorbellProfile.from_dict(
        _profile(
            trigger={"entity_id": "binary_sensor.demo", "kind": "binary_sensor"},
            actions={"unlock_script": "script.demo"},
        )
    ).as_dict()
    assert set(stored["trigger"]) == {"entity_id", "kind", "state", "event_type"}
    assert set(stored["actions"]) == {"prepare_script", "unlock_script"}
    lock = DoorbellProfile.from_dict(
        _profile(actions={"unlock_lock": LOCK, "lock_action": "break"})
    )
    assert (lock.opener, lock.lock_action) == (LOCK, "unlock")
    assert DoorbellProfile.from_dict(lock.as_dict()) == lock
    # Only a lock may become the target of a lock service.
    assert not DoorbellProfile.from_dict(
        _profile(actions={"unlock_lock": "switch.demo"})
    ).opener
    assert DoorbellProfile.from_dict(_profile(trigger=CARD_ONLY)).valid
    assert not DoorbellProfile.from_dict(_profile(trigger={"kind": "button"})).valid


async def test_button_press_rings_but_restored_time_does_not(
    hass: HomeAssistant,
) -> None:
    """The state of a button is the time of the last press."""
    rings = _rings(hass)
    await _setup(hass, **{CONF_DOORBELL_PROFILES: [_profile()]})
    steps = [
        ("2026-01-01T10:00:00+00:00", 0),  # restored at start
        ("2026-01-01T11:00:00+00:00", 1),
        ("2026-01-01T12:00:00+00:00", 2),
        ("unavailable", 2),
        ("2026-01-01T12:00:00+00:00", 2),  # back again, nobody pressed
        ("unknown", 2),
        ("2026-01-01T13:00:00+00:00", 2),  # first state after unknown
        ("2026-01-01T13:01:00+00:00", 3),
    ]
    for state, expected in steps:
        hass.states.async_set(BUTTON, state)
        await hass.async_block_till_done()
        assert len(rings) == expected, state
    hass.states.async_set(BUTTON, state, {"friendly_name": "renamed"})
    await hass.async_block_till_done()
    assert len(rings) == 3


ASSISTANT = {"mode": "autonomous", "pipeline": "test"}


@pytest.mark.parametrize("assistant", [{}, ASSISTANT], ids=["card", "autonomous"])
@pytest.mark.parametrize("event_type", ["", "ring"])
async def test_event_entity_rings_only_for_new_events(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    event_type: str,
    assistant: dict[str, str],
) -> None:
    """The state is the time of the last event, and that time can come back."""
    bell = "event.demo_bell"
    trigger = {"entity_id": bell, "kind": "event", "event_type": event_type}
    freezer.move_to("2026-01-01T10:00:00+00:00")
    # Like a start of Home Assistant: known from the registry, not there yet
    hass.states.async_set(bell, "unavailable", {"restored": True})
    rings = _rings(hass)
    with patch("custom_components.chatassistant.doorbell.Dialog.run"):
        await _setup(
            hass,
            **{
                CONF_DOORBELL_PROFILES: [_profile(trigger=trigger, assistant=assistant)]
            },
        )

        async def step(state: str, expected: int, why: str, **extra: Any) -> None:
            freezer.tick(60)
            now = dt_util.utcnow().isoformat(timespec="milliseconds")
            value = now if state == "now" else state
            attributes = {} if value == "unavailable" else {"event_type": "ring"}
            hass.states.async_set(bell, value, {**attributes, **extra})
            await hass.async_block_till_done()
            assert len(rings) == expected, why
            # The visitor is gone; during a visit a second ring stays quiet
            doorbells = hass.data["chatassistant"]["session_manager"].doorbells
            doorbells.dialog = doorbells.visit = None

        await step("2026-01-01T09:00:00.000+00:00", 0, "restored at the start")
        await step("now", 1, "somebody rings")
        await step("now", 2, "the same kind again")
        last = hass.states.get(bell)
        assert last is not None
        await step(last.state, 2, "renamed", friendly_name="New name")
        await step("unavailable", 2, "gone")
        await step(last.state, 2, "back with the old time")
        await step("unavailable", 2, "gone again")
        await step("now", 2, "recovery with a fresh timestamp")
        await step("now", 3, "next press")
        await step("unknown", 3, "never reported anything")
        await step("now", 3, "first state after unknown")
        await step("now", 4, "next event")
        hass.states.async_remove(bell)
        await step("2026-01-01T09:30:00.000+00:00", 4, "added with an old time")
        hass.states.async_remove(bell)
        await step("now", 4, "first state after restart")


async def test_setup_offers_the_kind_of_event(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """Motion of the same entity must not ring."""
    entry = await _setup(hass)
    hass.states.async_set(CAMERA, "idle")
    door, other = "event.demo_door", "event.demo_other"
    hass.states.async_set(door, "unknown", {"event_types": ["motion", "ring"]})
    hass.states.async_set(other, "unknown", {"event_types": ["short", "long"]})
    card = await _card(hass_ws_client, "inside", "Inside")
    options = (await card.cmd("chatassistant/doorbell_setup/options"))["result"]
    offered = {item["entity_id"]: item for item in options["triggers"]}
    assert offered[door]["event_types"] == ["motion", "ring"]
    assert offered[door]["event_type"] == "ring"
    assert offered[other]["event_type"] == ""

    for trigger, extra, expected in (
        (door, {"event_type": "ring"}, "ring"),
        (door, {"event_type": ""}, ""),  # every kind stays possible
        (door, {}, ""),
        (BUTTON, {"event_type": "ring"}, ""),
    ):
        saved = await card.cmd(
            "chatassistant/doorbell_setup/save",
            **{**ANSWERS, "trigger_entity": trigger, **extra},
        )
        await hass.async_block_till_done()
        (stored,) = [
            item
            for item in entry.options[CONF_DOORBELL_PROFILES]
            if item["id"] == saved["result"]["profile_id"]
        ]
        assert stored["trigger"]["event_type"] == expected
        card = await _card(hass_ws_client, "inside", "Inside")


async def test_card_button_rings_elsewhere_and_not_twice(
    hass: HomeAssistant,
    hass_ws_client: Any,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The ringing device sees neither the ring nor the door opener."""
    rings = _rings(hass)
    unlocks = _calls(hass, "lock", "unlock")
    await _setup(
        hass,
        **{
            CONF_DOORBELL_PROFILES: [
                _profile(trigger=CARD_ONLY, actions={"unlock_lock": LOCK})
            ]
        },
    )
    outside = await _card(hass_ws_client, "outside", "Outside")
    inside = await _card(hass_ws_client, "inside", "Inside")
    listed = await outside.cmd("chatassistant/cameras", station_id="outside")
    (camera,) = listed["result"]["cameras"]
    assert camera["card_button"] is True
    assert camera["has_unlock"] is False

    assert (await _ring(outside))["success"]
    await hass.async_block_till_done()
    await inside.cmd("chatassistant/cameras", station_id="inside")
    (event,) = inside.of("doorbell_incoming")
    assert event["unlock_lock"] is True
    assert event["unlock_script"] == ""
    assert LOCK not in str(event)
    await outside.cmd("chatassistant/cameras", station_id="outside")
    assert not outside.of("doorbell_incoming")
    assert [item["action"] for item in rings] == ["ring"]

    # A reconnecting device outside does not get its own ring replayed either.
    manager = hass.config_entries.async_entries("chatassistant")[
        0
    ].runtime_data.session_manager
    assert not manager.doorbell_payloads("outside")
    assert len(manager.doorbell_payloads("inside")) == 1

    assert (await _unlock(outside))["error"]["code"] == "not_ringing"
    assert not unlocks
    assert (await _unlock(inside))["success"]
    assert [call.data["entity_id"] for call in unlocks] == [LOCK]

    assert (await _ring(inside))["error"]["code"] == "too_soon"
    freezer.tick(11)
    assert (await _ring(inside))["success"]
    await hass.async_block_till_done()
    assert len(rings) == 2


async def test_opener_belongs_to_the_ring_when_the_card_can_ring(
    hass: HomeAssistant,
    hass_ws_client: Any,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A device outside cannot open by waiting until its own ring is over."""
    unlocks = _calls(hass, "lock", "unlock")
    entry = await _setup(
        hass,
        **{
            CONF_DOORBELL_PROFILES: [
                _profile(trigger=CARD_ONLY, actions={"unlock_lock": LOCK})
            ]
        },
    )
    outside = await _card(hass_ws_client, "outside", "Outside")
    inside = await _card(hass_ws_client, "inside", "Inside")
    for card in (outside, inside):
        assert (await _unlock(card))["error"]["code"] == "not_ringing"

    assert (await _ring(outside))["success"]
    # The pop-up may stay open longer than the ring, for example while talking.
    # Another card that reconnects meanwhile must not take the opener away.
    freezer.tick(170)
    doors = entry.runtime_data.session_manager.doorbells
    assert not doors.active_payloads("inside")
    assert (await _unlock(outside))["error"]["code"] == "not_ringing"
    assert (await _unlock(inside))["success"]
    assert len(unlocks) == 1

    freezer.tick(11)
    doors.visit = SimpleNamespace(profile=doors.profiles[0], stop=lambda: None)
    assert (await _unlock(inside))["success"]
    assert (await _unlock(outside))["error"]["code"] == "not_ringing"
    doors.visit = None
    for card in (outside, inside):
        assert (await _unlock(card))["error"]["code"] == "not_ringing"
    assert len(unlocks) == 2


async def test_card_button_needs_the_option_and_the_camera(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_user: MockUser,
    hass_read_only_access_token: str,
) -> None:
    """Off by default. A user who may only look can ring, but not open."""
    unlocks = _calls(hass, "lock", "unlock")
    entry = await _setup(hass, **{CONF_DOORBELL_PROFILES: [_profile()]})
    admin = await _card(hass_ws_client, "admin", "Admin")
    assert (await _ring(admin))["error"]["code"] == "unauthorized"

    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            CONF_DOORBELL_PROFILES: [
                _profile(trigger=CARD_ONLY, actions={"unlock_lock": LOCK})
            ],
        },
    )
    await hass.async_block_till_done()
    viewer = await _card(
        hass_ws_client, "viewer", "Viewer", access_token=hass_read_only_access_token
    )
    assert (await _ring(viewer))["success"]
    assert (await _unlock(viewer))["error"]["code"] == "unauthorized"
    hass_read_only_user.mock_policy({"entities": {"entity_ids": {"light.other": True}}})
    assert (await _ring(viewer))["error"]["code"] == "not_found"
    assert not unlocks


async def test_lock_can_pull_the_door_and_never_opens_by_push(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """A lock gets no button in the notification, even with the option left on."""
    opened = _calls(hass, "lock", "open")
    pushes = _calls(hass, "notify", "mobile_app_demo")
    await _setup(
        hass,
        **{
            CONF_DOORBELL_PROFILES: [
                _profile(
                    actions={
                        "unlock_lock": LOCK,
                        "lock_action": "open",
                        "unlock_script": "script.demo",
                    },
                    push={"targets": ["mobile_app_demo"], "unlock": True},
                )
            ]
        },
    )
    card = await _card(hass_ws_client, "inside", "Inside")
    hass.states.async_set(BUTTON, "2026-01-01T09:00:00+00:00")
    hass.states.async_set(BUTTON, "2026-01-01T10:00:00+00:00")
    await hass.async_block_till_done()
    (push,) = pushes
    assert "UNLOCK" not in str(push.data)
    assert (await _unlock(card))["success"]
    assert [call.data["entity_id"] for call in opened] == [LOCK]


async def test_setup_tests_without_saving_and_saves_a_profile(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """The whole path of the dialog in the card."""
    rings = _rings(hass)
    entry = await _setup(hass)
    before = list(entry.options.get(CONF_DOORBELL_PROFILES) or [])
    hass.states.async_set(CAMERA, "idle", {"friendly_name": "Demo camera"})
    hass.states.async_set(BUTTON, "unknown", {"friendly_name": "Demo bell"})
    hass.states.async_set("script.demo", "off")
    hass.states.async_set(LOCK, "locked", {"supported_features": 1})
    hass.states.async_set("lock.demo_code", "locked", {"code_format": "^\\d{4}$"})
    hass.states.async_set("lock.demo_plain", "locked")
    card = await _card(hass_ws_client, "inside", "Inside")

    options = (await card.cmd("chatassistant/doorbell_setup/options"))["result"]
    assert CAMERA in [item["entity_id"] for item in options["cameras"]]
    assert BUTTON in [item["entity_id"] for item in options["triggers"]]
    assert {item["entity_id"]: item["can_open"] for item in options["locks"]} == {
        LOCK: True,
        "lock.demo_plain": False,
    }
    assert {"station_id": "inside", "name": "Inside"} in options["stations"]

    test = await card.cmd("chatassistant/doorbell_setup/test", **ANSWERS)
    assert test["result"] == {"stations": 1}
    await hass.async_block_till_done()
    assert [item["action"] for item in rings] == ["test_ring"]
    assert list(entry.options.get(CONF_DOORBELL_PROFILES) or []) == before

    for wrong in (
        {"trigger_entity": ""},
        {"opener": "lock.demo_code"},
        {"opener": "lock.missing"},
        {"opener": "lock.demo_plain", "lock_action": "open"},
    ):
        reply = await card.cmd(
            "chatassistant/doorbell_setup/save", **{**ANSWERS, **wrong}
        )
        assert reply["error"]["code"] == "invalid_profile", wrong
    for wrong in ({"opener": "switch.demo"}, {"trigger_entity": "light.demo"}):
        reply = await card.cmd(
            "chatassistant/doorbell_setup/save", **{**ANSWERS, **wrong}
        )
        assert reply["error"]["code"] == "invalid_format", wrong

    saved = await card.cmd(
        "chatassistant/doorbell_setup/save",
        **{**ANSWERS, "opener": LOCK, "lock_action": "open", "card_button": True},
    )
    await hass.async_block_till_done()
    profiles = {
        item["id"]: item
        for item in hass.config_entries.async_entries("chatassistant")[0].options[
            CONF_DOORBELL_PROFILES
        ]
    }
    assert len(profiles) == len(before) + 1
    profile = DoorbellProfile.from_dict(profiles[saved["result"]["profile_id"]])
    assert profile.valid
    assert profile.trigger_kind == "input_button"
    assert profile.card_button
    assert (profile.unlock_lock, profile.lock_action) == (LOCK, "open")
    assert not profile.unlock_script


@pytest.mark.parametrize("command", ["options", "test", "save"])
async def test_setup_is_for_administrators(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
    command: str,
) -> None:
    await _setup(hass)
    viewer = await _card(
        hass_ws_client, "viewer", "Viewer", access_token=hass_read_only_access_token
    )
    reply = await viewer.cmd(
        f"chatassistant/doorbell_setup/{command}",
        **({} if command == "options" else ANSWERS),
    )
    assert reply["error"]["code"] == "unauthorized"


async def test_discovery_prefers_the_doorbell_over_motion(hass: HomeAssistant) -> None:
    """A motion sensor called front door must not become the bell."""
    entry = MockConfigEntry(domain="demo")
    entry.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("demo", "door")}
    )
    registry = er.async_get(hass)

    def add(domain: str, key: str, **extra: Any) -> er.RegistryEntry:
        return registry.async_get_or_create(
            domain, "demo", key, device_id=device.id, config_entry=entry, **extra
        )

    camera = add("camera", "camera")
    add(
        "binary_sensor",
        "motion",
        original_name="Front door motion",
        original_device_class="motion",
    )

    def found() -> dict[str, Any]:
        return next(
            item
            for item in discovery_candidates(hass)
            if item["camera_entity"] == camera.entity_id
        )

    assert found()["trigger_certain"] is False
    visitor = add("binary_sensor", "visitor", translation_key="visitor")
    assert found()["trigger_entity"] == visitor.entity_id
    assert found()["trigger_certain"] is True
    ding = add("event", "ding", original_device_class="doorbell")
    hass.states.async_set(ding.entity_id, "unknown", {"event_types": ["ding", "other"]})
    assert found()["trigger_entity"] == ding.entity_id
    assert found()["trigger_event_type"] == "ding"

    # The bell of another device is not offered for a camera without one.
    yard = registry.async_get_or_create("camera", "demo", "yard")
    other = next(
        item
        for item in discovery_candidates(hass)
        if item["camera_entity"] == yard.entity_id
    )
    assert other["trigger_entity"] == ""


async def test_options_form_keeps_lock_and_card_button(hass: HomeAssistant) -> None:
    """Editing the long form does not lose what the card has set up."""
    entry = await _setup(
        hass,
        **{
            CONF_DOORBELL_PROFILES: [
                _profile(
                    trigger=CARD_ONLY,
                    actions={"unlock_lock": LOCK, "lock_action": "open"},
                )
            ]
        },
    )
    configure = hass.config_entries.options.async_configure
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    flow_id = flow["flow_id"]
    await configure(flow_id, {"next_step_id": "doors"})
    await configure(flow_id, {"next_step_id": "doorbell"})
    form = await configure(flow_id, {"profile_action": "door"})
    assert form["step_id"] == "doorbell_edit"
    with patch.object(hass.config_entries, "async_reload"):
        await configure(
            flow_id, {"advanced": {"unlock_script": LOCK, "camera_entity": CAMERA}}
        )
        await hass.async_block_till_done()
    (stored,) = entry.options[CONF_DOORBELL_PROFILES]
    profile = DoorbellProfile.from_dict(stored)
    assert profile.valid and profile.trigger_kind == "card" and profile.card_button
    assert (profile.opener, profile.lock_action) == (LOCK, "open")
