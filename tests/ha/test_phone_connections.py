"""Login deadlines, availability and SIP WebSocket lifetime."""

from __future__ import annotations

import asyncio
import logging
from unittest.mock import AsyncMock, MagicMock, Mock, patch

import pytest

from custom_components.chatassistant import telephony, views
from custom_components.chatassistant.const import DOMAIN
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


@pytest.mark.parametrize("stage", ["connect", "prepare", "relay", "revoke"])
async def test_phone_tunnel_lifetime(hass: HomeAssistant, stage: str) -> None:
    """Stop pending and active tunnels, and deny access revoked during upgrade."""
    manager = MagicMock()
    hass.data[DOMAIN] = {"session_manager": manager}
    phone = manager.phone = PhoneManager(hass, manager)
    phone.enabled = True
    manager.access.allows.return_value = True
    request = MagicMock()
    request.get.return_value.id = "test"
    view = views.ChatAssistantPhoneSocketView(hass, manager)
    ready = asyncio.Event()

    async def block(*_args: object, **_kwargs: object) -> None:
        ready.set()
        await asyncio.Event().wait()

    async def revoke(_request: object) -> None:
        manager.access.allows.return_value = False

    with (
        patch.object(views, "async_get_clientsession") as session,
        patch.object(views.web, "WebSocketResponse") as socket,
    ):
        upstream = MagicMock(close=AsyncMock())
        client = socket.return_value
        client.prepare = AsyncMock()
        client.close = AsyncMock()
        connect = session.return_value.ws_connect = AsyncMock(return_value=upstream)
        if stage == "connect":
            connect.side_effect = block
        elif stage == "prepare":
            client.prepare.side_effect = block
        elif stage == "relay":
            client.__anext__.side_effect = block
            upstream.__anext__.side_effect = block
            client.__aiter__.side_effect = lambda: client
            upstream.__aiter__.side_effect = lambda: upstream
        else:
            client.prepare.side_effect = revoke

        task = asyncio.create_task(view.get(request))
        try:
            if stage == "revoke":
                await task
            else:
                await asyncio.wait_for(ready.wait(), 2)
                await phone.async_stop()
                assert task.done()
            if stage != "connect":
                upstream.close.assert_awaited_once()
            if stage in ("relay", "revoke"):
                client.close.assert_awaited_once()
            if stage == "relay":
                manager.access.async_track_tunnel.return_value.assert_called_once()
            else:
                manager.access.async_track_tunnel.assert_not_called()
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
