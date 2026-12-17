from __future__ import annotations

from unittest.mock import AsyncMock, Mock

import pytest

from custom_components.chatassistant import config_flow as cf
from custom_components.chatassistant.config_flow_steps import messenger as msg
from custom_components.chatassistant.config_flow_steps.calls import CallsOptionsMixin
from homeassistant.core import HomeAssistant


@pytest.fixture
def reauth(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> cf.ChatAssistantConfigFlow:
    flow = cf.ChatAssistantConfigFlow()
    flow.hass = hass
    monkeypatch.setattr(flow, "_get_reauth_entry", lambda: Mock(data={}, options={}))
    return flow


async def test_invalid_reauth_fields(reauth: cf.ChatAssistantConfigFlow) -> None:
    for module, data, field, error in [
        ("whatsapp", {cf.CONF_WAHA_URL: "bad"}, cf.CONF_WAHA_URL, "waha_invalid_url"),
        ("signal", {}, cf.CONF_SIGNAL_URL, "waha_invalid_url"),
        ("phone", {}, cf.CONF_PHONE_SECRET, "phone_secret_short"),
        ("matrix", {}, cf.CONF_MATRIX_HOMESERVER, "matrix_no_server"),
        (
            "matrix",
            {cf.CONF_MATRIX_HOMESERVER: "https://example.invalid"},
            "base",
            "matrix_missing_login",
        ),
        ("discord", {}, "base", "discord_missing_token"),
        ("telegram", {}, "base", "telegram_invalid_api"),
    ]:
        reauth._reauth_module = module
        result = await reauth.async_step_reauth_confirm(data)
        assert result["errors"] == {field: error}
    reauth._reauth_module = "unknown"
    assert (await reauth.async_step_reauth_confirm())["reason"] == "reauth_unsupported"


async def test_offline_reauth(
    reauth: cf.ChatAssistantConfigFlow, monkeypatch: pytest.MonkeyPatch
) -> None:
    for module, method, data in [
        (
            "matrix",
            "async_matrix_login",
            {
                cf.CONF_MATRIX_HOMESERVER: "https://example.invalid",
                "matrix_token": "test",
            },
        ),
        ("discord", "async_discord_check", {"discord_token": "test"}),
        (
            "signal",
            "async_test_signal",
            {cf.CONF_SIGNAL_URL: "https://example.invalid"},
        ),
    ]:
        monkeypatch.setattr(cf, method, AsyncMock(side_effect=cf.MessengerError()))
        reauth._reauth_module = module
        result = await reauth.async_step_reauth_confirm(data)
        assert result["errors"] == {"base": f"{module}_cannot_connect"}


@pytest.fixture
def options(hass: HomeAssistant) -> Mock:
    flow = Mock(hass=hass, config_entry=Mock(data={}, options={}))
    flow._save.side_effect = lambda changes: changes
    flow.async_show_form.side_effect = lambda **kwargs: kwargs
    return flow


async def test_disable_messengers(
    options: Mock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cf, "async_load_discord_session", AsyncMock(return_value=None))
    steps = msg.MessengerOptionsMixin
    for step, flag in [
        (steps.async_step_matrix, msg.CONF_MSG_MATRIX_ENABLED),
        (steps.async_step_telegram, msg.CONF_MSG_TELEGRAM_ENABLED),
        (steps.async_step_whatsapp, msg.CONF_MSG_WHATSAPP_ENABLED),
        (steps.async_step_signal, msg.CONF_MSG_SIGNAL_ENABLED),
        (steps.async_step_discord, msg.CONF_MSG_DISCORD_ENABLED),
    ]:
        assert (await step(options, {flag: False}))[flag] is False


async def test_matrix_session_and_logout(
    options: Mock, monkeypatch: pytest.MonkeyPatch
) -> None:
    load = AsyncMock(return_value={"user_id": "test"})
    remove = AsyncMock()
    monkeypatch.setattr(cf, "async_load_matrix_session", load)
    monkeypatch.setattr(cf, "async_remove_matrix_session", remove)
    step = msg.MessengerOptionsMixin.async_step_matrix
    flag = msg.CONF_MSG_MATRIX_ENABLED
    assert (await step(options, {flag: True}))[flag]
    assert not (await step(options, {flag: True, "mx_logout": True}))[flag]
    remove.assert_awaited_once_with(options.hass)
    load.return_value = None
    form = await step(
        options, {flag: True, msg.CONF_MATRIX_HOMESERVER: "https://example.invalid"}
    )
    assert form["errors"] == {"base": "matrix_missing_login"}


async def test_discord_session_and_failure(
    options: Mock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        cf, "async_load_discord_session", AsyncMock(return_value={"bot_name": "test"})
    )
    monkeypatch.setattr(
        cf, "async_discord_check", AsyncMock(side_effect=cf.MessengerError())
    )
    step = msg.MessengerOptionsMixin.async_step_discord
    flag = msg.CONF_MSG_DISCORD_ENABLED
    assert (await step(options, {flag: True}))[flag]
    form = await step(options, {flag: True, "discord_token": "test"})
    assert form["errors"] == {"base": "discord_cannot_connect"}


async def test_missing_camera_and_doorbell(options: Mock) -> None:
    options.async_step_cameras = AsyncMock(return_value="cameras")
    options.async_step_doorbell = AsyncMock(return_value="doorbell")
    options._camera_id = "removed"
    assert await CallsOptionsMixin.async_step_camera_choose(options) == "cameras"
    assert (
        await CallsOptionsMixin._async_camera_form(options, "edit", None) == "cameras"
    )
    options._camera_id = None
    form = await CallsOptionsMixin._async_camera_form(
        options, "add", {"camera_entity": "sensor.test"}
    )
    assert form["errors"] == {"camera_entity": "camera_entity_invalid"}
    options._doorbell_profile = None
    assert await CallsOptionsMixin.async_step_doorbell_edit(options) == "doorbell"


async def test_failed_telegram_login_closes_client(
    reauth: cf.ChatAssistantConfigFlow, monkeypatch: pytest.MonkeyPatch
) -> None:
    login = Mock(
        async_send_code=AsyncMock(side_effect=TimeoutError), async_close=AsyncMock()
    )
    monkeypatch.setattr(cf, "TelegramLogin", Mock(return_value=login))
    result = await reauth.async_step_reauth_confirm(
        {
            cf.CONF_TG_API_ID: "123",
            cf.CONF_TG_API_HASH: "test",
            cf.CONF_TG_PHONE: "+00000",
        }
    )
    assert result["errors"] == {"base": "telegram_cannot_connect"}
    login.async_close.assert_awaited_once_with()
    assert reauth._tg_login is None
