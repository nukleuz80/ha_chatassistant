"""Version notice between connection partners in a real Home Assistant (v2.49.0).

Checked: the ping answer tells a friend our version, protocol and features;
the 5-minute check stores what a friend reports (and ignores junk), the
station list and the friend's online sensor show it; an older friend without
version fields stays unknown; a card reports its own version on register and
gets the integration's back; an incompatible protocol counts as critical.
"""
from __future__ import annotations

from typing import Any

from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_live_friends import B_URL, C_URL, KEY
from test_live_transcripts import DOMAIN, Card

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component


async def _setup(hass: HomeAssistant) -> MockConfigEntry:
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(
        domain=DOMAIN, data={}, options={"ai_summary": False}, unique_id=DOMAIN
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_versions_between_partners(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_client_no_auth: Any,
    aioclient_mock: Any,
) -> None:
    aioclient_mock.post(
        f"{B_URL}/api/chatassistant/remote_signal",
        json={
            "status": "ok",
            "availability": "online",
            "version": "2.47.3",
            "protocol": 1,
            "min_protocol": 1,
            "features": ["chat", "call_media", "<script>", "chat"],
        },
    )
    # A friend still on an older version answers without version fields
    aioclient_mock.post(f"{C_URL}/api/chatassistant/remote_signal", json={"status": "ok"})
    entry = await _setup(hass)
    manager = hass.data[DOMAIN]["session_manager"]
    own = manager.version
    assert own and own[0].isdigit(), own

    # Our ping answer carries the version
    friend_b = manager.friends.add("Bernd", B_URL, "b" * 40, None)
    friend_c = manager.friends.add("Carla", C_URL, "c" * 40, None)
    manager.sync_friend_stations()
    http = await hass_client_no_auth()
    ping = await (
        await http.post(
            "/api/chatassistant/remote_signal", json={"action": "ping"}, headers={KEY: "b" * 40}
        )
    ).json()
    assert ping["version"] == own and ping["protocol"] == 1 and ping["min_protocol"] == 1
    assert "chat" in ping["features"]

    # A card reports its version and learns the integration's
    card = Card(await hass_ws_client(), "st_a")
    reg = await card.cmd(
        "chatassistant/register", station_id="st_a", name="Flur", version="2.40.0", protocol=1
    )
    assert reg["success"], reg
    assert reg["result"]["integration"]["version"] == own
    assert manager.get_station("st_a").version == "2.40.0"
    bad = await card.cmd(
        "chatassistant/register", station_id="st_b", name="Küche", version="<b>x</b>"
    )
    assert bad["success"] and manager.get_station("st_b").version is None

    # The 5-minute check stores the friends' versions, cleaned
    await manager._async_ping_friends()
    await hass.async_block_till_done()
    b = manager.get_station(friend_b.station_id)
    assert b.version == "2.47.3" and b.protocol == 1
    assert b.features == ["chat", "call_media"]
    c = manager.get_station(friend_c.station_id)
    assert c.online and c.version is None and c.features is None

    listed = {s["station_id"]: s for s in manager.list_stations()}
    assert listed[friend_b.station_id]["version"] == "2.47.3"
    assert listed["st_a"]["version"] == "2.40.0"

    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id(
        "binary_sensor", DOMAIN, f"{entry.entry_id}_friend_{friend_b.friend_id}"
    )
    attrs = hass.states.get(entity_id).attributes
    assert attrs["version"] == "2.47.3"
    # Features are missing over there: a warning, not critical
    assert attrs["version_status"] == "warn", attrs
    entity_c = registry.async_get_entity_id(
        "binary_sensor", DOMAIN, f"{entry.entry_id}_friend_{friend_c.friend_id}"
    )
    assert hass.states.get(entity_c).attributes["version_status"] == "unknown"

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


def test_compat_levels() -> None:
    from pathlib import Path
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from custom_components.chatassistant.const import PARTNER_FEATURES
    from custom_components.chatassistant.versioning import (
        compat_level,
        peer_version_info,
    )

    full = list(PARTNER_FEATURES)
    assert compat_level({"version": None}, "2.49.0") == "unknown"
    assert compat_level({"version": "2.49.0", "features": full}, "2.49.0") == "same"
    assert compat_level({"version": "2.49.1", "features": full}, "2.49.0") == "info"
    assert compat_level({"version": "2.49.1", "features": ["chat"]}, "2.49.0") == "warn"
    assert compat_level({"version": "3.0.0", "protocol": 2, "min_protocol": 2}, "2.49.0") == "critical"
    info = peer_version_info({"version": "2.0.0-beta.3", "protocol": True, "features": "x"})
    assert info == {"version": "2.0.0-beta.3", "protocol": None, "min_protocol": None, "features": None}
