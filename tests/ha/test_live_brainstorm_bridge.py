"""Protocol → Brainstorm in a real Home Assistant (v2.61.0).

Checked: the AI is asked with the real Brainstorm categories and people; its
JSON becomes clean suggestions (unknown category → Inbox, person matched by
first name, dates kept, duplicates of open entries marked); only the ticked
entries are created with category, due date, person and source; the protocol
counts how many went over; "Merken" keeps a chosen or AI-picked category.
"""
from __future__ import annotations

import asyncio
import json
from typing import Any
from unittest.mock import AsyncMock
from urllib.parse import parse_qs, urlsplit

import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)
from test_live_transcripts import DOMAIN, Card, _card
from test_live_weekly_review import _ReviewAgent

from custom_components.chatassistant.brainstorm_bridge import CONF_BRAINSTORM_AUTO
from custom_components.chatassistant.transcript_index import INDEX_STORE_KEY
from homeassistant.components import conversation
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse, callback
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError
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


async def _setup_auto_brainstorm(
    hass: HomeAssistant,
    monkeypatch: pytest.MonkeyPatch,
    process: AsyncMock,
    *,
    eligible: bool = True,
) -> None:
    assert await async_setup_component(hass, "http", {})
    assert await async_setup_component(hass, "homeassistant", {})
    assert await async_setup_component(hass, "conversation", {})
    if eligible:
        monkeypatch.setattr(
            _ReviewAgent._async_handle_message,
            "__module__",
            "homeassistant.components.ollama.conversation",
        )
    agent = _ReviewAgent(process)
    monkeypatch.setattr(conversation, "async_get_agent", lambda *_: agent)


async def _brainstorm_entry(hass: HomeAssistant, **options: Any) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        options={"conversation_agent": "conversation.test_brainstorm", **options},
        unique_id=DOMAIN,
        minor_version=2,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _save_brainstorm_transcript(card: Card) -> str:
    result = await card.cmd(
        "chatassistant/transcript/save_test",
        station_id=card.station_id,
        lines=[{"sender": "Testperson", "text": "Den Werkraum aufräumen."}],
    )
    assert result["success"], result
    return result["result"]["filename"]


@pytest.mark.parametrize(
    ("enabled", "eligible", "installed"),
    [(False, True, True), (True, False, True), (True, True, False)],
)
async def test_auto_brainstorm_requires_opt_in_and_dependencies(
    hass: HomeAssistant,
    hass_ws_client: Any,
    monkeypatch: pytest.MonkeyPatch,
    enabled: bool,
    eligible: bool,
    installed: bool,
) -> None:
    agent = AsyncMock()
    await _setup_auto_brainstorm(hass, monkeypatch, agent, eligible=eligible)
    if installed:
        hass.services.async_register("brainstorm", "add_idea", AsyncMock())
    await _brainstorm_entry(hass, **({CONF_BRAINSTORM_AUTO: True} if enabled else {}))
    card = await _card(hass_ws_client, "test_station", "Teststation")
    filename = await _save_brainstorm_transcript(card)
    await hass.async_block_till_done()

    agent.assert_not_called()
    result = await card.cmd("chatassistant/transcript/list", station_id=card.station_id)
    item = next(i for i in result["result"]["transcripts"] if i["filename"] == filename)
    assert item["suggestion_count"] == 0


async def test_auto_brainstorm_options(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    agent = AsyncMock()
    await _setup_auto_brainstorm(hass, monkeypatch, agent)
    hass.services.async_register("brainstorm", "add_idea", AsyncMock())
    hass.states.async_set("conversation.test_brainstorm", "unknown")
    entry = await _brainstorm_entry(hass)
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    form = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "ai"}
    )
    values = form["data_schema"]({})
    assert values[CONF_BRAINSTORM_AUTO] is False

    values[CONF_BRAINSTORM_AUTO] = True
    invalid = await hass.config_entries.options.async_configure(flow["flow_id"], values)
    assert invalid["errors"] == {"conversation_agent": "ai_analysis_agent_required"}
    values["conversation_agent"] = "conversation.test_brainstorm"
    done = await hass.config_entries.options.async_configure(flow["flow_id"], values)
    assert done["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_BRAINSTORM_AUTO] is True


async def test_auto_brainstorm_private_review_and_count_push(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
    hass_storage: dict[str, Any],
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    hass.config.language = "de"
    started = asyncio.Event()
    resume = asyncio.Event()
    added: list[str] = []
    notifications: list[dict[str, Any]] = []
    events: list[dict[str, Any]] = []

    async def extract(
        request: conversation.ConversationInput,
    ) -> conversation.ConversationResult:
        assert "Den Werkraum aufräumen." in request.text
        started.set()
        await resume.wait()
        response = IntentResponse(language="de")
        response.async_set_speech(json.dumps([
            {"text": "Werkraum aufräumen", "quote": "Den Werkraum aufräumen."},
            {"text": "Neue Ablage planen", "kind": "idea", "due": "2026-02-31T12:00"},
        ]))
        return conversation.ConversationResult(response=response)

    async def add(call: ServiceCall) -> None:
        if call.data["text"] == "Neue Ablage planen":
            raise HomeAssistantError("Fehler beim Eintrag Neue Ablage planen")
        added.append(call.data["text"])

    @callback
    def notify(call: ServiceCall) -> None:
        notifications.append(dict(call.data))

    agent = AsyncMock(side_effect=extract)
    await _setup_auto_brainstorm(hass, monkeypatch, agent)
    hass.services.async_register("brainstorm", "add_idea", add)
    hass.services.async_register("notify", "mobile_app_test_phone", notify)
    MockConfigEntry(
        domain="mobile_app", data={"device_name": "Test Phone"}
    ).add_to_hass(hass)
    await _brainstorm_entry(hass, **{
        CONF_BRAINSTORM_AUTO: True,
        "push_targets": ["notify.mobile_app_test_phone"],
    })
    hass.bus.async_listen(
        f"{DOMAIN}_call_event", lambda event: events.append(event.data)
    )
    card = await _card(hass_ws_client, "test_station", "Teststation")
    manager = hass.data[DOMAIN]["session_manager"]
    try:
        filename = await asyncio.wait_for(_save_brainstorm_transcript(card), 5)
        await asyncio.wait_for(started.wait(), 5)
        await manager._async_suggest_brainstorm(
            filename, "Den Werkraum aufräumen.", {card.station_id}
        )
        agent.assert_awaited_once()
        assert not notifications and not added
    finally:
        resume.set()
    await hass.async_block_till_done()

    assert len(notifications) == 1
    push = notifications[0]
    assert push["message"] == "2 Vorschläge aus dem Gespräch"
    assert push["data"]["url"] == push["data"]["clickAction"]
    assert parse_qs(urlsplit(push["data"]["url"]).query) == {
        "ca_tab": ["transcripts"], "ca_transcript": [filename],
    }
    assert "Werkraum" not in repr([push, events])
    assert not added
    await card.drain()
    assert card.of("transcript_suggestions") == [
        {"event_type": "transcript_suggestions"}
    ]

    freezer.tick(2)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    stored = hass_storage[INDEX_STORE_KEY]["data"]["items"][0]
    assert stored["filename"] == filename
    assert stored["brainstorm_suggestions"][0]["quote"] == "Den Werkraum aufräumen."
    listing = await card.cmd(
        "chatassistant/transcript/list", station_id=card.station_id
    )
    assert listing["result"]["transcripts"][0]["suggestion_count"] == 2
    assert "brainstorm_suggestions" not in listing["result"]["transcripts"][0]

    guest = Card(
        await hass_ws_client(hass, access_token=hass_read_only_access_token),
        "guest_station",
    )
    assert (await guest.cmd(
        "chatassistant/register", station_id=guest.station_id, name="Testgast"
    ))["success"]
    cmd = "chatassistant/brainstorm/suggestions"
    result = await guest.cmd(cmd, station_id=guest.station_id, filename=filename)
    assert result["result"]["items"] == []
    result = await guest.cmd(cmd, station_id=card.station_id, filename=filename)
    assert not result["success"]

    target = {"filename": filename, "station_id": card.station_id}
    result = await card.cmd(cmd, **target)
    items = result["result"]["items"]
    assert items[1]["due"] is None
    confirmation = await card.cmd("chatassistant/brainstorm/add", items=items, **target)
    assert confirmation["result"] == {"added": 1, "total": 1}
    assert added == ["Werkraum aufräumen"]
    stale = await card.cmd("chatassistant/brainstorm/add", items=items, **target)
    assert stale["error"]["code"] == "brainstorm_failed"
    result = await card.cmd(cmd, **target)
    remaining = result["result"]["items"]
    assert [item["text"] for item in remaining] == ["Neue Ablage planen"]
    assert (await card.cmd(cmd, discard=True, **target))["success"]
    assert (await card.cmd(cmd, **target))["result"]["items"] == []
    await manager._async_suggest_brainstorm(
        filename, "Den Werkraum aufräumen.", {card.station_id}
    )
    agent.assert_awaited_once()
    assert added == ["Werkraum aufräumen"]
