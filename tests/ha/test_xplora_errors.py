from __future__ import annotations

import inspect
import sys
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
def coordinator(bridge: tuple, monkeypatch: pytest.MonkeyPatch) -> Mock:
    hass, _connection, _msg = bridge
    monkeypatch.setitem(
        sys.modules,
        "custom_components.xplora_watch.pyxplora_api.exception_classes",
        SimpleNamespace(
            AuthError=PermissionError,
            ConnectionError=ConnectionError,
            RateLimitError=RuntimeError,
        ),
    )
    monkeypatch.setattr(watch, "_watch_peer", Mock(return_value=Mock(disabled=False)))
    provider = Mock(data={})
    provider.is_confirmed_contact.return_value = False
    provider._with_recovery = lambda fetch: fetch()
    hass.data[watch._XPLORA] = {"account": provider}
    hass.services.async_call = AsyncMock()
    return provider


async def test_school_schedule_delete_and_bulk(
    bridge: tuple, coordinator: Mock
) -> None:
    hass, connection, msg = bridge
    row = {
        "id": "a",
        "start": "08:00",
        "end": "10:00",
        "weekRepeat": "1111100",
        "status": "ENABLE",
    }
    coordinator.controller.getSilentTime = AsyncMock(return_value=[None, row])
    msg.update(silent_id="missing", delete=True)
    await check_error(watch.ws_school_times, bridge, "not_found")
    hass.services.async_call.assert_not_awaited()
    msg["silent_id"] = "a"
    await inspect.unwrap(watch.ws_school_times)(*bridge)
    assert connection.send_result.call_args.args[1]["schedules"] == []
    assert hass.services.async_call.call_args.args[1] == "delete_silent"
    del msg["silent_id"], msg["delete"]
    msg["bulk"] = "off"
    coordinator.data = {"test": {"silent": [{**row, "status": "DISABLE"}]}}
    await inspect.unwrap(watch.ws_school_times)(*bridge)
    assert hass.services.async_call.call_args.args[1] == "turn_all_silents_off"
    assert connection.send_result.call_args.args[1]["schedules"][0]["enabled"] is False


async def test_schedule_permissions_and_invalid_response(
    bridge: tuple, coordinator: Mock
) -> None:
    hass, connection, _msg = bridge
    coordinator.controller.getSilentTime = AsyncMock(return_value=None)
    await check_error(watch.ws_school_times, bridge, "xplora_schedules_failed")
    coordinator.is_confirmed_contact.return_value = True
    await check_error(watch.ws_school_times, bridge, "not_found")
    connection.user.permissions.check_entity.return_value = False
    await check_error(watch.ws_school_times, bridge, "unauthorized")
    await check_error(watch.ws_movement, bridge, "unauthorized")
    hass.data.clear()
    connection.user.permissions.check_entity.return_value = True
    await check_error(watch.ws_school_times, bridge, "not_found")


async def test_history_errors(bridge: tuple, coordinator: Mock) -> None:
    hass, _connection, msg = bridge
    hass.config_entries.async_get_entry.return_value.data = {"timezone": "bad/zone"}
    hass.config.time_zone = "UTC"
    coordinator.cached_history_days.return_value = []
    coordinator.async_fetch_history_day = AsyncMock(side_effect=TimeoutError)
    await check_error(watch.ws_movement, bridge, "xplora_movement_failed")
    msg["day"] = "2099-01-01"
    await check_error(watch.ws_movement, bridge, "not_found")
    coordinator.async_fetch_history_day.assert_awaited_once()
    hass.config_entries.async_get_entry.return_value = None
    await check_error(watch.ws_movement, bridge, "not_found")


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
