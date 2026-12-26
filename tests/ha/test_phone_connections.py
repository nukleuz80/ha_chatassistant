"""Login deadlines, availability and SIP WebSocket lifetime."""

from __future__ import annotations

import asyncio
import logging
from unittest.mock import AsyncMock, MagicMock, Mock, patch

import pytest

from custom_components.chatassistant import telephony
from custom_components.chatassistant.telephony import AmiClient, PhoneManager
from homeassistant.core import HomeAssistant


@pytest.mark.parametrize("probe", [True, False])
@pytest.mark.parametrize("stall", ["write", "reply"])
async def test_login_deadline(probe: bool, stall: str) -> None:
    """The login deadline covers writes and unrelated AMI events."""
    reader = asyncio.StreamReader()
    reader.feed_data(b"Asterisk Call Manager\r\nEvent: Status\r\n\r\n")
    writer = Mock(drain=AsyncMock())
    if stall == "write":
        writer.drain.side_effect = asyncio.Event().wait
    ami = AmiClient("ami.example", 5038, "test", Mock(), Mock())
    with (
        patch.object(
            asyncio, "open_connection", AsyncMock(return_value=(reader, writer))
        ),
        patch.object(telephony, "AMI_LOGIN_TIMEOUT", 0.01),
        patch.object(telephony, "AMI_PROBE_TIMEOUT", 0.01),
    ):
        async with asyncio.timeout(1):
            if probe:
                result = await telephony.async_test_app("ami.example", 5038, "test")
                assert result == "cannot_connect"
                writer.close.assert_called_once()
            else:
                with pytest.raises(TimeoutError):
                    await ami._session()
                assert not ami.connected


async def test_login_outage_and_recovery(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG, logger=telephony.__name__)
    phone = PhoneManager(hass, MagicMock())
    phone.enabled = True
    ami = AmiClient("ami.example", 5038, "test", Mock(), phone._on_ami_state)
    phone._ami = ami
    with (
        patch.object(
            ami, "_session", side_effect=PermissionError("private server message")
        ),
        patch.object(asyncio, "sleep", side_effect=[None, asyncio.CancelledError]),
        pytest.raises(asyncio.CancelledError),
    ):
        await ami._run()
    with (
        patch.object(phone, "_async_check_registration"),
        patch.object(phone.guard, "async_announce"),
    ):
        phone._on_ami_state(True)
        phone._on_ami_state(True)
        await hass.async_block_till_done()
    assert "private server message" not in caplog.text
    assert caplog.text.count("Telephony/FRITZ!Box is unavailable") == 1
    assert caplog.text.count("Telephony/FRITZ!Box is back online") == 1
