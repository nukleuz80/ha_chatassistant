"""Media, links and documents of a messenger chat (v2.21.0) in a real Home Assistant.

A fake messenger module with 250 messages is put into the hub; the card's
websocket command chatassistant/messenger/media has to page through the
history, keep only the matching messages (newest first) and hand back a
cursor until the start of the chat is reached.
"""
from __future__ import annotations

from typing import Any

from custom_components.chatassistant.messenger.base import (
    STATUS_CONNECTED,
    MessengerModule,
    message_in_media_kind,
)
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.setup import async_setup_component

DOMAIN = "chatassistant"


def _message(i: int) -> dict[str, Any]:
    """Message i (1 = oldest): every 10th a photo, every 25th a PDF, links at 7, 47, 87 …"""
    msg: dict[str, Any] = {
        "module": "fake",
        "chat_id": "c1",
        "id": i,
        "text": f"Nachricht {i}",
        "ts": f"2026-11-{1 + i // 10:02d}T12:00:00+00:00",
        "out": False,
        "media": None,
        "cursor": i,
        "anchor": i + 1,
    }
    if i % 10 == 0:
        msg["media"] = "photo"
    elif i % 25 == 0:
        msg["media"] = "document"
        msg["file"] = {"name": f"rechnung-{i}.pdf", "size": 1000, "mime": "application/pdf"}
    elif i % 40 == 7:
        msg["text"] = f"Schau mal https://example.com/{i}."
    return msg


class FakeModule(MessengerModule):
    """History of 250 messages, served like Telegram (before = exclusive id)."""

    key = "fake"
    name = "Fake"

    def __init__(self, repeat_oldest: bool = False) -> None:
        super().__init__()
        self.status = STATUS_CONNECTED
        self.messages = [_message(i) for i in range(1, 251)]
        self.calls: list[Any] = []
        self.repeat_oldest = repeat_oldest

    async def async_start(self) -> None:
        """Nothing to connect."""

    async def async_stop(self) -> None:
        """Nothing to disconnect."""

    async def async_list_chats(self, limit: int) -> list[dict[str, Any]]:
        return [{"module": "fake", "id": "c1", "name": "Oma"}]

    async def async_get_messages(
        self, chat_id: str, limit: int, before: int | str | None
    ) -> list[dict[str, Any]]:
        self.calls.append(before)
        # repeat_oldest: like WhatsApp, the cursor message itself comes again
        if before is None:
            older = self.messages
        elif self.repeat_oldest:
            older = [m for m in self.messages if m["id"] <= int(before)]
        else:
            older = [m for m in self.messages if m["id"] < int(before)]
        return older[-limit:]

    async def async_send_text(self, chat_id: str, text: str, reply_to: str | None = None) -> dict[str, Any]:
        raise NotImplementedError

    async def async_mark_read(self, chat_id: str) -> None:
        """Nothing to mark."""

    async def async_get_media(self, chat_id: str, message_id: str) -> tuple[bytes, str]:
        return b"", "image/jpeg"


async def _setup(hass: HomeAssistant) -> None:
    assert await async_setup_component(hass, "http", {})
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    if result["type"] is FlowResultType.FORM:
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    if result.get("step_id") == "card":  # v2.54.0: where the card goes
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"place": "none"})
    assert result["type"] is FlowResultType.CREATE_ENTRY, result
    await hass.async_block_till_done()


async def _media(ws: Any, msg_id: int, kind: str, **extra: Any) -> dict[str, Any]:
    await ws.send_json({"id": msg_id, "type": "chatassistant/messenger/media", "module": "fake", "chat_id": "c1", "kind": kind, **extra})
    msg = await ws.receive_json()
    assert msg["success"], msg
    return msg["result"]


def test_kind_rules() -> None:
    assert message_in_media_kind({"media": "photo"}, "media")
    assert message_in_media_kind({"media": "video"}, "media")
    assert not message_in_media_kind({"media": "sticker"}, "media")
    assert not message_in_media_kind({"media": "voice"}, "docs")
    assert message_in_media_kind({"media": "audio"}, "docs")
    assert message_in_media_kind({"text": "siehe http://x.de/a"}, "links")
    assert message_in_media_kind({"text": "", "links": [{"url": "https://a.b"}]}, "links")
    assert not message_in_media_kind({"text": "kein link"}, "links")


async def test_media_pages_through_history(hass: HomeAssistant, hass_ws_client: Any) -> None:
    await _setup(hass)
    module = FakeModule()
    hass.data[DOMAIN]["messenger_hub"].modules["fake"] = module
    ws = await hass_ws_client()

    # 25 photos in 250 messages; limit 20 stops after the first full page
    first = await _media(ws, 1, "media", limit=20)
    ids = [m["id"] for m in first["items"]]
    assert ids[:3] == [250, 240, 230]  # newest first
    assert len(ids) >= 10 and ids == sorted(ids, reverse=True)
    assert first["next"] is not None

    rest: list[int] = []
    cursor = first["next"]
    for n in range(2, 10):
        page = await _media(ws, n, "media", limit=20, before=cursor)
        rest += [m["id"] for m in page["items"]]
        cursor = page["next"]
        if cursor is None:
            break
    assert cursor is None
    assert sorted(ids + rest, reverse=True) == list(range(250, 0, -10))

    docs = await _media(ws, 20, "docs", limit=100)
    assert [m["id"] for m in docs["items"]] == [225, 175, 125, 75, 25]  # 50, 100 … are photos
    assert docs["next"] is None

    links = await _media(ws, 21, "links", limit=100)
    assert [m["id"] for m in links["items"]] == [247, 207, 167, 127, 87, 47, 7]

    await ws.send_json({"id": 22, "type": "chatassistant/messenger/media", "module": "fake", "chat_id": "c1", "kind": "sticker"})
    assert not (await ws.receive_json())["success"]


async def test_media_survives_repeated_oldest(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """WhatsApp-like gateways repeat the cursor message: no endless loop, no doubles."""
    await _setup(hass)
    module = FakeModule(repeat_oldest=True)
    hass.data[DOMAIN]["messenger_hub"].modules["fake"] = module
    ws = await hass_ws_client()
    res = await _media(ws, 1, "docs", limit=100)
    ids = [m["id"] for m in res["items"]]
    assert ids == [225, 175, 125, 75, 25]
    assert res["next"] is None
    assert len(module.calls) < 10
