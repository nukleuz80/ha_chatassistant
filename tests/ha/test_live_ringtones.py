"""Own ringtones, in a real Home Assistant (v2.34.0).

Checked: upload (type from header or file name, size and type limits), the
list for the card, serving the file, rename and delete only by the uploader
or an admin, and the list surviving a reload of the store.
"""
from __future__ import annotations

from pathlib import Path
import shutil
from typing import Any

import aiohttp
from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_live_transcripts import DOMAIN

from custom_components.chatassistant.ringtones import (
    RingtoneStore,
    clean_name,
    mime_for_upload,
)
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

MP3 = b"ID3" + bytes(range(256)) * 20


def _form(data: bytes, filename: str, mime: str | None, name: str | None = None) -> aiohttp.FormData:
    form = aiohttp.FormData()
    if name is not None:
        form.add_field("name", name)
    if mime is None:
        form.add_field("file", data, filename=filename, content_type="application/octet-stream")
    else:
        form.add_field("file", data, filename=filename, content_type=mime)
    return form


def test_names_and_types() -> None:
    assert mime_for_upload("audio/mpeg", "x") == "audio/mpeg"
    assert mime_for_upload("audio/x-m4a", "") == "audio/mp4"
    assert mime_for_upload("application/octet-stream", "Song.M4A") == "audio/mp4"
    assert mime_for_upload("", "ton.oga") == "audio/ogg"
    assert mime_for_upload("text/html", "evil.html") is None
    assert clean_name("Mein Ton.mp3") == "Mein Ton"
    assert clean_name("  \x00 ") == "Klingelton"
    assert len(clean_name("x" * 100)) == 40


async def test_ringtones(
    hass: HomeAssistant, hass_ws_client: Any, hass_client: Any,
    hass_admin_user: Any, hass_read_only_access_token: str,
) -> None:
    shutil.rmtree(Path(hass.config.path("chatassistant")), ignore_errors=True)
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(domain=DOMAIN, data={}, options={}, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    client = await hass_client()
    ws = await hass_ws_client(hass)
    other = await hass_ws_client(hass, hass_read_only_access_token)
    msg_id = 0

    async def cmd(conn: Any, **data: Any) -> dict[str, Any]:
        nonlocal msg_id
        msg_id += 1
        await conn.send_json({"id": msg_id, **data})
        while True:
            res = await conn.receive_json()
            if res.get("id") == msg_id and res.get("type") == "result":
                return res

    try:
        res = await cmd(ws, type="chatassistant/ringtones/list")
        assert res["success"] and res["result"]["tones"] == [], res
        assert res["result"]["max_bytes"] == 3 * 1024 * 1024

        # Wrong type, too big
        resp = await client.post("/api/chatassistant/ringtones", data=_form(b"<html>", "x.html", "text/html"))
        assert resp.status == 415
        big = b"0" * (3 * 1024 * 1024 + 1)
        resp = await client.post("/api/chatassistant/ringtones", data=_form(big, "big.mp3", "audio/mpeg"))
        assert resp.status == 413
        assert (await client.get("/api/chatassistant/ringtones")).status in (404, 405)

        # iOS sends no audio type: the file name decides
        resp = await client.post("/api/chatassistant/ringtones", data=_form(MP3, "Gong.mp3", None))
        assert resp.status == 200, await resp.text()
        up = await resp.json()
        assert up["name"] == "Gong" and up["size"] == len(MP3)
        resp = await client.post("/api/chatassistant/ringtones",
                                 data=_form(MP3, "a.m4a", "audio/x-m4a", name="Oma <b>"))
        second = await resp.json()

        res = await cmd(ws, type="chatassistant/ringtones/list")
        tones = res["result"]["tones"]
        assert [t["name"] for t in tones] == ["Gong", "Oma <b>"]
        assert tones[0]["mine"] and tones[0]["can_delete"]

        resp = await client.get(f"/api/chatassistant/ringtones/{up['id']}")
        assert resp.status == 200 and resp.headers["Content-Type"] == "audio/mpeg"
        assert resp.headers["X-Content-Type-Options"] == "nosniff"
        assert await resp.read() == MP3
        assert (await client.get("/api/chatassistant/ringtones/" + "A" * 16)).status == 404
        assert (await client.get("/api/chatassistant/ringtones/..%2F..%2Fsecrets")).status in (400, 404)
        files = sorted(p.name for p in Path(hass.config.path("chatassistant", "ringtones")).iterdir())
        assert files == sorted([f"{up['id']}.mp3", f"{second['id']}.m4a"])

        # Another user sees and plays them, but may not change them
        res = await cmd(other, type="chatassistant/ringtones/list")
        assert len(res["result"]["tones"]) == 2
        assert not res["result"]["tones"][0]["can_delete"]
        res = await cmd(other, type="chatassistant/ringtones/delete", tone_id=up["id"])
        assert not res["success"] and res["error"]["code"] == "unauthorized"
        res = await cmd(other, type="chatassistant/ringtones/rename", tone_id=up["id"], name="Meins")
        assert not res["success"]

        res = await cmd(ws, type="chatassistant/ringtones/rename", tone_id=up["id"], name="Gong.wav")
        assert res["success"] and res["result"]["name"] == "Gong"
        res = await cmd(ws, type="chatassistant/ringtones/delete", tone_id=second["id"])
        assert res["success"] and res["result"]["ok"]
        res = await cmd(ws, type="chatassistant/ringtones/delete", tone_id=second["id"])
        assert res["error"]["code"] == "not_found"
        assert not (Path(hass.config.path("chatassistant", "ringtones")) / f"{second['id']}.m4a").exists()

        # Saved list: read again by a fresh store; a missing file drops its entry
        await hass.async_block_till_done()
        fresh = RingtoneStore(hass)
        await fresh.async_load()
        assert [t.name for t in fresh.tones.values()] == ["Gong"]
        assert fresh.tones[up["id"]].owner == hass_admin_user.id
        (Path(hass.config.path("chatassistant", "ringtones")) / f"{up['id']}.mp3").unlink()
        fresh = RingtoneStore(hass)
        await fresh.async_load()
        assert fresh.tones == {}
    finally:
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
        shutil.rmtree(Path(hass.config.path("chatassistant")), ignore_errors=True)
