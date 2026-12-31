"""Online sensors per friend in a real Home Assistant (v2.20.0).

Checked: a shared friend gets an enabled connectivity sensor that follows the
5-minute check, a personal friend's sensor starts disabled, renaming changes
the name, removing the friend removes the entity and its registry entry.
"""
from __future__ import annotations

from typing import Any

from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

DOMAIN = "chatassistant"
B_URL = "https://home-b.example"
C_URL = "https://home-c.example"


def _entity(hass: HomeAssistant, entry: MockConfigEntry, friend_id: str) -> er.RegistryEntry | None:
    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id("binary_sensor", DOMAIN, f"{entry.entry_id}_friend_{friend_id}")
    return registry.async_get(entity_id) if entity_id else None


async def test_friend_online_sensors(hass: HomeAssistant, hass_ws_client: Any, aioclient_mock: Any) -> None:
    aioclient_mock.post(f"{B_URL}/api/chatassistant/remote_signal", json={"status": "ok"})
    aioclient_mock.post(f"{C_URL}/api/chatassistant/remote_signal", json={"status": "ok"})
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(domain=DOMAIN, data={}, options={"ai_summary": False}, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    manager = hass.data[DOMAIN]["session_manager"]

    devices = dr.async_get(hass)
    (hub,) = dr.async_entries_for_config_entry(devices, entry.entry_id)
    assert hub.identifiers == {(DOMAIN, entry.entry_id)}

    shared = manager.friends.add("Stefan", B_URL, "s" * 40, None)
    personal = manager.friends.add("Oma", C_URL, "p" * 40, "some-user")
    room = manager.friends.add_room("Raum", "abcdefghijkl", None)
    manager.sync_friend_stations()
    await hass.async_block_till_done()

    reg = _entity(hass, entry, shared.friend_id)
    assert reg is not None and reg.disabled_by is None, reg
    assert reg.device_id == hub.id
    assert dr.async_entries_for_config_entry(devices, entry.entry_id) == [hub]
    assert reg.original_device_class == "connectivity" or reg.device_class is None
    state = hass.states.get(reg.entity_id)
    assert state is not None and state.state == STATE_UNAVAILABLE, state

    other = _entity(hass, entry, personal.friend_id)
    assert other is not None and other.disabled_by is er.RegistryEntryDisabler.INTEGRATION, other
    assert _entity(hass, entry, room.friend_id) is None  # room friends have no online state

    # The periodic check reaches the friend
    await manager._async_ping_friends()
    await hass.async_block_till_done()
    state = hass.states.get(reg.entity_id)
    assert state.state == "on" and state.attributes["last_seen"], state
    assert state.attributes["friendly_name"].endswith("Stefan online"), state.attributes
    assert state.attributes["shared"] is True and state.attributes["in_call"] is False
    assert "url" not in state.attributes and "secret" not in state.attributes

    manager.update_friend(personal, shared=True)
    await hass.async_block_till_done()
    assert _entity(hass, entry, personal.friend_id) == other
    assert hass.states.get(other.entity_id) is None

    manager.update_friend(shared, "Stefan B.", None)
    await hass.async_block_till_done()
    assert hass.states.get(reg.entity_id).attributes["friendly_name"].endswith("Stefan B. online")

    manager._forget_friend(shared)
    await hass.async_block_till_done()
    assert hass.states.get(reg.entity_id) is None
    assert _entity(hass, entry, shared.friend_id) is None
    assert dr.async_entries_for_config_entry(devices, entry.entry_id) == [hub]

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_share_keeps_enabled_sensor(hass: HomeAssistant) -> None:
    """Keep an opted-in sensor and refresh it without exposing past activity."""
    from test_live_call_log import _setup

    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    friend = manager.friends.add("Peer", B_URL, "p" * 40, "owner")
    registry = er.async_get(hass)
    existing = registry.async_get_or_create(
        "binary_sensor",
        DOMAIN,
        f"{entry.entry_id}_friend_{friend.friend_id}",
        config_entry=entry,
        suggested_object_id="custom_online",
    )
    manager.sync_friend_stations()
    station = manager.get_station(friend.station_id)
    station.online = True
    station.last_seen = 100
    manager.friends.touch(friend)
    manager.broadcast_station_list()
    await hass.async_block_till_done()
    before = hass.states.get(existing.entity_id)
    assert before.attributes["last_talked"] and before.attributes["last_seen"]
    assert before.attributes["shared"] is False
    manager.update_friend(friend, shared=True)
    await hass.async_block_till_done()
    assert _entity(hass, entry, friend.friend_id).id == existing.id
    after = hass.states.get(existing.entity_id)
    assert after.state == "on" and after.attributes["shared"] is True
    assert after.attributes["last_talked"] is None
    assert after.attributes["last_seen"] is None
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_friend_url_repair(hass: HomeAssistant, aioclient_mock: Any) -> None:
    """Only HA peers need a return address. Clear the warning on recovery."""

    aioclient_mock.post(f"{B_URL}/api/chatassistant/remote_signal", json={"status": "ok"})
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(domain=DOMAIN, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    manager = entry.runtime_data.session_manager
    registry = ir.async_get(hass)
    key = "friend_external_url"
    hass.config.external_url = None
    manager.friends.add_room("Room", "abcdefghijkl", None)
    manager.sync_friend_stations()
    assert registry.async_get_issue(DOMAIN, key) is None

    friend = manager.friends.add("Peer", B_URL, "s" * 40, None)
    manager.sync_friend_stations()
    issue = registry.async_get_issue(DOMAIN, key)
    assert issue and issue.translation_key == key
    assert not issue.translation_placeholders and not issue.data

    hass.config.external_url = "https://home-a.example"
    await manager._async_ping_friends(dt_util.utcnow())
    assert registry.async_get_issue(DOMAIN, key) is None
    manager.my_nabu_url = "invalid"
    await manager._async_ping_friends(dt_util.utcnow())
    assert registry.async_get_issue(DOMAIN, key)
    manager._forget_friend(friend)
    assert registry.async_get_issue(DOMAIN, key) is None

    manager.friends.add("Peer", B_URL, "s" * 40, None)
    manager.sync_friend_stations()
    await hass.async_block_till_done()
    assert registry.async_get_issue(DOMAIN, key)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert registry.async_get_issue(DOMAIN, key) is None
