"""WhatsApp setup: passkey states, gateway check and timeouts in the form."""
from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import pytest
from test_config_flow_coverage import _add_entry, _open_step
from test_messenger_whatsapp import _FakeWahaResp
from test_waha_qr_expired import _event, _module

from custom_components.chatassistant import const as c
from custom_components.chatassistant.messenger.base import (
    STATUS_CONNECTED,
    STATUS_ERROR,
    STATUS_UNAUTHORIZED,
    MessengerError,
)
from custom_components.chatassistant.messenger.whatsapp_waha import (
    async_test_connection,
)
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

WA = "custom_components.chatassistant.messenger.whatsapp_waha"
URL = "http://waha:3000"


def _session(*answers: Any) -> MagicMock:
    session = MagicMock()
    session.request = MagicMock(side_effect=list(answers))
    return session


@pytest.mark.parametrize(
    ("waha_status", "error"),
    [
        ("PASSKEY_REQUIRED", "passkey_required"),
        ("PASSKEY_CONFIRMATION_REQUIRED", "passkey_confirmation"),
    ],
)
async def test_passkey_states_are_named(waha_status: str, error: str) -> None:
    """A passkey request is no longer shown as "connecting"."""
    mod, hub = _module()
    await _event(mod, "SCAN_QR_CODE")
    await _event(mod, waha_status)
    assert (mod.status, mod.error) == (STATUS_UNAUTHORIZED, error)
    assert hub.emit.call_args.args[0]["error"] == error
    await _event(mod, "WORKING")
    assert (mod.status, mod.error) == (STATUS_CONNECTED, None)


def test_passkey_step_then_failure_is_no_expired_code() -> None:
    """The code was scanned before the passkey step: a failure is not "expired"."""
    mod, _ = _module()
    mod._set_status("SCAN_QR_CODE")
    mod._set_status("PASSKEY_REQUIRED")
    mod._set_status("FAILED")
    assert (mod.status, mod.error) == (STATUS_ERROR, "failed")


def test_unknown_states_still_mean_starting() -> None:
    """Only the two passkey states are new; anything else stays as before."""
    mod, _ = _module()
    mod._set_status("SOMETHING_NEW")
    assert (mod.status, mod.error) == ("starting", None)


@pytest.mark.parametrize(
    "answer",
    [
        _FakeWahaResp(200, text_data="<html>router</html>", content_type="text/html"),
        _FakeWahaResp(200, {"message": "hello"}),
    ],
)
async def test_other_pages_do_not_pass_the_check(answer: _FakeWahaResp) -> None:
    """A page answering 200 is not a WAHA gateway without its session list."""
    with (
        patch(f"{WA}.async_get_clientsession", return_value=_session(answer)),
        pytest.raises(MessengerError, match="No WAHA gateway") as err,
    ):
        await async_test_connection(MagicMock(), URL, "key")
    assert "API key" not in str(err.value)


async def test_session_list_passes_the_check() -> None:
    """The gateway's own answer, also with no session yet."""
    with patch(
        f"{WA}.async_get_clientsession", return_value=_session(_FakeWahaResp(200, []))
    ):
        await async_test_connection(MagicMock(), URL, "key")


@pytest.mark.parametrize(
    "error", [TimeoutError(), ValueError("Expecting value")]
)
async def test_timeouts_and_broken_answers_become_messenger_errors(
    error: Exception,
) -> None:
    """A hanging gateway or broken JSON is a connection failure, not a crash."""
    with (
        patch(f"{WA}.async_get_clientsession", return_value=_session(error)),
        pytest.raises(MessengerError, match="WAHA not reachable") as err,
    ):
        await async_test_connection(MagicMock(), URL, "key")
    assert "API key" not in str(err.value)


@pytest.mark.parametrize(
    "answer",
    [
        TimeoutError(),
        _FakeWahaResp(200, text_data="<html></html>", content_type="text/html"),
    ],
)
async def test_form_stays_open_with_an_error(hass: HomeAssistant, answer: Any) -> None:
    """The options form shows an error instead of failing."""
    entry = _add_entry(hass)
    with patch(f"{WA}.async_get_clientsession", return_value=_session(answer)):
        form = await _open_step(hass, entry.entry_id, "whatsapp")
        res = await hass.config_entries.options.async_configure(
            form["flow_id"], {c.CONF_MSG_WHATSAPP_ENABLED: True, c.CONF_WAHA_URL: URL}
        )
    assert res["type"] is FlowResultType.FORM
    assert res["errors"] == {"base": "waha_cannot_connect"}


async def test_logout_timeout_stays_in_the_form(hass: HomeAssistant) -> None:
    """Unlinking from a hanging gateway shows an error, the module stays on."""
    entry = _add_entry(hass)
    client = MagicMock()
    client.request = AsyncMock(side_effect=TimeoutError())
    with patch(
        "custom_components.chatassistant.config_flow.WahaClient", return_value=client
    ):
        form = await _open_step(hass, entry.entry_id, "whatsapp")
        res = await hass.config_entries.options.async_configure(
            form["flow_id"],
            {c.CONF_MSG_WHATSAPP_ENABLED: True, c.CONF_WAHA_URL: URL, "wa_logout": True},
        )
    assert res["type"] is FlowResultType.FORM
    assert res["errors"] == {"base": "waha_cannot_connect"}
    assert not entry.options.get(c.CONF_MSG_WHATSAPP_ENABLED)


async def test_client_errors_keep_their_message() -> None:
    """Unchanged: a network error still reads as unreachable."""
    with (
        patch(
            f"{WA}.async_get_clientsession",
            return_value=_session(aiohttp.ClientError("offline")),
        ),
        pytest.raises(MessengerError, match="WAHA not reachable"),
    ):
        await async_test_connection(MagicMock(), URL, "key")
