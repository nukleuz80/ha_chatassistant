from __future__ import annotations

from typing import Any
from unittest.mock import patch

from test_live_call_log import _setup

from custom_components.chatassistant.friends import Friend
from homeassistant.core import HomeAssistant

HELP = "binary_sensor.test_help"
SMOKE = "binary_sensor.test_smoke"
URL = "https://family.example"
NOTIFY = (
    "custom_components.chatassistant.family_alerts.persistent_notification.async_create"
)


async def test_options(hass: HomeAssistant) -> None:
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
        "receive": False,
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
    await api.async_configure(key, {"next_step_id": "family_alerts"})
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
