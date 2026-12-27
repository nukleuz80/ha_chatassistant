"""The house as a chat partner, in a real Home Assistant.

The messenger is a mock, the built-in Assist agent is the real one. Checked:
who is answered, that only selected devices are read or switched (also when a
language model asks for others), what is never switched, loops, limits, the
commands, and silence when Home Assistant lacks an interface.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable
from datetime import timedelta
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_mock_service,
)
from test_live_call_log import _setup
from test_messenger_discord import _make_module as discord_module
from test_messenger_matrix import _make_module as matrix_module
from test_messenger_signal import PHONE_BOB, UUID_BOB, _make_module as signal_module
from test_messenger_whatsapp import _make_module as whatsapp_module

from custom_components.chatassistant import house_agent, house_devices
from custom_components.chatassistant.house_agent import InterfaceMissing
from custom_components.chatassistant.house_chat import (
    CHAT_LIMIT,
    HOUSE_LIMIT,
    HouseChat,
    addressed,
    person_id,
)
from custom_components.chatassistant.messenger import telegram_user
from custom_components.chatassistant.messenger.base import MessengerError
from custom_components.chatassistant.messenger.telegram_user import TelegramUserModule
from homeassistant.components import conversation
from homeassistant.components.homeassistant.exposed_entities import async_expose_entity
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
    intent,
    llm,
)
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

GROUP = "family"
ANNA, BEN, EVE = "anna-id", "ben-id", "eve-id"
SECRET = "Haus, ist die Garage zu?"
AGENT = "conversation.model"


class FakeModule:
    """A messenger that only records what it would send."""

    key = "telegram"

    def __init__(self) -> None:
        self.sent: list[tuple[str, str, str | None]] = []
        self.error: Exception | None = None
        self.info: dict[str, Any] | Exception = {
            "members": [
                {"id": ANNA, "name": "Anna"},
                {"id": "me", "name": "Ich", "self": True},
            ]
        }

    async def async_send_text(
        self, chat_id: str, text: str, reply_to: str | None = None
    ) -> dict[str, Any]:
        if self.error is not None:
            raise self.error
        self.sent.append((chat_id, text, reply_to))
        return {"id": f"r{len(self.sent)}", "chat_id": chat_id, "text": text, "out": True}

    async def async_chat_info(self, chat_id: str) -> dict[str, Any]:
        if isinstance(self.info, Exception):
            raise self.info
        return self.info

    async def async_stop(self) -> None:
        """Nothing to stop."""


@pytest.fixture(autouse=True)
async def unload_after(hass: HomeAssistant) -> AsyncIterator[None]:
    """Unload the entry, so no timer outlives the test."""
    yield
    for entry in hass.config_entries.async_entries("chatassistant"):
        await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


DEVICES: dict[str, tuple[str, dict[str, Any]]] = {
    "light.kids": ("on", {"friendly_name": "Kinderlampe", "brightness": 128}),
    "light.bath": ("off", {"friendly_name": "Badlampe"}),
    "light.secret": ("on", {"friendly_name": "Geheimlampe"}),
    "lock.front": ("locked", {"friendly_name": "Haustür"}),
    "cover.garage": ("closed", {"friendly_name": "Garage", "device_class": "garage"}),
    "cover.blind": (
        "open",
        {"friendly_name": "Rollo", "device_class": "shutter", "current_position": 40},
    ),
    "switch.plug": ("on", {"friendly_name": "Kaffee", "device_class": "outlet"}),
    "switch.relay": ("off", {"friendly_name": "Relais"}),
    "climate.bath": (
        "heat",
        {
            "friendly_name": "Badheizung",
            "current_temperature": 21.5,
            "temperature": 22,
            "min_temp": 7,
            "max_temp": 30,
        },
    ),
    "sensor.outside": (
        "4.2",
        {
            "friendly_name": "Außentemperatur",
            "unit_of_measurement": "°C",
            "device_class": "temperature",
        },
    ),
    "binary_sensor.window": (
        "off",
        {"friendly_name": "Badfenster", "device_class": "window"},
    ),
    "binary_sensor.window2": (
        "on",
        {"friendly_name": "Küchenfenster", "device_class": "window"},
    ),
}
CONTROL = {"light.kids", "light.bath", "cover.blind", "switch.plug", "climate.bath"}


def _setting(**changes: Any) -> dict[str, Any]:
    return {
        "enabled": True,
        "word": "Haus",
        "agent": "",
        "chats": [
            {
                "module": "telegram",
                "chat_id": GROUP,
                "name": "Familie",
                "mode": "word",
                "people": [
                    {"id": ANNA, "name": "Anna", "control": True},
                    {"id": BEN, "name": "Ben", "control": False},
                ],
            }
        ],
        "devices": [
            {"entity_id": entity_id, "control": entity_id in CONTROL}
            for entity_id in DEVICES
            if entity_id != "light.secret"
        ],
        **changes,
    }


async def _house(
    hass: HomeAssistant, **changes: Any
) -> tuple[HouseChat, FakeModule, MockConfigEntry]:
    hass.config.language = "de"
    assert await async_setup_component(hass, "homeassistant", {})
    assert await async_setup_component(hass, "conversation", {})
    for domain in ("light", "lock", "cover", "switch", "climate", "sensor", "binary_sensor"):
        assert await async_setup_component(hass, domain, {})
    for entity_id, (state, attributes) in DEVICES.items():
        hass.states.async_set(entity_id, state, attributes)
        async_expose_entity(hass, "conversation", entity_id, True)
    entry = await _setup(hass)
    module = FakeModule()
    hass.data["chatassistant"]["messenger_hub"].modules["telegram"] = module
    house = entry.runtime_data.house_chat
    assert house is not None
    house.set(_setting(**changes))
    return house, module, entry


_COUNT = iter(range(10**6))


def _event(
    text: str, author: str = ANNA, *, kind: str = "group", ago: float = 0, **extra: Any
) -> dict[str, Any]:
    ts = (dt_util.utcnow() - timedelta(seconds=ago)).isoformat()
    message = {
        "module": "telegram",
        "chat_id": GROUP,
        "id": f"m{next(_COUNT)}",
        "text": text,
        "ts": ts,
        "out": False,
        "sender": "Mama",
        **extra,
    }
    return {
        "type": "message",
        "module": "telegram",
        "author": author,
        "chat": {"module": "telegram", "id": GROUP, "name": "Familie", "kind": kind},
        "message": message,
    }


async def _say(
    hass: HomeAssistant, module: FakeModule, text: str, author: str = ANNA, **extra: Any
) -> str | None:
    """Send a message into the chat and return the answer of the house."""
    before = len(module.sent)
    hass.data["chatassistant"]["messenger_hub"].emit(_event(text, author, **extra))
    await hass.async_block_till_done(wait_background_tasks=True)
    if len(module.sent) == before:
        return None
    answer = module.sent[-1][1]
    assert answer.startswith("🤖 Haus: ")
    return answer.removeprefix("🤖 Haus: ")


# Reading


async def test_answers_in_the_chat(hass: HomeAssistant) -> None:
    """A question is answered as a reply, with the real state."""
    _, module, _ = await _house(hass)
    # Home Assistant changed its German word for a locked door
    locked = ("Haustür: Verriegelt", "Haustür: Abgeschlossen")
    assert await _say(hass, module, "Haus, ist die Haustür abgeschlossen?") in locked
    chat_id, _, reply_to = module.sent[0]
    assert chat_id == GROUP
    assert reply_to is not None
    assert await _say(hass, module, "Haus, ist die Garage zu?", BEN) == "Garage: Geschlossen"
    several = await _say(hass, module, "Haus: welche Fenster sind offen?")
    assert several is not None
    assert "Geöffnet: Küchenfenster" in several and "Geschlossen: Badfenster" in several
    # "zu" is no state of a lock, the answer is the state of the lock
    assert await _say(hass, module, "Haus, ist die Haustür zu?") in locked
    lights = await _say(hass, module, "Haus, welche Lichter sind an?")
    assert lights is not None
    assert sorted(lights.split("\n")) == ["Aus: Badlampe", "Ein: Kinderlampe"]


async def test_room_temperature(hass: HomeAssistant) -> None:
    """A thermostat comes first, a room without one may have a sensor."""
    _, module, _ = await _house(hass)
    room = ar.async_get(hass).async_create("Kinderzimmer")
    registry = er.async_get(hass)
    sensor = registry.async_get_or_create("sensor", "demo", "t", suggested_object_id="room")
    registry.async_update_entity(sensor.entity_id, area_id=room.id)
    hass.states.async_set(
        "sensor.room",
        "19.5",
        {
            "friendly_name": "Thermometer",
            "unit_of_measurement": "°C",
            "device_class": "temperature",
        },
    )
    async_expose_entity(hass, "conversation", "sensor.room", True)
    question = "Haus, wie warm ist es im Kinderzimmer?"
    unknown = await _say(hass, module, question)
    assert unknown == "Das kenne ich nicht, oder es ist hier nicht freigegeben."
    selection = house_devices.Selection(hass, {"sensor.room": False}, False)
    found = await house_agent.async_ask_builtin(hass, question[6:], selection)
    assert found == "Thermometer: 19,5 °C"


async def test_unselected_devices_stay_unknown(hass: HomeAssistant) -> None:
    """A device outside the selection is neither read nor named."""
    _, module, _ = await _house(hass)
    calls = async_mock_service(hass, "light", "turn_off")
    answer = await _say(hass, module, "Haus, ist die Geheimlampe an?")
    assert answer == "Das kenne ich nicht, oder es ist hier nicht freigegeben."
    assert await _say(hass, module, "Haus, schalte die Geheimlampe aus") == answer
    everything = await _say(hass, module, "Haus, welche Lichter sind an?")
    assert everything is not None and "Geheimlampe" not in everything
    assert calls == []


async def test_without_devices_nothing_is_searched(hass: HomeAssistant) -> None:
    """An empty selection must not become a search in all entities."""
    _, module, _ = await _house(hass, devices=[])
    answer = await _say(hass, module, "Haus, ist die Haustür abgeschlossen?")
    assert answer == "Das kenne ich nicht, oder es ist hier nicht freigegeben."


async def test_assist_exposure_counts_too(hass: HomeAssistant) -> None:
    """Taking a device from Assist takes it from the chat at once."""
    _, module, _ = await _house(hass)
    async_expose_entity(hass, "conversation", "light.kids", False)
    calls = async_mock_service(hass, "light", "turn_off")
    await _say(hass, module, "Haus, schalte die Kinderlampe aus")
    selection = house_devices.Selection(hass, {"light.kids": True}, True)
    assert selection.states() == []
    outcome = await selection.async_control(["light.kids"], "off")
    assert outcome.refused == ["Kinderlampe"]
    assert calls == []


# Switching


async def test_switches_for_people_with_the_right(hass: HomeAssistant) -> None:
    """Only a person who may switch does so."""
    _, module, _ = await _house(hass)
    calls = async_mock_service(hass, "light", "turn_off")
    assert await _say(hass, module, "Haus, schalte die Kinderlampe aus") == "Erledigt: Kinderlampe"
    assert [call.data["entity_id"] for call in calls] == [["light.kids"]] or [
        call.data["entity_id"] for call in calls
    ] == ["light.kids"]
    refused = await _say(hass, module, "Haus, schalte die Kinderlampe aus", BEN)
    assert refused is not None and refused.startswith("Schalten ist für dich")
    assert len(calls) == 1


async def test_values(hass: HomeAssistant) -> None:
    """Brightness, position and temperature reach the service."""
    _, module, _ = await _house(hass)
    light = async_mock_service(hass, "light", "turn_on")
    cover = async_mock_service(hass, "cover", "set_cover_position")
    assert await _say(hass, module, "Haus, setze Helligkeit Kinderlampe auf 30 Prozent") == (
        "Erledigt: Kinderlampe"
    )
    assert light[0].data["brightness_pct"] == 30
    selection = house_devices.Selection(hass, dict.fromkeys(CONTROL, True), True)
    climate = async_mock_service(hass, "climate", "set_temperature")
    done = await selection.async_control(["climate.bath"], "temperature", 21)
    assert done.done == ["Badheizung"] and climate[0].data["temperature"] == 21
    done = await selection.async_control(["cover.blind"], "position", 50)
    assert done.done == ["Rollo"] and cover[0].data["position"] == 50


@pytest.mark.parametrize(
    ("entity_id", "action", "value"),
    [
        ("climate.bath", "temperature", 45),
        ("climate.bath", "temperature", None),
        ("climate.bath", "brightness", 10),
        ("cover.blind", "brightness", 10),
        ("cover.blind", "position", 300),
        ("light.kids", "open", None),
    ],
)
async def test_impossible_values_are_refused(
    hass: HomeAssistant, entity_id: str, action: str, value: float | None
) -> None:
    """Nothing is called for an action the device does not have."""
    await _house(hass)
    selection = house_devices.Selection(hass, {entity_id: True}, True)
    outcome = await selection.async_control([entity_id], action, value)
    assert outcome.refused and not outcome.done


async def test_opening_and_closing_blinds(hass: HomeAssistant) -> None:
    """A blind opens and closes, also with on and off."""
    await _house(hass)
    opened = async_mock_service(hass, "cover", "open_cover")
    closed = async_mock_service(hass, "cover", "close_cover")
    selection = house_devices.Selection(hass, {"cover.blind": True}, True)
    for action in ("on", "open", "off", "close"):
        assert (await selection.async_control(["cover.blind"], action)).done
    assert (len(opened), len(closed)) == (2, 2)


async def test_failed_switching_is_told(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """The person learns that it did not work."""
    _, module, _ = await _house(hass)

    async def fail(call: ServiceCall) -> None:
        raise HomeAssistantError("bridge offline")

    hass.services.async_register("light", "turn_off", fail)
    answer = await _say(hass, module, "Haus, schalte die Kinderlampe aus")
    assert answer == "Hat nicht geklappt: Kinderlampe"
    assert "light.turn_off failed: HomeAssistantError" in caplog.text


# Never switched


async def test_never_switched(hass: HomeAssistant) -> None:
    """Doors, gates and what could be one are read only, even if stored otherwise."""
    house, module, _ = await _house(hass)
    for entity_id, reason in (
        ("lock.front", "kind"),
        ("sensor.outside", "kind"),
        ("light.missing", "kind"),
        ("cover.garage", "cover"),
        ("switch.relay", "switch"),
    ):
        assert house_devices.control_block(hass, entity_id) == reason
        with pytest.raises(HomeAssistantError):
            house.set(_setting(devices=[{"entity_id": entity_id, "control": True}]))
    # A stored setting from elsewhere does not help either
    house.setting["devices"] = [{"entity_id": e, "control": True} for e in DEVICES]
    calls = [
        *(async_mock_service(hass, "lock", s) for s in ("lock", "unlock", "open")),
        *(async_mock_service(hass, "cover", s) for s in ("open_cover", "close_cover")),
        *(async_mock_service(hass, "switch", s) for s in ("turn_on", "turn_off")),
    ]
    assert await _say(hass, module, "Haus, öffne die Garage") == "Das geht hier nicht: Garage"
    for text in ("Haus, schalte das Relais ein", "Haus, schließe die Haustür auf"):
        assert await _say(hass, module, text) is not None
    assert all(call == [] for call in calls)


async def test_device_with_a_lock_is_guarded(hass: HomeAssistant) -> None:
    """An outlet entity of a door lock, and a relay shown as a lock, stay closed."""
    await _house(hass)
    entry = MockConfigEntry(domain="demo")
    entry.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("demo", "lock")}
    )
    registry = er.async_get(hass)
    outlet = registry.async_get_or_create(
        "switch", "demo", "unlatch", device_id=device.id, config_entry=entry
    )
    hass.states.async_set(outlet.entity_id, "off", {"device_class": "outlet"})
    assert house_devices.control_block(hass, outlet.entity_id) is None
    gate = registry.async_get_or_create(
        "cover", "demo", "gate", device_id=device.id, original_device_class="gate"
    )
    assert house_devices.control_block(hass, outlet.entity_id) == "device"
    registry.async_remove(gate.entity_id)
    registry.async_get_or_create("lock", "demo", "bolt", device_id=device.id)
    assert house_devices.control_block(hass, outlet.entity_id) == "device"

    assert house_devices.control_block(hass, "switch.plug") is None
    MockConfigEntry(
        domain="switch_as_x",
        options={"entity_id": "switch.plug", "target_domain": "lock"},
    ).add_to_hass(hass)
    assert house_devices.control_block(hass, "switch.plug") == "device"


async def test_groups_are_as_strict_as_their_members(hass: HomeAssistant) -> None:
    """One gate in a group is enough, also behind a second group."""
    await _house(hass)
    blind = {"device_class": "shutter"}
    hass.states.async_set("cover.fine", "open", {**blind, "entity_id": ["cover.blind"]})
    hass.states.async_set(
        "cover.bad", "open", {**blind, "entity_id": ["cover.blind", "cover.garage"]}
    )
    hass.states.async_set(
        "cover.nested", "open", {**blind, "entity_id": ["cover.bad", "cover.nested"]}
    )
    assert house_devices.control_block(hass, "cover.fine") is None
    assert house_devices.control_block(hass, "cover.bad") == "group"
    assert house_devices.control_block(hass, "cover.nested") == "group"


# Who and when


@pytest.mark.parametrize(
    ("text", "question"),
    [
        ("Haus, Licht aus", "Licht aus"),
        ("  haus: Licht aus", "Licht aus"),
        ("Haus! Licht aus", "Licht aus"),
        ("@Haus Licht aus", "Licht aus"),
        ("@haus, Licht\naus", "Licht\naus"),
        ("Haus ist schön", None),
        ("Haustür, bitte zu", None),
        ("Das Haus, ja", None),
        ("Haus,", None),
        ("@Haustier füttern", None),
    ],
)
def test_addressed(text: str, question: str | None) -> None:
    """Only a clear address counts."""
    assert addressed(text, "Haus") == question


def test_person_id() -> None:
    """WhatsApp spells the same person in several ways."""
    assert person_id("whatsapp", "49123:7@s.whatsapp.net") == "49123@c.us"
    assert person_id("whatsapp", "49123@c.us") == "49123@c.us"
    assert person_id("whatsapp", "99@lid") == "99@lid"
    assert person_id("matrix", "@anna:example.org") == "@anna:example.org"


@pytest.mark.parametrize(
    "extra",
    [
        {"author": EVE},
        {"author": ""},
        {"kind": "channel"},
        {"kind": "bot"},
        {"ago": 600},
        {"ago": -600},
        {"out": True},
        {"auto": True},
        {"forwarded": True},
        {"deleted": True},
        {"group_event": {"type": "joined"}},
        {"media": "photo"},
        {"ts": "kaputt"},
        {"ts": "2026-01-01T10:00:00"},
    ],
)
async def test_silent(hass: HomeAssistant, extra: dict[str, Any]) -> None:
    """Strangers, own, old and automatic messages get no reply at all.

    Eve uses the same displayed name as Anna.
    """
    _, module, _ = await _house(hass)
    assert await _say(hass, module, SECRET, **extra) is None


async def test_silent_texts_and_repeats(hass: HomeAssistant) -> None:
    """Family talk, marked replies and a message delivered twice."""
    house, module, _ = await _house(hass)
    for text in ("Haus ist schön", "🤖 Haus: Licht aus", "", "Haus, " + "x" * 600):
        assert await _say(hass, module, text) is None
    assert await _say(hass, module, SECRET, id="same") is not None
    assert await _say(hass, module, SECRET, id="same") is None
    house.set(_setting(enabled=False))
    assert await _say(hass, module, SECRET) is None
    house.on_message({"type": "message"}, ANNA)


async def test_chat_of_its_own(hass: HomeAssistant) -> None:
    """In a chat for the house the address is optional."""
    chats = _setting()["chats"]
    chats[0]["mode"] = "always"
    _, module, _ = await _house(hass, chats=chats)
    assert await _say(hass, module, "Ist die Garage zu?") == "Garage: Geschlossen"
    assert await _say(hass, module, "Haus, ist die Garage zu?") == "Garage: Geschlossen"
    assert await _say(hass, module, "Guten Morgen zusammen") == "Das habe ich nicht verstanden."


async def test_limits(hass: HomeAssistant, caplog: pytest.LogCaptureFixture) -> None:
    """Too many questions end in silence with one line in the log."""
    house, module, _ = await _house(hass)
    now = dt_util.utcnow().timestamp()
    house.now = lambda: now
    with patch.object(house_agent, "async_ask_builtin", AsyncMock(return_value="ok")):
        answers = [await _say(hass, module, SECRET) for _ in range(CHAT_LIMIT + 3)]
        assert answers.count("ok") == CHAT_LIMIT
        assert caplog.text.count("too many questions") == 1
        house._asked.clear()
        house._asked[None] = [now] * HOUSE_LIMIT
        assert await _say(hass, module, SECRET) is None
        house._asked.clear()
        assert await _say(hass, module, SECRET) == "ok"
    # Neither the text nor the contact reaches the log
    own = [r.getMessage() for r in caplog.records if "chatassistant" in r.name]
    assert not any(SECRET in line or ANNA in line for line in own)


async def test_reply_is_marked_and_author_stays_inside(hass: HomeAssistant) -> None:
    """Cards see the reply as automatic and never the id of an author."""
    from homeassistant.helpers.dispatcher import async_dispatcher_connect

    _, module, _ = await _house(hass)
    events: list[dict[str, Any]] = []
    async_dispatcher_connect(hass, "chatassistant_messenger_event", events.append)
    await _say(hass, module, SECRET)
    assert [e["type"] for e in events if e["type"] in ("message", "sent")] == ["message", "sent"]
    assert not any("author" in event for event in events)
    assert events[-1]["message"]["auto"] is True


async def test_failed_sending(hass: HomeAssistant, caplog: pytest.LogCaptureFixture) -> None:
    """A failed reply is logged by its type only."""
    _, module, _ = await _house(hass)
    module.error = MessengerError("private details")
    assert await _say(hass, module, SECRET) is None
    assert "reply via telegram failed: MessengerError" in caplog.text
    assert "private details" not in caplog.text


# Interfaces of Home Assistant


@pytest.mark.parametrize(
    "broken",
    [
        SimpleNamespace(),
        None,
        SimpleNamespace(async_recognize_intents=AsyncMock(return_value=[object()])),
        SimpleNamespace(async_recognize_intents=lambda: None),
    ],
)
async def test_missing_recognition_means_silence(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture, broken: object
) -> None:
    """Without the recognition step there is no answer and no plain Assist."""
    _, module, _ = await _house(hass)
    with (
        patch(
            "homeassistant.components.conversation.agent_manager.get_agent_manager",
            return_value=SimpleNamespace(default_agent=broken),
        ),
        patch.object(conversation, "async_converse", AsyncMock()) as plain,
    ):
        assert await _say(hass, module, SECRET) is None
        assert await _say(hass, module, SECRET) is None
    plain.assert_not_called()
    assert caplog.text.count("House in the chat does not answer") == 1


def _recognized(intent_name: str, unmatched: bool = False, /, **slots: Any) -> SimpleNamespace:
    return SimpleNamespace(
        intent=SimpleNamespace(name=intent_name),
        entities={k: SimpleNamespace(value=v) for k, v in slots.items()},
        unmatched_entities={"name": 1} if unmatched else {},
    )


@pytest.mark.parametrize("several", [True, False])
async def test_both_forms_of_recognition(hass: HomeAssistant, several: bool) -> None:
    """2026.12 returns a list, older versions one result or none."""
    await _house(hass)
    selection = house_devices.Selection(hass, {"cover.garage": False}, False)
    good = _recognized("HassGetState", name="Garage")

    def agent(*results: SimpleNamespace) -> SimpleNamespace:
        if several:
            return SimpleNamespace(async_recognize_intents=AsyncMock(return_value=list(results)))
        first = results[0] if results else None
        return SimpleNamespace(async_recognize_intent=AsyncMock(return_value=first))

    async def ask(*results: SimpleNamespace) -> str:
        with patch(
            "homeassistant.components.conversation.agent_manager.get_agent_manager",
            return_value=SimpleNamespace(default_agent=agent(*results)),
        ):
            return await house_agent.async_ask_builtin(hass, "?", selection)

    assert await ask(good) == "Garage: Geschlossen"
    assert await ask() == "Das habe ich nicht verstanden."
    assert await ask(_recognized("HassGetState", True)) == (
        "Das kenne ich nicht, oder es ist hier nicht freigegeben."
    )
    # Anything outside the short list of intents is not run
    for name in ("HassBroadcast", "HassShoppingListAddItem", "MyOwnScript"):
        assert await ask(_recognized(name, name="Garage")) == "Das habe ich nicht verstanden."
    assert await ask(_recognized("HassGetState")) == "Das habe ich nicht verstanden."


async def test_same_name_twice(hass: HomeAssistant) -> None:
    """Two devices of one name lead to a question for the room."""
    await _house(hass)
    hass.states.async_set("light.kids2", "on", {"friendly_name": "Kinderlampe"})
    async_expose_entity(hass, "conversation", "light.kids2", True)
    selection = house_devices.Selection(
        hass, {"light.kids": True, "light.kids2": True}, True
    )
    with patch.object(
        house_agent,
        "_async_recognize",
        AsyncMock(return_value=[_recognized("HassTurnOff", name="Kinderlampe")]),
    ):
        answer = await house_agent.async_ask_builtin(hass, "?", selection)
    assert answer == "Davon gibt es mehrere. Bitte nenne auch den Raum."


async def test_lights_taken_for_light_sensors(hass: HomeAssistant) -> None:
    """Older sentences ask for sensors of the class light; lamps are meant."""
    await _house(hass)
    selection = house_devices.Selection(hass, {"light.kids": True}, False)
    question = _recognized(
        "HassGetState", domain="binary_sensor", device_class="light", state="on"
    )

    async def ask() -> str:
        with patch.object(
            house_agent, "_async_recognize", AsyncMock(return_value=[question])
        ):
            return await house_agent.async_ask_builtin(hass, "?", selection)

    assert await ask() == "Kinderlampe: Ein, 50 %"
    # A real light sensor comes first
    hass.states.async_set(
        "binary_sensor.dusk", "on", {"friendly_name": "Dämmerung", "device_class": "light"}
    )
    async_expose_entity(hass, "conversation", "binary_sensor.dusk", True)
    selection = house_devices.Selection(
        hass, {"light.kids": True, "binary_sensor.dusk": False}, False
    )
    assert (await ask()).startswith("Dämmerung: ")


async def test_missing_value(hass: HomeAssistant) -> None:
    """A color is understood by Assist but not offered here."""
    await _house(hass)
    selection = house_devices.Selection(hass, {"light.kids": True}, True)
    with patch.object(
        house_agent,
        "_async_recognize",
        AsyncMock(return_value=[_recognized("HassLightSet", name="Kinderlampe", color="red")]),
    ):
        answer = await house_agent.async_ask_builtin(hass, "?", selection)
    assert answer == "Das habe ich nicht verstanden."


# Rights withdrawn meanwhile


def _without(change: str) -> dict[str, Any]:
    """The setting after an administrator took something away."""
    setting = _setting()
    if change == "off":
        setting["enabled"] = False
    elif change == "chat":
        setting["chats"] = []
    elif change == "person":
        setting["chats"][0]["people"].pop(0)
    elif change == "control":
        setting["chats"][0]["people"][0]["control"] = False
    elif change == "devices":
        setting["devices"] = []
    return setting


@pytest.mark.parametrize("change", ["off", "chat", "person", "control", "devices"])
async def test_rights_withdrawn_while_waiting(hass: HomeAssistant, change: str) -> None:
    """A question behind a slow one follows the setting of its own turn."""
    house, module, _ = await _house(hass)
    calls = async_mock_service(hass, "light", "turn_off")
    hub = hass.data["chatassistant"]["messenger_hub"]
    async with house._locks["telegram", GROUP]:
        hub.emit(_event("Haus, schalte die Kinderlampe aus"))
        await asyncio.sleep(0)
        house.set(_without(change))
    await hass.async_block_till_done(wait_background_tasks=True)
    assert calls == []
    # Who may still ask is told why; everybody else hears nothing
    assert len(module.sent) == (1 if change in ("control", "devices") else 0)


@pytest.mark.parametrize("change", ["off", "chat", "person", "control", "devices"])
async def test_rights_withdrawn_while_a_model_thinks(
    hass: HomeAssistant, model: ModelAgent, change: str
) -> None:
    """The check before the service call uses the setting of that moment."""
    house, module = await _with_model(hass, model)
    calls = async_mock_service(hass, "light", "turn_off")
    model.calls = [
        ("control_devices", {"ids": ["light.kids"], "action": "off"}),
        ("read_devices", {}),
    ]
    model.thinking = lambda: house.set({**_without(change), "agent": model.entity_id})
    await _say(hass, module, "Haus, Licht aus")
    assert calls == []
    assert model.results[0]["done"] == []
    if change != "control":
        assert model.results[1] == {"devices": []}
    assert len(module.sent) == (1 if change in ("control", "devices") else 0)


async def test_chat_log_without_selection(hass: HomeAssistant) -> None:
    """The log refuses to work without a selection."""
    log = house_agent.HouseChatLog(hass, "x")
    with pytest.raises(InterfaceMissing):
        await log.async_provide_llm_data(MagicMock())


async def test_missing_devices_and_agent_are_kept(hass: HomeAssistant) -> None:
    """Saving keeps what is missing for a while, but never adds rights."""
    house, module, _ = await _house(hass)
    house.setting["agent"] = "conversation.gone"
    hass.states.async_remove("light.kids")
    hass.states.async_remove("lock.front")
    house.set(_setting(agent="conversation.gone"))
    kept = {d["entity_id"]: d["control"] for d in house.setting["devices"]}
    assert kept["light.kids"] is True and kept["lock.front"] is False
    assert await _say(hass, module, SECRET) is None
    for wrong in (
        {"agent": "conversation.other"},
        {"devices": [{"entity_id": "lock.front", "control": True}]},
        {"devices": [{"entity_id": "light.new", "control": False}]},
    ):
        with pytest.raises(HomeAssistantError):
            house.set(_setting(**wrong))
    # Lowering is fine, raising it again is not
    house.set(_setting(devices=[{"entity_id": "light.kids", "control": False}]))
    with pytest.raises(HomeAssistantError):
        house.set(_setting(devices=[{"entity_id": "light.kids", "control": True}]))


# Language models


class ModelAgent(conversation.ConversationEntity):
    """A model that asks for whatever the test tells it to."""

    _attr_name = "Model"
    _attr_unique_id = "model"

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.results: list[Any] = []
        self.prompt = ""
        self.tools: list[str] = []
        self.answer = "Fertig."
        self.skip = False
        self.error: Exception | None = None
        self.thinking: Callable[[], None] = lambda: None

    @property
    def supported_languages(self) -> str:
        return "*"

    async def _async_handle_message(
        self, user_input: conversation.ConversationInput, chat_log: conversation.ChatLog
    ) -> conversation.ConversationResult:
        if self.error is not None:
            raise self.error
        if not self.skip:
            await chat_log.async_provide_llm_data(
                user_input.as_llm_context("ollama"),
                "assist",
                "Secret of the owner: {{ states('light.secret') }}",
                None,
            )
            self.prompt = str(chat_log.content[0].content)
            assert chat_log.llm_api is not None
            self.tools = [tool.name for tool in chat_log.llm_api.tools]
            self.thinking()
            for name, args in self.calls:
                call = llm.ToolInput(tool_name=name, tool_args=args)
                async for result in chat_log.async_add_assistant_content(
                    conversation.AssistantContent(
                        agent_id=AGENT, content=None, tool_calls=[call]
                    )
                ):
                    data = getattr(result, "result", None)
                    self.results.append(
                        data.data if data is not None else result.tool_result
                    )
        response = intent.IntentResponse(language="de")
        if self.answer == "error":
            response.async_set_error(intent.IntentResponseErrorCode.UNKNOWN, "private")
        else:
            response.async_set_speech(self.answer)
        chat_log.as_dict()
        chat_log.async_trace({})
        return conversation.ConversationResult(response=response)


@pytest.fixture
def model(monkeypatch: pytest.MonkeyPatch) -> ModelAgent:
    """Pass as an agent of Home Assistant itself."""
    monkeypatch.setattr(
        ModelAgent._async_handle_message,
        "__module__",
        "homeassistant.components.ollama.conversation",
    )
    return ModelAgent()


async def _with_model(
    hass: HomeAssistant, model: ModelAgent
) -> tuple[HouseChat, FakeModule]:
    house, module, _ = await _house(hass)
    component = hass.data["entity_components"]["conversation"]
    await component.async_add_entities([model])
    async_expose_entity(hass, "conversation", model.entity_id, False)
    house.set(_setting(agent=model.entity_id))
    return house, module


async def test_model_only_gets_our_tools(hass: HomeAssistant, model: ModelAgent) -> None:
    """Tools and prompt of its settings are replaced, other devices refused."""
    _, module = await _with_model(hass, model)
    calls: list[Any] = [
        async_mock_service(hass, "light", "turn_off"),
        async_mock_service(hass, "lock", "unlock"),
    ]
    model.calls = [
        ("read_devices", {}),
        ("control_devices", {"ids": ["light.kids", "light.secret"], "action": "off"}),
        ("control_devices", {"ids": ["lock.front", "switch.relay"], "action": "off"}),
        ("control_devices", {"ids": ["light.kids"], "action": "explode"}),
        ("HassTurnOff", {"name": "Geheimlampe"}),
    ]
    assert await _say(hass, module, "Haus, mach alles aus") == "Fertig."
    assert model.tools == ["read_devices", "control_devices"]
    assert "Secret of the owner" not in model.prompt
    read, kids, doors, invalid, foreign = model.results
    names = {device["name"]: device for device in read["devices"]}
    assert "Geheimlampe" not in names
    assert names["Kinderlampe"]["can_be_switched"] is True
    assert names["Haustür"]["can_be_switched"] is False
    assert kids == {"done": ["Kinderlampe"], "not_allowed": [], "failed": []}
    assert doors == {"done": [], "not_allowed": ["Haustür", "Relais"], "failed": []}
    assert "error" in invalid and "error" in foreign
    assert [len(c) for c in calls] == [1, 0]


async def test_model_for_a_person_who_may_only_ask(
    hass: HomeAssistant, model: ModelAgent
) -> None:
    """Without the right there is no tool to switch."""
    _, module = await _with_model(hass, model)
    model.calls = [("control_devices", {"ids": ["light.kids"], "action": "off"})]
    calls = async_mock_service(hass, "light", "turn_off")
    assert await _say(hass, module, "Haus, Licht aus", BEN) == "Fertig."
    assert model.tools == ["read_devices"]
    assert "error" in model.results[0]
    assert calls == []


async def test_model_failures(
    hass: HomeAssistant, model: ModelAgent, caplog: pytest.LogCaptureFixture
) -> None:
    """Errors give a neutral answer, a changed interface gives none."""
    house, module = await _with_model(hass, model)
    model.answer = "error"
    assert await _say(hass, module, SECRET) == "Das hat gerade nicht geklappt."
    model.answer = " "
    assert await _say(hass, module, SECRET) == "Das habe ich nicht verstanden."
    model.error = TimeoutError("private")
    assert await _say(hass, module, SECRET) == "Das hat gerade nicht geklappt."
    model.error = None
    model.skip = True
    assert await _say(hass, module, SECRET) is None
    model.skip, model.error = False, AttributeError("async_provide_llm_data")
    house._logged.clear()
    assert await _say(hass, module, SECRET) is None
    house.setting["agent"] = "conversation.gone"
    house._logged.clear()
    assert await _say(hass, module, SECRET) is None
    assert caplog.text.count("House in the chat does not answer") == 3
    assert "private" not in caplog.text
    with pytest.raises(InterfaceMissing):
        await house_agent.async_ask(
            hass, "conversation.gone", "?", house_devices.Selection(hass, {}, False)
        )


async def test_tool_result_of_older_versions(monkeypatch: pytest.MonkeyPatch) -> None:
    """Before ToolResult existed, tools returned the plain object."""
    monkeypatch.delattr(llm, "ToolResult", raising=False)
    assert house_agent._tool_result({"a": 1}) == {"a": 1}


# States as text


async def test_state_texts(hass: HomeAssistant) -> None:
    """States read like a person would write them."""
    await _house(hass)

    def text(entity_id: str) -> str:
        state = hass.states.get(entity_id)
        assert state is not None
        return house_devices.state_text(hass, state)

    assert text("light.kids") == "Ein, 50 %"
    assert text("sensor.outside") == "4,2 °C"
    assert text("cover.blind") == "Geöffnet, 40 %"
    assert text("climate.bath").endswith("21,5 °C, Ziel 22 °C")
    hass.states.async_set("light.kids", "unavailable")
    assert text("light.kids") == "gerade nicht erreichbar"
    hass.states.async_set("sensor.done", "2026-12-27T10:00:00+00:00", {"device_class": "timestamp"})
    assert text("sensor.done").startswith("27.12. ")
    hass.states.async_set("weather.home", "sunny", {"temperature": 3})
    assert text("weather.home").endswith("3 °C")
    hass.states.async_set("sensor.word", "viel", {"unit_of_measurement": "L"})
    assert text("sensor.word") == "viel L"


async def test_area_name(hass: HomeAssistant) -> None:
    """The area comes from the entity, else from its device."""
    area = ar.async_get(hass).async_create("Bad")
    entry = MockConfigEntry(domain="demo")
    entry.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("demo", "x")}
    )
    dr.async_get(hass).async_update_device(device.id, area_id=area.id)
    registry = er.async_get(hass)
    entity = registry.async_get_or_create("light", "demo", "x", device_id=device.id)
    assert house_devices.area_name(hass, entity.entity_id) == "Bad"
    assert house_devices.area_name(hass, "light.none") is None


async def test_long_lists_are_cut() -> None:
    """A long list stays readable in a chat."""
    assert house_agent._names([str(i) for i in range(12)]).endswith("8, 9 (+2)")


# Storage and commands


async def test_setting_survives_a_restart(
    hass: HomeAssistant, hass_storage: dict[str, Any], caplog: pytest.LogCaptureFixture
) -> None:
    """The setting is loaded again; a broken one leaves the house off."""
    house, _, entry = await _house(hass)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    again = entry.runtime_data.house_chat
    assert again is not None and again is not house
    assert again.setting == house.setting
    await hass.config_entries.async_unload(entry.entry_id)
    hass_storage["chatassistant.house_chat"]["data"] = {"enabled": True}
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    broken = entry.runtime_data.house_chat
    assert broken is not None and broken.setting["enabled"] is False
    assert "setting unreadable" in caplog.text


async def test_unload_stops_open_questions(hass: HomeAssistant) -> None:
    """Nothing is sent after the integration was unloaded."""
    _, module, entry = await _house(hass)
    started = asyncio.Event()

    async def hang(*args: Any) -> str:
        started.set()
        await asyncio.Event().wait()
        return ""

    with patch("custom_components.chatassistant.house_chat.async_ask", hang):
        hub = hass.data["chatassistant"]["messenger_hub"]
        hub.emit(_event(SECRET))
        await started.wait()
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
    assert module.sent == []
    assert hub.on_incoming is None


async def test_people(hass: HomeAssistant) -> None:
    """Members, recent writers and the contact of a direct chat are offered."""
    house, module, _ = await _house(hass)
    await _say(hass, module, "Hallo", EVE)
    people = await house.async_people("telegram", GROUP, "Familie", direct=False)
    assert people == [{"id": ANNA, "name": "Anna"}, {"id": EVE, "name": "Mama"}]
    module.info = MessengerError("offline")
    people = await house.async_people("telegram", "42", "Oma", direct=True)
    assert people == [{"id": "42", "name": "Oma"}]
    assert await house.async_people("gone", "x", "", direct=False) == []


async def test_memory_of_writers_is_limited(hass: HomeAssistant) -> None:
    """Busy chats do not grow the list without end."""
    house, _, _ = await _house(hass)
    for number in range(60):
        house._remember(("telegram", "a"), str(number), "x")
    assert len(house._seen["telegram", "a"]) == 50
    for number in range(205):
        house._remember(("telegram", f"c{number}"), "1", "x")
    assert len(house._seen) == 200
    house._ids.update({("t", "c", str(i)): None for i in range(500)})
    house.on_message(_event(SECRET), ANNA)
    assert len(house._ids) == 500


async def test_commands(
    hass: HomeAssistant, hass_ws_client: Callable[..., Any], model: ModelAgent
) -> None:
    """An administrator reads, checks and stores the setting."""
    house, _ = await _with_model(hass, model)
    ws = await hass_ws_client(hass)

    async def cmd(name: str, **data: Any) -> dict[str, Any]:
        await ws.send_json_auto_id({"type": f"chatassistant/house_chat/{name}", **data})
        return await ws.receive_json()

    result = (await cmd("get"))["result"]
    assert result["setting"] == house.setting
    blocked = {device["entity_id"]: device["blocked"] for device in result["devices"]}
    assert blocked["lock.front"] == "kind" and blocked["light.kids"] is None
    assert result["agents"] == [{"id": model.entity_id, "name": "Model", "cloud": False}]

    changed = _setting(enabled=False)
    assert (await cmd("set", setting=changed))["result"]["setting"]["enabled"] is False
    for wrong in ("{{ x }}", "*Haus*", "H"):
        answer = await cmd("set", setting=_setting(word=wrong))
        assert answer["error"]["code"] == "invalid_format"
    answer = await cmd("set", setting=_setting(agent="conversation.home_assistant"))
    assert answer["error"]["code"] == "house_agent_unsupported"
    answer = await cmd(
        "set", setting=_setting(devices=[{"entity_id": "lock.front", "control": True}])
    )
    assert answer["error"]["code"] == "house_device_refused"
    people = (await cmd("people", module="telegram", chat_id=GROUP))["result"]["people"]
    assert people[0]["id"] == ANNA

    entry = hass.config_entries.async_entries("chatassistant")[0]
    await hass.config_entries.async_unload(entry.entry_id)
    for name, data in (
        ("get", {}),
        ("set", {"setting": changed}),
        ("people", {"module": "telegram", "chat_id": GROUP}),
    ):
        assert (await cmd(name, **data))["error"]["code"] == "not_loaded"


async def test_commands_need_an_administrator(
    hass: HomeAssistant,
    hass_ws_client: Callable[..., Any],
    hass_read_only_access_token: str,
) -> None:
    """Nobody else sees or changes who may do what."""
    await _house(hass)
    ws = await hass_ws_client(hass, hass_read_only_access_token)
    for name, data in (
        ("get", {}),
        ("set", {"setting": _setting()}),
        ("people", {"module": "telegram", "chat_id": GROUP}),
    ):
        await ws.send_json_auto_id({"type": f"chatassistant/house_chat/{name}", **data})
        assert (await ws.receive_json())["success"] is False


async def test_off_by_default(hass: HomeAssistant) -> None:
    """A new installation answers nobody and suggests a word."""
    entry = await _setup(hass)
    house = entry.runtime_data.house_chat
    assert house is not None
    assert house.setting["enabled"] is False
    assert house.describe()["word"] == "House"


# Author ids from the messengers


async def test_authors_of_whatsapp() -> None:
    """The contact in a single chat, the participant in a group."""
    mod, hub = whatsapp_module()

    async def author(payload: dict[str, Any]) -> str:
        event = {
            "event": "message.any",
            "session": "default",
            "payload": {"id": "x", "timestamp": 1700000000, "body": "Hi", **payload},
        }
        await mod._handle_event(event)
        return str(hub.emit.call_args.args[0]["author"])

    contact = "15550000002@c.us"
    assert await author({"from": contact, "fromMe": False}) == contact
    group = "120363000001@g.us"
    sender = "15550000003@c.us"
    assert await author({"from": group, "participant": sender, "fromMe": False}) == sender
    assert await author({"from": group, "fromMe": False}) == ""


async def test_authors_of_signal() -> None:
    """The contact in a single chat, the account id of the writer in a group."""
    mod, hub = signal_module()
    source = {"sourceUuid": UUID_BOB, "sourceNumber": PHONE_BOB, "sourceName": "Bob"}
    group = {"groupInfo": {"groupId": "ZmFtaWx5"}}
    authors = []
    for number, extra in enumerate(({}, group)):
        stamp = int(dt_util.utcnow().timestamp() * 1000) + number
        data = {"timestamp": stamp, "message": "Hi", **extra}
        await mod._handle({"envelope": {**source, "timestamp": stamp, "dataMessage": data}})
        authors.append(hub.emit.call_args.args[0]["author"])
    assert authors == [f"u:{UUID_BOB}", UUID_BOB]


async def test_authors_of_discord() -> None:
    """The account id; bots and webhooks are nobody."""
    mod, hub = discord_module()
    guild = {"id": "8", "channels": [{"id": "7", "type": 0, "name": "kitchen"}]}
    mod._dispatch("GUILD_CREATE", guild)
    authors = []
    for number, (writer, extra) in enumerate(
        (({"id": "5"}, {}), ({"id": "6", "bot": True}, {}), ({"id": "9"}, {"webhook_id": "9"}))
    ):
        message = {"id": str(number), "channel_id": "7", "content": "Hi"}
        mod._dispatch("MESSAGE_CREATE", {**message, "author": writer, **extra})
        authors.append(hub.emit.call_args.args[0]["author"])
    assert authors == ["5", "", ""]


async def test_authors_of_matrix() -> None:
    """The account id of the event."""
    mod, hub = matrix_module()
    room = "!family:example.org"

    def sync(event_id: str) -> dict[str, Any]:
        event = {
            "type": "m.room.message",
            "event_id": event_id,
            "sender": "@anna:example.org",
            "origin_server_ts": int(dt_util.utcnow().timestamp() * 1000),
            "content": {"msgtype": "m.text", "body": "Hi"},
        }
        return {"rooms": {"join": {room: {"timeline": {"events": [event]}}}}}

    mod._apply_sync(sync("$1"), emit=False)
    mod._apply_sync(sync("$2"), emit=True)
    sent = [c.args[0] for c in hub.emit.call_args_list if c.args[0]["type"] == "message"]
    assert sent[-1]["author"] == "@anna:example.org"


@pytest.mark.parametrize(("bot", "author"), [(False, "200"), (True, "")])
async def test_authors_of_telegram(hass: HomeAssistant, bot: bool, author: str) -> None:
    """The user id; bots are nobody."""
    hub = MagicMock()
    mod = TelegramUserModule(hass, hub, 1, "hash", "session")
    message = MagicMock(sender_id=200, id=10, out=False, reply_to=None, media=None)
    message.sender = SimpleNamespace(id=200, first_name="Anna", bot=bot)
    event = SimpleNamespace(message=message, chat_id=200, chat=message.sender)
    with (
        patch.object(mod, "_message", return_value=MagicMock()),
        patch.object(telegram_user, "_iso", return_value=""),
        patch.object(telegram_user, "_preview", return_value=""),
        patch.object(telegram_user, "_chat_kind", return_value="user"),
        patch.object(telegram_user, "_reply_id", return_value=None),
    ):
        await mod._on_new_message(event)
    assert hub.emit.call_args.args[0]["author"] == author
