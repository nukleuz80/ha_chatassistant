"""Card error texts follow the language of the home (D7a, 07.12.2026)."""
from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from test_live_ai_agent import _setup
from test_live_transcripts import _card

from custom_components.chatassistant.message_actions import async_ask_ai
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

COMPONENT = Path(__file__).parents[2] / "custom_components/chatassistant"


async def _ask(hass: HomeAssistant, hass_ws_client: Any) -> str:
    entry = await _setup(hass, "conversation.claude")
    card = await _card(hass_ws_client, "st_a", "Flur")
    try:
        res = await card.cmd(
            "chatassistant/transcript/process", text="A: Hallo", action="custom", prompt=" "
        )
        assert not res["success"] and res["error"]["code"] == "ai_failed"
        return res["error"]["message"]
    finally:
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


async def test_error_in_german(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """A German home gets the German text, not HA's English str(err)."""
    hass.config.language = "de"
    assert await _ask(hass, hass_ws_client) == "Bitte eine Frage oder Anweisung eingeben."


async def test_error_in_english(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """An English home gets the English text."""
    hass.config.language = "en"
    assert await _ask(hass, hass_ws_client) == "Please enter a question or instruction."


def test_every_exception_is_translated() -> None:
    """strings.json, en.json and de.json know the same exception keys."""
    keys = [
        set(json.loads((COMPONENT / name).read_text(encoding="utf-8"))["exceptions"])
        for name in ("strings.json", "translations/en.json", "translations/de.json")
    ]
    assert keys[0] == keys[1] == keys[2]


def test_backend_exception_keys() -> None:
    """Check constructors and literal keys, including messenger helper calls."""
    exceptions = json.loads((COMPONENT / "strings.json").read_text())["exceptions"]
    for path in COMPONENT.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for call in ast.walk(tree):
            if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Name):
                continue
            where = f"{path.name}:{call.lineno}"
            if call.func.id in {"HomeAssistantError", "ServiceValidationError"}:
                kwargs = {kw.arg: kw.value for kw in call.keywords}
                assert not call.args, where
                assert "translation_domain" in kwargs, where
                assert ast.unparse(kwargs["translation_domain"]) == "DOMAIN", where
                assert "translation_key" in kwargs, where
                key = kwargs["translation_key"]
            elif call.func.id in {"messenger_action_error", "InvitePinError"}:
                key = call.args[0]
            else:
                continue
            for node in ast.walk(key):
                if isinstance(node, ast.Constant):
                    assert node.value in exceptions, where


async def test_invite_error_keeps_code(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """The protocol code stays stable when the translated message changes."""
    entry = await _setup(hass, "conversation.claude")
    card = await _card(hass_ws_client, "st_a", "Flur")
    try:
        for language, message in (
            ("de", "Das ist kein gültiger Einladungscode."),
            ("en", "This invitation code is invalid."),
        ):
            hass.config.language = language
            result = await card.cmd("chatassistant/friends/accept", code="CAF1.invalid")
            assert result["error"]["code"] == "invalid_code"
            assert result["error"]["message"] == message
    finally:
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


async def test_ai_error_hides_provider_response(hass: HomeAssistant) -> None:
    """A provider error may echo the original chat message."""
    response = {
        "response_type": "error",
        "speech": {"plain": {"speech": "Private message"}},
    }
    with (
        patch.object(
            type(hass.services), "async_call", return_value={"response": response}
        ),
        pytest.raises(HomeAssistantError) as error,
    ):
        await async_ask_ai(hass, "conversation.test", "reply", "Private message")
    assert error.value.translation_key == "ai_agent_failed"
    assert error.value.translation_placeholders == {"agent": "conversation.test"}
    assert "Private message" not in str(error.value)
