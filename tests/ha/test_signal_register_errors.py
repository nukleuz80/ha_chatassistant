"""Signal registration: real gateway errors, profile name and PIN set apart."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_config_flow_coverage import _open_step

from custom_components.chatassistant import config_flow, const as c
from custom_components.chatassistant.messenger.base import MessengerError
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

URL = "http://sig.invalid:8080"
NUM = "+15550000001"
CLIENT = "custom_components.chatassistant.config_flow.SignalClient"
TEST_SIGNAL = "custom_components.chatassistant.config_flow.async_test_signal"


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        # signal-cli 0.14.10 VerifyCommand
        (
            ("Verification failed! This number is locked with a pin. Hours remaining"
                " until reset: 167\nUse '--pin PIN_CODE' to specify the registration"
                " lock PIN"),
            "signal_pin_required",
        ),
        ("Verification failed! Invalid pin, tries remaining: 9", "signal_pin_wrong"),
        (
            "Account is pin locked, but pin data has been deleted on the server.",
            "signal_pin_reset",
        ),
        ("Verify error: Invalid verification code", "signal_invalid_code"),
        # signal-cli-rest-api 0.102 for InvalidTransportError
        (
            ("Couldn't use SMS verification to register the specified number. Wait"
                ' 60 seconds and try again with {"use_voice": true}'),
            "signal_sms_unavailable",
        ),
        # signal-cli 0.14.10 RegisterCommand, voice before SMS
        (
            ("Failed to register: Invalid verification method: Before requesting"
                " voice verification you need to request SMS verification and wait a"
                " minute."),
            "signal_voice_needs_sms",
        ),
        ("Captcha required for verification", "signal_captcha"),
        ("Rate limit exceeded: 429", "signal_rate_limit"),
        ("Something else", "signal_failed"),
    ],
)
def test_gateway_messages(message: str, expected: str) -> None:
    """Each gateway answer gets its own explanation."""
    assert config_flow._signal_error(MessengerError(message)) == expected


def _entry(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=c.DOMAIN,
        data={},
        options={c.CONF_MSG_SIGNAL_ENABLED: False},
        unique_id=c.DOMAIN,
    )
    entry.add_to_hass(hass)
    return entry


def _client(**calls: Any) -> MagicMock:
    client = MagicMock()
    client.register = AsyncMock(return_value=None)
    client.verify = AsyncMock(return_value=None)
    client.set_profile_name = AsyncMock(return_value=None)
    client.set_pin = AsyncMock(return_value=None)
    for name, mock in calls.items():
        setattr(client, name, mock)
    return client


async def _to_verify(hass: HomeAssistant, entry: MockConfigEntry) -> Any:
    step = await _open_step(hass, entry.entry_id, "signal")
    captcha = await hass.config_entries.options.async_configure(
        step["flow_id"],
        {
            c.CONF_MSG_SIGNAL_ENABLED: True,
            c.CONF_SIGNAL_URL: URL,
            c.CONF_SIGNAL_NUMBER: NUM,
            "signal_action": "register",
        },
    )
    return await hass.config_entries.options.async_configure(
        captcha["flow_id"], {"captcha": "signalcaptcha://token"}
    )


@pytest.fixture
def no_reload(hass: HomeAssistant) -> Any:
    with (
        patch(TEST_SIGNAL, AsyncMock(return_value=[])),
        patch.object(hass.config_entries, "async_reload", AsyncMock(return_value=True)),
    ):
        yield


@pytest.mark.usefixtures("no_reload")
async def test_sms_unavailable_is_not_a_wrong_code(hass: HomeAssistant) -> None:
    """The captcha step explains that a call is needed."""
    entry = _entry(hass)
    err = MessengerError("Couldn't use SMS verification to register the number.")
    with patch(CLIENT, return_value=_client(register=AsyncMock(side_effect=err))):
        result = await _to_verify(hass, entry)
    assert result["step_id"] == "signal_captcha"
    assert result["errors"] == {"base": "signal_sms_unavailable"}


@pytest.mark.usefixtures("no_reload")
async def test_wrong_pin_is_named(hass: HomeAssistant) -> None:
    """A wrong registration lock PIN is not shown as a wrong code."""
    entry = _entry(hass)
    err = MessengerError("Verification failed! Invalid pin, tries remaining: 9")
    with patch(CLIENT, return_value=_client(verify=AsyncMock(side_effect=err))):
        ver = await _to_verify(hass, entry)
        result = await hass.config_entries.options.async_configure(
            ver["flow_id"], {"code": "123456", "profile_name": "HA", "pin": "1234"}
        )
    assert result["step_id"] == "signal_verify"
    assert result["errors"] == {"base": "signal_pin_wrong"}


@pytest.mark.usefixtures("no_reload")
async def test_pin_is_set_even_if_the_name_fails(hass: HomeAssistant) -> None:
    """A failed profile name no longer skips the PIN and is shown."""
    entry = _entry(hass)
    client = _client(set_profile_name=AsyncMock(side_effect=MessengerError("down")))
    with patch(CLIENT, return_value=client):
        ver = await _to_verify(hass, entry)
        finish = await hass.config_entries.options.async_configure(
            ver["flow_id"], {"code": "123-456", "profile_name": "HA", "pin": "1234"}
        )
        assert finish["step_id"] == "signal_finish"
        assert finish["errors"] == {"profile_name": "signal_profile_failed"}
        client.set_pin.assert_awaited_once_with(NUM, "1234")
        # The registered number is kept even if the form is closed now
        assert entry.options[c.CONF_SIGNAL_NUMBER] == NUM
        assert entry.options[c.CONF_MSG_SIGNAL_ENABLED] is True
        assert "use_voice" not in entry.options

        # Skipping the name finishes without setting anything again
        done = await hass.config_entries.options.async_configure(
            finish["flow_id"], {"profile_name": "", "pin": ""}
        )
    assert done["type"] is FlowResultType.CREATE_ENTRY
    assert client.set_profile_name.await_count == 1
    assert client.set_pin.await_count == 1


@pytest.mark.usefixtures("no_reload")
async def test_failed_pin_can_be_retried(hass: HomeAssistant) -> None:
    """A PIN that was not set is reported and can be set again."""
    entry = _entry(hass)
    client = _client(
        set_pin=AsyncMock(side_effect=[MessengerError("timeout"), None])
    )
    with patch(CLIENT, return_value=client):
        ver = await _to_verify(hass, entry)
        finish = await hass.config_entries.options.async_configure(
            ver["flow_id"], {"code": "123456", "profile_name": "HA", "pin": "1234"}
        )
        assert finish["errors"] == {"pin": "signal_pin_not_set"}
        client.set_profile_name.assert_awaited_once_with(NUM, "HA")

        short = await hass.config_entries.options.async_configure(
            finish["flow_id"], {"profile_name": "", "pin": "12"}
        )
        assert short["errors"] == {"pin": "signal_pin_length"}

        done = await hass.config_entries.options.async_configure(
            short["flow_id"], {"profile_name": "", "pin": "1234"}
        )
    assert done["type"] is FlowResultType.CREATE_ENTRY
    assert client.set_pin.await_count == 2
    client.set_profile_name.assert_awaited_once()
    assert entry.options[c.CONF_SIGNAL_NUMBER] == NUM


@pytest.mark.usefixtures("no_reload")
async def test_all_set_finishes_at_once(hass: HomeAssistant) -> None:
    """Without errors the flow ends right after the code, as before."""
    entry = _entry(hass)
    client = _client()
    with patch(CLIENT, return_value=client):
        ver = await _to_verify(hass, entry)
        done = await hass.config_entries.options.async_configure(
            ver["flow_id"], {"code": "123456", "profile_name": "", "pin": ""}
        )
    assert done["type"] is FlowResultType.CREATE_ENTRY
    client.verify.assert_awaited_once_with(NUM, "123456", None)
    client.set_profile_name.assert_awaited_once_with(NUM, "Home Assistant")
    client.set_pin.assert_not_awaited()


async def _to_finish(hass: HomeAssistant, client: MagicMock) -> Any:
    """Register, enter the code and land on the finish step."""
    entry = _entry(hass)
    with patch(CLIENT, return_value=client):
        ver = await _to_verify(hass, entry)
        return await hass.config_entries.options.async_configure(
            ver["flow_id"], {"code": "123456", "profile_name": "Secret", "pin": "4321"}
        )


@pytest.mark.usefixtures("no_reload")
async def test_gateway_text_stays_out_of_the_log(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """Failed name and PIN log fixed lines, never what the gateway echoed."""
    echo = MessengerError("rejected pin 4321 code 987654 for name Secret")
    client = _client(
        set_profile_name=AsyncMock(side_effect=echo),
        set_pin=AsyncMock(side_effect=echo),
    )
    finish = await _to_finish(hass, client)
    assert finish["errors"] == {
        "profile_name": "signal_profile_failed",
        "pin": "signal_pin_not_set",
    }
    assert "Signal profile name not set" in caplog.text
    assert "Signal PIN not set" in caplog.text
    for secret in ("4321", "987654", "Secret", "rejected"):
        assert secret not in caplog.text


@pytest.mark.usefixtures("no_reload")
async def test_call_can_follow_a_failed_sms(hass: HomeAssistant) -> None:
    """The call the SMS error suggests is offered and registers by voice."""
    entry = _entry(hass)
    step = await _open_step(hass, entry.entry_id, "signal")
    options = step["data_schema"].schema["signal_action"].config["options"]
    assert "register_voice" in options
    assert "unregister" not in options

    no_sms = MessengerError("Couldn't use SMS verification to register the number.")
    client = _client(register=AsyncMock(side_effect=[no_sms, None]))
    with patch(CLIENT, return_value=client):
        failed = await _to_verify(hass, entry)
        assert failed["errors"] == {"base": "signal_sms_unavailable"}

        again = await _open_step(hass, entry.entry_id, "signal")
        captcha = await hass.config_entries.options.async_configure(
            again["flow_id"],
            {
                c.CONF_MSG_SIGNAL_ENABLED: True,
                c.CONF_SIGNAL_URL: URL,
                c.CONF_SIGNAL_NUMBER: NUM,
                "signal_action": "register_voice",
            },
        )
        verify = await hass.config_entries.options.async_configure(
            captcha["flow_id"], {"captcha": "signalcaptcha://token"}
        )
    assert verify["step_id"] == "signal_verify"
    assert client.register.await_args_list[0].args[2] is False
    assert client.register.await_args_list[1].args[2] is True


@pytest.mark.usefixtures("no_reload")
async def test_emptied_name_is_skipped(hass: HomeAssistant) -> None:
    """The frontend drops an emptied field; that skips the name."""
    client = _client(set_profile_name=AsyncMock(side_effect=MessengerError("down")))
    finish = await _to_finish(hass, client)
    assert finish["errors"] == {"profile_name": "signal_profile_failed"}
    key = next(k for k in finish["data_schema"].schema if k == "profile_name")
    assert key.description == {"suggested_value": "Secret"}

    with patch(CLIENT, return_value=client):
        done = await hass.config_entries.options.async_configure(
            finish["flow_id"], {}
        )
    assert done["type"] is FlowResultType.CREATE_ENTRY
    assert client.set_profile_name.await_count == 1


@pytest.mark.parametrize(
    ("cause", "expected"),
    [
        (TimeoutError(), "signal_pin_unclear"),
        (aiohttp.ServerDisconnectedError(), "signal_pin_unclear"),
        (
            aiohttp.ClientConnectorError(MagicMock(), OSError("refused")),
            "signal_pin_not_set",
        ),
    ],
)
@pytest.mark.usefixtures("no_reload")
async def test_pin_without_answer_is_unclear(
    hass: HomeAssistant, cause: Exception, expected: str
) -> None:
    """No answer may still mean a set PIN; it is named so and not repeated."""
    err = MessengerError("Signal gateway did not answer")
    err.__cause__ = cause
    client = _client(set_pin=AsyncMock(side_effect=err))
    finish = await _to_finish(hass, client)
    assert finish["errors"] == {"pin": expected}
    client.set_pin.assert_awaited_once_with(NUM, "4321")
