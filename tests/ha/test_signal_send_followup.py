"""Signal sends after review of PR #729: no second copy, no lost entry."""

from __future__ import annotations

import asyncio
from collections.abc import Coroutine
from pathlib import Path
import socket
import threading
import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from aiohttp import web
from aiohttp.test_utils import TestServer
import pytest
from test_signal_stop_windows import FILE, PEER, STAMP, _started, _stored_chats

from custom_components.chatassistant.messenger import signal_cli
from custom_components.chatassistant.messenger.base import (
    MessengerError,
    MessengerSendUnconfirmedError,
    OutgoingMedia,
)
from custom_components.chatassistant.messenger.bridge import FamilyBridge
from homeassistant.core import HomeAssistant

GROUP = "g:" + "01" * 32
# Local test gateways only
pytestmark = pytest.mark.usefixtures("socket_enabled")


def _mirror(
    mod: signal_cli.SignalModule, mp: pytest.MonkeyPatch
) -> tuple[FamilyBridge, Coroutine[Any, Any, None]]:
    """A family group that mirrors a photo with caption into Signal."""
    hub = mod._hub
    hub.get.return_value = mod
    hub.modules = {"signal": mod}
    hub.async_get_media = AsyncMock(return_value=(b"photo", "image/jpeg"))
    bridge = FamilyBridge(mod.hass, hub)
    mp.setattr(bridge, "_label", AsyncMock(return_value="[Photo]"))
    source = {"module": "telegram", "chat_id": "origin", "state": "active"}
    target = {"module": "signal", "chat_id": PEER, "state": "active"}
    group = {"id": "1", "members": [source, target]}
    bridge.bridges["1"] = group
    job = bridge._async_mirror(
        group, source, [target], {"id": "1", "media": "photo", "text": "caption"}
    )
    return bridge, job


def _gateway(seen: list[tuple[bool, str]], mode: str) -> TestServer:
    async def send(request: web.Request) -> web.StreamResponse:
        body = await request.json()
        seen.append((bool(body.get("base64_attachments")), body["message"]))
        if len(seen) == 1 and mode == "drop":
            # Signal got the request, the answer never arrives
            assert request.transport is not None
            request.transport.close()
        return web.json_response([{"timestamp": str(STAMP)}], status=201)

    app = web.Application()
    app.router.add_post("/v2/send", send)
    return TestServer(app)


@pytest.mark.parametrize("mode", ["ok", "drop", "disk"])
async def test_bridge_sends_the_caption_once(
    hass: HomeAssistant,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    mode: str,
) -> None:
    """A lost answer or a local write error after the send: no text copy."""
    mod = await _started(hass, tmp_path, monkeypatch)
    if mode == "disk":
        monkeypatch.setattr(
            mod, "_write_sent", MagicMock(side_effect=OSError("disk full"))
        )
    seen: list[tuple[bool, str]] = []
    async with _gateway(seen, mode) as server:
        mod._client.url = str(server.make_url("/")).rstrip("/")
        _bridge, job = _mirror(mod, monkeypatch)
        await job
    assert seen == [(True, "caption")]
    if mode == "disk":
        # Sent anyway: kept in the history, only without the local file
        message = mod._chats[PEER]["messages"][0]
        assert (message["text"], message["att"]) == ("caption", None)
    await mod.async_stop()


async def test_unreachable_gateway_stays_a_plain_error(
    hass: HomeAssistant, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Without any connection nothing went out: the caller may send again."""
    mod = await _started(hass, tmp_path, monkeypatch)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    mod._client.url = f"http://127.0.0.1:{port}"
    with pytest.raises(MessengerError) as err:
        await mod._client.request("POST", "/v2/send", json_body={}, send=True)
    assert not isinstance(err.value, MessengerSendUnconfirmedError)
    await mod.async_stop()


async def test_lost_answer_of_an_edit_or_read_stays_a_plain_error(
    hass: HomeAssistant, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Only sends know the unconfirmed state; other calls keep their error."""
    mod = await _started(hass, tmp_path, monkeypatch)
    seen: list[tuple[bool, str]] = []
    async with _gateway(seen, "drop") as server:
        mod._client.url = str(server.make_url("/")).rstrip("/")
        with pytest.raises(MessengerError) as err:
            await mod._client.request("POST", "/v2/send", json_body={"message": "x"})
        assert not isinstance(err.value, MessengerSendUnconfirmedError)
        with pytest.raises(MessengerSendUnconfirmedError):
            seen.clear()
            await mod._client.request(
                "POST", "/v2/send", json_body={"message": "x"}, send=True
            )
    await mod.async_stop()


async def test_send_timeout_is_unconfirmed(
    hass: HomeAssistant, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A send whose answer takes too long may still have reached Signal."""
    mod = await _started(hass, tmp_path, monkeypatch)

    async def slow(request: web.Request) -> web.StreamResponse:
        await asyncio.sleep(5)
        return web.json_response([], status=201)

    app = web.Application()
    app.router.add_post("/v2/send", slow)
    async with TestServer(app) as server:
        mod._client.url = str(server.make_url("/")).rstrip("/")
        with pytest.raises(MessengerSendUnconfirmedError):
            await mod._client.request(
                "POST", "/v2/send", json_body={}, timeout=0.2, send=True
            )
        with pytest.raises(MessengerError) as err:
            await mod._client.request("POST", "/v2/send", json_body={}, timeout=0.2)
        assert not isinstance(err.value, MessengerSendUnconfirmedError)
    await mod.async_stop()


async def test_bridge_unload_keeps_the_sent_photo_in_the_history(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The bridge is cancelled while the file is written: entry survives reload."""
    mod = await _started(hass, tmp_path, monkeypatch)
    mod._client.request = AsyncMock(return_value=[{"timestamp": str(STAMP)}])
    writing, release = asyncio.Event(), threading.Event()
    real_write = mod._write_sent

    def write(ts: int, data: bytes) -> str:
        hass.loop.call_soon_threadsafe(writing.set)
        assert release.wait(20)
        return real_write(ts, data)

    monkeypatch.setattr(mod, "_write_sent", write)
    bridge, job = _mirror(mod, monkeypatch)
    bridge._run(job)
    send = next(iter(bridge._tasks))
    try:
        await asyncio.wait_for(writing.wait(), 5)
        bridge.async_stop()
        hass.loop.call_later(0.05, release.set)
        await asyncio.wait_for(mod.async_stop(), 15)
    finally:
        release.set()
    await asyncio.gather(send, return_exceptions=True)
    assert send.cancelled()
    assert (tmp_path / str(STAMP)).read_bytes() == b"photo"
    stored = _stored_chats(hass_storage)[PEER]["messages"]
    assert [(m["text"], m["att"]["id"]) for m in stored] == [
        ("caption", f"local:{STAMP}")
    ]
    reloaded = await _started(hass, tmp_path, monkeypatch)
    assert [m["text"] for m in reloaded._chats[PEER]["messages"]] == ["caption"]
    await reloaded.async_stop()


@pytest.mark.parametrize(
    "answer",
    [None, [], {"error": "unauthorized"}, [{"timestamp": "0"}], [{"timestamp": "²"}]],
)
async def test_edit_without_a_confirmed_timestamp_is_not_saved(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    answer: Any,
) -> None:
    """Every successful gateway answer carries the timestamp of the edit."""
    mod = await _started(hass, tmp_path, monkeypatch)
    mod.capabilities |= {"edit"}
    ts = int(time.time() * 1000) - 5000
    mod._client.request = AsyncMock(return_value=[{"timestamp": str(ts)}])
    await mod.async_send_text(PEER, "before")
    mod._client.request = AsyncMock(return_value=answer)
    with pytest.raises(MessengerSendUnconfirmedError):
        await mod.async_edit_message(PEER, str(ts), "after")
    mod._hub.emit_edit.assert_not_called()
    await mod.async_stop()
    assert [m["text"] for m in _stored_chats(hass_storage)[PEER]["messages"]] == [
        "before"
    ]


async def test_edit_with_a_timestamp_is_saved(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The gateway's list answer with its timestamp confirms the edit."""
    mod = await _started(hass, tmp_path, monkeypatch)
    mod.capabilities |= {"edit"}
    ts = int(time.time() * 1000) - 5000
    mod._client.request = AsyncMock(return_value=[{"timestamp": str(ts)}])
    await mod.async_send_text(PEER, "before")
    mod._client.request = AsyncMock(return_value=[{"timestamp": str(ts + 1)}])
    await mod.async_edit_message(PEER, str(ts), "after")
    mod._hub.emit_edit.assert_called_once()
    await mod.async_stop()
    assert [m["text"] for m in _stored_chats(hass_storage)[PEER]["messages"]] == [
        "after"
    ]


async def test_fallback_stamps_keep_files_of_two_chats_apart(
    hass: HomeAssistant, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two sends without a timestamp in the same millisecond get two files."""
    mod = await _started(hass, tmp_path, monkeypatch)
    mod._client.request = AsyncMock(return_value=[{"timestamp": "0"}])
    monkeypatch.setattr(signal_cli, "time", SimpleNamespace(time=lambda: STAMP / 1000))
    monkeypatch.setattr(signal_cli, "_last_fallback", [0])
    first = await mod.async_send_media(PEER, FILE, "first")
    second = await mod.async_send_media(
        GROUP, OutgoingMedia(b"second", "t.txt", "text/plain", "document"), "second"
    )
    assert first["id"] != second["id"]
    assert (await mod.async_get_media(PEER, first["id"]))[0] == b"first"
    assert (await mod.async_get_media(GROUP, second["id"]))[0] == b"second"
    await mod.async_stop()


def test_odd_answer_types_stay_messenger_errors() -> None:
    """A non-ASCII digit or an object as reason does not escape as a crash."""
    stamp = signal_cli.sent_timestamp([{"timestamp": "²"}], group=False)
    assert stamp > STAMP
    with pytest.raises(MessengerSendUnconfirmedError, match="UNKNOWN"):
        signal_cli.sent_timestamp(
            [{"timestamp": str(STAMP), "errors": {"recipients": [{"reason": {}}]}}],
            group=False,
        )


async def test_bridge_sends_nothing_to_a_swapped_account(
    hass: HomeAssistant, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An account swapped while the photo is fetched gets no photo and no text."""
    mod = await _started(hass, tmp_path, monkeypatch)
    mod._client.request = AsyncMock(return_value=[{"timestamp": str(STAMP)}])
    newer = MagicMock()
    newer.async_send_media = AsyncMock()
    newer.async_send_text = AsyncMock()
    bridge, job = _mirror(mod, monkeypatch)

    async def fetch(*_args: Any) -> tuple[bytes, str]:
        bridge.hub.modules = {"signal": newer}
        return b"photo", "image/jpeg"

    bridge.hub.async_get_media = fetch
    await job
    mod._client.request.assert_not_called()
    newer.async_send_media.assert_not_called()
    newer.async_send_text.assert_not_called()
    await mod.async_stop()
