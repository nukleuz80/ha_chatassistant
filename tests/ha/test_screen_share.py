from __future__ import annotations

from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_live_friends import _other_user_card
from test_live_reconnect import _setup, _start_p2p_call
from test_live_transcripts import DOMAIN, _card

from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType


async def test_screen_options(hass: HomeAssistant, hass_admin_user: Any) -> None:
    """Save defaults and custom settings without changing unrelated options."""
    entry = MockConfigEntry(domain=DOMAIN, options={"global_reachability": False})
    entry.add_to_hass(hass)
    flow = hass.config_entries.options
    defaults = {
        "local": True,
        "external": True,
        "access": "all",
        "users": [],
        "quality": "sharp",
        "audio": False,
    }
    custom = {
        "local": False,
        "external": True,
        "access": "selected",
        "users": [hass_admin_user.id],
        "quality": "smooth",
        "audio": True,
    }
    for previous, value in [(defaults, custom), (custom, defaults)]:
        menu = await flow.async_init(entry.entry_id)
        menu = await flow.async_configure(
            menu["flow_id"], {"next_step_id": "house"}
        )
        assert "screen_share" in menu["menu_options"]
        form = await flow.async_configure(
            menu["flow_id"], {"next_step_id": "screen_share"}
        )
        assert form["data_schema"]({}) == {**previous, "back": False}
        result = await flow.async_configure(form["flow_id"], value)
        assert result["type"] is FlowResultType.CREATE_ENTRY
        assert entry.options["screen_share"] == value
        assert not entry.options["global_reachability"]


async def test_screen_permissions(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
    hass_read_only_user: Any,
) -> None:
    """Only the authenticated station owner can request the configured grants."""
    await _setup(
        hass,
        screen_share={"access": "selected", "users": [hass_read_only_user.id]},
    )
    admin = await _card(hass_ws_client, "st_a", "A")
    user = await _other_user_card(
        hass, hass_ws_client, hass_read_only_access_token, "st_b"
    )
    command = "chatassistant/screen_share"
    assert not (await user.cmd(command, station_id="st_b"))["success"]
    await _start_p2p_call(admin, user)
    assert not (await admin.cmd(command, station_id="st_a"))["success"]
    assert not (await admin.cmd(command, station_id="st_b"))["success"]
    grant = await user.cmd(command, station_id="st_b")
    assert grant["result"] == {
        "enabled": True,
        "local": True,
        "external": False,
        "audio": False,
        "quality": "sharp",
    }


async def test_screen_admins(
    hass: HomeAssistant, hass_ws_client: Any, hass_read_only_access_token: str
) -> None:
    """Admin access and external policy also apply to conference guests."""
    await _setup(hass, screen_share={"access": "admins", "external": False})
    admin = await _card(hass_ws_client, "st_a", "A")
    user = await _other_user_card(
        hass, hass_ws_client, hass_read_only_access_token, "st_b"
    )
    await _start_p2p_call(admin, user)
    command = "chatassistant/screen_share"
    assert not (await user.cmd(command, station_id="st_b"))["success"]
    assert (await admin.cmd(command, station_id="st_a"))["success"]
    station = hass.data[DOMAIN]["session_manager"].get_station("st_a")
    station.current_peer_id = "remote_f_test"
    assert not (await admin.cmd(command, station_id="st_a"))["success"]
    station.conference_id = "friend:test"
    assert not (await admin.cmd(command, station_id="st_a"))["success"]


@pytest.mark.parametrize("enabled", [True, False])
async def test_screen_registration(
    hass: HomeAssistant, hass_ws_client: Any, enabled: bool
) -> None:
    """Distinguish disabled sharing from denied access without exposing users."""
    await _setup(
        hass,
        screen_share={
            "local": False,
            "external": enabled,
            "access": "selected",
            "users": [],
            "quality": "smooth",
            "audio": True,
        },
    )
    card = await _card(hass_ws_client, "st_a", "A")
    reg = await card.cmd("chatassistant/register", station_id="st_a", name="A")
    assert reg["result"]["screen_share"] == {
        "enabled": enabled,
        "local": False,
        "external": False,
        "quality": "smooth",
        "audio": False,
    }
