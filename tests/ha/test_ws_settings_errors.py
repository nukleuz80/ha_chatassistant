from __future__ import annotations

from inspect import unwrap
from typing import Any
from unittest.mock import AsyncMock, Mock

import pytest

from custom_components.chatassistant.automation_context import _group_for_matches
from custom_components.chatassistant.ws import friends, settings, transcripts
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError


@pytest.fixture
def manager(monkeypatch: pytest.MonkeyPatch) -> Mock:
    manager = Mock()
    for module in (friends, settings):
        monkeypatch.setattr(module, "_get_manager", lambda hass: manager)
    return manager


async def test_presence_scope(manager: Mock) -> None:
    conn = Mock()
    conn.user.is_admin = False
    msg = {"id": 1, "presence": "away", "duration": "always"}
    change = unwrap(settings.ws_set_presence)
    await change(None, conn, msg)
    assert conn.send_error.call_args.args[1] == "unauthorized"
    manager.set_hub_presence.assert_not_called()
    conn.user.is_admin = True
    manager.presence.hub.return_value = "away"
    manager.set_hub_presence.return_value = None
    await change(None, conn, msg)
    conn.send_result.assert_called_with(
        1, {"presence": "away", "until": None, "scope": "hub"}
    )
    msg["station_id"] = "desk"
    station = manager.get_station.return_value
    station.is_remote = False
    await change(None, conn, msg)
    assert conn.send_error.call_args.args[1] == "not_owner"
    manager.set_station_presence.assert_not_called()
    station.connection = conn
    manager.presence.effective.return_value = "dnd"
    manager.set_station_presence.return_value = None
    await change(None, conn, msg)
    conn.send_result.assert_called_with(
        1, {"presence": "dnd", "until": None, "scope": "station"}
    )
    manager.set_station_dnd.return_value = True
    await unwrap(settings.ws_set_dnd)(
        None, conn, {"id": 2, "station_id": "desk", "dnd": True}
    )
    conn.send_result.assert_called_with(2, {"success": True, "dnd": True})


async def test_clear_and_invalid_starter(manager: Mock) -> None:
    conn = Mock()
    manager.call_log.async_clear = AsyncMock(return_value=4)
    await unwrap(settings.ws_call_log_clear)(None, conn, {"id": 1})
    conn.send_result.assert_called_once_with(1, {"removed": 4})
    await unwrap(settings.ws_automations_prepare)(
        None, conn, {"id": 2, "starter": "invalid"}
    )
    assert conn.send_error.call_args.args[:2] == (2, "invalid_starter")


@pytest.mark.parametrize(
    "handler",
    [
        friends.ws_conference_invite_friend,
        friends.ws_conference_decline_friend,
        friends.ws_conference_join_friend,
    ],
)
@pytest.mark.usefixtures("german_texts")
async def test_missing_conference_friend(manager: Mock, handler: Any) -> None:
    conn = Mock()
    manager.friend_for_user.return_value = None
    await unwrap(handler)(
        Mock(), conn, {"id": 1, "friend_id": "missing", "station_id": "desk"}
    )
    assert conn.send_error.call_args.args[1] == "not_found"
    assert not manager.fconf.mock_calls


@pytest.mark.usefixtures("german_texts")
async def test_friend_changes_refused(
    manager: Mock, monkeypatch: pytest.MonkeyPatch
) -> None:
    conn = Mock()
    conn.user.is_admin = False
    msg = {
        "id": 1,
        "friend_id": "friend",
        "shared": False,
        "name": "test",
        "room_id": "room",
    }
    manager.friend_for_user.return_value = None
    friends.ws_friends_update(Mock(), conn, msg)
    assert conn.send_error.call_args.args[1] == "not_found"
    manager.friend_for_user.return_value = Mock(owner=None)
    friends.ws_friends_update(Mock(), conn, msg)
    assert conn.send_error.call_args.args[1] == "unauthorized"
    manager.update_friend.assert_not_called()
    monkeypatch.setattr(friends, "async_error_text", AsyncMock(return_value="error"))
    manager.add_room_friend.side_effect = HomeAssistantError()
    await unwrap(friends.ws_friends_add_room)(Mock(), conn, msg)
    conn.send_error.assert_called_with(1, "friend_error", "error")


async def test_unreadable_saved_transcript(monkeypatch: pytest.MonkeyPatch) -> None:
    hass = Mock(async_add_executor_job=AsyncMock(side_effect=OSError))
    conn = Mock()
    monkeypatch.setattr(transcripts, "transcript_path", Mock())
    monkeypatch.setattr(
        transcripts, "_async_transcript_access", AsyncMock(return_value=True)
    )
    assert (
        await transcripts._async_read_saved_transcript(
            hass, conn, {"id": 1, "filename": "test.txt"}
        )
        is None
    )
    assert conn.send_error.call_args.args[1] == "not_found"


async def test_empty_actions_and_invalid_automation(
    manager: Mock, hass: HomeAssistant
) -> None:
    conn = Mock()
    for handler in (settings.ws_brainstorm_extract, settings.ws_message_act):
        await unwrap(handler)(
            None, conn, {"id": 1, "action": "speak", "text": "", "target": ""}
        )
        assert conn.send_error.call_args.args[1] == "no_text"
    await unwrap(settings.ws_automations_mark)(
        hass, conn, {"id": 2, "entity_id": "sensor.test", "marked": True}
    )
    assert conn.send_error.call_args.args[:2] == (2, "invalid_entity")


def test_automation_group_priority() -> None:
    assert _group_for_matches({"chatassistant.phone_call"}, set()) == "phone"
    assert _group_for_matches({"chatassistant.transcribe"}, set()) == "ai"
    assert _group_for_matches({"chatassistant.test_doorbell"}, set()) == "doorbell"
    assert _group_for_matches(set(), set()) == "other"
