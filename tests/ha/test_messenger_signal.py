"""Unit tests for the Signal messenger module without network access."""
from __future__ import annotations

import asyncio
import base64
from io import BytesIO
import json
from pathlib import Path
import time
from typing import Any, Self
from unittest.mock import AsyncMock, MagicMock, call, patch
import wave

import aiohttp
import pytest
from test_live_messengers import _attach_runtime_data

from custom_components.chatassistant.const import (
    MESSENGER_MEDIA_MAX_BYTES,
    SIGNAL_HISTORY_MAX_CHATS,
)
from custom_components.chatassistant.messenger import MessengerHub, signal_cli
from custom_components.chatassistant.messenger.base import (
    STATUS_CONNECTED,
    STATUS_ERROR,
    STATUS_PAIRING,
    STATUS_STARTING,
    STATUS_UNAUTHORIZED,
    MessageDeleteNotAllowed,
    MessageEditNotAllowed,
    MessageForwardNotAllowed,
    MessengerError,
    OutgoingMedia,
)
from custom_components.chatassistant.messenger.signal_cli import (
    SENT_MEDIA_KEEP,
    SignalClient,
    SignalModule,
    _iso,
    _media_kind,
    _message_id,
    _shared_contact,
    async_test_connection,
    group_chat_id,
    recipient_for,
    user_chat_id,
    valid_phone,
)
from custom_components.chatassistant.views import ChatAssistantMessengerUploadView
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

pytestmark = pytest.mark.usefixtures("german_texts")

UUID_ALICE = "11111111-1111-1111-1111-111111111111"
UUID_BOB = "22222222-2222-2222-2222-222222222222"
PHONE_ALICE = "+15550000001"
PHONE_BOB = "+15550000002"
GROUP_B64 = base64.b64encode(b"family-group-01").decode()


def _make_module() -> tuple[SignalModule, MagicMock]:
    hass = MagicMock()
    # A confirmed send keeps its history entry in a task of its own
    hass.async_create_task.side_effect = (
        lambda coro, *_args, **_kwargs: asyncio.get_running_loop().create_task(coro)
    )
    hub = MagicMock()
    hub.is_deleted.return_value = False
    mod = SignalModule(hass, hub, "http://127.0.0.1:8080", PHONE_ALICE)
    mod.account = PHONE_ALICE
    mod._by_number[PHONE_ALICE] = UUID_ALICE
    mod._save = MagicMock()  # type: ignore[method-assign]
    return mod, hub


def test_chat_ids_phone_and_media_helpers() -> None:
    """Test phone validation, chat ID mapping, recipient translation, and media kind."""
    assert valid_phone(PHONE_ALICE) is True
    assert valid_phone("017012345") is False
    assert valid_phone("+12") is False

    assert _iso(0) == "1970-01-01T00:00:00+00:00"
    assert _iso("bad") is None  # type: ignore[arg-type]

    assert _media_kind("image/webp") == "sticker"
    assert _media_kind("image/jpeg") == "photo"
    assert _media_kind("video/mp4") == "video"
    assert _media_kind("audio/ogg") == "voice"
    assert _media_kind("audio/mpeg") == "audio"
    assert _media_kind("application/pdf") == "document"

    assert user_chat_id(UUID_BOB, PHONE_BOB) == f"u:{UUID_BOB}"
    assert user_chat_id(None, PHONE_BOB) == "n:15550000002"
    assert user_chat_id(None, "invalid") is None

    gid = group_chat_id(GROUP_B64)
    assert gid is not None and gid.startswith("g:")
    assert group_chat_id("not-valid-base64!") is None

    assert recipient_for(f"u:{UUID_BOB}") == UUID_BOB
    assert recipient_for("n:15550000002") == PHONE_BOB
    assert recipient_for(gid).startswith("group.")
    for bad in ("", "x:123", "u:short", "n:abc", "g:zz"):
        with pytest.raises(MessengerError):
            recipient_for(bad)

    assert _message_id(f"u:{UUID_BOB}", 1000, UUID_BOB, out=False) == "1000"
    assert _message_id(gid, 1000, UUID_BOB, out=False) == "1000-22222222"
    assert _message_id(gid, 1000, UUID_ALICE, out=True) == "1000"


@pytest.mark.asyncio
async def test_handle_incoming_media_quote_reaction_edit_delete() -> None:
    """Test incoming message, quote, reaction, edit, delete, and view-once handling."""
    mod, hub = _make_module()
    chat_id = f"u:{UUID_BOB}"
    now_ms = int(time.time() * 1000) - 5000

    # Incoming text + attachment
    await mod._handle(
        {
            "envelope": {
                "sourceUuid": UUID_BOB,
                "sourceNumber": PHONE_BOB,
                "sourceName": "Bob",
                "timestamp": now_ms,
                "dataMessage": {
                    "timestamp": now_ms,
                    "message": "Look!",
                    "attachments": [
                        {
                            "id": "att1",
                            "contentType": "image/png",
                            "filename": "pic.png",
                            "size": 123,
                        }
                    ],
                },
            }
        }
    )
    assert len(mod._chats[chat_id]["messages"]) == 1
    first = mod._message(mod._chats[chat_id]["messages"][0]).to_dict()
    assert first["text"] == "Look!"
    assert first["media"] == "photo"
    assert mod._names[chat_id] == "Bob"

    # Incoming quote reply
    reply_ms = now_ms + 1000
    await mod._handle(
        {
            "envelope": {
                "sourceUuid": UUID_BOB,
                "sourceName": "Bob",
                "dataMessage": {
                    "timestamp": reply_ms,
                    "message": "Replying",
                    "quote": {
                        "id": now_ms,
                        "authorUuid": UUID_BOB,
                        "text": "Look!",
                    },
                },
            }
        }
    )
    second = mod._message(mod._chats[chat_id]["messages"][1]).to_dict()
    assert second["reply"]["text"] == "📷 Look!"
    assert second["reply"]["sender"] == "Bob"

    # Incoming reaction
    await mod._handle(
        {
            "envelope": {
                "sourceUuid": UUID_BOB,
                "sourceName": "Bob",
                "dataMessage": {
                    "reaction": {
                        "emoji": "❤️",
                        "targetAuthorUuid": UUID_BOB,
                        "targetSentTimestamp": now_ms,
                        "isRemove": False,
                    }
                },
            }
        }
    )
    reacted = mod._message(mod._chats[chat_id]["messages"][0]).to_dict()
    assert reacted["reaction_counts"] == {"❤️": 1}

    # Incoming edit
    await mod._handle(
        {
            "envelope": {
                "sourceUuid": UUID_BOB,
                "dataMessage": None,
                "editMessage": {
                    "targetSentTimestamp": reply_ms,
                    "dataMessage": {
                        "timestamp": reply_ms + 500,
                        "message": "Replying edited",
                    },
                },
            }
        }
    )
    edited = mod._message(mod._chats[chat_id]["messages"][1]).to_dict()
    assert edited["text"] == "Replying edited"
    hub.emit_edit.assert_called()

    # Remote delete
    await mod._handle(
        {
            "envelope": {
                "sourceUuid": UUID_BOB,
                "dataMessage": {
                    "remoteDelete": {"timestamp": now_ms},
                },
            }
        }
    )
    deleted = mod._message(mod._chats[chat_id]["messages"][0]).to_dict()
    assert deleted["deleted"] is True

    # View-once strips attachments
    vo_ms = reply_ms + 1000
    await mod._handle(
        {
            "envelope": {
                "sourceUuid": UUID_BOB,
                "dataMessage": {
                    "timestamp": vo_ms,
                    "viewOnce": True,
                    "attachments": [{"id": "secret", "contentType": "image/jpeg"}],
                },
            }
        }
    )
    vo_msg = mod._chats[chat_id]["messages"][-1]
    assert vo_msg["att"] is None
    assert "Einmal ansehen" in vo_msg["text"]


@pytest.mark.asyncio
async def test_malformed_envelopes_typing_expiry_and_mocked_send() -> None:
    """Test broken envelopes, typing, expiry pruning, and mocked HTTP send."""
    mod, hub = _make_module()
    # Broken inputs do not raise
    await mod._handle("bad")  # type: ignore[arg-type]
    await mod._handle({"envelope": "bad"})
    await mod._handle({"envelope": {"dataMessage": {"message": "no sender"}}})

    # Typing event
    await mod._handle(
        {
            "envelope": {
                "sourceUuid": UUID_BOB,
                "typingMessage": {
                    "action": "STARTED",
                    "timestamp": int(time.time() * 1000),
                },
            }
        }
    )
    hub.emit_typing.assert_called_once()

    # Expired message pruning
    chat_id = f"u:{UUID_BOB}"
    mod._chat(chat_id, "user")["messages"].append(
        {"id": "old", "expires": time.time() - 10}
    )
    mod._prune_expired()
    assert mod._chats[chat_id]["messages"] == []

    # Mocked HTTP send_text
    mod.status = "connected"
    mod._client.request = AsyncMock(return_value=[{"timestamp": "1700000000000"}])
    sent = await mod.async_send_text(chat_id, "Hello Signal")
    assert sent["id"] == "1700000000000"
    mod._client.request.assert_awaited_once()


class _FakeSignalResp:
    def __init__(
        self,
        status: int = 200,
        text_data: str = "",
        *,
        body: bytes = b"",
        content_type: str = "application/json",
        content_length: int | None = None,
    ) -> None:
        self.status = status
        self._text = text_data
        self._body = body
        self.content_type = content_type
        self.content_length = content_length

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None

    async def text(self) -> str:
        return self._text

    async def read(self) -> bytes:
        return self._body


class _FakeSignalWS:
    def __init__(self, messages: list[Any]) -> None:
        self._messages = list(messages)

    def __aiter__(self) -> Self:
        return self

    async def __anext__(self) -> Any:
        if not self._messages:
            raise StopAsyncIteration
        return self._messages.pop(0)

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None


@pytest.mark.asyncio
async def test_signal_client_http_and_run_loop() -> None:
    """Test SignalClient request paths, account helpers, async_test_connection, start/stop, and _run."""
    assert _shared_contact({"contacts": ["bad", {"name": "bad"}]}) is None

    hass = MagicMock()
    client = SignalClient(hass, "http://127.0.0.1:8080")
    session = MagicMock()
    session.request = MagicMock(
        side_effect=[
            _FakeSignalResp(404),
            _FakeSignalResp(200, content_length=MESSENGER_MEDIA_MAX_BYTES + 1),
            _FakeSignalResp(200, body=b"IMG", content_type="image/png"),
            _FakeSignalResp(204),
            _FakeSignalResp(200, text_data=""),
            _FakeSignalResp(200, text_data="plain-ok"),
            _FakeSignalResp(200, text_data=json.dumps({"mode": "invalid"})),
            _FakeSignalResp(200, text_data=json.dumps({"mode": "json-rpc"})),
            _FakeSignalResp(200, text_data=json.dumps([PHONE_ALICE])),
            _FakeSignalResp(200, text_data=json.dumps([])),
            _FakeSignalResp(200, text_data=json.dumps({})),
            _FakeSignalResp(200, text_data=json.dumps({})),
            _FakeSignalResp(200, text_data=json.dumps({})),
            _FakeSignalResp(200, text_data=json.dumps({})),
        ]
    )
    with patch(
        "custom_components.chatassistant.messenger.signal_cli.async_get_clientsession",
        return_value=session,
    ):
        assert await client.request("GET", "/opt", missing_ok=True) is None
        with pytest.raises(MessengerError, match="File too large"):
            await client.request("GET", "/att", raw=True)
        assert await client.request("GET", "/att", raw=True) == (b"IMG", "image/png")
        assert await client.request("DELETE", "/item") is None
        assert await client.request("GET", "/empty") is None
        assert await client.request("GET", "/plain") == "plain-ok"
        with pytest.raises(MessengerError, match="wrong_mode"):
            await async_test_connection(hass, "http://127.0.0.1:8080")
        assert await async_test_connection(hass, "http://127.0.0.1:8080") == [PHONE_ALICE]
        assert await client.accounts() == []
        await client.register(PHONE_ALICE, "cap", False)
        await client.verify(PHONE_ALICE, "123456", "9999")
        await client.set_pin(PHONE_ALICE, "9999")
        await client.set_profile_name(PHONE_ALICE, "Home")

    for exc, pattern in (
        (aiohttp.ClientError("conn err"), "not reachable"),
        (TimeoutError(), "did not answer"),
    ):
        err_sess = MagicMock()
        err_sess.request = MagicMock(side_effect=exc)
        with (
            patch(
                "custom_components.chatassistant.messenger.signal_cli.async_get_clientsession",
                return_value=err_sess,
            ),
            pytest.raises(MessengerError, match=pattern),
        ):
            await client.request("GET", "/err")

    # async_start / async_stop with deleted message, scrubbed quote, and pending attachment task
    mod, hub = _make_module()
    chat_id = f"u:{UUID_BOB}"
    store = MagicMock(
        async_load=AsyncMock(
            return_value={
                "chats": {
                    chat_id: {
                        "kind": "user",
                        "messages": [
                            {"id": "100", "chat_id": chat_id, "sort": 100, "out": False, "text": "x"},
                            {"id": "200", "chat_id": chat_id, "sort": 200, "out": False, "text": "y", "reply": {"id": "100", "text": "x"}},
                        ],
                    }
                },
                "names": {chat_id: "Bob"},
            }
        ),
        async_save=AsyncMock(),
        async_delay_save=MagicMock(),
    )
    hub.is_deleted.side_effect = lambda _m, _c, mid: mid == "100"
    mod.hass.async_create_background_task = lambda coro, name=None: asyncio.create_task(coro)
    # The index names the last used history; its file is the mock store
    mod._index_store = MagicMock(
        async_load=AsyncMock(
            return_value={
                "entries": [{"key": signal_cli.SIGNAL_HISTORY_STORE_KEY}],
                "current": signal_cli.SIGNAL_HISTORY_STORE_KEY,
            }
        )
    )
    with (
        patch.object(mod, "_run", AsyncMock()),
        patch.object(mod, "_history_store", return_value=store),
    ):
        await mod.async_start()
        mod._attachment_task = asyncio.create_task(asyncio.sleep(10))
        await mod.async_stop()
    hub.is_deleted.side_effect = None
    hub.is_deleted.return_value = False
    assert mod._chats[chat_id]["messages"][1]["reply"]["deleted"] is True

    # _set_status noop & _find_account miss
    mod._set_status(mod.status, mod.error)
    mod._client.account_identities = AsyncMock(return_value={})
    assert await mod._find_account() is None

    # _run covers: unlinked pairing -> not_registered -> connected WS -> ClientError (CONNECTED->STARTING) -> MessengerError -> stop
    mod._number = ""
    mod._stopping = False
    calls = 0

    async def _find_seq() -> str | None:
        nonlocal calls
        calls += 1
        if calls == 1:
            return None
        if calls == 2:
            mod._number = PHONE_ALICE
            return None
        return PHONE_ALICE

    mod._find_account = _find_seq  # type: ignore[method-assign]
    mod._refresh_edit_capability = AsyncMock()  # type: ignore[method-assign]
    mod._client.request = AsyncMock(
        side_effect=[
            MessengerError("contacts down"),  # call 3 _refresh_directory except
            None,
            [{"internal_id": GROUP_B64, "name": "Fam", "member": True, "blocked": False}],  # call 4
            None,
            [],  # call 5
        ]
    )
    ws_conn = _FakeSignalWS(
        [
            MagicMock(type=aiohttp.WSMsgType.TEXT, data="{bad"),
            MagicMock(type=aiohttp.WSMsgType.CLOSED, data=None),
        ]
    )
    ws_sess = MagicMock()
    ws_sess.ws_connect = MagicMock(
        side_effect=[
            ws_conn,
            aiohttp.ClientError("ws drop"),
            MessengerError("boom"),
        ]
    )
    sleep_seen: list[str | None] = []

    async def _sleep_spy(_delay: float) -> None:
        sleep_seen.append(mod.status)
        if mod.status == STATUS_ERROR:
            mod._stopping = True

    with (
        patch(
            "custom_components.chatassistant.messenger.signal_cli.async_get_clientsession",
            return_value=ws_sess,
        ),
        patch("custom_components.chatassistant.messenger.signal_cli.asyncio.sleep", _sleep_spy),
        patch.object(mod, "_bind_account", AsyncMock()),
    ):
        await mod._run()
    assert STATUS_PAIRING in sleep_seen
    assert STATUS_UNAUTHORIZED in sleep_seen
    assert STATUS_STARTING in sleep_seen
    assert mod.status == STATUS_ERROR


@pytest.mark.parametrize(
    ("body", "error"),
    [
        ('{"error": "gateway rejected request"}', "gateway rejected request"),
        ("bad gateway response", "bad gateway response"),
        ("", "Signal error 500"),
    ],
)
async def test_signal_http_error_details(body: str, error: str) -> None:
    """Keep useful error details from failed gateway responses."""
    client = SignalClient(MagicMock(), "https://signal.example.invalid")
    session = MagicMock()
    session.request.return_value = _FakeSignalResp(500, text_data=body)
    with (
        patch.object(signal_cli, "async_get_clientsession", return_value=session),
        pytest.raises(MessengerError, match=error),
    ):
        await client.request("GET", "/v1/accounts")


async def test_signal_discovers_account_and_receives_after_reconnect() -> None:
    """Reconnect to the registered account after a WebSocket disconnect."""
    mod, hub = _make_module()
    mod.account = None
    # Binding the history is covered in test_signal_history_accounts.py
    mod._bind_account = AsyncMock(return_value=True)  # type: ignore[method-assign]
    gateway = MagicMock()
    responses = [
        [{"number": PHONE_ALICE, "aci": UUID_ALICE}, {"number": ""}],
        {"version": "0.95.1"},
        [{"uuid": UUID_BOB, "number": PHONE_BOB, "profile_name": "Test contact"}],
        [{"internal_id": GROUP_B64, "member": True}],
    ]
    gateway.request.side_effect = [
        _FakeSignalResp(200, text_data=json.dumps(body)) for body in responses * 2
    ]
    message = {
        "envelope": {
            "sourceUuid": UUID_BOB,
            "dataMessage": {"timestamp": 1100, "message": "After reconnect"},
        }
    }
    gateway.ws_connect.side_effect = [
        aiohttp.ClientConnectionError("disconnected"),
        _FakeSignalWS(
            [
                MagicMock(type=aiohttp.WSMsgType.TEXT, data=json.dumps(message)),
                MagicMock(type=aiohttp.WSMsgType.CLOSED),
            ]
        ),
    ]
    delays: list[float] = []

    async def backoff(delay: float) -> None:
        delays.append(delay)
        if len(delays) == 2:
            mod._stopping = True

    with (
        patch.object(signal_cli, "async_get_clientsession", return_value=gateway),
        patch.object(signal_cli.asyncio, "sleep", backoff),
    ):
        await mod._run()

    assert delays == [2, 2]
    ws_call = call(f"ws://127.0.0.1:8080/v1/receive/{PHONE_ALICE}", heartbeat=30)
    assert gateway.ws_connect.call_args_list == [ws_call, ws_call]
    assert mod.account == PHONE_ALICE
    assert mod.status == STATUS_CONNECTED
    assert mod.capabilities >= {"edit", "delete_for_all"}
    assert mod._by_number[PHONE_BOB] == UUID_BOB
    assert hub.emit.call_args.args[0]["message"]["id"] == "1100"
    chats = await mod.async_list_chats(limit=2)
    assert [(chat["name"], chat["last_text"]) for chat in chats] == [
        ("Test contact", "After reconnect"),
        ("Gruppe", ""),
    ]


async def _signal_sync_sent(mod: SignalModule, **sent: Any) -> None:
    """Deliver a sent-message sync envelope from the linked device."""
    await mod._handle(
        {
            "envelope": {
                "sourceUuid": UUID_ALICE,
                "syncMessage": {"sentMessage": sent},
            }
        }
    )


async def test_signal_group_sync_tracks_changes_from_linked_device() -> None:
    """Update the same group history through synced edits, reactions and deletes."""
    mod, hub = _make_module()
    mod.status = STATUS_CONNECTED
    chat_id = group_chat_id(GROUP_B64)
    assert chat_id is not None
    group = {"groupId": GROUP_B64}
    deleted: set[str] = set()

    def remember_deletion(
        _module: str, _chat_id: str, message_id: str, _snapshot: Any = None
    ) -> None:
        deleted.add(message_id)

    hub.emit_deleted.side_effect = remember_deletion
    hub.is_deleted.side_effect = lambda _module, _chat_id, message_id: (
        message_id in deleted
    )
    await mod._handle(
        {
            "envelope": {
                "sourceUuid": UUID_BOB,
                "dataMessage": {
                    "groupInfo": group,
                    "timestamp": 1000,
                    "message": "Original",
                },
            }
        }
    )
    await _signal_sync_sent(
        mod,
        groupInfo=group,
        timestamp=1100,
        message="Reply",
        quote={"id": 1000, "authorUuid": UUID_BOB},
    )
    _, reply = await mod.async_get_messages(chat_id, 10, None)
    assert reply["out"] is True
    assert reply["reply"]["text"] == "Original"

    await _signal_sync_sent(
        mod,
        groupInfo=group,
        editMessage={
            "targetSentTimestamp": 1100,
            "dataMessage": {"timestamp": 1200, "message": "Edited reply"},
        },
    )
    await _signal_sync_sent(
        mod,
        groupInfo=group,
        reaction={
            "targetSentTimestamp": 1000,
            "targetAuthorUuid": UUID_BOB,
            "emoji": "👍",
        },
    )
    original, reply = await mod.async_get_messages(chat_id, 10, None)
    assert reply["text"] == "Edited reply"
    assert original["own_reactions"] == ["👍"]

    await _signal_sync_sent(
        mod,
        groupInfo=group,
        adminDelete={"targetAuthorUuid": UUID_BOB, "targetTimestamp": 1000},
    )
    original, reply = await mod.async_get_messages(chat_id, 10, None)
    assert original["deleted"] is True
    assert reply["reply"]["deleted"] is True
    assert reply["reply"]["text"] == ""

    await _signal_sync_sent(
        mod, groupInfo=group, remoteDelete={"targetTimestamp": 1100}
    )
    assert (await mod.async_get_messages(chat_id, 10, None))[-1]["deleted"] is True
    hub.emit_deleted.assert_any_call("signal", chat_id, "1100", None)


async def test_signal_sync_contact_and_search_history() -> None:
    """Normalize native contacts and search message text or attachment names."""
    mod, _ = _make_module()
    mod.status = STATUS_CONNECTED
    destination = {"destinationUuid": UUID_BOB}
    chat_id = f"u:{UUID_BOB}"
    await _signal_sync_sent(
        mod,
        **destination,
        timestamp=1000,
        contacts=[
            {
                "name": {"given": "Test", "family": "Contact"},
                "phone": [{"value": PHONE_BOB}, {"value": PHONE_BOB}],
            }
        ],
    )
    await _signal_sync_sent(
        mod,
        **destination,
        timestamp=1100,
        attachments=[{"id": "test-pdf", "filename": "Contact.pdf"}],
    )
    await _signal_sync_sent(mod, **destination, timestamp=1200, message="Unrelated")
    await _signal_sync_sent(
        mod, **destination, timestamp=1300, message="Contact deleted"
    )
    await _signal_sync_sent(mod, **destination, remoteDelete={"targetTimestamp": 1300})

    hits = await mod.async_search(chat_id, "CONTACT", limit=10)
    assert [message["id"] for message in hits] == ["1100", "1000"]
    assert hits[-1]["contact"] == {"name": "Test Contact", "numbers": [PHONE_BOB]}
    assert (await mod.async_search(chat_id, "contact", limit=1)) == hits[:1]


async def test_signal_contact_card_cannot_be_edited() -> None:
    """A synced outgoing contact card is locked for edits in the backend too."""
    mod, _ = _make_module()
    mod.status = STATUS_CONNECTED
    mod.capabilities |= {"edit"}
    request = AsyncMock()
    chat_id = f"u:{UUID_BOB}"
    stamp = int(time.time() * 1000)
    await _signal_sync_sent(
        mod,
        destinationUuid=UUID_BOB,
        timestamp=stamp,
        contacts=[{"name": {"given": "Test"}, "phone": [{"value": PHONE_BOB}]}],
    )
    mod._client.request = request
    card = (await mod.async_get_messages(chat_id, 10, None))[-1]
    assert card["contact"] and not card.get("edit_allowed")
    with pytest.raises(MessageEditNotAllowed):
        await mod.async_edit_message(chat_id, card["id"], "Changed")
    request.assert_not_awaited()


@pytest.mark.parametrize("legacy_quote", [False, True])
async def test_signal_edit_preserves_reply(legacy_quote: bool) -> None:
    """Send an edit with the reply fields from current or older stored history."""
    mod, hub = _make_module()
    mod.status = STATUS_CONNECTED
    mod.capabilities |= {"edit"}
    request = AsyncMock()
    mod._client.request = request
    chat_id = f"u:{UUID_BOB}"
    stamp = int(time.time() * 1000)
    await mod._handle(
        {
            "envelope": {
                "sourceUuid": UUID_BOB,
                "dataMessage": {"timestamp": stamp - 100, "message": "Original"},
            }
        }
    )
    await _signal_sync_sent(
        mod,
        destinationUuid=UUID_BOB,
        timestamp=stamp,
        message="Reply",
        quote={"id": stamp - 100, "authorUuid": UUID_BOB, "text": "Original"},
    )
    if legacy_quote:
        mod._chats[chat_id]["messages"][-1].pop("edit_quote")
    request.return_value = [{"timestamp": str(stamp + 100)}]

    await mod.async_edit_message(chat_id, str(stamp), "Corrected reply")

    request.assert_awaited_once_with(
        "POST",
        "/v2/send",
        json_body={
            "number": PHONE_ALICE,
            "recipients": [UUID_BOB],
            "message": "Corrected reply",
            "edit_timestamp": stamp,
            "quote_timestamp": stamp - 100,
            "quote_author": UUID_BOB,
            "quote_message": "Original",
        },
    )
    hub.emit_edit.assert_called_once()
    assert (await mod.async_get_messages(chat_id, 10, None))[-1][
        "text"
    ] == "Corrected reply"

    hub.is_deleted.side_effect = lambda _module, _chat_id, mid: mid == str(stamp - 100)
    request.reset_mock()
    with pytest.raises(MessageEditNotAllowed):
        await mod.async_edit_message(chat_id, str(stamp), "Edit a deleted quote")
    request.assert_not_awaited()


async def test_signal_delete_cleans_media_and_retries_gateway_failure(
    tmp_path: Path,
) -> None:
    """Keep failed cleanup IDs in history and retry them after reconnect."""
    mod, hub = _make_module()
    mod.status = STATUS_CONNECTED
    mod.capabilities |= {"delete_for_all"}
    mod.hass.config.path.side_effect = lambda *parts: str(tmp_path.joinpath(*parts))
    mod.hass.async_add_executor_job = asyncio.to_thread
    mod.hass.async_create_background_task.side_effect = lambda coro, name: (
        asyncio.create_task(coro, name=name)
    )
    mod._store = MagicMock(async_save=AsyncMock())
    request = AsyncMock(side_effect=[None, MessengerError("unavailable"), None])
    mod._client.request = request
    chat_id = f"u:{UUID_BOB}"
    stamp = int(time.time() * 1000)
    mod._write_sent(stamp, b"photo")
    local_path = mod._media_dir() / str(stamp)
    await _signal_sync_sent(
        mod,
        destinationUuid=UUID_BOB,
        timestamp=stamp,
        attachments=[{"id": f"local:{stamp}"}, {"id": "test-gateway-file"}],
    )

    await mod.async_delete_message(chat_id, str(stamp))
    assert mod._attachment_task is not None
    await mod._attachment_task

    assert not local_path.exists()
    assert mod._attachment_cleanup == {"test-gateway-file"}
    hub.emit_deleted.assert_called_once()
    with pytest.raises(MessageDeleteNotAllowed):
        await mod.async_delete_message(chat_id, str(stamp))
    mod._schedule_attachment_cleanup()
    assert mod._attachment_task is not None
    await mod._attachment_task

    assert not mod._attachment_cleanup
    assert request.await_args_list == [
        call(
            "DELETE",
            f"/v1/remote-delete/{PHONE_ALICE}",
            json_body={"recipient": UUID_BOB, "timestamp": stamp},
        ),
        call("DELETE", "/v1/attachments/test-gateway-file", missing_ok=True),
        call("DELETE", "/v1/attachments/test-gateway-file", missing_ok=True),
    ]
    assert mod._store.async_save.await_args.args[0]["attachment_cleanup"] == [
        "test-gateway-file"
    ]


async def test_signal_typing_and_reacting_to_synced_message() -> None:
    """Use the original author and timestamp for reactions to sent messages."""
    mod, hub = _make_module()
    mod.status = STATUS_CONNECTED
    chat_id = f"u:{UUID_BOB}"
    request = AsyncMock()
    mod._client.request = request
    await _signal_sync_sent(
        mod, destinationUuid=UUID_BOB, timestamp=1000, message="Sent from phone"
    )

    await mod.async_send_typing(chat_id)
    await mod.async_react(chat_id, "1000", "👍", remove=False)
    await mod.async_react(chat_id, "1000", "👎", remove=True)
    await mod.async_react(chat_id, "1000", "👍", remove=True)

    reaction = {
        "recipient": UUID_BOB,
        "reaction": "👍",
        "target_author": PHONE_ALICE,
        "timestamp": 1000,
    }
    assert request.await_args_list == [
        call(
            "PUT",
            f"/v1/typing-indicator/{PHONE_ALICE}",
            json_body={"recipient": UUID_BOB},
        ),
        call("POST", f"/v1/reactions/{PHONE_ALICE}", json_body=reaction),
        call("DELETE", f"/v1/reactions/{PHONE_ALICE}", json_body=reaction),
    ]
    assert hub.emit_reactions.call_count == 2
    assert hub.emit_reactions.call_args.args[-1].mine == []


@pytest.mark.asyncio
async def test_signal_sync_events_quotes_reactions_edits_deletes_and_eviction() -> None:
    """Test sync read receipts, edits, deletes, group scrub_quote, _promote, and chat eviction."""
    mod, hub = _make_module()
    chat_u = f"u:{UUID_BOB}"
    chat_n = "n:15550000099"
    gid = group_chat_id(GROUP_B64)
    assert gid is not None

    # Merge n: into u:
    mod._chat(chat_n, "user")["messages"].append({"id": "1", "chat_id": chat_n, "sort": 1, "out": False})
    mod._names[chat_n] = "NumberName"
    mod._merge_number_chat("99999999-9999-9999-9999-999999999999", "+15550000099")
    assert "u:99999999-9999-9999-9999-999999999999" in mod._chats
    assert mod._preview(None) == ""
    assert mod._author_name(None) == ""

    # Note to self editability, bad quote, duplicate _add_message, sticker
    mod.capabilities = mod.capabilities | {"edit"}
    note_msg = mod._add_message(
        f"u:{UUID_ALICE}", "user", ts=10, text="note", out=True, author=UUID_ALICE, sender="Me", attachments=[]
    )
    assert note_msg is not None and mod._editability(note_msg) == (True, None)
    assert (
        mod._add_message(
            f"u:{UUID_ALICE}", "user", ts=10, text="note", out=True, author=UUID_ALICE, sender="Me", attachments=[]
        )
        is None
    )
    assert mod._reply_from_quote(chat_u, mod._chat(chat_u, "user"), {"id": "abc", "authorUuid": UUID_BOB}) is None
    assert mod._quote_snapshot({"id": 10, "authorUuid": ""}) is None
    st_msg = mod._add_message(
        chat_u, "user", ts=11, text="", out=False, author=UUID_BOB, sender="Bob", attachments=[], sticker=True
    )
    assert st_msg is not None and st_msg["kind"] == "sticker"

    # Chat eviction over SIGNAL_HISTORY_MAX_CHATS
    for i in range(SIGNAL_HISTORY_MAX_CHATS + 2):
        mod._chat(f"n:1555{i:07d}", "user")["last_sort"] = i + 100
    assert len(mod._chats) == SIGNAL_HISTORY_MAX_CHATS
    mod._chats.clear()

    # _handle: non-+ sourceNumber cleared, typing edge cases, sync readMessages, read receipt, group message with groupName, empty message skip
    await mod._handle(
        {
            "envelope": {
                "sourceUuid": UUID_BOB,
                "sourceNumber": "not-e164",
                "typingMessage": {"action": "BAD"},
            }
        }
    )
    await mod._handle(
        {
            "envelope": {
                "sourceUuid": UUID_BOB,
                "typingMessage": {"action": "STARTED", "timestamp": 1000},  # stale > 15s
            }
        }
    )
    num_only = "n:15550000002"
    mod._chat(num_only, "user")
    await mod._handle(
        {
            "envelope": {
                "sourceNumber": PHONE_BOB,
                "typingMessage": {"action": "STARTED", "timestamp": int(time.time() * 1000)},
            }
        }
    )

    # Empty dataMessage ignored; group dataMessage sets groupName
    await mod._handle({"envelope": {"sourceUuid": UUID_BOB, "dataMessage": {}}})
    await mod._handle(
        {
            "envelope": {
                "sourceUuid": UUID_BOB,
                "sourceName": "Bob",
                "dataMessage": {
                    "timestamp": 2000,
                    "message": "Hi group",
                    "groupInfo": {"groupId": GROUP_B64, "groupName": "Family"},
                },
            }
        }
    )
    assert mod._names[gid] == "Family"

    # Uncached group edit emits edit via hub.emit_edit & invalid/older edit is ignored
    await mod._handle(
        {
            "envelope": {
                "sourceUuid": UUID_BOB,
                "editMessage": {
                    "targetSentTimestamp": 1999,
                    "dataMessage": {"timestamp": 2500, "message": "Edited remote", "groupInfo": {"groupId": GROUP_B64}},
                },
            }
        }
    )
    hub.emit_edit.assert_called()
    await mod._handle(
        {
            "envelope": {
                "sourceUuid": UUID_BOB,
                "editMessage": {"targetSentTimestamp": 5000, "dataMessage": {"timestamp": 4000, "message": "bad"}},
            }
        }
    )
    grp_msg = mod._chats[gid]["messages"][0]
    mod._apply_edit(grp_msg, "too-old", 1500)

    # Sync readMessages + receiptMessage isRead
    chat_u_obj = mod._chat(chat_u, "user")
    chat_u_obj["unread"] = 2
    chat_u_obj["messages"].append({"id": "50", "chat_id": chat_u, "sort": 50, "out": False, "read": False, "author": UUID_BOB})
    chat_u_obj["messages"].append({"id": "51", "chat_id": chat_u, "sort": 51, "out": True, "read": False})
    await mod._handle(
        {
            "envelope": {
                "sourceUuid": UUID_ALICE,
                "syncMessage": {"readMessages": [{"senderUuid": UUID_BOB, "timestamp": 50}]},
            }
        }
    )
    assert mod._chats[chat_u]["unread"] == 0
    await mod._handle(
        {
            "envelope": {
                "sourceUuid": UUID_BOB,
                "receiptMessage": {"isRead": True, "timestamps": [51]},
            }
        }
    )
    assert mod._chats[chat_u]["messages"][-1]["read"] is True

    # _apply_reaction skipped paths (deleted, missing remove, unchanged)
    msg_ref = mod._chats[chat_u]["messages"][0]
    mod._apply_reaction(msg_ref, "act", "B", "👍", remove=True)
    mod._apply_reaction(msg_ref, "act", "B", "👍", remove=False)
    mod._apply_reaction(msg_ref, "act", "B", "👍", remove=False)
    msg_ref["deleted"] = True
    mod._apply_reaction(msg_ref, "act", "B", "🔥", remove=False)

    # _receive_admin_delete records _by_number & ignores bad ts & skips wrong DM author & _scrub_quote group fallbacks & _mark_deleted n: -> u:
    assert mod._receive_admin_delete(gid, {"targetAuthorUuid": UUID_BOB, "targetAuthorNumber": PHONE_BOB, "timestamp": -1}) is True
    mod._chats[gid]["messages"].append(
        {"id": "300-22222222", "chat_id": gid, "sort": 300, "out": False, "reply": {"id": "2000", "text": "Hi group"}}
    )
    mod._chats[gid]["messages"].append(
        {
            "id": "301-22222222",
            "chat_id": gid,
            "sort": 301,
            "out": False,
            "reply": {"id": "2000", "text": "Hi group"},
            "edit_quote": {"quote_author": UUID_BOB},
        }
    )
    mod._receive_admin_delete(gid, {"targetAuthorUuid": UUID_BOB, "timestamp": 2000})
    assert mod._chats[gid]["messages"][1]["reply"]["deleted"] is True
    mod._mark_deleted(f"n:{PHONE_BOB[1:]}", "999")


@pytest.mark.asyncio
async def test_signal_actions_media_files_qr_and_errors(tmp_path: Path) -> None:
    """Test disconnected errors, cursor, forward/edit/delete/react validation, send_media, _write_sent, mark_read, get_media, open_chat, QR."""
    mod, _ = _make_module()
    with pytest.raises(MessengerError, match="not connected"):
        mod._require_connected()

    mod.status = STATUS_CONNECTED
    chat_id = f"u:{UUID_BOB}"
    gid = group_chat_id(GROUP_B64)
    assert gid is not None
    now_ms = int(time.time() * 1000)

    # _write_sent cleanup > SENT_MEDIA_KEEP + _read_sent
    mod.hass.config.path = lambda *parts: str(tmp_path.joinpath(*parts))
    async def _exec(fn: Any, *args: Any) -> Any:
        return fn(*args)
    mod.hass.async_add_executor_job = _exec
    for i in range(SENT_MEDIA_KEEP + 2):
        mod._write_sent(1000 + i, b"d")
    assert len(list(mod._media_dir().iterdir())) == SENT_MEDIA_KEEP

    # Seed chat messages for actions, forward, edit, delete, react, mark_read, get_media
    mod._names[chat_id] = "Bob"
    ts_iso = "2026-12-01T00:00:00+00:00"
    mod._chat(chat_id, "user")["messages"] = [
        {"module": "signal", "id": "10", "chat_id": chat_id, "sort": 10, "cursor": 10, "ts": ts_iso, "out": False, "read": False, "author": UUID_BOB, "sender": "Bob", "text": "in1"},
        {"module": "signal", "id": "20", "chat_id": chat_id, "sort": 20, "cursor": 20, "ts": ts_iso, "out": True, "read": True, "sender": "", "text": "out1", "media": "photo", "att": {"name": "a.jpg", "size": 3, "type": "image/jpeg"}},
        {"module": "signal", "id": "30", "chat_id": chat_id, "sort": 30, "cursor": 30, "ts": ts_iso, "out": True, "read": True, "sender": "", "text": "extra", "extra_attachment_ids": ["e1"]},
        {"module": "signal", "id": "40", "chat_id": chat_id, "sort": 40, "cursor": 40, "ts": ts_iso, "out": False, "read": False, "author": "", "sender": "", "text": "no-author"},
        {"module": "signal", "id": "50", "chat_id": chat_id, "sort": 50, "cursor": 50, "ts": ts_iso, "out": False, "read": False, "author": UUID_BOB, "sender": "Bob", "text": "att-local", "att": {"id": f"local:{1000 + SENT_MEDIA_KEEP + 1}", "type": "image/png"}},
        {"module": "signal", "id": "60", "chat_id": chat_id, "sort": 60, "cursor": 60, "ts": ts_iso, "out": False, "read": False, "author": UUID_BOB, "sender": "Bob", "text": "att-badlocal", "att": {"id": "local:missing"}},
        {"module": "signal", "id": "70", "chat_id": chat_id, "sort": 70, "cursor": 70, "ts": ts_iso, "out": False, "read": False, "author": UUID_BOB, "sender": "Bob", "text": "att-gw", "att": {"id": "gw1", "type": "application/pdf"}},
    ]
    mod._chat(gid, "group")["messages"] = [
        {"module": "signal", "id": f"{now_ms}-22222222", "chat_id": gid, "sort": now_ms, "cursor": now_ms, "ts": ts_iso, "out": False, "read": False, "author": UUID_BOB, "sender": "Bob", "text": "hi"}
    ]

    # async_get_messages cursor
    with pytest.raises(MessengerError, match="Invalid cursor"):
        await mod.async_get_messages(chat_id, 10, "bad")
    assert len(await mod.async_get_messages(chat_id, 10, "35")) == 3

    # async_get_forward_source & _quote_fields errors & mentions + deleted cleanup in _async_send
    with pytest.raises(MessageForwardNotAllowed):
        await mod.async_get_forward_source(chat_id, "30")
    fwd = await mod.async_get_forward_source(chat_id, "20")
    assert fwd.media[0].file == {"name": "a.jpg", "size": 3}

    with pytest.raises(MessengerError, match="not found"):
        mod._quote_fields(chat_id, "999")
    with pytest.raises(MessengerError, match="Cannot answer"):
        mod._quote_fields(chat_id, "40")
    qf, _ = mod._quote_fields(chat_id, "20")
    assert qf["quote_author"] == PHONE_ALICE

    # async_send_text with mentions, non-int timestamp, and fallback return when msg exists
    mod._client.request = AsyncMock(return_value=[{"timestamp": "bad"}])
    sent = await mod.async_send_text(chat_id, "hi", mentions=[{"id": UUID_BOB, "offset": 0, "length": 2}])
    assert sent["text"] == "hi"

    # async_list_participants (missing, DM, group)
    assert await mod.async_list_participants("u:missing") == []
    assert (await mod.async_list_participants(chat_id))[0]["name"] == "Bob"
    assert (await mod.async_list_participants(gid))[0]["name"] == "Bob"

    # edit & delete & react validation errors
    with pytest.raises(MessageEditNotAllowed):
        await mod.async_edit_message(chat_id, "999", "x")
    with pytest.raises(MessageDeleteNotAllowed):
        await mod.async_delete_message(chat_id, "999")
    with pytest.raises(MessengerError):
        await mod.async_react(chat_id, "999", "👍", remove=False)
    with pytest.raises(MessengerError):
        await mod.async_react(chat_id, "40", "👍", remove=False)
    await mod.async_react(chat_id, "10", "👍", remove=True)  # no own reaction -> noop

    # async_send_media voice conversion
    with patch("custom_components.chatassistant.messenger.signal_cli.async_convert_voice", AsyncMock(return_value=None)):
        mod._client.request = AsyncMock(return_value=[{"timestamp": str(now_ms + 5)}])
        sent_aud = await mod.async_send_media(chat_id, OutgoingMedia(b"wav", "v.wav", "audio/wav", "voice"), "v")
        assert sent_aud["media"] == "audio"

    # async_mark_read handles MessengerError smoothly
    mod._client.request = AsyncMock(side_effect=MessengerError("receipt fail"))
    await mod.async_mark_read(chat_id)
    assert mod._chats[chat_id]["unread"] == 0

    # async_get_media: missing, bad local, missing local, valid local, gw too large, gw ok
    with pytest.raises(MessengerError, match="No attachment"):
        await mod.async_get_media(chat_id, "10")
    with pytest.raises(MessengerError, match="No attachment"):
        await mod.async_get_media(chat_id, "60")
    assert await mod.async_get_media(chat_id, "50") == (b"d", "image/png")
    mod._client.request = AsyncMock(return_value=(b"x" * (MESSENGER_MEDIA_MAX_BYTES + 1), "application/pdf"))
    with pytest.raises(MessengerError, match="File too large"):
        await mod.async_get_media(chat_id, "70")
    mod._client.request = AsyncMock(return_value=(b"PDF", "application/pdf"))
    assert await mod.async_get_media(chat_id, "70") == (b"PDF", "application/pdf")

    # async_open_chat & async_get_qr
    with pytest.raises(MessengerError, match="Ländervorwahl"):
        await mod.async_open_chat("0170123")
    mod._client.request = AsyncMock(side_effect=[[{"registered": False}], [{"registered": True}]])
    with pytest.raises(MessengerError, match="nutzt Signal nicht"):
        await mod.async_open_chat("0015550000002")
    mod._client.request = AsyncMock(return_value=[{"registered": True}])
    mod._by_number.pop("+15550000002", None)
    opened = await mod.async_open_chat("+1 555-000-0002")
    assert opened["id"] == "n:15550000002"
    mod._by_number["+15550000002"] = UUID_BOB
    opened = await mod.async_open_chat("+1 555-000-0002")
    assert opened["id"] == chat_id

    assert await mod.async_get_qr() is None
    mod.status = STATUS_PAIRING
    mod._client.request = AsyncMock(return_value=(b"QRBYTES", "image/png"))
    qr1 = await mod.async_get_qr()
    qr2 = await mod.async_get_qr()
    assert qr1 is not None and qr1.startswith("data:image/png;base64,") and qr1 == qr2

async def test_contacts_for_new_chat() -> None:
    """Linked contacts are offered for a new chat and open without a number (v2.75.9)."""
    mod, _hub = _make_module()
    mod.status = "connected"
    mod._client = MagicMock()
    mod._client.request = AsyncMock(side_effect=[
        [
            {"uuid": UUID_ALICE, "number": PHONE_ALICE, "name": "Ich"},
            {"uuid": UUID_BOB, "number": PHONE_BOB, "profile_name": "bob"},
            {"uuid": None, "number": "+15550000003", "name": "Anna"},
            {"uuid": "33333333-3333-3333-3333-333333333333", "name": "Weg", "blocked": True},
        ],
        [],
    ])
    await mod._refresh_directory()
    contacts = await mod.async_list_contacts()
    assert [c["name"] for c in contacts] == ["Anna", "bob"]
    assert contacts[1] == {"id": f"u:{UUID_BOB}", "name": "bob", "detail": PHONE_BOB}
    chat = await mod.async_open_chat(f"u:{UUID_BOB}")
    assert chat["id"] == f"u:{UUID_BOB}" and chat["name"] == "bob"
    with pytest.raises(MessengerError):
        await mod.async_open_chat("u:unbekannt")


async def test_contact_avatar() -> None:
    """Profile pictures of Signal contacts reach the chat list (v2.75.12)."""
    mod, _hub = _make_module()
    mod.status = "connected"
    mod._client = MagicMock()
    mod._client.request = AsyncMock(side_effect=[
        [
            {"uuid": UUID_BOB, "number": PHONE_BOB, "profile_name": "bob",
             "profile": {"has_avatar": True, "last_updated_timestamp": 5}},
            {"uuid": None, "number": "+15550000003", "name": "Anna"},
        ],
        [],
        (b"\xff\xd8jpeg", "image/jpeg"),
    ])
    await mod._refresh_directory()
    avatar = mod._chat_dict(f"u:{UUID_BOB}")["avatar_id"]
    assert avatar.startswith("avatar-") and len(avatar) == 31
    assert mod._chat_dict("n:15550000003")["avatar_id"] == ""
    data, mime = await mod.async_get_media(f"u:{UUID_BOB}", avatar)
    assert data == b"\xff\xd8jpeg" and mime == "image/jpeg"
    assert mod._client.request.await_args.args[1].endswith(f"/{UUID_BOB}/avatar")
    with pytest.raises(MessengerError):
        await mod.async_get_media(f"u:{UUID_BOB}", "avatar-" + "0" * 24)


async def test_signal_large_voice_upload(hass: HomeAssistant, hass_client: Any) -> None:
    """Pass three minutes of synthetic audio through HA and the Signal client."""
    assert await async_setup_component(hass, "http", {})
    hub = MessengerHub(hass)
    _attach_runtime_data(hass, messenger_hub=hub)
    hass.http.register_view(ChatAssistantMessengerUploadView(hass))
    mod = SignalModule(hass, hub, "https://signal.invalid", PHONE_ALICE)
    mod.account = PHONE_ALICE
    mod.status = STATUS_CONNECTED
    hub.modules["signal"] = mod
    audio = BytesIO()
    with wave.open(audio, "wb") as wav:
        wav.setparams((1, 2, 8000, 0, "NONE", ""))
        wav.writeframes(bytes(180 * 8000 * 2))
    form = aiohttp.FormData()
    form.add_field(
        "file", audio.getvalue(), filename="voice.wav", content_type="audio/wav"
    )
    form.add_field("voice", "1")
    client = await hass_client()
    # Exercise the largest payload (original audio when ffmpeg is unavailable).
    with (
        patch.object(signal_cli, "async_convert_voice", return_value=None) as convert,
        patch.object(signal_cli, "async_get_clientsession") as session,
        patch.object(mod, "_write_sent"),
        patch.object(mod, "_save"),
    ):
        gateway = session.return_value.request
        reply = gateway.return_value.__aenter__.return_value
        reply.status = 201
        reply.text = AsyncMock(return_value='{"timestamp": 1800000000000}')
        response = await client.post(
            f"/api/chatassistant/messenger/upload/signal/u:{UUID_BOB}", data=form
        )
    assert response.status == 200
    convert.assert_awaited_once()
    assert convert.await_args.args[2] == "aac"
    assert gateway.call_args.args == ("POST", "https://signal.invalid/v2/send")
    assert gateway.call_args.kwargs["timeout"].total == 120
    (attachment,) = gateway.call_args.kwargs["json"]["base64_attachments"]
    header, encoded = attachment.split(",", 1)
    assert header == "data:audio/wav;filename=voice.wav;base64"
    assert base64.b64decode(encoded, validate=True) == audio.getvalue()
