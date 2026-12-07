"""Card error texts follow the language of the home (D7a, 07.12.2026)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from test_live_ai_agent import _setup
from test_live_transcripts import _card

from homeassistant.core import HomeAssistant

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


def test_no_german_error_literals() -> None:
    """Backend errors use translation keys instead of fixed German text."""
    for path in COMPONENT.rglob("*.py"):
        for line in path.read_text(encoding="utf-8").splitlines():
            if "HomeAssistantError(\"" in line:
                assert not any(ch in line for ch in "äöüÄÖÜß"), f"{path.name}: {line.strip()}"
