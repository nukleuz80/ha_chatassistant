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
from custom_components.chatassistant.telephony import PhoneCall
from custom_components.chatassistant.transcript_index import INDEX_STORE_KEY
from homeassistant.components import conversation
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_CALL_SERVICE
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse, callback
from homeassistant.data_entry_flow import FlowResultType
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


class _BrainstormStore:
    """Expose the runtime data interface used for a private Brainstorm import."""

    privacy_enabled = True

    def __init__(self) -> None:
        self.ideas: list[dict[str, Any]] = []
        self.owner: str | None = None
        self.fail_text = ""

    def get_idea(self, idea_id: str) -> dict[str, Any] | None:
        return next((idea for idea in self.ideas if idea["id"] == idea_id), None)

    async def async_import_json(
        self, data: dict[str, Any], user_id: str, known_users: set[str], keep: bool
    ) -> dict[str, int]:
        assert data["format"] == "brainstorm_hub"
        assert not known_users and not keep
        self.owner = user_id
        for idea in data["ideas"]:
            if idea["text"] != self.fail_text:
                self.ideas.append({**idea, "status": "active"})
        return {"added": len(self.ideas)}


def _brainstorm_store(hass: HomeAssistant) -> _BrainstormStore:
    store = _BrainstormStore()
    entry = MockConfigEntry(domain="brainstorm", state=ConfigEntryState.LOADED)
    entry.runtime_data = store
    entry.add_to_hass(hass)
    return store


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
    store = _brainstorm_store(hass)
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
    assert not added
    imported = [
        {key: value for key, value in idea.items() if key not in {"id", "status"}}
        for idea in store.ideas
    ]
    assert imported[0] == {
        "text": "Hecke schneiden", "source": "Protokoll: Test",
        "category": "Haus & Garten", "priority": "high", "due": "2026-12-12",
        "assignee": "person.lenja", "description": "Aus dem Gespräch: „Die Hecke …“",
    }
    assert imported[1] == {
        "text": "Zahnarzt", "source": "Protokoll: Test", "category": "Inbox",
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
    await hass.async_block_till_done()
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_auto_brainstorm_private_review_and_count_push(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
    hass_read_only_user: Any,
    hass_storage: dict[str, Any],
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    hass.config.language = "de"
    started = asyncio.Event()
    resume = asyncio.Event()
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

    @callback
    def notify(call: ServiceCall) -> None:
        notifications.append(dict(call.data))

    agent = AsyncMock(side_effect=extract)
    await _setup_auto_brainstorm(hass, monkeypatch, agent)
    old_add = AsyncMock()
    hass.services.async_register("brainstorm", "add_idea", old_add)
    store = _brainstorm_store(hass)
    store.fail_text = "Neue Ablage planen"
    for phone, user_id in [
        ("Test Phone", None), ("Unrelated Phone", hass_read_only_user.id),
        ("Unknown Phone", None),
    ]:
        service = f"mobile_app_{phone.lower().replace(' ', '_')}"
        hass.services.async_register("notify", service, notify)
        MockConfigEntry(
            domain="mobile_app", data={"device_name": phone, "user_id": user_id}
        ).add_to_hass(hass)
    await _brainstorm_entry(hass, **{
        CONF_BRAINSTORM_AUTO: True,
        "push_targets": [
            "notify.mobile_app_test_phone", "notify.mobile_app_unrelated_phone",
            "notify.mobile_app_unknown_phone",
        ],
        "push_own_user_only": False,
    })
    for event_type in (
        f"{DOMAIN}_call_event", EVENT_CALL_SERVICE, "brainstorm_idea_added"
    ):
        hass.bus.async_listen(event_type, lambda event: events.append(event.data))
    card = await _card(hass_ws_client, "test_station", "Teststation")
    manager = hass.data[DOMAIN]["session_manager"]
    user_id = manager.get_station(card.station_id).user_id
    matching = next(
        entry for entry in hass.config_entries.async_entries("mobile_app")
        if entry.data["device_name"] == "Test Phone"
    )
    hass.config_entries.async_update_entry(
        matching, data={**matching.data, "user_id": user_id}
    )
    try:
        filename = await asyncio.wait_for(_save_brainstorm_transcript(card), 5)
        await asyncio.wait_for(started.wait(), 5)
        await manager._async_suggest_brainstorm(
            filename, "Den Werkraum aufräumen.", {card.station_id}, {user_id}
        )
        agent.assert_awaited_once()
        assert not notifications and not store.ideas
    finally:
        resume.set()
    await hass.async_block_till_done()

    assert len(notifications) == 1
    push = notifications[0]
    assert push["message"] == "2 Vorschläge aus dem Gespräch"
    assert push["data"]["url"] == push["data"]["clickAction"]
    assert parse_qs(urlsplit(push["data"]["url"]).query) == {
        "ca_tab": ["transcripts"], "ca_transcript": [filename.split("_")[-1][:-4]],
    }
    assert "Werkraum" not in repr([push, events])
    assert filename not in repr([push, events])
    for own_user_only in (True, False):
        manager.push.configure(
            ["mobile_app_unrelated_phone", "mobile_app_unknown_phone"],
            own_user_only, [], [],
        )
        await manager.push.async_transcript_suggestions(filename, 2, {user_id})
    assert len(notifications) == 1
    assert not store.ideas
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
    assert result["error"]["code"] == "unauthorized"
    for command, args in (
        ("chatassistant/transcript/get", {}),
        ("chatassistant/transcript/process", {"action": "summary"}),
        ("chatassistant/brainstorm/extract", {}),
    ):
        result = await guest.cmd(command, filename=filename, **args)
        assert result["error"]["code"] == "unauthorized"
    agent.assert_awaited_once()
    result = await guest.cmd(cmd, station_id=card.station_id, filename=filename)
    assert not result["success"]

    target = {"filename": filename, "station_id": card.station_id}
    result = await card.cmd(cmd, **target)
    items = result["result"]["items"]
    assert items[1]["due"] is None
    store.privacy_enabled = False
    rejected = await card.cmd("chatassistant/brainstorm/add", items=items, **target)
    assert rejected["error"]["code"] == "brainstorm_failed"
    assert not store.ideas
    store.privacy_enabled = True
    confirmation = await card.cmd(
        "chatassistant/brainstorm/add",
        items=[{**item, "quote": "Manipuliertes Zitat"} for item in items], **target,
    )
    assert confirmation["result"] == {"added": 1, "total": 1, "duplicates": 0}
    assert store.ideas[0]["description"] == (
        "Aus dem Gespräch: „Den Werkraum aufräumen.“"
    )
    assert store.owner == user_id
    old_add.assert_not_awaited()
    assert "Werkraum" not in repr(events)
    assert "Neue Ablage" not in repr(events)
    stale = await card.cmd("chatassistant/brainstorm/add", items=items, **target)
    assert stale["error"]["code"] == "brainstorm_failed"
    result = await card.cmd(cmd, **target)
    remaining = result["result"]["items"]
    assert [item["text"] for item in remaining] == ["Neue Ablage planen"]
    assert (await card.cmd(cmd, discard=True, **target))["success"]
    assert (await card.cmd(cmd, **target))["result"]["items"] == []
    await manager._async_suggest_brainstorm(
        filename, "Den Werkraum aufräumen.", {card.station_id}, {user_id}
    )
    agent.assert_awaited_once()
    assert [idea["text"] for idea in store.ideas] == ["Werkraum aufräumen"]

async def _suggestion_result(
    _: conversation.ConversationInput,
) -> conversation.ConversationResult:
    response = IntentResponse(language="de")
    response.async_set_speech('[{"text":"Werkraum aufräumen","kind":"task"}]')
    return conversation.ConversationResult(response=response)


async def test_room_analysis_requires_matching_single_use_consent(
    hass: HomeAssistant, hass_ws_client: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    agent = AsyncMock(side_effect=_suggestion_result)
    await _setup_auto_brainstorm(hass, monkeypatch, agent)
    hass.services.async_register("brainstorm", "add_idea", AsyncMock())
    await _brainstorm_entry(hass, **{CONF_BRAINSTORM_AUTO: True})
    a = await _card(hass_ws_client, "test_room_a", "Station A")
    b = await _card(hass_ws_client, "test_room_b", "Station B")
    room_id, other_id = "1" * 32, "2" * 32

    async def consent(card: Card, action: str, *, informed: bool = True) -> None:
        result = await card.cmd(
            "chatassistant/transcript_consent", station_id=card.station_id,
            action=action, room_consent_id=room_id, analysis_notice=informed,
        )
        assert result["success"]

    async def save(card: Card, token: str) -> None:
        result = await card.cmd(
            "chatassistant/transcript/save_external", station_id=card.station_id,
            partner_name="Testgast", consent_id=token,
            lines=[{"sender": "Testgast", "text": "Den Werkraum aufräumen."}],
        )
        assert result["result"]["saved"]
        await hass.async_block_till_done()

    await consent(a, "accept")
    await save(a, room_id)
    await consent(a, "request")
    await consent(a, "accept", informed=False)
    await save(a, room_id)
    agent.assert_not_awaited()

    await consent(a, "accept")
    await save(b, room_id)
    await save(a, other_id)
    agent.assert_not_awaited()
    await consent(a, "stop")
    await save(a, room_id)
    agent.assert_not_awaited()

    await consent(a, "request")
    await consent(a, "accept")
    await save(a, room_id)
    await save(a, room_id)
    agent.assert_awaited_once()
    assert "Den Werkraum aufräumen." in agent.await_args.args[0].text


@pytest.mark.parametrize("consent", ["informed", "legacy", "stopped", "late_join"])
async def test_conference_suggestions_require_informed_consent_of_all(
    hass: HomeAssistant, hass_ws_client: Any, monkeypatch: pytest.MonkeyPatch,
    consent: str,
) -> None:
    agent = AsyncMock(side_effect=_suggestion_result)
    await _setup_auto_brainstorm(hass, monkeypatch, agent)
    hass.services.async_register("brainstorm", "add_idea", AsyncMock())
    await _brainstorm_entry(hass, **{CONF_BRAINSTORM_AUTO: True})
    a = await _card(hass_ws_client, "test_conf_a", "Station A")
    b = await _card(hass_ws_client, "test_conf_b", "Station B")
    for card in (a, b):
        await card.cmd("chatassistant/conference_join", station_id=card.station_id)
    for card, action in ((a, "request"), (b, "accept")):
        result = await card.cmd(
            "chatassistant/transcript_consent", station_id=card.station_id,
            action=action, analysis_notice=action == "request" or consent != "legacy",
        )
        assert result["result"]["delivered"] == 1
    if consent == "stopped":
        await b.cmd(
            "chatassistant/transcript_consent", station_id=b.station_id, action="stop"
        )
    cards = [a, b]
    if consent == "late_join":
        c = await _card(hass_ws_client, "test_conf_c", "Station C")
        await c.cmd("chatassistant/conference_join", station_id=c.station_id)
        cards.append(c)
    await a.cmd(
        "chatassistant/transcription", sender_id=a.station_id, target_id="all",
        text="Den Werkraum aufräumen.", is_final=True,
    )
    for card in cards:
        await card.cmd("chatassistant/conference_leave", station_id=card.station_id)
    await hass.async_block_till_done()
    assert agent.await_count == (2 if consent == "informed" else 0)


async def test_disconnect_permissions_and_stale_conference_proposals(
    hass: HomeAssistant, hass_ws_client: Any, hass_read_only_access_token: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    agent = AsyncMock(side_effect=_suggestion_result)
    await _setup_auto_brainstorm(hass, monkeypatch, agent)
    hass.services.async_register("brainstorm", "add_idea", AsyncMock())
    store = _brainstorm_store(hass)
    await _brainstorm_entry(hass, **{CONF_BRAINSTORM_AUTO: True})
    a = await _card(hass_ws_client, "test_conf_a", "Station A")

    async def read_only_card(station_id: str) -> Card:
        client = await hass_ws_client(access_token=hass_read_only_access_token)
        card = Card(client, station_id)
        result = await card.cmd(
            "chatassistant/register", station_id=station_id, name="Testgast"
        )
        assert result["success"]
        result = await card.cmd("chatassistant/subscribe_events", station_id=station_id)
        assert result["success"]
        return card

    b = await read_only_card("test_conf_b")
    for card in (a, b):
        await card.cmd("chatassistant/conference_join", station_id=card.station_id)
    for card, action in ((a, "request"), (b, "accept")):
        result = await card.cmd(
            "chatassistant/transcript_consent", station_id=card.station_id,
            action=action, analysis_notice=True,
        )
        assert result["result"]["delivered"] == 1
    await a.cmd(
        "chatassistant/transcription", sender_id=a.station_id, target_id="all",
        text="Den Werkraum aufräumen.", is_final=True,
    )

    manager = hass.data[DOMAIN]["session_manager"]
    manager.unregister_station(b.station_id, immediate=True)
    manager.unregister_station(a.station_id, immediate=True)
    await hass.async_block_till_done()
    assert agent.await_count == 2

    b = await read_only_card("test_conf_b_reconnected")
    result = await b.cmd("chatassistant/transcript/list", station_id=b.station_id)
    listed = result["result"]["transcripts"]
    assert sorted(item["partial"] for item in listed) == [False, True]
    part = next(item["filename"] for item in listed if item["partial"])
    full = next(item["filename"] for item in listed if not item["partial"])
    read = await b.cmd("chatassistant/transcript/get", filename=full)
    assert "Den Werkraum aufräumen." in read["result"]["text"]

    suggestions = "chatassistant/brainstorm/suggestions"
    add = "chatassistant/brainstorm/add"
    result = await b.cmd(suggestions, station_id=b.station_id, filename=full)
    proposals = result["result"]["items"]
    assert len(proposals) == 1
    for cmd, args in ((suggestions, {"discard": True}), (add, {"items": proposals})):
        denied = await b.cmd(cmd, station_id=b.station_id, filename=full, **args)
        assert denied["error"]["code"] == "unauthorized"
    assert not store.ideas

    a = await _card(hass_ws_client, "test_conf_a_reconnected", "Station A")
    for filename, text, count in (
        (part, "Werkraum aufräumen", 1), (full, "WERKRAUM aufräumen!", 0)
    ):
        result = await a.cmd(
            add, station_id=a.station_id, filename=filename,
            items=[{"suggestion_id": proposals[0]["suggestion_id"], "text": text}],
        )
        assert result["result"]["added"] == count
        assert result["result"]["duplicates"] == 1 - count
        result = await a.cmd(suggestions, station_id=a.station_id, filename=filename)
        assert result["result"]["items"] == []
    assert len(store.ideas) == 1


async def test_landline_analysis_requires_live_call_consent(
    hass: HomeAssistant, hass_ws_client: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    agent = AsyncMock(side_effect=_suggestion_result)
    await _setup_auto_brainstorm(hass, monkeypatch, agent)
    hass.services.async_register("brainstorm", "add_idea", AsyncMock())
    await _brainstorm_entry(hass, **{CONF_BRAINSTORM_AUTO: True})
    card = await _card(hass_ws_client, "test_landline", "Station A")
    manager = hass.data[DOMAIN]["session_manager"]
    call = PhoneCall(
        key="test-call", direction="in", number="5550100", name="",
        started=1767225600, answered=1767225601, station_id=card.station_id,
    )
    fields = {
        "station_id": card.station_id, "number": call.number,
        "direction": call.direction, "started": call.started * 1000,
    }
    result = await card.cmd("chatassistant/phone/transcript/consent", **fields)
    assert result["result"]["confirmed"] is False
    manager.phone.calls[call.key] = call
    save = {
        **fields,
        "lines": [{"sender": "Gegenstelle", "text": "Den Werkraum aufräumen."}],
    }
    result = await card.cmd("chatassistant/phone/transcript/save", **save)
    assert result["result"]["saved"]
    await hass.async_block_till_done()
    agent.assert_not_awaited()

    result = await card.cmd("chatassistant/phone/transcript/consent", **fields)
    assert result["result"]["confirmed"] is True
    result = await card.cmd("chatassistant/phone/transcript/save", **save)
    assert result["result"]["saved"]
    result = await card.cmd("chatassistant/phone/transcript/save", **save)
    assert result["result"]["saved"]
    await hass.async_block_till_done()
    agent.assert_awaited_once()

async def test_concurrent_calls_keep_transcripts_separate(
    hass: HomeAssistant, hass_ws_client: Any,
) -> None:
    assert await async_setup_component(hass, "http", {})
    await _brainstorm_entry(hass)
    manager = hass.data[DOMAIN]["session_manager"]
    for first, second, text in (
        ("demo_a", "demo_b_demo_c", "Erstes Gespräch"),
        ("demo_a_demo_b", "demo_c", "Zweites Gespräch"),
    ):
        a = await _card(hass_ws_client, first, "Station A")
        await _card(hass_ws_client, second, "Station B")
        manager.get_station(first).current_peer_id = second
        manager.get_station(second).current_peer_id = first
        await a.cmd(
            "chatassistant/transcription", sender_id=first, target_id=second,
            text=text, is_final=True,
        )

    for station, text in (
        ("demo_a", "Erstes Gespräch"), ("demo_c", "Zweites Gespräch"),
    ):
        assert [line["text"] for line in manager.current_transcript(station)] == [text]
