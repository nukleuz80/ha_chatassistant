from __future__ import annotations

import base64
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from telethon.tl import types as tl_types

from custom_components.chatassistant.const import DOMAIN
from custom_components.chatassistant.messenger import MessengerHub
from custom_components.chatassistant.messenger.base import (
    STATUS_CONNECTED,
    DisappearingUnsupportedError,
    GroupCreateUnsupportedError,
    MessageDeleteNotAllowed,
    MessageEditNotAllowed,
    MessageForwardNotAllowed,
    MessengerError,
    MessengerMessage,
    MessengerModule,
    OutgoingMedia,
    PollUnsupportedError,
    build_search_snippet,
    ephemeral_dict,
    geo_uri_coords,
    location_dict,
    map_url_coords,
    message_in_media_kind,
    resolve_ha_zone,
)
from custom_components.chatassistant.messenger.matrix import MatrixModule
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


class _UnsupportedGroupModule(MessengerModule):
    """Module without group management support."""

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
        return []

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

    async def async_mark_read(self, chat_id: str) -> None:
        return None

    async def async_get_media(self, chat_id: str, message_id: str) -> tuple[bytes, str]:
        return b"", "application/octet-stream"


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


@pytest.mark.asyncio
async def test_group_management_waha(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """WAHA group_update, group_members, group_admin, group_leave and chat_info flags."""
    assert await async_setup_component(hass, "websocket_api", {})
    hub = MessengerHub(hass)
    wa = WahaWhatsAppModule(hass, hub, "http://127.0.0.1:3000", "key", "default")
    wa.status = STATUS_CONNECTED
    wa._own_jids = {"111@c.us"}

    calls: list[tuple[str, str, Any]] = []

    async def fake_request(method: str, path: str, **kwargs: Any) -> Any:
        calls.append((method, path, kwargs.get("json_body")))
        if path.endswith("/chats/overview"):
            return [{"id": "120363@g.us", "name": "Familie"}]
        if path.endswith("/groups/120363%40g.us"):
            return {
                "subject": "Familie",
                "participants": [
                    {"id": "111@c.us", "name": "Ich", "isAdmin": True},
                    {"id": "222@c.us", "name": "Bob", "isAdmin": False},
                ],
            }
        if path.endswith("/messages"):
            return []
        return {}

    wa._client.request = AsyncMock(side_effect=fake_request)
    hub.modules["whatsapp"] = wa
    _attach_hub(hass, hub)
    async_setup_messenger_websocket(hass)
    client = await hass_ws_client(hass)

    await client.send_json(
        {"id": 1, "type": "chatassistant/messenger/chat_info", "module": "whatsapp", "chat_id": "120363@g.us"}
    )
    info_res = await client.receive_json()
    assert info_res["success"] is True
    assert info_res["result"]["is_admin"] is True
    assert info_res["result"]["can_manage"] is True

    avatar_b64 = base64.b64encode(b"fakejpeg").decode("ascii")
    await client.send_json(
        {
            "id": 2,
            "type": "chatassistant/messenger/group_update",
            "module": "whatsapp",
            "chat_id": "120363@g.us",
            "name": "Neu",
            "description": "Beschreibung",
            "avatar_base64": avatar_b64,
        }
    )
    res_up = await client.receive_json()
    assert res_up["success"] is True
    assert res_up["result"]["updated"] == {
        "name": "Neu",
        "description": "Beschreibung",
        "avatar": True,
    }

    await client.send_json(
        {
            "id": 3,
            "type": "chatassistant/messenger/group_members",
            "module": "whatsapp",
            "chat_id": "120363@g.us",
            "action": "add",
            "member_ids": ["333@c.us"],
        }
    )
    assert (await client.receive_json())["success"] is True

    await client.send_json(
        {
            "id": 4,
            "type": "chatassistant/messenger/group_admin",
            "module": "whatsapp",
            "chat_id": "120363@g.us",
            "member_id": "222@c.us",
            "admin": True,
        }
    )
    assert (await client.receive_json())["result"] == {"member_id": "222@c.us", "admin": True}

    await client.send_json(
        {
            "id": 5,
            "type": "chatassistant/messenger/group_leave",
            "module": "whatsapp",
            "chat_id": "120363@g.us",
        }
    )
    assert (await client.receive_json())["result"] == {"left": True}
    assert any(p.endswith("/participants/add") for _, p, _ in calls)
    assert any(p.endswith("/admin/promote") for _, p, _ in calls)
    assert any(p.endswith("/leave") for _, p, _ in calls)


@pytest.mark.asyncio
async def test_group_management_telegram(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """Telegram group_update, group_members, group_admin, group_leave and chat_info flags."""
    assert await async_setup_component(hass, "websocket_api", {})
    hub = MessengerHub(hass)
    tg = TelegramUserModule(hass, hub, 1, "hash", "session")
    tg.status = STATUS_CONNECTED

    channel = tl_types.Channel(
        id=999,
        title="Team",
        photo=tl_types.ChatPhotoEmpty(),
        date=None,
        broadcast=False,
        megagroup=True,
        creator=True,
    )
    tg.async_get_messages = AsyncMock(return_value=[])  # type: ignore[method-assign]
    tg_client = AsyncMock()
    tg_client.get_participants = AsyncMock(return_value=[])
    peer = tl_types.InputPeerChannel(999, 1)
    tg_client.get_input_entity = AsyncMock(
        side_effect=lambda entity: "peer_42" if entity == 42 else peer
    )
    tg_client.get_entity = AsyncMock(return_value=channel)
    tg_client.upload_file = AsyncMock(return_value="uploaded_photo")
    tg_client.edit_admin = AsyncMock()
    tg_client.kick_participant = AsyncMock()
    tg_client.disconnect = AsyncMock()
    tg._client = tg_client

    hub.modules["telegram"] = tg
    _attach_hub(hass, hub)
    async_setup_messenger_websocket(hass)
    client = await hass_ws_client(hass)

    await client.send_json(
        {"id": 1, "type": "chatassistant/messenger/chat_info", "module": "telegram", "chat_id": "-100999"}
    )
    info = (await client.receive_json())["result"]
    assert info["is_admin"] is True
    assert info["can_manage"] is True

    await client.send_json(
        {
            "id": 2,
            "type": "chatassistant/messenger/group_update",
            "module": "telegram",
            "chat_id": "-100999",
            "name": "Team Neu",
            "description": "Neues Thema",
        }
    )
    assert (await client.receive_json())["success"] is True

    await client.send_json(
        {
            "id": 3,
            "type": "chatassistant/messenger/group_members",
            "module": "telegram",
            "chat_id": "-100999",
            "action": "remove",
            "member_ids": ["42"],
        }
    )
    assert (await client.receive_json())["success"] is True
    tg_client.kick_participant.assert_awaited_once()

    await client.send_json(
        {
            "id": 4,
            "type": "chatassistant/messenger/group_admin",
            "module": "telegram",
            "chat_id": "-100999",
            "member_id": "42",
            "admin": False,
        }
    )
    assert (await client.receive_json())["success"] is True
    tg_client.edit_admin.assert_awaited_once_with(channel, "peer_42", is_admin=False)

    await client.send_json(
        {
            "id": 5,
            "type": "chatassistant/messenger/group_leave",
            "module": "telegram",
            "chat_id": "-100999",
        }
    )
    assert (await client.receive_json())["result"] == {"left": True}


@pytest.mark.asyncio
async def test_group_management_matrix_encrypted_and_unencrypted(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """Matrix allows management in unencrypted rooms and blocks encrypted rooms."""
    assert await async_setup_component(hass, "websocket_api", {})
    hub = MessengerHub(hass)
    mx = MatrixModule(
        hass,
        hub,
        {"homeserver": "https://matrix.example.org", "access_token": "t", "user_id": "@alice:example.org"},
    )
    mx.status = STATUS_CONNECTED

    open_room = mx._room("!open:example.org")
    open_room.name = "Offen"
    open_room.power_levels = {"users": {"@alice:example.org": 100}, "users_default": 0}
    open_room.members["@alice:example.org"] = "Alice"
    open_room.members["@bob:example.org"] = "Bob"

    enc_room = mx._room("!enc:example.org")
    enc_room.name = "Geheim"
    enc_room.encrypted = True
    enc_room.power_levels = {"users": {"@alice:example.org": 100}, "users_default": 0}

    async def fake_mx(method: str, path: str, **_kwargs: Any) -> Any:
        if path.endswith("/m.room.power_levels") and method == "GET":
            return {"users": {"@alice:example.org": 100}, "users_default": 0}
        if path.endswith("/upload"):
            return {"content_uri": "mxc://example.org/new_avatar"}
        return {}

    mx._client.request = AsyncMock(side_effect=fake_mx)
    hub.modules["matrix"] = mx
    _attach_hub(hass, hub)
    async_setup_messenger_websocket(hass)
    client = await hass_ws_client(hass)

    await client.send_json(
        {"id": 1, "type": "chatassistant/messenger/chat_info", "module": "matrix", "chat_id": "!open:example.org"}
    )
    open_info = (await client.receive_json())["result"]
    assert open_info["is_admin"] is True
    assert open_info["can_manage"] is True

    await client.send_json(
        {"id": 2, "type": "chatassistant/messenger/chat_info", "module": "matrix", "chat_id": "!enc:example.org"}
    )
    enc_info = (await client.receive_json())["result"]
    assert enc_info["can_manage"] is False

    await client.send_json(
        {
            "id": 3,
            "type": "chatassistant/messenger/group_update",
            "module": "matrix",
            "chat_id": "!enc:example.org",
            "name": "Blockiert",
        }
    )
    enc_err = await client.receive_json()
    assert enc_err["success"] is False
    assert enc_err["error"]["code"] == "messenger_error"

    await client.send_json(
        {
            "id": 4,
            "type": "chatassistant/messenger/group_admin",
            "module": "matrix",
            "chat_id": "!open:example.org",
            "member_id": "@bob:example.org",
            "admin": True,
        }
    )
    assert (await client.receive_json())["result"] == {"member_id": "@bob:example.org", "admin": True}
    assert open_room.power_levels["users"]["@bob:example.org"] == 50


@pytest.mark.asyncio
async def test_group_management_unsupported_and_permissions(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
) -> None:
    """Unsupported modules return translated error and non-admins are rejected."""
    assert await async_setup_component(hass, "websocket_api", {})
    hub = MessengerHub(hass)
    hub.modules["signal"] = _UnsupportedGroupModule("signal")
    _attach_hub(hass, hub)
    async_setup_messenger_websocket(hass)

    guest = await hass_ws_client(hass, hass_read_only_access_token)
    for idx, payload in enumerate(
        [
            {"type": "chatassistant/messenger/group_update", "module": "signal", "chat_id": "g1", "name": "X"},
            {"type": "chatassistant/messenger/group_members", "module": "signal", "chat_id": "g1", "action": "add", "member_ids": ["u1"]},
            {"type": "chatassistant/messenger/group_admin", "module": "signal", "chat_id": "g1", "member_id": "u1", "admin": True},
            {"type": "chatassistant/messenger/group_leave", "module": "signal", "chat_id": "g1"},
        ],
        start=1,
    ):
        await guest.send_json({"id": idx, **payload})
        res = await guest.receive_json()
        assert res["success"] is False
        assert res["error"]["code"] == "unauthorized"

    admin = await hass_ws_client(hass)
    await admin.send_json(
        {"id": 10, "type": "chatassistant/messenger/group_leave", "module": "signal", "chat_id": "g1"}
    )
    err = await admin.receive_json()
    assert err["success"] is False
    assert err["error"]["code"] == "messenger_error"


@pytest.mark.parametrize(
    ("method", "args", "error"),
    [
        (
            "async_send_media",
            ("200", OutgoingMedia(b"file", "test.txt", "text/plain", "document"), ""),
            MessengerError,
        ),
        (
            "async_send_contact",
            ("200", {"name": "Test contact", "numbers": ["+12025550101"]}),
            HomeAssistantError,
        ),
        (
            "async_send_sticker",
            ("200", OutgoingMedia(b"image", "test.webp", "image/webp", "sticker")),
            HomeAssistantError,
        ),
        ("async_react", ("200", "10", "👍"), MessengerError),
        ("async_edit_message", ("200", "10", "edited text"), MessageEditNotAllowed),
        ("async_delete_message", ("200", "10"), MessageDeleteNotAllowed),
        ("async_forward_message", ("200", "10", "201"), MessageForwardNotAllowed),
        ("async_get_forward_source", ("200", "10"), MessageForwardNotAllowed),
        ("async_reaction_details", ("200", "10", "👍"), MessengerError),
        ("async_poll_reactions", ("200", [10]), MessengerError),
        ("async_send_typing", ("200",), MessengerError),
        ("async_send_location", ("200", 1.0, 0.0), MessengerError),
        ("async_set_chat_timer", ("200", 0), DisappearingUnsupportedError),
        ("async_group_create", ("Test group", ["201"]), GroupCreateUnsupportedError),
        (
            "async_create_poll",
            ("200", "Test poll?", ["Yes", "No"]),
            PollUnsupportedError,
        ),
        ("async_vote_poll", ("200", "10", ["1"]), PollUnsupportedError),
        ("async_search", ("200", "test", 10), MessengerError),
        ("async_open_chat", ("+12025550101",), MessengerError),
    ],
)
async def test_optional_messenger_actions_fail_without_adapter_support(
    method: str, args: tuple[Any, ...], error: type[Exception]
) -> None:
    module = _UnsupportedGroupModule()
    kwargs = {"remove": False} if method == "async_react" else {}
    with pytest.raises(error) as raised:
        await getattr(module, method)(*args, **kwargs)
    assert type(raised.value) is error


async def test_optional_messenger_reads_return_empty_defaults() -> None:
    module = _UnsupportedGroupModule()
    assert await module.async_list_participants("200") == []
    assert await module.async_get_qr() is None
    assert await module.async_unread_count("200") is None
    assert await module.async_missing_messages("200", ["10"]) == set()


@pytest.mark.parametrize("cursor", ["repeat", None])
async def test_generic_media_scan_stops_at_non_advancing_cursor(
    cursor: str | None,
) -> None:
    module = _UnsupportedGroupModule()
    photo = {"id": "10", "media": "photo", "cursor": cursor}
    module.async_get_messages = AsyncMock(return_value=[photo])
    assert await module.async_list_media("200", "media", 10, "repeat") == {
        "items": [photo],
        "next": None,
        "scanned": 1,
    }
    module.async_get_messages.assert_awaited_once_with("200", 100, "repeat")


def test_location_helpers_ignore_unusable_locations_and_keep_optional_fields() -> None:
    assert location_dict("invalid", 0) is None
    assert location_dict(91, 0) is None
    assert location_dict(0, 0, accuracy="invalid") == {"lat": 0.0, "lon": 0.0}
    assert location_dict(
        0, 0, name=" Test point ", address=" Test address ", zone=" Test zone "
    ) == {
        "lat": 0.0,
        "lon": 0.0,
        "name": "Test point",
        "address": "Test address",
        "zone": "Test zone",
    }
    assert geo_uri_coords(None) is None
    assert geo_uri_coords("geo:0,181") is None
    assert map_url_coords(None) is None
    assert map_url_coords("https://example.test") is None
    assert map_url_coords("https://www.openstreetmap.org/?mlat=1.5&mlon=-1.5") == (
        1.5,
        -1.5,
    )


async def test_location_uses_smallest_valid_home_assistant_zone(
    hass: HomeAssistant,
) -> None:
    for key, name, radius in (
        ("unknown", "Invalid radius", "invalid"),
        ("wide", "Wide zone", 100),
        ("narrow", "Narrow zone", 50),
    ):
        hass.states.async_set(
            f"zone.{key}",
            "0",
            {
                "latitude": 0,
                "longitude": 0,
                "radius": radius,
                "friendly_name": name,
            },
        )
    hass.states.async_set("zone.incomplete", "0", {"latitude": 0})
    assert resolve_ha_zone(hass, 0, 0) == "Narrow zone"
    assert resolve_ha_zone(hass, 0, 1) is None
    with patch.object(type(hass.states), "async_all", side_effect=RuntimeError):
        assert resolve_ha_zone(hass, 0, 0) is None


def test_ephemeral_metadata_discards_invalid_expiry() -> None:
    assert ephemeral_dict("invalid") is None
    assert ephemeral_dict(0) is None
    assert ephemeral_dict(10, expires_at="invalid") == {"seconds": 10}
    assert ephemeral_dict(10, expires_at=100, ts=150) == {
        "seconds": 10,
        "expires_at": 100,
    }
    assert ephemeral_dict(10, ts="invalid") == {"seconds": 10}
    assert ephemeral_dict(10, ts=100) == {"seconds": 10, "expires_at": 110}


def test_search_snippet_falls_back_to_file_name() -> None:
    file_message = {"file": {"name": "test-report.pdf"}}
    assert build_search_snippet(file_message, "report") == {
        "text": "test-report.pdf",
        "matches": [{"start": 5, "end": 11}],
    }
    assert build_search_snippet(file_message, "missing", max_len=4) == {
        "text": "test…",
        "matches": [],
    }
    assert build_search_snippet({}, "test") == {"text": "", "matches": []}
    assert message_in_media_kind({"media": "photo"}, "unsupported") is False
    assert message_in_media_kind({"media": "photo", "deleted": True}, "media") is False


def test_send_acknowledgement_keeps_contact_and_animation_without_id() -> None:
    contact = {"name": "Test contact", "numbers": ["+12025550101"]}
    assert MessengerMessage(
        module="telegram", chat_id="200", id=None, text="", out=True, contact=contact
    ).to_dict() == {
        "module": "telegram",
        "chat_id": "200",
        "id": None,
        "text": "",
        "out": True,
        "contact": contact,
    }
    assert (
        MessengerMessage(
            module="telegram", chat_id="200", id=None, text="", out=True, kind="sticker"
        ).to_dict()["kind"]
        == "sticker"
    )
