"""Default AI assistant preselected, dead assistants named clearly (D5, 06.12.2026)."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock

import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
)
from test_live_transcripts import DOMAIN, _card
from test_live_weekly_review import _ReviewAgent

from custom_components.chatassistant import websocket
from homeassistant.components import conversation
from homeassistant.components.conversation.chat_log import async_subscribe_chat_logs
from homeassistant.const import EVENT_CALL_SERVICE
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.intent import IntentResponse, IntentResponseErrorCode
from homeassistant.setup import async_setup_component

CARD = Path(__file__).parents[2] / "custom_components/chatassistant/cards/chatassistant-card.js"
AGENT = "conversation.text_test"
CONTROL_AGENT = "conversation.control_test"


async def _setup(hass: HomeAssistant, agent: str) -> MockConfigEntry:
    assert await async_setup_component(hass, "http", {})
    assert await async_setup_component(hass, "homeassistant", {})
    assert await async_setup_component(hass, "conversation", {})
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={"ai_summary": False, "conversation_agent": agent},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def _agents(hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch) -> AsyncMock:
    monkeypatch.setattr(
        _ReviewAgent._async_handle_message,
        "__module__",
        "homeassistant.components.ollama.conversation",
    )
    process = AsyncMock()
    safe_agent = _ReviewAgent(process)
    control_agent = _ReviewAgent(process)
    control_agent._attr_supported_features = (
        conversation.ConversationEntityFeature.CONTROL
    )
    entities = {AGENT: safe_agent, CONTROL_AGENT: control_agent}
    monkeypatch.setattr(conversation, "async_get_agent", lambda _, key: entities.get(key))
    for entity_id in entities:
        hass.states.async_set(entity_id, "idle")
    return process


async def test_targets_name_default_agent(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """The card learns the default assistant from the options."""
    entry = await _setup(hass, "conversation.claude")
    card = await _card(hass_ws_client, "st_a", "Flur")
    try:
        res = await card.cmd("chatassistant/message/targets")
        assert res["success"] and res["result"]["agent"] == "conversation.claude"
    finally:
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


async def test_builtin_default_is_not_offered(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """The built-in agent is never preselected."""
    entry = await _setup(hass, "conversation.home_assistant")
    card = await _card(hass_ws_client, "st_a", "Flur")
    try:
        res = await card.cmd("chatassistant/message/targets")
        assert res["result"]["agent"] == "" and res["result"]["ai"] is False
    finally:
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


@pytest.mark.parametrize("raises", [False, True])
async def test_analysis_omits_agent_error_details(
    hass: HomeAssistant,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    raises: bool,
) -> None:
    """Provider exception and response text stay out of public errors and logs."""
    await _setup(hass, AGENT)
    manager = hass.data[DOMAIN]["session_manager"]
    process = _agents(hass, monkeypatch)
    private_text = "Vertraulicher Testinhalt"
    caplog.set_level(logging.DEBUG)

    async def fail(
        request: conversation.ConversationInput,
    ) -> conversation.ConversationResult:
        logging.getLogger("test_analysis_provider").debug("Prompt %s", request.text)
        if raises:
            raise RuntimeError(request.text)
        response = IntentResponse(language="de")
        response.async_set_error(IntentResponseErrorCode.UNKNOWN, request.text)
        return conversation.ConversationResult(response=response)

    process.side_effect = fail
    with pytest.raises(HomeAssistantError) as err:
        await manager.async_process_transcript(private_text, "summary")
    assert err.value.translation_key == "ai_analysis_failed"
    assert err.value.translation_placeholders == {"agent": "Test review"}
    assert private_text not in str(err.value)
    assert err.value.__context__ is None

    manager.ai_summary_enabled = True
    assert await manager.async_generate_call_summary(private_text) is None
    assert process.await_count == 2
    assert "ai_analysis_failed" in caplog.text
    assert private_text not in caplog.text


async def test_manual_and_automatic_analysis_use_private_chat_log(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    await _setup(hass, AGENT)
    manager = hass.data[DOMAIN]["session_manager"]
    process = _agents(hass, monkeypatch)
    private_text = "Vertraulicher Testinhalt"
    answer = IntentResponse(language="de")
    expected = "Kurze Testzusammenfassung"
    answer.async_set_speech(expected)
    process.return_value = conversation.ConversationResult(response=answer)
    caplog.set_level(logging.DEBUG)
    events = async_capture_events(hass, EVENT_CALL_SERVICE)
    chat_events: list[dict[str, Any]] = []
    unsubscribe = async_subscribe_chat_logs(
        hass, lambda _id, _type, data: chat_events.append(data)
    )
    try:
        assert await manager.async_process_transcript(private_text, "summary") == expected
        manager.ai_summary_enabled = True
        assert await manager.async_generate_call_summary(private_text) == expected
        with pytest.raises(HomeAssistantError) as error:
            await manager.async_process_transcript(
                private_text, "summary", agent_id=CONTROL_AGENT
            )
        assert error.value.translation_key == "ai_agent_unsafe"
        await hass.async_block_till_done()
    finally:
        unsubscribe()

    assert process.await_count == 2
    assert private_text in process.await_args.args[0].text
    assert not any(event.data["domain"] == "conversation" for event in events)
    assert private_text not in caplog.text
    assert private_text not in repr(chat_events)
    assert "transcript" not in manager.last_call_summary


@pytest.mark.parametrize(
    ("command", "extra"),
    [("get", {}), ("process", {"action": "summary"})],
)
async def test_websocket_transcript_read_errors_log_a_file_id_only(
    hass: HomeAssistant,
    hass_ws_client: Any,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    command: str,
    extra: dict[str, str],
) -> None:
    await _setup(hass, AGENT)
    private_text = "Fehler enthält das vertrauliche Testprotokoll"
    filename = "call_1767628800_a1b2c3d4e5f67890.txt"

    def fail_read(*_args: Any) -> str:
        raise OSError(private_text)

    monkeypatch.setattr(websocket, "read_transcript", fail_read)
    caplog.set_level(logging.DEBUG, logger=websocket.__name__)
    card = await _card(hass_ws_client, "st_a", "Flur")
    result = await card.cmd(
        f"chatassistant/transcript/{command}", filename=filename, **extra
    )
    assert result["error"]["code"] == "not_found"
    assert filename in caplog.text
    assert private_text not in caplog.text


async def test_removed_assistant_is_reported(hass: HomeAssistant) -> None:
    """With Conversation loaded, an unknown assistant is 'no longer installed'."""
    assert await async_setup_component(hass, "homeassistant", {})
    assert await async_setup_component(hass, "conversation", {})
    entry = await _setup(hass, "conversation.claude")
    manager = hass.data[DOMAIN]["session_manager"]
    try:
        with pytest.raises(HomeAssistantError) as err:
            await manager.async_process_transcript("A: Hallo", "summary", agent_id="conversation.gone")
        assert err.value.translation_key == "ai_agent_missing"
        assert "conversation.gone" in str(err.value)
        with pytest.raises(HomeAssistantError) as builtin:
            await manager.async_process_transcript(
                "A: Hallo", "summary", agent_id="conversation.home_assistant"
            )
        assert builtin.value.translation_key == "ai_agent_builtin"
    finally:
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


def test_card_preselects_default_after_last_choice() -> None:
    """Last choice wins, otherwise the default from the options; marked '(Standard)'."""
    card = CARD.read_text(encoding="utf-8")
    assert "const preset = (this._msgTargets && this._msgTargets.agent) || '';" in card
    assert "else if (agents.some((a) => a.id === preset)) agentSel.value = preset;" in card
    assert "' (Standard)'" in card


async def test_options_ai_step_saves_agent(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """D6b: the assistant has its own options step and keeps the other options."""
    assert await async_setup_component(hass, "homeassistant", {})
    assert await async_setup_component(hass, "conversation", {})
    entry = await _setup(hass, "conversation.home_assistant")
    _agents(hass, monkeypatch)
    hass.config_entries.async_update_entry(entry, options={**entry.options, "remote_name": "Oma"})
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    assert "ai" in flow["menu_options"]
    page = await hass.config_entries.options.async_configure(flow["flow_id"], {"next_step_id": "ai"})
    assert page["type"] is FlowResultType.FORM and page["step_id"] == "ai"
    keys = {str(k) for k in page["data_schema"].schema}
    assert keys == {"conversation_agent", "ai_summary_enabled", "ai_prompt"}
    selector = next(
        value for key, value in page["data_schema"].schema.items()
        if str(key) == "conversation_agent"
    )
    assert [option["value"] for option in selector.config["options"]] == [AGENT]
    invalid = await hass.config_entries.options.async_configure(
        page["flow_id"], {"ai_summary_enabled": True}
    )
    assert invalid["errors"] == {"conversation_agent": "ai_analysis_agent_required"}
    done = await hass.config_entries.options.async_configure(
        page["flow_id"],
        {"conversation_agent": AGENT, "ai_summary_enabled": False, "ai_prompt": "Kurz"},
    )
    assert done["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options["ai_summary_enabled"] is False
    assert entry.options["conversation_agent"] == AGENT
    assert entry.options["ai_prompt"] == "Kurz"
    assert entry.options["remote_name"] == "Oma"
    # the remote step no longer carries the AI fields
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    remote = await hass.config_entries.options.async_configure(flow["flow_id"], {"next_step_id": "remote"})
    assert not {"conversation_agent", "ai_prompt"} & {str(k) for k in remote["data_schema"].schema}
    hass.config_entries.options.async_abort(remote["flow_id"])
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
