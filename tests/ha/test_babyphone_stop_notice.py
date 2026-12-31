"""A stop after an outage warning lifts that warning on the phones."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed
from test_babyphone_restart import Home
from test_live_transcripts import Card, _card

from homeassistant.core import HomeAssistant, ServiceCall

STOPPED = "Baby monitor was stopped. The outage warning no longer applies."


@pytest.fixture
async def home(hass: HomeAssistant, hass_ws_client: Any) -> Home:
    result = Home(hass, hass_ws_client)
    await result.open()
    return result


async def drop(home: Home) -> None:
    """The sender's browser loses its connection without a stop."""
    await home.cam.ws.close()
    await home.hass.async_block_till_done()


async def stop_again(home: Home, *, settle: bool = True) -> Card:
    """The card comes back on a new connection and sends its pending stop."""
    card = await _card(home.client, "cam", "Camera")
    response = await card.cmd(
        "chatassistant/babyphone", station_id="cam", action="stop", token=home.token
    )
    assert response["success"] and response["result"] is True
    if settle:
        await home.hass.async_block_till_done()
    return card


def messages(home: Home) -> list[str]:
    return [call.data["message"] for call in home.pushes]


async def test_stop_before_the_warning_sends_nothing(home: Home) -> None:
    await drop(home)
    await home.later(10)
    await stop_again(home)
    await home.later(1000)
    assert not home.pushes


async def test_stop_after_the_warning_sends_an_all_clear(home: Home) -> None:
    await drop(home)
    await home.later(40)
    assert home.urgent == [True]
    await stop_again(home)
    assert home.urgent == [True, False]
    assert messages(home)[-1] == STOPPED
    m = home.monitors
    assert not m.sessions and not m._failed and not m._lapsed
    await home.later(1000)
    assert home.urgent == [True, False]


async def test_late_stop_after_reload_lifts_the_failure(home: Home) -> None:
    """Options saved, then the connection drops and the deadline passes."""
    assert await home.hass.config_entries.async_reload(home.entry.entry_id)
    await home.hass.async_block_till_done()
    assert await home.monitors.recovery.async_load()
    await home.resume()
    await drop(home)
    await home.later(130)
    m = home.monitors
    assert "cam" in m._lapsed and "cam" in m._failed
    assert home.urgent == [True]
    await stop_again(home)
    assert not m._lapsed and not m._failed
    assert home.urgent == [True, False]
    assert messages(home)[-1] == STOPPED
    assert not (await m.recovery.async_load() or {}).get("failed")


async def test_stop_during_the_warning_lifts_it_afterwards(home: Home) -> None:
    gate, entered = asyncio.Event(), asyncio.Event()
    calls: list[ServiceCall] = []

    async def slow(call: ServiceCall) -> None:
        calls.append(call)
        if len(calls) == 1:
            entered.set()
            await gate.wait()

    home.hass.services.async_register("notify", "mobile_app_test", slow)
    await drop(home)
    home.now += timedelta(seconds=40)
    async_fire_time_changed(home.hass, home.now)
    await asyncio.wait_for(entered.wait(), 2)
    await stop_again(home, settle=False)
    assert len(calls) == 1
    gate.set()
    await home.hass.async_block_till_done()
    assert [call.data["message"] for call in calls][-1] == STOPPED
    assert len(calls) == 2


async def test_a_failure_keeps_its_warning(home: Home) -> None:
    await drop(home)
    await home.later(1000)
    assert home.urgent == [True]
    assert "cam" in home.monitors._failed
