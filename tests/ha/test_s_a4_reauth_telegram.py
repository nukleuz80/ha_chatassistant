"""Tests for S-A4: reauthentication flow foundation and Telegram reauth."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.chatassistant.const import (
    CONF_MSG_TELEGRAM_ENABLED,
    CONF_MSG_WHATSAPP_ENABLED,
    CONF_TG_API_HASH,
    CONF_TG_API_ID,
    CONF_TG_PHONE,
    DOMAIN,
)
from custom_components.chatassistant.messenger import MessengerHub
from custom_components.chatassistant.messenger.base import STATUS_UNAUTHORIZED
from custom_components.chatassistant.messenger.telegram_user import TelegramUserModule
from homeassistant.config_entries import SOURCE_REAUTH
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType


async def test_telegram_expired_triggers_single_reauth_flow(
    hass: HomeAssistant,
) -> None:
    """Expired Telegram session starts one reauth flow; repeated emits do not duplicate it."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={
            CONF_MSG_TELEGRAM_ENABLED: True,
            CONF_TG_API_ID: "12345",
            CONF_TG_API_HASH: "hash123",
            CONF_TG_PHONE: "+49170123456",
            CONF_MSG_WHATSAPP_ENABLED: True,
        },
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)

    hub = MessengerHub(hass)
    hub._entry = entry
    tg = TelegramUserModule(hass, hub, 12345, "hash123", "old-session")
    hub.modules["telegram"] = tg

    hub.emit(
        {
            "type": "status",
            "key": "telegram",
            "status": STATUS_UNAUTHORIZED,
            "error": "session_expired",
        }
    )
    hub.emit(
        {
            "type": "status",
            "key": "telegram",
            "status": STATUS_UNAUTHORIZED,
            "error": "session_expired",
        }
    )
    await hass.async_block_till_done()

    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert len(flows) == 1
    assert flows[0]["context"]["source"] == SOURCE_REAUTH
    assert flows[0]["context"]["module"] == "telegram"


async def test_telegram_reauth_validation_success_and_cancel(
    hass: HomeAssistant,
) -> None:
    """Reauth validates credentials, handles wrong code, preserves entry_id, and closes on abort."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={
            CONF_MSG_TELEGRAM_ENABLED: True,
            CONF_TG_API_ID: "12345",
            CONF_TG_API_HASH: "hash123",
            CONF_TG_PHONE: "+49170123456",
            CONF_MSG_WHATSAPP_ENABLED: True,
        },
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    original_entry_id = entry.entry_id

    login_inst = MagicMock()
    login_inst.async_send_code = AsyncMock(return_value=None)
    login_inst.async_sign_in_code = AsyncMock(
        side_effect=[ValueError("PhoneCodeInvalidError"), False]
    )
    login_inst.async_sign_in_password = AsyncMock(return_value=None)
    login_inst.session_string = MagicMock(return_value="new-tg-session")
    login_inst.async_close = AsyncMock(return_value=None)

    save_mock = AsyncMock()
    reload_mock = AsyncMock(return_value=True)

    with (
        patch(
            "custom_components.chatassistant.config_flow.TelegramLogin",
            return_value=login_inst,
        ),
        patch(
            "custom_components.chatassistant.config_flow.async_save_session",
            save_mock,
        ),
        patch.object(hass.config_entries, "async_reload", reload_mock),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={
                "source": SOURCE_REAUTH,
                "entry_id": entry.entry_id,
                "module": "telegram",
            },
            data=entry.data,
        )
        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "reauth_confirm"

        # Invalid phone -> stays on form, session untouched
        bad_phone = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                CONF_TG_API_ID: "12345",
                CONF_TG_API_HASH: "hash123",
                CONF_TG_PHONE: "0170123",
            },
        )
        assert bad_phone["type"] == FlowResultType.FORM
        assert bad_phone["step_id"] == "reauth_confirm"
        assert bad_phone["errors"][CONF_TG_PHONE] == "telegram_invalid_phone"
        save_mock.assert_not_awaited()

        # Valid credentials -> code step
        step_code = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                CONF_TG_API_ID: "12345",
                CONF_TG_API_HASH: "hash123",
                CONF_TG_PHONE: "+49170999999",
            },
        )
        assert step_code["type"] == FlowResultType.FORM
        assert step_code["step_id"] == "reauth_telegram_code"

        # Wrong code -> stays on code step, session untouched
        bad_code = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"code": "00000"}
        )
        assert bad_code["type"] == FlowResultType.FORM
        assert bad_code["step_id"] == "reauth_telegram_code"
        assert "base" in bad_code["errors"]
        save_mock.assert_not_awaited()

        # Valid code requiring 2FA -> password step
        step_pw = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"code": "12345"}
        )
        assert step_pw["type"] == FlowResultType.FORM
        assert step_pw["step_id"] == "reauth_telegram_password"

        # Password succeeds -> saves session, reloads same entry, keeps other options
        done = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"password": "secret-2fa"}
        )
        assert done["type"] == FlowResultType.ABORT
        assert done["reason"] == "reauth_successful"
        save_mock.assert_awaited_once_with(hass, "new-tg-session")
        assert entry.entry_id == original_entry_id
        assert entry.options[CONF_TG_PHONE] == "+49170999999"
        assert entry.options[CONF_MSG_WHATSAPP_ENABLED] is True

    # Cancel / abort closes pending TelegramLogin without saving
    cancel_login = MagicMock()
    cancel_login.async_send_code = AsyncMock(return_value=None)
    cancel_login.async_close = AsyncMock(return_value=None)
    save_mock_2 = AsyncMock()
    with (
        patch(
            "custom_components.chatassistant.config_flow.TelegramLogin",
            return_value=cancel_login,
        ),
        patch(
            "custom_components.chatassistant.config_flow.async_save_session",
            save_mock_2,
        ),
    ):
        res2 = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={
                "source": SOURCE_REAUTH,
                "entry_id": entry.entry_id,
                "module": "telegram",
            },
            data=entry.data,
        )
        res2_code = await hass.config_entries.flow.async_configure(
            res2["flow_id"],
            {
                CONF_TG_API_ID: "12345",
                CONF_TG_API_HASH: "hash123",
                CONF_TG_PHONE: "+49170123456",
            },
        )
        assert res2_code["step_id"] == "reauth_telegram_code"
        hass.config_entries.flow.async_abort(res2["flow_id"])
        await hass.async_block_till_done()
        cancel_login.async_close.assert_awaited_once()
        save_mock_2.assert_not_awaited()
