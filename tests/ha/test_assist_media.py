from __future__ import annotations

import asyncio
import math
import struct
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID

import pytest

from custom_components.chatassistant import assist_media
from custom_components.chatassistant.telephony import PhoneManager
from homeassistant.core import HomeAssistant


def request(uid: str) -> dict[str, str]:
    return {
        "Event": "UserEvent",
        "UserEvent": "CAAssist",
        "Channel": f"PJSIP/caassist-0000000{uid}",
        "Context": "ca-assist",
        "Exten": "*44",
        "Uniqueid": uid,
    }


@pytest.fixture
def phone(hass: HomeAssistant, socket_enabled: None) -> PhoneManager:
    manager = PhoneManager(hass, MagicMock())
    manager.host = "127.0.0.1"
    manager._ami = MagicMock(connected=True, stop=AsyncMock())
    manager._ami.action = AsyncMock(return_value={"Response": "Success"})
    return manager


async def connect(
    phone: PhoneManager, uid: str
) -> tuple[asyncio.StreamReader, asyncio.StreamWriter, bytes]:
    phone._on_event(request(uid))
    await asyncio.sleep(0)
    fields = phone._ami.action.call_args.args[0]
    assert fields["Action"] == "Setvar"
    assert fields["Channel"] == request(uid)["Channel"]
    assert fields["Variable"] == "CA_MEDIA"
    token, address = fields["Value"].split(",")
    host, port = address.split(":")
    assert host == "127.0.0.1"
    reader, writer = await asyncio.open_connection(host, int(port))
    return reader, writer, b"\x01\x00\x10" + UUID(token).bytes


def tone(hz: int) -> bytes:
    samples = [int(5000 * math.sin(math.tau * hz * i / 8000)) for i in range(160)]
    return b"\x10\x01\x40" + struct.pack("<160h", *samples)


async def test_two_calls_without_cards(phone, caplog) -> None:
    """Two separate test tones, AMI hangup, then entry unload during playback."""
    phone._fire = MagicMock()
    first, a, key_a = await connect(phone, "1")
    second, b, key_b = await connect(phone, "2")
    assert key_a != key_b
    phone._on_event(request("1"))
    phone._on_event(request("3"))
    assert phone._ami.action.call_count == 2
    a.write(key_a[:5])
    b.write(key_b + tone(600))
    assert await second.readexactly(323) == tone(600)
    a.write(key_a[5:] + tone(400))
    assert await first.readexactly(323) == tone(400)
    assert not phone.calls
    phone._fire.assert_not_called()
    phone._on_event({"Event": "Hangup", "Uniqueid": "1"})
    assert await first.read() == b""
    b.write(tone(800))
    assert await second.readexactly(323) == tone(800)
    await phone.async_stop()
    assert await second.read() == b""
    assert not phone._media
    assert str(UUID(bytes=key_a[3:])) not in caplog.text
    for writer in (a, b):
        writer.close()
        await writer.wait_closed()


@pytest.mark.parametrize(
    "reason", ["timeout", "wrong", "header", "oversize", "end", "eof"]
)
async def test_media_cleanup(phone, monkeypatch, reason) -> None:
    if reason == "timeout":
        monkeypatch.setattr(assist_media, "CALL_SECONDS", 0.3)
    reader, writer, key = await connect(phone, "1")
    data = {
        "timeout": key,
        "wrong": key[:3] + bytes(16),
        "header": b"\x10\x00\x00",
        "oversize": key + b"\x10\xff\xfe",
        "end": key + bytes(3),
        "eof": key[:6],
    }
    writer.write(data[reason])
    if reason == "eof":
        writer.write_eof()
    assert await asyncio.wait_for(reader.read(), 2) == b""
    writer.close()
    await writer.wait_closed()
    assert not phone._media


async def test_rejected_action(phone) -> None:
    phone._ami.action.return_value = {"Response": "Error"}
    phone._on_event(request("1"))
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    assert not phone._media


async def test_trunks_cannot_request_media(phone) -> None:
    for trunk in ("fritzbox", "siptrunk2"):
        event = dict(request("1"), Channel=f"PJSIP/{trunk}-0001")
        phone._on_event(event)
        phone._on_event(dict(request("1"), Context="from-fritz"))
    phone._on_event(dict(request("1"), Exten="*43"))
    phone.host = "remote.invalid"
    phone._on_event(request("1"))
    assert not phone._media


async def test_normal_ringing_on_both_lines(phone) -> None:
    for uid, trunk in enumerate(("fritzbox", "siptrunk2"), 1):
        phone._on_event(
            {
                "Event": "UserEvent",
                "UserEvent": "CAIncoming",
                "Channel": f"PJSIP/{trunk}-0001",
                "Line": trunk,
                "Uniqueid": str(uid),
                "Number": "*44",
            }
        )
        assert phone.calls[str(uid)].line == trunk
        assert phone._manager.push.phone_incoming.call_count == uid
    assert not phone._media


async def test_ami_disconnect_during_setup(phone) -> None:
    """Losing AMI also closes the listener before a peer has connected."""
    phone._on_event(request("1"))
    await asyncio.sleep(0)
    value = phone._ami.action.call_args.args[0]["Value"]
    port = int(value.rsplit(":", 1)[1])
    task = phone._media["1"]
    phone._on_ami_state(False)
    await asyncio.gather(task, return_exceptions=True)
    assert not phone._media
    with pytest.raises(ConnectionRefusedError):
        await asyncio.open_connection("127.0.0.1", port)
