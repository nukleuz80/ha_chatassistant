"""Second review of the expired WhatsApp QR code: handshake and history."""
from __future__ import annotations

import asyncio
import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from test_waha_qr_expired import _event, _expired, _module

from custom_components.chatassistant.messenger.base import MessengerError
from custom_components.chatassistant.messenger.whatsapp_waha import WahaWhatsAppModule

WA = "custom_components.chatassistant.messenger.whatsapp_waha"
SCAN = {"status": "SCAN_QR_CODE"}
FAIL = {"status": "FAILED"}


def _calls(mod: WahaWhatsAppModule) -> list[str]:
    request = mod._client.request
    assert isinstance(request, AsyncMock)
    return [f"{c.args[0]} {c.args[1]}" for c in request.await_args_list]


@pytest.mark.parametrize(
    "error",
    [
        TimeoutError(),
        MessengerError("WAHA error 502"),
        json.JSONDecodeError("Expecting value", "{", 1),
        UnicodeDecodeError("utf-8", b"\xf6", 0, 1, "invalid start byte"),
    ],
)
async def test_failed_status_read_keeps_the_connection(error: Exception) -> None:
    """The events still arrive when the status read after the handshake fails."""
    mod, _ = _module()
    mod._client.request = AsyncMock(side_effect=[{"status": "WORKING"}, error])
    listened: list[Any] = []

    async def listen(ws: Any) -> None:
        listened.append(ws)
        mod._stopping = True

    mod._listen = listen  # type: ignore[method-assign]
    with (
        patch(f"{WA}.async_get_clientsession") as session,
        patch(f"{WA}.asyncio.sleep", AsyncMock()),
    ):
        session.return_value.ws_connect.return_value.__aenter__.return_value = (
            MagicMock()
        )
        await mod._run()
    assert len(listened) == 1


async def test_reconnect_keeps_the_shown_code() -> None:
    """A session answer with the code does not forget the code on screen."""
    mod, _ = _module()
    await _event(mod, "SCAN_QR_CODE")
    mod._client.request = AsyncMock(side_effect=[SCAN])
    await mod._ensure_session()
    await _event(mod, "FAILED")
    assert mod.error == "qr_expired"
    mod._client.request = AsyncMock(side_effect=[FAIL])
    await mod._ensure_session()
    assert _calls(mod) == ["GET /api/sessions/default"]


async def test_session_answer_alone_proves_no_code() -> None:
    """Without an event or an own start, a session answer shows no code."""
    mod, _ = _module()
    mod._client.request = AsyncMock(side_effect=[SCAN])
    await mod._ensure_session()
    await _event(mod, "FAILED")
    assert mod.error == "failed"


async def test_working_restart_answer_without_account_means_linked() -> None:
    """WORKING in the restart answer links the account, also without me."""
    mod, _ = _module()
    mod._client.request = AsyncMock(side_effect=[FAIL, {"status": "WORKING"}, SCAN])
    await mod._ensure_session()
    await _event(mod, "FAILED")
    assert mod.error == "failed"
    with pytest.raises(MessengerError):
        await mod.async_restart_pairing()


async def test_new_code_during_the_button_is_kept() -> None:
    """A code read after the handshake wins over the slower restart answer."""
    mod = _expired()
    sent, finish = asyncio.Event(), asyncio.Event()

    async def request(_method: str, _path: str) -> dict[str, Any]:
        sent.set()
        await finish.wait()
        return {"status": "STARTING"}

    mod._client.request = AsyncMock(side_effect=request)
    task = asyncio.create_task(mod.async_restart_pairing())
    await sent.wait()
    mod._apply_info(SCAN, mod._status_epoch)
    finish.set()
    await task
    assert (mod.status, mod.error) == ("pairing", None)


async def test_old_status_during_the_button_is_dropped() -> None:
    """Any other session answer during the button still waits for it."""
    mod = _expired()
    sent, finish = asyncio.Event(), asyncio.Event()

    async def request(_method: str, _path: str) -> dict[str, Any]:
        sent.set()
        await finish.wait()
        return SCAN

    mod._client.request = AsyncMock(side_effect=request)
    task = asyncio.create_task(mod.async_restart_pairing())
    await sent.wait()
    mod._apply_info({"status": "STOPPED"}, mod._status_epoch)
    assert mod.status == "starting"
    finish.set()
    await task
    assert mod.status == "pairing"


@pytest.mark.parametrize(
    ("history", "expected"),
    [
        (["SCAN_QR_CODE", "STARTING", "FAILED"], "failed"),
        (["STARTING", "SCAN_QR_CODE", "FAILED"], "qr_expired"),
    ],
)
async def test_history_decides_about_the_shown_code(
    history: list[str], expected: str
) -> None:
    """WAHA's history names the state right before FAILED."""
    mod, _ = _module()
    await _event(mod, "SCAN_QR_CODE")
    await _event(mod, "FAILED", statuses=[{"status": s} for s in history])
    assert mod.error == expected
