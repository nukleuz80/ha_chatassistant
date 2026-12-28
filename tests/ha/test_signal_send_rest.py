"""Rare Signal send cases left after PR #729: proxy timeout, file names, edits."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from aiohttp import web
from aiohttp.test_utils import TestServer
import pytest
from test_signal_send_followup import GROUP, _mirror
from test_signal_stop_windows import FILE, PEER, STAMP, _started, _stored_chats

from custom_components.chatassistant.messenger import signal_cli
from custom_components.chatassistant.messenger.base import (
    MessengerError,
    MessengerSendUnconfirmedError,
    OutgoingMedia,
)
from homeassistant.core import HomeAssistant

# Local test gateways only
pytestmark = pytest.mark.usefixtures("socket_enabled")


def _proxy(seen: list[str], status: int) -> TestServer:
    async def send(request: web.Request) -> web.StreamResponse:
        seen.append((await request.json())["message"])
        return web.Response(status=status, text="<html>proxy</html>")

    app = web.Application()
    app.router.add_post("/v2/send", send)
    return TestServer(app)


@pytest.mark.parametrize("status", [502, 504])
async def test_proxy_timeout_sends_the_caption_once(
    hass: HomeAssistant, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, status: int
) -> None:
    """HTTP 502/504 from a proxy: the gateway may have taken the photo."""
    mod = await _started(hass, tmp_path, monkeypatch)
    seen: list[str] = []
    async with _proxy(seen, status) as server:
        mod._client.url = str(server.make_url("/")).rstrip("/")
        _bridge, job = _mirror(mod, monkeypatch)
        await job
        assert seen == ["caption"]
        with pytest.raises(MessengerSendUnconfirmedError):
            await mod._client.request("POST", "/v2/send", json_body={"message": "x"}, send=True)
    await mod.async_stop()


@pytest.mark.parametrize(
    ("status", "send"), [(504, False), (502, False), (500, True), (503, True)]
)
async def test_other_errors_stay_plain(
    hass: HomeAssistant,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    status: int,
    send: bool,
) -> None:
    """Only a send that a proxy lost or gave up on is unconfirmed."""
    mod = await _started(hass, tmp_path, monkeypatch)
    async with _proxy([], status) as server:
        mod._client.url = str(server.make_url("/")).rstrip("/")
        with pytest.raises(MessengerError) as err:
            await mod._client.request(
                "POST", "/v2/send", json_body={"message": "x"}, send=send
            )
    assert not isinstance(err.value, MessengerSendUnconfirmedError)
    await mod.async_stop()


@pytest.mark.parametrize("gateway_first", [True, False])
async def test_gateway_and_fallback_stamp_keep_files_apart(
    hass: HomeAssistant,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    gateway_first: bool,
) -> None:
    """A confirmed and a local stamp of the same millisecond: two files."""
    mod = await _started(hass, tmp_path, monkeypatch)
    monkeypatch.setattr(signal_cli, "time", SimpleNamespace(time=lambda: STAMP / 1000))
    monkeypatch.setattr(signal_cli, "_last_fallback", [0])
    answers = [[{"timestamp": str(STAMP)}], [{"timestamp": "0"}]]
    if not gateway_first:
        answers.reverse()
    mod._client.request = AsyncMock(side_effect=answers)
    first = await mod.async_send_media(PEER, FILE, "first")
    second = await mod.async_send_media(
        GROUP, OutgoingMedia(b"second", "t.txt", "text/plain", "document"), "second"
    )
    assert (await mod.async_get_media(PEER, first["id"]))[0] == b"first"
    assert (await mod.async_get_media(GROUP, second["id"]))[0] == b"second"
    # Deleting the second message removes its own file only
    att = mod._chats[GROUP]["messages"][-1]["att"]["id"]
    assert att == f"local:{STAMP}01"
    await mod.async_stop()


async def test_free_names_run_out(
    hass: HomeAssistant, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Without a free name the write fails like a full disk."""
    mod = await _started(hass, tmp_path, monkeypatch)
    for name in [str(STAMP), *(f"{STAMP}{i:02d}" for i in range(1, 100))]:
        (tmp_path / name).write_bytes(b"x")
    with pytest.raises(OSError, match="No free name"):
        mod._write_sent(STAMP, b"y")
    await mod.async_stop()


async def test_media_without_its_file_cannot_be_edited(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A photo whose local copy failed is still a media message."""
    mod = await _started(hass, tmp_path, monkeypatch)
    mod.capabilities |= {"edit"}
    monkeypatch.setattr(mod, "_write_sent", MagicMock(side_effect=OSError("full")))
    mod._client.request = AsyncMock(return_value=[{"timestamp": str(STAMP)}])
    await mod.async_send_media(PEER, FILE, "caption")
    assert mod._editability(mod._chats[PEER]["messages"][-1]) == (False, None)
    await mod.async_stop()
    stored = _stored_chats(hass_storage)[PEER]["messages"][-1]
    assert (stored["text"], stored["att"]) == ("caption", None)
    reloaded = await _started(hass, tmp_path, monkeypatch)
    assert reloaded._editability(reloaded._chats[PEER]["messages"][-1]) == (False, None)
    await reloaded.async_stop()


def test_overlong_stamp_is_no_stamp() -> None:
    """Thousands of digits are no timestamp and no crash."""
    assert signal_cli._valid_stamp("9" * 5000) is None
    with pytest.raises(MessengerSendUnconfirmedError):
        signal_cli.sent_timestamp([{"timestamp": "1" * 5000}], group=False, required=True)
