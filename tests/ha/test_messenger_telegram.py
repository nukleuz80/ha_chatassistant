"""Unit tests for the Telegram messenger module without network access."""
from __future__ import annotations

from datetime import UTC, datetime
import sys
from types import ModuleType, SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from custom_components.chatassistant.messenger.base import MessengerError
from custom_components.chatassistant.messenger.telegram_user import (
    TelegramUserModule,
    _file_info,
    _image_document,
    _iso,
    _link_preview,
    _media_kind,
    _preview,
    _reply_id,
)
import pytest


def _fake_telethon(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    class UserStatusOnline:
        def __init__(self, expires: datetime) -> None:
            self.expires = expires

    class UserStatusOffline:
        def __init__(self, was_online: datetime) -> None:
            self.was_online = was_online

    class MessageEntityTextUrl:
        def __init__(self, offset: int, length: int, url: str) -> None:
            self.offset = offset
            self.length = length
            self.url = url

    class User:
        def __init__(self, uid: int, name: str, *, bot: bool = False) -> None:
            self.id = uid
            self.name = name
            self.bot = bot

    class Channel:
        def __init__(self, cid: int, title: str, *, broadcast: bool = False) -> None:
            self.id = cid
            self.title = title
            self.broadcast = broadcast

    class UpdateUserStatus:
        def __init__(self, user_id: int, status: Any) -> None:
            self.user_id = user_id
            self.status = status

    class UpdateUserTyping:
        def __init__(self, user_id: int, action: Any) -> None:
            self.user_id = user_id
            self.action = action

    class SendMessageTypingAction:
        pass

    tl_types = ModuleType("telethon.tl.types")
    tl_types.UserStatusOnline = UserStatusOnline  # type: ignore[attr-defined]
    tl_types.UserStatusOffline = UserStatusOffline  # type: ignore[attr-defined]
    tl_types.MessageEntityTextUrl = MessageEntityTextUrl  # type: ignore[attr-defined]
    tl_types.User = User  # type: ignore[attr-defined]
    tl_types.Channel = Channel  # type: ignore[attr-defined]
    tl_types.UpdateUserStatus = UpdateUserStatus  # type: ignore[attr-defined]
    tl_types.UpdateUserTyping = UpdateUserTyping  # type: ignore[attr-defined]
    tl_types.SendMessageTypingAction = SendMessageTypingAction  # type: ignore[attr-defined]

    utils = ModuleType("telethon.utils")
    utils.get_display_name = lambda e: getattr(e, "name", getattr(e, "title", ""))  # type: ignore[attr-defined]
    utils.get_peer_id = lambda p: int(getattr(p, "user_id", getattr(p, "id", p)))  # type: ignore[attr-defined]

    tl = ModuleType("telethon.tl")
    tl.types = tl_types  # type: ignore[attr-defined]
    tl.functions = ModuleType("telethon.tl.functions")  # type: ignore[attr-defined]

    telethon = ModuleType("telethon")
    telethon.tl = tl  # type: ignore[attr-defined]
    telethon.utils = utils  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "telethon", telethon)
    monkeypatch.setitem(sys.modules, "telethon.tl", tl)
    monkeypatch.setitem(sys.modules, "telethon.tl.types", tl_types)
    monkeypatch.setitem(sys.modules, "telethon.tl.functions", tl.functions)
    monkeypatch.setitem(sys.modules, "telethon.utils", utils)
    return telethon


def _msg(**overrides: Any) -> SimpleNamespace:
    defaults: dict[str, Any] = {
        "id": 10,
        "message": "Hello",
        "date": datetime(2026, 12, 1, 12, 0, tzinfo=UTC),
        "out": False,
        "sender": SimpleNamespace(name="Bob"),
        "media": None,
        "web_preview": None,
        "photo": None,
        "sticker": None,
        "voice": None,
        "video": None,
        "video_note": None,
        "gif": None,
        "audio": None,
        "document": None,
        "file": None,
        "action": None,
        "entities": None,
        "reply_to": None,
        "fwd_from": None,
        "edit_date": None,
        "reactions": None,
        "via_bot_id": None,
    }
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def test_media_links_preview_and_reply_helpers() -> None:
    """Test pure Telegram message helper functions."""
    dt = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
    assert _iso(dt) == "2026-12-01T12:00:00+00:00"
    assert _iso(None) is None

    assert _media_kind(_msg()) is None
    assert _media_kind(_msg(media=object(), photo=object())) == "photo"
    assert _media_kind(_msg(media=object(), sticker=object())) == "sticker"
    assert _media_kind(_msg(media=object(), voice=object())) == "voice"
    assert _media_kind(_msg(media=object(), video=object())) == "video"
    assert _media_kind(_msg(media=object(), audio=object())) == "audio"
    doc = SimpleNamespace(mime_type="image/png", size=100)
    assert _image_document(_msg(document=doc)) is True
    assert _media_kind(_msg(media=object(), document=doc)) == "photo"
    pdf = SimpleNamespace(mime_type="application/pdf", size=100)
    assert _media_kind(_msg(media=object(), document=pdf)) == "document"

    # Link preview suppresses attachment media kind and rejects unsafe schemes
    page = SimpleNamespace(
        url="https://example.org",
        site_name="Example",
        title="Title",
        description="Desc",
        photo=object(),
    )
    assert _media_kind(_msg(media=object(), photo=object(), web_preview=page)) is None
    assert _link_preview(_msg(web_preview=page)) == {
        "url": "https://example.org",
        "site": "Example",
        "title": "Title",
        "description": "Desc",
        "image": True,
    }
    assert _link_preview(_msg(web_preview=SimpleNamespace(url="javascript:alert(1)"))) is None

    assert _file_info(_msg(document=pdf, file=SimpleNamespace(name="a.pdf", size=42, mime_type="application/pdf"))) == {
        "name": "a.pdf",
        "size": 42,
        "mime": "application/pdf",
    }
    assert _reply_id(_msg(reply_to=SimpleNamespace(reply_to_msg_id=5))) == 5
    assert _reply_id(_msg()) is None
    assert _preview(_msg(action=object())) == "ℹ️"
    assert _preview(_msg(media=object(), photo=object(), message="Cap")) == "📷 Cap"


def test_telegram_module_message_reactions_and_activity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Test message normalization, reactions, editability, and typing/presence."""
    telethon = _fake_telethon(monkeypatch)
    hass = MagicMock()
    hub = MagicMock()
    hub.is_deleted.return_value = False
    mod = TelegramUserModule(hass, hub, 1, "h", "s")
    mod._user_id = 100

    quoted = _msg(id=9, message="Original", sender=SimpleNamespace(name="Alice"))
    reactions = SimpleNamespace(
        results=[
            SimpleNamespace(
                reaction=SimpleNamespace(emoticon="❤"), count=2, chosen_order=0
            )
        ],
        recent_reactions=[
            SimpleNamespace(
                reaction=SimpleNamespace(emoticon="❤"),
                my=False,
                peer_id=SimpleNamespace(user_id=200),
            )
        ],
    )
    entities = {200: telethon.tl.types.User(200, "Bob")}
    msg = _msg(
        id=10,
        out=True,
        message="Edited text",
        edit_date=datetime(2026, 12, 1, 12, 5, tzinfo=UTC),
        reply_to=SimpleNamespace(reply_to_msg_id=9),
        fwd_from=object(),
        reactions=reactions,
        entities=[telethon.tl.types.MessageEntityTextUrl(0, 6, "https://example.org")],
    )
    normalized = mod._message(msg, "200", quoted=quoted, reaction_peers=entities).to_dict()
    assert normalized["text"] == "Edited text"
    assert normalized["forwarded"] is True
    assert normalized.get("edit_allowed") is None  # forwarded messages cannot be edited
    assert normalized["delete_allowed"] is True
    assert normalized["reply"] == {"id": 9, "text": "Original", "sender": "Alice"}
    assert normalized["reaction_counts"] == {"❤️": 2}
    assert normalized["reactions"] == {"❤️": ["Bob"]}
    assert normalized["own_reactions"] == ["❤️"]
    assert normalized["links"] == [{"offset": 0, "length": 6, "url": "https://example.org"}]

    # Saved messages: delete_allowed is False
    saved = mod._message(_msg(id=11, out=True), "100").to_dict()
    assert saved.get("delete_allowed") is None


@pytest.mark.asyncio
async def test_telegram_activity_and_mocked_send(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Test typing/presence updates and mocked client send/error paths."""
    telethon = _fake_telethon(monkeypatch)
    hass = MagicMock()
    hub = MagicMock()
    mod = TelegramUserModule(hass, hub, 1, "h", "s")
    mod._user_id = 100

    await mod._on_activity(
        telethon.tl.types.UpdateUserStatus(
            200, telethon.tl.types.UserStatusOnline(datetime(2026, 12, 1, 13, 0, tzinfo=UTC))
        )
    )
    hub.emit_presence.assert_called_once()

    await mod._on_activity(
        telethon.tl.types.UpdateUserTyping(
            200, telethon.tl.types.SendMessageTypingAction()
        )
    )
    hub.emit_typing.assert_called_once_with("telegram", "200", {"200": True}, timeout=6)

    with pytest.raises(MessengerError):
        await mod.async_send_text("200", "offline")

    mod.status = "connected"
    mod._client = MagicMock()
    mod._client.send_message = AsyncMock(return_value=_msg(id=55, out=True, message="Hi"))
    mod._entity = AsyncMock(return_value=telethon.tl.types.User(200, "Bob"))
    sent = await mod.async_send_text("200", "Hi", reply_to="10")
    assert sent["id"] == 55
    mod._client.send_message.assert_awaited_once()
