"""Protocol → Brainstorm in a real Home Assistant (v2.61.0).

Checked: the AI is asked with the real Brainstorm categories and people; its
JSON becomes clean suggestions (unknown category → Inbox, person matched by
first name, dates kept, duplicates of open entries marked); only the ticked
entries are created with category, due date, person and source; the protocol
counts how many went over; "Merken" keeps a chosen or AI-picked category.
"""
from __future__ import annotations

import json
from typing import Any
from unittest.mock import AsyncMock

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_live_transcripts import DOMAIN, _card
from test_live_weekly_review import _ReviewAgent

from homeassistant.components import conversation
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.intent import IntentResponse
from homeassistant.setup import async_setup_component

CATS = ["Inbox", "Einkauf", "Haus & Garten", "Familie"]
ANSWER = json.dumps(
    [
        {"text": "Milch kaufen", "kind": "shopping", "category": "Einkauf", "due": None,
         "person": None, "priority": None, "quote": "Bring bitte Milch mit"},
        {"text": "Hecke schneiden", "kind": "task", "category": "Haus & Garten",
         "due": "2026-12-12", "person": "Lenja", "priority": "high", "quote": "Die Hecke …"},
        {"text": "Zahnarzt Jonathan", "kind": "appointment", "category": "Arzt",
         "due": "2026-12-10T15:30", "person": "jonathan", "priority": "urgent", "quote": ""},
        {"text": "Milch kaufen!", "kind": "shopping", "category": "Einkauf"},
        {"text": "Brot", "kind": "quatsch", "category": "Einkauf"},
        "kein Objekt",
    ],
    ensure_ascii=False,
)


async def test_brainstorm_bridge(
    hass: HomeAssistant, hass_ws_client: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    added: list[dict[str, Any]] = []
    prompts: list[str] = []
    answer = {"text": f"Hier ist die Liste:\n```json\n{ANSWER}\n```"}

    async def add_idea(call: ServiceCall) -> None:
        added.append(dict(call.data))

    async def get_ideas(call: ServiceCall) -> dict[str, Any]:
        return {"count": 1, "ideas": [{"id": "1", "text": "Brot", "category": "Einkauf"}]}

    async def fake_agent(call: ServiceCall) -> dict[str, Any]:
        prompts.append(call.data["text"])
        return {"response": {"response_type": "action_done",
                             "speech": {"plain": {"speech": answer["text"]}}}}

    async def transcript_agent(
        request: conversation.ConversationInput,
    ) -> conversation.ConversationResult:
        prompts.append(request.text)
        response = IntentResponse(language="de")
        response.async_set_speech(answer["text"])
        return conversation.ConversationResult(response=response)

    assert await async_setup_component(hass, "http", {})
    assert await async_setup_component(hass, "homeassistant", {})
    assert await async_setup_component(hass, "conversation", {})
    monkeypatch.setattr(
        _ReviewAgent._async_handle_message,
        "__module__",
        "homeassistant.components.ollama.conversation",
    )
    agent = _ReviewAgent(AsyncMock(side_effect=transcript_agent))
    monkeypatch.setattr(conversation, "async_get_agent", lambda *_: agent)
    hass.services.async_register("brainstorm", "add_idea", add_idea)
    hass.services.async_register("brainstorm", "get_ideas", get_ideas, supports_response=SupportsResponse.ONLY)
    hass.services.async_register("conversation", "process", fake_agent, supports_response=SupportsResponse.ONLY)
    reg = er.async_get(hass)
    ov = reg.async_get_or_create("sensor", "brainstorm", "overview_test")
    hass.states.async_set(ov.entity_id, "3", {"categories": CATS})
    hass.states.async_set("person.lenja", "home", {"friendly_name": "Lenja"})
    hass.states.async_set("person.jonathan", "home", {"friendly_name": "Jonathan"})
    entry = MockConfigEntry(
        domain=DOMAIN, data={},
        options={"ai_summary": False, "conversation_agent": "conversation.claude",
                 "save_transcripts": True},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    a = await _card(hass_ws_client, "st_a", "Flur")

    res = await a.cmd("chatassistant/message/targets")
    assert res["result"]["brainstorm_categories"] == CATS

    res = await a.cmd("chatassistant/brainstorm/extract", text="Jan: Bring bitte Milch mit und Brot.")
    assert res["success"], res
    assert '"Haus & Garten"' in prompts[-1] and "Lenja" in prompts[-1]
    assert "category auf null" in prompts[-1]
    assert "Bring bitte Milch mit" in prompts[-1]
    items = res["result"]["items"]
    assert [i["text"] for i in items] == ["Milch kaufen", "Hecke schneiden", "Zahnarzt Jonathan", "Brot"]
    milk, hedge, doc, bread = items
    assert milk["kind"] == "shopping" and milk["category"] == "Einkauf" and milk["duplicate"] is None
    assert milk["unsure"] is False and hedge["unsure"] is False
    assert hedge["assignee"] == "person.lenja" and hedge["due"] == "2026-12-12"
    assert hedge["priority"] == "high"
    assert doc["category"] == "Inbox" and doc["unsure"] is True
    assert doc["assignee"] == "person.jonathan"
    assert doc["due"].startswith("2026-12-10T15:30")
    assert bread["kind"] == "task" and bread["duplicate"] == "Einkauf"
    assert {p["entity_id"] for p in res["result"]["persons"]} == {"person.lenja", "person.jonathan"}

    # Saved protocol: suggestions from the file, count kept in the index
    res = await a.cmd("chatassistant/transcript/save_test", station_id="st_a", lines=[
        {"sender": "Jan", "text": "Bring bitte Milch mit"},
    ])
    assert res["success"], res
    filename = res["result"]["filename"]
    res = await a.cmd("chatassistant/brainstorm/extract", filename=filename)
    assert res["success"], res
    res = await a.cmd("chatassistant/brainstorm/extract", filename="../etc/passwd")
    assert not res["success"]

    res = await a.cmd("chatassistant/brainstorm/add", filename=filename, source="Protokoll: Test", items=[
        {"text": "Hecke schneiden", "category": "Haus & Garten", "due": "2026-12-12",
         "assignee": "person.lenja", "priority": "high", "quote": "Die Hecke …", "kind": "task"},
        {"text": "Zahnarzt", "category": "Gibtsnicht", "assignee": "person.fremd", "priority": "egal"},
    ])
    assert res["success"], res
    assert res["result"] == {"added": 2, "total": 2}
    assert added[0] == {
        "text": "Hecke schneiden", "source": "Protokoll: Test", "verbatim": True,
        "category": "Haus & Garten", "priority": "high", "due": "2026-12-12",
        "assignee": "person.lenja", "description": "Aus dem Gespräch: „Die Hecke …“",
    }
    assert added[1] == {
        "text": "Zahnarzt", "source": "Protokoll: Test", "verbatim": True, "category": "Inbox",
    }
    res = await a.cmd("chatassistant/transcript/list", station_id="st_a")
    item = next(i for i in res["result"]["transcripts"] if i["filename"] == filename)
    assert item["brainstorm"] == 2

    # Not JSON → a clear error
    answer["text"] = "Leider nichts gefunden."
    res = await a.cmd("chatassistant/brainstorm/extract", text="Hallo")
    assert not res["success"] and res["error"]["code"] == "ai_failed"

    # Merken: chosen category, AI-picked category, unknown category dropped
    added.clear()
    res = await a.cmd("chatassistant/message/act", action="note", text="Rasen mähen",
                      target="brainstorm", category="Haus & Garten")
    assert res["success"] and added[-1] == {"text": "Rasen mähen", "category": "Haus & Garten"}
    answer["text"] = json.dumps([{"text": "Geschenk für Mama", "kind": "idea", "category": "Familie"}])
    res = await a.cmd("chatassistant/message/act", action="note", text="Geschenk für Mama",
                      target="brainstorm", category="auto", sender="Lenja")
    assert res["success"] and res["result"]["category"] == "Familie", res
    assert added[-1] == {"text": "Geschenk für Mama", "category": "Familie"}
    res = await a.cmd("chatassistant/message/act", action="note", text="x",
                      target="brainstorm", category="Quatsch")
    assert res["success"] and added[-1] == {"text": "x"}
