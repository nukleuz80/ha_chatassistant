"""WhatsApp (WAHA) and Signal (signal-cli-rest-api) modules in a real Home Assistant.

Both gateways are replaced by small local aiohttp servers that answer like the
real ones (REST + event websocket). Checked through the card's websocket API:
module status, chat list, incoming message pushed to subscribed cards, history,
sending a text (request body as the gateway expects it).
"""
from __future__ import annotations

import asyncio
from datetime import UTC, datetime
import json
import sys
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

from aiohttp import web
from aiohttp.test_utils import TestServer
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.chatassistant.messenger import MessengerHub
from custom_components.chatassistant.messenger.base import (
    MessageMedia,
    MessengerMessage,
    MessengerModule,
)
from custom_components.chatassistant.messenger.discord import DiscordModule
from custom_components.chatassistant.messenger.matrix import MatrixModule
from custom_components.chatassistant.messenger.signal_cli import SignalModule
from custom_components.chatassistant.messenger.telegram_user import TelegramUserModule
from custom_components.chatassistant.messenger.whatsapp_waha import WahaWhatsAppModule
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

NOW = 1764680000


@pytest.mark.parametrize(
    ("module", "expected"),
    [
        (DiscordModule, {"media_send", "voice_send"}),
        (MatrixModule, {"media_send", "read_receipts", "voice_send"}),
        (SignalModule, {"media_send", "read_receipts", "voice_send"}),
        (TelegramUserModule, {"media_send", "read_receipts", "voice_send"}),
        (WahaWhatsAppModule, {"media_send", "read_receipts", "voice_send"}),
    ],
)
def test_module_capabilities(
    module: type[MessengerModule], expected: set[str]
) -> None:
    assert isinstance(module.capabilities, frozenset)
    assert module.capabilities == expected


def test_message_model_to_dict() -> None:
    message = MessengerMessage(
        module="signal",
        chat_id="group",
        id="msg",
        text="Dateien",
        out=False,
        media=[
            MessageMedia("document", {"name": "a.txt", "size": 1, "mime": "text/plain"}),
            MessageMedia("photo"),
        ],
        forwarded=True,
        edited_at="2025-12-02T13:00:00+00:00",
        deleted=False,
        reactions={"👍": ["Kontakt"]},
        location={"latitude": 10.0, "longitude": 20.0},
    )
    assert message.to_dict() == {
        "module": "signal",
        "chat_id": "group",
        "id": "msg",
        "text": "Dateien",
        "out": False,
        "sender": "",
        "ts": None,
        "media": "document",
        "file": {"name": "a.txt", "size": 1, "mime": "text/plain"},
        "reply": None,
        "read": False,
        "sort": 0,
        "cursor": None,
        "anchor": None,
        "forwarded": True,
        "edited_at": "2025-12-02T13:00:00+00:00",
        "deleted": False,
        "reactions": {"👍": ["Kontakt"]},
        "location": {"latitude": 10.0, "longitude": 20.0},
    }


def test_signal_stored_message_to_dict() -> None:
    stored = {
        "module": "signal",
        "chat_id": "g:test",
        "id": "1764680000000-contact",
        "text": "Datei",
        "ts": "2025-12-02T12:53:20+00:00",
        "out": False,
        "sender": "Kontakt",
        "media": "document",
        "read": False,
        "sort": NOW * 1000,
        "cursor": NOW * 1000,
        "author": "contact",
        "att": {"id": "attachment", "name": "a.txt", "size": 1, "type": "text/plain"},
        "expires": NOW + 60,
    }
    assert SignalModule._message(stored).to_dict() == {
        "module": "signal",
        "chat_id": "g:test",
        "id": "1764680000000-contact",
        "text": "Datei",
        "ts": "2025-12-02T12:53:20+00:00",
        "out": False,
        "sender": "Kontakt",
        "media": "document",
        "read": False,
        "sort": NOW * 1000,
        "cursor": NOW * 1000,
        "anchor": NOW * 1000 + 1,
        "reply": None,
        "file": {"name": "a.txt", "size": 1, "mime": "text/plain"},
    }


def test_whatsapp_send_ack_to_dict(hass: HomeAssistant) -> None:
    module = WahaWhatsAppModule(hass, MessengerHub(hass), "http://example.org", "", "default")
    assert module._sent({}, "123@c.us", "Hallo", None) == {
        "module": "whatsapp",
        "chat_id": "123@c.us",
        "id": None,
        "text": "Hallo",
        "out": True,
    }


def test_telegram_message_to_dict(hass: HomeAssistant) -> None:
    module = TelegramUserModule(hass, MessengerHub(hass), 1, "hash", "session")
    msg = SimpleNamespace(
        id=42,
        message="Info",
        date=datetime.fromtimestamp(NOW, UTC),
        action=None,
        out=True,
        media=None,
        document=None,
        web_preview=None,
        entities=[SimpleNamespace(offset=0, length=4, url="https://example.org")],
        reply_to=SimpleNamespace(reply_to_msg_id=41),
    )
    tl = SimpleNamespace(types=SimpleNamespace(MessageEntityTextUrl=SimpleNamespace))
    with patch.dict(sys.modules, {"telethon.tl": tl}):
        message = module._message(msg, "123")

    assert message.to_dict() == {
        "module": "telegram",
        "chat_id": "123",
        "id": 42,
        "text": "Info",
        "ts": "2025-12-02T12:53:20+00:00",
        "out": True,
        "sender": "",
        "media": None,
        "link": None,
        "links": [{"offset": 0, "length": 4, "url": "https://example.org"}],
        "read": False,
        "sort": 42,
        "cursor": 42,
        "anchor": 43,
        "reply": {"id": 41, "text": "", "sender": ""},
        "file": None,
    }


def _waha_app(log: list[Any], sockets: list[web.WebSocketResponse]) -> web.Application:
    async def session(request: web.Request) -> web.Response:
        return web.json_response({"name": "default", "status": "WORKING"})

    async def overview(request: web.Request) -> web.Response:
        return web.json_response(
            [
                {
                    "id": "4915112345678@c.us",
                    "name": "Oma",
                    "_chat": {"unreadCount": 2},
                    "lastMessage": {"body": "Kommst du?", "timestamp": NOW, "fromMe": False},
                },
                {"id": "status@broadcast", "name": "Status"},
            ]
        )

    async def messages(request: web.Request) -> web.Response:
        return web.json_response(
            [
                {"id": "m2", "body": "Kommst du?", "timestamp": NOW, "fromMe": False, "from": "4915112345678@c.us"},
                {"id": "m1", "body": "Hallo Oma", "timestamp": NOW - 60, "fromMe": True, "ack": 3},
            ]
        )

    async def send_text(request: web.Request) -> web.Response:
        body = await request.json()
        log.append(("sendText", body, request.headers.get("X-Api-Key")))
        return web.json_response({"id": "m3", "timestamp": NOW + 5, "body": body["text"]})

    async def ws(request: web.Request) -> web.WebSocketResponse:
        log.append(("ws", dict(request.query)))
        sock = web.WebSocketResponse()
        await sock.prepare(request)
        sockets.append(sock)
        async for _ in sock:
            pass
        return sock

    app = web.Application()
    app.router.add_get("/api/sessions/default", session)
    app.router.add_get("/api/default/chats/overview", overview)
    app.router.add_get("/api/default/chats/{chat}/messages", messages)
    app.router.add_post("/api/sendText", send_text)
    app.router.add_get("/ws", ws)
    return app


def _signal_app(log: list[Any], sockets: list[web.WebSocketResponse]) -> web.Application:
    number = "+491701234567"

    async def accounts(request: web.Request) -> web.Response:
        return web.json_response([number])

    async def contacts(request: web.Request) -> web.Response:
        return web.json_response([{"uuid": "2f1c6a0e-7b3d-4c9a-9e51-0d8f4b6a1c22", "number": "+491709999999", "name": "Anna"}])

    async def groups(request: web.Request) -> web.Response:
        return web.json_response([])

    async def send(request: web.Request) -> web.Response:
        body = await request.json()
        log.append(("send", body))
        return web.json_response({"timestamp": str(NOW * 1000 + 30)})

    async def receive(request: web.Request) -> web.WebSocketResponse:
        sock = web.WebSocketResponse()
        await sock.prepare(request)
        sockets.append(sock)
        async for _ in sock:
            pass
        return sock

    app = web.Application()
    app.router.add_get("/v1/accounts", accounts)
    app.router.add_get(f"/v1/contacts/{number}", contacts)
    app.router.add_get(f"/v1/groups/{number}", groups)
    app.router.add_post("/v2/send", send)
    app.router.add_get(f"/v1/receive/{number}", receive)
    return app


async def _wait(cond: Any, what: str) -> None:
    for _ in range(100):
        if cond():
            return
        await asyncio.sleep(0.05)
    raise AssertionError(f"timeout waiting for {what}")


async def test_whatsapp_and_signal(hass: HomeAssistant, hass_ws_client: Any) -> None:
    waha_log: list[Any] = []
    waha_ws: list[web.WebSocketResponse] = []
    sig_log: list[Any] = []
    sig_ws: list[web.WebSocketResponse] = []
    waha = TestServer(_waha_app(waha_log, waha_ws), host="127.0.0.1")
    signal = TestServer(_signal_app(sig_log, sig_ws), host="127.0.0.1")
    await waha.start_server()
    await signal.start_server()
    try:
        assert await async_setup_component(hass, "http", {})
        entry = MockConfigEntry(
            domain="chatassistant",
            data={},
            options={
                "messenger_whatsapp_enabled": True,
                "waha_url": f"http://127.0.0.1:{waha.port}",
                "waha_api_key": "geheim",
                "messenger_signal_enabled": True,
                "signal_url": f"http://127.0.0.1:{signal.port}",
            },
            unique_id="chatassistant",
        )
        entry.add_to_hass(hass)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        await _wait(lambda: waha_ws and sig_ws, "gateway websockets")

        ws = await hass_ws_client()
        await ws.send_json({"id": 1, "type": "chatassistant/messenger/modules"})
        modules = {m["key"]: m for m in (await ws.receive_json())["result"]}
        assert modules["whatsapp"]["status"] == "connected", modules
        assert modules["signal"]["status"] == "connected", modules
        expected_capabilities = ["media_send", "read_receipts", "voice_send"]
        assert modules["whatsapp"]["capabilities"] == expected_capabilities
        assert modules["signal"]["capabilities"] == expected_capabilities
        assert ("ws", {"session": "default", "x-api-key": "geheim"}) == (
            waha_log[0][0],
            {k: v for k, v in waha_log[0][1].items() if k in ("session", "x-api-key")},
        )

        await ws.send_json({"id": 2, "type": "chatassistant/messenger/chats"})
        chats = (await ws.receive_json())["result"]
        assert chats["errors"] == {}, chats
        assert chats["capabilities"] == {
            "signal": expected_capabilities,
            "whatsapp": expected_capabilities,
        }
        by_id = {c["id"]: c for c in chats["chats"]}
        assert by_id["4915112345678@c.us"]["name"] == "Oma"
        assert by_id["4915112345678@c.us"]["unread"] == 2
        assert "status@broadcast" not in by_id

        await ws.send_json({"id": 3, "type": "chatassistant/messenger/subscribe"})
        assert (await ws.receive_json())["success"]

        # incoming messages from both gateways reach the card
        await waha_ws[0].send_str(json.dumps({"event": "message.any", "payload": {
            "id": "m9", "from": "4915112345678@c.us", "fromMe": False, "body": "Essen ist fertig",
            "timestamp": NOW + 10, "_data": {"notifyName": "Oma"}}}))
        await sig_ws[0].send_str(json.dumps({"envelope": {
            "sourceUuid": "2f1c6a0e-7b3d-4c9a-9e51-0d8f4b6a1c22", "sourceNumber": "+491709999999", "sourceName": "Anna",
            "timestamp": NOW * 1000 + 20, "dataMessage": {"timestamp": NOW * 1000 + 20, "message": "Bin gleich da"}}}))
        got: dict[str, dict[str, Any]] = {}
        anna: dict[str, Any] = {}
        while len(got) < 2:
            event = (await asyncio.wait_for(ws.receive_json(), 5))["event"]
            if event.get("type") == "message":
                got[event["module"]] = event["message"]
                if event["module"] == "signal":
                    anna = event["chat"]
        assert anna["name"] == "Anna", anna  # name from the contact list
        assert got["whatsapp"] == {
            "module": "whatsapp",
            "chat_id": "4915112345678@c.us",
            "id": "m9",
            "text": "Essen ist fertig",
            "ts": "2025-12-02T12:53:30+00:00",
            "out": False,
            "sender": "Oma",
            "media": None,
            "read": False,
            "sort": (NOW + 10) * 1000,
            "cursor": NOW + 10,
            "anchor": NOW + 10,
            "reply": None,
            "file": None,
        }
        assert got["signal"] == {
            "module": "signal",
            "chat_id": anna["id"],
            "id": str(NOW * 1000 + 20),
            "text": "Bin gleich da",
            "ts": "2025-12-02T12:53:20.020000+00:00",
            "out": False,
            "sender": "",
            "media": None,
            "read": False,
            "sort": NOW * 1000 + 20,
            "cursor": NOW * 1000 + 20,
            "anchor": NOW * 1000 + 21,
            "reply": None,
            "file": None,
        }

        await ws.send_json({"id": 4, "type": "chatassistant/messenger/messages", "module": "whatsapp", "chat_id": "4915112345678@c.us"})
        msg = await ws.receive_json()
        while msg.get("type") == "event":
            msg = await ws.receive_json()
        texts = [m["text"] for m in msg["result"]["messages"]]
        assert texts == ["Hallo Oma", "Kommst du?"], texts  # oldest first

        await ws.send_json({"id": 5, "type": "chatassistant/messenger/send", "module": "whatsapp", "chat_id": "4915112345678@c.us", "text": "Bin unterwegs"})
        msg = await ws.receive_json()
        while msg.get("type") == "event":
            msg = await ws.receive_json()
        assert msg["success"] and msg["result"]["message"]["text"] == "Bin unterwegs", msg
        assert waha_log[-1] == ("sendText", {"session": "default", "chatId": "4915112345678@c.us", "text": "Bin unterwegs"}, "geheim")

        await ws.send_json({"id": 6, "type": "chatassistant/messenger/send", "module": "signal", "chat_id": anna["id"], "text": "Okay"})
        msg = await ws.receive_json()
        while msg.get("type") == "event":
            msg = await ws.receive_json()
        assert msg["success"], msg
        await ws.send_json({"id": 7, "type": "chatassistant/messenger/chats"})
        msg = await ws.receive_json()
        while msg.get("type") == "event":
            msg = await ws.receive_json()
        signal_chats = [c for c in msg["result"]["chats"] if c["module"] == "signal"]
        assert [c["name"] for c in signal_chats] == ["Anna"], signal_chats
        assert signal_chats[0]["last_text"] == "Okay" and signal_chats[0]["last_out"], signal_chats
        body = sig_log[-1][1]
        assert body["message"] == "Okay" and body["number"] == "+491701234567", body
        assert body["recipients"] in (["2f1c6a0e-7b3d-4c9a-9e51-0d8f4b6a1c22"], ["+491709999999"]), body

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
    finally:
        for sock in waha_ws + sig_ws:
            await sock.close()
        await waha.close()
        await signal.close()
