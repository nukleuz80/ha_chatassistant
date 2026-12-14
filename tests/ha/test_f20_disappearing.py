"""Tests for F20 disappearing messages and view-once media."""

from __future__ import annotations

from datetime import UTC, datetime
import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.chatassistant.archive import MessageArchive
from custom_components.chatassistant.const import DOMAIN
from custom_components.chatassistant.messenger import MessengerHub
from custom_components.chatassistant.messenger.base import (
    STATUS_CONNECTED,
    OutgoingMedia,
)
from custom_components.chatassistant.messenger.discord import DiscordModule
from custom_components.chatassistant.messenger.matrix import MatrixModule
from custom_components.chatassistant.messenger.signal_cli import SignalModule
from custom_components.chatassistant.messenger.telegram_user import TelegramUserModule
from custom_components.chatassistant.messenger.whatsapp_waha import WahaWhatsAppModule
from custom_components.chatassistant.runtime_data import ChatAssistantRuntimeData
from custom_components.chatassistant.websocket_messenger import (
    async_setup_messenger_websocket,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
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


def test_f20_module_capabilities(hass: HomeAssistant) -> None:
    """Only WAHA advertises disappearing and view_once write capabilities."""
    hub = MessengerHub(hass)
    wa = WahaWhatsAppModule(hass, hub, "http://waha:3000", "key", "default")
    tg = TelegramUserModule(hass, hub, 123, "hash", "session")
    sig = SignalModule(hass, hub, "http://signal:8080", "+491234")
    mx = MatrixModule(
        hass,
        hub,
        {"homeserver": "https://matrix.example", "access_token": "tok", "user_id": "@bot:example"},
    )
    dc = DiscordModule(hass, hub, {"token": "bot-token"})

    assert "disappearing" in wa.capabilities
    assert "view_once" in wa.capabilities
    for mod in (tg, sig, mx, dc):
        assert "disappearing" not in mod.capabilities
        assert "view_once" not in mod.capabilities


async def test_waha_chat_timer_and_view_once_ws(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """WAHA supports chat_timer_set/get over WS and view_once media uploads."""
    await async_setup_component(hass, "http", {})
    async_setup_messenger_websocket(hass)

    hub = MessengerHub(hass)
    wa = WahaWhatsAppModule(hass, hub, "http://waha:3000", "key", "default")
    wa.status = STATUS_CONNECTED

    async def _fake_request(
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        timeout: int = 30,
    ) -> Any:
        if method == "PUT" and path.endswith("/disappearing"):
            return {"ok": True}
        if method == "GET" and path.endswith("/chats/overview"):
            return [
                {
                    "id": "49170123456@c.us",
                    "name": "Alice",
                    "ephemeralDuration": 86400,
                }
            ]
        if method == "POST" and path == "/api/sendImage":
            assert json_body is not None
            assert json_body.get("viewOnce") is True
            return {
                "id": "true_49170123456@c.us_VO1",
                "timestamp": 1700000000,
                "fromMe": True,
                "body": "",
                "hasMedia": True,
                "_data": {"isViewOnce": True},
            }
        return {}

    wa._client.request = AsyncMock(side_effect=_fake_request)  # type: ignore[method-assign]
    hub.modules = {"whatsapp": wa}
    _attach_hub(hass, hub)

    client = await hass_ws_client(hass)
    await client.send_json_auto_id(
        {
            "type": "chatassistant/messenger/chat_timer_set",
            "module": "whatsapp",
            "chat_id": "49170123456@c.us",
            "seconds": 86400,
        }
    )
    res_set = await client.receive_json()
    assert res_set["success"] is True
    assert res_set["result"] == {"chat_id": "49170123456@c.us", "seconds": 86400}

    await client.send_json_auto_id(
        {
            "type": "chatassistant/messenger/chat_timer_get",
            "module": "whatsapp",
            "chat_id": "49170123456@c.us",
        }
    )
    res_get = await client.receive_json()
    assert res_get["success"] is True
    assert res_get["result"]["seconds"] == 86400
    assert res_get["result"]["supported"] is True

    # Invalid timer value rejected by schema
    await client.send_json_auto_id(
        {
            "type": "chatassistant/messenger/chat_timer_set",
            "module": "whatsapp",
            "chat_id": "49170123456@c.us",
            "seconds": 123,
        }
    )
    res_bad = await client.receive_json()
    assert res_bad["success"] is False

    # Send view_once image
    sent = await wa.async_send_media(
        "49170123456@c.us",
        OutgoingMedia(b"\x89PNG", "photo.png", "image/png", "photo", view_once=True),
        "",
    )
    assert sent["view_once"] is True

    # Document cannot be sent as view_once
    with pytest.raises(HomeAssistantError):
        await wa.async_send_media(
            "49170123456@c.us",
            OutgoingMedia(b"%PDF", "doc.pdf", "application/pdf", "document", view_once=True),
            "",
        )

    # Incoming ephemeral message
    incoming = wa._message(
        {
            "id": "false_49170123456@c.us_EPH1",
            "timestamp": 1700000100,
            "fromMe": False,
            "body": "Geheim",
            "_data": {
                "message": {
                    "extendedTextMessage": {"contextInfo": {"expiration": 604800}}
                }
            },
        },
        "49170123456@c.us",
    ).to_dict()
    assert incoming["ephemeral"] == {"seconds": 604800, "expires_at": 1700604900}


async def test_telegram_reads_ttl_and_rejects_write(hass: HomeAssistant) -> None:
    """Telegram reads ttl_seconds/ttl_period and rejects view_once send."""
    hub = MessengerHub(hass)
    tg = TelegramUserModule(hass, hub, 123, "hash", "session")
    tg._client = MagicMock()
    tg._user_id = 1
    tg.status = STATUS_CONNECTED

    msg_vo = SimpleNamespace(
        id=10,
        message="",
        date=datetime(2026, 1, 1, 12, 0, tzinfo=UTC),
        out=False,
        sender=SimpleNamespace(id=2, first_name="Bob", last_name="", username="bob"),
        media=SimpleNamespace(
            ttl_seconds=15,
            photo=SimpleNamespace(id=99),
            web_preview=None,
            document=None,
            webpage=None,
            poll=None,
            title=None,
            address=None,
        ),
        action=None,
        entities=None,
        reactions=None,
        reply_to=None,
        fwd_from=None,
        edit_date=None,
        geo=None,
        gif=None,
        document=None,
        mentioned=False,
        ttl_period=None,
        web_preview=None,
        sticker=None,
        photo=SimpleNamespace(id=99, size=100),
    )
    parsed_vo = tg._message(msg_vo, "2").to_dict()
    assert parsed_vo["view_once"] is True
    assert parsed_vo["ephemeral"]["seconds"] == 15

    msg_ttl = SimpleNamespace(
        id=11,
        message="Auto-delete text",
        date=datetime(2026, 1, 1, 12, 5, tzinfo=UTC),
        out=False,
        sender=SimpleNamespace(id=2, first_name="Bob", last_name="", username="bob"),
        media=None,
        action=None,
        entities=None,
        reactions=None,
        reply_to=None,
        fwd_from=None,
        edit_date=None,
        geo=None,
        gif=None,
        document=None,
        mentioned=False,
        ttl_period=86400,
        web_preview=None,
        sticker=None,
        photo=None,
    )
    parsed_ttl = tg._message(msg_ttl, "2").to_dict()
    assert parsed_ttl["ephemeral"]["seconds"] == 86400
    assert "view_once" not in parsed_ttl

    with pytest.raises(HomeAssistantError):
        await tg.async_send_media(
            "2",
            OutgoingMedia(b"\x89PNG", "p.png", "image/png", "photo", view_once=True),
            "",
        )


async def test_signal_matrix_discord_incoming_and_unsupported(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """Signal reads viewOnce/expiresInSeconds; Signal/Matrix/Discord reject timer & view_once."""
    await async_setup_component(hass, "http", {})
    async_setup_messenger_websocket(hass)

    hub = MessengerHub(hass)
    sig = SignalModule(hass, hub, "http://signal:8080", "+491234")
    sig.status = STATUS_CONNECTED
    mx = MatrixModule(
        hass,
        hub,
        {"homeserver": "https://matrix.example", "access_token": "tok", "user_id": "@bot:example"},
    )
    mx.status = STATUS_CONNECTED
    dc = DiscordModule(hass, hub, {"token": "bot-token"})
    dc.status = STATUS_CONNECTED
    hub.modules = {"signal": sig, "matrix": mx, "discord": dc}
    _attach_hub(hass, hub)

    sig._handle_data(
        {"viewOnce": True, "timestamp": 1700000000000, "attachments": [{"id": "a1"}]},
        {"timestamp": 1700000000000},
        "u:+49999",
        "Eve",
        "+49999",
    )
    sig._handle_data(
        {"message": "Kurzlebig", "expiresInSeconds": 3600, "timestamp": 1700000001000},
        {"timestamp": 1700000001000},
        "u:+49999",
        "Eve",
        "+49999",
    )
    msgs = sig._chats["u:+49999"]["messages"]
    assert msgs[0]["view_once"] is True
    assert msgs[0]["att"] is None
    assert msgs[1]["ephemeral"]["seconds"] == 3600

    for mod, target in ((sig, "u:+49999"), (mx, "!room:example"), (dc, "123456")):
        with pytest.raises(HomeAssistantError):
            await mod.async_send_media(
                target,
                OutgoingMedia(b"\x89PNG", "p.png", "image/png", "photo", view_once=True),
                "",
            )

    client = await hass_ws_client(hass)
    for mod_key, cid in (
        ("signal", "u:+49999"),
        ("matrix", "!room:example"),
        ("discord", "123456"),
    ):
        await client.send_json_auto_id(
            {
                "type": "chatassistant/messenger/chat_timer_set",
                "module": mod_key,
                "chat_id": cid,
                "seconds": 86400,
            }
        )
        res = await client.receive_json()
        assert res["success"] is False
        assert res["error"]["code"] == "messenger_error"


async def test_archive_skips_view_once_and_purges_expired(hass: HomeAssistant) -> None:
    """View-once messages are never archived and expired ephemeral messages are purged."""
    archive = MessageArchive(hass)
    now = int(time.time())

    # view_once must never be stored
    inserted_vo = await archive.async_record(
        {
            "module": "whatsapp",
            "chat_id": "49170@c.us",
            "id": "vo_1",
            "ts": now,
            "out": False,
            "text": "Geheimes Foto",
            "media": "photo",
            "view_once": True,
        }
    )
    assert inserted_vo == 0

    # Active ephemeral message is stored, expired ephemeral message is purged on read
    inserted_eph = await archive.async_record_many(
        [
            {
                "module": "whatsapp",
                "chat_id": "49170@c.us",
                "id": "eph_live",
                "ts": now,
                "out": False,
                "text": "Noch sichtbar",
                "ephemeral": {"seconds": 3600, "expires_at": now + 3600},
            },
            {
                "module": "whatsapp",
                "chat_id": "49170@c.us",
                "id": "eph_past",
                "ts": now - 100,
                "out": False,
                "text": "Schon abgelaufen",
                "ephemeral": {"seconds": 10, "expires_at": now - 90},
            },
        ]
    )
    assert inserted_eph == 1

    rows = await archive.async_get_messages("whatsapp", "49170@c.us")
    assert [r["id"] for r in rows] == ["eph_live"]
    assert rows[0]["ephemeral"]["expires_at"] == now + 3600

    # Simulate expiry in DB and verify automatic purge on search/get/stats
    with archive._lock, archive._connect() as conn:
        conn.execute(
            "UPDATE messages SET expires_at = ? WHERE msg_id = 'eph_live'",
            (now - 1,),
        )
    assert await archive.async_get_messages("whatsapp", "49170@c.us") == []
    assert await archive.async_search("sichtbar") == []
    stats = await archive.async_stats()
    assert stats["total_messages"] == 0
