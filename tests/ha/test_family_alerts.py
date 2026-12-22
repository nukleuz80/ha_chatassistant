from __future__ import annotations

from typing import Any
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_announce_with_replies import _phones
from test_live_call_log import _setup

from custom_components.chatassistant.announce import in_quiet_time
from custom_components.chatassistant.friends import Friend
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.util import dt as dt_util

HELP = "binary_sensor.test_help"
SMOKE = "binary_sensor.test_smoke"
URL = "https://family.example"
NOTIFY = (
    "custom_components.chatassistant.family_alerts.persistent_notification.async_create"
)


async def test_options(hass: HomeAssistant) -> None:
    MockConfigEntry(domain="mobile_app", data={"device_name": "First"}).add_to_hass(
        hass
    )
    hass.services.async_register("notify", "mobile_app_first", lambda call: None)
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    assert manager.remote.family_alerts is None
    assert "error" in await manager._async_handle_partner_signal(
        {"action": "family_alert", "kind": "help"}, None
    )
    friend = manager.friends.add("Shared", URL, "shared", None)
    manager.friends.add("Personal", URL, "personal", "user")
    manager.friends.add_room("Room", "test_room_123", None)
    api = hass.config_entries.options
    flow = await api.async_init(entry.entry_id)
    key = flow["flow_id"]
    await api.async_configure(key, {"next_step_id": "house"})
    form = await api.async_configure(key, {"next_step_id": "family_alerts"})
    schema = form["data_schema"]
    assert not schema({})["send"] and not schema({})["receive"]
    assert schema({})["loud"] and not schema({})["announce"]
    assert not schema({}).get("phones")
    assert schema.schema["phones"].config["options"] == [
        {"value": "mobile_app_first", "label": "First"}
    ]
    assert schema.schema["friend"].config["options"] == [
        {"value": friend.friend_id, "label": "Shared"}
    ]
    error = await api.async_configure(key, {"send": True})
    assert error["errors"] == {
        "friend": "family_friend_required",
        "base": "family_sensor_required",
    }
    settings = {
        "friend": friend.friend_id,
        "send": True,
        "receive": True,
        "loud": True,
        "phones": ["mobile_app_first"],
        "announce": True,
        "help": HELP,
    }
    error = await api.async_configure(key, {**settings, "smoke": HELP})
    assert error["errors"] == {"smoke": "family_duplicate"}
    await api.async_configure(key, settings.copy())
    await hass.async_block_till_done()
    assert entry.options["family_alerts"] == settings
    flow = await api.async_init(entry.entry_id)
    key = flow["flow_id"]
    await api.async_configure(key, {"next_step_id": "house"})
    form = await api.async_configure(key, {"next_step_id": "family_alerts"})
    assert form["data_schema"]({})["announce"]
    field = next(k for k in form["data_schema"].schema if k == "phones")
    assert field.description["suggested_value"] == settings["phones"]
    await api.async_configure(key, {"send": False, "receive": False})
    await hass.async_block_till_done()
    assert entry.options["family_alerts"] == {}
    assert entry.runtime_data.session_manager.remote.family_alerts is None


async def test_send(hass: HomeAssistant) -> None:
    entry = await _setup(
        hass,
        family_alerts={
            "friend": "a",
            "send": True,
            "help": HELP,
            "smoke": SMOKE,
        },
    )
    manager = entry.runtime_data.session_manager
    friend = Friend("a", "Shared", URL, "shared")
    manager.friends.friends["a"] = friend
    remote = manager.remote
    assert "error" in await manager._async_handle_partner_signal(
        {"action": "family_alert", "kind": "help"}, friend
    )
    with patch.object(remote, "_async_post_remote") as post, patch(NOTIFY) as notify:
        post.return_value = {"status": "received"}
        for state in ("on", "unavailable", "on", "off", "on", "off", "on"):
            hass.states.async_set(HELP, state, {"private": "hidden"})
            await hass.async_block_till_done()
        post.assert_awaited_once_with(
            URL,
            "shared",
            "family_alert",
            {"kind": "help"},
            timeout=12,
            queueable=False,
            quiet=True,
        )
        notify.assert_not_called()
        post.return_value = None
        hass.states.async_set(SMOKE, "off")
        hass.states.async_set(SMOKE, "on")
        await hass.async_block_till_done()
        assert post.await_args.args[3] == {"kind": "smoke"}
        assert (
            notify.call_args.kwargs["notification_id"] == "chatassistant_family_failed"
        )
        assert await hass.config_entries.async_unload(entry.entry_id)
        assert remote.family_alerts is None
        hass.states.async_set(HELP, "off")
        hass.states.async_set(HELP, "on")
        await hass.async_block_till_done()
        assert post.await_count == 2


async def test_receive(hass: HomeAssistant, hass_client_no_auth: Any) -> None:
    entry = await _setup(hass, family_alerts={"friend": "a", "receive": True})
    manager = entry.runtime_data.session_manager
    friend = Friend("a", "Shared", URL, "shared")
    other = Friend("b", "Other", URL, "other")
    manager.friends.friends.update(a=friend, b=other)
    signal = {"action": "family_alert", "kind": "help", "text": "untrusted"}
    handle = manager._async_handle_partner_signal
    client = await hass_client_no_auth()
    with patch(NOTIFY) as notify:
        for sender in (None, other):
            assert "error" in await handle(signal, sender)
        for kind in ([], "unknown"):
            assert "error" in await handle({**signal, "kind": kind}, friend)
        notify.assert_not_called()
        for _ in range(2):
            response = await client.post(
                "/api/chatassistant/remote_signal",
                headers={"X-ChatAssistant-Key": friend.secret},
                json=signal,
            )
            assert await response.json() == {"status": "received"}
        notify.assert_called_once()
        assert "untrusted" not in str(notify.call_args)
        await handle({**signal, "kind": "smoke"}, friend)
        assert notify.call_count == 2
        del manager.friends.friends["a"]
        assert "error" in await handle(signal, friend)


@pytest.mark.parametrize(
    ("language", "kind", "expected"),
    [
        ("de", "help", "Shared · Hilferuf um 23:15 Uhr"),
        ("en", "smoke", "Shared · Smoke alarm at 23:15"),
    ],
)
async def test_critical_alert_during_quiet_time(
    hass: HomeAssistant, freezer: Any, language: str, kind: str, expected: str
) -> None:
    hass.config.language = language
    push = _phones(hass)
    echo: list[ServiceCall] = []
    hass.services.async_register("notify", "alexa_media", echo.append)
    entry = await _setup(
        hass,
        family_alerts={
            "friend": "a",
            "receive": True,
            "phones": ["mobile_app_first"],
            "announce": True,
        },
        announce_echos=["media_player.test"],
        announce_quiet_from="22:00:00",
        announce_quiet_to="07:00:00",
    )
    manager = entry.runtime_data.session_manager
    freezer.move_to(dt_util.now().replace(hour=23, minute=15))
    assert in_quiet_time(manager.announce_quiet_from, manager.announce_quiet_to)
    friend = Friend("a", "Shared", URL, "shared")
    manager.friends.friends["a"] = friend
    handle = manager._async_handle_partner_signal
    signal = {"action": "family_alert", "kind": kind, "text": "untrusted"}
    with patch(NOTIFY) as notify:
        assert await handle({**signal, "action": "chat_message"}, friend) == {
            "status": "ok"
        }
        assert "error" in await handle(signal, Friend("b", "Other", URL, "other"))
        await hass.async_block_till_done()
        push.assert_not_awaited()
        assert not echo
        notify.assert_not_called()
        for _ in range(2):
            assert await handle(signal, friend) == {"status": "received"}
        await hass.async_block_till_done()
        notify.assert_called_once()
        push.assert_awaited_once_with(
            expected,
            title=notify.call_args.kwargs["title"],
            target=["first"],
            data={
                "push": {
                    "sound": {"name": "default", "critical": 1, "volume": 1.0},
                    "interruption-level": "critical",
                },
                "channel": "alarm_stream",
                "priority": "high",
                "ttl": 0,
            },
        )
        assert len(echo) == 1
        assert echo[0].data["target"] == ["media_player.test"]
        assert echo[0].data["message"] == notify.call_args.args[1]
        assert "Shared" not in echo[0].data["message"]


@pytest.mark.parametrize(
    "settings",
    [
        {},
        {"loud": False, "phones": ["mobile_app_first"], "announce": True},
    ],
)
async def test_local_only(hass: HomeAssistant, settings: dict[str, Any]) -> None:
    push = _phones(hass)
    entry = await _setup(
        hass,
        family_alerts={"friend": "a", "receive": True, **settings},
        announce_echos=["media_player.test"],
        push_targets=["mobile_app_first"],
    )
    manager = entry.runtime_data.session_manager
    friend = Friend("a", "Shared", URL, "shared")
    manager.friends.friends["a"] = friend
    with (
        patch(NOTIFY) as notify,
        patch("custom_components.chatassistant.family_alerts.async_announce") as echo,
    ):
        await manager._async_handle_partner_signal(
            {"action": "family_alert", "kind": "smoke"}, friend
        )
        await hass.async_block_till_done()
        notify.assert_called_once()
        push.assert_not_awaited()
        echo.assert_not_awaited()


async def test_independent_phones(hass: HomeAssistant, caplog: Any) -> None:
    push = _phones(hass)
    push.side_effect = [RuntimeError("private content"), None]
    entry = await _setup(
        hass,
        family_alerts={
            "friend": "a",
            "receive": True,
            "phones": [
                "mobile_app_first",
                "mobile_app_missing",
                "mobile_app_second",
                "mobile_app_second",
            ],
        },
        anonymize_notifications=True,
    )
    manager = entry.runtime_data.session_manager
    friend = Friend("a", "Shared", URL, "shared")
    manager.friends.friends["a"] = friend
    await manager._async_handle_partner_signal(
        {"action": "family_alert", "kind": "help"}, friend
    )
    await hass.async_block_till_done()
    assert [call.kwargs["target"] for call in push.await_args_list] == [
        ["first"],
        ["second"],
    ]
    assert "Shared" not in str(push.await_args_list)
    assert "private content" not in caplog.text
    assert "Family alert push failed" in caplog.text
