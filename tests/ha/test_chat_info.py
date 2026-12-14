"""Tests for F7 messenger chat info (chatassistant/messenger/chat_info) (#138)."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from telethon.tl import types as tl_types

from custom_components.chatassistant.const import DOMAIN
from custom_components.chatassistant.messenger import MessengerHub
from custom_components.chatassistant.messenger.base import (
    STATUS_CONNECTED,
    MessengerModule,
)
from custom_components.chatassistant.messenger.telegram_user import TelegramUserModule
from custom_components.chatassistant.messenger.whatsapp_waha import WahaWhatsAppModule
from custom_components.chatassistant.mute_store import MUTE_KIND_CHATS
from custom_components.chatassistant.runtime_data import ChatAssistantRuntimeData
from custom_components.chatassistant.websocket_messenger import (
    async_setup_messenger_websocket,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component


class _UnsupportedInfoModule(MessengerModule):
    """Module without async_chat_info override (uses base unsupported default)."""

    def __init__(self, key: str = "signal") -> None:
        super().__init__()
        self.key = key
        self.name = key.title()
        self.status = STATUS_CONNECTED

    async def async_start(self) -> None:
        self.status = STATUS_CONNECTED

    async def async_stop(self) -> None:
        return None

    async def async_list_chats(self, limit: int) -> list[dict[str, Any]]:
        return [
            {
                "module": self.key,
                "id": "s1",
                "name": "Signal Gruppe",
                "kind": "group",
                "pinned": True,
                "muted": False,
            }
        ]

    async def async_get_messages(
        self, chat_id: str, limit: int, before: int | str | None = None
    ) -> list[dict[str, Any]]:
        return [
            {"id": "1", "media": "photo", "text": ""},
            {"id": "2", "media": None, "text": "Siehe https://example.org"},
        ]

    async def async_send_text(
        self,
        chat_id: str,
        text: str,
        reply_to: int | str | None = None,
        mentions: list[str] | None = None,
    ) -> dict[str, Any]:
        return {}

    async def async_mark_read(self, chat_id: str) -> None:
        return None

    async def async_get_media(self, chat_id: str, message_id: str) -> tuple[bytes, str]:
        return b"", "application/octet-stream"


def _attach_hub(
    hass: HomeAssistant, hub: MessengerHub, *, user_mutes: Any = None
) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, data={}, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    entry.mock_state(hass, ConfigEntryState.LOADED)
    manager = MagicMock()
    manager.async_unload = AsyncMock()
    manager.user_mutes = user_mutes or MagicMock(is_muted=MagicMock(return_value=False))
    entry.runtime_data = ChatAssistantRuntimeData(
        session_manager=manager,
        stt_bridge=MagicMock(),
        messenger_hub=hub,
        scheduled=MagicMock(),
        transcriber=MagicMock(),
    )
    return entry


@pytest.mark.asyncio
async def test_chat_info_waha_group_members_mute_pin_and_counts(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """WAHA group returns metadata, admin members, mute from store, pin, and counts."""
    assert await async_setup_component(hass, "websocket_api", {})
    hub = MessengerHub(hass)
    wa = WahaWhatsAppModule(hass, hub, "http://127.0.0.1:3000", "key", "default")
    wa.status = STATUS_CONNECTED

    async def fake_request(method: str, path: str, **_kwargs: Any) -> Any:
        if path.endswith("/chats/overview"):
            return [
                {
                    "id": "120363@g.us",
                    "name": "Familie",
                    "pinned": True,
                    "isMuted": False,
                    "picture": "https://cdn.example/avatar.jpg",
                }
            ]
        if "/groups/" in path:
            return {
                "subject": "Familie Chat",
                "description": "Wichtige Infos",
                "participants": [
                    {"id": "111@c.us", "name": "Alice", "isAdmin": True},
                    {"id": "222@c.us", "pushName": "Bob", "isAdmin": False},
                ],
            }
        if path.endswith("/messages"):
            return []
        return {}

    wa._client.request = AsyncMock(side_effect=fake_request)
    hub.modules["whatsapp"] = wa

    await hub.archive.async_record_many(
        [
            {"module": "whatsapp", "chat_id": "120363@g.us", "id": "m1", "media": "photo", "text": ""},
            {"module": "whatsapp", "chat_id": "120363@g.us", "id": "m2", "media": "document", "text": "", "file": {"name": "a.pdf"}},
            {"module": "whatsapp", "chat_id": "120363@g.us", "id": "m3", "media": None, "text": "https://example.com"},
        ],
        chat_name="Familie Chat",
    )

    user_mutes = MagicMock()
    user_mutes.is_muted.side_effect = (
        lambda _uid, kind, target: kind == MUTE_KIND_CHATS and target == "whatsapp:120363@g.us"
    )
    _attach_hub(hass, hub, user_mutes=user_mutes)
    async_setup_messenger_websocket(hass)
    client = await hass_ws_client(hass)

    await client.send_json(
        {"id": 1, "type": "chatassistant/messenger/chat_info", "module": "whatsapp", "chat_id": "120363@g.us"}
    )
    res = await client.receive_json()
    assert res["success"] is True, res
    info = res["result"]
    assert info["name"] == "Familie Chat"
    assert info["kind"] == "group"
    assert info["description"] == "Wichtige Infos"
    assert info["avatar"] == "https://cdn.example/avatar.jpg"
    assert info["pinned"] is True
    assert info["muted"] is True
    assert info["counts"] == {"media": 1, "documents": 1, "links": 1}
    assert info["members"] == [
        {"id": "111@c.us", "name": "Alice", "admin": True},
        {"id": "222@c.us", "name": "Bob"},
    ]


@pytest.mark.asyncio
async def test_chat_info_telegram_direct_and_restricted_channel(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """Telegram returns members for direct/open chats and omits members when restricted."""
    assert await async_setup_component(hass, "websocket_api", {})
    hub = MessengerHub(hass)
    tg = TelegramUserModule(hass, hub, 1, "hash", "session")
    tg.status = STATUS_CONNECTED

    dm_entity = tl_types.User(id=42, first_name="Clara", last_name="", username="clara")
    ch_entity = tl_types.Channel(
        id=123456,
        title="News Kanal",
        photo=tl_types.ChatPhotoEmpty(),
        date=None,
        broadcast=True,
        megagroup=False,
    )
    ch_entity.about = "Kanal-Info"

    dm_peer = tl_types.InputPeerUser(dm_entity.id, 1)
    ch_peer = tl_types.InputPeerChannel(ch_entity.id, 1)

    async def fake_participants(entity: Any, limit: int = 100) -> list[Any]:
        raise PermissionError("ChatAdminRequiredError")

    tg._client = SimpleNamespace(
        get_input_entity=AsyncMock(
            side_effect={42: dm_peer, -1000000123456: ch_peer}.__getitem__
        ),
        get_entity=AsyncMock(
            side_effect=lambda peer: dm_entity if peer == dm_peer else ch_entity
        ),
        get_participants=AsyncMock(side_effect=fake_participants),
        get_messages=AsyncMock(return_value=[]),
        disconnect=AsyncMock(),
    )
    tg.async_get_messages = AsyncMock(return_value=[])  # type: ignore[method-assign]
    hub.modules["telegram"] = tg

    _attach_hub(hass, hub)
    async_setup_messenger_websocket(hass)
    client = await hass_ws_client(hass)

    await client.send_json(
        {"id": 1, "type": "chatassistant/messenger/chat_info", "module": "telegram", "chat_id": "42"}
    )
    dm_res = await client.receive_json()
    assert dm_res["success"] is True
    assert dm_res["result"]["kind"] == "direct"
    assert dm_res["result"]["members"] == [{"id": "42", "name": "Clara"}]

    await client.send_json(
        {
            "id": 2,
            "type": "chatassistant/messenger/chat_info",
            "module": "telegram",
            "chat_id": "-1000000123456",
        }
    )
    ch_res = await client.receive_json()
    assert ch_res["success"] is True
    assert ch_res["result"]["kind"] == "channel"
    assert ch_res["result"]["description"] == "Kanal-Info"
    assert "members" not in ch_res["result"]


@pytest.mark.asyncio
async def test_chat_info_unsupported_module_omits_members_and_checks_permissions(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
) -> None:
    """Unsupported modules fall back cleanly without members; non-admins are rejected."""
    assert await async_setup_component(hass, "websocket_api", {})
    hub = MessengerHub(hass)
    hub.modules["signal"] = _UnsupportedInfoModule("signal")

    _attach_hub(hass, hub)
    async_setup_messenger_websocket(hass)

    guest = await hass_ws_client(hass, hass_read_only_access_token)
    await guest.send_json(
        {"id": 1, "type": "chatassistant/messenger/chat_info", "module": "signal", "chat_id": "s1"}
    )
    guest_res = await guest.receive_json()
    assert guest_res["success"] is False
    assert guest_res["error"]["code"] == "unauthorized"

    admin = await hass_ws_client(hass)
    await admin.send_json(
        {"id": 2, "type": "chatassistant/messenger/chat_info", "module": "signal", "chat_id": "s1"}
    )
    res = await admin.receive_json()
    assert res["success"] is True, res
    info = res["result"]
    assert info["name"] == "Signal Gruppe"
    assert info["kind"] == "group"
    assert info["pinned"] is True
    assert "members" not in info
    assert info["counts"] == {"media": 1, "documents": 0, "links": 1}

    await admin.send_json(
        {"id": 3, "type": "chatassistant/messenger/chat_info", "module": "unknown", "chat_id": "x"}
    )
    err_res = await admin.receive_json()
    assert err_res["success"] is False
    assert err_res["error"]["code"] == "messenger_error"
