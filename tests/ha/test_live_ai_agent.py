"""Default AI assistant preselected, dead assistants named clearly (D5, 06.12.2026)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_live_transcripts import DOMAIN, _card

from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError
from homeassistant.setup import async_setup_component

CARD = Path(__file__).parents[2] / "custom_components/chatassistant/cards/chatassistant-card.js"


async def _setup(hass: HomeAssistant, agent: str) -> MockConfigEntry:
    assert await async_setup_component(hass, "http", {})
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


async def test_error_answer_names_the_assistant(hass: HomeAssistant) -> None:
    """An error from the assistant becomes ai_agent_failed with its detail."""

    async def dead_agent(call: ServiceCall) -> dict[str, Any]:
        return {"response": {"response_type": "error",
                             "speech": {"plain": {"speech": "404 model not found"}}}}

    hass.services.async_register(
        "conversation", "process", dead_agent, supports_response=SupportsResponse.ONLY
    )
    entry = await _setup(hass, "conversation.openrouter")
    manager = hass.data[DOMAIN]["session_manager"]
    try:
        with pytest.raises(HomeAssistantError) as err:
            await manager.async_process_transcript("A: Hallo", "summary")
        assert err.value.translation_key == "ai_agent_failed"
        assert err.value.translation_placeholders == {
            "agent": "conversation.openrouter",
            "detail": "404 model not found",
        }
        assert "404 model not found" in str(err.value)
    finally:
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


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


async def test_options_ai_step_saves_agent(hass: HomeAssistant) -> None:
    """D6b: the assistant has its own options step and keeps the other options."""
    assert await async_setup_component(hass, "homeassistant", {})
    assert await async_setup_component(hass, "conversation", {})
    entry = await _setup(hass, "conversation.home_assistant")
    hass.config_entries.async_update_entry(entry, options={**entry.options, "remote_name": "Oma"})
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    assert "ai" in flow["menu_options"]
    page = await hass.config_entries.options.async_configure(flow["flow_id"], {"next_step_id": "ai"})
    assert page["type"] is FlowResultType.FORM and page["step_id"] == "ai"
    keys = {str(k) for k in page["data_schema"].schema}
    assert keys == {"conversation_agent", "ai_summary_enabled", "ai_prompt"}
    done = await hass.config_entries.options.async_configure(
        page["flow_id"],
        {"conversation_agent": "conversation.home_assistant", "ai_summary_enabled": False, "ai_prompt": "Kurz"},
    )
    assert done["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options["ai_summary_enabled"] is False
    assert entry.options["ai_prompt"] == "Kurz"
    assert entry.options["remote_name"] == "Oma"
    # the remote step no longer carries the AI fields
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    remote = await hass.config_entries.options.async_configure(flow["flow_id"], {"next_step_id": "remote"})
    assert not {"conversation_agent", "ai_prompt"} & {str(k) for k in remote["data_schema"].schema}
    hass.config_entries.options.async_abort(remote["flow_id"])
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
