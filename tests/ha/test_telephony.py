"""Unit tests for the telephony (AMI / SIP) module."""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

from custom_components.chatassistant.telephony import (
    AmiClient,
    PhoneCall,
    PhoneManager,
    _infer_line_label,
    _normalize_line_id,
    clean_number,
    sip_password,
)
import pytest


def _make_phone_manager() -> tuple[PhoneManager, MagicMock, MagicMock]:
    hass = MagicMock()
    manager = MagicMock()
    manager.get_station.return_value = MagicMock(
        station_id="st1", label="Kitchen", is_remote=False
    )
    manager._stations = {"st1": manager.get_station.return_value}
    manager.find_station_by_token.return_value = None
    pm = PhoneManager(hass, manager)
    return pm, hass, manager


def test_clean_number_lines_and_sip_password() -> None:
    """Test phone number cleaning, line normalization, and SIP password derivation."""
    assert clean_number("  +491701234  ") == "+491701234"
    assert clean_number(None) == ""
    assert _normalize_line_id("PJSIP/fritzbox_main") == "line1"
    assert _normalize_line_id("  ") == "line1"
    assert _infer_line_label("fritzbox_2") == "SIP"
    assert _infer_line_label("sip", "sip:user@pbx.example.org") == "pbx.example.org"

    pw1 = sip_password("secret-token")
    pw2 = sip_password("secret-token")
    assert pw1 == pw2
    assert len(pw1) >= 16


def test_ami_encode_and_call_lifecycle() -> None:
    """Test AMI packet encoding and incoming/answered/hangup call events."""
    raw = AmiClient._encode({"Action": "Ping", "ActionID": "1"})
    assert b"Action: Ping\r\n" in raw
    assert raw.endswith(b"\r\n\r\n")

    pm, _, _manager = _make_phone_manager()
    pm.enabled = True
    pm._set_registered(True)

    # Incoming ringing event via UserEvent CAIncoming
    pm._on_event(
        {
            "Event": "UserEvent",
            "UserEvent": "CAIncoming",
            "Channel": "PJSIP/fritzbox-0001",
            "Uniqueid": "u-1",
            "Number": "+15550000001",
            "Name": "Alice",
            "Line": "fritzbox",
        }
    )
    assert "u-1" in pm.calls
    assert pm.calls["u-1"].number == "+15550000001"

    call = pm.calls["u-1"]
    assert isinstance(call, PhoneCall)
    assert "Alice" in call.label

    # Answered
    pm._on_event(
        {
            "Event": "Newstate",
            "Channel": "PJSIP/fritzbox-0001",
            "Uniqueid": "u-1",
            "ChannelState": "6",
        }
    )
    assert call.answered is not None

    # Hangup moves call to recent and allows transcript matching
    pm._on_event({"Event": "Hangup", "Uniqueid": "u-1", "Cause": "16"})
    assert "u-1" not in pm.calls
    matched = pm.find_call_for_transcript(
        station_id=call.station_id,
        number="+15550000001",
        direction="in",
        started=call.started * 1000,
    )
    assert matched is call
    pm.attach_transcript(call, "summary.txt", 3)
    assert call.transcript_filename == "summary.txt"
    assert call.transcript_lines == 3


def test_registration_and_malformed_events() -> None:
    """Test registration state updates and resilience to incomplete events."""
    pm, _, _ = _make_phone_manager()
    pm._on_event({})
    pm._on_event({"Event": "Registry", "Status": "Registered", "Username": "fritzbox"})
    assert pm.registered is True
    pm._on_event({"Event": "Registry", "Status": "Rejected", "Username": "fritzbox"})
    assert pm.registered is False


@pytest.mark.asyncio
async def test_async_hangup_and_transfer_errors() -> None:
    """Test error paths and mocked AMI actions for hangup and transfer."""
    pm, _, _ = _make_phone_manager()
    assert await pm.async_hangup("missing") is False
    assert await pm.async_transfer("st1", "Kitchen", "st2", "Hall") == (
        False,
        "phone_offline",
    )

    pm._ami = MagicMock()
    pm._ami.connected = True
    assert await pm.async_transfer("st1", "Kitchen", "st2", "Hall") == (
        False,
        "no_active_call",
    )

    call = PhoneCall(
        key="k1",
        channel="PJSIP/100-1",
        direction="in",
        number="+15550000001",
        name="Alice",
        started=1000.0,
        station_id="st1",
    )
    pm.calls["k1"] = call
    pm._ami.action = AsyncMock(return_value={"Response": "Success"})
    assert await pm.async_hangup("k1") is True
    pm._ami.action.assert_awaited_once()
