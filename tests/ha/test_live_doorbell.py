"""Fast doorbell overlays in ChatAssistant (v2.45.0)."""

from __future__ import annotations

from pathlib import Path
import re
from typing import Any

from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_live_transcripts import _card

from custom_components.chatassistant.const import (
    CONF_DOORBELL_CAMERA_ENTITY,
    CONF_DOORBELL_ENABLED,
    CONF_DOORBELL_IMAGE_ENTITY,
    CONF_DOORBELL_RING_ENTITY,
    CONF_DOORBELL_STREAM,
    CONF_DOORBELL_TIMEOUT,
    CONF_DOORBELL_UNLOCK_SCRIPT,
)
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.data_entry_flow import FlowResultType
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


async def test_doorbell_broadcast_replay_and_deduplication(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """All subscribed stations receive one event; late stations get replay."""
    hass.states.async_set(RING, "off")
    hass.states.async_set(CAMERA, "idle")
    hass.states.async_set(IMAGE, "2026-12-05T12:00:00+00:00")
    starts: list[str] = []

    async def start_stream(call: ServiceCall) -> None:
        entity_id = call.data.get("entity_id")
        if isinstance(entity_id, list):
            starts.extend(entity_id)
        elif entity_id:
            starts.append(str(entity_id))

    hass.services.async_register(
        "eufy_security", "start_p2p_livestream", start_stream
    )
    await _setup(hass)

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
    assert "doorbell" in flow["menu_options"]
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "doorbell"}
    )
    assert flow["step_id"] == "doorbell"
    result = await hass.config_entries.options.async_configure(
        flow["flow_id"],
        {
            CONF_DOORBELL_ENABLED: True,
            CONF_DOORBELL_RING_ENTITY: RING,
            CONF_DOORBELL_CAMERA_ENTITY: CAMERA,
            CONF_DOORBELL_IMAGE_ENTITY: IMAGE,
            CONF_DOORBELL_STREAM: "turklingel_eltern",
            CONF_DOORBELL_UNLOCK_SCRIPT: UNLOCK,
            CONF_DOORBELL_TIMEOUT: 45,
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_DOORBELL_UNLOCK_SCRIPT] == UNLOCK

    card = (
        Path(__file__).resolve().parents[2]
        / "custom_components/chatassistant/cards/chatassistant-card.js"
    )
    source = card.read_text(encoding="utf-8")
    assert "doorbell_incoming" in source
    assert "hass.callService('script', 'turn_on'" in source
    assert "{ entity_id: event.unlock_script }" in source
    assert re.search(r"confirmText: 'Tür öffnen'", source)
    assert "caLoadWebRtcCamera" in source
    assert "dock-doorbell-layer.compact" in source
    assert "switch.tasmota_shelly_tuersummer_mama" not in source
