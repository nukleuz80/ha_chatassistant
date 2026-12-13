"""Unit tests for F14 location parsing, HA zone resolution, and sending."""
from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.chatassistant.const import DOMAIN
from custom_components.chatassistant.messenger.base import (
    MessengerError,
    geo_uri_coords,
    location_dict,
    map_url_coords,
    resolve_ha_zone,
)
from custom_components.chatassistant.messenger.discord import DiscordModule
from custom_components.chatassistant.messenger.matrix import MatrixModule
from custom_components.chatassistant.messenger.signal_cli import SignalModule
from custom_components.chatassistant.messenger.telegram_user import TelegramUserModule
from custom_components.chatassistant.messenger.whatsapp_waha import WahaWhatsAppModule
from custom_components.chatassistant.runtime_data import ChatAssistantRuntimeData
from custom_components.chatassistant.websocket_messenger import ws_send_location
from homeassistant.config_entries import ConfigEntryState


def test_location_helpers_and_zone_resolution() -> None:
    """Test coordinate validation, geo URI/map URL parsing, and HA zone matching."""
    assert location_dict(52.52, 13.405, name="Berlin", accuracy=10) == {
        "lat": 52.52,
        "lon": 13.405,
        "name": "Berlin",
        "accuracy": 10.0,
    }
    assert location_dict(91.0, 0.0) is None
    assert location_dict(0.0, 181.0) is None
    assert location_dict("nan", 0.0) is None

    assert geo_uri_coords("geo:52.52,13.405;u=15") == (52.52, 13.405)
    assert geo_uri_coords("https://example.org") is None

    assert map_url_coords("Meet at https://www.openstreetmap.org/?mlat=52.52&mlon=13.405") == (
        52.52,
        13.405,
    )
    assert map_url_coords("https://maps.google.com/?q=48.137,11.575") == (48.137, 11.575)

    hass = MagicMock()
    hass.states.async_all.return_value = [
        SimpleNamespace(
            name="Zuhause",
            attributes={"latitude": 52.52, "longitude": 13.405, "radius": 150},
        )
    ]
    assert resolve_ha_zone(hass, 52.5201, 13.4051) == "Zuhause"
    assert resolve_ha_zone(hass, 48.0, 11.0) is None


def test_location_parsing_across_all_modules(monkeypatch: pytest.MonkeyPatch) -> None:
    """Test receiving/parsing location payloads in Matrix, WAHA, Telegram, Signal, Discord."""
    hass = MagicMock()
    hub = MagicMock()
    hub.is_deleted.return_value = False

    # Matrix m.location
    mx = MatrixModule(
        hass,
        hub,
        {"homeserver": "https://matrix.example.org", "access_token": "t", "user_id": "@a:example.org"},
    )
    mx_msg = mx._message(
        {
            "type": "m.room.message",
            "event_id": "$loc1",
            "sender": "@bob:example.org",
            "origin_server_ts": 1000,
            "content": {"msgtype": "m.location", "body": "Park", "geo_uri": "geo:52.52,13.405"},
        },
        "!r:example.org",
    ).to_dict()
    assert mx_msg["location"] == {"lat": 52.52, "lon": 13.405, "name": "Park"}

    # WhatsApp/WAHA location
    wa = WahaWhatsAppModule(hass, hub, "http://127.0.0.1:3000", "k", "default")
    wa_msg = wa._message(
        {
            "id": "false_1555@c.us_L1",
            "fromMe": False,
            "timestamp": 1700000000,
            "body": "",
            "location": {"latitude": 48.137, "longitude": 11.575, "name": "Town Square"},
        },
        "1555@c.us",
    ).to_dict()
    assert wa_msg["location"] == {"lat": 48.137, "lon": 11.575, "name": "Town Square"}

    # Telegram geo/venue
    tg = TelegramUserModule(hass, hub, 1, "h", "s")
    tg_raw = SimpleNamespace(
        id=42,
        message="",
        date=datetime(2026, 12, 1, 12, 0, tzinfo=UTC),
        out=False,
        sender=SimpleNamespace(),
        media=SimpleNamespace(title="Station", address="Main St"),
        geo=SimpleNamespace(lat=50.11, long=8.68, accuracy_radius=25),
        web_preview=None,
        photo=None,
        sticker=None,
        voice=None,
        video=None,
        video_note=None,
        gif=None,
        audio=None,
        document=None,
        file=None,
        action=None,
        entities=None,
        reply_to=None,
        fwd_from=None,
        edit_date=None,
        reactions=None,
        via_bot_id=None,
    )
    tg._reaction_state = MagicMock(return_value=None)  # type: ignore[method-assign]
    import sys
    from types import ModuleType

    tl_types = ModuleType("telethon.tl.types")
    tl_types.MessageEntityTextUrl = type("MessageEntityTextUrl", (), {})  # type: ignore[attr-defined]
    tl = ModuleType("telethon.tl")
    tl.types = tl_types  # type: ignore[attr-defined]
    utils = ModuleType("telethon.utils")
    utils.get_display_name = lambda e: "Bob"  # type: ignore[attr-defined]
    telethon = ModuleType("telethon")
    telethon.utils = utils  # type: ignore[attr-defined]
    telethon.tl = tl  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "telethon", telethon)
    monkeypatch.setitem(sys.modules, "telethon.tl", tl)
    monkeypatch.setitem(sys.modules, "telethon.tl.types", tl_types)
    monkeypatch.setitem(sys.modules, "telethon.utils", utils)

    tg_msg = tg._message(tg_raw, "200").to_dict()
    assert tg_msg["location"] == {
        "lat": 50.11,
        "lon": 8.68,
        "name": "Station",
        "address": "Main St",
        "accuracy": 25.0,
    }

    # Signal map URL fallback
    sig = SignalModule(hass, hub, "http://127.0.0.1:8080", "+15550000001")
    sig_msg = sig._message(
        {
            "module": "signal",
            "chat_id": "n:15550000002",
            "id": "100",
            "text": "Here: https://maps.google.com/?q=52.52,13.405",
            "ts": "2026-12-01T12:00:00+00:00",
            "out": False,
            "sender": "Bob",
            "read": False,
            "sort": 100,
            "cursor": 100,
        }
    ).to_dict()
    assert sig_msg["location"] == {"lat": 52.52, "lon": 13.405}

    # Discord map URL fallback
    dc = DiscordModule(hass, hub, {"token": "t", "bot_id": "1"})
    dc_msg = dc._message(
        {
            "id": "1300000000000000001",
            "content": "https://www.openstreetmap.org/?mlat=52.52&mlon=13.405",
            "author": {"id": "2", "username": "bob"},
        },
        "700000000000000001",
    ).to_dict()
    assert dc_msg["location"] == {"lat": 52.52, "lon": 13.405}


@pytest.mark.asyncio
async def test_ws_send_location_and_unsupported_error() -> None:
    """Test ws_send_location command, zone enrichment, no HA bus event, and unsupported error."""
    hass = MagicMock()
    hass.states.async_all.return_value = [
        SimpleNamespace(
            name="Zuhause",
            attributes={"latitude": 52.52, "longitude": 13.405, "radius": 200},
        )
    ]
    hub = MagicMock()
    hub.is_deleted.return_value = False
    hub.visible_message.side_effect = lambda m: m
    hass.data = {DOMAIN: {}}
    entry = SimpleNamespace(
        state=ConfigEntryState.LOADED,
        runtime_data=ChatAssistantRuntimeData(
            session_manager=MagicMock(),
            stt_bridge=MagicMock(),
            messenger_hub=hub,
            scheduled=MagicMock(),
            transcriber=MagicMock(),
        ),
    )
    hass.config_entries.async_entries.return_value = [entry]

    handler = ws_send_location.__wrapped__.__wrapped__
    # Unsupported module (Signal) returns error
    sig = SignalModule(hass, hub, "http://127.0.0.1:8080", "+15550000001")
    hub.get.return_value = sig
    conn = MagicMock()
    conn.user = SimpleNamespace(is_admin=True)
    await handler(
        hass,
        conn,
        {
            "id": 1,
            "type": "chatassistant/messenger/send_location",
            "module": "signal",
            "chat_id": "n:1555",
            "lat": 52.52,
            "lon": 13.405,
        },
    )
    conn.send_error.assert_called_once()

    # Supported module (Matrix) sends m.location and enriches HA zone without bus events
    mx = MatrixModule(
        hass,
        hub,
        {"homeserver": "https://matrix.example.org", "access_token": "t", "user_id": "@a:example.org"},
    )
    mx.status = "connected"
    mx._room("!r:example.org")
    mx._client.request = AsyncMock(return_value={"event_id": "$loc_sent"})
    hub.get.return_value = mx
    conn2 = MagicMock()
    conn2.user = SimpleNamespace(is_admin=True)
    await handler(
        hass,
        conn2,
        {
            "id": 2,
            "type": "chatassistant/messenger/send_location",
            "module": "matrix",
            "chat_id": "!r:example.org",
            "lat": 52.52,
            "lon": 13.405,
            "name": "Home",
        },
    )
    conn2.send_result.assert_called_once()
    sent_msg = conn2.send_result.call_args.args[1]["message"]
    assert sent_msg["location"]["zone"] == "Zuhause"
    hass.bus.async_fire.assert_not_called()

    # Direct base unsupported error
    with pytest.raises(MessengerError):
        await sig.async_send_location("n:1555", 52.52, 13.405)
