from __future__ import annotations

import asyncio
from datetime import UTC, datetime
import sys
from types import ModuleType, SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, Mock, call

import pytest
import telethon as telethon_lib
from telethon import TelegramClient, events
from telethon.errors import (
    AuthKeyUnregisteredError,
    PhoneCodeEmptyError,
    SessionPasswordNeededError,
)
from telethon.sessions import StringSession
from telethon.tl import functions, types

from custom_components.chatassistant.const import MESSENGER_MEDIA_MAX_BYTES
from custom_components.chatassistant.messenger import MessengerHub, telegram_user
from custom_components.chatassistant.messenger.base import (
    STATUS_CONNECTED,
    STATUS_ERROR,
    STATUS_STOPPED,
    STATUS_UNAUTHORIZED,
    GroupManagementUnsupportedError,
    MemberTagUnsupportedError,
    MessageDeleteNotAllowed,
    MessageEditNotAllowed,
    MessageForwardNotAllowed,
    MessengerError,
    OutgoingMedia,
)
from custom_components.chatassistant.messenger.telegram_user import (
    TelegramLogin,
    TelegramUserModule,
    _file_info,
    _image_document,
    _iso,
    _link_preview,
    _media_kind,
    _preview,
    _reply_id,
    async_load_session,
    async_remove_session,
    async_save_session,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

pytestmark = pytest.mark.usefixtures("german_texts")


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


def test_photo_album_identity(telegram_module: TelegramUserModule) -> None:
    """Group by peer and exact Telegram ID, never by display name."""
    photo = _msg(media=SimpleNamespace(), photo=True, grouped_id=2**60, sender_id=42)

    def message(chat: str = "200") -> dict[str, Any]:
        return telegram_module._message(photo, chat).to_dict()

    album = message()["album_id"]
    photo.id += 1
    assert message()["album_id"] == album
    assert message("201")["album_id"] != album
    photo.grouped_id += 1
    assert message()["album_id"] != album
    photo.grouped_id -= 1
    photo.sender_id = 43
    assert message()["album_id"] != album
    photo.sender_id = None
    assert "album_id" not in message()
    photo.sender_id = 42
    photo.media = SimpleNamespace(ttl_seconds=10)
    assert "album_id" not in message()
    photo.media = SimpleNamespace()
    photo.photo = None
    assert "album_id" not in message()
    photo.photo = True
    photo.grouped_id = None
    assert "album_id" not in message()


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


@pytest.fixture
def telegram_client() -> AsyncMock:
    """Use Telethon request types with an entirely simulated client."""
    client = AsyncMock(spec=TelegramClient)
    client.disconnect = AsyncMock()
    client.get_me.return_value = types.User(id=100, is_self=True)
    client.get_input_entity.return_value = types.InputPeerUser(200, 1)
    client.session = Mock()
    client.session.save.return_value = "refreshed-session"
    return client


@pytest.fixture
def telegram_module(
    hass: HomeAssistant, telegram_client: AsyncMock
) -> TelegramUserModule:
    hub = MagicMock(spec=MessengerHub)
    hub.is_deleted.return_value = False
    module = TelegramUserModule(hass, hub, 1, "test-hash", "stored-session")
    module._client = telegram_client
    module._user_id = 100
    module.status = STATUS_CONNECTED
    return module


@pytest.fixture
def telegram_factory(
    monkeypatch: pytest.MonkeyPatch, telegram_client: AsyncMock
) -> Mock:
    monkeypatch.setattr("telethon.sessions.StringSession", Mock(spec=StringSession))
    factory = Mock(return_value=telegram_client)
    monkeypatch.setattr(telethon_lib, "TelegramClient", factory)
    return factory


@pytest.mark.parametrize("needs_password", [False, True])
async def test_login_session_and_disconnect(
    hass: HomeAssistant,
    telegram_client: AsyncMock,
    telegram_factory: Mock,
    needs_password: bool,
) -> None:
    login = TelegramLogin(hass, 1, "test-hash")
    telegram_client.is_user_authorized.return_value = True
    telegram_client.send_code_request.return_value = SimpleNamespace(
        phone_code_hash="code-hash"
    )
    code_request = {
        "phone": "+12025550101",
        "code": "00000",
        "phone_code_hash": "code-hash",
    }
    if needs_password:
        telegram_client.sign_in.side_effect = [SessionPasswordNeededError(None), None]

    await login.async_send_code(code_request["phone"])
    telegram_factory.assert_called_once()
    telegram_client.connect.assert_awaited_once()
    telegram_client.send_code_request.assert_awaited_once_with(code_request["phone"])
    assert await login.async_sign_in_code("000 00") is not needs_password
    if needs_password:
        await login.async_sign_in_password("test-password")
        assert telegram_client.sign_in.await_args_list == [
            call(**code_request),
            call(password="test-password"),
        ]
    else:
        telegram_client.sign_in.assert_awaited_once_with(**code_request)
    assert login.session_string() == "refreshed-session"
    await login.async_close()
    await login.async_close()
    telegram_client.disconnect.assert_awaited_once()


@pytest.mark.parametrize("config_unavailable", [False, True])
async def test_start_registers_events_and_updates_session(
    hass: HomeAssistant,
    telegram_client: AsyncMock,
    telegram_factory: Mock,
    config_unavailable: bool,
) -> None:
    assert await async_load_session(hass) == ""
    await async_save_session(hass, "stored-session")
    module = TelegramUserModule(
        hass, MessengerHub(hass), 1, "test-hash", await async_load_session(hass)
    )
    if config_unavailable:
        telegram_client.side_effect = TimeoutError
    else:
        telegram_client.return_value = SimpleNamespace(
            edit_time_limit=100, revoke_time_limit=200, revoke_pm_time_limit=300
        )

    await module.async_start()
    assert module.status == STATUS_CONNECTED
    assert module.error is None
    assert module._user_id == 100
    assert (
        module._edit_window,
        module._delete_window,
        module._delete_private_window,
    ) == (
        (48 * 60 * 60, 2 * 24 * 60 * 60, None)
        if config_unavailable
        else (100, 200, 300)
    )
    assert isinstance(
        telegram_client.await_args.args[0], functions.help.GetConfigRequest
    )
    handlers = {
        handler.__name__: event
        for (handler, event), _ in telegram_client.add_event_handler.call_args_list
    }
    assert handlers.keys() == {
        "_on_new_message",
        "_on_edit",
        "_on_delete",
        "_on_read",
        "_on_read_inbox",
        "_on_reactions",
        "_on_poll_update",
        "_on_phone_call",
        "_on_activity",
    }
    assert isinstance(handlers["_on_new_message"], events.NewMessage)
    telegram_client.get_dialogs.assert_awaited_once_with(limit=100)
    telegram_factory.assert_called_once()
    assert await async_load_session(hass) == "refreshed-session"

    await module.async_stop()
    assert module.status == STATUS_STOPPED
    telegram_client.disconnect.assert_awaited_once()
    await async_remove_session(hass)
    assert await async_load_session(hass) == ""


@pytest.mark.parametrize(
    ("session", "error"),
    [("", "not_logged_in"), ("expired-session", "session_expired")],
)
async def test_start_without_authorization(
    hass: HomeAssistant,
    telegram_client: AsyncMock,
    telegram_factory: Mock,
    session: str,
    error: str,
) -> None:
    module = TelegramUserModule(hass, MessengerHub(hass), 1, "test-hash", session)
    telegram_client.get_me.return_value = None

    await module.async_start()

    assert (module.status, module.error) == (STATUS_UNAUTHORIZED, error)
    telegram_client.add_event_handler.assert_not_called()
    if session:
        telegram_client.disconnect.assert_awaited_once()
    else:
        telegram_factory.assert_not_called()
    await module.async_stop()
    assert telegram_client.disconnect.await_count == bool(session)


async def test_hub_reports_telegram_start_error_and_survives_stop_error(
    hass: HomeAssistant,
    telegram_client: AsyncMock,
    telegram_factory: Mock,
) -> None:
    from custom_components.chatassistant.const import (
        CONF_MSG_TELEGRAM_ENABLED,
        CONF_TG_API_HASH,
        CONF_TG_API_ID,
    )

    disconnected = asyncio.Event()

    async def disconnect() -> None:
        disconnected.set()
        raise OSError("disconnect failed")

    telegram_client.connect.side_effect = OSError("connection failed")
    telegram_client.disconnect.side_effect = disconnect
    await async_save_session(hass, "stored-session")
    hub = MessengerHub(hass)
    await hub.async_start(
        {
            CONF_MSG_TELEGRAM_ENABLED: True,
            CONF_TG_API_ID: "1",
            CONF_TG_API_HASH: "test-hash",
        }
    )
    await asyncio.wait_for(disconnected.wait(), timeout=5)
    telegram_factory.assert_called_once()
    assert hub.get("telegram").as_dict()["status"] == STATUS_ERROR
    assert hub.get("telegram").as_dict()["error"] == "OSError"
    (startup,) = hub._start_tasks
    await hub.async_start({})
    assert startup.done()
    assert hub.modules == {}
    telegram_client.disconnect.assert_awaited_once()


async def test_resolve_telegram_peer_retries_after_cache_refresh(
    telegram_module: TelegramUserModule, telegram_client: AsyncMock
) -> None:
    peer = types.InputPeerUser(200, 1)
    telegram_client.get_input_entity.side_effect = [
        ValueError,
        peer,
        ValueError,
        ValueError,
    ]
    telegram_client.send_read_acknowledge = AsyncMock()

    await telegram_module.async_mark_read("200")
    telegram_client.send_read_acknowledge.assert_awaited_once_with(peer)
    with pytest.raises(MessengerError, match="Unknown chat"):
        await telegram_module.async_mark_read("201")
    with pytest.raises(MessengerError, match="Invalid chat id"):
        await telegram_module.async_mark_read("bad-peer")
    assert telegram_client.get_dialogs.await_args_list == [
        call(limit=200),
        call(limit=200),
    ]
    telegram_client.send_read_acknowledge.assert_awaited_once()


async def test_unread_count_uses_one_dialog(
    telegram_module: TelegramUserModule, telegram_client: AsyncMock
) -> None:
    telegram_client.side_effect = [
        SimpleNamespace(dialogs=[SimpleNamespace(unread_count=3)]),
        SimpleNamespace(dialogs=[]),
    ]
    assert await telegram_module.async_unread_count("200") == 3
    assert await telegram_module.async_unread_count("200") is None
    request = telegram_client.await_args.args[0]
    assert isinstance(request, functions.messages.GetPeerDialogsRequest)
    assert request.peers == [telegram_client.get_input_entity.return_value]


@pytest.mark.parametrize("broadcast", [False, True])
async def test_manage_telegram_group_or_broadcast(
    telegram_module: TelegramUserModule, telegram_client: AsyncMock, broadcast: bool
) -> None:
    if broadcast:
        group = types.Channel(
            42, "Test channel", types.ChatPhotoEmpty(), None, broadcast=True
        )
        group_peer = types.InputPeerChannel(42, 1)
        chat_id = "-1000000000042"
        title_request = functions.channels.EditTitleRequest
        photo_request = functions.channels.EditPhotoRequest
        member_request = functions.channels.InviteToChannelRequest
        leave_request = functions.channels.LeaveChannelRequest
    else:
        group = types.Chat(42, "Test group", types.ChatPhotoEmpty(), 2, None, 1)
        group_peer = types.InputPeerChat(42)
        chat_id = "-42"
        title_request = functions.messages.EditChatTitleRequest
        photo_request = functions.messages.EditChatPhotoRequest
        member_request = functions.messages.AddChatUserRequest
        leave_request = functions.messages.DeleteChatUserRequest
    user = types.InputPeerUser(201, 1)
    telegram_client.get_input_entity.side_effect = lambda peer: (
        group_peer if peer == int(chat_id) else user
    )
    telegram_client.get_entity.return_value = group
    telegram_client.upload_file.return_value = types.InputFile(1, 1, "group.jpg", "")

    updated = await telegram_module.async_group_update(
        chat_id, name="New title", description="New description", avatar=b"image"
    )
    assert updated == {
        "name": "New title",
        "description": "New description",
        "avatar": True,
    }
    telegram_client.upload_file.assert_awaited_once_with(
        b"image", file_name="group.jpg"
    )
    assert await telegram_module.async_group_members(chat_id, "add", ["201"]) == {
        "action": "add",
        "member_ids": ["201"],
    }
    assert await telegram_module.async_group_members(chat_id, "remove", ["201"]) == {
        "action": "remove",
        "member_ids": ["201"],
    }
    telegram_client.kick_participant.assert_awaited_once_with(group, user)
    assert await telegram_module.async_group_admin(chat_id, "201", False) == {
        "member_id": "201",
        "admin": False,
    }
    telegram_client.edit_admin.assert_awaited_once_with(group, user, is_admin=False)
    await telegram_module.async_group_leave(chat_id)
    requests = [item.args[0] for item in telegram_client.await_args_list]
    assert [type(request) for request in requests] == [
        title_request,
        functions.messages.EditChatAboutRequest,
        photo_request,
        member_request,
        leave_request,
    ]
    assert requests[0].title == "New title"
    assert requests[1].about == "New description"
    assert requests[2].photo.file is telegram_client.upload_file.return_value
    assert (requests[3].users if broadcast else [requests[3].user_id]) == [user]


@pytest.mark.parametrize(
    ("method", "args"),
    [
        ("async_group_update", ()),
        ("async_group_members", ("add", ["201"])),
        ("async_group_admin", ("201", True)),
        ("async_group_leave", ()),
    ],
)
async def test_group_management_rejects_direct_chats(
    telegram_module: TelegramUserModule,
    telegram_client: AsyncMock,
    method: str,
    args: tuple[Any, ...],
) -> None:
    telegram_client.get_entity.return_value = types.User(200)
    with pytest.raises(
        GroupManagementUnsupportedError, match="group or channel required"
    ):
        await getattr(telegram_module, method)("200", *args)
    telegram_client.assert_not_awaited()
    telegram_client.edit_admin.assert_not_awaited()
    telegram_client.kick_participant.assert_not_awaited()


@pytest.mark.parametrize(
    "failure", ["basic_group", "permissions", "non_admin", "update"]
)
async def test_custom_admin_title_failures(
    telegram_module: TelegramUserModule, telegram_client: AsyncMock, failure: str
) -> None:
    channel = types.Channel(
        42, "Test group", types.ChatPhotoEmpty(), None, megagroup=True
    )
    target = types.InputPeerUser(201, 1)
    telegram_client.get_input_entity.side_effect = [
        types.InputPeerChat(42)
        if failure == "basic_group"
        else types.InputPeerChannel(42, 1),
        target,
    ]
    telegram_client.get_entity.return_value = (
        types.Chat(42, "Test group", types.ChatPhotoEmpty(), 2, None, 1)
        if failure == "basic_group"
        else channel
    )
    rights = types.ChatAdminRights(pin_messages=True)
    telegram_client.get_permissions.return_value = SimpleNamespace(
        is_admin=failure != "non_admin",
        participant=SimpleNamespace(admin_rights=rights),
    )
    if failure == "permissions":
        telegram_client.get_permissions.side_effect = ValueError("unavailable")
    if failure == "update":
        telegram_client.side_effect = TimeoutError

    with pytest.raises(MemberTagUnsupportedError) as raised:
        await telegram_module.async_set_member_tag("-1000000000042", "201", " Helper ")

    if failure == "non_admin":
        assert raised.value.translation_key == "messenger_member_tag_admin_only"
    elif failure == "basic_group":
        assert "supergroup or channel required" in str(raised.value)
        telegram_client.get_permissions.assert_not_awaited()
    elif failure == "permissions":
        assert "Cannot inspect member permissions" in str(raised.value)
    if failure == "update":
        assert "Cannot set member tag" in str(raised.value)
        telegram_client.assert_awaited_once()
        request = telegram_client.await_args.args[0]
        assert isinstance(request, functions.channels.EditAdminRequest)
        assert request.rank == "Helper"
        assert request.admin_rights is rights
    else:
        telegram_client.assert_not_awaited()


async def test_chat_participants_and_restricted_roster(
    telegram_module: TelegramUserModule, telegram_client: AsyncMock
) -> None:
    group = types.Channel(
        42, "Test group", types.ChatPhotoEmpty(), None, megagroup=True
    )
    group.creator = True
    telegram_client.get_input_entity.return_value = types.InputPeerChannel(42, 1)
    telegram_client.get_entity.return_value = group
    telegram_client.return_value = SimpleNamespace(
        full_chat=SimpleNamespace(ttl_period=3600)
    )
    admin = types.User(201, first_name="Test admin")
    admin.participant = SimpleNamespace(admin_rights=object(), rank=" Moderator ")
    users = [types.User(100, is_self=True), admin, types.User(202), object()]
    telegram_client.get_participants.side_effect = [
        users,
        users,
        ValueError,
        ValueError,
    ]

    assert await telegram_module.async_list_participants("-1000000000042") == [
        {"id": "201", "name": "Test admin"},
        {"id": "202", "name": "202"},
    ]
    info = await telegram_module.async_chat_info("-1000000000042")
    assert info["chat_timer"] == 3600
    assert info["members"][1] == {
        "id": "201",
        "name": "Test admin",
        "admin": True,
        "tag": "Moderator",
    }
    assert len(info["members"]) == 3
    assert await telegram_module.async_list_participants("-1000000000042") == []
    restricted = await telegram_module.async_chat_info("-1000000000042")
    assert restricted["can_manage"] is True
    assert "members" not in restricted


@pytest.mark.parametrize(
    ("kind", "filter_type"),
    [
        ("media", types.InputMessagesFilterPhotoVideo),
        ("docs", types.InputMessagesFilterDocument),
        ("links", types.InputMessagesFilterUrl),
    ],
)
async def test_list_media_applies_server_filter_and_paginates(
    telegram_module: TelegramUserModule,
    telegram_client: AsyncMock,
    kind: str,
    filter_type: type,
) -> None:
    telegram_client.get_messages.side_effect = [
        [_msg(id=12), _msg(id=11)],
        [_msg(id=10)],
    ]
    first = await telegram_module.async_list_media("200", kind, 2, "13")
    second = await telegram_module.async_list_media("200", kind, 2, first["next"])
    assert [message["id"] for message in first["items"]] == [12, 11]
    assert (first["next"], first["scanned"]) == (11, 2)
    assert [message["id"] for message in second["items"]] == [10]
    assert (second["next"], second["scanned"]) == (None, 1)
    assert [
        item.kwargs["max_id"] for item in telegram_client.get_messages.await_args_list
    ] == [13, 11]
    assert all(
        isinstance(item.kwargs["filter"], filter_type)
        for item in telegram_client.get_messages.await_args_list
    )


async def test_invalid_history_media_and_reply_inputs(
    telegram_module: TelegramUserModule, telegram_client: AsyncMock
) -> None:
    with pytest.raises(MessengerError, match="Invalid cursor"):
        await telegram_module.async_get_messages("200", 10, "bad-cursor")
    with pytest.raises(MessengerError, match="Invalid cursor"):
        await telegram_module.async_list_media("200", "links", 10, "bad-cursor")
    with pytest.raises(MessengerError, match="Unknown media kind"):
        await telegram_module.async_list_media("200", "unknown", 10, None)
    with pytest.raises(MessengerError, match="Invalid message id"):
        await telegram_module.async_send_text("200", "Test", reply_to="bad-id")
    telegram_client.get_messages.assert_not_awaited()
    telegram_client.send_message.assert_not_awaited()


async def test_outgoing_telegram_mentions_are_resolved(
    telegram_module: TelegramUserModule, telegram_client: AsyncMock
) -> None:
    peer = types.InputPeerUser(200, 1)
    mentioned = types.InputPeerUser(201, 2)
    telegram_client.get_input_entity.side_effect = [peer, mentioned]
    telegram_client.send_message.return_value = _msg(id=55, out=True, message="@tester")
    result = await telegram_module.async_send_text(
        "200",
        "@tester",
        mentions=[
            {},
            {"id": "invalid", "offset": 0, "length": 7},
            {"id": "201", "offset": 0, "length": 7},
        ],
    )
    assert result["id"] == 55
    request = telegram_client.send_message.await_args
    assert request.args == (peer, "@tester")
    [mention] = request.kwargs["formatting_entities"]
    assert isinstance(mention, types.InputMessageEntityMentionName)
    assert (mention.offset, mention.length, mention.user_id) == (0, 7, mentioned)


async def test_send_telegram_location(
    telegram_module: TelegramUserModule, telegram_client: AsyncMock
) -> None:
    telegram_client.send_file.return_value = _msg(
        out=True, geo=SimpleNamespace(lat=1.5, long=-2.5), message="Test point"
    )
    result = await telegram_module.async_send_location(
        "200", 1.5, -2.5, "Test point", reply_to="9"
    )
    assert result["location"] == {"lat": 1.5, "lon": -2.5}
    request = telegram_client.send_file.await_args
    assert isinstance(request.args[1], types.InputMediaGeoPoint)
    assert (request.args[1].geo_point.lat, request.args[1].geo_point.long) == (
        1.5,
        -2.5,
    )
    assert request.kwargs == {"caption": "Test point", "reply_to": 9}


@pytest.mark.parametrize("metadata_available", [True, False])
async def test_history_keeps_messages_when_optional_metadata_is_unavailable(
    telegram_module: TelegramUserModule,
    telegram_client: AsyncMock,
    metadata_available: bool,
) -> None:
    peer = types.InputPeerChannel(42, 1)
    reactor = types.PeerUser(201)
    recent = types.MessagePeerReaction(reactor, _msg().date, types.ReactionEmoji("❤"))
    message = _msg(
        out=True,
        is_channel=True,
        chat=SimpleNamespace(min=True),
        reply_to=SimpleNamespace(reply_to_msg_id=9),
        reactions=types.MessageReactions(
            [types.ReactionCount(types.ReactionEmoji("❤"), 1)],
            recent_reactions=[recent],
        ),
    )
    quote = _msg(id=9, out=True, message="Quoted message")
    telegram_client.get_input_entity.return_value = peer
    telegram_client.get_messages.side_effect = [
        [message],
        [quote] if metadata_available else None,
    ]
    if metadata_available:
        admin = types.ChatAdminRights(edit_messages=True)
        channel = types.Channel(
            42,
            "Test channel",
            types.ChatPhotoEmpty(),
            None,
            broadcast=True,
            admin_rights=admin,
        )
        telegram_client.get_entity.side_effect = [
            [types.User(201, first_name="Reactor")],
            channel,
        ]
    else:
        telegram_client.get_messages.side_effect = [
            [message],
            ValueError("quote unavailable"),
        ]
        telegram_client.get_entity.side_effect = [
            ValueError("reactor unavailable"),
            TimeoutError(),
        ]

    [result] = await telegram_module.async_get_messages("-1000000000042", 10, None)
    assert result["id"] == 10
    assert result["reaction_counts"] == {"❤️": 1}
    assert result["reactions"] == {"❤️": ["Reactor" if metadata_available else "201"]}
    assert result["reply"] == {
        "id": 9,
        "text": "Quoted message" if metadata_available else "",
        "sender": "Du" if metadata_available else "",
    }
    assert telegram_client.get_entity.await_args_list == [call([reactor]), call(peer)]
    assert telegram_client.get_messages.await_args_list == [
        call(peer, limit=10, max_id=0),
        call(peer, ids=[9]),
    ]


async def test_reaction_push_and_removal_without_refresh_in_response(
    telegram_module: TelegramUserModule, telegram_client: AsyncMock
) -> None:
    chosen = types.ReactionCount(types.ReactionEmoji("❤"), 1, chosen_order=0)
    kept = types.ReactionCount(types.ReactionEmoji("👍"), 2, chosen_order=1)
    original = _msg(reactions=types.MessageReactions([chosen, kept]))
    remaining = types.MessageReactions([kept])
    refreshed = _msg(reactions=remaining)
    telegram_client.get_messages.side_effect = [None, original, refreshed]
    telegram_client.return_value = SimpleNamespace(updates=[])

    with pytest.raises(MessengerError):
        await telegram_module.async_react("200", "", "❤️", remove=True)
    with pytest.raises(MessengerError):
        await telegram_module.async_react("200", "10", "❤️", remove=True)
    telegram_client.assert_not_awaited()
    await telegram_module.async_react("200", "10", "❤️", remove=True)
    request = telegram_client.await_args.args[0]
    assert isinstance(request, functions.messages.SendReactionRequest)
    assert request.reaction == [kept.reaction]
    *address, state = telegram_module._hub.emit_reactions.call_args.args
    assert address == ["telegram", "200", 10]
    assert state.counts == {"👍": 2}
    assert state.mine == ["👍"]

    await telegram_module._on_reactions(
        types.UpdateMessageReactions(
            types.PeerUser(200), 11, types.MessageReactions([])
        )
    )
    *address, state = telegram_module._hub.emit_reactions.call_args.args
    assert address == ["telegram", "200", 11]
    assert state.counts == {}


@pytest.mark.parametrize(
    ("method", "error", "message_id", "original"),
    [
        ("async_edit_message", MessageEditNotAllowed, "", None),
        ("async_edit_message", MessageEditNotAllowed, "10", None),
        ("async_delete_message", MessageDeleteNotAllowed, "0", None),
        ("async_delete_message", MessageDeleteNotAllowed, "10", _msg(chat_id=999)),
        ("async_get_forward_source", MessageForwardNotAllowed, "0", None),
        (
            "async_get_forward_source",
            MessageForwardNotAllowed,
            "10",
            _msg(chat_id=200, noforwards=True),
        ),
    ],
)
async def test_invalid_message_actions_do_not_mutate_telegram(
    telegram_module: TelegramUserModule,
    telegram_client: AsyncMock,
    method: str,
    error: type[MessengerError],
    message_id: str,
    original: Any,
) -> None:
    telegram_client.get_messages.return_value = original
    extra = ("edited text",) if method == "async_edit_message" else ()
    with pytest.raises(error):
        await getattr(telegram_module, method)("200", message_id, *extra)
    telegram_client.edit_message.assert_not_awaited()
    telegram_client.delete_messages.assert_not_awaited()
    telegram_client.forward_messages.assert_not_awaited()
    telegram_module._hub.emit_edit.assert_not_called()
    telegram_module._hub.emit_deleted.assert_not_called()


async def test_gateway_declines_forward_and_hides_missing_archive_ids(
    telegram_module: TelegramUserModule, telegram_client: AsyncMock
) -> None:
    original = _msg(id=10, chat_id=200)
    telegram_client.get_messages.side_effect = [original, [original, None]]
    telegram_client.forward_messages.return_value = None
    with pytest.raises(MessageForwardNotAllowed):
        await telegram_module.async_forward_message("200", "10", "201")
    assert await telegram_module.async_missing_messages("200", ["invalid"]) == set()
    assert await telegram_module.async_missing_messages(
        "200", ["10", "11", "invalid"]
    ) == {"11"}
    assert telegram_client.get_messages.await_args.kwargs == {"ids": [10, 11]}


@pytest.mark.parametrize("recover", [True, False])
async def test_incoming_message_resolves_chat_and_quote_when_possible(
    telegram_module: TelegramUserModule, recover: bool
) -> None:
    message = _msg(sender=None, reply_to=SimpleNamespace(reply_to_msg_id=9))
    message.get_reply_message = AsyncMock(return_value=_msg(id=9, message="Original"))
    event = SimpleNamespace(
        chat_id=200,
        chat=None,
        message=message,
        get_sender=AsyncMock(),
        get_chat=AsyncMock(return_value=types.User(200, first_name="Test chat")),
    )
    if not recover:
        event.get_sender.side_effect = ValueError
        event.get_chat.side_effect = ValueError
        message.get_reply_message.side_effect = ValueError

    await telegram_module._on_new_message(event)

    event.get_sender.assert_awaited_once()
    event.get_chat.assert_awaited_once()
    message.get_reply_message.assert_awaited_once()
    [payload] = telegram_module._hub.emit.call_args.args
    assert payload["chat"]["name"] == ("Test chat" if recover else "")
    assert payload["message"]["reply"]["text"] == ("Original" if recover else "")
    assert payload["message"]["id"] == 10


async def test_telegram_read_events_track_outgoing_and_incoming_separately(
    telegram_module: TelegramUserModule,
) -> None:
    older = SimpleNamespace(chat_id=200, max_id=9, outbox=True)
    newer = SimpleNamespace(chat_id=200, max_id=11, outbox=True)
    inbox = SimpleNamespace(chat_id=200, max_id=15, outbox=False)
    await telegram_module._on_read(inbox)
    telegram_module._hub.emit.assert_not_called()
    await telegram_module._on_read(newer)
    await telegram_module._on_read(older)
    await telegram_module._on_read_inbox(inbox)
    assert telegram_module._message(_msg(id=11, out=True), "200").read is True
    assert telegram_module._message(_msg(id=12, out=True), "200").read is False
    assert telegram_module._hub.emit.call_args_list == [
        call(
            {
                "type": "read",
                "module": "telegram",
                "chat_id": "200",
                "max_id": 11,
                "outbox": True,
            }
        ),
        call(
            {
                "type": "read",
                "module": "telegram",
                "chat_id": "200",
                "max_id": 9,
                "outbox": True,
            }
        ),
        call(
            {
                "type": "read",
                "module": "telegram",
                "chat_id": "200",
                "max_id": 15,
                "outbox": False,
            }
        ),
    ]


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        (_msg(media=object(), photo=object()), "image/jpeg"),
        (
            _msg(media=object(), document=SimpleNamespace(size=4, mime_type="")),
            "application/octet-stream",
        ),
        (
            _msg(media=object(), sticker=object(), document=SimpleNamespace(size=4)),
            "image/webp",
        ),
    ],
)
async def test_attachment_download_content_type(
    telegram_module: TelegramUserModule,
    telegram_client: AsyncMock,
    message: SimpleNamespace,
    expected: str,
) -> None:
    telegram_client.get_messages.return_value = message
    telegram_client.download_media.return_value = b"file"
    assert await telegram_module.async_get_media("200", "10") == (b"file", expected)
    telegram_client.download_media.assert_awaited_once_with(message, file=bytes)


@pytest.mark.parametrize(
    ("message_id", "message", "error", "downloaded"),
    [
        ("invalid", None, "Invalid message id", False),
        ("10", None, "No attachment", False),
        ("10", _msg(media=object()), "No attachment", False),
        (
            "10",
            _msg(
                media=object(),
                document=SimpleNamespace(size=MESSENGER_MEDIA_MAX_BYTES + 1),
            ),
            "Too large",
            False,
        ),
        (
            "10",
            _msg(
                media=object(),
                sticker=object(),
                document=SimpleNamespace(size=MESSENGER_MEDIA_MAX_BYTES + 1),
            ),
            "Too large",
            False,
        ),
        (
            "10",
            _msg(
                media=object(),
                sticker=object(),
                document=SimpleNamespace(size=10, mime_type="application/pdf"),
            ),
            "Unsupported sticker",
            True,
        ),
    ],
)
async def test_attachment_download_rejects_unavailable_or_unsupported_media(
    telegram_module: TelegramUserModule,
    telegram_client: AsyncMock,
    message_id: str,
    message: Any,
    error: str,
    downloaded: bool,
) -> None:
    telegram_client.get_messages.return_value = message
    with pytest.raises(MessengerError, match=error):
        await telegram_module.async_get_media("200", message_id)
    assert telegram_client.download_media.await_count == int(downloaded)


async def test_poll_update_replaces_answers_and_keeps_server_totals(
    telegram_module: TelegramUserModule,
    telegram_client: AsyncMock,
) -> None:
    telegram_client.send_message.return_value = _msg(
        media=SimpleNamespace(poll=SimpleNamespace(id=21)), out=True
    )
    sent = await telegram_module.async_create_poll("200", "Test poll?", ["One", "Two"])
    assert sent["poll"]["id"] == "21"
    telegram_client.assert_not_awaited()
    with pytest.raises(MessengerError, match="Umfrage-Option-ID"):
        await telegram_module.async_vote_poll("200", "10", ["not-hex"])
    telegram_client.assert_not_awaited()
    assert await telegram_module.async_vote_poll("200", "10", ["30"]) == {
        "voted": True,
        "option_ids": ["30"],
    }
    vote = telegram_client.await_args.args[0]
    assert isinstance(vote, functions.messages.SendVoteRequest)
    assert (vote.msg_id, vote.options) == (10, [b"0"])

    updated_poll = types.Poll(
        id=21,
        hash=0,
        question=types.TextWithEntities("Test poll closed?", []),
        answers=[types.PollAnswer(types.TextWithEntities("Updated answer", []), b"0")],
        closed=True,
        multiple_choice=True,
    )
    results = types.PollResults(
        results=[types.PollAnswerVoters(b"0", chosen=True, voters=2)],
        total_voters=2,
    )
    emit = telegram_module._hub.emit_poll_update
    await telegram_module._on_poll_update(types.UpdateMessagePoll(99, results))
    emit.assert_not_called()
    await telegram_module._on_poll_update(
        types.UpdateMessagePoll(21, results, poll=updated_poll)
    )
    emit.assert_called_once_with(
        "telegram",
        "200",
        "10",
        {
            "id": "21",
            "question": "Test poll closed?",
            "multiple_answers": True,
            "closed": True,
            "total_votes": 2,
            "options": [
                {"id": "30", "text": "Updated answer", "votes": 2, "voted": True}
            ],
        },
    )


@pytest.mark.parametrize("converted", [False, True])
async def test_voice_upload_falls_back_to_audio_on_conversion_failure(
    telegram_module: TelegramUserModule,
    telegram_client: AsyncMock,
    monkeypatch: pytest.MonkeyPatch,
    converted: bool,
) -> None:
    source = OutgoingMedia(b"audio", "test.webm", "audio/webm", "voice")
    voice = OutgoingMedia(b"converted", "test.ogg", "audio/ogg", "voice", duration=2)
    convert = AsyncMock(return_value=voice if converted else None)
    monkeypatch.setattr(telegram_user, "async_convert_voice", convert)
    telegram_client.send_file.return_value = _msg(id=55, out=True)

    result = await telegram_module.async_send_media("200", source, "")
    convert.assert_awaited_once_with(telegram_module.hass, source, "ogg")
    assert result["id"] == 55
    request = telegram_client.send_file.await_args
    upload = request.args[1]
    assert upload.getvalue() == (voice.data if converted else source.data)
    assert upload.name == (voice.filename if converted else source.filename)
    assert request.kwargs["voice_note"] is converted
    if converted:
        [attribute] = request.kwargs["attributes"]
        assert isinstance(attribute, types.DocumentAttributeAudio)
        assert (attribute.duration, attribute.voice) == (2, True)
    else:
        assert request.kwargs["attributes"] is None


async def test_telegram_rejects_unsupported_attachment_options_before_upload(
    telegram_module: TelegramUserModule,
    telegram_client: AsyncMock,
) -> None:
    with pytest.raises(HomeAssistantError) as sticker:
        await telegram_module.async_send_sticker(
            "200", OutgoingMedia(b"image", "test.png", "image/png", "sticker")
        )
    assert sticker.value.translation_key == "messenger_sticker_format"
    with pytest.raises(HomeAssistantError) as view_once:
        await telegram_module.async_send_media(
            "-1000000000042",
            OutgoingMedia(b"image", "test.png", "image/png", "photo", view_once=True),
            "",
        )
    assert view_once.value.translation_key == "messenger_view_once_unsupported"
    telegram_client.send_file.assert_not_awaited()


async def test_telegram_login_checks_authorization(
    hass: HomeAssistant, telegram_client: AsyncMock, telegram_factory: Mock
) -> None:
    login = TelegramLogin(hass, 1, "test-hash")
    telegram_client.send_code_request.return_value = SimpleNamespace(
        phone_code_hash="h"
    )
    await login.async_send_code("+12025550101")
    with pytest.raises(PhoneCodeEmptyError):
        await login.async_sign_in_code("   \t  ")
    telegram_client.sign_in.assert_not_awaited()
    telegram_client.is_user_authorized.return_value = False
    with pytest.raises(PhoneCodeEmptyError):
        await login.async_sign_in_code("00000")
    with pytest.raises(MessengerError):
        await login.async_sign_in_password("test")
    telegram_client.session.save.assert_not_called()
    await login.async_close()


async def test_telegram_retries_until_connected(
    hass: HomeAssistant,
    telegram_client: AsyncMock,
    telegram_factory: Mock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sleeper = AsyncMock()
    monkeypatch.setattr(telegram_user, "asyncio", Mock(wraps=asyncio, sleep=sleeper))
    telegram_client.connect.side_effect = [OSError] * 8 + [None]
    module = TelegramUserModule(hass, MagicMock(), 1, "hash", "stored")
    await module.async_start()
    assert module.status == STATUS_CONNECTED and module.error is None
    assert sleeper.await_args_list == [
        call(n) for n in (5, 10, 20, 40, 80, 160, 300, 300)
    ]
    assert telegram_client.disconnect.await_count == 8
    assert telegram_client.add_event_handler.call_count == 9
    await module.async_stop()
    telegram_client.log_out.assert_not_called()


async def test_telegram_revoked_session_needs_reauth(
    hass: HomeAssistant, telegram_client: AsyncMock, telegram_factory: Mock
) -> None:
    telegram_client.connect.side_effect = AuthKeyUnregisteredError(None)
    module = TelegramUserModule(hass, MagicMock(), 1, "hash", "stored")
    await module.async_start()
    assert (module.status, module.error) == (STATUS_UNAUTHORIZED, "session_expired")
    telegram_client.disconnect.assert_awaited_once()


@pytest.mark.parametrize("connected", [True, False])
async def test_telegram_logout_retries_without_losing_session(
    hass: HomeAssistant,
    telegram_client: AsyncMock,
    telegram_factory: Mock,
    telegram_module: TelegramUserModule,
    connected: bool,
) -> None:
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    from custom_components.chatassistant.const import (
        CONF_MSG_TELEGRAM_ENABLED,
        CONF_TG_API_HASH,
        CONF_TG_API_ID,
        DOMAIN,
    )

    entry = MockConfigEntry(
        domain=DOMAIN,
        options={
            CONF_MSG_TELEGRAM_ENABLED: connected,
            CONF_TG_API_ID: "1",
            CONF_TG_API_HASH: "test-hash",
        },
    )
    entry.add_to_hass(hass)
    await async_save_session(hass, "stored-session")
    if connected:
        hub = MessengerHub(hass)
        hub.modules["telegram"] = telegram_module
        entry.runtime_data = SimpleNamespace(messenger_hub=hub)
    telegram_client.log_out.side_effect = [False, True]
    telegram_client.is_connected.return_value = True
    api = hass.config_entries.options
    form = await api.async_init(entry.entry_id)
    for step in ("messengers", "telegram"):
        form = await api.async_configure(form["flow_id"], {"next_step_id": step})

    async def logout() -> dict[str, Any]:
        return await api.async_configure(
            form["flow_id"], {"advanced": {"tg_logout": True}}
        )

    assert (await logout())["errors"] == {"base": "telegram_logout_failed"}
    assert await async_load_session(hass) == "stored-session"
    assert entry.options[CONF_MSG_TELEGRAM_ENABLED] is connected
    await logout()
    assert await async_load_session(hass) == ""
    assert entry.options[CONF_MSG_TELEGRAM_ENABLED] is False
    assert telegram_client.log_out.await_count == 2
    assert telegram_factory.call_count == (0 if connected else 2)


async def test_telegram_logout_while_reconnecting(
    telegram_module: TelegramUserModule,
    telegram_client: AsyncMock,
    telegram_factory: Mock,
) -> None:
    telegram_module._client = None
    telegram_module.status = STATUS_ERROR
    telegram_client.connect.side_effect = AuthKeyUnregisteredError(None)
    await telegram_module.async_logout()
    assert telegram_module.status == STATUS_STOPPED
    telegram_client.log_out.assert_not_called()


async def test_telegram_stopped_during_retry(
    hass: HomeAssistant,
    telegram_client: AsyncMock,
    telegram_factory: Mock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A stopped module must not create another client when the delay expires."""
    module = TelegramUserModule(hass, MagicMock(), 1, "hash", "stored")
    telegram_client.connect.side_effect = ConnectionError

    async def stop_during_delay(delay: int) -> None:
        assert delay == 5
        await module.async_stop()

    monkeypatch.setattr(
        telegram_user, "asyncio", Mock(wraps=asyncio, sleep=stop_during_delay)
    )
    await module.async_start()
    assert module.status == STATUS_STOPPED
    telegram_factory.assert_called_once()
