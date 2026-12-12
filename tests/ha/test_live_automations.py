"""Native ChatAssistant automation discovery and starter tests."""

from __future__ import annotations

from typing import Any

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.chatassistant.automation_context import (
    CHATASSISTANT_EVENTS,
    detect_signatures,
    starter_config,
)
from homeassistant.components.automation.config import async_validate_config_item
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component

DOMAIN = "chatassistant"


async def _setup(hass: HomeAssistant) -> MockConfigEntry:
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(domain=DOMAIN, data={}, options={}, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def test_exact_signature_discovery_rejects_fuzzy_matches() -> None:
    """Only stable service/event/entity values count as ChatAssistant usage."""
    signatures, matches = detect_signatures(
        {
            "alias": "ChatAssistant not a signature by itself",
            "description": "chatassistant_call_event-like text is not exact",
            "triggers": [
                {
                    "trigger": "event",
                    "event_type": "chatassistant_phone_event",
                }
            ],
            "actions": [
                {
                    "action": "chatassistant.call",
                    "target": {"entity_id": "sensor.chatassistant_hub_online"},
                }
            ],
        },
        {"sensor.chatassistant_hub_online"},
    )
    assert signatures == {"event", "service", "entity"}
    assert matches == {
        "chatassistant_phone_event",
        "chatassistant.call",
        "sensor.chatassistant_hub_online",
    }

    signatures, matches = detect_signatures(
        {"alias": "ChatAssistant Hinweis", "description": "chatassistant.call"}, set()
    )
    assert not signatures
    assert not matches

    signatures, matches = detect_signatures(
        {
            "alias": "ChatAssistant Hinweis",
            "description": "chatassistant.calling is not a service",
            "event_type": "chatassistant_phone_event_backup",
        },
        set(),
    )
    assert not signatures
    assert not matches


def test_starter_catalog_is_native_and_bounded() -> None:
    """Every starter is editable HA YAML and never contains an action."""
    for starter in (
        "blank",
        "call_incoming",
        "call_ended",
        "phone_incoming",
        "phone_missed",
        "phone_connection",
        "ai_summary",
        "transcript_saved",
        "doorbell_ring",
        "door_unlock",
        "xplora_sos",
        "xplora_missed_call",
        "xplora_low_power",
        "xplora_power_off",
    ):
        automation_id, config = starter_config(starter)
        assert automation_id.startswith("chatassistant_")
        assert config["id"] == automation_id
        assert config["mode"] == "single"
        assert config["conditions"] == []
        assert config["actions"] == []
        assert config["alias"].startswith("ChatAssistant:")
        for trigger in config["triggers"]:
            assert trigger["trigger"] == "event"
            assert trigger["event_type"] in CHATASSISTANT_EVENTS

    _, missed_call = starter_config("xplora_missed_call")
    assert missed_call["triggers"] == [
        {
            "trigger": "event",
            "event_type": "xplora_watch_call",
            "event_data": {"missed": True},
        }
    ]
    assert detect_signatures(missed_call, set()) == ({"event"}, {"xplora_watch_call"})

    _, profile_config = starter_config("doorbell_ring", "front")
    assert profile_config["triggers"][0]["event_data"] == {
        "action": "ring",
        "profile_id": "front",
    }


async def test_every_starter_passes_home_assistant_validation(
    hass: HomeAssistant,
) -> None:
    """Home Assistant itself accepts every generated automation config."""
    for starter in (
        "blank",
        "call_incoming",
        "call_ended",
        "phone_incoming",
        "phone_missed",
        "phone_connection",
        "ai_summary",
        "transcript_saved",
        "doorbell_ring",
        "door_unlock",
        "xplora_sos",
        "xplora_missed_call",
        "xplora_low_power",
        "xplora_power_off",
    ):
        automation_id, config = starter_config(starter)
        assert await async_validate_config_item(hass, automation_id, config)


async def test_automation_websocket_list_and_mark(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """The tab sees exact use and can mark only real automation entities."""
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": [
                {
                    "id": "chatassistant_event",
                    "alias": "Benachrichtigung bei ChatAssistant-Anruf",
                    "triggers": [
                        {
                            "trigger": "event",
                            "event_type": "chatassistant_call_event",
                            "event_data": {"action": "incoming_call"},
                        }
                    ],
                    "conditions": [],
                    "actions": [],
                },
                {
                    "id": "name_only_false_positive",
                    "alias": "ChatAssistant Erinnerungsnotiz",
                    "triggers": [
                        {
                            "trigger": "event",
                            "event_type": "unrelated_event",
                        }
                    ],
                    "conditions": [],
                    "actions": [],
                },
            ]
        },
    )
    await _setup(hass)
    entity_registry = er.async_get(hass)
    entity_id = entity_registry.async_get_entity_id(
        "automation", "automation", "chatassistant_event"
    )
    assert entity_id is not None

    ws = await hass_ws_client()
    await ws.send_json({"id": 1, "type": "chatassistant/automations/list"})
    result = await ws.receive_json()
    assert result["success"]
    automations = result["result"]["automations"]
    found = next(item for item in automations if item["id"] == "chatassistant_event")
    assert "event" in found["matched_by"]
    assert "chatassistant_call_event" in found["matched_items"]
    assert all(
        item["id"] != "name_only_false_positive" for item in automations
    )

    await ws.send_json(
        {
            "id": 2,
            "type": "chatassistant/automations/mark",
            "entity_id": entity_id,
            "marked": True,
        }
    )
    mark_result = await ws.receive_json()
    assert mark_result["success"]
    assert mark_result["result"]["marked"]

    await ws.send_json({"id": 3, "type": "chatassistant/automations/list"})
    refreshed = (await ws.receive_json())["result"]["automations"]
    marked = next(
        item for item in refreshed if item["id"] == "chatassistant_event"
    )
    assert marked["marked"]
    assert {"label", "category"}.issubset(marked["matched_by"])

    await ws.send_json(
        {
            "id": 4,
            "type": "chatassistant/automations/prepare",
            "starter": "doorbell_ring",
            "profile_id": "front",
        }
    )
    prepared = (await ws.receive_json())["result"]
    assert prepared["config"]["triggers"][0]["event_data"]["profile_id"] == "front"
