"""Scheduled messages whose send result is unknown are not sent again by themselves."""

from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import MagicMock, patch

import aiohttp
import pytest
from test_live_scheduled import RETRY_DELAY, _prepare, _tick

from custom_components.chatassistant.messenger.base import (
    MessengerError,
    MessengerSendUnconfirmedError,
)
from custom_components.chatassistant.runtime_data import require_runtime_data
from custom_components.chatassistant.scheduled import MAX_TRIES, UNCLEAR, _unclear
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

UNKNOWN_RESULTS = [
    TimeoutError(),
    MessengerSendUnconfirmedError("Signal gateway sent no valid answer"),
    aiohttp.ServerDisconnectedError(),
    ConnectionResetError(),
    aiohttp.ClientPayloadError("cut"),
]
NOT_SENT = [
    MessengerError("not connected"),
    ConnectionRefusedError(),
    aiohttp.ConnectionTimeoutError(),
]


@pytest.mark.parametrize("err", UNKNOWN_RESULTS, ids=lambda e: type(e).__name__)
def test_unknown_results_are_unclear(err: Exception) -> None:
    """The message may have arrived."""
    assert _unclear(err)


@pytest.mark.parametrize("err", NOT_SENT, ids=lambda e: type(e).__name__)
def test_refusals_before_sending_are_retried(err: Exception) -> None:
    """Nothing went out, so trying again cannot duplicate it."""
    assert not _unclear(err)


def test_connector_error_is_retried() -> None:
    """A gateway that cannot be reached got nothing."""
    err = aiohttp.ClientConnectorError(MagicMock(), OSError(111, "refused"))
    assert not _unclear(err)


@pytest.mark.parametrize("err", UNKNOWN_RESULTS, ids=lambda e: type(e).__name__)
async def test_unknown_result_is_not_sent_again(
    hass: HomeAssistant, hass_ws_client: Any, freezer: Any, err: Exception
) -> None:
    """One attempt, then the message waits as unclear for the user."""
    module, ws = await _prepare(hass, hass_ws_client)
    scheduled = require_runtime_data(hass).scheduled
    calls = 0

    async def fail(*_args: Any) -> dict[str, Any]:
        nonlocal calls
        calls += 1
        raise err

    with patch.object(module, "async_send_text", side_effect=fail):
        scheduled.add("fake", "c1", "chat", "test", dt_util.utcnow(), None)
        await _tick(hass, freezer, 1)
        for _ in range(MAX_TRIES):
            await _tick(hass, freezer, RETRY_DELAY + 1)
    assert calls == 1
    items = (await ws.cmd("chatassistant/messenger/scheduled"))["result"]["items"]
    assert len(items) == 1
    assert items[0]["status"] == "failed" and items[0]["error"] == UNCLEAR
    assert "attempt" not in items[0] and "retry_at" not in items[0]
    notes = hass.data.get("persistent_notification") or {}
    texts = [str(n.get("message")) for n in notes.values()]
    assert any(text.startswith("It is unclear") for text in texts)

    # The user decides: send now goes out once
    sent = await scheduled.async_send_now(items[0]["id"])
    assert sent["status"] == "sent"
    assert module.sent == [("c1", "test")]


async def test_refused_send_is_still_retried(
    hass: HomeAssistant, hass_ws_client: Any, freezer: Any
) -> None:
    """A connection that never came up is tried again later."""
    module, _ = await _prepare(hass, hass_ws_client)
    scheduled = require_runtime_data(hass).scheduled
    with patch.object(
        module, "async_send_text", side_effect=ConnectionRefusedError()
    ):
        scheduled.add("fake", "c1", "chat", "test", dt_util.utcnow(), None)
        await _tick(hass, freezer, 1)
    item = scheduled.items()[0]
    assert item["status"] == "pending" and item["tries"] == 1
    assert "attempt" not in item
    await _tick(hass, freezer, RETRY_DELAY + 1)
    assert module.sent == [("c1", "test")]


async def test_unload_during_send_is_not_sent_again(
    hass: HomeAssistant, hass_ws_client: Any, freezer: Any
) -> None:
    """A reload after an interrupted send must not send a second copy."""
    module, _ = await _prepare(hass, hass_ws_client)
    scheduled = require_runtime_data(hass).scheduled
    started = asyncio.Event()

    async def hang(*_args: Any) -> dict[str, Any]:
        started.set()
        await asyncio.Event().wait()
        raise AssertionError

    with patch.object(module, "async_send_text", side_effect=hang):
        scheduled.add("fake", "c1", "chat", "test", dt_util.utcnow(), None)
        scheduled._fire(dt_util.utcnow())
        await asyncio.wait_for(started.wait(), 5)
        scheduled.async_stop()
        await hass.async_block_till_done()
    await scheduled.async_start()
    await _tick(hass, freezer, RETRY_DELAY + 1)
    assert module.sent == []
    item = scheduled.items()[0]
    assert item["status"] == "failed" and item["error"] == UNCLEAR


async def test_crash_during_send_is_unclear_after_start(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    hass_ws_client: Any,
    freezer: Any,
) -> None:
    """A stored attempt without a result means the message may have arrived."""
    now = dt_util.utcnow().timestamp()
    base = {
        "module": "fake", "chat_id": "c1", "chat_name": "chat", "created": now - 60,
        "user_id": None, "status": "pending", "tries": 0, "error": None,
        "finished": None, "due": now - 30,
    }
    hass_storage["chatassistant.scheduled"] = {
        "version": 1,
        "key": "chatassistant.scheduled",
        "data": {"items": [
            {**base, "id": "crash", "text": "Vielleicht", "attempt": now - 29},
            {**base, "id": "clean", "text": "Sicher"},
        ]},
    }
    module, _ = await _prepare(hass, hass_ws_client)
    await _tick(hass, freezer, 2)
    assert module.sent == [("c1", "Sicher")]
    item = require_runtime_data(hass).scheduled.items()[0]
    assert item["id"] == "crash"
    assert item["status"] == "failed" and item["error"] == UNCLEAR


async def test_attempt_is_stored_before_the_send(
    hass: HomeAssistant, hass_ws_client: Any, freezer: Any
) -> None:
    """The marker reaches the store while the send is still running."""
    module, _ = await _prepare(hass, hass_ws_client)
    scheduled = require_runtime_data(hass).scheduled
    seen: list[Any] = []

    async def look(chat_id: str, text: str, _reply: Any = None) -> dict[str, Any]:
        seen.append(scheduled._items[0].get("attempt"))
        return {"id": 1, "chat_id": chat_id, "text": text}

    with patch.object(module, "async_send_text", side_effect=look):
        scheduled.add("fake", "c1", "chat", "test", dt_util.utcnow(), None)
        await _tick(hass, freezer, 1)
    assert seen and seen[0] is not None
    assert scheduled.items() == []
