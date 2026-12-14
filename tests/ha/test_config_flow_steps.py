"""Smoke tests for all split options flow steps (E1g / #165)."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, patch

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.chatassistant import const as c
from custom_components.chatassistant.config_flow_steps import (
    AnnounceOptionsMixin,
    CallsOptionsMixin,
    MessengerOptionsMixin,
    PhoneOptionsMixin,
    TranscriptionOptionsMixin,
)
from custom_components.chatassistant.const import DOMAIN
from custom_components.chatassistant.weekly_review import CONF_WEEKLY_REVIEW_ENABLED
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType


def test_options_flow_mixins_present() -> None:
    """ChatAssistantOptionsFlow is composed from area-grouped mixins."""
    from custom_components.chatassistant.config_flow import ChatAssistantOptionsFlow

    for mixin in (
        CallsOptionsMixin,
        PhoneOptionsMixin,
        AnnounceOptionsMixin,
        TranscriptionOptionsMixin,
        MessengerOptionsMixin,
    ):
        assert issubclass(ChatAssistantOptionsFlow, mixin)


async def test_all_options_steps_reachable_and_save(hass: HomeAssistant) -> None:
    """Every options step is reachable from init and persists updated options."""
    entry = MockConfigEntry(domain=DOMAIN, title="ChatAssistant", data={}, options={})
    entry.add_to_hass(hass)

    # Init menu reachable
    init = await hass.config_entries.options.async_init(entry.entry_id)
    assert init["type"] is FlowResultType.MENU
    assert "reachability" in init["menu_options"]

    # 1. reachability (G4 / #161)
    r_form = await hass.config_entries.options.async_configure(
        init["flow_id"], {"next_step_id": "reachability"}
    )
    assert r_form["type"] is FlowResultType.FORM
    assert r_form["step_id"] == "reachability"
    r_save = await hass.config_entries.options.async_configure(
        r_form["flow_id"], {c.CONF_GLOBAL_REACHABILITY: False}
    )
    assert r_save["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[c.CONF_GLOBAL_REACHABILITY] is False

    # 2. announce, read_aloud, push, ai, weekly_review, statistics
    simple_steps: list[tuple[str, dict[str, Any], str, Any]] = [
        ("announce", {c.CONF_ANNOUNCE_ECHOS: []}, c.CONF_ANNOUNCE_ECHOS, []),
        ("read_aloud", {c.CONF_READ_SENDER: False}, c.CONF_READ_SENDER, False),
        ("push", {c.CONF_PUSH_TARGETS: []}, c.CONF_PUSH_TARGETS, []),
        ("ai", {c.CONF_AI_SUMMARY_ENABLED: False}, c.CONF_AI_SUMMARY_ENABLED, False),
        (
            "weekly_review",
            {CONF_WEEKLY_REVIEW_ENABLED: False},
            CONF_WEEKLY_REVIEW_ENABLED,
            False,
        ),
        ("statistics", {c.CONF_CALL_LOG_ENABLED: False}, c.CONF_CALL_LOG_ENABLED, False),
    ]
    for step_id, payload, check_key, expected in simple_steps:
        flow = await hass.config_entries.options.async_init(entry.entry_id)
        form = await hass.config_entries.options.async_configure(
            flow["flow_id"], {"next_step_id": step_id}
        )
        assert form["type"] is FlowResultType.FORM
        assert form["step_id"] == step_id
        saved = await hass.config_entries.options.async_configure(form["flow_id"], payload)
        assert saved["type"] is FlowResultType.CREATE_ENTRY
        assert entry.options[check_key] == expected

    # 3. privacy
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    p_form = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "privacy"}
    )
    assert p_form["step_id"] == "privacy"
    p_save = await hass.config_entries.options.async_configure(
        p_form["flow_id"], {c.CONF_ANONYMIZE_NOTIFICATIONS: True}
    )
    assert p_save["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[c.CONF_ANONYMIZE_NOTIFICATIONS] is True

    # 4. transcription
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    t_form = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "transcription"}
    )
    assert t_form["step_id"] == "transcription"
    t_save = await hass.config_entries.options.async_configure(
        t_form["flow_id"], {c.CONF_SAVE_TRANSCRIPTS: False}
    )
    assert t_save["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[c.CONF_SAVE_TRANSCRIPTS] is False

    # 5. cameras, doorbell, xplora_access, phone, whatsapp, telegram, matrix, discord, signal (menu/form reachable)
    for menu_or_form in ("cameras", "doorbell", "phone"):
        flow = await hass.config_entries.options.async_init(entry.entry_id)
        with patch("custom_components.chatassistant.config_flow.discovery_candidates", return_value=[]):
            res = await hass.config_entries.options.async_configure(
                flow["flow_id"], {"next_step_id": menu_or_form}
            )
        assert res["step_id"] == menu_or_form

    flow = await hass.config_entries.options.async_init(entry.entry_id)
    with patch("custom_components.chatassistant.config_flow.async_xplora_message_entries", return_value=[]):
        xplora_res = await hass.config_entries.options.async_configure(
            flow["flow_id"], {"next_step_id": "xplora_access"}
        )
    assert xplora_res["type"] is FlowResultType.ABORT
    assert xplora_res["reason"] == "xplora_no_watches"

    for msg_step in ("whatsapp", "telegram", "matrix", "discord", "signal"):
        flow = await hass.config_entries.options.async_init(entry.entry_id)
        with (
            patch("custom_components.chatassistant.config_flow.async_load_matrix_session", AsyncMock(return_value=None)),
            patch("custom_components.chatassistant.config_flow.async_load_discord_session", AsyncMock(return_value=None)),
        ):
            res = await hass.config_entries.options.async_configure(
                flow["flow_id"], {"next_step_id": msg_step}
            )
        assert res["type"] is FlowResultType.FORM
        assert res["step_id"] == msg_step
