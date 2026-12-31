"""Signal stopped while loading its history or while writing a sent file."""

from __future__ import annotations

import asyncio
from pathlib import Path
import threading
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from test_messenger_signal import PHONE_ALICE, UUID_BOB

from custom_components.chatassistant.messenger import MessengerHub, signal_cli
from custom_components.chatassistant.messenger.base import (
    MessengerSendUnconfirmedError,
    OutgoingMedia,
)
from homeassistant.core import HomeAssistant

PEER = f"u:{UUID_BOB}"
FILE = OutgoingMedia(b"first", "t.txt", "text/plain", "document")
STAMP = 1700000000000


def _module(
    hass: HomeAssistant, tmp_path: Path, mp: pytest.MonkeyPatch, hub: Any = None
) -> signal_cli.SignalModule:
    if hub is None:
        hub = MagicMock()
        hub.is_deleted.return_value = False
    mod = signal_cli.SignalModule(hass, hub, "http://example.invalid", PHONE_ALICE)
    mod.status = "connected"
    mod.account = PHONE_ALICE
    mp.setattr(mod, "_media_dir", lambda: tmp_path)
    return mod


def _stored_chats(hass_storage: dict[str, Any]) -> dict[str, Any]:
    chats: dict[str, Any] = hass_storage[signal_cli.SIGNAL_HISTORY_STORE_KEY]["data"][
        "chats"
    ]
    return chats


async def _started(
    hass: HomeAssistant, tmp_path: Path, mp: pytest.MonkeyPatch
) -> signal_cli.SignalModule:
    mod = _module(hass, tmp_path, mp)
    with patch.object(mod, "_run", AsyncMock()):
        await mod.async_start()
    # As after the receive loop bound the only account
    await mod._async_open_history(signal_cli.SIGNAL_HISTORY_STORE_KEY)
    mod.status = "connected"
    return mod


async def test_stop_while_loading_keeps_the_history(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A start cancelled during the history load must not save an empty one."""
    first = await _started(hass, tmp_path, monkeypatch)
    first._client.request = AsyncMock(return_value=[{"timestamp": str(STAMP)}])
    await first.async_send_text(PEER, "before")
    await first.async_stop()
    assert PEER in _stored_chats(hass_storage)

    hub = MessengerHub(hass)
    mod = _module(hass, tmp_path, monkeypatch, hub)
    hub.modules[signal_cli.KEY] = mod
    loading = asyncio.Event()

    async def load(*_args: Any) -> None:
        loading.set()
        await asyncio.Event().wait()

    with patch.object(type(mod._store), "async_load", load):
        task = asyncio.create_task(hub._async_start_module(mod))
        hub._start_tasks.add(task)
        await asyncio.wait_for(loading.wait(), 20)
        await hub.async_stop()
    assert PEER in _stored_chats(hass_storage)


async def test_stop_waits_for_a_confirmed_file(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A file Signal already took reaches disk and history before the save."""
    mod = await _started(hass, tmp_path, monkeypatch)
    mod._client.request = AsyncMock(return_value=[{"timestamp": str(STAMP)}])
    write = mod._write_sent
    writing, release = asyncio.Event(), threading.Event()

    def slow_write(ts: int, data: bytes) -> None:
        hass.loop.call_soon_threadsafe(writing.set)
        assert release.wait(20)
        write(ts, data)

    monkeypatch.setattr(mod, "_write_sent", slow_write)
    send = asyncio.create_task(mod.async_send_media(PEER, FILE, "late"))
    await asyncio.wait_for(writing.wait(), 20)
    stop = asyncio.create_task(mod.async_stop())
    await asyncio.sleep(0.05)
    assert not stop.done()
    release.set()
    sent = await asyncio.wait_for(send, 20)
    await asyncio.wait_for(stop, 20)
    assert sent["id"] == str(STAMP)
    assert (tmp_path / str(STAMP)).read_bytes() == b"first"
    stored = _stored_chats(hass_storage)[PEER]["messages"]
    assert [m["text"] for m in stored] == ["late"]
    assert not mod._settling


async def test_stop_does_not_hang_on_a_stuck_file(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A write that never ends only delays the stop briefly."""
    monkeypatch.setattr(signal_cli, "SETTLE_TIMEOUT", 0.05)
    mod = await _started(hass, tmp_path, monkeypatch)
    mod._client.request = AsyncMock(return_value=[{"timestamp": str(STAMP)}])
    writing, release = asyncio.Event(), threading.Event()

    def stuck_write(_ts: int, _data: bytes) -> None:
        hass.loop.call_soon_threadsafe(writing.set)
        assert release.wait(20)

    monkeypatch.setattr(mod, "_write_sent", stuck_write)
    send = asyncio.create_task(mod.async_send_media(PEER, FILE, "stuck"))
    await asyncio.wait_for(writing.wait(), 20)
    await asyncio.wait_for(mod.async_stop(), 5)
    assert _stored_chats(hass_storage) == {}
    release.set()
    await asyncio.wait_for(send, 20)
    assert not mod._settling


@pytest.mark.parametrize(
    "answer",
    [
        "<html>login</html>",
        [{"timestamp": str(STAMP), "errors": {"recipients": [{"reason": "x"}]}}],
    ],
)
async def test_unclear_answers_say_so(
    hass: HomeAssistant,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    answer: object,
) -> None:
    """Answers after the gateway took the message are marked as unconfirmed."""
    mod = await _started(hass, tmp_path, monkeypatch)
    mod._client.request = AsyncMock(return_value=answer)
    with pytest.raises(MessengerSendUnconfirmedError):
        await mod.async_send_media(PEER, FILE, "caption")
    assert not mod._settling
    await mod.async_stop()
