"""Unit tests for NotifyChannelsMixin (notify_channels.py)."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from custom_components.chatassistant.notify_channels import NotifyChannelsMixin
import pytest


class _DummyNotify(NotifyChannelsMixin):
    def __init__(self) -> None:
        self.hass = MagicMock()
        self.hass.bus.async_listen = MagicMock(side_effect=lambda *a: MagicMock())
        self.hass.bus.async_fire = MagicMock()
        self.hass.services.async_call = AsyncMock()
        self.telegram_enabled = True
        self.telegram_chat_id = "12345"
        self.telegram_allowed_ids = {"12345"}
        self.telegram_send_snapshot = True
        self.whatsapp_enabled = True
        self.whatsapp_notify_service = "notify.whatsapp"
        self.whatsapp_recipient = "15550000001"
        self.whatsapp_send_snapshot = True
        self.signal_enabled = True
        self.signal_notify_service = "notify.signal"
        self.signal_recipient = "+15550000001"
        self.signal_send_snapshot = True
        self.generic_notify_enabled = False
        self._telegram_unsub = []
        self._whatsapp_unsub = []
        self._signal_unsub = []
        self._generic_unsub = []
        self._stations = {
            "st1": SimpleNamespace(station_id="st1", is_remote=False),
            "rem1": SimpleNamespace(station_id="rem1", is_remote=True),
        }
        self._sessions = {"c1": SimpleNamespace(caller_id="c1")}
        self.send_to_station = MagicMock()
        self.end_call = MagicMock()


def test_listener_setup_and_cleanup() -> None:
    """Test setup re-registers cleanly and unsubscribes previous listeners."""
    nc = _DummyNotify()
    nc._setup_telegram_listeners()
    assert len(nc._telegram_unsub) == 2
    first_unsubs = list(nc._telegram_unsub)

    # Re-running setup unsubscribes old listeners first (no listener leaks)
    nc._setup_telegram_listeners()
    for unsub in first_unsubs:
        unsub.assert_called_once()


@pytest.mark.asyncio
async def test_telegram_text_and_callback_authorization() -> None:
    """Test Telegram incoming allowlist and /ca_door verification."""
    nc = _DummyNotify()

    # Unauthorized chat_id is ignored
    await nc._async_handle_telegram_text(
        SimpleNamespace(data={"chat_id": "99999", "text": "intruder", "from_first": "X"})
    )
    nc.send_to_station.assert_not_called()

    # Authorized chat_id broadcasts to local stations only
    await nc._async_handle_telegram_text(
        SimpleNamespace(data={"chat_id": "12345", "text": "Hello", "from_first": "Alice"})
    )
    nc.send_to_station.assert_called_once()
    assert nc.send_to_station.call_args.args[0] == "st1"

    # /ca_door without configured telegram_chat_id must be rejected
    nc.telegram_chat_id = ""
    await nc._async_handle_telegram_callback(
        SimpleNamespace(data={"data": "/ca_door", "chat_id": "12345", "id": "q1"})
    )
    nc.hass.bus.async_fire.assert_not_called()

    # /ca_door with configured telegram_chat_id fires event
    nc.telegram_chat_id = "12345"
    await nc._async_handle_telegram_callback(
        SimpleNamespace(data={"data": "/ca_door", "chat_id": "12345", "id": "q2"})
    )
    nc.hass.bus.async_fire.assert_called_once()

    # /ca_end ends active calls
    await nc._async_handle_telegram_callback(
        SimpleNamespace(data={"data": "/ca_end", "chat_id": "12345", "id": "q3"})
    )
    nc.end_call.assert_called_once_with("c1", reason="telegram")


@pytest.mark.asyncio
async def test_outgoing_dispatch_and_service_error_resilience() -> None:
    """Test outgoing Telegram/WhatsApp/Signal dispatch and error resilience."""
    nc = _DummyNotify()
    await nc.async_send_telegram_message("Hi", "Alice")
    await nc.async_send_whatsapp_message("Hi", "Alice")
    await nc.async_send_signal_message("Hi", "Alice")
    assert nc.hass.services.async_call.await_count == 3

    # Service errors are caught and do not crash caller
    nc.hass.services.async_call = AsyncMock(side_effect=RuntimeError("boom"))
    await nc.async_send_telegram_message("Hi")
    await nc.async_send_whatsapp_snapshot("/tmp/a.jpg")
    await nc.async_send_signal_snapshot("/tmp/a.jpg")
