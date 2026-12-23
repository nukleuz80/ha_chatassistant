"""One device keeps one station id (#556)."""

from __future__ import annotations

from datetime import timedelta
import time
from typing import Any

import pytest
from test_live_reconnect import _setup
from test_live_transcripts import Card

from homeassistant.auth.models import TOKEN_TYPE_LONG_LIVED_ACCESS_TOKEN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

REGISTER = "chatassistant/register"


async def _register(
    client: Any, station_id: str, name: str = "iPhone", **data: Any
) -> dict[str, Any]:
    card = Card(client, station_id)
    reply = await card.cmd(REGISTER, station_id=station_id, name=name, **data)
    assert reply["success"], reply
    return reply["result"]


def _switches(hass: HomeAssistant, entry_id: str) -> set[str]:
    registry = er.async_get(hass)
    return {
        item.unique_id.split("_quiet_")[1]
        for item in er.async_entries_for_config_entry(registry, entry_id)
        if "_quiet_" in item.unique_id
    }


async def test_cleared_storage_keeps_the_station(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """A new random id of the same login leads back to the known station."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    first = await hass_ws_client()
    assert "adopt" not in await _register(first, "st_old", adopt=True)
    await first.close()
    await hass.async_block_till_done()
    manager.set_station_quiet("st_old", "always")

    second = await hass_ws_client()
    result = await _register(second, "st_new", adopt=True)
    assert result == {"success": True, "adopt": "st_old"}
    assert manager.get_station("st_new") is None
    again = await hass_ws_client()  # the card reloads with the known id
    assert "adopt" not in await _register(again, "st_old", adopt=True)
    assert set(manager.quiet.stations) == {"st_old"}
    assert manager.quiet.is_quiet("st_old")
    await hass.async_block_till_done()
    assert _switches(hass, entry.entry_id) == {"st_old"}
    assert "login" not in repr(manager.get_station("st_old").to_dict())


async def test_named_station_wins(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """Existing duplicates merge into the entry somebody named."""
    entry = await _setup(hass)
    quiet = entry.runtime_data.session_manager.quiet
    quiet.seen("st_named", "Kitchen", manual=True)
    assert "adopt" not in await _register(await hass_ws_client(), "st_auto", adopt=True)
    quiet.set("st_auto", "always")
    assert "adopt" not in await _register(await hass_ws_client(), "st_named", adopt=True)
    assert set(quiet.stations) == {"st_named"}
    assert quiet.stations["st_named"]["name"] == "Kitchen"
    assert quiet.is_quiet("st_named")
    # The other address of the same app finds it from now on.
    result = await _register(await hass_ws_client(), "st_auto", adopt=True)
    assert result["adopt"] == "st_named"


@pytest.mark.parametrize("reason", ["call", "babyphone", "resume", "old_card"])
async def test_never_adopts_a_busy_station(
    hass: HomeAssistant, hass_ws_client: Any, reason: str
) -> None:
    """A running call or baby monitor is not taken over, nor an old card confused."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    await _register(await hass_ws_client(), "st_old")
    data: dict[str, Any] = {"adopt": True}
    if reason == "call":
        manager.get_station("st_old").current_peer_id = "st_peer"
    elif reason == "babyphone":
        manager.babyphones.sessions["st_old"] = object()
    elif reason == "resume":
        data["resume"] = True
    else:
        data = {}
    result = await _register(await hass_ws_client(), "st_new", **data)
    manager.babyphones.sessions.clear()
    assert "adopt" not in result
    assert set(manager.quiet.stations) == {"st_old", "st_new"}


async def test_shared_tokens_do_not_identify_a_device(
    hass: HomeAssistant, hass_ws_client: Any, hass_admin_user: Any
) -> None:
    """Several wall panels can use one long-lived token."""
    entry = await _setup(hass)
    token = await hass.auth.async_create_refresh_token(
        hass_admin_user,
        client_name="Panels",
        token_type=TOKEN_TYPE_LONG_LIVED_ACCESS_TOKEN,
        access_token_expiration=timedelta(days=1),
    )
    access = hass.auth.async_create_access_token(token)
    for station_id in ("st_a", "st_b"):
        client = await hass_ws_client(hass, access)
        assert "adopt" not in await _register(client, station_id, adopt=True)
    stations = entry.runtime_data.session_manager.quiet.stations
    assert [stations[sid]["login"] for sid in ("st_a", "st_b")] == ["", ""]


async def test_unnamed_browsers_go_after_a_week(hass: HomeAssistant) -> None:
    """Named devices and quiet times stay for the full 30 days."""
    entry = await _setup(hass)
    quiet = entry.runtime_data.session_manager.quiet
    for station_id, manual, days in (
        ("st_fresh", False, 6),
        ("st_unnamed", False, 8),
        ("st_quiet", False, 8),
        ("st_named", True, 29),
        ("st_expired", True, 31),
    ):
        quiet.seen(station_id, "Browser", manual=manual)
        quiet.stations[station_id]["seen"] = time.time() - days * 86400
    quiet.set("st_quiet", "always")
    quiet.prune()
    assert set(quiet.stations) == {"st_fresh", "st_quiet", "st_named"}
