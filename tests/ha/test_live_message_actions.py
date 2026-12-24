"""Message menu stage 3 in a real Home Assistant (v2.53.0).

Checked: the card learns which Echos, to-do lists, Brainstorm and AI it may
offer; a message is read aloud only on a known Echo, kept as a to-do item or
Brainstorm note, and the AI answers through the configured agent. Unknown
targets are refused.
"""
from __future__ import annotations

from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_live_transcripts import DOMAIN, _card

from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.setup import async_setup_component


@pytest.mark.usefixtures("german")
async def test_message_actions(hass: HomeAssistant, hass_ws_client: Any) -> None:
    calls: list[tuple[str, str, dict[str, Any]]] = []

    async def record(call: ServiceCall) -> None:
        calls.append((call.domain, call.service, dict(call.data)))

    async def fake_agent(call: ServiceCall) -> dict[str, Any]:
        calls.append((call.domain, call.service, dict(call.data)))
        return {"response": {"response_type": "action_done", "speech": {"plain": {"speech": "Gern!"}}}}

    hass.services.async_register("notify", "alexa_media_echo_kuche", record)
    hass.services.async_register("brainstorm", "add_idea", record)
    hass.services.async_register("conversation", "process", fake_agent, supports_response=SupportsResponse.ONLY)
    hass.states.async_set("media_player.echo_kuche", "idle", {"friendly_name": "Echo Küche"})
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={
            "ai_summary": False,
            "announce_echos": ["media_player.echo_kuche"],
            "conversation_agent": "conversation.claude",
        },
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    a = await _card(hass_ws_client, "st_a", "Flur")

    res = await a.cmd("chatassistant/message/targets")
    assert res["success"], res
    t = res["result"]
    assert t["echos"] == [{"entity_id": "media_player.echo_kuche", "name": "Echo Küche"}]
    assert t["brainstorm"] is True and t["ai"] is True and t["todos"] == []

    res = await a.cmd(
        "chatassistant/message/act", action="speak", text="Kannst du  Milch\nmitbringen?",
        target="media_player.echo_kuche", sender="Küche",
    )
    assert res["success"], res
    assert calls[-1] == (
        "notify", "alexa_media_echo_kuche",
        {"message": "Nachricht von Küche: Kannst du Milch mitbringen?", "data": {"type": "announce"}},
    )

    res = await a.cmd("chatassistant/message/act", action="speak", text="x", target="media_player.tv")
    assert not res["success"] and res["error"]["code"] == "action_failed"

    res = await a.cmd("chatassistant/message/act", action="note", text="Milch kaufen", target="brainstorm")
    assert res["success"] and calls[-1] == ("brainstorm", "add_idea", {"text": "Milch kaufen"})

    res = await a.cmd("chatassistant/message/act", action="note", text="Milch", target="todo.gibtsnicht")
    assert not res["success"]

    res = await a.cmd("chatassistant/message/act", action="reply", text="Kommst du heute?")
    assert res["success"] and res["result"]["text"] == "Gern!", res
    domain, service, data = calls[-1]
    assert (domain, service, data["agent_id"]) == ("conversation", "process", "conversation.claude")
    assert "Kommst du heute?" in data["text"] and "Antwort" in data["text"]

    res = await a.cmd("chatassistant/message/act", action="hack", text="x")
    assert not res["success"]
