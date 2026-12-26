"""Outage warnings survive unreadable stores, reloads and lost connections."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from test_babyphone import command
from test_babyphone_restart import Home
from test_live_transcripts import _card

from custom_components.chatassistant import babyphone
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError


@pytest.fixture
async def home(hass: HomeAssistant, hass_ws_client: Any) -> Home:
    result = Home(hass, hass_ws_client)
    await result.open()
    return result


async def reload(home: Home) -> None:
    assert await home.hass.config_entries.async_reload(home.entry.entry_id)
    await home.hass.async_block_till_done()


async def own_phone(home: Home, *, select: bool = True) -> AsyncMock:
    """The viewer's account owns a phone in the app, chosen on the card only."""
    await command(home.cam, "stop", token=home.token)
    owner = home.manager.get_station("viewer").user_id
    send = AsyncMock()
    home.hass.data["mobile_app"] = {
        "config_entries": {
            "mine": SimpleNamespace(
                data={"device_name": "mine", "device_id": "mine", "user_id": owner}
            )
        },
        "notify": SimpleNamespace(
            registered_targets={"mobile_app_mine": "mine"}, async_send_message=send
        ),
    }
    assert await command(home.cam, "start", token="token", targets=["viewer"])
    assert await command(home.cam, "ready", token="token")
    assert await command(home.viewer, "watch", source="cam", token="token")
    if select:
        assert await command(
            home.viewer, "watch", source="cam", token="token", phone="mobile_app_mine"
        )
    await home.hass.async_block_till_done()
    return send


async def without_receivers(home: Home) -> babyphone.Babyphones:
    """Come back with empty memory while the receivers cannot be read."""
    manager = home.manager
    assert await home.hass.config_entries.async_unload(home.entry.entry_id)
    manager.babyphones = monitors = babyphone.Babyphones(manager)
    with patch.object(monitors.receivers, "async_load", side_effect=OSError("test")):
        assert await home.hass.config_entries.async_setup(home.entry.entry_id)
        await home.hass.async_block_till_done()
    assert (await monitors.receivers.async_load())["phones"]["cam"]
    return monitors


async def test_failed_end_reload(home: Home) -> None:
    """A final outage whose push fails during a reload is sent once it is back."""
    gate, entered = asyncio.Event(), asyncio.Event()

    async def delayed(call: ServiceCall) -> None:
        entered.set()
        await gate.wait()
        raise HomeAssistantError("test")

    home.hass.services.async_register("notify", "mobile_app_test", delayed)
    assert await command(home.cam, "stop", token=home.token, failed=True)
    await asyncio.wait_for(entered.wait(), 2)
    assert await home.hass.config_entries.async_unload(home.entry.entry_id)
    gate.set()
    await home.hass.async_block_till_done()
    home.hass.services.async_register("notify", "mobile_app_test", home.push)
    assert await home.hass.config_entries.async_setup(home.entry.entry_id)
    await home.later(1000)
    assert home.urgent == [True]


async def test_failed_end_new_monitor(home: Home) -> None:
    """A new monitor of the same sender owns the warnings after the reload."""
    m = home.monitors
    home.broken = True
    assert await command(home.cam, "stop", token=home.token, failed=True)
    await home.hass.async_block_till_done()
    assert await home.hass.config_entries.async_unload(home.entry.entry_id)
    await home.later(1000)
    assert "cam" in m._owed
    home.broken = False
    assert await home.hass.config_entries.async_setup(home.entry.entry_id)
    await home.hass.async_block_till_done()
    assert not m._owed
    assert await command(home.cam, "start", token="next", targets=["viewer"])
    await home.later(1000)
    assert not home.pushes


async def test_lapsed_warning_reload(home: Home) -> None:
    """A restored monitor reports its outage itself, and only once."""
    gate, entered = asyncio.Event(), asyncio.Event()

    async def delayed(call: ServiceCall) -> None:
        entered.set()
        await gate.wait()
        raise HomeAssistantError("test")

    m = home.monitors
    home.hass.services.async_register("notify", "mobile_app_test", delayed)
    m.disconnect("cam")
    m.stop("cam", True)
    await asyncio.wait_for(entered.wait(), 2)
    assert await home.hass.config_entries.async_unload(home.entry.entry_id)
    gate.set()
    await home.hass.async_block_till_done()
    assert "cam" in m._owed
    home.hass.services.async_register("notify", "mobile_app_test", home.push)
    assert await home.hass.config_entries.async_setup(home.entry.entry_id)
    await home.hass.async_block_till_done()
    assert "cam" in m._lapsed and not m._owed
    await home.later(1000)
    assert home.urgent == [True]


async def test_no_card_after_one_read_error(home: Home) -> None:
    """The failed sender sends nothing: the store is read again by itself."""
    m = home.monitors
    home.manager.unregister_station("cam")
    with patch.object(m.recovery, "async_load", side_effect=OSError("test")):
        await reload(home)
    assert (await m.recovery.async_load())["sessions"]["cam"]
    await home.later(20)
    await home.later(1000)
    assert home.urgent == [True]


async def test_reading_gives_up(home: Home) -> None:
    """A store that stays unreadable is left to the next card command."""
    m = home.monitors
    with patch.object(m.recovery, "async_load", side_effect=OSError("test")) as load:
        await reload(home)
        for _ in range(8):
            await home.later(200)
    assert load.call_count == 6
    assert m._unread and not m._reread
    assert await command(home.cam, "resume", token=home.token)


async def test_viewer_only(home: Home) -> None:
    """A phone chosen on the card is warned although the choice was unreadable."""
    send = await own_phone(home)
    await without_receivers(home)
    await home.started()
    await home.later(91)
    assert await command(home.viewer, "list", view="menu")
    await home.later(20)
    assert send.await_count == 1


async def test_offline_until_receivers_recovered(home: Home) -> None:
    send = await own_phone(home)
    m = await without_receivers(home)
    await home.started()
    await home.later(350)
    assert await command(home.viewer, "list", view="menu")
    assert m._phone_choices["cam"]
    await home.later(1000)
    assert send.await_count == 1


async def test_warning_after_receivers_return(home: Home) -> None:
    """Given up while nobody knew the phone, the warning follows the next read."""
    send = await own_phone(home)
    manager = home.manager
    assert await home.hass.config_entries.async_unload(home.entry.entry_id)
    manager.babyphones = m = babyphone.Babyphones(manager)
    with patch.object(m.receivers, "async_load", side_effect=OSError("test")):
        assert await home.hass.config_entries.async_setup(home.entry.entry_id)
        await home.hass.async_block_till_done()
        await home.started()
        for _ in range(12):
            await home.later(1000)
    session = m._current("cam")
    assert session and session.down and not session.outage
    assert not send.await_count
    assert await command(home.viewer, "list", view="menu")
    await home.hass.async_block_till_done()
    assert send.await_count == 1


async def test_unload_during_command_load(home: Home) -> None:
    """A read that ends after the unload revives nothing."""
    m = home.monitors
    with patch.object(m.recovery, "async_load", side_effect=OSError("test")):
        await reload(home)
    saved = await m.recovery.async_load()
    gate, entered = asyncio.Event(), asyncio.Event()

    async def slow() -> dict[str, Any]:
        entered.set()
        await gate.wait()
        return saved

    with patch.object(m.recovery, "async_load", slow):
        task = asyncio.create_task(
            home.cam.cmd("chatassistant/babyphone", station_id="cam", action="list")
        )
        await asyncio.wait_for(entered.wait(), 2)
        assert await home.hass.config_entries.async_unload(home.entry.entry_id)
        gate.set()
        response = await task
    assert not response["success"]
    assert not m.sessions and not m._lapsed and not m._detached


async def test_invalid_store(home: Home) -> None:
    """A damaged part is skipped, so the card keeps its intact session."""
    m = home.monitors
    saved = await m.recovery.async_load()
    for damaged in ({**saved, "failed": ["invalid"]}, ["invalid"]):
        with patch.object(m.recovery, "async_load", return_value=damaged):
            await reload(home)
        assert not m._unread
    with patch.object(
        m.recovery, "async_load", return_value={**saved, "failed": ["invalid"]}
    ):
        await reload(home)
    assert await command(home.cam, "resume", token=home.token)
    assert m._failed == {}


async def test_failed_select_changes_routing(home: Home) -> None:
    """A refused phone selection changes nothing in memory either."""
    send = await own_phone(home, select=False)
    manager = home.manager
    assert await home.hass.config_entries.async_unload(home.entry.entry_id)
    manager.babyphones = babyphone.Babyphones(manager)
    with patch.object(
        manager.babyphones.receivers, "async_load", side_effect=OSError("test")
    ):
        assert await home.hass.config_entries.async_setup(home.entry.entry_id)
        await home.hass.async_block_till_done()
        await home.started()
        assert await command(home.cam, "resume", token="token")
        assert await command(home.cam, "ready", token="token")
        assert await command(home.viewer, "resume", source="cam", token="token")
        response = await home.viewer.cmd(
            "chatassistant/babyphone",
            station_id="viewer",
            action="watch",
            source="cam",
            token="token",
            phone="mobile_app_mine",
        )
        assert not response["success"]
        assert response["error"]["translation_key"] == "babyphone_unavailable"
        response = await home.cam.cmd(
            "chatassistant/babyphone",
            station_id="cam",
            action="list",
            view="settings",
            urgent=False,
        )
        assert not response["success"]
        assert manager.babyphones.urgent
        home.manager.unregister_station("cam")
        await home.later(35)
        assert not send.await_count, send.await_count


async def test_station_changed_during_retry(home: Home) -> None:
    """A connection replaced during the read may not act for the station."""
    m = home.monitors
    with patch.object(m.recovery, "async_load", side_effect=OSError("test")):
        await reload(home)
    saved = await m.recovery.async_load()
    gate, entered = asyncio.Event(), asyncio.Event()

    async def slow() -> dict[str, Any]:
        entered.set()
        await gate.wait()
        return saved

    with patch.object(m.recovery, "async_load", slow):
        task = asyncio.create_task(command(home.cam, "stop", token=home.token))
        await asyncio.wait_for(entered.wait(), 2)
        await _card(home.client, "cam", "replacement")
        gate.set()
        result = await task
    assert not result, result
    assert "cam" in m.sessions
