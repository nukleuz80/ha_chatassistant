"""Smoke tests for all split options flow steps (E1g / #165)."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.chatassistant import const as c
from custom_components.chatassistant.config_flow import ChatAssistantOptionsFlow
from custom_components.chatassistant.config_flow_steps import (
    AnnounceOptionsMixin,
    CallsOptionsMixin,
    MessengerOptionsMixin,
    PhoneOptionsMixin,
    TranscriptionOptionsMixin,
)
from custom_components.chatassistant.const import DOMAIN
from custom_components.chatassistant.weekly_review import CONF_WEEKLY_REVIEW_ENABLED
from homeassistant.auth.const import GROUP_ID_USER
from homeassistant.components.frontend.storage import async_user_store
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResult, FlowResultType
from homeassistant.loader import async_get_integration
from homeassistant.setup import async_process_deps_reqs, async_setup_component


def test_options_flow_mixins_present() -> None:
    """ChatAssistantOptionsFlow is composed from area-grouped mixins."""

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
    init = await hass.config_entries.options.async_configure(
        init["flow_id"], {"next_step_id": "house"}
    )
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
        ("push", {c.CONF_PUSH_TARGETS: []}, c.CONF_MESSENGER_PUSH_TARGETS, []),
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
        group = "notifications"
        if step_id in ("ai", "weekly_review"):
            group = "intelligence"
        elif step_id == "statistics":
            group = "data_privacy"
        flow = await hass.config_entries.options.async_configure(
            flow["flow_id"], {"next_step_id": group}
        )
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
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "data_privacy"}
    )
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
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "intelligence"}
    )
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
        if menu_or_form != "phone":
            group = "house" if menu_or_form == "cameras" else "doors"
            flow = await hass.config_entries.options.async_configure(
                flow["flow_id"], {"next_step_id": group}
            )
        with patch("custom_components.chatassistant.config_flow.discovery_candidates", return_value=[]):
            res = await hass.config_entries.options.async_configure(
                flow["flow_id"], {"next_step_id": menu_or_form}
            )
        assert res["step_id"] == (
            "doorbell_camera" if menu_or_form == "doorbell" else menu_or_form
        )

    flow = await hass.config_entries.options.async_init(entry.entry_id)
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "messengers"}
    )
    with patch("custom_components.chatassistant.config_flow.async_xplora_message_entries", return_value=[]):
        xplora_res = await hass.config_entries.options.async_configure(
            flow["flow_id"], {"next_step_id": "xplora_access"}
        )
    assert xplora_res["type"] is FlowResultType.ABORT
    assert xplora_res["reason"] == "xplora_no_watches"

    for msg_step in ("whatsapp", "telegram", "matrix", "discord", "signal"):
        flow = await hass.config_entries.options.async_init(entry.entry_id)
        flow = await hass.config_entries.options.async_configure(
            flow["flow_id"], {"next_step_id": "messengers"}
        )
        with (
            patch("custom_components.chatassistant.config_flow.async_load_matrix_session", AsyncMock(return_value=None)),
            patch("custom_components.chatassistant.config_flow.async_load_discord_session", AsyncMock(return_value=None)),
        ):
            res = await hass.config_entries.options.async_configure(
                flow["flow_id"], {"next_step_id": msg_step}
            )
        assert res["type"] is FlowResultType.FORM
        assert res["step_id"] == msg_step


@pytest.mark.parametrize("language", ["de", "en"])
@pytest.mark.parametrize("mode", ["off", "partial", "all"])
async def test_options_menu_status(
    hass: HomeAssistant, language: str, mode: str
) -> None:
    """Summarize only enabled features in the flow language."""
    active = mode != "off"
    full = mode == "all"
    options = {
        c.CONF_GLOBAL_REACHABILITY: full,
        c.CONF_CAMERAS: [{"id": "test"}] if full else [],
        c.CONF_PUSH_TARGETS: ["test"] if active else [],
        c.CONF_ANNOUNCE_ECHOS: ["test"] if active else [],
        c.CONF_READ_TARGETS: ["test"] if full else [],
        "doorbell_profiles": [
            {"id": "test", "enabled": active, "live": {"camera_entity": "camera.test"}}
        ],
        "door_ai": full,
        c.CONF_MSG_TELEGRAM_ENABLED: active,
        c.CONF_MSG_SIGNAL_ENABLED: active,
        c.CONF_MSG_WHATSAPP_ENABLED: full,
        c.CONF_MSG_MATRIX_ENABLED: active,
        c.CONF_MSG_DISCORD_ENABLED: full,
        c.CONF_PHONE_ENABLED: full,
        c.CONF_PHONE_GUARD: {"enabled": full},
        c.CONF_REMOTE_ENABLED: full,
        c.CONF_AI_SUMMARY_ENABLED: full,
        c.CONF_SAVE_TRANSCRIPTS: full,
        c.CONF_CALL_LOG_ENABLED: full,
    }
    entry = MockConfigEntry(domain=DOMAIN, options=options)
    entry.add_to_hass(hass)
    menu = await hass.config_entries.options.async_init(
        entry.entry_id, context={"language": language}
    )
    de = language == "de"
    empty = "Nicht eingerichtet" if de else "Not set up"
    # The doorman page only shows up with the landline.
    assert ("phone_guard" in menu["menu_options"]) is full
    expected = dict.fromkeys([*menu["menu_options"][:-1], "phone_guard"], empty)
    if active:
        expected.update(
            notifications="Push, Ansagen" if de else "Push, Announcements",
            doors="Klingel" if de else "Doorbell",
            messengers="Telegram, Signal, Matrix",
        )
    if full:
        expected.update(
            house="Erreichbarkeit, Kamera-Reiter"
            if de
            else "Reachability, Camera tabs",
            notifications="Push, Ansagen, Vorlesen"
            if de
            else "Push, Announcements, Read aloud",
            doors="Klingel, Klassische KI" if de else "Doorbell, Classic AI",
            messengers="Telegram, Signal, WhatsApp, Matrix, Discord",
            phone="Festnetz" if de else "Landline",
            phone_guard="An" if de else "On",
            remote="Fernverbindung" if de else "Remote connection",
            intelligence="KI-Zusammenfassung, Mitschriften speichern"
            if de
            else "AI summary, Save transcripts",
            data_privacy="Anrufbuch" if de else "Call log",
        )
    assert menu["description_placeholders"] == expected


@pytest.mark.parametrize(
    ("server", "account", "house", "empty"),
    [
        ("de", "en", "Reachability", "Not set up"),
        ("en", "de", "Erreichbarkeit", "Nicht eingerichtet"),
        ("de", None, "Erreichbarkeit", "Nicht eingerichtet"),
    ],
)
async def test_options_menu_account_language(
    hass: HomeAssistant,
    hass_client: Any,
    hass_admin_user: Any,
    server: str,
    account: str | None,
    house: str,
    empty: str,
) -> None:
    """Open options over HTTP without injecting a language into the flow."""
    hass.config.language = server
    assert await async_setup_component(hass, "config", {})
    entry = MockConfigEntry(domain=DOMAIN)
    entry.add_to_hass(hass)
    if account is not None:
        store = await async_user_store(hass, hass_admin_user.id)
        await store.async_set_item("language", {"language": account})
    # Opening the flow sets these up; their pages have to exist before the server runs.
    integration = await async_get_integration(hass, DOMAIN)
    await async_process_deps_reqs(hass, {}, integration)
    await hass.async_block_till_done()
    components = set(hass.config.components)
    client = await hass_client()
    response = await client.post(
        "/api/config/config_entries/options/flow", json={"handler": entry.entry_id}
    )
    assert response.status == 200
    assert set(hass.config.components) == components
    status = (await response.json())["description_placeholders"]
    assert status["house"] == house
    assert status["notifications"] == empty


async def test_options_menu_round_trip(hass: HomeAssistant) -> None:
    """Visit all pages in one flow and keep navigation out of saved options."""
    groups = {
        "house": [
            "card", "reachability", "screen_share", "babyphone", "family_alerts",
            "shared_entities", "cameras",
        ],
        "notifications": ["push", "announce", "read_aloud"],
        "doors": ["doorbell", "door_dialog", "door_assistant"],
        "messengers": [
            "telegram",
            "whatsapp",
            "signal",
            "matrix",
            "discord",
            "facebook",
            "playstation",
            "child_messenger",
            "xplora_access",
            "action_contacts",
        ],
        "intelligence": ["transcription", "ai", "weekly_review"],
        "data_privacy": ["user_access", "privacy", "statistics"],
    }
    original = {
        "door_keep": True,
        "phone_ami_port": 5500,
        "phone_ws_port": 8500,
        "phone_secret": "fixture",
        "announce_conference_text": "Test",
        "tg_api_hash": "fixture",
        "global_reachability": False,
        "shared_secret": "fixture",
        "doorbell_profiles": [{"id": "test", "enabled": False}],
        # Saved chats stay offered while no messenger runs
        "action_contacts": [{"module": "whatsapp", "id": "c1", "name": "Example"}],
    }
    entry = MockConfigEntry(domain=DOMAIN, options=original)
    entry.add_to_hass(hass)
    # Areas can only be set for somebody who is not an administrator
    # (the first user of an instance is always its owner)
    await hass.auth.async_create_user("Owner")
    member = await hass.auth.async_create_user("Member", group_ids=[GROUP_ID_USER])
    api = hass.config_entries.options
    menu = await api.async_init(entry.entry_id)
    assert menu["menu_options"] == [
        "house",
        "notifications",
        "doors",
        "messengers",
        "phone",
        "remote",
        "intelligence",
        "data_privacy",
        "finish",
    ]
    assert menu["description_placeholders"]["doors"] == "Not set up"

    async def submit(**data: Any) -> Any:
        return await api.async_configure(menu["flow_id"], data)

    with (
        patch(
            "custom_components.chatassistant.config_flow.async_list_dashboards",
            return_value={},
        ),
        patch(
            "custom_components.chatassistant.config_flow.async_xplora_message_entries",
            return_value=[SimpleNamespace(id="watch")],
        ),
        patch(
            "custom_components.chatassistant.config_flow.async_xplora_thread_name",
            return_value="Watch",
        ),
    ):
        for group, pages in groups.items():
            submenu = await submit(next_step_id=group)
            assert submenu["menu_options"] == [*pages, "init"]
            for page in pages:
                form = await submit(next_step_id=page)
                assert form["step_id"] == page
                if page == "cameras":
                    await submit(next_step_id="camera_add")
                    saved = await submit(camera_entity="camera.test", back=True)
                    assert saved["step_id"] == "cameras"
                    assert "camera_choose" in saved["menu_options"]
                    await submit(next_step_id="camera_choose")
                    camera_id = entry.options["cameras"][0]["id"]
                    result = await submit(camera_id=camera_id, back=True)
                    assert result["step_id"] == "cameras"
                    assert (await submit(next_step_id="house"))["step_id"] == group
                    continue
                values = {"watch": "watch"} if page == "xplora_access" else {}
                if page == "card":
                    values = {"place": "none"}
                if page == "user_access":
                    values = {"user": member.id}
                assert form["data_schema"](values)["back"] is False
                if page in ("door_assistant", "announce", "telegram"):
                    assert form["data_schema"].schema["advanced"].options["collapsed"]
                result = await submit(**values, back=True)
                assert result["step_id"] == group, (page, result.get("errors"))
                assert not {"back", "advanced"} & entry.options.keys()
            assert (await submit(next_step_id="init"))["step_id"] == "init"

    for direct in ("phone", "remote"):
        form = await submit(next_step_id=direct)
        sections = {}
        if direct == "remote":
            sections = {
                key: {}
                for key in (
                    "own_addresses",
                    "room",
                    "cloudflare",
                    "turn",
                    "notify_bridges",
                )
            }
        else:
            assert form["data_schema"].schema["advanced"].options["collapsed"]
        assert (await submit(**sections, back=True))["step_id"] == "init"

    assert all(entry.options[key] == value for key, value in original.items())
    assert "back" not in entry.options["screen_share"]
    before = dict(entry.options)
    assert (await submit(next_step_id="finish"))["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == before


async def test_back_saves_before_finish(hass: HomeAssistant) -> None:
    """Reopen saved values and refresh status without closing the flow."""
    entry = MockConfigEntry(domain=DOMAIN, options={"messenger_signal_enabled": True})
    entry.add_to_hass(hass)
    api = hass.config_entries.options
    flow = await api.async_init(entry.entry_id)
    assert flow["description_placeholders"]["messengers"] == "Signal"
    flow_id = flow["flow_id"]
    await api.async_configure(flow_id, {"next_step_id": "doors"})
    await api.async_configure(flow_id, {"next_step_id": "door_assistant"})
    result = await api.async_configure(
        flow_id, {"back": True, "advanced": {"door_keep": True}}
    )
    assert result["step_id"] == "doors"
    assert entry.options["door_keep"] is True
    again = await api.async_configure(flow_id, {"next_step_id": "door_assistant"})
    assert again["data_schema"]({})["advanced"] == {"door_keep": True}
    await api.async_configure(flow_id, {"back": True})
    await api.async_configure(flow_id, {"next_step_id": "init"})
    await api.async_configure(flow_id, {"next_step_id": "house"})
    await api.async_configure(flow_id, {"next_step_id": "reachability"})
    await api.async_configure(flow_id, {"back": True, "global_reachability": False})
    menu = await api.async_configure(flow_id, {"next_step_id": "init"})
    assert menu["description_placeholders"]["house"] == "Not set up"
    api.async_abort(flow_id)
    assert entry.options["door_keep"] is True
    assert entry.options["global_reachability"] is False


async def test_back_from_doorbell_camera(hass: HomeAssistant) -> None:
    """Leaving camera selection must not create a partial doorbell profile."""
    entry = MockConfigEntry(domain=DOMAIN, options={"door_keep": True})
    entry.add_to_hass(hass)
    hass.states.async_set("camera.test", "idle")
    api = hass.config_entries.options
    flow = await api.async_init(entry.entry_id)
    flow_id = flow["flow_id"]
    await api.async_configure(flow_id, {"next_step_id": "doors"})
    hass.states.async_set("camera.second", "idle")
    form = await api.async_configure(flow_id, {"next_step_id": "doorbell"})
    assert form["step_id"] == "doorbell_camera"
    result = await api.async_configure(
        flow_id, {c.CONF_DOORBELL_CAMERA_ENTITY: "camera.test", "back": True}
    )
    assert result["step_id"] == "doors"
    assert entry.options == {"door_keep": True}
    api.async_abort(flow_id)


async def _open_advanced(
    hass: HomeAssistant, entry: MockConfigEntry, menu: str | None, step: str
) -> FlowResult:
    """Start a fresh options flow for a page with advanced settings."""
    api = hass.config_entries.options
    flow = await api.async_init(entry.entry_id)
    if menu:
        await api.async_configure(flow["flow_id"], {"next_step_id": menu})
    return await api.async_configure(flow["flow_id"], {"next_step_id": step})


def _advanced_default(form: FlowResult) -> dict[str, Any]:
    """Inspect the section default before validation fills in child fields."""
    marker = next(key for key in form["data_schema"].schema if key == "advanced")
    return marker.default()


@pytest.mark.parametrize(
    ("menu", "step", "values"),
    [
        ("doors", "door_assistant", {"door_keep": True}),
        ("notifications", "announce", {c.CONF_ANNOUNCE_CONFERENCE_TEXT: "Test"}),
        (None, "phone", {c.CONF_PHONE_AMI_PORT: 5040, c.CONF_PHONE_WS_PORT: 8090}),
    ],
)
async def test_advanced_round_trip(
    hass: HomeAssistant, menu: str | None, step: str, values: dict[str, Any]
) -> None:
    """Save with OK and reopen with both section and child defaults intact."""
    entry = MockConfigEntry(domain=DOMAIN)
    entry.add_to_hass(hass)
    api = hass.config_entries.options
    form = await _open_advanced(hass, entry, menu, step)
    result = await api.async_configure(form["flow_id"], {"advanced": values})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert "advanced" not in entry.options
    assert values.items() <= entry.options.items()

    again = await _open_advanced(hass, entry, menu, step)
    assert _advanced_default(again) == values
    assert again["data_schema"]({"advanced": {}})["advanced"] == values
    api.async_abort(again["flow_id"])


async def test_advanced_telegram_logout(hass: HomeAssistant) -> None:
    """Logout is a one-shot action. Only the disabled state persists."""
    entry = MockConfigEntry(domain=DOMAIN, options={c.CONF_MSG_TELEGRAM_ENABLED: True})
    entry.add_to_hass(hass)
    api = hass.config_entries.options
    form = await _open_advanced(hass, entry, "messengers", "telegram")
    remove_session = "custom_components.chatassistant.config_flow.async_remove_session"
    with patch(remove_session) as rm:
        await api.async_configure(form["flow_id"], {"advanced": {"tg_logout": True}})
        rm.assert_awaited_once_with(hass)
    assert entry.options == {c.CONF_MSG_TELEGRAM_ENABLED: False}
    again = await _open_advanced(hass, entry, "messengers", "telegram")
    assert again["data_schema"]({})[c.CONF_MSG_TELEGRAM_ENABLED] is False
    assert _advanced_default(again) == {"tg_logout": False}
    api.async_abort(again["flow_id"])


async def test_advanced_migration(hass: HomeAssistant) -> None:
    """Recover nested settings without overriding flat values or replaying logout."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        options={
            c.CONF_PHONE_WS_PORT: 8091,
            "advanced": {
                "door_keep": True,
                c.CONF_PHONE_AMI_PORT: 5040,
                c.CONF_PHONE_WS_PORT: 8090,
                "tg_logout": True,
            },
        },
    )
    entry.add_to_hass(hass)
    api = hass.config_entries.options
    form = await _open_advanced(hass, entry, "doors", "door_assistant")
    assert _advanced_default(form) == {"door_keep": True}
    assert form["data_schema"]({"advanced": {}})["advanced"] == {"door_keep": True}
    await api.async_configure(form["flow_id"], {"advanced": {"door_keep": False}})
    assert entry.options["door_keep"] is False
    assert entry.options[c.CONF_PHONE_AMI_PORT] == 5040
    assert entry.options[c.CONF_PHONE_WS_PORT] == 8091
    assert not {"advanced", "tg_logout"} & entry.options.keys()
