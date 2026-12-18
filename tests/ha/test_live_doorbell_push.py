"""Doorbell push to Companion-app phones (v2.56.0)."""

from __future__ import annotations

from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.chatassistant.const import CONF_DOORBELL_PROFILES
from custom_components.chatassistant.logbook import async_describe_events
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.setup import async_setup_component

DOMAIN = "chatassistant"
RING = "binary_sensor.turklingel_eltern_ringing"
CAMERA = "camera.turklingel_eltern"
IMAGE = "image.turklingel_eltern_event_image"
UNLOCK = "script.tursummer_mama_oeffnen"


def _profile(unlock: bool) -> dict[str, Any]:
    return {
        "id": "doorbell_primary",
        "enabled": True,
        "name": "Türklingel Eltern",
        "adapter": "generic",
        "trigger": {"entity_id": RING, "kind": "binary_sensor", "state": "on"},
        "poster": {"image_entity": IMAGE},
        "live": {"camera_entity": CAMERA},
        "actions": {"unlock_script": UNLOCK},
        "presentation": {"timeout_s": 45},
        "push": {"targets": ["notify.mobile_app_iphonejb", "evil"], "unlock": unlock},
    }


async def _setup(hass: HomeAssistant, unlock: bool) -> tuple[list, list]:
    assert await async_setup_component(hass, "http", {})
    pushes: list[ServiceCall] = []
    scripts: list[ServiceCall] = []
    hass.services.async_register("notify", "mobile_app_iphonejb", pushes.append)
    hass.services.async_register("script", "turn_on", scripts.append)
    hass.states.async_set(RING, "off")
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={"ai_summary": False, CONF_DOORBELL_PROFILES: [_profile(unlock)]},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return pushes, scripts


async def test_ring_sends_push_with_picture_and_camera(hass: HomeAssistant) -> None:
    """One time-sensitive push with event picture; no door button by default."""
    pushes, scripts = await _setup(hass, unlock=False)
    hass.states.async_set(RING, "on")
    await hass.async_block_till_done()
    assert len(pushes) == 1
    data = pushes[0].data
    assert data["title"] == "Türklingel Eltern"
    assert data["data"]["image"] == f"/api/image_proxy/{IMAGE}"
    assert data["data"]["entity_id"] == CAMERA
    assert data["data"]["push"]["interruption-level"] == "time-sensitive"
    assert [a["title"] for a in data["data"]["actions"]] == ["Ansehen"]
    # Without the opt-in, a forged action never opens the door
    hass.bus.async_fire(
        "mobile_app_notification_action", {"action": "CA_DOOR_UNLOCK_doorbell_primary"}
    )
    await hass.async_block_till_done()
    assert scripts == []


async def test_push_unlock_only_while_ringing(hass: HomeAssistant) -> None:
    """The door button needs the opt-in and an active ring."""
    pushes, scripts = await _setup(hass, unlock=True)
    hass.bus.async_fire(
        "mobile_app_notification_action", {"action": "CA_DOOR_UNLOCK_doorbell_primary"}
    )
    await hass.async_block_till_done()
    assert scripts == []
    hass.states.async_set(RING, "on")
    await hass.async_block_till_done()
    door = pushes[0].data["data"]["actions"][1]
    assert door["authenticationRequired"] is True
    hass.bus.async_fire("mobile_app_notification_action", {"action": door["action"]})
    await hass.async_block_till_done()
    assert [c.data["entity_id"] for c in scripts] == [UNLOCK]


async def test_ring_and_push_land_in_logbook(hass: HomeAssistant) -> None:
    """C9: every ring and push result leaves a traceable bus event."""
    events: list[dict[str, Any]] = []
    hass.bus.async_listen(
        "chatassistant_doorbell_event", callback(lambda e: events.append(dict(e.data)))
    )
    await _setup(hass, unlock=False)
    hass.states.async_set(RING, "on")
    await hass.async_block_till_done()
    ring = next(e for e in events if e["action"] == "ring")
    assert ring["stations"] == 0
    assert ring["push_targets"] == ["mobile_app_iphonejb"]
    push = [e for e in events if e["action"] == "push"]
    assert push[0]["ring_id"] == ring["ring_id"]
    assert [(e["target"], e["result"]) for e in push] == [
        ("mobile_app_iphonejb", "sent")
    ]

    described: dict[str, Any] = {}
    async_describe_events(
        hass, lambda domain, event, fn: described.setdefault(event, fn)
    )
    describe = described["chatassistant_doorbell_event"]

    class _Ev:
        def __init__(self, data: dict[str, Any]) -> None:
            self.data = data

    text = describe(_Ev(ring))["message"]
    assert "0" in text and "mobile_app_iphonejb" in text
    assert "mobile_app_iphonejb" in describe(_Ev(push[0]))["message"]


async def test_test_doorbell_service(hass: HomeAssistant) -> None:
    """C9: test ring pushes "(Test)" but never fires the real ring action."""
    events: list[dict[str, Any]] = []
    hass.bus.async_listen(
        "chatassistant_doorbell_event", callback(lambda e: events.append(dict(e.data)))
    )
    pushes, _ = await _setup(hass, unlock=False)
    result = await hass.services.async_call(
        DOMAIN, "test_doorbell", {}, blocking=True, return_response=True
    )
    await hass.async_block_till_done()
    assert result["profile"] == "doorbell_primary"
    assert result["stations"] == 0
    assert result["push"][0]["result"] == "sent"
    assert len(pushes) == 1
    assert pushes[0].data["title"].endswith("(Test)")
    assert [e["action"] for e in events] == ["test_ring", "push"]

    await hass.services.async_call(
        DOMAIN, "test_doorbell", {"push": False}, blocking=True
    )
    assert len(pushes) == 1

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "test_doorbell", {"profile_id": "nope"}, blocking=True
        )
