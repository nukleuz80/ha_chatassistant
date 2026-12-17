from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from custom_components.chatassistant import error_text, message_actions as actions
from homeassistant.components.todo import TodoListEntityFeature
from homeassistant.exceptions import HomeAssistantError


async def test_todo_retry_without_description(hass):
    hass.states.async_set("todo.readonly", "0")
    hass.states.async_set(
        "todo.notes",
        "0",
        {"supported_features": TodoListEntityFeature.CREATE_TODO_ITEM},
    )
    assert actions.todo_lists(hass) == [
        {"entity_id": "todo.notes", "name": "todo.notes"}
    ]
    attempts = []

    async def add_item(call):
        attempts.append(dict(call.data))
        if "description" in call.data:
            raise HomeAssistantError("Unsupported description")

    hass.services.async_register("todo", "add_item", add_item)
    text = "a" * 201
    await actions.async_save_note(hass, "todo.notes", text, "station", None)
    first, retry = attempts
    assert text in first["description"] and "station" in first["description"]
    assert first["item"] == retry["item"] == text[:200]
    assert "description" not in retry


async def test_todo_failure_without_description_is_propagated(hass):
    hass.states.async_set(
        "todo.notes",
        "0",
        {"supported_features": TodoListEntityFeature.CREATE_TODO_ITEM},
    )
    add = AsyncMock(side_effect=HomeAssistantError("offline"))
    hass.services.async_register("todo", "add_item", add)
    with pytest.raises(HomeAssistantError, match="offline"):
        await actions.async_save_note(hass, "todo.notes", "short", "", None)
    add.assert_awaited_once()


async def test_echo_refuses_shortened_message(hass):
    player = "media_player.test"
    hass.states.async_set(player, "idle")
    with (
        patch.object(actions, "async_announce", return_value=False) as announce,
        pytest.raises(HomeAssistantError) as err,
    ):
        await actions.async_speak(
            hass, player, "first " + "b" * 500, "", [player, "media_player.absent"]
        )
    assert err.value.translation_key == "echo_refused"
    announce.assert_awaited_once_with(hass, [player], "first …")


@pytest.mark.parametrize("template", [None, "Missing {name}", "Missing {0}"])
async def test_incomplete_translation(hass, template):
    err = HomeAssistantError(
        "fallback", translation_domain="chatassistant", translation_key="example"
    )
    key = "component.chatassistant.exceptions.example.message"
    with patch.object(
        error_text, "async_get_translations", return_value={key: template}
    ):
        assert await error_text.async_error_text(hass, err) == (template or "fallback")
