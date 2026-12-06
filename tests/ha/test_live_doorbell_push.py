"""Doorbell push to Companion-app phones (v2.56.0)."""

from __future__ import annotations

from typing import Any

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.chatassistant.const import CONF_DOORBELL_PROFILES
from homeassistant.core import HomeAssistant, ServiceCall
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
