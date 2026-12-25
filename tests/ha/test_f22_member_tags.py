"""Tests for F22 group member tags across messenger modules."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from pytest_homeassistant_custom_component.common import MockConfigEntry
from telethon.tl import functions as tl_functions, types as tl_types

from custom_components.chatassistant.const import DOMAIN
from custom_components.chatassistant.messenger import MessengerHub
from custom_components.chatassistant.messenger.base import STATUS_CONNECTED
from custom_components.chatassistant.messenger.discord import DiscordModule
from custom_components.chatassistant.messenger.matrix import MatrixModule, _Room
from custom_components.chatassistant.messenger.signal_cli import SignalModule
from custom_components.chatassistant.messenger.telegram_user import TelegramUserModule
from custom_components.chatassistant.messenger.whatsapp_waha import WahaWhatsAppModule
from custom_components.chatassistant.runtime_data import ChatAssistantRuntimeData
from custom_components.chatassistant.websocket_messenger import (
    async_setup_messenger_websocket,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.setup import async_setup_component


def _attach_hub(hass: HomeAssistant, hub: MessengerHub) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, data={}, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    entry.mock_state(hass, ConfigEntryState.LOADED)
    manager = MagicMock()
    manager.async_unload = AsyncMock()
    manager.user_mutes = MagicMock(is_muted=MagicMock(return_value=False))
    entry.runtime_data = ChatAssistantRuntimeData(
        session_manager=manager,
        stt_bridge=MagicMock(),
        messenger_hub=hub,
        scheduled=MagicMock(),
        transcriber=MagicMock(),
    )
    return entry


async def test_member_tags_read_write_and_events(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """WAHA/Telegram support member_tags; Matrix reads power levels; Signal/Discord reject."""
    assert await async_setup_component(hass, "websocket_api", {})
    async_setup_messenger_websocket(hass)

    hub = MessengerHub(hass)

    wa = WahaWhatsAppModule(hass, hub, "http://waha:3000", "key", "default")
    wa.status = STATUS_CONNECTED
    wa._own_jids = {"491702@c.us"}

    async def _wa_req(
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        timeout: int = 30,
    ) -> Any:
        if method == "GET" and path.endswith("/groups/12345%40g.us"):
            return {
                "subject": "Familie",
                "participants": [
                    {"id": "491701@c.us", "name": "Jan", "isAdmin": True, "tag": "Papa"},
                    {"id": "491702@c.us", "name": "Anna", "isAdmin": False},
                ],
            }
        if method == "PUT" and path.endswith("/participants/v2/tags/my"):
            return True
        if method == "GET" and path.endswith("/participants/v2/tags"):
            return [{"id": "491702@c.us", "tag": "Oma"}, "bad", {"id": "491701@c.us"}]
        return []

    wa._client.request = AsyncMock(side_effect=_wa_req)  # type: ignore[method-assign]

    tg = TelegramUserModule(hass, hub, 123, "hash", "session")
    tg.status = STATUS_CONNECTED
    admin_rights = tl_types.ChatAdminRights(change_info=True, delete_messages=True)

    async def _get_permissions(entity: Any, user: Any) -> Any:
        if user == "user_42":
            return SimpleNamespace(
                is_admin=True,
                participant=SimpleNamespace(admin_rights=admin_rights),
            )
        return SimpleNamespace(
            is_admin=False,
            participant=SimpleNamespace(admin_rights=None),
        )

    tg_client = AsyncMock()
    tg_entity = MagicMock(spec=tl_types.Channel)
    tg_entity.id = 99
    tg_entity.title = "TG Gruppe"
    tg_entity.creator = True
    tg_entity.admin_rights = None
    tg_entity.broadcast = False
    tg_entity.megagroup = True
    tg_peer = tl_types.InputPeerChannel(tg_entity.id, 1)
    tg_client.get_entity = AsyncMock(return_value=tg_entity)
    tg_client.get_participants = AsyncMock(
        return_value=[
            SimpleNamespace(
                id=42,
                first_name="Max",
                last_name="",
                username="max",
                participant=SimpleNamespace(admin_rights=admin_rights, rank="Technik"),
            )
        ]
    )
    tg_client.get_input_entity = AsyncMock(
        side_effect={-1000000000099: tg_peer, 42: "user_42", 43: "user_43"}.__getitem__
    )
    tg_client.get_permissions = AsyncMock(side_effect=_get_permissions)
    tg_client.edit_admin = AsyncMock(return_value=None)
    tg_client.disconnect = AsyncMock(return_value=None)
    tg._client = tg_client

    mx = MatrixModule(
        hass,
        hub,
        {"homeserver": "https://matrix.example", "access_token": "tok", "user_id": "@bot:example"},
    )
    mx.status = STATUS_CONNECTED
    room = _Room()
    room.name = "Matrix Raum"
    room.members = {
        "@admin:example": "AdminUser",
        "@mod:example": "ModUser",
        "@u:example": "User",
    }
    room.power_levels = {
        "users_default": 0,
        "users": {"@admin:example": 100, "@mod:example": 50},
    }
    mx._rooms["!room:example"] = room

    sig = SignalModule(hass, hub, "http://signal:8080", "+491234")
    sig.status = STATUS_CONNECTED
    dc = DiscordModule(hass, hub, {"token": "bot-token"})
    dc.status = STATUS_CONNECTED

    hub.modules = {
        "whatsapp": wa,
        "telegram": tg,
        "matrix": mx,
        "signal": sig,
        "discord": dc,
    }
    _attach_hub(hass, hub)

    assert "member_tags" in wa.capabilities
    assert "member_tags" in tg.capabilities
    assert "member_tags" not in mx.capabilities
    assert "member_tags" not in sig.capabilities
    assert "member_tags" not in dc.capabilities

    wa_info = await wa.async_chat_info("12345@g.us")
    assert wa_info["members"][0]["tag"] == "Papa"
    assert wa_info["members"][1]["tag"] == "Oma"
    assert wa_info["members"][1]["self"] is True
    assert "self" not in wa_info["members"][0]

    tg_info = await tg.async_chat_info("-1000000000099")
    assert tg_info["members"][0]["tag"] == "Technik"
    tg_client.reset_mock()

    mx_info = await mx.async_chat_info("!room:example")
    by_id = {m["id"]: m for m in mx_info["members"]}
    assert by_id["@admin:example"]["tag"] == "Admin"
    assert by_id["@mod:example"]["tag"] == "Moderator"
    assert "tag" not in by_id["@u:example"]

    events: list[dict[str, Any]] = []

    @callback
    def collect(event: dict[str, Any]) -> None:
        # Without @callback the events run in threads, in any order
        events.append(event)

    unsub = async_dispatcher_connect(hass, "chatassistant_messenger_event", collect)
    try:
        client = await hass_ws_client(hass)
        await client.send_json_auto_id(
            {
                "type": "chatassistant/messenger/group_member_tag",
                "module": "whatsapp",
                "chat_id": "12345@g.us",
                "member_id": "491702@c.us",
                "tag": "Gast",
            }
        )
        res_wa = await client.receive_json()
        assert res_wa["success"] is True, res_wa
        assert res_wa["result"] == {
            "chat_id": "12345@g.us",
            "member_id": "491702@c.us",
            "tag": "Gast",
        }

        await client.send_json_auto_id(
            {
                "type": "chatassistant/messenger/group_member_tag",
                "module": "telegram",
                "chat_id": "-1000000000099",
                "member_id": "42",
                "tag": "Leitung",
            }
        )
        res_tg = await client.receive_json()
        assert res_tg["success"] is True, res_tg
        assert tg_client.call_count == 1
        req = tg_client.call_args.args[0]
        assert isinstance(req, tl_functions.channels.EditAdminRequest)
        assert req.admin_rights is admin_rights
        assert req.rank == "Leitung"
        tg_client.edit_admin.assert_not_called()

        # Normal Telegram member must NOT be promoted to admin
        await client.send_json_auto_id(
            {
                "type": "chatassistant/messenger/group_member_tag",
                "module": "telegram",
                "chat_id": "-1000000000099",
                "member_id": "43",
                "tag": "Mitglied",
            }
        )
        res_tg_non_admin = await client.receive_json()
        assert res_tg_non_admin["success"] is False
        assert res_tg_non_admin["error"]["code"] == "messenger_error"
        assert tg_client.call_count == 1
        tg_client.edit_admin.assert_not_called()

        for mod_key, cid in (
            ("matrix", "!room:example"),
            ("signal", "g:abc"),
            ("discord", "123456"),
        ):
            await client.send_json_auto_id(
                {
                    "type": "chatassistant/messenger/group_member_tag",
                    "module": mod_key,
                    "chat_id": cid,
                    "member_id": "u1",
                    "tag": "Rolle",
                }
            )
            res_err = await client.receive_json()
            assert res_err["success"] is False
            assert res_err["error"]["code"] == "messenger_error"

        # Tag length > 32 rejected by schema
        await client.send_json_auto_id(
            {
                "type": "chatassistant/messenger/group_member_tag",
                "module": "whatsapp",
                "chat_id": "12345@g.us",
                "member_id": "491702@c.us",
                "tag": "X" * 33,
            }
        )
        res_long = await client.receive_json()
        assert res_long["success"] is False
    finally:
        unsub()

    msg_events = [e for e in events if e.get("type") == "message"]
    grp_changed = [e for e in events if e.get("type") == "group_changed"]
    assert len(msg_events) == 2
    assert msg_events[0]["message"]["text"] == ""
    assert msg_events[0]["message"]["group_event"] == {
        "type": "member_tag_changed",
        "target": "491702@c.us",
        "value": "Gast",
    }
    assert len(grp_changed) == 2
    assert grp_changed[0]["group_event"]["value"] == "Gast"
