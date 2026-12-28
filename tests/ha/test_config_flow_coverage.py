"""Comprehensive coverage tests for ChatAssistant ConfigFlow and OptionsFlow (#122)."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.chatassistant import brainstorm_bridge, config_flow, const as c
from custom_components.chatassistant.messenger.base import MessengerError
from custom_components.chatassistant.messenger.discord import DiscordApiError
from custom_components.chatassistant.messenger.matrix import MatrixApiError
from custom_components.chatassistant.weekly_review import (
    CONF_WEEKLY_REVIEW_AGENT,
    CONF_WEEKLY_REVIEW_DAY,
    CONF_WEEKLY_REVIEW_ENABLED,
    CONF_WEEKLY_REVIEW_TIME,
    DEFAULT_REVIEW_DAY,
    DEFAULT_REVIEW_TIME,
)
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError


def _add_entry(hass: HomeAssistant, **options: Any) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=c.DOMAIN, data={}, options=dict(options), unique_id=c.DOMAIN
    )
    entry.add_to_hass(hass)
    return entry


async def _open_step(hass: HomeAssistant, entry_id: str, step_id: str) -> Any:
    init_res = await hass.config_entries.options.async_init(entry_id)
    assert init_res["type"] is FlowResultType.MENU
    if step_id not in init_res["menu_options"]:
        parent = next(
            key for key, steps in config_flow._MENUS.items() if step_id in steps
        )
        init_res = await hass.config_entries.options.async_configure(
            init_res["flow_id"], {"next_step_id": parent}
        )
    return await hass.config_entries.options.async_configure(
        init_res["flow_id"], {"next_step_id": step_id}
    )


def _err(name: str) -> Exception:
    return type(name, (Exception,), {})(name)


def test_error_mapping_helpers() -> None:
    """Verify Telegram and Signal error mappers cover every form error key."""
    assert config_flow._telegram_error(_err("PhoneCodeInvalidError")) == "telegram_invalid_code"
    assert config_flow._telegram_error(_err("PhoneCodeEmptyError")) == "telegram_invalid_code"
    assert config_flow._telegram_error(_err("PhoneCodeExpiredError")) == "telegram_code_expired"
    assert config_flow._telegram_error(_err("PasswordHashInvalidError")) == "telegram_wrong_password"
    assert config_flow._telegram_error(_err("PhoneNumberInvalidError")) == "telegram_invalid_phone"
    assert config_flow._telegram_error(_err("ApiIdInvalidError")) == "telegram_invalid_api"
    assert config_flow._telegram_error(_err("FloodWaitError")) == "telegram_flood"
    assert config_flow._telegram_error(RuntimeError("x")) == "telegram_cannot_connect"

    assert config_flow._signal_error(Exception("captcha needed")) == "signal_captcha"
    assert config_flow._signal_error(Exception("HTTP 429 limit")) == "signal_rate_limit"
    assert config_flow._signal_error(Exception("invalid code")) == "signal_invalid_code"
    assert config_flow._signal_error(Exception("pin required")) == "signal_pin_required"
    assert config_flow._signal_error(Exception("network down")) == "signal_failed"


async def test_config_flow_user_import_abort_and_card_paths(hass: HomeAssistant) -> None:
    """Test user, card/card_view error + abort paths, import, and single-instance abort."""
    with patch("custom_components.chatassistant.async_setup_entry", AsyncMock(return_value=True)):
        with (
            patch(
                "custom_components.chatassistant.config_flow.async_list_dashboards",
                AsyncMock(return_value={"lovelace": "Home"}),
            ),
            patch(
                "custom_components.chatassistant.config_flow.async_list_views",
                AsyncMock(
                    side_effect=[
                        HomeAssistantError("gone"),
                        {"0": "Main"},
                        {"0": "Main"},
                        {"0": "Main"},
                    ]
                ),
            ),
            patch(
                "custom_components.chatassistant.config_flow.async_add_card",
                AsyncMock(side_effect=[HomeAssistantError("card_exists"), HomeAssistantError("x"), None]),
            ),
        ):
            res = await hass.config_entries.flow.async_init(c.DOMAIN, context={"source": "user"})
            card = await hass.config_entries.flow.async_configure(res["flow_id"], {})
            aborted = await hass.config_entries.flow.async_configure(
                card["flow_id"], {"place": "dash:lovelace"}
            )
            assert aborted["type"] is FlowResultType.ABORT
            assert aborted["reason"] == "dashboard_gone"

            res2 = await hass.config_entries.flow.async_init(c.DOMAIN, context={"source": "user"})
            card2 = await hass.config_entries.flow.async_configure(res2["flow_id"], {})
            view = await hass.config_entries.flow.async_configure(
                card2["flow_id"], {"place": "dash:lovelace"}
            )
            err1 = await hass.config_entries.flow.async_configure(view["flow_id"], {"view": "0"})
            assert err1["errors"] == {"base": "card_exists"}
            err2 = await hass.config_entries.flow.async_configure(err1["flow_id"], {"view": "0"})
            assert err2["errors"] == {"base": "dashboard_gone"}
            done = await hass.config_entries.flow.async_configure(err2["flow_id"], {"view": "0"})
            assert done["type"] is FlowResultType.CREATE_ENTRY
            assert done["result"].data == {}

        dup = await hass.config_entries.flow.async_init(c.DOMAIN, context={"source": "user"})
        assert dup["type"] is FlowResultType.ABORT and dup["reason"] == "single_instance_allowed"
        imp = await hass.config_entries.flow.async_init(
            c.DOMAIN, context={"source": "import"}, data={}
        )
        assert imp["type"] is FlowResultType.ABORT and imp["reason"] == "single_instance_allowed"


async def test_options_card_and_xplora_flows(hass: HomeAssistant) -> None:
    """Test card panel/unchanged options and Xplora watch permission granting/clearing."""
    entry = _add_entry(hass)
    with patch(
        "custom_components.chatassistant.config_flow.async_list_dashboards",
        AsyncMock(return_value={}),
    ):
        for place, expected_type, expected_val in (
            ("panel", FlowResultType.CREATE_ENTRY, True),
            ("panel_off", FlowResultType.CREATE_ENTRY, False),
            ("none", FlowResultType.ABORT, "card_unchanged"),
        ):
            step = await _open_step(hass, entry.entry_id, "card")
            res = await hass.config_entries.options.async_configure(step["flow_id"], {"place": place})
            assert res["type"] is expected_type
            if expected_type is FlowResultType.CREATE_ENTRY:
                assert entry.options[c.CONF_SIDEBAR_PANEL] is expected_val
            else:
                assert res["reason"] == expected_val

    with patch("custom_components.chatassistant.config_flow.async_xplora_message_entries", return_value=[]):
        abort_x = await _open_step(hass, entry.entry_id, "xplora_access")
        assert abort_x["type"] is FlowResultType.ABORT and abort_x["reason"] == "xplora_no_watches"

    watch = SimpleNamespace(id="watch1")
    user = SimpleNamespace(id="u_kid", name="Kid", is_active=True, system_generated=False, is_admin=False)
    with (
        patch("custom_components.chatassistant.config_flow.async_xplora_message_entries", return_value=[watch]),
        patch("custom_components.chatassistant.config_flow.async_xplora_thread_name", return_value="Uhr 1"),
        patch.object(hass.auth, "async_get_users", AsyncMock(return_value=[user])),
    ):
        for selected in (["u_kid"], []):
            xs = await _open_step(hass, entry.entry_id, "xplora_access")
            us = await hass.config_entries.options.async_configure(xs["flow_id"], {"watch": "watch1"})
            res = await hass.config_entries.options.async_configure(us["flow_id"], {"users": selected})
            assert res["type"] is FlowResultType.CREATE_ENTRY
            assert entry.options[c.CONF_XPLORA_ACCESS] == ({"watch1": selected} if selected else {})


async def test_options_cameras_and_doorbell_flows(hass: HomeAssistant) -> None:
    """Test camera add/validation/edit/delete and doorbell add/validation/edit/delete."""
    entry = _add_entry(hass)
    hass.states.async_set("camera.front", "idle", {"friendly_name": "Front"})
    hass.states.async_set("binary_sensor.door", "off")

    cam_menu = await _open_step(hass, entry.entry_id, "cameras")
    assert cam_menu["menu_options"] == ["camera_add", "house"]
    cam_form = await hass.config_entries.options.async_configure(
        cam_menu["flow_id"], {"next_step_id": "camera_add"}
    )
    bad = await hass.config_entries.options.async_configure(
        cam_form["flow_id"], {"camera_entity": "camera.front", "name": "X", "stream": "bad stream!"}
    )
    assert bad["errors"] == {"stream": "camera_stream_name"}
    ok = await hass.config_entries.options.async_configure(
        bad["flow_id"], {"camera_entity": "camera.front", "name": "Front", "stream": "front_hd"}
    )
    assert ok["type"] is FlowResultType.CREATE_ENTRY
    cam_id = entry.options[c.CONF_CAMERAS][0]["id"]

    cam_menu2 = await _open_step(hass, entry.entry_id, "cameras")
    assert "camera_choose" in cam_menu2["menu_options"]
    choose = await hass.config_entries.options.async_configure(
        cam_menu2["flow_id"], {"next_step_id": "camera_choose"}
    )
    edit = await hass.config_entries.options.async_configure(choose["flow_id"], {"camera_id": cam_id})
    deleted = await hass.config_entries.options.async_configure(
        edit["flow_id"], {"camera_entity": "camera.front", "delete": True}
    )
    assert deleted["type"] is FlowResultType.CREATE_ENTRY and entry.options[c.CONF_CAMERAS] == []

    db_base = {
        "enabled": True,
        "adapter": "generic",
        "trigger_entity": "binary_sensor.door",
        "trigger_kind": "binary_sensor",
        "camera_entity": "camera.front",
        "timeout_s": 30,
    }
    with patch("custom_components.chatassistant.config_flow.discovery_candidates", return_value=[]):
        db = await _open_step(hass, entry.entry_id, "doorbell")
        pick = await hass.config_entries.options.async_configure(db["flow_id"], {"profile_action": "add"})
        form = await hass.config_entries.options.async_configure(
            pick["flow_id"], {c.CONF_DOORBELL_CAMERA_ENTITY: "camera.front"}
        )
        saved_db = await hass.config_entries.options.async_configure(
            form["flow_id"], {**db_base, "name": "Haustuer", "timeout_s": 45}
        )
        assert saved_db["type"] is FlowResultType.CREATE_ENTRY
        pid = entry.options[c.CONF_DOORBELL_PROFILES][0]["id"]

    db2 = await _open_step(hass, entry.entry_id, "doorbell")
    edit_db = await hass.config_entries.options.async_configure(db2["flow_id"], {"profile_action": pid})
    del_db = await hass.config_entries.options.async_configure(
        edit_db["flow_id"], {**db_base, "enabled": False, "name": "Haustuer", "timeout_s": 45, "delete": True}
    )
    assert del_db["type"] is FlowResultType.CREATE_ENTRY and entry.options[c.CONF_DOORBELL_PROFILES] == []


async def test_options_phone_ai_review_and_media_steps(hass: HomeAssistant) -> None:
    """Test phone validation, announce, read_aloud, push, transcription, ai, weekly_review, stats, privacy."""
    entry = _add_entry(hass)
    mgr = MagicMock()
    mgr.phone.phonebook.enabled = True
    mgr.phone.phonebook.status.return_value = {"error": "", "count": 12}
    mgr.call_log.async_clear = AsyncMock()
    mgr.babyphones.clear_statistics = AsyncMock()
    for m in ("snapshots", "transcripts", "archive", "direct_chats"):
        setattr(mgr, f"async_clear_{m}", AsyncMock())
    hub = MagicMock()
    hub.stats.async_clear = AsyncMock()
    hass.data[c.DOMAIN] = {"session_manager": mgr, "messenger_hub": hub}

    base_phone = {
        c.CONF_PHONE_ENABLED: True,
        c.CONF_PHONE_HOST: "127.0.0.1",
        c.CONF_PHONE_SECRET: "0123456789abcdef",
        "advanced": {c.CONF_PHONE_AMI_PORT: 5038, c.CONF_PHONE_WS_PORT: 8089},
        c.CONF_PHONEBOOK_ENTRY: config_flow.PHONEBOOK_OFF,
    }
    pf = await _open_step(hass, entry.entry_id, "phone")
    e_sec = await hass.config_entries.options.async_configure(
        pf["flow_id"], {**base_phone, c.CONF_PHONE_SECRET: "short"}
    )
    assert e_sec["errors"] == {c.CONF_PHONE_SECRET: "phone_secret_short"}
    hass.config_entries.options.async_abort(e_sec["flow_id"])

    with (
        patch("custom_components.chatassistant.config_flow.async_test_app", AsyncMock(side_effect=["unreachable", None, None])),
        patch("custom_components.chatassistant.config_flow.async_test_login", AsyncMock(return_value="book_auth")),
        patch("custom_components.chatassistant.config_flow.async_test_carddav", AsyncMock(return_value="carddav_auth")),
    ):
        pf2 = await _open_step(hass, entry.entry_id, "phone")
        e_app = await hass.config_entries.options.async_configure(pf2["flow_id"], base_phone)
        assert e_app["errors"] == {"base": "phone_unreachable"}
        e_man = await hass.config_entries.options.async_configure(
            e_app["flow_id"], {**base_phone, c.CONF_PHONEBOOK_ENTRY: config_flow.PHONEBOOK_MANUAL}
        )
        assert e_man["errors"] == {c.CONF_PHONEBOOK_HOST: "phonebook_host_missing"}
        e_book = await hass.config_entries.options.async_configure(
            e_man["flow_id"], {**base_phone, c.CONF_PHONEBOOK_ENTRY: config_flow.PHONEBOOK_MANUAL, c.CONF_PHONEBOOK_HOST: "fritz.box"}
        )
        assert e_book["errors"] == {"base": "book_auth"}
        e_cd = await hass.config_entries.options.async_configure(
            e_book["flow_id"], {**base_phone, c.CONF_PHONE_ENABLED: False, c.CONF_CARDDAV_URL: "https://cd.example"}
        )
        assert e_cd["errors"] == {"base": "carddav_auth"}
        p_ok = await hass.config_entries.options.async_configure(
            e_cd["flow_id"], {**base_phone, c.CONF_PHONE_ENABLED: False}
        )
        assert p_ok["type"] is FlowResultType.CREATE_ENTRY

    for step_id, payload in (
        ("announce", {c.CONF_SHOW_USER_NAME: False, c.CONF_ANNOUNCE_ECHOS: [], c.CONF_ANNOUNCE_TEXT: "", "advanced": {c.CONF_ANNOUNCE_CONFERENCE_TEXT: ""}, c.CONF_ANNOUNCE_QUIET_FROM: "22:00:00", c.CONF_ANNOUNCE_QUIET_TO: "07:00:00"}),
        ("read_aloud", {c.CONF_READ_TARGETS: [], c.CONF_READ_LONG: 250, c.CONF_READ_SENDER: True, c.CONF_READ_SKIP_MUTED: True}),
        ("push", {c.CONF_PUSH_TARGETS: ["mobile_app_phone"], c.CONF_PUSH_OWN_USER_ONLY: True, c.CONF_PUSH_EVENTS: [c.PUSH_EVENT_INCOMING], c.CONF_PUSH_REPLIES: "Ok\nJa"}),
        ("transcription", {c.CONF_CALL_TRANSCRIPTION: c.CALL_TRANSCRIPTION_HA, c.CONF_STT_LANGUAGE: "de", c.CONF_VOICE_AUTO_TRANSCRIBE: True, c.CONF_SAVE_TRANSCRIPTS: False}),
    ):
        form = await _open_step(hass, entry.entry_id, step_id)
        done = await hass.config_entries.options.async_configure(form["flow_id"], payload)
        assert done["type"] is FlowResultType.CREATE_ENTRY

    with (
        patch("custom_components.chatassistant.config_flow._transcript_agent_choices", return_value={"conversation.a": "Agent A"}),
        patch.object(brainstorm_bridge, "available", side_effect=[True, False, True, True, True]),
        patch.object(brainstorm_bridge, "privacy_enabled", return_value=False),
    ):
        ai_form = await _open_step(hass, entry.entry_id, "ai")
        ai_err = await hass.config_entries.options.async_configure(
            ai_form["flow_id"], {c.CONF_AI_SUMMARY_ENABLED: True, brainstorm_bridge.CONF_BRAINSTORM_AUTO: True, c.CONF_AI_PROMPT: "P"}
        )
        assert ai_err["errors"] == {c.CONF_CONVERSATION_AGENT: "ai_analysis_agent_required", "base": "brainstorm_required"}
        hass.config_entries.options.async_abort(ai_err["flow_id"])
        ai_form2 = await _open_step(hass, entry.entry_id, "ai")
        ai_priv = await hass.config_entries.options.async_configure(
            ai_form2["flow_id"], {c.CONF_CONVERSATION_AGENT: "conversation.a", c.CONF_AI_SUMMARY_ENABLED: True, brainstorm_bridge.CONF_BRAINSTORM_AUTO: True, c.CONF_AI_PROMPT: "P"}
        )
        assert ai_priv["errors"] == {brainstorm_bridge.CONF_BRAINSTORM_AUTO: "brainstorm_privacy_required"}
        ai_ok = await hass.config_entries.options.async_configure(
            ai_priv["flow_id"], {c.CONF_CONVERSATION_AGENT: "conversation.a", c.CONF_AI_SUMMARY_ENABLED: True, brainstorm_bridge.CONF_BRAINSTORM_AUTO: False, c.CONF_AI_PROMPT: ""}
        )
        assert ai_ok["type"] is FlowResultType.CREATE_ENTRY

        wr_form = await _open_step(hass, entry.entry_id, "weekly_review")
        wr_err = await hass.config_entries.options.async_configure(
            wr_form["flow_id"], {CONF_WEEKLY_REVIEW_ENABLED: True, CONF_WEEKLY_REVIEW_DAY: DEFAULT_REVIEW_DAY, CONF_WEEKLY_REVIEW_TIME: DEFAULT_REVIEW_TIME}
        )
        assert wr_err["errors"] == {CONF_WEEKLY_REVIEW_AGENT: "weekly_review_agent_required"}
        wr_ok = await hass.config_entries.options.async_configure(
            wr_err["flow_id"], {CONF_WEEKLY_REVIEW_ENABLED: True, CONF_WEEKLY_REVIEW_DAY: DEFAULT_REVIEW_DAY, CONF_WEEKLY_REVIEW_TIME: DEFAULT_REVIEW_TIME, CONF_WEEKLY_REVIEW_AGENT: "conversation.a"}
        )
        assert wr_ok["type"] is FlowResultType.CREATE_ENTRY

    st_form = await _open_step(hass, entry.entry_id, "statistics")
    st_ok = await hass.config_entries.options.async_configure(
        st_form["flow_id"], {c.CONF_CALL_LOG_ENABLED: True, c.CONF_CALL_LOG_DAYS: 14, c.CONF_CALL_LOG_VISIBILITY: "all", c.CONF_MESSAGE_STATS_ENABLED: True, c.CONF_STATS_SENSORS: True, c.CONF_CALL_LOG_CLEAR: True}
    )
    assert st_ok["type"] is FlowResultType.CREATE_ENTRY
    mgr.call_log.async_clear.assert_awaited_once()
    mgr.babyphones.clear_statistics.assert_awaited_once()
    hub.stats.async_clear.assert_awaited_once()

    pr_form = await _open_step(hass, entry.entry_id, "privacy")
    pr_ok = await hass.config_entries.options.async_configure(
        pr_form["flow_id"],
        {c.CONF_ICE_PRIVACY_MODE: c.ICE_PRIVACY_NO_GOOGLE, c.CONF_AWAY_BEHAVIOR: c.AWAY_BEHAVIOR_RING, c.CONF_AUTO_SNAPSHOT_ON_CALL: False, c.CONF_SNAPSHOT_RETENTION_DAYS: 7, c.CONF_TRANSCRIPT_RETENTION_DAYS: 7, c.CONF_SUMMARY_SENSOR_PRIVACY: False, c.CONF_ANONYMIZE_NOTIFICATIONS: False, c.CONF_MESSENGER_READ_RECEIPTS: False, c.CONF_MESSENGER_SEND_TYPING: False, c.CONF_ARCHIVE_ENABLED: False, c.CONF_ARCHIVE_RETENTION_DAYS: 30, c.CONF_DIRECT_CHAT_HISTORY: True, c.CONF_DIRECT_CHAT_E2EE_DEFAULT: False, "clear_snapshots_now": True, "clear_transcripts_now": True, "clear_archive_now": True, "clear_direct_chats_now": True},
    )
    assert pr_ok["type"] is FlowResultType.CREATE_ENTRY
    mgr.async_clear_snapshots.assert_awaited_once()
    mgr.async_clear_direct_chats.assert_awaited_once()


async def test_options_messengers_and_remote(hass: HomeAssistant) -> None:
    """Test telegram, whatsapp, matrix, discord, signal sub-steps and remote URL detection."""
    entry = _add_entry(hass)

    tg_login = MagicMock()
    tg_login.async_send_code = AsyncMock(side_effect=[_err("FloodWaitError"), None])
    tg_login.async_sign_in_code = AsyncMock(side_effect=[_err("PhoneCodeInvalidError"), False])
    tg_login.async_sign_in_password = AsyncMock(side_effect=[_err("PasswordHashInvalidError"), None])
    tg_login.session_string.return_value = "tg_sess"
    tg_login.async_close = AsyncMock()
    with (
        patch("custom_components.chatassistant.config_flow.TelegramLogin", return_value=tg_login),
        patch("custom_components.chatassistant.config_flow.async_save_session", AsyncMock()) as tg_save,
        patch("custom_components.chatassistant.config_flow.async_remove_session", AsyncMock()) as tg_rm,
    ):
        tg = await _open_step(hass, entry.entry_id, "telegram")
        e1 = await hass.config_entries.options.async_configure(tg["flow_id"], {c.CONF_MSG_TELEGRAM_ENABLED: True, c.CONF_TG_API_ID: "abc", c.CONF_TG_API_HASH: "h", c.CONF_TG_PHONE: "+491"})
        assert e1["errors"] == {"base": "telegram_invalid_api"}
        e2 = await hass.config_entries.options.async_configure(e1["flow_id"], {c.CONF_MSG_TELEGRAM_ENABLED: True, c.CONF_TG_API_ID: "12", c.CONF_TG_API_HASH: "h", c.CONF_TG_PHONE: "015"})
        assert e2["errors"] == {c.CONF_TG_PHONE: "telegram_invalid_phone"}
        e3 = await hass.config_entries.options.async_configure(e2["flow_id"], {c.CONF_MSG_TELEGRAM_ENABLED: True, c.CONF_TG_API_ID: "12", c.CONF_TG_API_HASH: "h", c.CONF_TG_PHONE: "+491"})
        assert e3["errors"] == {"base": "telegram_flood"}
        code = await hass.config_entries.options.async_configure(e3["flow_id"], {c.CONF_MSG_TELEGRAM_ENABLED: True, c.CONF_TG_API_ID: "12", c.CONF_TG_API_HASH: "h", c.CONF_TG_PHONE: "+491"})
        c_err = await hass.config_entries.options.async_configure(code["flow_id"], {"code": "000"})
        assert c_err["errors"] == {"base": "telegram_invalid_code"}
        pw = await hass.config_entries.options.async_configure(c_err["flow_id"], {"code": "12345"})
        p_err = await hass.config_entries.options.async_configure(pw["flow_id"], {"password": "bad"})
        assert p_err["errors"] == {"base": "telegram_wrong_password"}
        done = await hass.config_entries.options.async_configure(p_err["flow_id"], {"password": "ok"})
        assert done["type"] is FlowResultType.CREATE_ENTRY
        tg_save.assert_awaited_once_with(hass, "tg_sess")
        tg_out = await _open_step(hass, entry.entry_id, "telegram")
        assert (await hass.config_entries.options.async_configure(tg_out["flow_id"], {c.CONF_MSG_TELEGRAM_ENABLED: True, "advanced": {"tg_logout": True}}))["type"] is FlowResultType.CREATE_ENTRY
        tg_rm.assert_awaited_once()

    waha_cli = MagicMock()
    waha_cli.request = AsyncMock(side_effect=[MessengerError("down"), None])
    with (
        patch("custom_components.chatassistant.config_flow.WahaClient", return_value=waha_cli),
        patch("custom_components.chatassistant.config_flow.async_test_connection", AsyncMock(side_effect=[MessengerError("bad API key"), MessengerError("down"), None])),
    ):
        wa = await _open_step(hass, entry.entry_id, "whatsapp")
        w1 = await hass.config_entries.options.async_configure(wa["flow_id"], {c.CONF_MSG_WHATSAPP_ENABLED: True, c.CONF_WAHA_URL: "ftp://bad"})
        assert w1["errors"] == {c.CONF_WAHA_URL: "waha_invalid_url"}
        w2 = await hass.config_entries.options.async_configure(w1["flow_id"], {c.CONF_MSG_WHATSAPP_ENABLED: True, c.CONF_WAHA_URL: "http://waha:3000"})
        assert w2["errors"] == {"base": "waha_invalid_key"}
        w3 = await hass.config_entries.options.async_configure(w2["flow_id"], {c.CONF_MSG_WHATSAPP_ENABLED: True, c.CONF_WAHA_URL: "http://waha:3000"})
        assert w3["errors"] == {"base": "waha_cannot_connect"}
        w_out_err = await hass.config_entries.options.async_configure(w3["flow_id"], {c.CONF_MSG_WHATSAPP_ENABLED: True, c.CONF_WAHA_URL: "http://waha:3000", "wa_logout": True})
        assert w_out_err["errors"] == {"base": "waha_cannot_connect"}
        assert (await hass.config_entries.options.async_configure(w_out_err["flow_id"], {c.CONF_MSG_WHATSAPP_ENABLED: True, c.CONF_WAHA_URL: "http://waha:3000"}))["type"] is FlowResultType.CREATE_ENTRY
        wa2 = await _open_step(hass, entry.entry_id, "whatsapp")
        assert (await hass.config_entries.options.async_configure(wa2["flow_id"], {c.CONF_MSG_WHATSAPP_ENABLED: True, c.CONF_WAHA_URL: "http://waha:3000", "wa_logout": True}))["type"] is FlowResultType.CREATE_ENTRY

    with (
        # This flow uses an unloaded mock entry without an update listener.
        patch.object(hass.config_entries, "async_schedule_reload") as schedule_reload,
        patch("custom_components.chatassistant.config_flow.async_load_matrix_session", AsyncMock(return_value={"access_token": "old"})),
        patch("custom_components.chatassistant.config_flow.async_remove_matrix_session", AsyncMock()) as mx_rm,
        patch("custom_components.chatassistant.config_flow.async_save_matrix_session", AsyncMock()) as mx_save,
        patch("custom_components.chatassistant.config_flow.async_matrix_login", AsyncMock(side_effect=[MatrixApiError(401, "M_FORBIDDEN", "x"), MessengerError("net"), {"access_token": "new", "user_id": "@a:x"}])),
    ):
        mx = await _open_step(hass, entry.entry_id, "matrix")
        m1 = await hass.config_entries.options.async_configure(mx["flow_id"], {c.CONF_MSG_MATRIX_ENABLED: True, c.CONF_MATRIX_HOMESERVER: "", c.CONF_MATRIX_USER: "alice", "matrix_password": "pw"})
        assert m1["errors"] == {c.CONF_MATRIX_HOMESERVER: "matrix_no_server"}
        m2 = await hass.config_entries.options.async_configure(m1["flow_id"], {c.CONF_MSG_MATRIX_ENABLED: True, c.CONF_MATRIX_HOMESERVER: "https://m.org", c.CONF_MATRIX_USER: "@a:m.org", "matrix_password": "pw"})
        assert m2["errors"] == {"base": "matrix_invalid_login"}
        m3 = await hass.config_entries.options.async_configure(m2["flow_id"], {c.CONF_MSG_MATRIX_ENABLED: True, c.CONF_MATRIX_HOMESERVER: "https://m.org", c.CONF_MATRIX_USER: "@a:m.org", "matrix_password": "pw"})
        assert m3["errors"] == {"base": "matrix_cannot_connect"}
        assert (await hass.config_entries.options.async_configure(m3["flow_id"], {c.CONF_MSG_MATRIX_ENABLED: True, c.CONF_MATRIX_HOMESERVER: "https://m.org", c.CONF_MATRIX_USER: "@a:m.org", "matrix_password": "pw"}))["type"] is FlowResultType.CREATE_ENTRY
        mx_rm.assert_awaited_once()
        mx_save.assert_awaited_once()
        schedule_reload.assert_called_once_with(entry.entry_id)

    with patch("custom_components.chatassistant.config_flow.async_load_discord_session", AsyncMock(return_value=None)):
        dc0 = await _open_step(hass, entry.entry_id, "discord")
        d_miss = await hass.config_entries.options.async_configure(dc0["flow_id"], {c.CONF_MSG_DISCORD_ENABLED: True, "discord_token": ""})
        assert d_miss["errors"] == {"base": "discord_missing_token"}
        hass.config_entries.options.async_abort(d_miss["flow_id"])

    with (
        patch("custom_components.chatassistant.config_flow.async_load_discord_session", AsyncMock(return_value={"bot_name": "B"})),
        patch("custom_components.chatassistant.config_flow.async_remove_discord_session", AsyncMock()) as dc_rm,
        patch("custom_components.chatassistant.config_flow.async_save_discord_session", AsyncMock()),
        patch("custom_components.chatassistant.config_flow.async_discord_check", AsyncMock(side_effect=DiscordApiError(403, 0, "no"))),
    ):
        dc = await _open_step(hass, entry.entry_id, "discord")
        d_err = await hass.config_entries.options.async_configure(dc["flow_id"], {c.CONF_MSG_DISCORD_ENABLED: True, "discord_token": "bad"})
        assert d_err["errors"] == {"base": "discord_invalid_token"}
        assert (await hass.config_entries.options.async_configure(d_err["flow_id"], {c.CONF_MSG_DISCORD_ENABLED: False, "discord_forget": True}))["type"] is FlowResultType.CREATE_ENTRY
        dc_rm.assert_awaited_once()

    sig_cli = MagicMock()
    sig_cli.register = AsyncMock(return_value=None)
    sig_cli.verify = AsyncMock(return_value=None)
    sig_cli.set_profile_name = AsyncMock(side_effect=MessengerError("warn"))
    with (
        patch("custom_components.chatassistant.config_flow.SignalClient", return_value=sig_cli),
        patch("custom_components.chatassistant.config_flow.async_test_signal", AsyncMock(side_effect=[MessengerError("wrong_mode"), ["+4917012345678"], ["+4917012345678"], ["+4917012345678"]])),
    ):
        sg = await _open_step(hass, entry.entry_id, "signal")
        s1 = await hass.config_entries.options.async_configure(sg["flow_id"], {c.CONF_MSG_SIGNAL_ENABLED: True, c.CONF_SIGNAL_URL: "ftp://bad", "signal_action": "keep"})
        assert s1["errors"] == {c.CONF_SIGNAL_URL: "waha_invalid_url"}
        s_badnum = await hass.config_entries.options.async_configure(s1["flow_id"], {c.CONF_MSG_SIGNAL_ENABLED: True, c.CONF_SIGNAL_URL: "http://sig:8080", c.CONF_SIGNAL_NUMBER: "123", "signal_action": "keep"})
        assert s_badnum["errors"] == {c.CONF_SIGNAL_NUMBER: "telegram_invalid_phone"}
        s2 = await hass.config_entries.options.async_configure(s_badnum["flow_id"], {c.CONF_MSG_SIGNAL_ENABLED: True, c.CONF_SIGNAL_URL: "http://sig:8080", c.CONF_SIGNAL_NUMBER: "", "signal_action": "register"})
        assert s2["errors"] == {c.CONF_SIGNAL_NUMBER: "signal_number_required"}
        s3 = await hass.config_entries.options.async_configure(s2["flow_id"], {c.CONF_MSG_SIGNAL_ENABLED: True, c.CONF_SIGNAL_URL: "http://sig:8080", c.CONF_SIGNAL_NUMBER: "+4917012345678", "signal_action": "keep"})
        assert s3["errors"] == {"base": "signal_wrong_mode"}
        s_unreg = await hass.config_entries.options.async_configure(s3["flow_id"], {c.CONF_MSG_SIGNAL_ENABLED: True, c.CONF_SIGNAL_URL: "http://sig:8080", c.CONF_SIGNAL_NUMBER: "+4917099999999", "signal_action": "keep"})
        assert s_unreg["errors"] == {c.CONF_SIGNAL_NUMBER: "signal_not_registered"}
        assert (await hass.config_entries.options.async_configure(s_unreg["flow_id"], {c.CONF_MSG_SIGNAL_ENABLED: True, c.CONF_SIGNAL_URL: "http://sig:8080", c.CONF_SIGNAL_NUMBER: "+4917012345678", "signal_action": "link"}))["type"] is FlowResultType.CREATE_ENTRY

        sg2 = await _open_step(hass, entry.entry_id, "signal")
        cap = await hass.config_entries.options.async_configure(sg2["flow_id"], {c.CONF_MSG_SIGNAL_ENABLED: True, c.CONF_SIGNAL_URL: "http://sig:8080", c.CONF_SIGNAL_NUMBER: "+4917012345678", "signal_action": "register"})
        c_bad = await hass.config_entries.options.async_configure(cap["flow_id"], {"captcha": "http://bad"})
        assert c_bad["errors"] == {"captcha": "signal_captcha"}
        ver = await hass.config_entries.options.async_configure(c_bad["flow_id"], {"captcha": "signalcaptcha://tok"})
        v_bad = await hass.config_entries.options.async_configure(ver["flow_id"], {"code": "abc", "profile_name": "HA", "pin": ""})
        assert v_bad["errors"] == {"code": "signal_invalid_code"}
        v_pin = await hass.config_entries.options.async_configure(v_bad["flow_id"], {"code": "123456", "profile_name": "HA", "pin": "12"})
        assert v_pin["errors"] == {"pin": "signal_pin_length"}
        v_name = await hass.config_entries.options.async_configure(v_pin["flow_id"], {"code": "123-456", "profile_name": "HA", "pin": ""})
        assert v_name["errors"] == {"profile_name": "signal_profile_failed"}
        assert (await hass.config_entries.options.async_configure(v_name["flow_id"], {"profile_name": "", "pin": ""}))["type"] is FlowResultType.CREATE_ENTRY

    for ext_url, expected in (
        ("https://my.trycloudflare.com", c.REMOTE_PROVIDER_CLOUDFLARE),
        ("https://ha.tail.ts.net", c.REMOTE_PROVIDER_TAILSCALE),
        ("https://custom.example.com", c.REMOTE_PROVIDER_CUSTOM),
    ):
        hass.config_entries.async_update_entry(entry, options={})
        hass.config.external_url = ext_url
        rem = await _open_step(hass, entry.entry_id, "remote")
        provider_key = next(
            k for k in rem["data_schema"].schema if k == c.CONF_REMOTE_PROVIDER
        )
        assert provider_key.default() == expected
        done_rem = await hass.config_entries.options.async_configure(
            rem["flow_id"],
            {c.CONF_REMOTE_ENABLED: False, c.CONF_REMOTE_PROVIDER: expected, c.CONF_REMOTE_NAME: "Home", c.CONF_REMOTE_URL: ext_url, c.CONF_SHARED_SECRET: "", "own_addresses": {}, "room": {}, "cloudflare": {}, "turn": {}, "notify_bridges": {}},
        )
        assert done_rem["type"] is FlowResultType.CREATE_ENTRY


@pytest.mark.parametrize("module", ["discord", "matrix"])
@pytest.mark.parametrize("enabled", [True, False])
@pytest.mark.parametrize("back", [True, False])
async def test_messenger_token_reload_once(
    hass: HomeAssistant, module: str, enabled: bool, back: bool
) -> None:
    options: dict[str, Any] = {f"messenger_{module}_enabled": enabled}
    if module == "matrix":
        options[c.CONF_MATRIX_HOMESERVER] = "example.org"
        options[c.CONF_MATRIX_USER] = "@test:example.org"
    entry = _add_entry(hass, **options)
    entry.add_update_listener(config_flow_listener)
    if module == "matrix":
        await config_flow.async_save_matrix_session(
            hass, {"homeserver": "https://example.org", "access_token": "old"}
        )
        load = config_flow.async_load_matrix_session
    else:
        await config_flow.async_save_discord_session(hass, {"token": "old"})
        load = config_flow.async_load_discord_session
    form = await _open_step(hass, entry.entry_id, module)
    authenticate = "async_matrix_login" if module == "matrix" else "async_discord_check"
    session = (
        {
            "access_token": "new",
            "user_id": "@test:example.org",
            "homeserver": "https://example.org",
            "owns_session": False,
        }
        if module == "matrix"
        else {"token": "new", "bot_id": "900000000000000001"}
    )
    with (
        patch.object(config_flow, authenticate, return_value=session),
        patch.object(hass.config_entries, "async_reload", return_value=True) as reload,
    ):
        result = await hass.config_entries.options.async_configure(
            form["flow_id"],
            {
                **options,
                f"messenger_{module}_enabled": True,
                f"{module}_token": "new",
                "back": back,
            },
        )
        await hass.async_block_till_done()
        reload.assert_awaited_once_with(entry.entry_id)
        assert await load(hass) == session
        assert f"{module}_token" not in entry.options
        if back:
            hass.config_entries.options.async_abort(result["flow_id"])


async def config_flow_listener(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


@pytest.mark.parametrize("key", [c.CONF_MATRIX_HOMESERVER, c.CONF_MATRIX_USER])
async def test_matrix_requires_new_login(hass: HomeAssistant, key: str) -> None:
    options = {
        c.CONF_MSG_MATRIX_ENABLED: True,
        c.CONF_MATRIX_HOMESERVER: "example.org",
        c.CONF_MATRIX_USER: "@test:example.org",
    }
    entry = _add_entry(hass, **options)
    session = {"homeserver": "https://api.example.org", "access_token": "legacy"}
    await config_flow.async_save_matrix_session(hass, session)
    form = await _open_step(hass, entry.entry_id, "matrix")
    for enabled in (False, True):
        result = await hass.config_entries.options.async_configure(
            form["flow_id"],
            {**options, key: "changed", c.CONF_MSG_MATRIX_ENABLED: enabled},
        )
        assert result["errors"] == {"base": "matrix_identity_changed"}
    assert entry.options == options
    await hass.config_entries.options.async_configure(
        form["flow_id"], {**options, c.CONF_MSG_MATRIX_ENABLED: False}
    )
    assert entry.options == {**options, c.CONF_MSG_MATRIX_ENABLED: False}
    assert await config_flow.async_load_matrix_session(hass) == session


@pytest.mark.parametrize("reauth", [True, False])
async def test_matrix_discovery_error_in_forms(
    hass: HomeAssistant, reauth: bool
) -> None:
    entry = _add_entry(hass)
    if reauth:
        api = hass.config_entries.flow
        form = await api.async_init(
            c.DOMAIN,
            context={
                "source": "reauth",
                "entry_id": entry.entry_id,
                "module": "matrix",
            },
            data={},
        )
    else:
        api = hass.config_entries.options
        form = await _open_step(hass, entry.entry_id, "matrix")
    data: dict[str, Any] = {
        c.CONF_MATRIX_HOMESERVER: "example.org",
        "matrix_token": "fixture",
    }
    if not reauth:
        data[c.CONF_MSG_MATRIX_ENABLED] = True
    with patch.object(
        config_flow, "async_matrix_login", side_effect=config_flow.MatrixDiscoveryError
    ):
        result = await api.async_configure(form["flow_id"], data)
    assert result["errors"] == {"base": "matrix_discovery_failed"}
    api.async_abort(form["flow_id"])
