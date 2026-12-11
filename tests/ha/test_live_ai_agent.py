"""Default AI assistant preselected, dead assistants named clearly (D5, 06.12.2026)."""
from __future__ import annotations

import logging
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


async def _setup(
    hass: HomeAssistant, agent: str, *, summary_enabled: bool = False
) -> MockConfigEntry:
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={"ai_summary_enabled": summary_enabled, "conversation_agent": agent},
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


async def test_builtin_agent_summary_skip_logs_once(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """Skipping automatic summaries with the built-in agent is informational."""
    entry = await _setup(hass, "homeassistant", summary_enabled=True)
    manager = hass.data[DOMAIN]["session_manager"]
    logger = "custom_components.chatassistant.session_manager"
    try:
        with caplog.at_level(logging.INFO, logger=logger):
            assert await manager.async_generate_call_summary("Test transcript") is None
            assert await manager.async_generate_call_summary("Another transcript") is None
        records = [
            record
            for record in caplog.records
            if record.name == logger and "AI call summaries need" in record.message
        ]
        assert [record.levelno for record in records] == [logging.INFO]
    finally:
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


async def test_summary_provider_failure_logs_only_a_generic_warning(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """Automatic summaries keep provider exceptions out of the log."""
    marker = "D4-automatic-provider-detail"

    async def dead_agent(call: ServiceCall) -> dict[str, Any]:
        raise RuntimeError(marker)

    hass.services.async_register(
        "conversation", "process", dead_agent, supports_response=SupportsResponse.ONLY
    )
    entry = await _setup(hass, "conversation.test_agent", summary_enabled=True)
    manager = hass.data[DOMAIN]["session_manager"]
    try:
        assert await manager.async_generate_call_summary("Test transcript") is None
        assert (
            "custom_components.chatassistant.session_manager",
            logging.WARNING,
            "Could not generate AI call summary",
        ) in caplog.record_tuples
        assert marker not in caplog.text
    finally:
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


@pytest.mark.parametrize("exception_type", [None, HomeAssistantError, RuntimeError])
async def test_agent_failure_reports_only_the_assistant(
    hass: HomeAssistant,
    hass_ws_client: Any,
    caplog: pytest.LogCaptureFixture,
    exception_type: type[Exception] | None,
) -> None:
    """Both transcript commands omit provider details from WebSocket errors."""
    marker = "D4-manual-provider-detail"

    async def dead_agent(call: ServiceCall) -> dict[str, Any]:
        if exception_type is not None:
            raise exception_type(marker)
        return {
            "response": {
                "response_type": "error",
                "speech": {"plain": {"speech": marker}},
            }
        }

    async def add_idea(call: ServiceCall) -> None:
        pass

    hass.config.language = "de"
    hass.services.async_register("brainstorm", "add_idea", add_idea)
    hass.services.async_register(
        "conversation", "process", dead_agent, supports_response=SupportsResponse.ONLY
    )
    agent = "conversation.test_agent"
    entry = await _setup(hass, agent)
    try:
        card = await _card(hass_ws_client, "test_station", "Test station")
        for result in (
            await card.cmd(
                "chatassistant/transcript/process",
                text="Test transcript",
                action="summary",
            ),
            await card.cmd("chatassistant/brainstorm/extract", text="Test transcript"),
        ):
            assert not result["success"]
            assert result["error"]["code"] == "ai_failed"
            assert result["error"]["message"] == (
                f"Der KI-Assistent {agent} konnte die Anfrage nicht abschließen. "
                "Bitte im Dialog einen anderen wählen oder ihn unter Einstellungen "
                "→ Geräte & Dienste prüfen."
            )
        assert marker not in caplog.text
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
