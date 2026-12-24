"""Per-user mutes (contacts & chats) and house conference host controls (v2.35.5)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock

import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)
from test_live_quiet import Phones
from test_live_transcripts import DOMAIN, Card, _card

from custom_components.chatassistant.models import StationInfo
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

pytestmark = pytest.mark.usefixtures("german")


async def _setup(hass: HomeAssistant, **options: Any) -> MockConfigEntry:
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={"ai_summary": False, **options},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_per_user_contact_and_chat_mutes_expire_and_persist(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: Any,
    freezer: Any,
) -> None:
    """Mutes are scoped per user, mark messenger chats, and expire on schedule."""
    entry = await _setup(hass)
    hub = hass.data[DOMAIN]["messenger_hub"]
    stop_mod = AsyncMock()

    @dataclass
    class _ChatMod:
        key: str = "fake"
        name: str = "Fake"
        enabled: bool = True
        connected: bool = True
        async_stop: Any = stop_mod

        async def async_list_chats(self, limit: int = 50) -> list[dict[str, Any]]:
            return [{"module": "fake", "id": "room_1", "name": "Familie", "last_ts": "2026-12-04T10:00:00Z"}]

    hub.modules["fake"] = _ChatMod()

    card_admin = await _card(hass_ws_client, "st_a", "Flur")
    card_user = Card(await hass_ws_client(hass, hass_read_only_access_token), "st_b")
    reg_u = await card_user.cmd("chatassistant/register", station_id="st_b", name="Tablet B")
    assert reg_u["success"] and reg_u["result"]["mutes"] == {"contacts": {}, "chats": {}}

    # Admin mutes contact st_friend for 8h and chat fake:room_1 for 1w
    res1 = await card_admin.cmd(
        "chatassistant/mutes/set",
        kind="contacts",
        target="st_friend",
        duration="8h",
    )
    assert res1["success"] and "st_friend" in res1["result"]["contacts"]

    res2 = await card_admin.cmd(
        "chatassistant/mutes/set",
        kind="chats",
        target="fake:room_1",
        duration="1w",
    )
    assert res2["success"] and "fake:room_1" in res2["result"]["chats"]

    # Non-admin user stays unaffected
    listed_user = await card_user.cmd("chatassistant/mutes/list")
    assert listed_user["result"] == {"contacts": {}, "chats": {}}

    # Messenger chats payload marks muted chat for admin
    chats = await card_admin.cmd("chatassistant/messenger/chats")
    assert chats["success"]
    row = chats["result"]["chats"][0]
    assert row["ca_muted"] is True and row["muted"] is True

    # Contact mute expires after 8h + 1min while 1w chat mute stays
    freezer.tick(timedelta(hours=8, minutes=1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    after_8h = await card_admin.cmd("chatassistant/mutes/list")
    assert "st_friend" not in after_8h["result"]["contacts"]
    assert "fake:room_1" in after_8h["result"]["chats"]

    # Manual off clears the 1w mute
    cleared = await card_admin.cmd(
        "chatassistant/mutes/set",
        kind="chats",
        target="fake:room_1",
        duration="off",
    )
    assert "fake:room_1" not in cleared["result"]["chats"]

    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_muted_contact_silences_incoming_push(
    hass: HomeAssistant,
    hass_admin_user: Any,
) -> None:
    """Incoming call push is marked silent when caller is muted by that user."""
    entry = await _setup(hass)
    phones = Phones(hass)
    phones.add("Admin Handy", "mobile_app_admin_handy", hass_admin_user.id, "iOS")
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "push_targets": ["mobile_app_admin_handy"]}
    )
    await hass.async_block_till_done()

    manager = hass.data[DOMAIN]["session_manager"]
    manager.register_station("st_recv", "Handy", None, user_id=hass_admin_user.id)
    manager._stations["st_caller"] = StationInfo("st_caller", "Nervensäge", current_peer_id="st_recv")

    manager.user_mutes.set_mute(hass_admin_user.id, "contacts", "st_caller", "always")
    manager.push.incoming_call("st_caller", "Nervensäge", "Wohnung", "audio", {"st_recv"})
    await hass.async_block_till_done()

    (push,) = phones.pushes()
    assert push["data"]["push"] == {"sound": "none", "interruption-level": "passive"}
    assert push["data"]["channel"] == "ChatAssistant lautlos"

    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_conference_host_and_mute_all_others(
    hass: HomeAssistant,
    hass_ws_client: Any,
) -> None:
    """Host of a house conference can mute all others; host transfers on leave."""
    entry = await _setup(hass)
    host_card = await _card(hass_ws_client, "st_host", "Wohnzimmer")
    guest_card = await _card(hass_ws_client, "st_guest", "Küche")

    j1 = await host_card.cmd("chatassistant/conference_join", station_id="st_host", conference_id="hauskonferenz")
    assert j1["success"] and j1["result"]["is_host"] is True

    j2 = await guest_card.cmd("chatassistant/conference_join", station_id="st_guest", conference_id="hauskonferenz")
    assert j2["success"] and j2["result"]["is_host"] is False

    # Guest cannot mute all others
    denied = await guest_card.cmd("chatassistant/conference/mute_all", station_id="st_guest")
    assert not denied["success"] and denied["error"]["code"] == "not_host"

    # Host mutes all others -> guest receives conference_force_mute, host does not
    ok = await host_card.cmd("chatassistant/conference/mute_all", station_id="st_host")
    assert ok["success"] and ok["result"]["muted_count"] == 1

    await guest_card.drain()
    await host_card.drain()
    forced = guest_card.of("conference_force_mute")
    assert len(forced) == 1 and "Wohnzimmer" in forced[0]["by"]
    assert host_card.of("conference_force_mute") == []

    # When host leaves, remaining guest becomes host
    leave = await host_card.cmd("chatassistant/conference_leave", station_id="st_host")
    assert leave["success"]
    await guest_card.drain()
    states = guest_card.of("conference_state_updated")
    assert any(s.get("host_id") == "st_guest" for s in states)

    # New host can mute others cleanly
    ok2 = await guest_card.cmd("chatassistant/conference/mute_all", station_id="st_guest")
    assert ok2["success"] and ok2["result"]["muted_count"] == 0
    left = await guest_card.cmd("chatassistant/conference_leave", station_id="st_guest")
    assert left["success"]

    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
