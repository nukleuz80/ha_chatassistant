"""Matrix module in a real Home Assistant against a small fake homeserver.

Checked: stored login is picked up, initial sync builds the chat list, a new
event in a long-poll sync reaches subscribed cards, sending a text PUTs an
m.text event with the token, an invalid token turns into "unauthorized".
"""
from __future__ import annotations

import asyncio
from typing import Any

from aiohttp import web
from aiohttp.test_utils import TestServer
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

ROOM = "!kueche:example.org"
NOW = 1764680000000


def _app(log: list[Any], push: asyncio.Queue[dict[str, Any]], token: str) -> web.Application:
    def auth(request: web.Request) -> None:
        if request.headers.get("Authorization") != f"Bearer {token}":
            raise web.HTTPUnauthorized(
                text='{"errcode":"M_UNKNOWN_TOKEN","error":"bad"}', content_type="application/json"
            )

    async def sync(request: web.Request) -> web.Response:
        auth(request)
        if "since" not in request.query:
            return web.json_response({"next_batch": "s1", "rooms": {"join": {ROOM: {
                "summary": {"m.joined_member_count": 2, "m.heroes": ["@oma:example.org"]},
                "state": {"events": [{"type": "m.room.name", "state_key": "", "content": {"name": "Küche"}}]},
                "timeline": {"events": [{"type": "m.room.message", "event_id": "$e1", "sender": "@oma:example.org",
                                         "origin_server_ts": NOW, "content": {"msgtype": "m.text", "body": "Hallo"}}]},
                "unread_notifications": {"notification_count": 1}}}}})
        try:
            event = await asyncio.wait_for(push.get(), 1)
        except TimeoutError:
            return web.json_response({"next_batch": request.query["since"]})
        return web.json_response({"next_batch": "s2", "rooms": {"join": {ROOM: {"timeline": {"events": [event]}}}}})

    async def history(request: web.Request) -> web.Response:
        auth(request)
        assert request.match_info["room"] == ROOM
        assert request.query["dir"] == "b"
        cursor = request.query.get("from")
        assert cursor in (None, "history-cursor")
        event_id = "$oldest" if cursor else "$recent"
        event = {
            "type": "m.room.message",
            "event_id": event_id,
            "sender": "@oma:example.org",
            "origin_server_ts": NOW - (2000 if cursor else 1000),
            "content": {"msgtype": "m.text", "body": "History"},
        }
        page = {"chunk": [event]}
        if cursor is None:
            page["end"] = "history-cursor"
        return web.json_response(page)

    async def send(request: web.Request) -> web.Response:
        auth(request)
        log.append((request.match_info["room"], await request.json()))
        return web.json_response({"event_id": "$sent1"})

    app = web.Application()
    app.router.add_get("/_matrix/client/v3/sync", sync)
    app.router.add_get("/_matrix/client/v3/rooms/{room}/messages", history)
    app.router.add_put("/_matrix/client/v3/rooms/{room}/send/m.room.message/{txn}", send)
    return app


async def _result(ws: Any) -> dict[str, Any]:
    while True:
        msg = await asyncio.wait_for(ws.receive_json(), 5)
        if msg.get("type") == "result":
            return msg


async def _setup(hass: HomeAssistant, hass_storage: dict[str, Any], url: str, token: str) -> MockConfigEntry:
    hass_storage["chatassistant.matrix_session"] = {
        "version": 1, "key": "chatassistant.matrix_session",
        "data": {"homeserver": url, "access_token": token, "user_id": "@jan:example.org"},
    }
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(domain="chatassistant", data={}, options={"messenger_matrix_enabled": True}, unique_id="chatassistant")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_matrix(hass: HomeAssistant, hass_ws_client: Any, hass_storage: dict[str, Any]) -> None:
    log: list[Any] = []
    push: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
    server = TestServer(_app(log, push, "tok"), host="127.0.0.1")
    await server.start_server()
    try:
        entry = await _setup(hass, hass_storage, f"http://127.0.0.1:{server.port}", "tok")
        ws = await hass_ws_client()
        for _ in range(50):
            await ws.send_json({"id": 100 + _, "type": "chatassistant/messenger/modules"})
            modules = {m["key"]: m for m in (await _result(ws))["result"]}
            if modules["matrix"]["status"] == "connected":
                break
            await asyncio.sleep(0.1)
        assert modules["matrix"]["status"] == "connected", modules

        await ws.send_json({"id": 201, "type": "chatassistant/messenger/chats"})
        res = await _result(ws)
        assert res["success"], res
        chats = [c for c in res["result"]["chats"] if c["module"] == "matrix"]
        assert len(chats) == 1 and chats[0]["name"] == "Küche" and chats[0]["unread"] == 1, chats
        assert chats[0]["last_text"] == "Hallo", chats

        await ws.send_json({"id": 202, "type": "chatassistant/messenger/subscribe"})
        assert (await _result(ws))["success"]
        await push.put({"type": "m.room.message", "event_id": "$e2", "sender": "@oma:example.org",
                        "origin_server_ts": NOW + 1000, "content": {"msgtype": "m.text", "body": "Essen!"}})
        while True:
            event = (await asyncio.wait_for(ws.receive_json(), 5)).get("event") or {}
            if event.get("type") == "message" and event.get("message"):
                assert event["message"] == {
                    "module": "matrix",
                    "chat_id": ROOM,
                    "id": "$e2",
                    "text": "Essen!",
                    "ts": "2025-12-02T12:53:21+00:00",
                    "out": False,
                    "sender": "oma",
                    "media": None,
                    "read": False,
                    "sort": NOW + 1000,
                    "cursor": None,
                    "anchor": "ev:$e2",
                    "reply": None,
                    "file": None,
                }
                break

        await ws.send_json({"id": 203, "type": "chatassistant/messenger/send", "module": "matrix", "chat_id": ROOM, "text": "Komme"})
        sent = await _result(ws)
        assert sent["success"] and sent["result"]["message"]["text"] == "Komme", sent
        assert log[-1] == (ROOM, {"msgtype": "m.text", "body": "Komme"}), log

        request = {"type": "chatassistant/messenger/messages", "module": "matrix", "chat_id": ROOM}
        await ws.send_json({"id": 204, **request})
        page = await _result(ws)
        assert page["success"]
        message, = page["result"]["messages"]
        assert (message["id"], message["cursor"], message["anchor"]) == (
            "$recent", "history-cursor", "ev:$recent",
        )

        await ws.send_json({"id": 205, **request, "before": message["cursor"]})
        page = await _result(ws)
        assert page["success"]
        message, = page["result"]["messages"]
        assert (message["id"], message["cursor"], message["anchor"]) == (
            "$oldest", "$oldest", "ev:$oldest",
        )

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
    finally:
        await server.close()


async def test_matrix_bad_token(hass: HomeAssistant, hass_ws_client: Any, hass_storage: dict[str, Any]) -> None:
    server = TestServer(_app([], asyncio.Queue(), "tok"), host="127.0.0.1")
    await server.start_server()
    try:
        entry = await _setup(hass, hass_storage, f"http://127.0.0.1:{server.port}", "falsch")
        ws = await hass_ws_client()
        status = ""
        for i in range(50):
            await ws.send_json({"id": 10 + i, "type": "chatassistant/messenger/modules"})
            status = {m["key"]: m for m in (await _result(ws))["result"]}["matrix"]["status"]
            if status == "unauthorized":
                break
            await asyncio.sleep(0.1)
        assert status == "unauthorized", status
        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
    finally:
        await server.close()
