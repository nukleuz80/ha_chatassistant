"""Orders of gateway answers around an expired WhatsApp QR code (review)."""
from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from test_waha_qr_expired import _event, _expired, _module

from custom_components.chatassistant.messenger.base import MessengerError
from custom_components.chatassistant.messenger.whatsapp_waha import WahaWhatsAppModule

WA = "custom_components.chatassistant.messenger.whatsapp_waha"
ME = {"id": "synthetic@c.us"}
SCAN = {"status": "SCAN_QR_CODE"}
FAIL = {"status": "FAILED"}
WORK = {"status": "WORKING", "me": ME}


def _calls(mod: WahaWhatsAppModule) -> list[str]:
    request = mod._client.request
    assert isinstance(request, AsyncMock)
    return [f"{c.args[0]} {c.args[1]}" for c in request.await_args_list]


async def test_code_ran_out_before_the_first_answer() -> None:
    """The code was shown, the next session answer says FAILED: no restart."""
    mod, _ = _module()
    await _event(mod, "SCAN_QR_CODE")
    mod._client.request = AsyncMock(side_effect=[FAIL, {}, SCAN])
    await mod._ensure_session()
    assert mod.error == "qr_expired"
    assert _calls(mod) == ["GET /api/sessions/default"]


async def test_gateway_outage_keeps_the_expired_code() -> None:
    """After the gateway is back the code still waits for the button."""
    mod = _expired()
    mod._client.request = AsyncMock(
        side_effect=[MessengerError("offline"), FAIL, {}, SCAN, SCAN]
    )

    async def finish(_ws: Any) -> None:
        mod._stopping = True

    mod._listen = finish  # type: ignore[method-assign]
    with (
        patch(f"{WA}.async_get_clientsession"),
        patch(f"{WA}.asyncio.sleep", AsyncMock()),
    ):
        await mod._run()
    assert all(call.startswith("GET") for call in _calls(mod)), _calls(mod)


async def test_automatic_restart_answer_names_the_account() -> None:
    """An account in the automatic restart answer means linked."""
    mod, _ = _module()
    mod._client.request = AsyncMock(side_effect=[FAIL, WORK, SCAN])
    await mod._ensure_session()
    await _event(mod, "FAILED")
    assert mod._paired
    assert mod.error == "failed"


@pytest.mark.parametrize("success", [True, False])
async def test_session_answer_during_the_button(success: bool) -> None:
    """A session answer while the button's request runs does not decide."""
    mod = _expired()
    sent, finish = asyncio.Event(), asyncio.Event()

    async def request(method: str, _path: str) -> dict[str, Any]:
        if method == "GET":
            return FAIL
        sent.set()
        await finish.wait()
        if not success:
            raise MessengerError("offline")
        return SCAN

    mod._client.request = AsyncMock(side_effect=request)
    task = asyncio.create_task(mod.async_restart_pairing())
    await sent.wait()
    await mod._ensure_session()
    finish.set()
    if success:
        await task
        assert (mod.status, mod.error) == ("pairing", None)
    else:
        with pytest.raises(MessengerError):
            await task
        assert (mod.status, mod.error) == ("error", "qr_expired")


async def test_handshake_answer_during_the_button() -> None:
    """The status read after the handshake does not undo the button."""
    mod = _expired()
    handshake, post, release = asyncio.Event(), asyncio.Event(), asyncio.Event()

    async def open_ws() -> MagicMock:
        handshake.set()
        await post.wait()
        return MagicMock()

    async def request(method: str, _path: str) -> dict[str, Any]:
        if method == "GET":
            return FAIL
        post.set()
        await release.wait()
        raise MessengerError("unavailable")

    async def listen(_ws: Any) -> None:
        release.set()
        await asyncio.Event().wait()

    mod._client.request = AsyncMock(side_effect=request)
    mod._listen = listen  # type: ignore[method-assign]
    with patch(f"{WA}.async_get_clientsession") as session:
        session.return_value.ws_connect.return_value.__aenter__.side_effect = open_ws
        task = asyncio.create_task(mod._run())
        try:
            await asyncio.wait_for(handshake.wait(), 3)
            with pytest.raises(MessengerError):
                await asyncio.wait_for(mod.async_restart_pairing(), 3)
            assert mod.error == "qr_expired"
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
