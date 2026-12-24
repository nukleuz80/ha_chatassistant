from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed
from test_babyphone import command
from test_babyphone_server import HIT, REGISTER, SOURCE, UP, send
from test_live_call_log import _setup
from test_live_transcripts import Card, _card

from custom_components.chatassistant.babyphone import Babyphones
from custom_components.chatassistant.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.chatassistant.flush_store import async_flush_all
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

LIST = "chatassistant/babyphone_stats/list"
CLEAR = "chatassistant/babyphone_stats/clear"
KEY = "chatassistant.babyphone_stats"


async def days(card: Card) -> dict[str, Any]:
    response = await card.cmd(LIST, station_id=card.station_id)
    assert response["success"], response
    return response["result"]["days"]


async def test_runtime(
    hass: HomeAssistant, hass_ws_client: Any, hass_storage: dict[str, Any], freezer: Any
) -> None:
    """A local midnight, interruption, HA restart and expiry each count once."""
    await hass.config.async_set_time_zone("Europe/Berlin")
    entry = await _setup(hass, call_log_enabled=False, call_log_days=14)
    manager = entry.runtime_data.session_manager
    cam = await _card(hass_ws_client, "cam", "Camera")
    freezer.move_to(datetime.fromisoformat("2026-03-28T23:59:53+01:00"))
    assert await command(cam, "start", token="private")
    assert not await days(cam)
    assert await command(cam, "ready", token="private")
    freezer.tick(12)
    result = (await cam.cmd(LIST, station_id="cam"))["result"]
    first = {"name": "Camera", "starts": 1, "seconds": 7, "alarms": {}, "failures": 0}
    assert result == {
        "retention_days": 14,
        "days": {
            "2026-03-28": {"cam": first},
            "2026-03-29": {"cam": {**first, "seconds": 5, "starts": 0}},
        },
    }
    manager.babyphones.disconnect("cam")
    freezer.tick(10)
    assert await command(cam, "resume", token="private")
    assert await command(cam, "ready", token="private")
    freezer.tick(9)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert hass_storage[KEY]["data"]["days"]["2026-03-29"]["cam"]["seconds"] == 14
    manager.babyphones = Babyphones(manager)
    freezer.tick(20)
    assert await hass.config_entries.async_setup(entry.entry_id)
    assert await command(cam, "resume", token="private")
    assert await command(cam, "ready", token="private")
    freezer.tick(13)
    manager.babyphones.disconnect("cam")
    freezer.tick(121)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert not manager.babyphones.sessions
    assert (await days(cam))["2026-03-29"]["cam"] == {
        **first,
        "seconds": 27,
        "starts": 0,
        "failures": 1,
    }
    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert diag["babyphone"]["stats"] == {
        "days": 2,
        "seconds": 34,
        "starts": 1,
        "failures": 1,
        "alarms": 0,
    }


@pytest.mark.parametrize(
    ("start", "hours"),
    [("2026-03-29T00:00:00+01:00", 23), ("2026-10-25T00:00:00+02:00", 25)],
)
async def test_dst_and_retention(
    hass: HomeAssistant, hass_ws_client: Any, freezer: Any, start: str, hours: int
) -> None:
    """Use real elapsed seconds across both DST transitions and prune all views."""
    await hass.config.async_set_time_zone("Europe/Berlin")
    entry = await _setup(hass, call_log_days=1)
    cam = await _card(hass_ws_client, "cam", "Camera")
    freezer.move_to(datetime.fromisoformat(start))
    assert await command(cam, "start", token="one")
    assert await command(cam, "ready", token="one")
    freezer.tick(timedelta(hours=hours, seconds=4))
    data = await days(cam)
    assert data[start[:10]]["cam"]["seconds"] == hours * 3600
    assert data[dt_util.now().date().isoformat()]["cam"]["seconds"] == 4
    freezer.tick(timedelta(days=2))
    entry.runtime_data.session_manager.babyphones._prune_stats(dt_util.utcnow())
    assert start[:10] not in await days(cam)
    assert await command(cam, "stop", token="one")
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_alarms_and_clear(
    hass: HomeAssistant, hass_ws_client: Any, hass_storage: dict[str, Any], freezer: Any
) -> None:
    """Count accepted notifications, independent of targets, and reset live time."""
    entry = await _setup(hass, call_log_days=0)
    cam = await _card(hass_ws_client, "cam", "Camera")
    viewer = await _card(hass_ws_client, "viewer", "Viewer")
    assert await command(
        cam,
        "start",
        token="secret",
        targets=["viewer"],
        detect=["baby", "dog", "cat", "custom"],
        profiles={"custom": {"classes": [17]}},
    )
    assert await command(cam, "ready", token="secret")
    hit = {"trigger": "yamnet", "score": 0.7, "seconds": 2, "token": "secret"}
    for profile in ("baby", "dog", "cat", "custom"):
        assert not await command(
            cam, "noise", profile=profile, **(hit | {"score": 0.01})
        )
        for _ in range(2):
            assert await command(cam, "noise", profile=profile, **hit)
    freezer.tick(32)
    day = dt_util.now().date().isoformat()
    expected = {
        day: {
            "cam": {
                "name": "Camera",
                "starts": 1,
                "seconds": 32,
                "failures": 0,
                "alarms": {"baby": 1, "dog": 1, "cat": 1, "custom": 1},
            }
        }
    }
    assert await days(viewer) == expected
    await async_flush_all(hass)
    assert hass_storage[KEY]["data"] == {"days": expected}
    diag = await entry.runtime_data.session_manager.babyphones.diagnostics()
    assert diag["stats"]["alarms"] == 4
    assert await command(viewer, "start", token="pending")
    assert (await viewer.cmd(CLEAR))["result"] == {"removed": 1}
    assert hass_storage[KEY]["data"] == {"days": {}}
    assert not await days(cam)
    assert await command(viewer, "stop", token="pending")
    freezer.tick(11)
    assert await command(cam, "stop", token="secret", failed=True)
    assert await command(cam, "start", token="denied")
    assert await command(cam, "stop", token="denied", failed=True)
    assert (await days(cam))[day]["cam"] == {
        "name": "Camera",
        "starts": 0,
        "seconds": 11,
        "failures": 2,
        "alarms": {},
    }


async def test_statistics_permissions(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
) -> None:
    """A grant covers only that session, and own history survives a stop."""
    entry = await _setup(hass, call_log_visibility="all")
    manager = entry.runtime_data.session_manager
    cam = await _card(hass_ws_client, "cam", "Camera")
    guest = await _card(
        lambda: hass_ws_client(access_token=hass_read_only_access_token),
        "guest",
        "Guest",
    )
    day = dt_util.now().date().isoformat()
    assert await command(cam, "start", token="first")
    assert await command(cam, "ready", token="first")
    assert (await guest.cmd(LIST, station_id="cam"))["error"]["code"] == "not_owner"
    assert (await guest.cmd(CLEAR))["error"]["code"] == "unauthorized"
    assert not await days(guest)
    assert await command(cam, "stop", token="first")
    assert await command(cam, "start", token="second", targets=["guest"])
    assert await command(cam, "ready", token="second")
    assert (await days(guest))[day]["cam"]["starts"] == 1
    assert (await days(cam))[day]["cam"]["starts"] == 2
    with patch.object(manager.get_station("guest"), "user_id", "changed"):
        assert not await days(guest)
    assert await command(guest, "watch", token="second", source="cam")
    assert await command(cam, "leave", token="second", peer="guest")
    assert not await days(guest)
    assert await command(cam, "stop", token="second")
    assert await command(guest, "start", token="own")
    assert await command(guest, "ready", token="own")
    assert await command(guest, "stop", token="own")
    assert set((await days(guest))[day]) == {"guest"}
    assert set((await days(cam))[day]) == {"guest", "cam"}
    await cam.cmd(CLEAR)
    assert not await days(guest)


async def test_server_usage(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_user: Any,
    hass_read_only_access_token: str,
    freezer: Any,
) -> None:
    """A socket reconnect and repeated status are not starts or failures."""
    await _setup(hass)
    app = Card(await hass_ws_client(), "")
    admin = await _card(hass_ws_client, "admin", "Tablet")
    viewer = await _card(
        lambda: hass_ws_client(access_token=hass_read_only_access_token),
        "viewer",
        "Viewer",
    )
    register = {
        **REGISTER,
        "targets": [{"station_id": "viewer", "user_id": hass_read_only_user.id}],
        "camera": "camera.test",
    }
    assert await send(app, register)
    await app.ws.close()
    await hass.async_block_till_done()
    app = Card(await hass_ws_client(), "")
    assert await send(app, register)
    assert await send(app, UP)
    assert await send(app, UP)
    assert await send(app, HIT)
    freezer.tick(15)
    assert await send(app, {**UP, "ready": False})
    freezer.tick(4)
    assert await send(app, UP)
    freezer.tick(3)
    await app.ws.close()
    await hass.async_block_till_done()
    freezer.tick(5)
    app = Card(await hass_ws_client(), "")
    assert await send(app, register)
    assert await send(app, UP)
    freezer.tick(7)
    with patch.object(
        hass_read_only_user.permissions, "check_entity", return_value=False
    ):
        assert not await days(viewer)
    day = dt_util.now().date().isoformat()
    expected = {
        day: {
            SOURCE: {
                "name": SOURCE,
                "starts": 1,
                "seconds": 25,
                "failures": 0,
                "alarms": {"baby": 1},
            }
        }
    }
    assert await days(viewer) == expected
    assert await send(app, {"action": "stop"})
    assert not await days(viewer)
    assert await days(admin) == expected


async def test_stats_storage_error(
    hass: HomeAssistant, hass_ws_client: Any, caplog: pytest.LogCaptureFixture
) -> None:
    """A read failure must neither break monitoring nor overwrite the store."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    cam = await _card(hass_ws_client, "cam", "Camera")
    assert await hass.config_entries.async_unload(entry.entry_id)
    manager.babyphones = monitors = Babyphones(manager)
    store = monitors.stats._store
    with patch.object(store, "async_load", side_effect=OSError("sensitive")):
        assert await hass.config_entries.async_setup(entry.entry_id)
        assert await command(cam, "start", token="new")
        assert await command(cam, "ready", token="new")
        assert await command(cam, "stop", token="new")
    assert "statistics unavailable (OSError)" in caplog.text
    assert "sensitive" not in caplog.text
    assert not await store.async_load()
