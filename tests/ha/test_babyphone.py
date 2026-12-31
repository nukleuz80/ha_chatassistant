"""Local monitor service and authenticated signaling."""

from __future__ import annotations

from datetime import timedelta
from time import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

import numpy as np
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)
from test_live_call_log import _setup
from test_live_transcripts import Card, _card
import voluptuous as vol

from custom_components.chatassistant import babyphone, babyphone_review
from custom_components.chatassistant.binary_sensor import BabyphoneSensor
from custom_components.chatassistant.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.chatassistant.push import PhoneTarget
from homeassistant.auth.permissions.const import POLICY_CONTROL, POLICY_READ
from homeassistant.components.media_player.const import MediaPlayerEntityFeature
from homeassistant.const import EVENT_CALL_SERVICE
from homeassistant.core import (
    Context,
    HomeAssistant,
    ServiceCall,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import ServiceValidationError, Unauthorized
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

WS = "chatassistant/babyphone"


async def command(card: Card, action: str, **data: Any) -> Any:
    response = await card.cmd(WS, station_id=card.station_id, action=action, **data)
    assert response["success"], response
    return response["result"]


async def test_monitor(hass: HomeAssistant, hass_ws_client: Any) -> None:
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    active = BabyphoneSensor(manager, entry.entry_id, "babyphone_active")
    sound = BabyphoneSensor(manager, entry.entry_id, "babyphone_noise")
    a, b, c, d = [
        await _card(hass_ws_client, key, key)
        for key in ("st_a", "st_b", "st_c", "st_d")
    ]
    calls = []
    for domain, service in (
        ("notify", "mobile_app_test"),
        ("notify", "alexa_media_test"),
        ("xplora_watch", "send_message"),
    ):
        hass.services.async_register(domain, service, calls.append)

    async def control(enabled: bool, **opts: Any) -> None:
        await hass.services.async_call(
            "chatassistant",
            "babyphone",
            dict(station_id="st_a", active=enabled, **opts),
            blocking=True,
        )

    # Only the picked devices may see it.
    assert await command(a, "list", view="settings", own_devices=False)
    with pytest.raises(ServiceValidationError):
        await control(True, targets=["absent"])
    with pytest.raises(ServiceValidationError):
        await control(True, targets=["st_a"])
    await control(
        True,
        targets=["st_b", "st_c"],
        phones=["mobile_app_test"],
        watch="sensor.test",
        echo=["media_player.test"],
    )
    with pytest.raises(ServiceValidationError):
        await control(True)
    await a.drain()
    start = a.of("babyphone")[-1]
    assert start["action"] == "start" and start["duration"] == 2
    assert start["cry_sensitivity"] == "medium" and start["cry_prefilter"] == "auto"
    token = start["token"]
    assert not active.is_on and not sound.is_on
    assert not await command(a, "noise", token=token)
    assert await command(a, "ready", token=token)
    assert active.is_on
    assert await command(b, "list") == {"st_a": token}
    assert await command(d, "list") == {}
    assert not await command(d, "watch", source="st_a", token=token)
    assert not (await d.cmd(WS, station_id="st_a", action="noise", token=token))[
        "success"
    ]
    assert await command(b, "watch", source="st_a", token=token)
    assert not await command(a, "offer", peer="st_b", token=token)
    assert await command(a, "offer", peer="st_b", token=token, sdp="offer")
    assert await command(b, "answer", source="st_a", token=token, sdp="answer")
    assert not await command(a, "offer", peer="st_d", token=token)
    with patch(
        "custom_components.chatassistant.babyphone.monotonic", side_effect=[1, 60, 61]
    ):
        for _ in range(3):
            assert await command(a, "noise", token=token)
    await hass.async_block_till_done()
    assert sound.is_on
    assert sound.extra_state_attributes == {"source": "level"}
    assert len(calls) == 6
    for card, count in ((b, 2), (c, 2), (d, 0)):
        await card.drain()
        assert sum(e["action"] == "alert" for e in card.of("babyphone")) == count
    manager.unregister_station("st_b")
    replacement = await _card(hass_ws_client, "st_b", "new")
    assert await command(replacement, "list") == {"st_a": token}
    for _ in range(2):
        assert await command(replacement, "watch", source="st_a", token=token)
        assert await command(replacement, "leave", source="st_a", token=token)
    with patch.object(manager.get_station("st_b"), "user_id", "other"):
        assert await command(replacement, "list") == {}
        assert not await command(replacement, "watch", source="st_a", token=token)
        assert not await command(a, "offer", peer="st_b", token=token, sdp="offer")
        manager.babyphones.disconnect("st_a")
        await replacement.drain()
        assert all(e["action"] != "offline" for e in replacement.of("babyphone"))
    await control(False)
    assert not active.is_on and not sound.is_on
    assert not await command(a, "ready", token=token)
    assert await command(a, "start", token="new")
    assert await command(a, "ready", token="new")
    assert await command(a, "noise", token="new")
    assert len(calls) == 6
    assert await command(a, "stop", token="new")


async def test_menu_folds_old_devices(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """Only connected, chosen and recognizable devices stay up front."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    a = await _card(hass_ws_client, "cam", "cam")
    for key, name, label, seen, manual in (
        ("old", "iPhone", "iPhone (Jan)", 10, False),
        ("new", "iPhone", "iPhone (Jan)", 20, False),
        ("test", "Linux-PC", "Linux-PC", 30, False),
        ("named", "Kitchen", "Kitchen", 5, True),
        ("picked", "Tablet", "Tablet", 1, False),
    ):
        manager.quiet.stations[key] = {
            "name": name,
            "label": label,
            "seen": time() - 1000 + seen,
            "manual": manual,
        }
    await command(a, "list", view="menu")
    owner = manager.get_station("cam").user_id
    manager.babyphones._accounts["picked"] = owner
    manager.babyphones._choices["cam"] = {
        "owner": owner,
        "targets": ["picked"],
        "owners": {"picked": owner},
    }
    menu = await command(a, "list", view="menu")
    assert [(s["station_id"], s["name"], s["current"]) for s in menu["stations"]] == [
        ("test", "Linux-PC", False),
        ("new", "iPhone (Jan)", True),
        ("old", "iPhone (Jan)", False),
        ("named", "Kitchen", True),
        ("picked", "Tablet", True),
    ]
    # Folded devices can still be granted access.
    assert await command(a, "start", token="t", targets=["test"])
    assert await command(a, "stop", token="t")


async def test_offline_receivers(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """A saved local grant survives both browser and server restarts."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    a, b, c = [
        await _card(hass_ws_client, key, key) for key in ("cam", "viewer", "other")
    ]
    manager.unregister_station("viewer")
    menu = await command(a, "list", view="menu")
    assert menu["stations"] == [
        {
            "station_id": "other",
            "name": manager.get_station("other").label,
            "online": True,
            "current": True,
        },
        {
            "station_id": "viewer",
            "name": manager.quiet.stations["viewer"]["label"],
            "online": False,
            "current": True,
        },
    ]
    assert not menu["targets"] and not menu["profiles"]
    with patch.object(manager.get_station("other"), "user_id", "changed"):
        result = await a.cmd(
            WS, station_id="cam", action="start", token="stale", targets=["other"]
        )
        assert not result["success"] and not manager.babyphones.sessions
    assert await command(
        a,
        "start",
        token="first",
        targets=["viewer"],
        detect=["baby", "dog"],
        profiles={"dog": {"targets": ["other"]}},
    )
    assert await command(a, "stop", token="first")
    manager.unregister_station("cam")
    manager.babyphones = babyphone.Babyphones(manager)
    a = await _card(hass_ws_client, "cam", "again")
    menu = await command(a, "list", view="menu")
    assert menu["detect"] == ["baby", "dog"]
    assert menu["targets"] == ["viewer"] and menu["profiles"] == {"dog": ["other"]}
    assert not (await command(c, "list", view="menu"))["targets"]
    with patch.object(manager.get_station("cam"), "user_id", "different"):
        assert not (await command(a, "list", view="menu"))["targets"]
    menu = await command(a, "list", view="menu")
    assert await command(
        a, "start", token="second", targets=menu["targets"] + ["other"]
    )
    assert await command(a, "ready", token="second")
    assert await command(c, "list", view="late") == {}
    b = await _card(hass_ws_client, "viewer", "back")
    args = {"source": "cam", "token": "second", "video": False}
    with patch.object(manager.get_station("viewer"), "user_id", "different"):
        assert await command(b, "list", view="late") == {}
        assert not await command(b, "watch", **args)
        assert (await command(a, "list", view="menu"))["targets"] == ["other"]
        assert await command(a, "noise", token="second")
        await b.drain()
        assert not b.of("babyphone")
    assert await command(b, "list", view="late") == {"cam": "second"}
    assert await command(b, "watch", **args) == {
        "critical": None,
        "push_actions": False,
        "phones": [],
    }
    await a.drain()
    assert a.of("babyphone")[-1]["action"] == "watch"
    assert await command(a, "offer", token="second", peer="viewer", sdp="offer")
    assert await command(b, "answer", **args, sdp="answer")
    manager.babyphones.sessions["cam"].cooldowns.clear()
    assert await command(a, "noise", token="second")
    await b.drain()
    assert b.of("babyphone")[-1]["action"] == "alert"
    assert await command(b, "leave", **args)
    assert await command(b, "list", view="late") == {}
    assert await command(a, "leave", peer="viewer", token="second")
    assert await command(a, "stop", token="second")
    assert (await command(a, "list", view="menu"))["targets"] == ["other"]
    assert await command(a, "start", token="empty", targets=[])
    assert await command(a, "stop", token="empty")
    assert not (await command(a, "list", view="menu"))["targets"]


async def test_legacy_offline_receiver(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """An old directory name alone must never authorize the next login."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    manager.quiet.seen("legacy", "Legacy")
    a = await _card(hass_ws_client, "cam", "A")
    assert await command(a, "start", token="live", targets=["legacy"])
    assert await command(a, "ready", token="live")
    b = await _card(hass_ws_client, "legacy", "B")
    assert await command(b, "list", view="late") == {}
    assert not await command(b, "watch", source="cam", token="live")
    await a.drain()
    request = a.of("babyphone")[-1]
    assert request["action"] == "confirm"
    args = {"peer": "legacy", "token": "live", "ticket": request["ticket"]}
    manager.unregister_station("legacy")
    await a.drain()
    assert a.of("babyphone")[-1] == {
        "event_type": "babyphone",
        "action": "cancel_confirm",
        **args,
    }
    b = await _card(hass_ws_client, "legacy", "B")
    assert await command(b, "list", view="late") == {}
    assert not await command(a, "watch", **args)
    request = a.of("babyphone")[-1]
    assert request["action"] == "confirm"
    args["ticket"] = request["ticket"]
    manager.babyphones.disconnect("cam")
    assert await command(a, "resume", token="live")
    assert await command(a, "ready", token="live")
    assert not await command(a, "watch", **args)
    request = [e for e in a.of("babyphone") if e["action"] == "confirm"][-1]
    assert request["ticket"] != args["ticket"]
    args["ticket"] = request["ticket"]
    with patch.object(manager.get_station("legacy"), "user_id", "different"):
        assert not await command(a, "watch", **args)
    assert await command(b, "list", view="late") == {}
    assert await command(a, "watch", **args)
    assert not await command(a, "watch", **args)
    await b.drain()
    assert b.of("babyphone")[-1]["action"] == "invite"
    assert await command(b, "watch", source="cam", token="live")
    assert await command(a, "stop", token="live")
    manager.unregister_station("legacy")
    assert (await command(a, "list", view="menu"))["targets"] == ["legacy"]
    assert await command(a, "start", token="again", targets=["legacy"])
    b = await _card(hass_ws_client, "legacy", "B")
    assert await command(b, "list", view="late") == {}
    assert await command(a, "ready", token="again")
    await b.drain()
    assert b.of("babyphone")[-1]["action"] == "invite"
    assert await command(a, "stop", token="again")


@pytest.mark.parametrize("register_again", [False, True])
async def test_monitor_resume(
    hass: HomeAssistant, hass_ws_client: Any, register_again: bool
) -> None:
    """Only the original sender may resume before the deadline."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    a = await _card(hass_ws_client, "st_a", "A")
    b = await _card(hass_ws_client, "st_b", "B")
    assert await command(a, "start", token="live", targets=["st_b"], duration=4)
    assert await command(a, "ready", token="live")
    # The receiver's start page learns about the monitor right away.
    await b.drain()
    event = b.of("babyphone")[-1]
    assert (event["action"], event["source"], event["token"]) == (
        "online",
        "st_a",
        "live",
    )
    if register_again:
        manager.unregister_station("st_a")
    else:
        manager.babyphones.disconnect("st_a")
    session = manager.babyphones.sessions["st_a"]
    expiry = session.pending
    assert expiry.when() - hass.loop.time() == pytest.approx(120, abs=1)
    assert not await command(b, "watch", source="st_a", token="live")
    assert b.of("babyphone")[-1]["action"] == "offline"
    assert not await command(b, "resume", token="live")
    assert not await command(b, "resume", source="st_a", token="live")
    if register_again:
        a = await _card(hass_ws_client, "st_a", "A")
    forged = await b.cmd(WS, station_id="st_a", action="resume", token="live")
    assert not forged["success"] and forged["error"]["code"] == "not_owner"
    stranger = await _card(hass_ws_client, "st_c", "C")
    assert not await command(stranger, "resume", source="st_a", token="live")
    with patch.object(manager.get_station("st_a"), "user_id", "other"):
        assert not await command(a, "resume", token="live")
        assert not await command(a, "ready", token="live")
    assert not await command(a, "resume", token="stale")
    assert not await command(a, "resume")
    assert not await command(a, "ready", token="live")
    assert await command(a, "resume", token="live")
    assert not await command(a, "resume", token="live")
    manager.babyphones.disconnect("st_a")
    assert session.pending is expiry
    assert not await command(a, "ready", token="live")
    assert await command(a, "resume", token="live")
    assert a.of("babyphone")[-1]["duration"] == 4
    assert await command(a, "ready", token="live")
    assert expiry.cancelled()
    assert not await command(a, "resume", token="live")
    await b.drain()
    assert b.of("babyphone")[-1]["action"] == "online"
    assert await command(b, "watch", source="st_a", token="live")
    with patch.object(babyphone, "RECONNECT_GRACE", 0):
        manager.unregister_station("st_a")
    await hass.async_block_till_done()
    await b.drain()
    assert not manager.babyphones.sessions
    assert b.of("babyphone")[-1]["action"] == "stop"
    a = await _card(hass_ws_client, "st_a", "A")
    assert await command(a, "stop", token="live")
    assert not await command(a, "resume", token="live")
    assert not await command(a, "start", source="st_a", token="live")
    assert not manager.babyphones.sessions


async def test_sleeping_viewer(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """Only a previous viewer with both identities can resume, without a timer."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    a, b, c = [
        await _card(hass_ws_client, key, name)
        for key, name in (("cam", "cam"), ("viewer", "Phone"), ("other", "other"))
    ]
    assert await command(a, "start", token="live", targets=["viewer", "other"])
    assert await command(a, "ready", token="live")
    session = manager.babyphones.sessions["cam"]
    args = {"source": "cam", "token": "live", "video": False}
    assert not await command(b, "resume", **args)
    assert await command(b, "watch", **args) == {
        "critical": None,
        "push_actions": False,
        "phones": [],
    }
    await a.drain()
    assert a.of("babyphone")[-1]["video"] is False
    manager.unregister_station("viewer")
    assert session.viewers["viewer"].sleeping and session.pending is None
    # The sender still shows the device by its name, not by its ID.
    await a.drain()
    event = [e for e in a.of("babyphone") if e["action"] == "viewers"][-1]
    assert event["viewers"][0]["sleeping"]
    assert event["viewers"][0]["name"].startswith("Phone")
    assert not await command(a, "offer", peer="viewer", token="live", sdp="old")
    assert not await command(c, "resume", **args)
    assert await command(c, "list", link=session.link) == {}
    new = await _card(hass_ws_client, "viewer", "again")
    forged = await c.cmd(WS, station_id="viewer", action="resume", **args)
    assert not forged["success"] and forged["error"]["code"] == "not_owner"
    with patch.object(manager.get_station("viewer"), "user_id", "other"):
        assert not await command(new, "resume", **args)
        assert await command(new, "list", link=session.link) == {}
    with patch.object(manager.get_station("cam"), "user_id", "other"):
        assert not await command(new, "resume", **args)
    assert await command(new, "resume", **args)
    assert not session.viewers["viewer"].sleeping
    with patch.object(manager.get_station("viewer"), "user_id", "other"):
        assert not await command(a, "offer", peer="viewer", token="live", sdp="test")
    await a.drain()
    assert a.of("babyphone")[-1]["action"] == "watch"
    assert await command(c, "watch", **args)
    assert await command(a, "leave", token="live", peer="other")
    assert not await command(c, "resume", **args)
    assert not await command(c, "watch", **args)
    assert await command(c, "list") == {}
    assert c.of("babyphone")[-1]["action"] == "stop"
    manager.babyphones.disconnect("cam")
    assert await command(new, "resume", **args) == "offline"
    assert not await command(new, "answer", sdp="stale", **args)
    assert not await command(new, "watch", **args)
    assert await command(a, "resume", token="live")
    assert await command(a, "ready", token="live")
    assert await command(new, "resume", **args)
    manager.unregister_station("viewer")
    assert await command(a, "stop", token="live")
    new = await _card(hass_ws_client, "viewer", "again")
    assert not manager.babyphones.sessions
    assert not await command(new, "resume", **args)
    assert await command(new, "list", link=session.link) == {}


async def test_push_link_admits_a_new_station(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """A phone that returns under a new ID joins through its own push."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    cam, phone, gone = [
        await _card(hass_ws_client, key, key) for key in ("cam", "phone", "gone")
    ]
    owner = manager.get_station("phone").user_id
    hass.data["mobile_app"] = {
        "config_entries": {
            "mine": SimpleNamespace(
                data={"device_name": "mine", "device_id": "mine", "user_id": owner}
            )
        },
        "notify": SimpleNamespace(
            registered_targets={"mobile_app_mine": "mine"},
            async_send_message=AsyncMock(),
        ),
    }
    assert await command(
        cam,
        "start",
        token="live",
        targets=["phone", "gone"],
        detect=["baby", "dog"],
        profiles={"dog": {"targets": ["gone"]}},
    )
    # The link also works if only picked devices show the monitor.
    monitors = manager.babyphones
    assert await command(cam, "list", view="settings", own_devices=False)
    assert await command(cam, "ready", token="live")
    session = monitors.sessions["cam"]
    args = {"source": "cam", "token": "live", "video": False}
    new = await _card(hass_ws_client, "new", "phone")
    # The account has not chosen a phone for the alarms yet.
    assert await command(new, "list", link=session.link) == {}
    assert await command(phone, "watch", **args)
    assert await command(phone, "watch", phone="mobile_app_mine", **args)
    # Only the link of this monitor opens it, for the same account.
    assert await command(new, "list") == {}
    assert await command(new, "list", link="0" * 32) == {}
    assert not await command(new, "watch", **args)
    with patch.object(manager.get_station("new"), "user_id", "other"):
        assert await command(new, "list", link=session.link) == {}
    with patch.object(manager.get_station("cam"), "user_id", "other"):
        assert await command(new, "list", link=session.link) == {}
    assert session.targets == {"phone", "gone"}
    # A device the sender disconnected stays out, also after a restart.
    assert await command(gone, "watch", **args)
    assert await command(cam, "leave", token="live", peer="gone")
    assert await command(gone, "list", link=session.link) == {}
    assert monitors._saved[0]["cam"]["removed"] == ["gone"]
    restored = babyphone.RECOVERY_SESSION(monitors._saved[0]["cam"])
    assert restored["removed"] == ["gone"]

    assert await command(new, "list", link=session.link) == {"cam": "live"}
    assert await command(new, "watch", **args)
    # The start page and the next start know the phone from now on.
    assert await command(new, "list") == {"cam": "live"}
    assert session.options["targets"] == ["phone", "new"]
    assert session.options["profiles"]["dog"]["targets"] == []
    assert monitors._choices["cam"]["targets"] == ["phone", "new"]
    assert set(monitors._saved[0]["cam"]["targets"]) == {"phone", "new"}
    # Without a granted device left, the account gets no push and no way in.
    for peer in ("phone", "new"):
        if peer == "phone":
            assert await command(phone, "watch", **args)
        assert await command(cam, "leave", token="live", peer=peer)
    last = await _card(hass_ws_client, "last", "phone")
    assert await command(last, "list", link=session.link) == {}


async def test_running_monitor_on_own_devices(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """Devices of a receiver account may look in, alarms stay with the picked ones."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    monitors = manager.babyphones
    cam, picked, own = [
        await _card(hass_ws_client, key, key) for key in ("cam", "picked", "own")
    ]
    args = {"source": "cam", "token": "live", "video": False}
    assert (await command(cam, "list", view="menu"))["own_devices"] is True
    assert await command(cam, "start", token="live", targets=["picked"])
    # Nothing is shown before the camera runs.
    assert await command(own, "list") == {}
    foreign = await _card(hass_ws_client, "foreign", "foreign")
    manager.get_station("foreign").user_id = "other"
    assert await command(cam, "ready", token="live")
    session = monitors.sessions["cam"]
    await own.drain()
    assert own.of("babyphone")[-1]["action"] == "online"
    assert await command(own, "list") == {"cam": "live"}
    assert await command(own, "watch", **args)
    assert await command(foreign, "list") == {}
    assert not await command(foreign, "watch", **args)
    # A device that comes later finds it as well.
    later = await _card(hass_ws_client, "later", "later")
    assert await command(later, "list") == {"cam": "live"}
    assert session.targets == {"picked", "own", "later"}
    assert session.options["targets"] == ["picked"]
    assert monitors._choices["cam"]["targets"] == ["picked"]
    assert await command(cam, "noise", token="live")
    await hass.async_block_till_done()
    for card, alerts in ((picked, 1), (own, 0), (later, 0)):
        await card.drain()
        events = [e for e in card.of("babyphone") if e["action"] == "alert"]
        assert len(events) == alerts
    # The sender can still send a device away.
    assert await command(later, "watch", **args)
    assert await command(cam, "leave", token="live", peer="later")
    assert await command(later, "list") == {}

    # Switched off, it ends at once for everyone who was not picked.
    assert await command(picked, "watch", **args)
    assert await command(cam, "list", view="settings", own_devices=False)
    await own.drain()
    assert own.of("babyphone")[-1]["action"] == "stop"
    assert await command(own, "list") == {}
    assert not await command(own, "watch", **args)
    assert await command(picked, "list") == {"cam": "live"}
    assert set(session.viewers) == {"picked"}
    assert monitors._saved[0]["cam"]["targets"] == ["picked"]
    assert (await command(cam, "list", view="menu"))["own_devices"] is False
    # And back on, without a restart of the monitor.
    assert await command(cam, "list", view="settings", own_devices=True)
    await own.drain()
    assert own.of("babyphone")[-1]["action"] == "online"
    assert await command(own, "watch", **args)
    assert await command(later, "list") == {}
    assert not await command(cam, "list", view="settings")
    # The setting survives a restart.
    assert await command(cam, "list", view="settings", own_devices=False)
    fresh = babyphone.Babyphones(manager)
    await fresh._load_choices()
    assert fresh.own_devices is False


async def test_viewer_push(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """Opt in to one owned phone. A tap still needs the original station."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    a, b, c = [
        await _card(hass_ws_client, key, key) for key in ("cam", "viewer", "other")
    ]
    owner = manager.get_station("viewer").user_id
    send = AsyncMock()
    registrations = {
        key: SimpleNamespace(
            data={"device_name": key, "device_id": key, "user_id": user}
        )
        for key, user in (("mine", owner), ("foreign", "someone_else"))
    }
    hass.data["mobile_app"] = {
        "config_entries": registrations,
        "notify": SimpleNamespace(
            registered_targets={f"mobile_app_{k}": k for k in registrations},
            async_send_message=send,
        ),
    }
    assert await command(
        a,
        "start",
        token="secret",
        targets=["viewer", "other"],
        detect=["baby", "dog"],
        profiles={"dog": {"targets": ["other"]}},
    )
    assert await command(a, "ready", token="secret")
    session = manager.babyphones.sessions["cam"]
    args = {"source": "cam", "token": "secret", "video": False}
    phone = "mobile_app_mine"
    assert not await command(b, "watch", phone=phone, **args)
    assert (await command(b, "watch", **args))["phones"] == [
        {"service": phone, "name": "mine", "selected": False}
    ]
    assert not await command(b, "watch", phone="mobile_app_foreign", **args)
    assert await command(a, "noise", token="secret")
    send.assert_not_awaited()
    for card in (b, c):
        assert await command(card, "watch", **args)
        assert await command(card, "watch", phone=phone, **args)
        assert (await command(card, "resume", **args))["phones"][0]["selected"]
    assert await command(c, "watch", phone="", **args)
    await manager.babyphones.alert("cam", session, "yamnet", "dog")
    send.assert_not_awaited()
    assert await command(c, "watch", phone=phone, **args)
    assert await command(c, "watch", phone=phone, push_actions=True, **args)
    manager.unregister_station("viewer")
    session.cooldowns.clear()
    with patch.object(babyphone, "async_card_path", return_value="/test/card"):
        assert await command(
            a, "noise", trigger="yamnet", token="secret", seconds=2, score=0.9
        )
    send.assert_awaited_once()
    assert send.await_args.kwargs["target"] == ["mine"]
    link = f"/test/card?ca_babyphone={session.link}"
    assert send.await_args.kwargs["data"] == {
        "url": link,
        "clickAction": link,
        **babyphone.critical_push_data(),
        "actions": [
            {"action": "URI", "title": "Watch", "uri": link},
            {
                "action": f"CA_BABY_lullaby_{session.button.key}",
                "title": "Play lullaby",
            },
        ],
    }
    assert "secret" not in link
    b = await _card(hass_ws_client, "viewer", "again")
    assert await command(b, "list", link=session.link) == {"cam": "secret"}
    assert await command(b, "list", link="0" * 32) == {}
    with patch.dict(registrations["mine"].data, user_id="someone_else"):
        session.cooldowns.clear()
        assert await command(a, "noise", token="secret")
    send.assert_awaited_once()
    send.side_effect = RuntimeError("private")
    session.cooldowns.clear()
    assert await command(a, "noise", token="secret")
    assert send.await_count == 2

    async def stop_during_lookup(_: HomeAssistant) -> None:
        manager.babyphones.stop("cam")

    session.cooldowns.clear()
    with patch.object(babyphone, "async_card_path", stop_during_lookup):
        assert await command(a, "noise", token="secret")
    assert send.await_count == 2


async def test_monitor_disconnect(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """Reject stale and forged commands and drop pending media on disconnect."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    monitors = manager.babyphones
    a = await _card(hass_ws_client, "st_a", "A")
    b = await _card(hass_ws_client, "st_b", "B")
    assert not await command(a, "start")
    assert await command(a, "start", token="one", targets=["st_b"])
    assert not await command(b, "start", token="one")
    assert await command(b, "list") == {}
    pending = monitors.sessions["st_a"].pending
    manager.unregister_station("st_a")
    assert pending.cancelled() and not monitors.sessions
    await hass.services.async_call(
        "chatassistant",
        "babyphone",
        {"station_id": "st_b", "active": True, "phones": ["mobile_app_missing"]},
        blocking=True,
    )
    token = monitors.sessions["st_b"].token
    assert await command(b, "ready", token=token)
    assert await command(b, "noise", token=token)
    monitors.noise.cancel()
    monitors._clear_noise()
    assert monitors.noise is None
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert not monitors.sessions


@pytest.mark.parametrize("mode", ["confirm", "trigger"])
async def test_frigate(hass: HomeAssistant, hass_ws_client: Any, mode: str) -> None:
    sensor = "binary_sensor.test_audio"
    hass.states.async_set(sensor, "off")
    entry = await _setup(hass, babyphone={"sensor": sensor, "mode": mode})
    manager = entry.runtime_data.session_manager
    sound = BabyphoneSensor(manager, entry.entry_id, "babyphone_noise")
    active = BabyphoneSensor(manager, entry.entry_id, "babyphone_active")
    assert active.extra_state_attributes == {}
    calls = []
    hass.services.async_register("notify", "mobile_app_test", calls.append)
    a = await _card(hass_ws_client, "st_a", "A")
    b = await _card(hass_ws_client, "st_b", "B")
    await hass.services.async_call(
        "chatassistant",
        "babyphone",
        {
            "station_id": "st_a",
            "active": True,
            "targets": ["st_b"],
            "phones": ["mobile_app_test"],
            "duration": 3,
            "cry_sensitivity": "low",
            "cry_prefilter": 95,
        },
        blocking=True,
    )
    await a.drain()
    start = a.of("babyphone")[-1]
    assert start["cry_sensitivity"] == "low" and start["cry_prefilter"] == 95
    token = start["token"]
    assert await command(a, "ready", token=token)
    detection = {"token": token, "trigger": "yamnet", "seconds": 3, "score": 0.30}
    for bad in ({"score": 0.299}, {"seconds": 2}, {"seconds": 5}):
        assert not await command(a, "noise", **(detection | bad))
    assert not sound.is_on
    if mode == "confirm":
        assert await command(a, "noise", **detection) == "unconfirmed"
        hass.states.async_set(sensor, "on")
        await hass.async_block_till_done()
        assert not sound.is_on
        assert await command(a, "noise", **detection)
        expected = "yamnet"
    else:
        hass.states.async_set(sensor, "off", {"test": True})
        await hass.async_block_till_done()
        assert not sound.is_on
        manager.unregister_station("st_a")
        assert not active.is_on and await command(b, "list") == {}
        hass.states.async_set(sensor, "on")
        await hass.async_block_till_done()
        expected = "frigate"
    assert sound.is_on and sound.extra_state_attributes == {"source": expected}
    await b.drain()
    alert = b.of("babyphone")[-1]
    assert alert["trigger"] == expected and alert["live"] == (mode == "confirm")
    assert expected in calls[0].data["message"].lower()
    hass.states.async_set(sensor, "off")
    hass.states.async_set(sensor, "on")
    await hass.async_block_till_done()
    stats = await manager.babyphones.statistics("st_b", "", True)
    row = stats["days"][dt_util.now().date().isoformat()]["st_a"]
    assert row["alarms"] == {"baby": 1}
    assert len(calls) == 1
    await hass.services.async_call(
        "chatassistant",
        "babyphone",
        {"station_id": "st_a", "active": False},
        blocking=True,
    )
    assert not sound.is_on and sound.extra_state_attributes == {"source": None}
    assert await hass.config_entries.async_unload(entry.entry_id)
    hass.states.async_set(sensor, "off")
    hass.states.async_set(sensor, "on")
    await hass.async_block_till_done()
    assert len(calls) == 1


async def test_frigate_options(hass: HomeAssistant) -> None:
    entry = await _setup(hass)
    api = hass.config_entries.options
    flow = await api.async_init(entry.entry_id)
    key = flow["flow_id"]
    await api.async_configure(key, {"next_step_id": "house"})
    form = await api.async_configure(key, {"next_step_id": "babyphone"})
    assert form["data_schema"]({})["mode"] == "off"
    error = await api.async_configure(key, {"mode": "confirm"})
    assert error["errors"] == {"sensor": "babyphone_sensor_required"}
    settings = {"mode": "trigger", "sensor": "binary_sensor.test"}
    await api.async_configure(key, settings)
    await hass.async_block_till_done()
    assert entry.options["babyphone"] == settings


async def test_local_classifier_files(hass: HomeAssistant, hass_client: Any) -> None:
    """The card's route serves the model and scripts with matching cache policy."""
    await _setup(hass)
    client = await hass_client()
    root = "/chatassistant_card/"
    card = await client.get(root + "chatassistant-card.js?v=test")
    assert card.status == 200
    await card.read()
    for name in (
        "classifier.js",
        "scenes.mjs",
        "dreams.mjs",
        "dream-post.mjs",
        "songs.mjs",
        "pcm.js",
        "listen.js",
        "audio_bundle.mjs",
        "audio_wasm_nosimd_internal.js",
        "audio_wasm_nosimd_internal.wasm",
        "yamnet.tflite",
        "LICENSE",
        "NOTICE",
    ):
        response = await client.get(f"{root}babyphone/{name}?v=test")
        assert response.status == 200
        assert response.headers.get("Cache-Control") == card.headers.get(
            "Cache-Control"
        )
        content = await response.read()
        if name.endswith(".wasm"):
            assert content.startswith(b"\0asm")
        if name.endswith(".tflite"):
            assert content[4:8] == b"TFL3" and b"Baby cry, infant cry" in content
        if name.endswith((".js", ".mjs")):
            assert "javascript" in response.content_type
            assert b"https://" not in content


@pytest.mark.parametrize(("level", "threshold"), [("medium", 0.20), ("high", 0.15)])
async def test_cry_window(
    hass: HomeAssistant, hass_ws_client: Any, level: str, threshold: float
) -> None:
    await _setup(hass)
    card = await _card(hass_ws_client, "st_a", "A")
    assert await command(card, "start", token="cry", duration=1, cry_sensitivity=level)
    assert await command(card, "ready", token="cry")
    event = {"token": "cry", "trigger": "yamnet", "seconds": 2, "score": threshold}
    for bad in ({"score": threshold - 0.001}, {"seconds": 1}, {"seconds": 4}):
        assert not await command(card, "noise", **(event | bad))
    assert await command(card, "noise", **event)
    assert await command(card, "stop", token="cry")


async def test_learning(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_user: Any,
    hass_storage: dict[str, Any],
) -> None:
    entry = await _setup(hass)
    monitors = entry.runtime_data.session_manager.babyphones
    a, b, c = [
        await _card(hass_ws_client, key, key) for key in ("cam", "viewer", "other")
    ]
    calls = []
    hass.services.async_register("notify", "mobile_app_test", calls.append)
    await hass.services.async_call(
        "chatassistant",
        "babyphone",
        {
            "station_id": "cam",
            "active": True,
            "targets": ["viewer"],
            "phones": ["mobile_app_test"],
        },
        blocking=True,
    )
    session = monitors.sessions["cam"]
    token = session.token
    assert await command(a, "ready", token=token)
    assert await command(a, "weights", token=token) == {"weights": None, "dog": None}
    viewer = {"source": "cam", "token": token}
    assert not await command(b, "weights", **viewer)
    with patch.object(monitors.manager.get_station("other"), "user_id", "other"):
        assert not await command(c, "missed", **viewer)

    async def service(name: str, **kwargs: Any) -> None:
        await hass.services.async_call(
            "chatassistant", "babyphone_" + name, {}, blocking=True, **kwargs
        )

    for name in ("reset", "retrain"):
        with pytest.raises(Unauthorized):
            await service(name, context=Context(user_id=hass_read_only_user.id))
    assert await command(c, "start", token="pending")
    await service("retrain")
    await c.drain()
    assert {e["action"] for e in c.of("babyphone")} == {"online"}
    assert await command(c, "stop", token="pending")
    assert (await monitors.diagnostics())["result"] == "insufficient"
    assert await command(
        a, "noise", token=token, trigger="yamnet", seconds=2, score=0.8
    )
    await b.drain()
    key = b.of("babyphone")[-1]["alert_id"]
    assert [key] == list(session.incidents)
    actions = calls[-1].data["data"]["actions"]
    assert len(actions) == 2
    hass.bus.async_fire("mobile_app_notification_action", {"action": "unrelated"})
    phone = PhoneTarget("mobile_app_test", "test", "phone_user", False)
    with patch.object(babyphone, "phone_targets", return_value=[phone]):
        for user in ("other", "phone_user", "phone_user"):
            hass.bus.async_fire(
                "mobile_app_notification_action",
                {"action": actions[1]["action"]},
                context=Context(user_id=user),
            )
            await hass.async_block_till_done()
            if user == "other":
                assert not session.ticket
    assert session.ticket and not session.label
    assert not await command(b, "feedback", alert_id=key, label=True, **viewer)
    await a.drain()
    assert sum(e["action"] == "collect" for e in a.of("babyphone")) == 1
    frame = [1.0] + [0.0] * 1023

    async def upload(frames: list[Any]) -> bool:
        return await command(
            a, "examples", ticket=session.ticket, token=token, frames=frames
        )

    assert not await command(
        b, "examples", ticket=session.ticket, frames=[frame], **viewer
    )
    assert await upload([frame] * 2)
    assert not session.ticket
    stored = hass_storage["chatassistant.babyphone"]["data"]["examples"]
    assert len(stored) == 2 and stored[0]["room"] == "cam"
    assert set(stored[0]) == {"room", "label", "timestamp", "embedding"}
    for invalid in ([[0]], [frame] * 21, [[-1] * 1024]):
        assert await command(b, "missed", **viewer)
        assert not await upload(invalid)
    session.cooldowns.clear()
    # Rated already: the same crying does not ask again.
    assert await command(
        a, "noise", token=token, trigger="yamnet", seconds=2, score=0.8
    )
    assert not session.incidents
    session.ongoing.pop("baby").close()
    session.cooldowns.clear()
    assert await command(
        a, "noise", token=token, trigger="yamnet", seconds=2, score=0.8
    )
    (key,) = session.incidents
    assert await command(b, "feedback", alert_id=key, label=True, **viewer)
    with (
        patch.object(babyphone, "MAX_EXAMPLES", 3),
        patch.object(babyphone, "AUTO_TRAIN", 4),
    ):
        assert await upload([frame] * 2)
    diag = (await async_get_config_entry_diagnostics(hass, entry))["babyphone"]
    assert diag["cry"] == 2 and diag["false_alarm"] == 1
    assert diag["last_training"] and diag["result"] == "accepted"
    assert diag["dog"]["barking"] == 0
    assert set(diag) == {
        "cry",
        "dog",
        "false_alarm",
        "last_training",
        "result",
        "stats",
    }
    weights = (await command(a, "weights", token=token))["weights"]
    assert len(weights["kernel"]) == 1024
    assert await command(a, "missed", token=token)
    await service("reset")
    assert not session.ticket and await monitors.store.async_load() == {}
    assert (await command(a, "weights", token=token))["weights"] is None
    assert await command(a, "stop", token=token)


async def test_alarms_wait_for_a_rating(
    hass: HomeAssistant, hass_ws_client: Any, hass_storage: dict[str, Any]
) -> None:
    """Incidents collect with time and length and survive the end of the monitor."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    monitors = manager.babyphones
    cam, phone, foreign = [
        await _card(hass_ws_client, key, key) for key in ("cam", "phone", "foreign")
    ]
    manager.get_station("foreign").user_id = "other"
    assert await command(
        cam, "start", token="live", targets=["phone"], detect=["baby", "dog"]
    )
    assert await command(cam, "ready", token="live")
    session = monitors.sessions["cam"]
    frames = [[0.5] + [0.0] * 1023] * 3
    clock = 1000.0

    async def noise(profile: str, at: float) -> None:
        nonlocal clock
        clock = at
        assert await command(
            cam,
            "noise",
            token="live",
            trigger="yamnet",
            profile=profile,
            seconds=2,
            score=0.9,
        )

    with patch.object(babyphone, "monotonic", side_effect=lambda: clock):
        await noise("baby", 1000)
        # Still the same crying, also with a second alarm after the cooldown.
        for at in (1030, 1070, 1100):
            await noise("baby", at)
        await noise("dog", 1110)
        await cam.drain()
        snapshots = [e for e in cam.of("babyphone") if e["action"] == "snapshot"]
        assert [e["profile"] for e in snapshots] == ["baby", "dog"]
        baby, dog = [e["alert_id"] for e in snapshots]
        for key in (baby, dog):
            assert await command(
                cam, "examples", token="live", alert_id=key, frames=frames
            )
            # Only once, only from the sender and only real features.
            assert not await command(
                cam, "examples", token="live", alert_id=key, frames=frames
            )
        assert not await command(
            phone, "examples", source="cam", token="live", alert_id=baby, frames=frames
        )
        listed = (await command(phone, "alarms"))["cam"]
        assert listed["token"] == "live"
        assert [(a["id"], a["seconds"], a["open"]) for a in listed["alarms"]] == [
            (dog, 2, True),
            (baby, 102, True),
        ]
        assert await command(foreign, "alarms") == {}
        # Two quiet minutes end an incident.
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=125))
        await hass.async_block_till_done()
        assert not session.ongoing
        await phone.drain()
        assert not any(a["open"] for a in phone.of("babyphone")[-1]["alarms"])
        await noise("baby", 1400)
        third = list(session.incidents)[-1]
        assert third not in (baby, dog)
        assert await command(
            cam, "examples", token="live", alert_id=third, frames=frames
        )
        assert not await command(
            cam, "examples", token="live", alert_id="0" * 32, frames=frames
        )

    rate = {"source": "cam", "token": "live"}
    assert not await command(foreign, "review", ids=[baby], label=True, **rate)
    assert not await command(phone, "review", ids=["0" * 32], label=True, **rate)
    # The monitor ends, the list stays.
    assert await command(cam, "stop", token="live")
    assert session.incidents and not session.ongoing
    assert len((await command(phone, "alarms"))["cam"]["alarms"]) == 3
    assert await command(phone, "review", ids=[baby, dog], label=False, **rate)
    assert not await command(cam, "review", ids=[baby], label=True, **rate)
    stored = hass_storage["chatassistant.babyphone"]["data"]
    assert len(stored["examples"]) == 3 == len(stored["sounds"]["dog"]["examples"])
    assert not any(row["label"] for row in stored["examples"])
    assert len({row["timestamp"] for row in stored["examples"]}) == 1
    assert await command(phone, "review", ids=[third], **rate)
    await cam.drain()
    assert cam.of("babyphone")[-1] == {
        "event_type": "babyphone",
        "action": "alarms",
        "source": "cam",
        "token": "live",
        "alarms": [],
    }
    assert len(hass_storage["chatassistant.babyphone"]["data"]["examples"]) == 3

    # A new start on the same device drops what nobody rated.
    assert await command(cam, "start", token="next", targets=["phone"], detect=["dog"])
    assert await command(cam, "ready", token="next")
    assert not await command(cam, "missed", token="next")
    with patch.object(babyphone, "MAX_INCIDENTS", 1):
        await monitors.alert("cam", monitors.sessions["cam"], "yamnet", "dog", 0.9, 2)
        monitors.sessions["cam"].ongoing.pop("dog").close()
        monitors.sessions["cam"].cooldowns.clear()
        await monitors.alert("cam", monitors.sessions["cam"], "yamnet", "dog", 0.9, 2)
    assert len(monitors.sessions["cam"].incidents) == 1
    assert await command(cam, "stop", token="next")
    assert (await command(phone, "alarms"))["cam"]["token"] == "next"
    assert await command(cam, "start", token="last", targets=["phone"])
    assert await command(phone, "alarms") == {}
    assert await command(cam, "stop", token="last")


async def test_self_started_monitor_cannot_grant_learning(
    hass: HomeAssistant, hass_ws_client: Any, hass_admin_user: Any
) -> None:
    """A local user cannot claim access to the shared model by starting a camera."""
    await _setup(hass)
    card = await _card(hass_ws_client, "cam", "Camera")
    hass_admin_user.groups = []
    hass_admin_user.is_owner = False
    assert await command(card, "start", token="self")
    assert await command(card, "ready", token="self")
    assert not await command(card, "weights", token="self")
    assert not await command(card, "missed", token="self")
    assert await command(
        card, "noise", token="self", trigger="yamnet", seconds=2, score=0.9
    )
    assert await command(card, "alarms") == {}
    assert await command(card, "stop", token="self")


def dog_ratings(labels: list[bool], start: int = 0) -> list[dict[str, Any]]:
    """Barks and a sound of the house that YAMNet takes for a dog."""
    kernel = np.frombuffer(
        babyphone_review.YAMNET.read_bytes(), np.int8, 521 * 1024, 3652
    ).reshape(521, 1024)[list(babyphone_review.DOG_CLASSES)]
    bark = np.zeros(1024)
    bark[np.argsort(-kernel[0].astype(int))[:40]] = 0.5
    house = bark.copy()
    # Something YAMNet hears but does not use to tell dogs apart.
    house[np.argsort(np.abs(kernel.astype(int)).sum(axis=0))[:3]] = 1.5
    return [
        {
            "room": "cam",
            "timestamp": start + i,
            "label": label,
            "embedding": (bark if label else house).tolist(),
        }
        for i, label in enumerate(labels)
        for _ in range(3)
    ]


async def test_dog_learning(hass: HomeAssistant) -> None:
    """Both kinds of ratings are needed, and the result only moves so far."""
    fit = babyphone_review.fit_dog
    both = dog_ratings([True, False] * 6)
    bark, house = np.array(both[0]["embedding"]), np.array(both[3]["embedding"])
    assert fit(dog_ratings([True] * 30), None) == ("insufficient", None)
    assert fit(dog_ratings([True, True, False] * 2), None) == ("insufficient", None)
    result, head = await hass.async_add_executor_job(fit, both, None)
    assert result == "accepted" and head
    assert head["limit"] == 0.7 and len(head["kernel"]) == 1024

    def shift(x: Any) -> float:
        return float(x @ np.array(head["kernel"]) + head["bias"])

    assert shift(house) < min(-0.5, shift(bark) - 0.5)
    # Contradicting newer ratings do not replace a head that fits better.
    mixed = [
        {**row, "label": row["label"] is (row["timestamp"] in (0, 1, 10, 11))}
        for row in both
    ]
    assert fit(mixed, head) == ("rejected", head)
    with patch.object(babyphone_review, "import_module", side_effect=ImportError):
        assert fit(both, head) == ("unavailable", head)


async def test_dog_learning_is_separate(
    hass: HomeAssistant, hass_ws_client: Any, hass_storage: dict[str, Any]
) -> None:
    """Dogs train on their own ratings, reach the card and reset on their own."""
    entry = await _setup(hass)
    monitors = entry.runtime_data.session_manager.babyphones
    cam = await _card(hass_ws_client, "cam", "cam")
    assert await command(cam, "start", token="live", detect=["dog"])
    assert not await command(cam, "weights", token="live")
    assert await command(cam, "ready", token="live")
    assert await command(cam, "weights", token="live") == {"weights": None, "dog": None}

    def learned() -> list[dict[str, Any]]:
        return [e for e in cam.of("babyphone") if e["action"] == "weights"]

    async def service(name: str, **data: Any) -> None:
        await hass.services.async_call("chatassistant", name, data, blocking=True)
        await cam.drain()

    # Too few of one kind: every further rating tries again.
    await monitors.learn(dog=dog_ratings([True] * 14))
    await monitors.learn(dog=dog_ratings([False], 20))
    await cam.drain()
    assert [e["result"] for e in learned()] == ["insufficient"] * 2
    await monitors.learn(dog=dog_ratings([False] * 5, 30))
    await cam.drain()
    assert learned()[-1]["result"] == "accepted" and learned()[-1]["dog"]
    assert learned()[-1]["weights"] is None
    head = (await command(cam, "weights", token="live"))["dog"]
    assert head == learned()[-1]["dog"]
    count = len(learned())
    await monitors.learn(dog=dog_ratings([False], 40))
    await cam.drain()
    assert len(learned()) == count
    diagnostics = (await async_get_config_entry_diagnostics(hass, entry))["babyphone"]
    assert diagnostics["cry"] == 0 and diagnostics["dog"]["barking"] == 42
    assert diagnostics["dog"]["false_alarm"] == 21
    await service("babyphone_retrain")
    assert learned()[-1]["dog"]
    await service("babyphone_reset", sound="baby")
    assert learned()[-1]["reset"] and learned()[-1]["dog"]
    assert set(hass_storage["chatassistant.babyphone"]["data"]) == {"sounds"}
    await service("babyphone_reset", sound="dog")
    assert learned()[-1]["dog"] is None
    assert hass_storage["chatassistant.babyphone"]["data"] == {}
    assert await command(cam, "stop", token="live")


async def test_validation(hass: HomeAssistant) -> None:
    """A positive update which harms the negative holdout must be discarded."""
    rows = [
        {"embedding": [1.0] + [0.0] * 1023, "label": label, "timestamp": i // 20}
        for i, label in enumerate([True] * 20 + [False])
    ]
    with patch.dict("sys.modules", {"numpy": None}):
        assert await hass.async_add_executor_job(babyphone._fit, rows, None) == (
            "unavailable",
            None,
        )
    result, weights = await hass.async_add_executor_job(babyphone._fit, rows, None)
    assert result == "rejected" and weights is None
    rows[-1]["label"] = True
    result, weights = await hass.async_add_executor_job(babyphone._fit, rows, None)
    assert result == "accepted" and weights
    rows[-1]["label"] = False
    weights["bias"] = -30000
    assert await hass.async_add_executor_job(babyphone._fit, rows, weights) == (
        "rejected",
        weights,
    )


async def test_sound_profiles(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """Independent thresholds, grants, cooldowns, sensors and Frigate listeners."""
    entry = await _setup(hass)
    monitors = entry.runtime_data.session_manager.babyphones
    a = await _card(hass_ws_client, "st_a", "A")
    b = await _card(hass_ws_client, "st_b", "B")
    registry = er.async_get(hass)

    def entity(profile: str) -> str:
        entity_id = registry.async_get_entity_id(
            "binary_sensor", "chatassistant", f"{entry.entry_id}_sound_{profile}"
        )
        assert entity_id
        return entity_id

    original = {}
    for profile in babyphone.PROFILES:
        reg = registry.async_get(entity(profile))
        assert reg and reg.disabled_by is None
        assert hass.states.is_state(reg.entity_id, "off")
        original[profile] = reg.id
    calls = []
    hass.services.async_register("notify", "mobile_app_test", calls.append)
    sensor = "binary_sensor.test_audio"
    hass.states.async_set(sensor, "off")

    async def service(**data: Any) -> None:
        await hass.services.async_call(
            "chatassistant",
            "babyphone",
            {"station_id": "st_a", "active": True, **data},
            blocking=True,
        )

    with pytest.raises(ServiceValidationError):
        await service(detect=["custom"])
    await service(
        detect=["dog", "cat", "mouse", "custom"],
        profiles={
            "dog": {"targets": ["st_b"], "duration": 1, "min_score": 0.6},
            "cat": {"frigate": sensor, "mode": "confirm"},
            "mouse": {"frigate": sensor, "phones": ["mobile_app_test"]},
            "custom": {"classes": [70, 72]},
        },
    )
    await a.drain()
    start = a.of("babyphone")[-1]
    assert start["profiles"]["mouse"] == {}
    hass.states.async_set(sensor, "on")
    await hass.async_block_till_done()
    assert not calls  # No listener may alert before the browser grants access.
    hass.states.async_set(sensor, "off")
    token = start["token"]
    assert await command(a, "ready", token=token)
    await hass.async_block_till_done()

    dog = entity("dog")
    for profile in babyphone.PROFILES:
        assert hass.states.is_state(entity(profile), "off")
    assert await command(a, "weights", token=token) == {"weights": None, "dog": None}
    assert not await command(a, "noise", token=token, profile="dog")
    hit = {"token": token, "trigger": "yamnet", "seconds": 1, "score": 0.6}
    assert not await command(a, "noise", profile="baby", **hit)
    assert not await command(a, "noise", profile="dog", **(hit | {"score": 0.5}))
    assert await command(a, "noise", profile="dog", **hit)
    assert await command(a, "noise", profile="dog", **hit)
    assert hass.states.is_state(dog, "on")
    state = hass.states.get(dog)
    assert state and state.attributes["score"] == 0.6
    assert state.attributes["duration"] == 1 and state.attributes["source"] == "yamnet"
    assert not await command(a, "noise", profile="cat", **hit)
    hit["seconds"] = 2
    assert await command(a, "noise", profile="cat", **hit) == "unconfirmed"
    hass.states.async_set(sensor, "on")
    await hass.async_block_till_done()
    assert len(calls) == 1 and "mouse" in calls[0].data["message"].lower()
    assert await command(a, "noise", profile="cat", **hit)
    await b.drain()
    assert [e["profile"] for e in b.of("babyphone") if e["action"] == "alert"] == [
        "dog"
    ]
    session = monitors.sessions["st_a"]
    session.timers["dog"].cancel()
    monitors._expire(session, "dog")
    assert hass.states.is_state(dog, "off")
    await service(active=False)
    await hass.async_block_till_done()
    assert hass.states.is_state(dog, "off")
    assert hass.states.is_state(entity("mouse"), "off")
    assert hass.states.is_state(entity("cat"), "off")
    assert await command(a, "start", token="again", detect=["alarm"])
    assert await command(a, "ready", token="again")
    await hass.async_block_till_done()
    assert hass.states.is_state(entity("alarm"), "off")
    await command(b, "start", token="second", detect=["alarm", "baby"])
    await command(b, "ready", token="second")
    await hass.async_block_till_done()
    assert await command(a, "stop", token="again")
    await hass.async_block_till_done()
    assert hass.states.is_state(entity("baby"), "off")
    assert await command(b, "stop", token="second")
    await hass.async_block_till_done()
    for profile, uuid in original.items():
        assert registry.async_get(entity(profile)).id == uuid
        assert hass.states.is_state(entity(profile), "off")
    registry.async_update_entity(dog, disabled_by=er.RegistryEntryDisabler.USER)
    # A previous installation may still have integration-disabled profiles.
    cat = entity("cat")
    registry.async_update_entity(cat, disabled_by=er.RegistryEntryDisabler.INTEGRATION)
    await hass.async_block_till_done()
    await service(
        detect=["dog", "cat", "mouse"],
        priority=["cat", "dog"],
        profiles={p: {"frigate": sensor} for p in ("dog", "cat", "mouse")},
    )
    session = monitors.sessions["st_a"]
    assert await command(a, "ready", token=session.token)
    await hass.async_block_till_done()
    hass.states.async_set(sensor, "off")
    hass.states.async_set(sensor, "on")
    await hass.async_block_till_done()
    assert set(session.hits) == {"cat", "mouse"}
    assert registry.async_get(dog).disabled_by is er.RegistryEntryDisabler.USER
    assert hass.states.get(dog) is None
    assert registry.async_get(cat).disabled_by is er.RegistryEntryDisabler.INTEGRATION
    assert hass.states.get(cat) is None
    assert len(calls) == 1
    assert await command(a, "stop", token=session.token)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert registry.async_get(dog).disabled_by is er.RegistryEntryDisabler.USER
    assert hass.states.is_state(entity("mouse"), "off")
    assert registry.async_get(entity("mouse")).id == original["mouse"]
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_profile_isolation(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """Pet-only viewers cannot label crying or enable external routes via WS."""
    entry = await _setup(hass)
    monitors = entry.runtime_data.session_manager.babyphones
    a = await _card(hass_ws_client, "st_a", "A")
    b = await _card(hass_ws_client, "st_b", "B")
    for options in (
        {"detect": []},
        {"detect": ["dog", "dog"]},
        {"detect": ["unknown"]},
        {"profiles": {"dog": {"phones": ["mobile_app_test"]}}},
        {"profiles": {"dog": {"frigate": "binary_sensor.test_audio"}}},
        {"profiles": {"custom": {"classes": [521]}}},
    ):
        result = await a.cmd(
            WS, station_id="st_a", action="start", token="bad", **options
        )
        assert not result["success"]
    await hass.services.async_call(
        "chatassistant",
        "babyphone",
        {
            "station_id": "st_a",
            "active": True,
            "detect": ["baby", "dog"],
            "profiles": {"dog": {"targets": ["st_b"]}},
        },
        blocking=True,
    )
    session = monitors.sessions["st_a"]
    token = session.token
    assert await command(a, "ready", token=token)
    await hass.async_block_till_done()
    for profile in ["baby", "dog"]:
        assert await command(
            a,
            "noise",
            token=token,
            profile=profile,
            trigger="yamnet",
            seconds=2,
            score=0.9,
        )
    baby, dog = session.incidents
    await b.drain()
    alert = b.of("babyphone")[-1]
    # Chosen for the dog only: no word about the crying.
    assert alert["profile"] == "dog" and alert["alert_id"] == dog
    listed = (await command(b, "alarms"))["st_a"]
    assert [alarm["id"] for alarm in listed["alarms"]] == [dog]
    assert not await command(
        b, "review", token=token, source="st_a", ids=[baby], label=True
    )
    assert not await command(b, "missed", token=token, source="st_a")
    assert await command(a, "feedback", token=token, alert_id=baby, label=True)
    assert await command(a, "stop", token=token)
    await monitors.alert("st_a", session, "frigate", "dog")
    assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("targets", "viewer"),
        ("phones", "mobile_app_test"),
        ("echo", "media_player.test"),
    ],
)
@pytest.mark.parametrize("per_profile", [False, True])
def test_route_limits(field: str, value: str, per_profile: bool) -> None:
    """Apply the same limit to shared routes and individual overrides."""

    def options(count: int) -> dict[str, Any]:
        routes = {field: [value] * count}
        return {"profiles": {"dog": routes}} if per_profile else routes

    base = {"station_id": "st_a", "active": True, "detect": ["dog"]}
    babyphone.SERVICE_SCHEMA(base | options(20))
    with pytest.raises(vol.Invalid):
        babyphone.SERVICE_SCHEMA(base | options(21))
    if field == "targets":
        schema = vol.Schema(babyphone.OPTIONS)
        schema(options(20))
        with pytest.raises(vol.Invalid):
            schema(options(21))


MUSIC_STATE = {
    "playing": True,
    "sound": "ocean",
    "title": "Meeresrauschen",
    "volume": 25,
    "volume_min": 5,
    "volume_max": 40,
    "remaining": 900,
    "error": "",
}
WATCH = {"source": "cam", "token": "live"}


def music_events(card: Card, action: str) -> list[dict[str, Any]]:
    return [e for e in card.of("babyphone") if e["action"] == action]


async def test_music_relay(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """Mirror only sender updates and route controls from both viewers in order."""
    entry = await _setup(hass)
    monitors = entry.runtime_data.session_manager.babyphones
    cam, first, late = [
        await _card(hass_ws_client, key, key) for key in ("cam", "first", "late")
    ]
    assert await command(cam, "start", token="live", targets=["first", "late"])
    assert not await command(cam, "music_state", token="live", state=MUSIC_STATE)
    assert await command(cam, "ready", token="live")
    assert await command(first, "watch", **WATCH)
    for _ in range(2):
        assert await command(cam, "music_state", token="live", state=MUSIC_STATE)
    await late.drain()
    assert not music_events(late, "music_state")
    assert await command(late, "watch", **WATCH)
    event = {"event_type": "babyphone", "action": "music_state", **WATCH}
    assert music_events(late, "music_state") == [{**event, "state": MUSIC_STATE}]

    controls = [
        (first, {"command": "play"}),
        (first, {"command": "source", "sound": "library"}),
        (late, {"command": "next"}),
        (first, {"command": "previous"}),
        (first, {"command": "volume", "volume": 0}),
        (late, {"command": "volume", "volume": 100}),
        (first, {"command": "stop"}),
    ]
    for card, data in controls:
        assert await command(card, "music_command", **WATCH, **data)
    await cam.drain()
    expected = [
        {
            "event_type": "babyphone",
            "action": "music_command",
            "peer": card.station_id,
            "token": "live",
            **data,
        }
        for card, data in controls
    ]
    expected[4]["volume"] = 5
    expected[5]["volume"] = 40
    assert music_events(cam, "music_command") == expected
    stopped = {**MUSIC_STATE, "playing": False, "remaining": 0, "volume": 40}
    assert await command(cam, "music_state", token="live", state=stopped)
    for card in (first, late):
        await card.drain()
        assert music_events(card, "music_state") == [
            {**event, "state": MUSIC_STATE},
            {**event, "state": stopped},
        ]
        assert not music_events(card, "music_command")
    session = monitors.sessions["cam"]
    assert MUSIC_STATE["title"] not in repr(session)
    assert await command(cam, "stop", token="live")
    assert session.music_state is None
    assert not await command(first, "music_command", **WATCH, command="play")
    assert await command(cam, "start", token="new", targets=["first"])
    assert await command(cam, "ready", token="new")
    assert await command(first, "watch", source="cam", token="new")
    assert len(music_events(first, "music_state")) == 2
    assert await command(cam, "stop", token="new")


async def test_music_viewer_rights(hass: HomeAssistant, hass_ws_client: Any) -> None:
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    cam, viewer, other = [
        await _card(hass_ws_client, key, key) for key in ("cam", "viewer", "other")
    ]
    assert await command(cam, "start", token="live", targets=["viewer"])
    assert await command(cam, "ready", token="live")
    play = {**WATCH, "command": "play"}
    assert not await command(viewer, "music_command", **play)
    assert await command(viewer, "watch", **WATCH)
    assert not await command(other, "music_command", **play)
    forged = await other.cmd(WS, station_id="viewer", action="music_command", **play)
    assert not forged["success"] and forged["error"]["code"] == "not_owner"
    assert not await command(viewer, "music_command", **{**play, "token": "wrong"})
    assert not await command(viewer, "music_state", **WATCH, state=MUSIC_STATE)
    with patch.object(manager.get_station("viewer"), "user_id", "other"):
        assert not await command(viewer, "music_command", **play)
        assert await command(cam, "music_state", token="live", state=MUSIC_STATE)
    with patch.object(manager.get_station("viewer"), "subscription_id", None):
        assert not await command(viewer, "music_command", **play)
    with patch.object(manager.get_station("cam"), "user_id", "other"):
        assert not await command(viewer, "music_command", **play)
    manager.babyphones.disconnect("viewer")
    assert not await command(viewer, "music_command", **play)
    updated = {**MUSIC_STATE, "remaining": 899}
    assert await command(cam, "music_state", token="live", state=updated)
    await viewer.drain()
    assert not music_events(viewer, "music_state")
    assert await command(viewer, "resume", **WATCH)
    assert music_events(viewer, "music_state")[-1]["state"] == updated
    assert await command(cam, "leave", token="live", peer="viewer")
    assert not await command(viewer, "music_command", **play)
    assert not music_events(cam, "music_command")
    assert await command(cam, "stop", token="live")


async def test_music_validation(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """Enforce the message shape and never relay media addresses as metadata."""
    await _setup(hass)
    cam = await _card(hass_ws_client, "cam", "Camera")
    viewer = await _card(hass_ws_client, "viewer", "Viewer")
    assert await command(cam, "start", token="live", targets=["viewer"])
    assert await command(cam, "ready", token="live")
    assert await command(viewer, "watch", **WATCH)
    for changes in (
        {"playing": 1},
        {"volume": True},
        {"volume_min": -1},
        {"volume_max": 101},
        {"remaining": -1},
        {"remaining": 3601},
        {"title": "a" * 201},
        {"error": "a" * 201},
        {"sound": "a" * 256},
        {"sound": "media-source://test/private"},
        {"media_content_id": "private"},
    ):
        response = await cam.cmd(
            WS,
            station_id="cam",
            action="music_state",
            token="live",
            state={**MUSIC_STATE, **changes},
        )
        assert not response["success"], changes
    assert not await command(
        cam, "music_state", token="live", state={**MUSIC_STATE, "volume_min": 41}
    )
    for data in (
        {"command": "pause"},
        {"command": "volume", "volume": 101},
        {"command": "volume", "volume": False},
        {"command": "source", "sound": "a" * 256},
    ):
        response = await viewer.cmd(
            WS, station_id="viewer", action="music_command", **WATCH, **data
        )
        assert not response["success"], data
    for data in (
        {},
        {"command": "volume"},
        {"command": "source"},
        {"command": "play", "volume": 20},
        {"command": "filter"},
        {"command": "play", "on": True},
    ):
        assert not await command(viewer, "music_command", **WATCH, **data)
    state = {
        **MUSIC_STATE,
        "title": "media-source://test/private",
        "error": "Failed https://example.invalid/private",
    }
    assert await command(cam, "music_state", token="live", state=state)
    await viewer.drain()
    assert [e["state"] for e in music_events(viewer, "music_state")] == [
        {**MUSIC_STATE, "title": ""}
    ]
    # The parent device switches the noise filter of the sender.
    assert await command(viewer, "music_command", **WATCH, command="filter", on=False)
    await cam.drain()
    sent = music_events(cam, "music_command")[-1]
    assert (sent["command"], sent["on"]) == ("filter", False)
    state = {**MUSIC_STATE, "filter": False}
    assert await command(cam, "music_state", token="live", state=state)
    await viewer.drain()
    assert music_events(viewer, "music_state")[-1]["state"]["filter"] is False
    assert await command(cam, "stop", token="live")


async def test_music_timer(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """Age the timer for late viewers and relay only valid timer choices."""
    await _setup(hass)
    cam, first, late = [
        await _card(hass_ws_client, key, key) for key in ("cam", "first", "late")
    ]
    assert await command(cam, "start", token="live", targets=["first", "late"])
    assert await command(cam, "ready", token="live")
    assert await command(first, "watch", **WATCH)
    state = {**MUSIC_STATE, "minutes": 15, "skip": True, "sources": ["box", "ocean"]}
    state["scene"] = "own"
    state["own_scene"] = True
    with patch.object(babyphone, "monotonic", return_value=100.0) as clock:
        assert await command(cam, "music_state", token="live", state=state)
        clock.return_value = 160.5
        assert await command(late, "watch", **WATCH)
        assert music_events(late, "music_state")[-1]["state"] == {
            **state,
            "remaining": 840,
        }
        # The same timer started again is a change for everyone watching.
        assert await command(cam, "music_state", token="live", state=state)
        await first.drain()
        assert [
            e["state"]["remaining"] for e in music_events(first, "music_state")
        ] == [
            900,
            900,
        ]
        clock.return_value = 5000
        assert await command(late, "resume", **WATCH)
        assert music_events(late, "music_state")[-1]["state"]["remaining"] == 0
    timer = {**WATCH, "command": "timer"}
    assert await command(first, "music_command", **timer, minutes=60)
    await cam.drain()
    assert music_events(cam, "music_command")[-1]["minutes"] == 60
    assert not await command(first, "music_command", **timer)
    assert not await command(
        first, "music_command", **WATCH, command="play", minutes=15
    )
    scene = {**WATCH, "command": "scene"}
    assert await command(first, "music_command", **scene, scene="sheep")
    await cam.drain()
    assert music_events(cam, "music_command")[-1]["scene"] == "sheep"
    assert not await command(first, "music_command", **scene)
    assert not await command(
        first, "music_command", **WATCH, command="next", scene="sheep"
    )
    for changes in ({"minutes": 20}, {"minutes": True}, {"minutes": "15"}):
        response = await first.cmd(
            WS, station_id="first", action="music_command", **{**timer, **changes}
        )
        assert not response["success"], changes
    for changes in (
        {"sources": ["box", "box"]},
        {"sources": ["media-source://test"]},
        {"sources": [str(i) for i in range(33)]},
        {"skip": 1},
        {"scene": "../sheep"},
        {"minutes": 5},
    ):
        response = await cam.cmd(
            WS,
            station_id="cam",
            action="music_state",
            token="live",
            state={**state, **changes},
        )
        assert not response["success"], changes
    assert await command(cam, "stop", token="live")


async def test_music_throttle(hass: HomeAssistant, hass_ws_client: Any) -> None:
    await _setup(hass)
    cam, first, second = [
        await _card(hass_ws_client, key, key) for key in ("cam", "first", "second")
    ]
    assert await command(cam, "start", token="live", targets=["first", "second"])
    assert await command(cam, "ready", token="live")
    for card in (first, second):
        assert await command(card, "watch", **WATCH)
    with patch.object(babyphone, "monotonic", return_value=1) as clock:
        for _ in range(12):
            assert await command(first, "music_command", **WATCH, command="next")
        assert not await command(first, "music_command", **WATCH, command="next")
        assert await command(second, "music_command", **WATCH, command="stop")
        clock.return_value = 2
        assert await command(first, "music_command", **WATCH, command="play")
    await cam.drain()
    assert len(music_events(cam, "music_command")) == 14
    assert await command(cam, "stop", token="live")


MUSIC = "chatassistant/babyphone_music"
PLAYER = "media_player.test_speaker"
PLAYLIST = {
    "media_content_id": "spotify:playlist:test",
    "media_content_type": "playlist",
    "volume": 0.25,
    "minutes": 15,
}


async def music(card: Card, action: str, **data: Any) -> Any:
    params = {"station_id": card.station_id, "token": "live", "entity_id": PLAYER}
    response = await card.cmd(MUSIC, action=action, **{**params, **data})
    assert response["success"], response
    return response["result"]


@pytest.fixture
async def speaker(hass: HomeAssistant, hass_ws_client: Any) -> SimpleNamespace:
    """Emulate a speaker with observable volume, HA services and a live sender."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    card = await _card(hass_ws_client, "cam", "Camera")
    assert await command(card, "start", token="live")
    assert await command(card, "ready", token="live")
    player = SimpleNamespace(
        card=card,
        manager=manager,
        monitors=manager.babyphones,
        entry=entry,
        calls=[],
        fail=None,
        features=MediaPlayerEntityFeature.STOP | MediaPlayerEntityFeature.PAUSE,
    )

    def update(volume: float | None) -> None:
        hass.states.async_set(
            PLAYER,
            "idle",
            {
                **(state.attributes if (state := hass.states.get(PLAYER)) else {}),
                "volume_level": volume,
                "supported_features": player.features,
            },
        )

    async def handle(call: ServiceCall) -> None:
        player.calls.append((call.service, call.data.get("volume_level")))
        assert call.data["entity_id"] == PLAYER
        if call.service == player.fail:
            raise RuntimeError("private media URL")
        if call.service == "volume_set":
            update(call.data["volume_level"])
            if player.fail == "session_end":
                player.monitors.stop("cam")
            if player.fail == "after_volume":
                player.fail = None
                raise RuntimeError("private media URL")
        elif call.service == "play_media":
            assert call.data["media_content_id"] == PLAYLIST["media_content_id"]
            assert call.data["media_content_type"] == "playlist"

    player.update = update
    update(0.7)
    for service in ("volume_set", "play_media", "media_stop", "media_pause"):
        hass.services.async_register("media_player", service, handle)
    return player


async def test_push_quieter_during_duck(
    hass: HomeAssistant, speaker: SimpleNamespace
) -> None:
    card = speaker.card
    assert await music(card, "start", **{**PLAYLIST, "volume": 0.5})
    playback = speaker.monitors.speakers["cam"]
    state = {**MUSIC_STATE, "sound": "speaker", "volume": 50, "volume_max": 80}
    assert await command(card, "music_state", token="live", state=state)
    assert await music(card, "duck")
    assert speaker.calls[-1] == ("volume_set", 0.1)
    await playback.quieter()
    assert speaker.calls[-1] == ("volume_set", 0.07)
    await playback.relax()
    assert speaker.calls[-1] == ("volume_set", 0.35)
    speaker.calls.clear()
    for current in (0.03, None):
        speaker.update(current)
        await playback.quieter()
    assert speaker.calls == []
    assert await music(card, "stop")


async def test_music_timer_without_card(
    hass: HomeAssistant, speaker: SimpleNamespace
) -> None:
    """The original deadline survives reconnect, then even expiry of the sender."""
    card = speaker.card
    assert await music(card, "start", **PLAYLIST)
    playback = speaker.monitors.speakers["cam"]
    timer = playback.timer
    assert timer.when() - hass.loop.time() == pytest.approx(900, abs=1)
    speaker.monitors.disconnect("cam")
    assert not await music(card, "duck")
    assert await command(card, "resume", token="live")
    assert await command(card, "ready", token="live") == {"speaker": PLAYER}
    assert playback.timer is timer
    assert not await music(card, "start", **PLAYLIST)
    speaker.manager.unregister_station("cam")
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=3))
    await hass.async_block_till_done()
    assert not speaker.monitors.sessions
    assert not await playback.adjust(0.8)
    assert speaker.calls == [("volume_set", 0.25), ("play_media", None)]
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=15))
    await hass.async_block_till_done()
    assert speaker.calls[2:] == [("media_stop", None), ("volume_set", 0.7)]
    assert not speaker.monitors.speakers


async def test_music_duck_and_manual_change(
    hass: HomeAssistant, speaker: SimpleNamespace
) -> None:
    card = speaker.card
    assert not await music(card, "duck")
    assert await music(card, "start", **PLAYLIST)
    assert await music(card, "duck")
    first = speaker.monitors.speakers["cam"].duck_timer
    assert await music(card, "duck")
    assert first.cancelled()
    assert await music(card, "volume", volume=0.5)
    assert speaker.calls[2:] == [("volume_set", 0.05), ("volume_set", 0.1)]
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=11))
    await hass.async_block_till_done()
    assert speaker.calls[-1] == ("volume_set", 0.5)
    assert await music(card, "duck")
    speaker.update(0.4)
    assert not await music(card, "duck")
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=11))
    await hass.async_block_till_done()
    assert await music(card, "stop")
    assert speaker.calls[-2:] == [("volume_set", 0.1), ("media_stop", None)]
    assert hass.states.get(PLAYER).attributes["volume_level"] == 0.4
    assert not await music(card, "duck")
    assert card.of("babyphone")[-1]["action"] == "music_stopped"


async def test_music_no_timer(hass: HomeAssistant, speaker: SimpleNamespace) -> None:
    """Stop immediately at session expiry, using pause on a pause-only device."""
    speaker.features = MediaPlayerEntityFeature.PAUSE
    speaker.update(0)
    assert await music(speaker.card, "start", **{**PLAYLIST, "minutes": 0})
    assert speaker.monitors.speakers["cam"].timer is None
    speaker.manager.unregister_station("cam")
    deadline = dt_util.utcnow() + timedelta(seconds=babyphone.RECONNECT_GRACE + 1)
    async_fire_time_changed(hass, deadline)
    await hass.async_block_till_done()
    assert speaker.calls[2:] == [("media_pause", None), ("volume_set", 0)]
    assert not speaker.monitors.speakers


@pytest.mark.parametrize("detached", [True, False])
async def test_music_unload(
    hass: HomeAssistant, speaker: SimpleNamespace, detached: bool
) -> None:
    assert await music(speaker.card, "start", **PLAYLIST)
    assert await music(speaker.card, "duck")
    playback = speaker.monitors.speakers["cam"]
    duck_timer = playback.duck_timer
    if detached:
        speaker.manager.unregister_station("cam")
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=3))
        await hass.async_block_till_done()
        assert not speaker.monitors.sessions
        assert playback.duck_timer is None
        assert speaker.calls[3:] == [("volume_set", 0.25)]
    assert await hass.config_entries.async_unload(speaker.entry.entry_id)
    assert playback.timer.cancelled() and duck_timer.cancelled()
    assert not speaker.monitors.speakers
    assert speaker.calls[-2:] == [("media_stop", None), ("volume_set", 0.7)]
    assert speaker.calls.count(("media_stop", None)) == 1


async def test_music_rights(
    speaker: SimpleNamespace, hass_ws_client: Any, hass_admin_user: Any
) -> None:
    card = speaker.card
    other = await _card(hass_ws_client, "other", "Other")
    assert await command(other, "start", token="other")
    assert await command(other, "ready", token="other")
    for denied in (POLICY_READ, POLICY_CONTROL):
        with patch.object(
            hass_admin_user.permissions,
            "check_entity",
            side_effect=lambda entity, policy, denied=denied: policy != denied,
        ):
            assert not await music(card, "start", **PLAYLIST)
    assert not await music(card, "start", token="stale", **PLAYLIST)
    assert not speaker.calls
    assert await music(card, "start", **PLAYLIST)
    assert not await music(other, "start", token="other", **PLAYLIST)
    assert not await music(other, "stop", token="other")
    forged = await other.cmd(
        MUSIC, station_id="cam", token="live", entity_id=PLAYER, action="stop"
    )
    assert forged["error"]["code"] == "not_owner"
    with patch.object(speaker.manager.get_station("cam"), "user_id", "other"):
        assert not await music(card, "stop")
    with patch.object(hass_admin_user.permissions, "check_entity", return_value=False):
        assert not await music(card, "duck")
        assert not await music(card, "stop")
    assert not await music(card, "volume")
    assert not await music(card, "stop", entity_id="media_player.other")
    assert len(speaker.calls) == 2
    assert await music(card, "stop")


async def test_music_rollback(
    speaker: SimpleNamespace, caplog: pytest.LogCaptureFixture
) -> None:
    card = speaker.card
    speaker.update(None)
    assert not await music(card, "start", **PLAYLIST)
    speaker.features = 0
    speaker.update(0.7)
    assert not await music(card, "start", **PLAYLIST)
    assert not speaker.calls
    speaker.features = MediaPlayerEntityFeature.STOP
    speaker.update(0.7)
    speaker.fail = "volume_set"
    assert not await music(card, "start", **PLAYLIST)
    assert not speaker.monitors.speakers
    speaker.fail = "after_volume"
    assert not await music(card, "start", **PLAYLIST)
    assert speaker.calls[-2:] == [("volume_set", 0.25), ("volume_set", 0.7)]
    speaker.fail = "play_media"
    assert not await music(card, "start", **PLAYLIST)
    assert speaker.calls[-2:] == [("media_stop", None), ("volume_set", 0.7)]
    assert not speaker.monitors.speakers
    speaker.fail = None
    assert await music(card, "start", **PLAYLIST)
    speaker.fail = "volume_set"
    assert not await music(card, "duck")
    assert not await music(card, "volume", volume=0.2)
    speaker.fail = "media_stop"
    assert not await music(card, "stop")
    assert speaker.calls[-1] == ("volume_set", 0.7)
    assert "private media URL" not in caplog.text


async def test_music_interrupted_start(
    hass: HomeAssistant, speaker: SimpleNamespace
) -> None:
    """Closing during volume_set rolls back without starting the track."""
    speaker.fail = "session_end"
    assert not await music(speaker.card, "start", **PLAYLIST)
    await hass.async_block_till_done()
    assert speaker.calls == [("volume_set", 0.25), ("volume_set", 0.7)]
    assert not speaker.monitors.speakers


async def test_music_shutdown(hass: HomeAssistant, speaker: SimpleNamespace) -> None:
    """Exercise the shutdown listener without shutting down the test instance."""
    with patch.object(babyphone, "EVENT_HOMEASSISTANT_STOP", "test_shutdown"):
        assert await music(speaker.card, "start", **PLAYLIST)
    playback = speaker.monitors.speakers["cam"]
    hass.bus.async_fire("test_shutdown")
    await hass.async_block_till_done()
    assert playback.timer.cancelled()
    assert speaker.calls[2:] == [("media_stop", None), ("volume_set", 0.7)]
    assert not speaker.monitors.speakers
    assert "test_shutdown" not in hass.bus.async_listeners()


async def test_outage_and_reload(
    hass: HomeAssistant, hass_ws_client: Any, hass_admin_user: Any
) -> None:
    """Keep routes and verified owners across reload and an interrupted resume."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    monitors = manager.babyphones
    cam = await _card(hass_ws_client, "cam", "Camera")
    viewer = await _card(hass_ws_client, "viewer", "Viewer")
    pushes = []
    hass.services.async_register("notify", "mobile_app_test", pushes.append)
    await hass.services.async_call(
        "chatassistant",
        "babyphone",
        {
            "station_id": "cam",
            "active": True,
            "targets": ["viewer"],
            "phones": ["mobile_app_test"],
            "duration": 7,
        },
        blocking=True,
    )
    token = monitors.sessions["cam"].token
    args = {"source": "cam", "token": token}
    assert await command(cam, "ready", token=token)
    assert await command(viewer, "watch", **args)
    monitors.disconnect("cam")
    deadline = monitors.sessions["cam"].outage
    assert deadline.when() - hass.loop.time() == pytest.approx(30, abs=1)
    assert await command(cam, "resume", token=token)
    assert await command(cam, "ready", token=token)
    assert deadline.cancelled() and not pushes
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    await cam.drain()
    assert [e["action"] for e in cam.of("babyphone")][-2:] == ["suspend", "restore"]
    assert token not in str(await monitors.diagnostics())
    assert token not in repr(monitors.sessions["cam"])
    assert await command(viewer, "resume", **args) == "offline"
    with patch.object(manager.get_station("cam"), "user_id", "another"):
        assert not await command(cam, "resume", token=token)
    with patch.object(manager.get_station("viewer"), "user_id", "another"):
        assert not await command(viewer, "resume", **args)
    assert not await command(cam, "resume", token="other")
    monitors.disconnect("cam")
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=31))
    await hass.async_block_till_done()
    assert len(pushes) == 1
    assert pushes[0].data["data"] == babyphone.critical_push_data()
    assert await command(cam, "resume", token=token)
    assert cam.of("babyphone")[-1]["duration"] == 7
    assert await command(cam, "ready", token=token)
    assert await command(cam, "resume", token=token, probe=True)
    assert await command(viewer, "resume", **args)
    await hass.async_block_till_done()
    assert len(pushes) == 2 and not pushes[-1].data["data"]
    assert pushes[0].data["message"] != pushes[-1].data["message"]
    assert [call.data["title"] for call in pushes] == ["Camera", "Camera"]
    monitors.disconnect("cam")
    assert await command(cam, "stop", token=token)
    await hass.async_block_till_done()
    assert not await monitors.recovery.async_load()
    assert len(pushes) == 2


async def test_saved_phone_and_failed_capture(
    hass: HomeAssistant, hass_ws_client: Any, hass_admin_user: Any
) -> None:
    """A closed viewer receives outages until it opts out, across manager instances."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    cam = await _card(hass_ws_client, "cam", "Camera")
    viewer = await _card(hass_ws_client, "viewer", "Viewer")
    send = AsyncMock()
    hass.data["mobile_app"] = {
        "config_entries": {
            "private": SimpleNamespace(
                data={
                    "device_name": "Test",
                    "device_id": "device",
                    "user_id": hass_admin_user.id,
                }
            )
        },
        "notify": SimpleNamespace(
            registered_targets={"mobile_app_test": "private"},
            async_send_message=send,
        ),
    }
    assert await command(cam, "start", token="one", targets=["viewer"])
    assert await command(cam, "ready", token="one")
    args = {"source": "cam", "token": "one", "video": False}
    assert await command(viewer, "watch", **args)
    assert await command(viewer, "watch", phone="mobile_app_test", **args)
    assert await command(cam, "stop", token="one")
    await hass.async_block_till_done()
    send.assert_not_awaited()
    manager.babyphones = monitors = babyphone.Babyphones(manager)
    assert await command(cam, "start", token="two", targets=["viewer"])
    assert await command(cam, "ready", token="two")
    manager.unregister_station("viewer")
    monitors.disconnect("cam")
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=31))
    await hass.async_block_till_done()
    send.assert_awaited_once()
    assert send.await_args.kwargs["target"] == ["private"]
    assert await command(cam, "stop", token="two", failed=True)
    await hass.async_block_till_done()
    send.assert_awaited_once()
    viewer = await _card(hass_ws_client, "viewer", "Viewer")
    assert await command(cam, "start", token="three", targets=["viewer"])
    assert await command(cam, "ready", token="three")
    await hass.async_block_till_done()
    assert send.await_count == 2 and send.await_args.kwargs["data"] == {}
    args["token"] = "three"
    session = monitors.sessions["cam"]
    assert await command(viewer, "list", link=session.link) == {"cam": "three"}
    assert (await command(viewer, "resume", **args))["phones"][0]["selected"]
    with patch.object(manager.get_station("viewer"), "user_id", "other"):
        await monitors.alert("cam", session, "yamnet", "baby")
    assert send.await_count == 2
    assert await command(viewer, "watch", phone="", **args)
    assert await command(cam, "stop", token="three", failed=True)
    await hass.async_block_till_done()
    assert send.await_count == 2


async def test_alert_isolation_and_urgency(
    hass: HomeAssistant, hass_ws_client: Any, caplog: Any
) -> None:
    entry = await _setup(hass)
    monitors = entry.runtime_data.session_manager.babyphones
    cam = await _card(hass_ws_client, "cam", "Camera")
    calls = []
    hass.services.async_register("notify", "mobile_app_test", calls.append)
    hass.services.async_register("xplora_watch", "send_message", calls.append)
    await hass.services.async_call(
        "chatassistant",
        "babyphone",
        {
            "station_id": "cam",
            "active": True,
            "detect": ["baby", "dog"],
            "phones": ["mobile_app_test", "mobile_app_unavailable"],
            "echo": ["media_player.test"],
            "watch": "sensor.watch",
        },
        blocking=True,
    )
    session = monitors.sessions["cam"]
    assert await command(cam, "ready", token=session.token)
    with (
        patch.object(
            monitors.manager, "send_to_station", side_effect=RuntimeError("secret_ws")
        ),
        patch.object(
            babyphone, "async_announce", side_effect=RuntimeError("secret_body")
        ),
        patch.object(
            babyphone, "async_card_path", side_effect=RuntimeError("secret_path")
        ),
    ):
        for profile in ("baby", "dog"):
            assert await command(
                cam,
                "noise",
                token=session.token,
                trigger="yamnet",
                seconds=2,
                score=0.8,
                profile=profile,
            )
    assert all(
        value not in caplog.text
        for value in ("secret_ws", "secret_body", "secret_path")
    )
    assert sum(c.domain == "xplora_watch" for c in calls) == 2
    phones = [c.data["data"] for c in calls if c.domain == "notify"]
    assert len(phones) == 2
    data = phones[0]
    assert data["push"]["sound"]["critical"] == 1
    assert data["channel"] == "alarm_stream" and data["ttl"] == 0
    assert phones[1]["push"]["interruption-level"] == "time-sensitive"
    settings = {
        "station_id": "cam",
        "action": "list",
        "view": "settings",
        "urgent": False,
    }
    assert not await monitors.command(settings)
    assert await command(cam, "list", view="settings", urgent=False)
    assert not (await command(cam, "list", view="menu"))["urgent"]
    session.cooldowns.clear()
    await monitors.alert("cam", session, "yamnet", "baby")
    phones = [c.data["data"] for c in calls if c.domain == "notify"]
    assert len(phones) == 3 and "channel" not in phones[-1]
    assert await command(cam, "stop", token=session.token, failed=True)
    await hass.async_block_till_done()
    assert len(calls) == 7 and calls[-1].data["data"] == {}


async def test_one_viewer_watches_two_monitors(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """Pause, outage and end of one room never touch the other."""
    entry = await _setup(hass)
    monitors = entry.runtime_data.session_manager.babyphones
    viewer = await _card(hass_ws_client, "viewer", "Viewer")
    cams = {key: await _card(hass_ws_client, key, key) for key in ("cam_a", "cam_b")}
    for source, cam in cams.items():
        assert await command(cam, "start", token=source * 2, targets=["viewer"])
        assert await command(cam, "ready", token=source * 2)
    rooms = {"cam_a": "cam_acam_a", "cam_b": "cam_bcam_b"}
    assert await command(viewer, "list") == rooms
    for source, token in rooms.items():
        assert await command(viewer, "watch", source=source, token=token, video=False)
    sessions = {key: monitors.sessions[key] for key in rooms}

    def sleeping() -> list[bool]:
        return [s.viewers["viewer"].sleeping for s in sessions.values()]

    assert sleeping() == [False, False]
    assert await command(cams["cam_a"], "ready", token=rooms["cam_a"], paused=True)
    await viewer.drain()
    paused = [e for e in viewer.of("babyphone") if e["action"] == "detection"]
    assert {(e["source"], e["paused"]) for e in paused} == {("cam_a", True)}

    monitors.disconnect("cam_a")
    await viewer.drain()
    gone = [e["source"] for e in viewer.of("babyphone") if e["action"] == "offline"]
    assert gone == ["cam_a"]
    assert sleeping() == [True, False]
    args = {"token": rooms["cam_a"], "video": False}
    assert await command(viewer, "resume", source="cam_a", **args) == "offline"
    assert await command(viewer, "list") == {"cam_b": rooms["cam_b"]}
    args = {"token": rooms["cam_b"], "video": False}
    assert isinstance(await command(viewer, "resume", source="cam_b", **args), dict)

    # Closing the working room leaves the one in trouble alone.
    outage = sessions["cam_a"].outage
    assert outage and not outage.cancelled()
    assert await command(viewer, "leave", source="cam_b", token=rooms["cam_b"])
    assert sleeping() == [True, True]
    assert sessions["cam_a"].outage is outage and not outage.cancelled()
    assert sessions["cam_b"].ready and not sessions["cam_b"].paused
    args = {"token": rooms["cam_a"], "video": False}
    assert await command(viewer, "resume", source="cam_a", **args) == "offline"
    assert await command(cams["cam_a"], "resume", token=rooms["cam_a"])
    assert await command(cams["cam_a"], "ready", token=rooms["cam_a"])
    assert isinstance(await command(viewer, "resume", source="cam_a", **args), dict)
    assert sleeping() == [False, True]


async def test_messages_name_the_room(
    hass: HomeAssistant, hass_ws_client: Any, hass_admin_user: Any
) -> None:
    """Two monitors at once: every route tells which of them reports."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    monitors = manager.babyphones
    viewer = await _card(hass_ws_client, "viewer", "Viewer")
    rooms = {"cam_a": "Nursery", "cam_b": "Living room"}
    cams = {key: await _card(hass_ws_client, key, name) for key, name in rooms.items()}
    calls: list[ServiceCall] = []
    for domain, service in (
        ("notify", "mobile_app_test"),
        ("notify", "alexa_media_test"),
        ("xplora_watch", "send_message"),
    ):
        hass.services.async_register(domain, service, calls.append)
    send = AsyncMock()
    hass.data["mobile_app"] = {
        "config_entries": {
            "own": SimpleNamespace(
                data={
                    "device_name": "Own",
                    "device_id": "own",
                    "user_id": hass_admin_user.id,
                }
            )
        },
        "notify": SimpleNamespace(
            registered_targets={"mobile_app_own": "own"}, async_send_message=send
        ),
    }
    for source, cam in cams.items():
        await hass.services.async_call(
            "chatassistant",
            "babyphone",
            {
                "station_id": source,
                "active": True,
                "targets": ["viewer"],
                "phones": ["mobile_app_test"],
                "echo": ["media_player.test"],
                "watch": "sensor.watch",
            },
            blocking=True,
        )
        token = monitors.sessions[source].token
        assert await command(cam, "ready", token=token)
        args = {"source": source, "token": token, "video": False}
        assert await command(viewer, "watch", **args)
        assert await command(viewer, "watch", phone="mobile_app_own", **args)

    def check_delivery(name: str | None, *, noise: bool = False) -> None:
        """Both phones get the same unprefixed body, only noise goes to all routes."""
        (push,) = [call.data for call in calls if call.service == "mobile_app_test"]
        send.assert_awaited_once()
        message = push["message"]
        assert send.await_args.args == (message,)
        assert push.get("title") == send.await_args.kwargs.get("title") == name
        assert not name or name not in message
        spoken = [
            call.data["message"] for call in calls if call.service != "mobile_app_test"
        ]
        expected = f"{name}: {message}" if name else message
        assert spoken == ([expected, expected] if noise else [])
        calls.clear()
        send.reset_mock()

    for source, name in rooms.items():
        await monitors.alert(source, monitors.sessions[source], "yamnet", "baby")
        await hass.async_block_till_done()
        check_delivery(name, noise=True)

    session = monitors.sessions["cam_b"]
    with patch.object(manager, "anonymize_notifications", True):
        session.cooldowns.clear()
        await monitors.alert("cam_b", session, "yamnet", "baby")
        await hass.async_block_till_done()
        check_delivery(None, noise=True)

    # A new owner of the same ID cannot supply a name to the old session.
    station = manager.get_station("cam_b")
    with (
        patch.object(station, "user_id", "other"),
        patch.object(station, "name", "New"),
    ):
        assert await monitors.async_status_push("cam_b", session, "down")
        check_delivery("Living room")

    # A rename after start also applies during an outage.
    assert manager.rename_station("cam_b", "Playroom")
    manager.unregister_station("cam_b")
    manager.quiet.forget({"cam_b"})
    assert await monitors.async_status_push("cam_b", session, "down")
    check_delivery("Playroom")
    assert monitors.sessions["cam_a"].ready and not monitors.sessions["cam_a"].down

    # The session still knows its sender when the directory entry is gone.
    manager.unregister_station("cam_a")
    manager.quiet.forget({"cam_a"})
    other = monitors.sessions["cam_a"]
    assert await monitors.async_status_push("cam_a", other, "down")
    check_delivery("Nursery")

    # An unknown name must never expose an internal ID on any route.
    other.usage.name = "cam_a"
    other.cooldowns.clear()
    await monitors.alert("cam_a", other, "yamnet", "baby")
    await hass.async_block_till_done()
    check_delivery(None, noise=True)


@pytest.mark.parametrize(
    ("scenario", "expected"),
    [
        ("service", "Camera"),
        ("renamed", "Playroom"),
        ("switched", "Camera"),
        # Older sessions have no trusted name until the original sender returns.
        ("legacy", None),
    ],
)
async def test_outage_name_after_restart(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
    scenario: str,
    expected: str | None,
) -> None:
    """The directory and the receiver store can disagree after a restart."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    cam = await _card(hass_ws_client, "cam", "Camera")
    calls: list[ServiceCall] = []
    hass.services.async_register("notify", "mobile_app_test", calls.append)
    switched = scenario in {"switched", "legacy"}
    if switched:
        # Save the original account in the receiver store.
        await command(cam, "list", view="menu")
    await hass.services.async_call(
        "chatassistant",
        "babyphone",
        {"station_id": "cam", "active": True, "phones": ["mobile_app_test"]},
        blocking=True,
    )
    token = manager.babyphones.sessions["cam"].token
    assert await command(cam, "ready", token=token)
    if scenario == "renamed":
        assert manager.rename_station("cam", "Playroom")
    manager.unregister_station("cam")
    if switched:
        await _card(
            hass_ws_client,
            "cam",
            "Replacement",
            access_token=hass_read_only_access_token,
        )
        manager.unregister_station("cam")
    await hass.async_block_till_done()
    assert await hass.config_entries.async_unload(entry.entry_id)
    if scenario == "legacy":
        store = manager.babyphones.recovery
        saved = await store.async_load()
        del saved["sessions"]["cam"]["source_name"]
        del saved["sessions"]["cam"]["viewer_names"]
        await store.async_save(saved)
    manager.babyphones = babyphone.Babyphones(manager)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=32))
    await hass.async_block_till_done()
    assert [call.data.get("title") for call in calls] == [expected]


@pytest.mark.parametrize("echo", ["alexa_media_test", "alexa_media"])
async def test_private_alarm_delivery(
    hass: HomeAssistant,
    hass_ws_client: Any,
    caplog: pytest.LogCaptureFixture,
    echo: str,
) -> None:
    """A provider can fail with the full message without leaking the alert."""
    entry = await _setup(hass)
    monitors = entry.runtime_data.session_manager.babyphones
    cam = await _card(hass_ws_client, "cam", "PrivateRoom")
    calls: list[ServiceCall] = []

    async def fail(call: ServiceCall) -> None:
        calls.append(call)
        raise RuntimeError(call.data["message"])

    @callback
    def phone(call: ServiceCall) -> None:
        assert call.data["validated"]
        calls.append(call)

    hass.services.async_register("notify", echo, fail)
    hass.services.async_register(
        "notify",
        "mobile_app_test",
        phone,
        vol.Schema(
            {vol.Optional("validated", default=True): bool}, extra=vol.ALLOW_EXTRA
        ),
    )
    hass.services.async_register(
        "notify",
        "mobile_app_response",
        calls.append,
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register("xplora_watch", "send_message", calls.append)
    await hass.services.async_call(
        "chatassistant",
        "babyphone",
        {
            "station_id": "cam",
            "active": True,
            "phones": ["mobile_app_test", "mobile_app_response"],
            "echo": ["media_player.test"],
            "watch": "sensor.watch",
        },
        blocking=True,
    )
    session = monitors.sessions["cam"]
    assert await command(cam, "ready", token=session.token)
    events = []
    hass.bus.async_listen(EVENT_CALL_SERVICE, events.append)
    caplog.clear()
    await monitors.alert("cam", session, "yamnet", "baby")
    assert await monitors.async_status_push("cam", session, "down")
    await hass.async_block_till_done()
    assert sorted(c.service for c in calls) == [
        echo,
        "mobile_app_test",
        "mobile_app_test",
        "send_message",
    ]
    assert all("PrivateRoom" in str(c.data) for c in calls)
    assert "Echo announcement failed (RuntimeError)" in caplog.text
    assert "PrivateRoom" not in caplog.text
    assert not [e for e in events if e.data["domain"] in {"notify", "xplora_watch"}]


async def test_new_manager_restores_only_verified_sender(
    hass: HomeAssistant, hass_ws_client: Any, hass_admin_user: Any
) -> None:
    """A fresh instance can recover a live camera without restoring admin status."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    cam = await _card(hass_ws_client, "cam", "Camera")
    viewer = await _card(hass_ws_client, "viewer", "Viewer")
    args = {"source": "cam", "token": "private-token"}
    assert await command(cam, "start", token=args["token"], targets=["viewer"])
    assert await command(cam, "ready", token=args["token"])
    assert await command(viewer, "watch", **args)
    assert await command(cam, "music_state", token=args["token"], state=MUSIC_STATE)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_unload(entry.entry_id)
    saved = await manager.babyphones.recovery.async_load()
    assert MUSIC_STATE["title"] not in str(saved)
    manager.babyphones = monitors = babyphone.Babyphones(manager)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert not await command(cam, "resume", token="other")
    assert await command(viewer, "resume", **args) == "offline"
    hass_admin_user.groups = []
    hass_admin_user.is_owner = False
    assert await command(cam, "resume", token=args["token"])
    assert await command(cam, "ready", token=args["token"])
    assert not await command(cam, "weights", token=args["token"])
    assert await command(viewer, "resume", **args)
    assert len(music_events(viewer, "music_state")) == 1
    assert await command(viewer, "music_command", **args, command="play")
    assert await command(cam, "music_state", token=args["token"], state=MUSIC_STATE)
    await viewer.drain()
    assert len(music_events(viewer, "music_state")) == 2
    assert await command(cam, "stop", token=args["token"])
    await hass.async_block_till_done()
    assert not await monitors.recovery.async_load()


async def test_partial_recovery(
    hass: HomeAssistant, hass_ws_client: Any, caplog: pytest.LogCaptureFixture
) -> None:
    """Discard a broken grant without leaking it or losing the next sender."""
    entry = await _setup(hass)
    monitors = entry.runtime_data.session_manager.babyphones
    cam = await _card(hass_ws_client, "cam", "Camera")
    assert await command(cam, "start", token="valid")
    assert await command(cam, "ready", token="valid")
    await hass.async_block_till_done()
    assert await hass.config_entries.async_unload(entry.entry_id)
    saved = await monitors.recovery.async_load()
    saved["sessions"] = {
        "private-source": {"token": "private-token"},
        **saved["sessions"],
    }
    await monitors.recovery.async_save(saved)
    assert await hass.config_entries.async_setup(entry.entry_id)
    assert await command(cam, "resume", token="valid")
    logs = [r for r in caplog.records if r.name == babyphone.__name__]
    assert any("Skipping baby monitor session (" in r.message for r in logs)
    assert all(
        "private-token" not in r.message
        and "private-source" not in r.message
        and not r.exc_info
        for r in logs
    )
    assert set((await monitors.recovery.async_load())["sessions"]) == {"cam"}
    assert await command(cam, "ready", token="valid")
    assert await command(cam, "stop", token="valid")


async def test_recovery_load_failure(
    hass: HomeAssistant, hass_ws_client: Any, caplog: pytest.LogCaptureFixture
) -> None:
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    cam = await _card(hass_ws_client, "cam", "Camera")
    monitors = manager.babyphones
    with patch.object(
        monitors.recovery, "async_load", side_effect=ValueError("secret")
    ):
        assert await hass.config_entries.async_reload(entry.entry_id)
        # An unknown session would make the card forget its token.
        result = await cam.cmd(WS, station_id=cam.station_id, action="list")
        assert not result["success"]
        assert result["error"]["translation_key"] == "babyphone_unavailable"
        result = await cam.cmd(
            "chatassistant/babyphone_server", name="Test", data={"action": "stop"}
        )
        assert result["success"] and result["result"] is False
    assert "Baby monitor recovery failed (ValueError)" in caplog.text
    assert "secret" not in caplog.text
    # Read again on the next use.
    assert await command(cam, "list") == {}


async def test_receivers_unreadable(
    hass: HomeAssistant, hass_ws_client: Any, hass_admin_user: Any
) -> None:
    """Missing receiver choices neither cost the sessions nor get overwritten."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    cam = await _card(hass_ws_client, "cam", "Camera")
    await _card(hass_ws_client, "viewer", "Viewer")
    assert await command(cam, "start", token="valid", targets=["viewer"])
    assert await command(cam, "ready", token="valid")
    await hass.async_block_till_done()
    assert await hass.config_entries.async_unload(entry.entry_id)
    stored = await manager.babyphones.receivers.async_load()
    manager.babyphones = monitors = babyphone.Babyphones(manager)
    with patch.object(monitors.receivers, "async_load", side_effect=OSError("secret")):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert "cam" in monitors.sessions
        assert monitors._at_started
        assert await command(cam, "resume", token="valid")
        # Choices that could not be read are never replaced.
        result = await cam.cmd(
            WS, station_id="cam", action="list", view="settings", urgent=False
        )
        assert not result["success"]
        assert result["error"]["translation_key"] == "babyphone_unavailable"
    assert await monitors.receivers.async_load() == stored
    assert await command(cam, "list", view="settings", urgent=False)
    assert monitors.urgent is False


async def test_paused_detection(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """Suspended Web Audio and lost transport share one outage deadline."""
    entry = await _setup(hass)
    monitors = entry.runtime_data.session_manager.babyphones
    cam = await _card(hass_ws_client, "cam", "Camera")
    viewer = await _card(hass_ws_client, "viewer", "Viewer")
    pushes = []
    hass.services.async_register("notify", "mobile_app_test", pushes.append)
    await hass.services.async_call(
        "chatassistant",
        "babyphone",
        {
            "station_id": "cam",
            "active": True,
            "targets": ["viewer"],
            "phones": ["mobile_app_test"],
        },
        blocking=True,
    )
    session = monitors.sessions["cam"]
    token = session.token
    args = {"source": "cam", "token": token, "video": True}
    assert await command(cam, "ready", token=token, paused=True)
    assert (await command(viewer, "watch", **args))["paused"]
    assert await command(cam, "offer", peer="viewer", token=token, sdp="offer")
    assert not await command(viewer, "ready", source="cam", token=token, paused=False)
    first = session.outage
    assert first.when() - hass.loop.time() == pytest.approx(30, abs=1)
    assert await command(cam, "ready", token=token, paused=False)
    assert first.cancelled() and not pushes
    assert await command(cam, "ready", token=token, paused=True)
    deadline = session.outage
    assert await command(cam, "ready", token=token, paused=True)
    assert session.outage is deadline
    await viewer.drain()
    events = [e for e in viewer.of("babyphone") if e["action"] == "detection"]
    assert [e["paused"] for e in events] == [False, True]
    assert await command(viewer, "answer", source="cam", token=token, sdp="answer")
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=31))
    await hass.async_block_till_done()
    assert len(pushes) == 1 and pushes[0].data["data"] == babyphone.critical_push_data()
    assert await command(cam, "offer", peer="viewer", token=token, sdp="offer")
    monitors.disconnect("cam")
    assert session.warned and session.outage is None
    assert await hass.config_entries.async_reload(entry.entry_id)
    assert await command(cam, "resume", token=token)
    assert await command(cam, "ready", token=token, paused=True)
    assert (await command(viewer, "resume", **args))["paused"]
    await hass.async_block_till_done()
    assert len(pushes) == 1
    assert await command(cam, "ready", token=token, paused=False)
    assert await command(cam, "ready", token=token, paused=False)
    await hass.async_block_till_done()
    assert len(pushes) == 2 and not pushes[1].data["data"]
    assert await command(cam, "stop", token=token)


async def test_battery_warning(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """Report each drop once, never as an outage and not again after a reload."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    monitors = manager.babyphones
    cam = await _card(hass_ws_client, "cam", "Camera")
    viewer = await _card(hass_ws_client, "viewer", "Viewer")
    pushes: list[ServiceCall] = []
    hass.services.async_register("notify", "mobile_app_test", pushes.append)
    await hass.services.async_call(
        "chatassistant",
        "babyphone",
        {
            "station_id": "cam",
            "active": True,
            "targets": ["viewer"],
            "phones": ["mobile_app_test"],
        },
        blocking=True,
    )
    token = monitors.sessions["cam"].token
    args = {"source": "cam", "token": token}

    async def report(level: int, charging: bool | None) -> int:
        """Return the number of pushes so far."""
        state = {"level": level, "charging": charging}
        assert await command(cam, "battery", token=token, battery=state)
        await hass.async_block_till_done()
        return len(pushes)

    unplugged = {"level": 60, "charging": False}
    assert not await command(cam, "battery", token=token, battery=unplugged)
    assert await command(cam, "ready", token=token)
    assert not await command(cam, "battery", token=token)
    assert "battery" not in await command(viewer, "watch", video=False, **args)
    assert not await command(viewer, "battery", battery=unplugged, **args)
    for wrong in ({"level": 101, "charging": True}, {"level": 5}, {"level": True}):
        result = await cam.cmd(
            WS, station_id="cam", action="battery", token=token, battery=wrong
        )
        assert not result["success"]
    # Unknown values and a low but rising level are no reason to warn.
    assert await command(cam, "battery", token=token, battery=None)
    assert await report(80, None) == 0
    assert await report(100, True) == 0

    with patch.object(babyphone, "monotonic", return_value=1000.0) as clock:
        monitors.sessions["cam"].plugged_at = 990.0
        assert await report(60, False) == 1
        assert await report(59, False) == 1
        assert await report(59, True) == 1
        clock.return_value += 60
        assert await report(59, False) == 1  # Loose plug.
        assert await report(59, True) == 1
        clock.return_value += 300
        assert await report(59, False) == 2
    assert pushes[0].data["data"] == {}
    assert "60" in pushes[0].data["message"]
    assert await report(20, False) == 2
    assert await report(19, False) == 3
    assert pushes[2].data["message"] != pushes[1].data["message"]
    assert await report(20, False) == 3
    assert await report(18, False) == 3
    result = await command(viewer, "watch", video=False, **args)
    assert result["battery"] == {"level": 18, "low": True}
    await viewer.drain()
    events = [e for e in viewer.of("babyphone") if e["action"] == "battery"]
    assert events[0]["battery"] == {"level": 60, "low": False}
    assert None in [e["battery"] for e in events]
    assert all(e["action"] != "alert" for e in viewer.of("babyphone"))

    # Plugging it in ends the notice at once, not only above the limit.
    assert await report(18, True) == 3
    assert monitors.sessions["cam"].battery_issue() is None
    assert await report(18, False) == 3
    monitors.disconnect("cam")
    assert monitors.sessions["cam"].battery_issue() is None
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert await command(cam, "resume", token=token)
    assert await command(cam, "ready", token=token)
    assert await report(17, False) == 3
    # Charging far enough arms the next warning, a weak charger still triggers it.
    assert await report(25, True) == 3
    assert await report(19, True) == 4
    assert await report(18, True) == 4
    assert (await command(viewer, "resume", video=False, **args))["battery"]["low"]
    assert await report(19, True) == 4
    assert "battery" not in await command(viewer, "resume", video=False, **args)
    assert await command(cam, "stop", token=token)


async def test_battery_start_low(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """One message covers both reasons, and charging from low stays silent."""
    entry = await _setup(hass)
    monitors = entry.runtime_data.session_manager.babyphones
    cam = await _card(hass_ws_client, "cam", "Camera")
    with patch.object(
        monitors, "async_status_push", AsyncMock(return_value=None)
    ) as push:
        for token, charging, expected in (
            ("a", True, 0),
            ("b", False, 1),
            ("c", None, 2),
        ):
            assert await command(cam, "start", token=token)
            assert await command(cam, "ready", token=token)
            state = {"level": 10, "charging": charging}
            assert await command(cam, "battery", token=token, battery=state)
            assert push.call_count == expected
            assert await command(cam, "stop", token=token)
        assert all(call.args[2] == "low" for call in push.call_args_list)


async def _talk_setup(
    hass: HomeAssistant, hass_ws_client: Any
) -> tuple[Any, Card, list[Card], dict[str, Any]]:
    entry = await _setup(hass)
    monitors = entry.runtime_data.session_manager.babyphones
    cam, *viewers = [
        await _card(hass_ws_client, key, key) for key in ("cam", "one", "two", "other")
    ]
    await hass.services.async_call(
        "chatassistant",
        "babyphone",
        {"station_id": "cam", "active": True, "targets": ["one", "two"]},
        blocking=True,
    )
    args = {"source": "cam", "token": monitors.sessions["cam"].token}
    assert await command(cam, "ready", token=args["token"])
    for viewer in viewers[:2]:
        assert await command(viewer, "watch", **args, video=False, talk=True)
        assert await _offer(cam, viewer, args["token"], talk=True)
    return monitors, cam, viewers, args


async def _offer(cam: Card, viewer: Card, token: str, **data: Any) -> Any:
    return await command(
        cam, "offer", peer=viewer.station_id, token=token, sdp="offer", **data
    )


async def _seen(card: Card, *actions: str) -> list[dict[str, Any]]:
    await card.drain()
    return [e for e in card.of("babyphone") if e["action"] in actions]


async def test_talk_is_one_turn_for_connected_viewers(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    monitors, cam, (one, two, other), args = await _talk_setup(hass, hass_ws_client)
    session = monitors.sessions["cam"]
    assert [e.get("talk") for e in await _seen(cam, "watch")] == [True, True]
    assert (await _seen(one, "offer"))[-1]["talk"] is True
    assert not await command(other, "talk", **args)
    assert not await command(cam, "talk", token=args["token"])
    assert await command(one, "talk", **args) is True
    assert await command(two, "talk", **args) == "busy"
    # Only the talking device can end its turn
    assert await command(two, "talk_end", **args)
    assert session.talker == "one"
    assert await command(one, "talk_end", **args)
    assert session.talker is None and session.talk_timer is None
    events = await _seen(cam, "talk", "talk_end")
    assert [(e["action"], e.get("peer")) for e in events] == [
        ("talk", "one"),
        ("talk_end", None),
    ]
    assert events[0]["seconds"] == 60 and events[1]["quiet"] == 2
    # An older card names no volume, the one in the room then decides.
    assert "volume" not in events[0]
    assert await command(two, "talk", volume=40, **args) is True
    assert (await _seen(cam, "talk"))[-1]["volume"] == 40
    # The browser in the nursery refuses to play
    assert await command(cam, "talk_end", token=args["token"])
    assert (await _seen(two, "talk_end"))[-1]["reason"] == "blocked"
    assert await command(cam, "stop", token=args["token"])


async def test_talk_expires_and_needs_a_break(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    monitors, cam, (one, *_), args = await _talk_setup(hass, hass_ws_client)
    session = monitors.sessions["cam"]
    assert await command(one, "talk", **args) is True
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=61))
    await hass.async_block_till_done()
    assert session.talker is None
    assert (await _seen(one, "talk_end"))[-1]["reason"] == "expired"
    assert len(await _seen(cam, "talk_end")) == 1
    assert await command(one, "talk", **args) == "busy"
    session.talk_rest = 0
    assert await command(one, "talk", **args) is True
    assert await command(cam, "stop", token=args["token"])


@pytest.mark.parametrize("way", ["gone", "leave", "again", "removed", "camera", "stop"])
async def test_talk_ends_with_the_connection(
    hass: HomeAssistant, hass_ws_client: Any, way: str
) -> None:
    monitors, cam, (one, *_), args = await _talk_setup(hass, hass_ws_client)
    session = monitors.sessions["cam"]
    assert await command(one, "talk", **args) is True
    if way == "gone":
        monitors.manager.unregister_station("one")
    elif way == "leave":
        assert await command(one, "leave", **args)
    elif way == "again":
        assert await command(one, "resume", **args, video=False)
        assert not await command(one, "talk", **args), "the new connection is silent"
    elif way == "removed":
        assert await command(cam, "leave", token=args["token"], peer="one")
    elif way == "camera":
        monitors.disconnect("cam")
    else:
        assert await command(cam, "stop", token=args["token"])
    assert session.talker is None and session.talk_timer is None
    if way not in ("camera", "stop"):
        assert len(await _seen(cam, "talk_end")) == 1
        assert await command(cam, "stop", token=args["token"])
    monitors.stop("cam")


async def test_older_cards_negotiate_as_before(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    _, cam, (one, *_), args = await _talk_setup(hass, hass_ws_client)
    assert await command(one, "watch", **args, video=False)
    assert "talk" not in (await _seen(cam, "watch"))[-1]
    assert await _offer(cam, one, args["token"], talk=True)
    offer = (await _seen(one, "offer"))[-1]
    assert offer.keys() == {
        "event_type",
        "action",
        "peer",
        "token",
        "sdp",
        *(offer.keys() & {"station_id"}),
    }
    assert not await command(one, "talk", **args)
    # An older sender never announces a way back
    assert await command(one, "watch", **args, video=False, talk=True)
    assert await _offer(cam, one, args["token"])
    assert not await command(one, "talk", **args)
    assert await command(cam, "stop", token=args["token"])


async def test_talk_lowers_the_speaker(
    hass: HomeAssistant, speaker: SimpleNamespace, hass_ws_client: Any
) -> None:
    session = speaker.monitors.sessions["cam"]
    session.viewers["one"] = babyphone.Viewer("user", voice=True)
    assert await music(speaker.card, "start", **PLAYLIST)
    assert speaker.monitors._start_talk(session, "cam", "one") is True
    await hass.async_block_till_done()
    assert speaker.calls[-1] == ("volume_set", 0.05)
    playback = speaker.monitors.speakers["cam"]
    # A cry alarm that was still on its way must not end this after 10 s
    assert await music(speaker.card, "duck")
    assert playback.duck_timer.when() - hass.loop.time() > 55
    speaker.monitors._end_talk(session, "cam", "one")
    await hass.async_block_till_done()
    assert speaker.calls[-1] == ("volume_set", 0.25)
    assert playback.duck_timer is None
    assert await music(speaker.card, "stop")


SEARCH = "chatassistant/babyphone_search"


@pytest.fixture
def assistant(hass: HomeAssistant, speaker: SimpleNamespace) -> SimpleNamespace:
    """Turn the test speaker into a player of Music Assistant."""
    entry = MockConfigEntry(domain="music_assistant")
    entry.add_to_hass(hass)
    hass.states.async_remove(PLAYER)
    er.async_get(hass).async_get_or_create(
        "media_player",
        "music_assistant",
        "one",
        suggested_object_id=PLAYER.split(".")[1],
        config_entry=entry,
    )
    speaker.update(0.7)
    speaker.assistant = entry
    speaker.played = []

    async def play(call: ServiceCall) -> None:
        speaker.calls.append((call.service, None))
        speaker.played.append(call.data)

    async def shuffle(call: ServiceCall) -> None:
        speaker.calls.append((call.service, call.data["shuffle"]))

    hass.services.async_register("media_player", "play_media", play)
    hass.services.async_register("media_player", "shuffle_set", shuffle)
    return speaker


async def test_music_assistant_playback(
    hass: HomeAssistant, assistant: SimpleNamespace
) -> None:
    card = assistant.card
    state = hass.states.get(PLAYER)
    hass.states.async_set(PLAYER, "idle", {**state.attributes, "shuffle": False})
    assert await music(card, "start", **PLAYLIST, shuffle=True, similar=True)
    # Shuffle comes first, otherwise the first track is always the same
    assert assistant.calls == [
        ("volume_set", 0.25),
        ("shuffle_set", True),
        ("play_media", None),
    ]
    data = assistant.played[0]
    assert (data["enqueue"], data["extra"]) == ("replace", {"radio_mode": True})
    assert await music(card, "stop")
    assert assistant.calls[-1] == ("shuffle_set", False)
    # An older card says nothing about the order
    hass.states.async_set(PLAYER, "idle", {**state.attributes, "shuffle": True})
    assert await music(card, "start", **PLAYLIST)
    assert "extra" not in assistant.played[1]
    assert await music(card, "stop")
    assert [c for c in assistant.calls if c[0] == "shuffle_set"] == [
        ("shuffle_set", True),
        ("shuffle_set", False),
    ]


async def test_music_assistant_search(
    hass: HomeAssistant, assistant: SimpleNamespace, hass_admin_user: Any
) -> None:
    calls = []

    async def search(call: ServiceCall) -> dict[str, Any]:
        calls.append(dict(call.data))
        if call.data.get("name") == "broken":
            raise RuntimeError("private media URL")
        song = {"uri": "x://track/1", "name": "Moon", "media_type": "track"}
        return {
            "tracks": [{**song, "artists": [{"name": "Band"}], "image": "http://x"}],
            "playlists": [{"uri": "x://playlist/1", "name": "Sleep"}, {"uri": None}],
        }

    async def library(call: ServiceCall) -> dict[str, Any]:
        calls.append(dict(call.data))
        return {"items": [{"uri": "library://playlist/3", "name": "Lullabies"}]}

    for name, handler in (("search", search), ("get_library", library)):
        hass.services.async_register(
            "music_assistant", name, handler, supports_response=SupportsResponse.ONLY
        )

    async def ask(query: str, entity: str = PLAYER, card: Any = assistant.card) -> Any:
        data = {"station_id": card.station_id, "entity_id": entity, "query": query}
        response = await card.cmd(SEARCH, **data)
        assert response["success"], response
        return response["result"]

    playlist = {"uri": "x://playlist/1", "name": "Sleep", "type": "playlist"}
    song = {"uri": "x://track/1", "name": "Moon", "type": "track", "artist": "Band"}
    assert await ask(" moon ") == [playlist, song]
    assert (await ask(""))[0]["name"] == "Lullabies"
    assert {c["config_entry_id"] for c in calls} == {assistant.assistant.entry_id}
    assert calls[0]["name"] == "moon" and calls[1]["media_type"] == "playlist"
    assert await ask("broken") is None
    # Only players of Music Assistant, and only those this account may use
    assert await ask("moon", "media_player.other") is None
    with patch.object(hass_admin_user.permissions, "check_entity", return_value=False):
        assert await ask("moon") is None
    assert len(calls) == 3


async def test_music_fades_out(hass: HomeAssistant, speaker: SimpleNamespace) -> None:
    """The last minute gets quieter, then the old volume returns."""
    card = speaker.card
    assert await music(card, "start", **PLAYLIST)
    playback = speaker.monitors.speakers["cam"]
    assert playback.fader.when() - hass.loop.time() == pytest.approx(840, abs=1)

    async def left(seconds: float) -> float:
        playback.timer.cancel()
        playback.timer = hass.loop.call_later(seconds, playback.end)
        await playback._fade()
        return hass.states.get(PLAYER).attributes["volume_level"]

    assert await left(30) == pytest.approx(0.12, abs=0.011)
    assert playback.fader.when() - hass.loop.time() == pytest.approx(5, abs=1)
    # Crying lowers it further, and does not bring the full volume back
    assert await music(card, "duck")
    assert hass.states.get(PLAYER).attributes["volume_level"] <= 0.03
    playback.duck_timer.cancel()
    await playback._unduck(playback.duck_timer)
    assert hass.states.get(PLAYER).attributes["volume_level"] < 0.13
    # A longer timer takes the fade back
    assert await music(card, "timer", minutes=30)
    await playback._fade()
    assert hass.states.get(PLAYER).attributes["volume_level"] == 0.25
    # A slow player still reports the step before
    await left(30)
    before = playback.applied
    await left(10)
    speaker.update(before)
    assert await music(card, "stop")
    assert hass.states.get(PLAYER).attributes["volume_level"] == 0.7


async def test_music_fade_respects_the_remote(
    hass: HomeAssistant, speaker: SimpleNamespace
) -> None:
    assert await music(speaker.card, "start", **PLAYLIST)
    playback = speaker.monitors.speakers["cam"]
    playback.timer.cancel()
    playback.timer = hass.loop.call_later(20, playback.end)
    speaker.update(0.4)
    await playback._fade()
    assert hass.states.get(PLAYER).attributes["volume_level"] == 0.4
    assert await music(speaker.card, "stop")
    assert hass.states.get(PLAYER).attributes["volume_level"] == 0.4
