"""Videos and voice messages in the call chat, in a real Home Assistant (v2.12.0)."""
from __future__ import annotations

import base64
import os
from pathlib import Path
import shutil
import time
from typing import Any

import aiohttp
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_live_transcripts import DOMAIN, _card

from custom_components.chatassistant.call_media import (
    CALL_MEDIA_TTL,
    media_dir,
    save_media,
)
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

pytestmark = pytest.mark.usefixtures("german")

VOICE = b"OggS" + bytes(range(256)) * 40


def _form(station_id: str, data: bytes, mime: str, voice: bool = False) -> aiohttp.FormData:
    form = aiohttp.FormData()
    form.add_field("station_id", station_id)
    if voice:
        form.add_field("voice", "1")
    form.add_field("file", data, filename="voice.ogg", content_type=mime)
    return form


async def test_call_media(hass: HomeAssistant, hass_ws_client: Any, hass_client: Any) -> None:
    shutil.rmtree(Path(hass.config.path("chatassistant")), ignore_errors=True)
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(domain=DOMAIN, data={}, options={"save_transcripts": True, "ai_summary": False}, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    client = await hass_client()
    a = await _card(hass_ws_client, "st_a", "iPhone")
    b = await _card(hass_ws_client, "st_b", "Tablet")

    # not in a call yet
    resp = await client.post("/api/chatassistant/call_media", data=_form("st_a", VOICE, "audio/ogg", True))
    assert resp.status == 409, resp.status
    for card in (a, b):
        assert (await card.cmd("chatassistant/conference_join", station_id=card.station_id))["success"]

    resp = await client.post("/api/chatassistant/call_media", data=_form("st_a", b"<html>", "text/html"))
    assert resp.status == 415, resp.status
    resp = await client.post("/api/chatassistant/call_media", data=_form("st_zz", VOICE, "audio/ogg"))
    assert resp.status == 403, resp.status
    resp = await client.post("/api/chatassistant/call_media", data=_form("st_a", VOICE, "audio/ogg; codecs=opus", True))
    assert resp.status == 200, await resp.text()
    up = await resp.json()
    assert up["kind"] == "voice" and up["mime"] == "audio/ogg" and up["size"] == len(VOICE), up

    bad = await a.cmd("chatassistant/chat_message", sender_id="st_a", target_id="all", text=None, image=None,
                      media={"id": "A" * 22, "kind": "voice"}, timestamp=1764680000000)
    assert not bad["success"] and bad["error"]["code"] == "media_not_found", bad

    res = await a.cmd("chatassistant/chat_message", sender_id="st_a", target_id="all", text=None, image=None,
                      media={"id": up["id"], "kind": "voice", "duration": 3.5}, timestamp=1764680000000)
    assert res["success"], res
    await b.drain()
    got = [e for e in b.of("chat_message") if e.get("media")]
    assert got and got[-1]["media"]["id"] == up["id"] and got[-1]["media"]["mime"] == "audio/ogg", b.events
    assert got[-1]["media"]["duration"] == 3.5

    resp = await client.get(f"/api/chatassistant/call_media/{up['id']}")
    assert resp.status == 200 and resp.headers["Content-Type"] == "audio/ogg", resp.headers
    assert await resp.read() == VOICE
    assert (await client.get("/api/chatassistant/call_media/../../secrets")).status == 404
    assert (await client.get("/api/chatassistant/call_media/" + "B" * 22)).status == 404

    cur = await b.cmd("chatassistant/transcript/current", station_id="st_b")
    assert any(e["text"] == "🎤 Sprachnachricht" for e in cur["result"]["entries"]), cur
    for card in (a, b):
        await card.cmd("chatassistant/conference_leave", station_id=card.station_id)
    await hass.async_block_till_done()
    shutil.rmtree(Path(hass.config.path("chatassistant")), ignore_errors=True)


async def test_call_media_remote(hass: HomeAssistant, hass_ws_client: Any) -> None:
    from custom_components.chatassistant.call_media import save_media
    from custom_components.chatassistant.models import StationInfo
    from custom_components.chatassistant.session_manager import REMOTE_PARTNER_ID

    shutil.rmtree(Path(hass.config.path("chatassistant")), ignore_errors=True)
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(domain=DOMAIN, data={}, options={"ai_summary": False}, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    manager = hass.data[DOMAIN]["session_manager"]
    sent: list[tuple[str, dict[str, Any], float]] = []

    async def fake_send(action: str, payload: dict[str, Any], target_url: str | None = None, timeout: float = 12) -> dict[str, Any]:
        sent.append((action, payload, timeout))
        return {"status": "ok"}

    manager.async_send_to_remote = fake_send
    a = await _card(hass_ws_client, "st_a", "iPhone")
    manager._stations[REMOTE_PARTNER_ID] = StationInfo(
        station_id=REMOTE_PARTNER_ID, name="Tom", is_remote=True,
        remote_url="https://partner.example", current_peer_id="st_a", status="connected",
    )
    st = manager.get_station("st_a")
    incoming = {
        "action": "chat_message",
        "media": {
            "kind": "voice",
            "mime": "audio/ogg",
            "data": base64.b64encode(VOICE).decode(),
        },
    }
    for _ in range(20):
        assert await manager.async_handle_remote_signal(incoming) == {"status": "offline"}
    folder = Path(hass.config.path("chatassistant", "call_media"))
    assert not list(folder.glob("*"))
    st.current_peer_id, st.status = REMOTE_PARTNER_ID, "connected"

    video = b"\x00\x00\x00\x18ftypmp42" + b"v" * 5000
    stored = await hass.async_add_executor_job(save_media, hass, video, "video/mp4", "video")
    res = await a.cmd("chatassistant/chat_message", sender_id="st_a", target_id=REMOTE_PARTNER_ID, text=None, image=None,
                      media={"id": stored.media_id, "kind": "video", "name": "clip.mp4"}, timestamp=1764680000000)
    assert res["success"], res
    await hass.async_block_till_done()
    action, payload, timeout = sent[-1]
    assert action == "chat_message" and timeout == 120, sent
    assert base64.b64decode(payload["media"]["data"]) == video and payload["media"]["mime"] == "video/mp4"

    # the partner's answer arrives inline and lands in the card with an id here
    voice = base64.b64encode(VOICE).decode()
    ok = await manager.async_handle_remote_signal({"action": "chat_message", "media": {"kind": "voice", "mime": "audio/ogg", "data": voice}})
    assert ok == {"status": "ok"}, ok
    assert (await manager.async_handle_remote_signal({"action": "chat_message", "media": {"kind": "voice", "mime": "text/html", "data": voice}})) == {"error": "bad_request"}
    assert (await manager.async_handle_remote_signal({"action": "chat_message", "media": {"kind": "exe", "mime": "audio/ogg", "data": voice}})) == {"error": "bad_request"}
    await a.drain()
    got = [e for e in a.of("chat_message") if e.get("media")]
    assert len(got) == 1 and got[0]["media"]["kind"] == "voice" and len(got[0]["media"]["id"]) == 22, a.events
    shutil.rmtree(Path(hass.config.path("chatassistant")), ignore_errors=True)


def test_media_folder_limit(tmp_path: Path, monkeypatch: Any) -> None:
    """The oldest file makes room for a new upload."""
    import os
    import time

    from custom_components.chatassistant import call_media

    monkeypatch.setattr(call_media, "media_dir", lambda hass: tmp_path)
    monkeypatch.setattr(call_media, "CALL_MEDIA_TOTAL_BYTES", 8)
    oldest = tmp_path / "old.voice.ogg"
    oldest.write_bytes(b"1234")
    os.utime(oldest, (time.time(), time.time() - 10))
    recent = tmp_path / "recent.voice.ogg"
    recent.write_bytes(b"5678")
    call_media.save_media(None, b"abcd", "audio/ogg", "voice")
    assert not oldest.exists()
    assert recent.exists()
    assert sum(p.stat().st_size for p in tmp_path.iterdir()) == 8


def test_media_limit_when_cleanup_fails(tmp_path: Path, monkeypatch: Any) -> None:
    """Files that cannot be removed still count toward the folder limit."""
    from unittest.mock import patch

    from custom_components.chatassistant import call_media

    monkeypatch.setattr(call_media, "media_dir", lambda hass: tmp_path)
    monkeypatch.setattr(call_media, "CALL_MEDIA_TOTAL_BYTES", 4)
    existing = tmp_path / "existing.voice.ogg"
    existing.write_bytes(b"1234")
    with (
        patch.object(Path, "unlink", side_effect=PermissionError),
        pytest.raises(OSError, match="storage limit"),
    ):
        call_media.save_media(None, b"abcd", "audio/ogg", "voice")
    assert list(tmp_path.iterdir()) == [existing]


async def test_expired_media_is_deleted_without_a_new_upload(hass: HomeAssistant) -> None:
    """A message left at the door leaves the disk after a day on its own."""
    entry = MockConfigEntry(domain=DOMAIN, data={}, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    old = await hass.async_add_executor_job(save_media, hass, VOICE, "audio/ogg", "audio")
    new = await hass.async_add_executor_job(save_media, hass, VOICE, "audio/ogg", "audio")
    folder = media_dir(hass)
    path = next(folder.glob(f"{old.media_id}.*"))
    expired = time.time() - CALL_MEDIA_TTL - 60
    os.utime(path, (expired, expired))

    manager = entry.runtime_data.session_manager
    await manager.async_prune_privacy_files()

    assert not path.exists()
    assert list(folder.glob(f"{new.media_id}.*"))
