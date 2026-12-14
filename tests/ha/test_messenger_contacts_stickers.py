"""Mocked contact, sticker and GIF tests for the five messenger adapters."""

from __future__ import annotations

import asyncio
import base64
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, Mock, patch

import aiohttp
import pytest
from telethon.tl import types
from test_live_messengers import _attach_runtime_data

from custom_components.chatassistant.messenger import MessengerHub
from custom_components.chatassistant.messenger.base import (
    STATUS_CONNECTED,
    TGS_MIME,
    VCARD_MIME,
    ContactCard,
    MessengerModule,
    OutgoingMedia,
    contact_from_vcards,
    contact_vcard,
)
from custom_components.chatassistant.messenger.discord import DiscordModule
from custom_components.chatassistant.messenger.matrix import MatrixModule
from custom_components.chatassistant.messenger.signal_cli import SignalModule
from custom_components.chatassistant.messenger.telegram_user import TelegramUserModule
from custom_components.chatassistant.messenger.whatsapp_waha import WahaWhatsAppModule
from custom_components.chatassistant.phonebook import Contact
from custom_components.chatassistant.views import ChatAssistantMessengerUploadView
from custom_components.chatassistant.websocket_messenger import (
    async_setup_messenger_websocket,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.setup import async_setup_component

CONTACT: ContactCard = {
    "name": "Testkontakt; A, B \\ C",
    "numbers": ["+12025550100", "+12025550101"],
}
WEBP = OutgoingMedia(b"RIFF\x00\x00\x00\x00WEBP", "test.webp", "image/webp", "sticker")
TGS = OutgoingMedia(b"\x1f\x8b\x08", "test.tgs", TGS_MIME, "sticker")
GIF = OutgoingMedia(b"GIF89a", "test.gif", "image/gif", "photo")
NOW = 1764680000


def test_vcard_round_trip() -> None:
    """Share only the name and phone numbers, with vCard text escapes."""
    vcard = contact_vcard(CONTACT)
    assert vcard.startswith("BEGIN:VCARD\r\nVERSION:3.0\r\n")
    assert r"FN:Testkontakt\; A\, B \\ C" in vcard
    assert (
        contact_from_vcards([vcard + vcard.replace("+12025550100", "+12025550123")])
        == CONTACT
    )
    long_name: ContactCard = {**CONTACT, "name": "Ä" * 120}
    assert contact_from_vcards([contact_vcard(long_name)]) == long_name


async def test_whatsapp_contact_sticker_and_gif(hass: HomeAssistant) -> None:
    """WAHA gets vCard, WebP and GIF payloads and normalizes its wire messages."""
    hub = MessengerHub(hass)
    module = WahaWhatsAppModule(
        hass, hub, "https://waha.example.invalid", "test", "mock"
    )
    module.status = STATUS_CONNECTED
    chat = "12345@c.us"
    response = {"id": f"true_{chat}_OUT", "timestamp": NOW}
    request = module._client.request = AsyncMock(return_value=response)

    assert (await module.async_send_contact(chat, CONTACT))["contact"] == CONTACT
    request.assert_awaited_once_with(
        "POST",
        "/api/sendContactVcard",
        json_body={
            "session": "mock",
            "chatId": chat,
            "contacts": [{"vcard": contact_vcard(CONTACT)}],
        },
    )
    incoming = {
        **response,
        "id": f"false_{chat}_IN",
        "vCards": [contact_vcard(CONTACT)],
    }
    assert module._message(incoming, chat).to_dict()["contact"] == CONTACT
    del incoming["vCards"]
    incoming["_data"] = {
        "Message": {"contactMessage": {"vcard": contact_vcard(CONTACT)}}
    }
    assert module._message(incoming, chat).to_dict()["contact"] == CONTACT

    assert (await module.async_send_sticker(chat, WEBP))["kind"] == "sticker"
    assert request.await_args.args == ("POST", "/api/sendSticker")
    assert request.await_args.kwargs["json_body"]["file"]["mimetype"] == "image/webp"
    with pytest.raises(HomeAssistantError) as err:
        await module.async_send_sticker(chat, TGS)
    assert err.value.translation_key == "messenger_sticker_format"

    assert (await module.async_send_media(chat, GIF, ""))["kind"] == "gif"
    assert request.await_args.args == ("POST", "/api/sendVideo")
    body = request.await_args.kwargs["json_body"]
    assert body["convert"] is True
    assert body["file"]["mimetype"] == "image/gif"
    incoming = module._message(
        {
            **response,
            "hasMedia": True,
            "media": {"mimetype": "video/mp4"},
            "_data": {"message": {"videoMessage": {"gifPlayback": True}}},
        },
        chat,
    ).to_dict()
    assert (incoming["kind"], incoming["media"]) == ("gif", "video")


async def test_telegram_native_media(hass: HomeAssistant) -> None:
    """The user client sends contact, sticker and animation types over MTProto."""
    module = TelegramUserModule(hass, MessengerHub(hass), 1, "test", "mock")
    module.status = STATUS_CONNECTED
    client = module._client = AsyncMock()
    module._entity = AsyncMock(return_value="peer")
    module._dicts = AsyncMock(return_value=[{"id": 5}])
    await module.async_send_contact("12345", CONTACT, "4")
    args = client.send_message.await_args.kwargs
    assert args["reply_to"] == 4
    media = args["file"]
    assert isinstance(media, types.InputMediaContact)
    assert media.phone_number == CONTACT["numbers"][0]
    assert contact_from_vcards([media.vcard]) == CONTACT
    raw = types.Message(
        id=4,
        peer_id=types.PeerUser(12345),
        message="",
        date=datetime.now(UTC),
        media=types.MessageMediaContact(
            media.phone_number, media.first_name, "", media.vcard, 0
        ),
    )
    assert module._message(raw, "12345").to_dict()["contact"] == CONTACT

    for sticker in (WEBP, TGS):
        await module.async_send_sticker("12345", sticker)
        args = client.send_file.await_args.kwargs
        assert isinstance(args["attributes"][0], types.DocumentAttributeSticker)
        assert args["mime_type"] == sticker.mime
        assert args["force_document"] is False
    await module.async_send_media("12345", GIF, "")
    assert isinstance(
        client.send_file.await_args.kwargs["attributes"][0],
        types.DocumentAttributeAnimated,
    )
    for item, expected in (
        (types.DocumentAttributeAnimated(), "gif"),
        (types.DocumentAttributeSticker("", types.InputStickerSetEmpty()), "sticker"),
    ):
        raw.media = types.MessageMediaDocument(
            document=types.Document(
                id=5,
                access_hash=0,
                file_reference=b"",
                date=datetime.now(UTC),
                mime_type="video/mp4" if expected == "gif" else "image/webp",
                size=42,
                dc_id=1,
                attributes=[item],
            )
        )
        assert module._message(raw, "12345").to_dict()["kind"] == expected


async def test_matrix_contact_sticker_and_gif(hass: HomeAssistant) -> None:
    """Matrix uploads vCards and GIFs as media and WebP stickers as m.sticker."""
    hub = MessengerHub(hass)
    module = MatrixModule(
        hass,
        hub,
        {
            "homeserver": "https://matrix.example.invalid",
            "access_token": "test",
            "user_id": "@bot:example.invalid",
        },
    )
    module.status = STATUS_CONNECTED
    chat = "!room:example.invalid"
    module._room(chat)

    async def gateway(method: str, path: str, **kwargs: Any) -> dict[str, str]:
        if method == "POST":
            assert path == "/_matrix/media/v3/upload"
            if kwargs["content_type"] == VCARD_MIME:
                assert contact_from_vcards([kwargs["data"].decode()]) == CONTACT
            return {"content_uri": "mxc://example.invalid/test"}
        return {"event_id": "$sent"}

    request = module._client.request = AsyncMock(side_effect=gateway)
    sent = await module.async_send_contact(chat, CONTACT)
    assert (sent["media"], sent["contact"]) == ("document", CONTACT)
    assert "/send/m.room.message/" in request.await_args.args[1]
    assert request.await_args.kwargs["json_body"]["msgtype"] == "m.file"
    sent = await module.async_send_sticker(chat, WEBP)
    assert (sent["media"], sent["kind"]) == ("sticker", "sticker")
    assert "/send/m.sticker/" in request.await_args.args[1]
    sent = await module.async_send_media(chat, GIF, "")
    assert (sent["media"], sent["kind"]) == ("photo", "gif")


async def test_signal_contact_and_gif(hass: HomeAssistant) -> None:
    """Signal sends vCards and GIFs as attachments and accepts native contacts."""
    module = SignalModule(
        hass, MessengerHub(hass), "https://signal.example.invalid", ""
    )
    module.status = STATUS_CONNECTED
    module.account = "+12025550102"
    chat = "n:12025550103"
    module._write_sent = Mock()
    request = module._client.request = AsyncMock(
        side_effect=[
            {"timestamp": NOW * 1000},
            {"timestamp": NOW * 1000 + 1},
        ]
    )
    sent = await module.async_send_contact(chat, CONTACT)
    assert (sent["contact"], sent["media"]) == (CONTACT, "document")
    attachment = request.await_args.kwargs["json_body"]["base64_attachments"][0]
    prefix, data = attachment.split(",", 1)
    assert prefix == "data:text/vcard;filename=contact.vcf;base64"
    assert contact_from_vcards([base64.b64decode(data).decode()]) == CONTACT
    sent = await module.async_send_media(chat, GIF, "")
    assert (sent["media"], sent["kind"]) == ("photo", "gif")
    await module._handle(
        {
            "envelope": {
                "sourceNumber": "+12025550103",
                "dataMessage": {
                    "timestamp": NOW * 1000 + 2,
                    "contacts": [
                        {
                            "name": {"given": CONTACT["name"]},
                            "phone": [{"value": n} for n in CONTACT["numbers"]],
                        }
                    ],
                },
            }
        }
    )
    assert (await module.async_get_messages(chat, 10, None))[-1]["contact"] == CONTACT
    with pytest.raises(HomeAssistantError) as err:
        await module.async_send_sticker(chat, WEBP)
    assert err.value.translation_key == "messenger_sticker_unsupported"
    with pytest.raises(HomeAssistantError) as err:
        await MessengerModule.async_send_contact(module, chat, CONTACT)
    assert err.value.translation_key == "messenger_contact_unsupported"


async def test_discord_contact_sticker_and_gif(hass: HomeAssistant) -> None:
    """Discord sends vCard and GIF attachments and retains its sticker preview."""
    module = DiscordModule(hass, MessengerHub(hass), {"token": "test", "bot_id": "1"})
    module.status = STATUS_CONNECTED
    chat = "123456789012345"
    module._add_channel({"id": chat, "type": 1})
    request = module._client.request = AsyncMock(
        return_value={
            "id": "123456789012346",
            "author": {"id": "1"},
            "attachments": [{"filename": "contact.vcf", "content_type": VCARD_MIME}],
        }
    )
    sent = await module.async_send_contact(chat, CONTACT)
    assert (sent["media"], sent["contact"]) == ("document", CONTACT)
    assert request.await_args.args == ("POST", f"/channels/{chat}/messages")
    request.return_value["attachments"] = [
        {"filename": "test.gif", "content_type": "image/gif"}
    ]
    sent = await module.async_send_media(chat, GIF, "")
    assert (sent["media"], sent["kind"]) == ("photo", "gif")
    incoming = module._message(
        {
            "id": "123456789012347",
            "sticker_items": [{"name": "Teststicker"}],
        },
        chat,
    ).to_dict()
    assert incoming["kind"] == "sticker" and "Teststicker" in incoming["text"]
    with pytest.raises(HomeAssistantError) as err:
        await module.async_send_sticker(chat, WEBP)
    assert err.value.translation_key == "messenger_sticker_unsupported"


async def test_vcard_attachment_and_archive(hass: HomeAssistant, tmp_path: Path) -> None:
    """A .vcf attachment enriches live and archived messages after opt-in."""
    hub = MessengerHub(hass)
    hub.archive._path = tmp_path / "messages.sqlite3"
    hub.archive.configure(True, retention_days=30)
    module = Mock(spec=MatrixModule)
    module.async_get_media.return_value = (contact_vcard(CONTACT).encode(), VCARD_MIME)
    hub.modules["matrix"] = module
    chat = "!room:example.invalid"
    message = {
        "module": "matrix",
        "chat_id": chat,
        "id": "$contact",
        "ts": NOW,
        "media": "document",
        "file": {"name": "shared.VCF", "mime": "application/octet-stream"},
    }
    # A row may already exist, e.g. if the attachment was previously unavailable.
    await hub.archive.async_record(message)

    def remove_new_columns() -> None:
        with hub.archive._connect() as conn:
            conn.execute("ALTER TABLE messages DROP COLUMN contact_json")
            conn.execute("ALTER TABLE messages DROP COLUMN animation_kind")

    await hass.async_add_executor_job(remove_new_columns)
    archived_message = asyncio.get_running_loop().create_future()
    record = hub.archive.async_record

    async def record_live_message(normalized: dict[str, Any]) -> int:
        result = await record(normalized)
        archived_message.set_result(normalized)
        return result

    with patch.object(hub.archive, "async_record", side_effect=record_live_message):
        hub.emit({"type": "message", "module": "matrix", "message": message})
        async with asyncio.timeout(5):
            assert (await archived_message)["contact"] == CONTACT
    module.async_get_media.assert_awaited_once_with(chat, "$contact")
    await hub.archive.async_record({**message, "id": "$gif", "kind": "gif"})
    await hub.archive.async_record(message)
    archived = {
        m["id"]: m
        for m in await hub.archive.async_get_messages("matrix", chat, 10, None)
    }
    assert archived["$contact"]["contact"] == CONTACT
    assert archived["$gif"]["kind"] == "gif"
    await hub.archive.async_delete("matrix", chat, "$contact", [])
    await hub.archive.async_delete("matrix", chat, "$gif", [])
    archived = await hub.archive.async_get_messages("matrix", chat, 10, None)
    assert archived and all(
        m["deleted"] and "contact" not in m and "kind" not in m for m in archived
    )


async def test_whatsapp_gif_via_media_upload(
    hass: HomeAssistant, hass_client: Any
) -> None:
    """The existing multipart upload sends GIFs through WAHA's video conversion."""
    assert await async_setup_component(hass, "http", {})
    hub = MessengerHub(hass)
    _attach_runtime_data(hass, messenger_hub=hub)
    hass.http.register_view(ChatAssistantMessengerUploadView(hass))
    chat_id = "12345@c.us"
    module = WahaWhatsAppModule(
        hass, hub, "https://waha.example.invalid", "test", "mock"
    )
    module.status = STATUS_CONNECTED
    hub.modules["whatsapp"] = module
    module._client.request = AsyncMock(
        return_value={
            "id": f"true_{chat_id}_GIF",
            "timestamp": NOW,
            "hasMedia": True,
            "media": {"mimetype": "video/mp4"},
        }
    )
    client = await hass_client()
    form = aiohttp.FormData()
    form.add_field("file", GIF.data, filename=GIF.filename, content_type=GIF.mime)
    response = await client.post(
        f"/api/chatassistant/messenger/upload/whatsapp/{chat_id}", data=form
    )
    assert response.status == 200
    sent = (await response.json())["message"]
    assert (sent["kind"], sent["media"]) == ("gif", "video")
    assert module._client.request.await_args.args == ("POST", "/api/sendVideo")


async def test_contact_and_sticker_websocket_permissions(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
) -> None:
    """Only admins can send; valid IDs select one phone book entry."""
    assert await async_setup_component(hass, "websocket_api", {})
    hub = MessengerHub(hass)
    entry = _attach_runtime_data(hass, messenger_hub=hub)
    module = Mock(spec=WahaWhatsAppModule)
    module.key = "whatsapp"
    module.async_send_contact.return_value = {"id": None}
    module.async_send_sticker.return_value = {"id": None}
    hub.modules["whatsapp"] = module
    phone = entry.runtime_data.session_manager.phone
    contact = Contact("Testkontakt", "+12025550100", "Testbuch")
    phone.phonebook.contacts = [
        contact,
        Contact(contact.name, "+12025550101", contact.book),
    ]
    async_setup_messenger_websocket(hass)
    guest = await hass_ws_client(hass, hass_read_only_access_token)
    admin = await hass_ws_client(hass)
    request = {"module": "whatsapp", "chat_id": "12345@c.us"}
    contact_request = {
        **request,
        "id": 1,
        "type": "chatassistant/messenger/send_contact",
        "contact_id": contact.as_dict()["id"],
    }
    sticker_request = {
        **request,
        "id": 2,
        "type": "chatassistant/messenger/send_sticker",
        "filename": WEBP.filename,
        "content_base64": base64.b64encode(WEBP.data).decode(),
    }
    for command in (contact_request, sticker_request):
        await guest.send_json(command)
        assert (await guest.receive_json())["error"]["code"] == "unauthorized"
    module.async_send_contact.assert_not_awaited()
    module.async_send_sticker.assert_not_awaited()

    await admin.send_json(contact_request)
    assert (await admin.receive_json())["success"]
    module.async_send_contact.assert_awaited_once_with(
        "12345@c.us",
        {"name": contact.name, "numbers": [contact.number]},
        None,
    )
    await admin.send_json(sticker_request)
    assert (await admin.receive_json())["success"]
    module.async_send_sticker.assert_awaited_once_with("12345@c.us", WEBP, None)
    await admin.send_json({**contact_request, "id": 3, "contact_id": "0" * 64})
    assert (await admin.receive_json())["error"]["code"] == "messenger_error"
    await admin.send_json({**sticker_request, "id": 4, "content_base64": "!"})
    assert (await admin.receive_json())["error"]["code"] == "messenger_error"
    module.async_send_contact.assert_awaited_once()
    module.async_send_sticker.assert_awaited_once()
    await admin.send_json(
        {
            **request,
            "id": 5,
            "type": "chatassistant/messenger/send_contact",
            **CONTACT,
        }
    )
    assert (await admin.receive_json())["success"]
    assert module.async_send_contact.await_args.args == ("12345@c.us", CONTACT, None)
