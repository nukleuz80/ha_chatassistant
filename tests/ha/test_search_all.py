"""Tests for F6 global messenger search (chatassistant/messenger/search_all) (#138)."""

from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import MagicMock

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.chatassistant import websocket_messenger
from custom_components.chatassistant.const import DOMAIN
from custom_components.chatassistant.messenger import MessengerHub
from custom_components.chatassistant.messenger.base import (
    STATUS_CONNECTED,
    MessengerModule,
)
from custom_components.chatassistant.runtime_data import ChatAssistantRuntimeData
from custom_components.chatassistant.websocket_messenger import (
    async_setup_messenger_websocket,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component


class _FakeSearchModule(MessengerModule):
    """Minimal in-memory module for search_all tests."""

    def __init__(
        self,
        key: str,
        chats: list[dict[str, Any]],
        messages_by_chat: dict[str, list[dict[str, Any]]],
        delay: float = 0.0,
    ) -> None:
        super().__init__()
        self.key = key
        self.name = key.title()
        self.status = STATUS_CONNECTED
        self._chats = chats
        self._messages = messages_by_chat
        self._delay = delay

    async def async_start(self) -> None:
        self.status = STATUS_CONNECTED

    async def async_stop(self) -> None:
        return None

    async def async_list_chats(self, limit: int) -> list[dict[str, Any]]:
        if self._delay:
            await asyncio.sleep(self._delay)
        return self._chats[:limit]

    async def async_get_messages(
        self, chat_id: str, limit: int, before: int | str | None = None
    ) -> list[dict[str, Any]]:
        return []

    async def async_send_text(
        self,
        chat_id: str,
        text: str,
        reply_to: int | str | None = None,
        mentions: list[str] | None = None,
    ) -> dict[str, Any]:
        return {}

    async def async_search(
        self, chat_id: str, query: str, limit: int
    ) -> list[dict[str, Any]]:
        if self._delay:
            await asyncio.sleep(self._delay)
        q = query.casefold()
        return [
            m
            for m in self._messages.get(chat_id, [])
            if q in str(m.get("text") or "").casefold()
            or q in str(m.get("sender") or "").casefold()
        ][:limit]

    async def async_mark_read(self, chat_id: str) -> None:
        return None

    async def async_get_media(self, chat_id: str, message_id: str) -> tuple[bytes, str]:
        return b"", "application/octet-stream"


def _attach_hub(hass: HomeAssistant, hub: MessengerHub) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, data={}, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    entry.mock_state(hass, ConfigEntryState.LOADED)
    entry.runtime_data = ChatAssistantRuntimeData(
        session_manager=MagicMock(),
        stt_bridge=MagicMock(),
        messenger_hub=hub,
        scheduled=MagicMock(),
        transcriber=MagicMock(),
    )
    return entry


@pytest.mark.asyncio
async def test_search_all_multi_module_archive_dedup_kinds_and_paging(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """search_all merges live modules + archive, deduplicates, filters kinds, and pages."""
    assert await async_setup_component(hass, "websocket_api", {})
    hub = MessengerHub(hass)
    hub.archive.configure(True, 30)

    wa_mod = _FakeSearchModule(
        "whatsapp",
        chats=[{"id": "123@c.us", "name": "Familie"}],
        messages_by_chat={
            "123@c.us": [
                {
                    "module": "whatsapp",
                    "chat_id": "123@c.us",
                    "id": "true_123@c.us_M4",
                    "text": "Schau mal https://example.org/vertrag Vertrag",
                    "ts": "2026-12-10T10:04:00+00:00",
                    "sender": "Alex",
                    "out": False,
                    "link": {"url": "https://example.org/vertrag", "title": "Vertrag"},
                    "anchor": "true_123@c.us_M4",
                },
                {
                    "module": "whatsapp",
                    "chat_id": "123@c.us",
                    "id": "true_123@c.us_M2",
                    "text": "Foto vom Vertrag liegt bei",
                    "ts": "2026-12-10T10:02:00+00:00",
                    "sender": "Alex",
                    "out": False,
                    "media": "photo",
                    "file": {"name": "vertrag.jpg", "size": 100, "mime": "image/jpeg"},
                },
            ]
        },
    )
    tg_mod = _FakeSearchModule(
        "telegram",
        chats=[{"id": "99", "name": "Arbeit"}],
        messages_by_chat={
            "99": [
                {
                    "module": "telegram",
                    "chat_id": "99",
                    "id": "300",
                    "text": "Vertrag im Anhang",
                    "ts": "2026-12-10T10:03:00+00:00",
                    "sender": "Mia",
                    "out": False,
                    "media": "document",
                    "file": {"name": "vertrag.pdf", "size": 200, "mime": "application/pdf"},
                },
            ]
        },
    )
    hub.modules["whatsapp"] = wa_mod
    hub.modules["telegram"] = tg_mod

    # Archive has a duplicate of WA M4 (with older sender label) plus an older text hit M1
    await hub.archive.async_record_many(
        [
            {
                "module": "whatsapp",
                "chat_id": "123@c.us",
                "id": "true_123@c.us_M4",
                "text": "Schau mal https://example.org/vertrag Vertrag",
                "ts": "2026-12-10T10:04:00+00:00",
                "sender": "Alt-Archiv",
                "out": False,
            },
            {
                "module": "whatsapp",
                "chat_id": "123@c.us",
                "id": "true_123@c.us_M1",
                "text": "Bitte Vertrag prüfen",
                "ts": "2026-12-10T10:01:00+00:00",
                "sender": "Ben",
                "out": True,
            },
        ],
        chat_name="Familie",
    )

    _attach_hub(hass, hub)
    async_setup_messenger_websocket(hass)
    client = await hass_ws_client(hass)

    # 1) Page 1 (limit=2): newest 2 hits across WA + TG, deduplicated
    await client.send_json(
        {"id": 1, "type": "chatassistant/messenger/search_all", "query": "Vertrag", "limit": 2}
    )
    res1 = await client.receive_json()
    assert res1["success"] is True
    p1 = res1["result"]
    assert p1["errors"] == {}
    assert p1["has_more"] is True
    assert p1["next_before"] is not None
    assert [m["message_id"] for m in p1["messages"]] == ["true_123@c.us_M4", "300"]
    # Live won over archive duplicate
    assert p1["messages"][0]["sender"] == "Alex"
    assert p1["messages"][0]["kind"] == "link"
    assert p1["messages"][0]["chat_name"] == "Familie"
    assert p1["messages"][0]["anchor"] == "true_123@c.us_M4"
    # Snippet uses plain-text offsets, no HTML
    snippet = p1["messages"][0]["snippet"]
    assert "<" not in snippet["text"]
    assert snippet["matches"]
    first_match = snippet["matches"][0]
    assert (
        snippet["text"][first_match["start"] : first_match["end"]].casefold()
        == "vertrag"
    )
    assert p1["messages"][1]["kind"] == "document"

    # 2) Page 2 with before=next_before returns remaining hits (WA live M2 + Archive M1)
    await client.send_json(
        {
            "id": 2,
            "type": "chatassistant/messenger/search_all",
            "query": "Vertrag",
            "limit": 2,
            "before": p1["next_before"],
        }
    )
    res2 = await client.receive_json()
    assert res2["success"] is True
    p2 = res2["result"]
    assert p2["has_more"] is False
    assert [m["message_id"] for m in p2["messages"]] == [
        "true_123@c.us_M2",
        "true_123@c.us_M1",
    ]
    assert [m["kind"] for m in p2["messages"]] == ["media", "text"]

    # 3) Kind filter: only document
    await client.send_json(
        {
            "id": 3,
            "type": "chatassistant/messenger/search_all",
            "query": "Vertrag",
            "kinds": ["document"],
        }
    )
    res3 = await client.receive_json()
    assert res3["success"] is True
    assert [m["message_id"] for m in res3["result"]["messages"]] == ["300"]


@pytest.mark.asyncio
async def test_search_all_module_timeout_does_not_block_other_modules(
    hass: HomeAssistant,
    hass_ws_client: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A slow module records errors[module]='timeout' while fast modules succeed."""
    assert await async_setup_component(hass, "websocket_api", {})
    monkeypatch.setattr(websocket_messenger, "SEARCH_ALL_MODULE_TIMEOUT", 0.05)

    hub = MessengerHub(hass)
    hub.modules["whatsapp"] = _FakeSearchModule(
        "whatsapp",
        chats=[{"id": "1@c.us", "name": "Fast"}],
        messages_by_chat={
            "1@c.us": [
                {
                    "module": "whatsapp",
                    "chat_id": "1@c.us",
                    "id": "m1",
                    "text": "Treffer schnell",
                    "ts": "2026-12-10T10:00:00+00:00",
                    "sender": "Sam",
                    "out": False,
                }
            ]
        },
    )
    hub.modules["signal"] = _FakeSearchModule(
        "signal",
        chats=[{"id": "s1", "name": "Slow"}],
        messages_by_chat={},
        delay=0.5,
    )
    _attach_hub(hass, hub)
    async_setup_messenger_websocket(hass)
    client = await hass_ws_client(hass)

    await client.send_json(
        {"id": 1, "type": "chatassistant/messenger/search_all", "query": "Treffer"}
    )
    res = await client.receive_json()
    assert res["success"] is True
    assert res["result"]["errors"] == {"signal": "timeout"}
    assert [m["message_id"] for m in res["result"]["messages"]] == ["m1"]


@pytest.mark.asyncio
async def test_search_all_permissions_and_private_owner_filtering(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
) -> None:
    """Non-admin users are rejected and other users' private chats are never returned."""
    assert await async_setup_component(hass, "websocket_api", {})
    hub = MessengerHub(hass)
    hub.modules["whatsapp"] = _FakeSearchModule(
        "whatsapp",
        chats=[
            {"id": "shared", "name": "Shared"},
            {"id": "priv_other", "name": "Secret", "owner": "other-user-id"},
        ],
        messages_by_chat={
            "shared": [
                {
                    "module": "whatsapp",
                    "chat_id": "shared",
                    "id": "pub_1",
                    "text": "Geheimwort öffentlich",
                    "ts": "2026-12-10T10:00:00+00:00",
                    "sender": "Team",
                    "out": False,
                }
            ],
            "priv_other": [
                {
                    "module": "whatsapp",
                    "chat_id": "priv_other",
                    "id": "priv_1",
                    "text": "Geheimwort privat",
                    "ts": "2026-12-10T10:05:00+00:00",
                    "sender": "Other",
                    "out": False,
                }
            ],
        },
    )
    _attach_hub(hass, hub)
    async_setup_messenger_websocket(hass)

    guest = await hass_ws_client(hass, hass_read_only_access_token)
    await guest.send_json(
        {"id": 1, "type": "chatassistant/messenger/search_all", "query": "Geheimwort"}
    )
    guest_res = await guest.receive_json()
    assert guest_res["success"] is False
    assert guest_res["error"]["code"] == "unauthorized"

    admin = await hass_ws_client(hass)
    await admin.send_json(
        {"id": 2, "type": "chatassistant/messenger/search_all", "query": "Geheimwort"}
    )
    admin_res = await admin.receive_json()
    assert admin_res["success"] is True
    assert [m["message_id"] for m in admin_res["result"]["messages"]] == ["pub_1"]


@pytest.mark.asyncio
async def test_search_all_deep_archive_paging_over_100_hits(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """Paging with before reaches >100 archive hits cleanly across 3 pages."""
    assert await async_setup_component(hass, "websocket_api", {})
    hub = MessengerHub(hass)
    hub.archive.configure(True, 30)

    base_ts = 1_700_000_000
    messages = [
        {
            "module": "whatsapp",
            "chat_id": "123@c.us",
            "id": f"arch_{i:03d}",
            "text": f"Archivtest Eintrag {i}",
            "ts": base_ts + i,
            "sender": "Alex",
            "out": False,
        }
        for i in range(120)
    ]
    await hub.archive.async_record_many(messages, chat_name="Archiv")

    _attach_hub(hass, hub)
    async_setup_messenger_websocket(hass)
    client = await hass_ws_client(hass)

    collected: list[str] = []
    before: str | None = None
    for page_idx in range(3):
        payload: dict[str, Any] = {
            "id": page_idx + 1,
            "type": "chatassistant/messenger/search_all",
            "query": "Archivtest",
            "limit": 40,
        }
        if before is not None:
            payload["before"] = before
        await client.send_json(payload)
        res = await client.receive_json()
        assert res["success"] is True
        result = res["result"]
        assert len(result["messages"]) == 40
        collected.extend(m["message_id"] for m in result["messages"])
        if page_idx < 2:
            assert result["has_more"] is True
            assert result["next_before"] is not None
            before = result["next_before"]
        else:
            assert result["has_more"] is False

    assert collected == [f"arch_{i:03d}" for i in range(119, -1, -1)]
