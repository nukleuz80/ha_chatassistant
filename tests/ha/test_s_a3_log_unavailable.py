"""Tests for S-A3: log once when an external service becomes unavailable and recovers."""

from __future__ import annotations

import logging
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from custom_components.chatassistant.messenger import MessengerHub
from custom_components.chatassistant.messenger.base import (
    STATUS_CONNECTED,
    STATUS_ERROR,
    MessengerModule,
)
from custom_components.chatassistant.session_manager import SessionManager
from custom_components.chatassistant.telephony import PhoneManager
from homeassistant.core import HomeAssistant


class _DummyModule(MessengerModule):
    name = "Dummy"

    def __init__(self, key: str) -> None:
        self.key = key
        super().__init__()

    async def async_start(self) -> None:
        return None

    async def async_stop(self) -> None:
        return None

    async def async_list_chats(self, limit: int) -> list[dict[str, Any]]:
        return []

    async def async_get_messages(
        self, chat_id: str, limit: int, before: int | str | None
    ) -> list[dict[str, Any]]:
        return []

    async def async_send_text(
        self, chat_id: str, text: str, reply_to: str | None = None
    ) -> dict[str, Any]:
        return {}

    async def async_get_media(
        self, chat_id: str, message_id: str
    ) -> tuple[bytes, str, str]:
        return b"", "application/octet-stream", "file"

    async def async_mark_read(self, chat_id: str) -> None:
        return None


async def test_messenger_modules_log_once_and_redact(
    hass: HomeAssistant, caplog: Any
) -> None:
    """Three consecutive errors produce one INFO log; recovery produces one INFO log; secrets redacted."""
    hub = MessengerHub(hass)
    for mod_key in ("whatsapp", "telegram", "matrix", "discord", "signal"):
        hub.modules[mod_key] = _DummyModule(mod_key)

    caplog.set_level(logging.INFO)
    for mod_key in ("whatsapp", "telegram", "matrix", "discord", "signal"):
        secret_err = f"https://admin:supersecret99@gw.local/api?token=tok_{mod_key}_12345"
        for _ in range(3):
            hub.emit(
                {"type": "status", "key": mod_key, "status": STATUS_ERROR, "error": secret_err}
            )
        down_logs = [
            r
            for r in caplog.records
            if r.levelno == logging.INFO and f"Messenger {mod_key} is unavailable" in r.message
        ]
        assert len(down_logs) == 1
        assert "supersecret99" not in down_logs[0].message

        hub.emit({"type": "status", "key": mod_key, "status": STATUS_CONNECTED})
        up_logs = [
            r
            for r in caplog.records
            if r.levelno == logging.INFO and f"Messenger {mod_key} is back online" in r.message
        ]
        assert len(up_logs) == 1


async def test_telephony_and_friends_log_once(
    hass: HomeAssistant, caplog: Any
) -> None:
    """Telephony/FRITZ!Box and Friend pings log once per outage and once on recovery."""
    caplog.set_level(logging.INFO)

    tel = PhoneManager(hass, MagicMock())
    tel.enabled = True
    tel._ami = SimpleNamespace(error="ami_unreachable")  # type: ignore[assignment]
    tel._ami_down_since = 0.0
    tel._ami_issue_active = True  # skip repair issue timer in unit test
    for _ in range(3):
        tel._on_ami_state(False)
    tel._on_ami_state(True)

    tel_down = [
        r
        for r in caplog.records
        if r.levelno == logging.INFO and "Telephony/FRITZ!Box is unavailable" in r.message
    ]
    tel_up = [
        r
        for r in caplog.records
        if r.levelno == logging.INFO and "Telephony/FRITZ!Box is back online" in r.message
    ]
    assert len(tel_down) == 1
    assert len(tel_up) == 1

    mgr = SessionManager(hass)
    friend = SimpleNamespace(
        friend_id="f1",
        station_id="friend_f1",
        name="Oma",
        kind="ha",
        url="https://oma.example",
        secret="s" * 40,
        owner=None,
    )
    mgr.friends.friends["f1"] = friend  # type: ignore[assignment]
    mgr._stations["friend_f1"] = SimpleNamespace(
        online=True,
        availability="online",
        last_seen=0.0,
        version=None,
        protocol=None,
        min_protocol=None,
        features=None,
    )
    mgr._async_post_remote = AsyncMock(return_value=None)  # type: ignore[method-assign]
    for _ in range(3):
        await mgr._async_ping_friends()

    mgr._async_post_remote = AsyncMock(return_value={"status": "ok"})  # type: ignore[method-assign]
    await mgr._async_ping_friends()

    fr_down = [
        r
        for r in caplog.records
        if r.levelno == logging.INFO and "Friend Oma is unavailable" in r.message
    ]
    fr_up = [
        r
        for r in caplog.records
        if r.levelno == logging.INFO and "Friend Oma is back online" in r.message
    ]
    assert len(fr_down) == 1
    assert len(fr_up) == 1
