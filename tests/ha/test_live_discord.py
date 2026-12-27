"""Discord module in a real Home Assistant against a small fake Discord.

Checked: stored bot token is picked up, the gateway handshake (identify with
token and intents) builds the chat list from READY and GUILD_CREATE, a
MESSAGE_CREATE reaches subscribed cards, sending posts with the bot token and
never pings @everyone, long texts are split, search scans the history,
attachments are only fetched from Discord's CDN, a rejected token turns into
"unauthorized", the options step checks the token.
"""
from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import patch

from aiohttp import web
from aiohttp.test_utils import TestServer
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.chatassistant.messenger import discord as dc
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.setup import async_setup_component

BOT = "900000000000000001"
GUILD = "800000000000000001"
CHANNEL = "700000000000000001"
VOICE = "700000000000000002"
DM = "700000000000000003"
OMA = "600000000000000001"
MSG1 = "1300000000000000001"


def _msg(mid: str, channel: str, text: str, author: str = OMA, **extra: Any) -> dict[str, Any]:
    return {"id": mid, "channel_id": channel, "content": text,
            "author": {"id": author, "username": "oma", "global_name": "Oma"}, **extra}


def _app(state: dict[str, Any], push: asyncio.Queue[dict[str, Any]], token: str) -> web.Application:
    def auth(request: web.Request) -> None:
        if request.headers.get("Authorization") != f"Bot {token}":
            raise web.HTTPUnauthorized(text='{"code":0,"message":"401: Unauthorized"}', content_type="application/json")

    async def gateway_bot(request: web.Request) -> web.Response:
        auth(request)
        return web.json_response({"url": f"ws://127.0.0.1:{request.url.port}/gw"})

    async def me(request: web.Request) -> web.Response:
        auth(request)
        return web.json_response({"id": BOT, "username": "Hausbot", "bot": True})

    async def gateway(request: web.Request) -> web.WebSocketResponse:
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        await ws.send_json({"op": 10, "d": {"heartbeat_interval": 30000}})
        identify = await ws.receive_json()
        state["identify"] = identify
        if identify.get("d", {}).get("token") != token:
            await ws.close(code=4004)
            return ws
        await ws.send_json({"op": 0, "s": 1, "t": "READY", "d": {
            "session_id": "sess", "resume_gateway_url": f"ws://127.0.0.1:{request.url.port}/gw",
            "v": 10, "user": {"id": BOT, "username": "Hausbot", "bot": True},
            "guilds": [{"id": GUILD, "unavailable": True}],
            "application": {"id": BOT, "flags": 0}}})
        await ws.send_json({"op": 0, "s": 2, "t": "GUILD_CREATE", "d": {
            "id": GUILD, "name": "Familie",
            "channels": [{"id": CHANNEL, "type": 0, "name": "küche", "last_message_id": MSG1},
                         {"id": VOICE, "type": 2, "name": "Sprache"}]}})
        seq = 3
        if not state.get("delivered"):
            await ws.send_json({
                "op": 0, "s": seq, "t": "MESSAGE_CREATE",
                "d": _msg(MSG1, DM, "private fixture"),
            })
            state["delivered"] = True
            seq += 1
        while not ws.closed:
            try:
                event = await asyncio.wait_for(push.get(), 0.2)
            except TimeoutError:
                continue
            await ws.send_json({"op": 0, "s": seq, "t": "MESSAGE_CREATE", "d": event})
            seq += 1
        return ws

    async def history(request: web.Request) -> web.Response:
        auth(request)
        state.setdefault("history_calls", []).append(dict(request.query))
        if request.query.get("before"):
            return web.json_response([])
        return web.json_response([
            _msg(MSG1, CHANNEL, "Hallo"),
            _msg("1299999999999999999", CHANNEL, "Bild", attachments=[{
                "id": "1", "filename": "x.png", "content_type": "image/png", "size": 3,
                "url": "http://evil.example/x.png"}]),
        ])

    async def post(request: web.Request) -> web.Response:
        auth(request)
        body = await request.json()
        state.setdefault("posts", []).append((request.match_info["channel"], body))
        n = len(state["posts"])
        return web.json_response({**_msg(str(1400000000000000000 + n), request.match_info["channel"],
                                         body.get("content", ""), author=BOT)})

    app = web.Application()
    app.router.add_get("/gateway/bot", gateway_bot)
    app.router.add_get("/users/@me", me)
    app.router.add_get("/gw/", gateway)
    app.router.add_get("/channels/{channel}/messages", history)
    app.router.add_post("/channels/{channel}/messages", post)
    return app


async def _result(ws: Any) -> dict[str, Any]:
    while True:
        msg = await asyncio.wait_for(ws.receive_json(), 5)
        if msg.get("type") == "result":
            return msg


async def _setup(hass: HomeAssistant, hass_storage: dict[str, Any], token: str) -> MockConfigEntry:
    hass_storage["chatassistant.discord_session"] = {
        "version": 1, "key": "chatassistant.discord_session",
        "data": {"token": token, "bot_id": BOT, "bot_name": "Hausbot"},
    }
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(domain="chatassistant", data={}, options={"messenger_discord_enabled": True}, unique_id="chatassistant")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _status(ws: Any, want: str, base: int) -> str:
    status = ""
    for i in range(60):
        await ws.send_json({"id": base + i, "type": "chatassistant/messenger/modules"})
        status = {m["key"]: m for m in (await _result(ws))["result"]}["discord"]["status"]
        if status == want:
            break
        await asyncio.sleep(0.1)
    return status


def test_helpers() -> None:
    assert dc.snowflake_time("175928847299117063") == 1462015105796
    parts = dc.split_text("a " * 1500)
    assert len(parts) == 2 and all(len(p) <= 2000 for p in parts)
    assert dc.split_text("") == [""]
    assert dc.split_text("x" * 4500) == ["x" * 2000, "x" * 2000, "x" * 500]


async def test_discord(hass: HomeAssistant, hass_ws_client: Any, hass_storage: dict[str, Any]) -> None:
    state: dict[str, Any] = {}
    push: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
    server = TestServer(_app(state, push, "tok"), host="127.0.0.1")
    await server.start_server()
    try:
        with patch.object(dc, "API", f"http://127.0.0.1:{server.port}"):
            entry = await _setup(hass, hass_storage, "tok")
            ws = await hass_ws_client()
            assert await _status(ws, "connected", 100) == "connected"
            assert state["identify"]["op"] == 2
            assert state["identify"]["d"]["intents"] == dc.INTENTS | dc.PRESENCE_INTENT

            await ws.send_json({"id": 201, "type": "chatassistant/messenger/chats"})
            res = await _result(ws)
            assert res["success"], res
            chats = {c["id"]: c for c in res["result"]["chats"] if c["module"] == "discord"}
            assert set(chats) == {CHANNEL, DM}, chats  # voice channel left out
            assert chats[CHANNEL]["name"] == "#küche · Familie" and chats[CHANNEL]["kind"] == "group"
            assert chats[DM]["name"] == "Oma" and chats[DM]["kind"] == "user"

            await ws.send_json({"id": 202, "type": "chatassistant/messenger/messages", "module": "discord", "chat_id": CHANNEL})
            res = await _result(ws)
            assert res["success"], res
            msgs = res["result"]["messages"]
            assert [m["text"] for m in msgs] == ["Bild", "Hallo"], msgs
            assert msgs[0] == {
                "module": "discord",
                "chat_id": CHANNEL,
                "id": "1299999999999999999",
                "text": "Bild",
                "ts": "2024-10-27T07:35:52.832000+00:00",
                "out": False,
                "sender": "Oma",
                "media": "photo",
                "read": False,
                "sort": 1299999999999999999,
                "cursor": "1299999999999999999",
                "anchor": "1300000000000000000",
                "reply": None,
                "file": None,
            }
            assert msgs[1]["sender"] == "Oma" and not msgs[1]["out"]

            await ws.send_json({"id": 203, "type": "chatassistant/messenger/subscribe"})
            assert (await _result(ws))["success"]
            await push.put(_msg("1300000000000000005", CHANNEL, "Essen!", guild_id=GUILD))
            while True:
                event = (await asyncio.wait_for(ws.receive_json(), 5)).get("event") or {}
                if event.get("type") == "message" and event.get("message"):
                    assert event["message"]["text"] == "Essen!" and event["chat"]["unread"] == 1, event
                    break

            await ws.send_json({"id": 204, "type": "chatassistant/messenger/send", "module": "discord",
                                "chat_id": CHANNEL, "text": "Komme @everyone", "reply_to": MSG1})
            sent = await _result(ws)
            assert sent["success"] and sent["result"]["message"]["out"], sent
            channel, body = state["posts"][-1]
            assert channel == CHANNEL and body["content"] == "Komme @everyone"
            assert body["allowed_mentions"]["parse"] == ["users"]
            assert body["message_reference"]["message_id"] == MSG1

            await ws.send_json({"id": 205, "type": "chatassistant/messenger/send", "module": "discord",
                                "chat_id": DM, "text": "x" * 3000})
            assert (await _result(ws))["success"]
            assert [len(b["content"]) for c, b in state["posts"][-2:]] == [2000, 1000]

            module = hass.data["chatassistant"]["messenger_hub"].modules["discord"]
            if True:  # search, CDN guard, id check
                hits = await module.async_search(CHANNEL, "hallo", 10)
                assert [h["text"] for h in hits] == ["Hallo"]
                # Address someone wrote into a message: never fetched
                try:
                    await module.async_get_media(CHANNEL, "1299999999999999999")
                except dc.MessengerError:
                    pass
                else:
                    raise AssertionError("non-CDN attachment was fetched")
                try:
                    await module.async_get_messages("../../users/@me", 10, None)
                except dc.MessengerError:
                    pass
                else:
                    raise AssertionError("bad chat id accepted")

            # A second bot READY carries no private channels or message backlog.
            assert await hass.config_entries.async_reload(entry.entry_id)
            assert await _status(ws, "connected", 300) == "connected"
            await ws.send_json({"id": 401, "type": "chatassistant/messenger/chats"})
            chats = (await _result(ws))["result"]["chats"]
            restored = next(chat for chat in chats if chat["id"] == DM)
            assert restored["name"] == "Oma" and not restored["last_text"]
            assert await hass.config_entries.async_unload(entry.entry_id)
            await hass.async_block_till_done()
    finally:
        await server.close()


async def test_discord_bad_token(hass: HomeAssistant, hass_ws_client: Any, hass_storage: dict[str, Any]) -> None:
    server = TestServer(_app({}, asyncio.Queue(), "tok"), host="127.0.0.1")
    await server.start_server()
    try:
        with patch.object(dc, "API", f"http://127.0.0.1:{server.port}"):
            entry = await _setup(hass, hass_storage, "falsch")
            ws = await hass_ws_client()
            assert await _status(ws, "unauthorized", 10) == "unauthorized"
            assert await hass.config_entries.async_unload(entry.entry_id)
            await hass.async_block_till_done()
    finally:
        await server.close()


async def test_discord_options(hass: HomeAssistant, hass_ws_client: Any, hass_storage: dict[str, Any]) -> None:
    server = TestServer(_app({}, asyncio.Queue(), "tok"), host="127.0.0.1")
    await server.start_server()
    try:
        with patch.object(dc, "API", f"http://127.0.0.1:{server.port}"):
            assert await async_setup_component(hass, "http", {})
            entry = MockConfigEntry(domain="chatassistant", data={}, options={}, unique_id="chatassistant")
            entry.add_to_hass(hass)
            assert await hass.config_entries.async_setup(entry.entry_id)
            await hass.async_block_till_done()

            async def step(data: dict[str, Any]) -> Any:
                flow = await hass.config_entries.options.async_init(entry.entry_id)
                flow = await hass.config_entries.options.async_configure(
                    flow["flow_id"], {"next_step_id": "messengers"}
                )
                page = await hass.config_entries.options.async_configure(flow["flow_id"], {"next_step_id": "discord"})
                assert page["type"] is FlowResultType.FORM
                return await hass.config_entries.options.async_configure(page["flow_id"], data)

            res = await step({"messenger_discord_enabled": True, "discord_token": ""})
            assert res["errors"] == {"base": "discord_missing_token"}
            hass.config_entries.options.async_abort(res["flow_id"])
            res = await step({"messenger_discord_enabled": True, "discord_token": "falsch"})
            assert res["errors"] == {"base": "discord_invalid_token"}
            hass.config_entries.options.async_abort(res["flow_id"])
            res = await step({"messenger_discord_enabled": True, "discord_token": "tok"})
            assert res["type"] is FlowResultType.CREATE_ENTRY, res
            await hass.async_block_till_done()
            stored = await dc.async_load_session(hass)
            assert stored and stored["token"] == "tok" and stored["bot_name"] == "Hausbot"
            assert entry.options["messenger_discord_enabled"] is True
            assert await hass.config_entries.async_unload(entry.entry_id)
            await hass.async_block_till_done()
    finally:
        await server.close()

