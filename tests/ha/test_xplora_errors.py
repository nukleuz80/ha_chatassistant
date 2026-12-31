from __future__ import annotations

import inspect
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, Mock

from aiohttp import web
import pytest

from custom_components.chatassistant import websocket_xplora as watch
from homeassistant.exceptions import HomeAssistantError


@pytest.fixture
def bridge(monkeypatch: pytest.MonkeyPatch) -> tuple[Mock, Mock, dict[str, Any]]:
    sensor = Mock(
        entity_id="sensor.watch",
        domain="sensor",
        platform="xplora_watch",
        disabled=False,
        config_entry_id="account",
        original_name="Message",
        unique_id="test_watch_message_account",
    )
    registry = Mock()
    registry.async_get.return_value = sensor
    monkeypatch.setattr(watch.er, "async_get", lambda hass: registry)
    hass = Mock(data={})
    hass.states.get.return_value = SimpleNamespace(
        state="ok",
        attributes={
            "wuid": "test",
            "entry_id": "account",
            "account_user_id": "owner",
            "list": [{"type": "IMAGE", "msgId": "pic"}],
        },
    )
    connection = Mock()
    connection.user.is_admin = True
    msg = {
        "id": 1,
        "entity_id": sensor.entity_id,
        "message_id": "pic",
        "text": "test",
        "action": "see",
        "mime_type": "image/jpeg",
        "content_base64": "YQ==",
        "refresh": True,
    }
    return hass, connection, msg


async def check_error(handler: Any, bridge: tuple, code: str) -> None:
    hass, connection, msg = bridge
    connection.reset_mock()
    result = inspect.unwrap(handler)(hass, connection, msg)
    if inspect.isawaitable(result):
        await result
    connection.send_error.assert_called_once()
    assert connection.send_error.call_args.args[:2] == (1, code)
    connection.send_result.assert_not_called()


@pytest.mark.parametrize(
    "handler",
    [
        watch.ws_watch_open,
        watch.ws_mark_read,
        watch.ws_overview,
        watch.ws_movement,
        watch.ws_school_times,
        watch.ws_call_target,
        watch.ws_messages,
        watch.ws_send,
        watch.ws_phrases,
        watch.ws_get_media,
        watch.ws_send_media,
        watch.ws_action,
        watch.ws_delete_message,
    ],
)
async def test_missing_user_or_unavailable_sensor(bridge: tuple, handler: Any) -> None:
    hass, connection, _msg = bridge
    user = connection.user
    connection.user = None
    await check_error(handler, bridge, "unauthorized")
    connection.user = user
    hass.states.get.return_value = None
    await check_error(handler, bridge, "not_found")
    hass.services.async_call.assert_not_called()


@pytest.mark.parametrize(
    ("handler", "code"),
    [
        (watch.ws_action, "action"),
        (watch.ws_delete_message, "delete"),
        (watch.ws_send, "send"),
        (watch.ws_messages, "refresh"),
        (watch.ws_get_media, "media"),
        (watch.ws_send_media, "send"),
        (watch.ws_phrases, "phrases"),
    ],
)
async def test_provider_errors(bridge: tuple, handler: Any, code: str) -> None:
    hass, connection, _msg = bridge
    failed = AsyncMock(side_effect=HomeAssistantError("private"))
    hass.services.async_call = failed
    hass.data[watch._CHAT_ACTIONS_KEY] = dict.fromkeys(
        ["get_media", "send_media", "get_phrases"], failed
    )
    await check_error(handler, bridge, f"xplora_{code}_failed")
    failed.assert_awaited_once()
    assert "private" not in str(connection.send_error.call_args)


async def test_refresh_rechecks_access_and_state(
    bridge: tuple, monkeypatch: pytest.MonkeyPatch
) -> None:
    hass, _connection, _msg = bridge
    hass.services.async_call = AsyncMock()
    hass.states.get.side_effect = [hass.states.get.return_value, None]
    await check_error(watch.ws_messages, bridge, "not_found")
    hass.states.get.side_effect = None
    monkeypatch.setattr(watch, "_can_access", Mock(side_effect=[True, True, False]))
    await check_error(watch.ws_messages, bridge, "unauthorized")


@pytest.fixture
def lists(bridge: tuple, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Attributes of the list sensor next to the message sensor."""
    hass, _connection, _msg = bridge
    peer = Mock(disabled=False, entity_id="sensor.list")
    monkeypatch.setattr(watch, "_watch_peer", Mock(return_value=peer))
    message, attributes = hass.states.get.return_value, {}
    hass.states.get.side_effect = lambda entity_id: (
        SimpleNamespace(state="1", attributes=attributes)
        if entity_id == peer.entity_id
        else message
    )
    hass.services.async_call = AsyncMock()
    return attributes


async def test_school_schedule_delete_and_bulk(
    bridge: tuple, lists: dict[str, Any]
) -> None:
    hass, connection, msg = bridge
    row = {
        "id": "a",
        "start": "08:00",
        "end": "10:00",
        "weekRepeat": "1111100",
        "status": "ENABLE",
    }
    lists["silent"] = [None, row]
    msg.update(silent_id="missing", delete=True)
    await check_error(watch.ws_school_times, bridge, "not_found")
    hass.services.async_call.assert_not_awaited()
    msg["silent_id"] = "a"
    # The sensor can be reloading right after the action.
    hass.services.async_call.side_effect = lambda *a, **kw: lists.clear()
    await inspect.unwrap(watch.ws_school_times)(*bridge)
    assert connection.send_result.call_args.args[1]["schedules"] == []
    assert hass.services.async_call.call_args.args[1] == "delete_silent"
    del msg["silent_id"], msg["delete"]
    msg["bulk"] = "off"
    lists["silent"] = [row]
    hass.services.async_call.side_effect = lambda *a, **kw: lists.update(
        silent=[{**row, "status": "DISABLE"}]
    )
    await inspect.unwrap(watch.ws_school_times)(*bridge)
    assert hass.services.async_call.call_args.args[1] == "turn_all_silents_off"
    assert connection.send_result.call_args.args[1]["schedules"][0]["enabled"] is False
    del msg["bulk"]
    msg.update(silent_id="a", enabled=True)
    hass.services.async_call.side_effect = lambda *a, **kw: lists.clear()
    await check_error(watch.ws_school_times, bridge, "xplora_schedules_failed")


async def test_schedule_permissions_and_missing_list(
    bridge: tuple, lists: dict[str, Any]
) -> None:
    _hass, connection, _msg = bridge
    await check_error(watch.ws_school_times, bridge, "not_found")
    connection.user.permissions.check_entity.return_value = False
    await check_error(watch.ws_school_times, bridge, "unauthorized")
    await check_error(watch.ws_movement, bridge, "unauthorized")
    connection.user.permissions.check_entity.return_value = True
    watch._watch_peer.return_value.disabled = True
    await check_error(watch.ws_school_times, bridge, "xplora_schedules_disabled")
    watch._watch_peer.return_value = None
    await check_error(watch.ws_school_times, bridge, "not_found")


async def test_history_days_and_zone(bridge: tuple, lists: dict[str, Any]) -> None:
    hass, connection, msg = bridge
    hass.config.time_zone = "UTC"
    lists.update(timezone="bad/zone", history_days="broken")
    await inspect.unwrap(watch.ws_movement)(*bridge)
    result = connection.send_result.call_args.args[1]
    assert result["timezone"] == "UTC" and len(result["days"]) == 3
    assert result["history"] == {"entry_id": "account", "wuid": "test"}
    msg["day"] = "2099-01-01"
    await check_error(watch.ws_movement, bridge, "not_found")


async def test_enable_unknown_list_sensor(
    bridge: tuple, monkeypatch: pytest.MonkeyPatch
) -> None:
    _hass, _connection, msg = bridge
    monkeypatch.setattr(watch, "_watch_peer", Mock(return_value=None))
    msg["schedules"] = "alarms"
    await check_error(watch.ws_enable, bridge, "not_found")


async def test_successful_watch_actions(bridge: tuple) -> None:
    hass, connection, _msg = bridge
    hass.services.async_call = AsyncMock()
    await inspect.unwrap(watch.ws_action)(*bridge)
    connection.send_result.assert_called_with(1, {"ok": True, "action": "see"})
    await inspect.unwrap(watch.ws_delete_message)(*bridge)
    connection.send_result.assert_called_with(1, {"deleted": True})
    assert hass.services.async_call.call_args.args[2]["message_id"] == "pic"
    hass.data[watch._CHAT_ACTIONS_KEY] = {
        "send_media": AsyncMock(
            side_effect=HomeAssistantError(
                translation_domain="chatassistant", translation_key="chat_audio_encoder"
            )
        )
    }
    await check_error(watch.ws_send_media, bridge, "xplora_audio_encoder")
    hass.config_entries.async_entries.return_value = []
    await check_error(watch.ws_call_target, bridge, "not_found")


async def test_anonymous_scheduled_announcement(
    bridge: tuple, monkeypatch: pytest.MonkeyPatch
) -> None:
    hass, _connection, _msg = bridge
    scheduled = Mock()
    monkeypatch.setattr(
        watch,
        "async_get_translations",
        AsyncMock(
            return_value={
                "component.chatassistant.common.xplora_notify_generic": "Neue Nachricht"
            }
        ),
    )
    await watch._async_announce_xplora(
        hass, Mock(), ["speaker"], "secret", anonymized=True, scheduled=scheduled
    )
    assert scheduled.submit.call_args.args[1] == "Neue Nachricht"
    assert scheduled.submit.call_args.kwargs["summary"] == "Neue Nachricht"


async def test_notification_image_requires_matching_digest_and_image_type(
    bridge: tuple,
) -> None:
    hass, conn, msg = bridge
    fetch = AsyncMock(
        return_value={"mime_type": "text/plain", "content_base64": "YQ=="}
    )
    hass.data[watch._CHAT_ACTIONS_KEY] = {"get_media": fetch}
    view = watch._XploraPushImageView(hass)
    for digest in ("bad", watch._image_digest("unknown"), watch._image_digest("pic")):
        with pytest.raises(web.HTTPNotFound):
            await view.get({"hass_user": conn.user}, msg["entity_id"], digest)
    fetch.assert_awaited_once_with(msg["entity_id"], conn.user.id, "pic", "IMAGE")
