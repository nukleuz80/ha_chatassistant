"""Tests for S-A6: reauthentication for WAHA, Signal, and FRITZ!Box/Telefon."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.chatassistant.const import (
    CONF_MSG_SIGNAL_ENABLED,
    CONF_MSG_WHATSAPP_ENABLED,
    CONF_PHONE_AMI_PORT,
    CONF_PHONE_ENABLED,
    CONF_PHONE_HOST,
    CONF_PHONE_SECRET,
    CONF_PHONE_WS_PORT,
    CONF_SIGNAL_NUMBER,
    CONF_SIGNAL_URL,
    CONF_WAHA_API_KEY,
    CONF_WAHA_URL,
    DOMAIN,
)
from custom_components.chatassistant.messenger import MessengerHub
from custom_components.chatassistant.messenger.base import (
    STATUS_UNAUTHORIZED,
    MessengerError,
)
from custom_components.chatassistant.messenger.signal_cli import SignalModule
from custom_components.chatassistant.messenger.whatsapp_waha import WahaWhatsAppModule
from custom_components.chatassistant.telephony import AmiClient, PhoneManager
from homeassistant.config_entries import SOURCE_REAUTH
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType


async def test_waha_reauth_flow(hass: HomeAssistant) -> None:
    """WAHA invalid_api_key triggers reauth and updates key only after verification."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={
            CONF_MSG_WHATSAPP_ENABLED: True,
            CONF_WAHA_URL: "http://waha:3000",
            CONF_WAHA_API_KEY: "old-key",
        },
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    original_entry_id = entry.entry_id

    hub = MessengerHub(hass)
    hub._entry = entry
    wa = WahaWhatsAppModule(hass, hub, "http://waha:3000", "old-key", "default")
    hub.modules["whatsapp"] = wa

    hub.emit(
        {
            "type": "status",
            "key": "whatsapp",
            "status": STATUS_UNAUTHORIZED,
            "error": "invalid_api_key",
        }
    )
    await hass.async_block_till_done()

    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert len(flows) == 1
    assert flows[0]["context"]["source"] == SOURCE_REAUTH
    assert flows[0]["context"]["module"] == "whatsapp"
    flow_id = flows[0]["flow_id"]

    with (
        patch(
            "custom_components.chatassistant.config_flow.async_test_connection",
            AsyncMock(side_effect=[MessengerError("Invalid API key"), None]),
        ),
        patch.object(hass.config_entries, "async_reload", AsyncMock(return_value=True)),
    ):
        bad = await hass.config_entries.flow.async_configure(
            flow_id,
            {CONF_WAHA_URL: "http://waha:3000", CONF_WAHA_API_KEY: "wrong-key"},
        )
        assert bad["type"] == FlowResultType.FORM
        assert bad["step_id"] == "reauth_whatsapp"
        assert bad["errors"]["base"] == "waha_invalid_key"
        assert entry.options[CONF_WAHA_API_KEY] == "old-key"

        ok = await hass.config_entries.flow.async_configure(
            flow_id,
            {CONF_WAHA_URL: "http://waha:3000", CONF_WAHA_API_KEY: "new-key"},
        )
        assert ok["type"] == FlowResultType.ABORT
        assert ok["reason"] == "reauth_successful"
        assert entry.entry_id == original_entry_id
        assert entry.options[CONF_WAHA_API_KEY] == "new-key"


async def test_signal_reauth_flow(hass: HomeAssistant) -> None:
    """Signal not_registered triggers reauth and updates number after verification."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={
            CONF_MSG_SIGNAL_ENABLED: True,
            CONF_SIGNAL_URL: "http://signal:8080",
            CONF_SIGNAL_NUMBER: "+49170111",
        },
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    original_entry_id = entry.entry_id

    hub = MessengerHub(hass)
    hub._entry = entry
    sig = SignalModule(hass, hub, "http://signal:8080", "+49170111")
    hub.modules["signal"] = sig

    hub.emit(
        {
            "type": "status",
            "key": "signal",
            "status": STATUS_UNAUTHORIZED,
            "error": "not_registered",
        }
    )
    # The form asks the app for its accounts as soon as it opens
    with patch(
        "custom_components.chatassistant.config_flow.async_test_signal",
        AsyncMock(return_value=["+49170222"]),
    ):
        await hass.async_block_till_done()

    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert len(flows) == 1
    assert flows[0]["context"]["module"] == "signal"
    flow_id = flows[0]["flow_id"]

    with (
        patch(
            "custom_components.chatassistant.config_flow.async_test_signal",
            AsyncMock(return_value=["+49170222"]),
        ),
        patch.object(hass.config_entries, "async_reload", AsyncMock(return_value=True)),
    ):
        bad = await hass.config_entries.flow.async_configure(
            flow_id,
            {CONF_SIGNAL_URL: "http://signal:8080", CONF_SIGNAL_NUMBER: "+49170111"},
        )
        assert bad["type"] == FlowResultType.FORM
        assert bad["step_id"] == "reauth_signal"
        assert bad["errors"][CONF_SIGNAL_NUMBER] == "signal_not_registered"

        ok = await hass.config_entries.flow.async_configure(
            flow_id,
            {CONF_SIGNAL_URL: "http://signal:8080", CONF_SIGNAL_NUMBER: "+49170222"},
        )
        assert ok["type"] == FlowResultType.ABORT
        assert ok["reason"] == "reauth_successful"
        assert entry.entry_id == original_entry_id
        assert entry.options[CONF_SIGNAL_NUMBER] == "+49170222"


async def test_ami_auth_error_triggers_reauth(hass: HomeAssistant) -> None:
    """A rejected AMI login triggers phone reauth and updates secret after verification.

    A FRITZ!Box SIP rejection (fritz_auth) must not: its credentials live in
    the phone app, the reauth form only asks for the AMI secret.
    """
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={
            CONF_PHONE_ENABLED: True,
            CONF_PHONE_HOST: "127.0.0.1",
            CONF_PHONE_AMI_PORT: 5038,
            CONF_PHONE_WS_PORT: 8188,
            CONF_PHONE_SECRET: "old-secret-12345678",
        },
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    original_entry_id = entry.entry_id

    hub = MessengerHub(hass)
    hub._entry = entry
    hass.data.setdefault(DOMAIN, {})["messenger_hub"] = hub

    tel = PhoneManager(hass, MagicMock())
    tel.enabled = True
    tel._handle_registration_event("Rejected", "401 Unauthorized")
    await hass.async_block_till_done()
    assert hass.config_entries.flow.async_progress_by_handler(DOMAIN) == []

    tel._ami = MagicMock(error="auth", connected=False)
    tel._on_ami_state(False)
    tel._on_ami_state(False)
    await hass.async_block_till_done()

    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert len(flows) == 1
    assert flows[0]["context"]["module"] == "phone"
    flow_id = flows[0]["flow_id"]

    with (
        patch(
            "custom_components.chatassistant.config_flow.async_test_app",
            AsyncMock(side_effect=["invalid_auth", None]),
        ),
        patch.object(hass.config_entries, "async_reload", AsyncMock(return_value=True)),
    ):
        bad = await hass.config_entries.flow.async_configure(
            flow_id,
            {
                CONF_PHONE_HOST: "127.0.0.1",
                CONF_PHONE_AMI_PORT: 5038,
                CONF_PHONE_WS_PORT: 8188,
                CONF_PHONE_SECRET: "wrong-secret-123456",
            },
        )
        assert bad["type"] == FlowResultType.FORM
        assert bad["step_id"] == "reauth_phone"
        assert bad["errors"]["base"] == "phone_invalid_auth"
        assert entry.options[CONF_PHONE_SECRET] == "old-secret-12345678"

        ok = await hass.config_entries.flow.async_configure(
            flow_id,
            {
                CONF_PHONE_HOST: "127.0.0.1",
                CONF_PHONE_AMI_PORT: 5038,
                CONF_PHONE_WS_PORT: 8188,
                CONF_PHONE_SECRET: "new-secret-12345678",
            },
        )
        assert ok["type"] == FlowResultType.ABORT
        assert ok["reason"] == "reauth_successful"
        assert entry.entry_id == original_entry_id
        assert entry.options[CONF_PHONE_SECRET] == "new-secret-12345678"


async def test_ami_login_rejection_reports_state_once() -> None:
    """A rejected AMI login tells the manager once, so it can ask for a new secret."""
    states: list[bool] = []
    client = AmiClient("127.0.0.1", 5038, "old", lambda _e: None, states.append)
    sleeps = 0

    async def _sleep(_delay: float) -> None:
        nonlocal sleeps
        sleeps += 1
        if sleeps >= 2:
            raise asyncio.CancelledError

    with (
        patch.object(client, "_session", AsyncMock(side_effect=PermissionError("denied"))),
        patch("custom_components.chatassistant.telephony.asyncio.sleep", _sleep),
    ):
        try:
            await client._run()
        except asyncio.CancelledError:
            pass

    assert client.error == "auth"
    assert states == [False]
