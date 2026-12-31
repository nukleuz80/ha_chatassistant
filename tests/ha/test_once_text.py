"""One-time texts: sent normally, deleted for everyone later, never archived."""

from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import patch

import pytest
from test_live_scheduled import SendingModule, Ws, _prepare, _tick

from custom_components.chatassistant import once_text
from custom_components.chatassistant.messenger.base import (
    STATUS_ERROR,
    MessengerError,
    MessengerSendUnconfirmedError,
)
from custom_components.chatassistant.messenger.matrix import MatrixModule
from custom_components.chatassistant.messenger.whatsapp_waha import WahaWhatsAppModule
from custom_components.chatassistant.once_text import (
    GIVE_UP,
    IN_FLIGHT,
    MAX_TRIES,
    RETRY_DELAY,
    OnceTexts,
)
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from homeassistant.util.file import WriteError

SEND = "chatassistant/messenger/send_once_text"
STORE = "chatassistant.once_texts"


class Module(SendingModule):
    """Can delete for everyone; the hub learns of it like from a gateway."""

    capabilities = frozenset({"delete_for_all"})

    def __init__(self) -> None:
        super().__init__()
        self.removed: list[tuple[str, str]] = []
        self.refuse = 0

    async def async_delete_message(self, chat_id: str, message_id: str) -> None:
        if self.refuse:
            self.refuse -= 1
            raise ConnectionResetError
        self.removed.append((chat_id, message_id))


async def _start(
    hass: HomeAssistant, hass_ws_client: Any, key: str = "fake"
) -> tuple[Module, Ws, Any, OnceTexts]:
    _, ws = await _prepare(hass, hass_ws_client)
    hub = hass.data["chatassistant"]["messenger_hub"]
    module = Module()
    module.key = key
    hub.modules[key] = module
    assert hub.once_texts is not None
    return module, ws, hub, hub.once_texts


def _event(mid: Any = 901, text: str = "geheim", **extra: Any) -> dict[str, Any]:
    return {
        "module": "fake",
        "chat_id": "c1",
        "id": mid,
        "text": text,
        "out": True,
        **extra,
    }


async def test_sent_then_deleted_and_never_stored(
    hass: HomeAssistant, hass_ws_client: Any, hass_storage: dict[str, Any], freezer: Any
) -> None:
    """Only deletion metadata survives until the deadline."""
    module, ws, hub, once = await _start(hass, hass_ws_client)
    hub.archive.configure(True)
    result = await ws.cmd(SEND, module="fake", chat_id="c1", text=" geheim ", minutes=5)
    assert result["success"] and result["result"]["message"]["id"] == 901
    assert module.sent == [("c1", "geheim")]
    assert "geheim" not in str(result)
    masked = hub.visible_message(_event(links=[{"url": "geheim"}], delete_allowed=True))
    assert masked["text"] == "One-time text" and masked["delete_allowed"]
    assert "geheim" not in str(masked)
    quoted = _event(902, "ok", reply={"id": 901, "text": "geheim"})
    assert hub.visible_message(quoted)["reply"]["text"] == ""
    chat = {"module": "fake", "id": "c1", "last_text": "geheim", "last_message_id": 901}
    with patch.object(module, "async_list_chats", return_value=[chat]):
        chats = await ws.cmd("chatassistant/messenger/chats", module="fake")
    assert chats["success"] and "geheim" not in str(chats)
    assert "geheim" not in str(hass_storage[STORE])
    assert hass_storage[STORE]["data"]["items"][0]["message_id"] == "901"
    await hass.async_block_till_done(wait_background_tasks=True)

    # Neither the event nor a history page brings it into the archive
    assert await hub.archive.async_record_many([_event(), _event(5, "normal")]) == 1
    rows = await hub.archive.async_get_messages("fake", "c1", 10, None)
    assert [row["text"] for row in rows] == ["normal"]

    await _tick(hass, freezer, 240)
    assert module.removed == []
    await _tick(hass, freezer, 61)
    assert module.removed == [("c1", "901")]
    assert hub.is_deleted("fake", "c1", 901)
    assert once._items == []
    await _tick(hass, freezer, 600)
    assert len(module.removed) == 1


@pytest.mark.parametrize(
    "data",
    [
        {"text": " "},
        {"text": "x" * 501},
        {"minutes": 0},
        {"minutes": 61},
        {"minutes": 2},
        {"minutes": True},
        {"minutes": 1.0},
    ],
)
async def test_invalid_input(
    hass: HomeAssistant, hass_ws_client: Any, data: dict[str, Any]
) -> None:
    """Limits apply before anything is sent."""
    module, ws, _, _ = await _start(hass, hass_ws_client)
    values = {"module": "fake", "chat_id": "c1", "text": "geheim", "minutes": 5, **data}
    assert not (await ws.cmd(SEND, **values))["success"]
    assert module.sent == []


async def test_never_sent_when_it_could_not_be_deleted(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """Without deletion for everyone the text would stay."""
    module, ws, hub, _ = await _start(hass, hass_ws_client)
    values = {"module": "fake", "text": "geheim", "minutes": 5}
    assert not (await ws.cmd(SEND, chat_id="import_1", **values))["success"]
    module.status = STATUS_ERROR
    assert not (await ws.cmd(SEND, chat_id="c1", **values))["success"]
    module.status = "connected"
    module.capabilities = frozenset()
    assert not (await ws.cmd(SEND, chat_id="c1", **values))["success"]
    module.capabilities = frozenset({"delete_for_all"})
    hub.once_texts = None
    assert not (await ws.cmd(SEND, chat_id="c1", **values))["success"]
    assert module.sent == []


@pytest.mark.parametrize(
    ("key", "expected"),
    [
        ("whatsapp", "```a*b*_c_```"),
        ("telegram", "```a*b*_c_```"),
        ("discord", "```\na*b*_c_\n```"),
        ("matrix", "a*b*_c_"),
    ],
)
async def test_formatting_characters_survive(
    hass: HomeAssistant, hass_ws_client: Any, key: str, expected: str
) -> None:
    """A password must arrive with all of its characters."""
    module, ws, _, _ = await _start(hass, hass_ws_client, key)
    chat_id = "-123" if key == "telegram" else "c1"
    values = {"module": key, "chat_id": chat_id, "minutes": 5}
    assert (await ws.cmd(SEND, text="a*b*_c_", **values))["success"]
    assert module.sent == [(chat_id, expected)]
    assert (await ws.cmd(SEND, text="a`b", **values))["success"] is (key == "matrix")


async def test_event_faster_than_the_answer(
    hass: HomeAssistant, hass_ws_client: Any, freezer: Any
) -> None:
    """The gateway reports the text while the send call is still running."""
    module, _, _, once = await _start(hass, hass_ws_client)
    original = module.async_send_text

    async def send(*args: Any) -> dict[str, Any]:
        sent = await original(*args)
        assert not once.is_once_text(_event(text="anderer Text"))
        assert not once.is_once_text(_event(out=False))
        assert once.is_once_text(_event(), live=True)
        return sent

    with patch.object(module, "async_send_text", side_effect=send):
        await once.async_send("fake", "c1", "geheim", 1)
    assert len(once._items) == 1
    # The same text sent normally afterwards stays
    assert not once.is_once_text(_event(902))
    await _tick(hass, freezer, 61)
    assert module.removed == [("c1", "901")]


async def test_answer_without_id(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """The ID comes with the event, or the user is told to check the chat."""
    module, ws, hub, once = await _start(hass, hass_ws_client)

    async def send(*_args: Any) -> dict[str, Any]:
        hass.loop.call_later(0.01, hub.emit, {"type": "message", "message": _event()})
        return {"text": "geheim"}

    values = {"module": "fake", "chat_id": "c1", "text": "geheim", "minutes": 5}
    with patch.object(module, "async_send_text", side_effect=send):
        assert (await ws.cmd(SEND, **values))["success"]
    assert [i["message_id"] for i in once._items] == ["901"]
    with (
        patch.object(module, "async_send_text", return_value={"text": "geheim"}),
        patch.object(once_text, "ID_TIMEOUT", 0.01),
    ):
        result = await ws.cmd(SEND, **values)
    assert "check the chat" in result["error"]["message"]


async def test_unclear_send_is_deleted_when_it_shows_up(
    hass: HomeAssistant, hass_ws_client: Any, freezer: Any
) -> None:
    """After an error the text may have arrived all the same."""
    module, _, hub, once = await _start(hass, hass_ws_client)
    with (
        patch.object(
            module, "async_send_text", side_effect=MessengerSendUnconfirmedError("x")
        ),
        pytest.raises(MessengerSendUnconfirmedError),
    ):
        await once.async_send("fake", "c1", "geheim", 1)
    assert once._items == []
    # History must not match an older, identical message to a new send.
    assert not hub.archive.enabled
    assert "geheim" not in str(vars(once._in_flight[0]))
    assert await hub.archive.async_record_many([_event(76)]) == 0
    assert not once._items
    event = {"type": "message", "message": _event(77), "chat": {"last_text": "geheim"}}
    with patch(
        "custom_components.chatassistant.messenger.async_dispatcher_send"
    ) as send:
        hub.emit(event)
    assert "geheim" not in str(send.call_args.args[2])
    assert once.tracked("fake", "c1", 77)
    await _tick(hass, freezer, 61)
    assert module.removed == [("c1", "77")]


async def test_restart_continues(
    hass: HomeAssistant, hass_ws_client: Any, hass_storage: dict[str, Any], freezer: Any
) -> None:
    """A deletion that became due while Home Assistant was down is made up for."""
    module, _, hub, once = await _start(hass, hass_ws_client)
    await once.async_send("fake", "c1", "geheim", 5)
    once.async_stop()
    await _tick(hass, freezer, 600)
    assert module.removed == []
    again = OnceTexts(hass, hub)
    await again.async_start()
    assert again.is_once_text(_event())
    await _tick(hass, freezer, 1)
    assert module.removed == [("c1", "901")]


async def test_retry_until_connected(
    hass: HomeAssistant, hass_ws_client: Any, freezer: Any
) -> None:
    """Failed attempts are repeated, a missing connection does not count."""
    module, _, hub, once = await _start(hass, hass_ws_client)
    await once.async_send("fake", "c1", "geheim", 1)
    module.status = STATUS_ERROR
    await _tick(hass, freezer, 61)
    assert once._items[0]["tries"] == 0
    module.status = "connected"
    module.refuse = 1
    await _tick(hass, freezer, RETRY_DELAY + 1)
    assert once._items[0]["tries"] == 1
    await _tick(hass, freezer, RETRY_DELAY + 1)
    assert module.removed == [("c1", "901")] and once._items == []

    # Deleted by hand in the meantime: nothing left to do
    await once.async_send("fake", "c1", "zwei", 1)
    hub.emit_deleted("fake", "c1", "902")
    await _tick(hass, freezer, 61)
    assert len(module.removed) == 1 and once._items == []


@pytest.mark.parametrize("connected", [True, False])
async def test_gives_up_with_a_notification(
    hass: HomeAssistant, hass_ws_client: Any, freezer: Any, connected: bool
) -> None:
    """The user learns that the text is still there; the archive stays clean."""
    module, _, hub, once = await _start(hass, hass_ws_client)
    await once.async_send("fake", "c1", "geheim", 1)
    if connected:
        module.refuse = 99
        await _tick(hass, freezer, 61)
        for _ in range(MAX_TRIES):
            await _tick(hass, freezer, RETRY_DELAY + 1)
        assert module.refuse == 99 - MAX_TRIES
    else:
        hub.modules.pop("fake")
        await _tick(hass, freezer, GIVE_UP + 61)
    notes = [str(n["message"]) for n in hass.data["persistent_notification"].values()]
    assert any("could not be deleted" in n and "geheim" not in n for n in notes)
    assert once.is_once_text(_event())
    freezer.tick(31 * 86400)
    await once._async_run_due()
    assert once._unsub is None
    await once._store.async_flush()
    once.async_stop()
    again = OnceTexts(hass, hub)
    await again.async_start()
    hub.archive.configure(True)
    assert again.is_once_text(_event())
    assert await hub.archive.async_record_many([_event()]) == 0


async def test_stop_during_a_deletion(
    hass: HomeAssistant, hass_ws_client: Any, freezer: Any
) -> None:
    """Unloading cancels the attempt, the next start repeats it."""
    module, _, _, once = await _start(hass, hass_ws_client)
    await once.async_send("fake", "c1", "geheim", 1)

    async def hang(*_args: Any) -> None:
        await asyncio.Event().wait()

    with patch.object(module, "async_delete_message", side_effect=hang):
        freezer.tick(61)
        once._fire(dt_util.utcnow())
        once.async_stop()
        await asyncio.sleep(0)
    assert len(once._items) == 1
    await once.async_start()
    await _tick(hass, freezer, 1)
    assert module.removed == [("c1", "901")]


async def test_admin_only(
    hass: HomeAssistant, hass_ws_client: Any, hass_read_only_access_token: str
) -> None:
    """The normal messenger permissions do not authorize one-time text."""
    module, _, _, _ = await _start(hass, hass_ws_client)
    ws = Ws(lambda: hass_ws_client(access_token=hass_read_only_access_token))
    result = await ws.cmd(SEND, module="fake", chat_id="c1", text="demo", minutes=5)
    assert not result["success"]
    assert module.sent == []


@pytest.mark.parametrize(
    ("key", "chat_id"),
    [
        ("signal", "c1"),
        ("telegram", "123"),
        ("telegram", " 123"),
        ("telegram", "+123"),
        ("telegram", "-001"),
    ],
)
async def test_no_downgrade(
    hass: HomeAssistant, hass_ws_client: Any, key: str, chat_id: str
) -> None:
    """Never replace a view-once picture with an ordinary text."""
    module, ws, _, _ = await _start(hass, hass_ws_client, key)
    result = await ws.cmd(SEND, module=key, chat_id=chat_id, text="demo", minutes=1)
    assert not result["success"]
    assert not module.sent


async def test_gateway_error_privacy(
    hass: HomeAssistant, hass_ws_client: Any, caplog: pytest.LogCaptureFixture
) -> None:
    """No gateway response body in logs or in the error displayed by the card."""
    module, ws, _, once = await _start(hass, hass_ws_client)
    for error in (MessengerError, ConnectionRefusedError):
        with patch.object(module, "async_send_text", side_effect=error("private body")):
            result = await ws.cmd(
                SEND, module="fake", chat_id="c1", text="demo", minutes=1
            )
        assert not result["success"]
        assert "private body" not in str(result) + caplog.text
        assert not once._in_flight


@pytest.mark.parametrize("error", [TimeoutError, ConnectionResetError, ValueError])
async def test_late_confirmation_expires(
    hass: HomeAssistant, hass_ws_client: Any, freezer: Any, error: type[Exception]
) -> None:
    """An unconfirmed send expires even if the gateway stays silent."""
    module, ws, hub, once = await _start(hass, hass_ws_client)
    with patch.object(module, "async_send_text", side_effect=error):
        result = await ws.cmd(
            SEND, module="fake", chat_id="c1", text="geheim", minutes=1
        )
    assert "check the chat" in result["error"]["message"]
    await _tick(hass, freezer, IN_FLIGHT + 1)
    assert not once._in_flight
    hub.emit({"type": "message", "message": _event()})
    assert not once._items


async def test_account_changed(
    hass: HomeAssistant, hass_ws_client: Any, freezer: Any
) -> None:
    """The same message ID can identify a different message on another account."""
    module, _, _, once = await _start(hass, hass_ws_client)
    module.account_ids = ("first",)
    await once.async_send("fake", "c1", "demo", 1)
    module.account_ids = ("second",)
    await _tick(hass, freezer, 61)
    assert not module.removed
    module.account_ids = ("first",)
    await _tick(hass, freezer, RETRY_DELAY + 1)
    assert module.removed == [("c1", "901")]


async def test_whatsapp_alias(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """WAHA can report the same send with another chat alias and ID suffix."""
    _, _, hub, once = await _start(hass, hass_ws_client)
    module = WahaWhatsAppModule(hass, hub, "http://localhost", "", "test")
    module.status = "connected"
    hub.modules["whatsapp"] = module
    module._phones["1@lid"] = "2@c.us"
    with patch.object(
        module._client,
        "request",
        return_value={"id": "true_1@lid_3", "timestamp": 12345, "body": "demo"},
    ):
        await once.async_send("whatsapp", "1@lid", "demo", 5)
    assert once.tracked("whatsapp", "2@c.us", "true_1@lid_3_suffix")
    assert not once.tracked("whatsapp", "4@c.us", "true_1@lid_3")
    assert not once.tracked("whatsapp", "2@c.us", "false_2@c.us_3")
    assert not once.tracked("whatsapp", "2@c.us", "true_4@c.us_3")
    assert once.tracked("whatsapp", "2@c.us", "3")
    history = _event("true_2@c.us_3", "demo", module="whatsapp", chat_id="2@c.us")
    hub.archive.configure(True)
    assert await hub.archive.async_record_many([history]) == 0
    assert hub.visible_message(history)["once_text"]


async def test_receipt_overrides_identical_outgoing_event(
    hass: HomeAssistant, hass_ws_client: Any, freezer: Any
) -> None:
    """An unrelated echo must never replace a gateway receipt."""
    module, _, hub, once = await _start(hass, hass_ws_client)

    async def send(*_args: object) -> dict[str, int]:
        assert hub.visible_message(_event(900), live=True)["once_text"]
        assert hub.visible_message(_event(901))["once_text"]
        assert not once._items
        return {"id": 901}

    with patch.object(module, "async_send_text", side_effect=send):
        await once.async_send("fake", "c1", "geheim", 1)
    assert not once.is_once_text(_event(900))
    assert once.is_once_text(_event(901))
    await _tick(hass, freezer, 61)
    assert module.removed == [("c1", "901")]


@pytest.mark.parametrize("timeout", [True, False])
async def test_early_echo_without_receipt(
    hass: HomeAssistant, hass_ws_client: Any, timeout: bool
) -> None:
    """An early echo remains usable if there is no authoritative receipt."""
    module, ws, hub, once = await _start(hass, hass_ws_client)

    async def send(*_args: object) -> dict[str, str]:
        hub.emit({"type": "message", "message": _event()})
        if timeout:
            raise TimeoutError
        return {}

    with patch.object(module, "async_send_text", side_effect=send):
        result = await ws.cmd(
            SEND, module="fake", chat_id="c1", text="geheim", minutes=5
        )
    assert result["success"] is not timeout
    assert once.tracked("fake", "c1", 901)


async def test_unconfirmed_preview_and_foreign_receipt(
    hass: HomeAssistant, hass_ws_client: Any, freezer: Any
) -> None:
    """Chat previews hide uncertain sends without confirming their IDs."""
    module, ws, hub, once = await _start(hass, hass_ws_client)
    module.account_ids = ("first",)
    with patch.object(module, "async_send_text", side_effect=TimeoutError):
        await ws.cmd(SEND, module="fake", chat_id="c1", text="geheim", minutes=1)
    chat = {"module": "fake", "id": "c1", "last_message_id": 77, "last_text": "geheim"}
    with patch.object(module, "async_list_chats", return_value=[chat]):
        chats = await ws.cmd("chatassistant/messenger/chats", module="fake")
    assert chats["success"] and "geheim" not in str(chats)
    assert hub.visible_message(_event(77))["once_text"]
    assert once.protected("fake", "c1", 77)
    assert not once.tracked("fake", "c1", 77)
    module.account_ids = ("second",)
    hub.emit({"type": "message", "message": _event(88)})
    module.account_ids = ("first",)
    await _tick(hass, freezer, 61)
    assert not once._items and not module.removed
    hub.emit({"type": "message", "message": _event(77)})
    await _tick(hass, freezer, 1)
    assert module.removed == [("c1", "77")]


async def test_waha_learns_lid(
    hass: HomeAssistant, hass_ws_client: Any, freezer: Any
) -> None:
    """A missing WAHA identity may be filled in without changing accounts."""
    module, _, _, once = await _start(hass, hass_ws_client, "whatsapp")
    module.account_ids = ("phone", "")
    await once.async_send("whatsapp", "c1", "demo", 1)
    module.account_ids = ("other", "lid")
    await _tick(hass, freezer, 61)
    assert not module.removed
    module.account_ids = ("phone", "lid")
    await _tick(hass, freezer, RETRY_DELAY + 1)
    assert module.removed == [("c1", "901")]


async def test_failed_storage_write(
    hass: HomeAssistant, hass_ws_client: Any, freezer: Any
) -> None:
    """HA logs WriteError without raising it. Never promise a durable timer."""
    module, ws, _, once = await _start(hass, hass_ws_client)
    await once.async_send("fake", "c1", "first", 5)
    with patch.object(once._store, "_async_write_data", side_effect=WriteError("full")):
        result = await ws.cmd(
            SEND, module="fake", chat_id="c1", text="geheim", minutes=1
        )
    assert not result["success"] and "check the chat" in result["error"]["message"]
    assert "geheim" not in str(result)
    await _tick(hass, freezer, 61)
    assert module.removed == [("c1", "902")]


async def test_matrix_room_permissions_and_group_preview(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """Use Matrix's actual power levels and /sync group event handling."""
    _, ws, hub, _ = await _start(hass, hass_ws_client)
    matrix = MatrixModule(hass, hub, {"user_id": "@demo:example.org"})
    hub.modules["matrix"] = matrix
    matrix.status = "connected"
    room = matrix._room("!room")
    room.encrypted = False
    room.power_levels = {"events": {"m.room.redaction": 50}}
    values = {"module": "matrix", "chat_id": "!room", "text": "geheim", "minutes": 5}
    with patch.object(
        matrix._client, "request", return_value={"event_id": "$msg"}
    ) as request:
        assert not (await ws.cmd(SEND, **values))["success"]
        request.assert_not_called()
        room.power_levels["users"] = {matrix.user_id: 50}
        assert (await ws.cmd(SEND, **values))["success"]
    events = [
        {
            "type": "m.room.message",
            "sender": matrix.user_id,
            "event_id": "$msg",
            "content": {"msgtype": "m.text", "body": "geheim"},
        },
        {
            "type": "m.room.name",
            "state_key": "",
            "event_id": "$name",
            "sender": matrix.user_id,
            "content": {"name": "Room"},
        },
    ]
    with patch(
        "custom_components.chatassistant.messenger.async_dispatcher_send"
    ) as send:
        matrix._apply_joined("!room", {"timeline": {"events": events}}, True, set())
    assert any(
        call.args[2].get("type") == "group_changed" for call in send.call_args_list
    )
    assert "geheim" not in str(send.call_args_list)


async def test_protected_edits(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """Edits cannot replace a placeholder on the bus or in the archive."""
    _, _, hub, once = await _start(hass, hass_ws_client)
    await once.async_send("fake", "c1", "demo", 5)
    hub.archive.configure(True)
    with (
        patch(
            "custom_components.chatassistant.messenger.async_dispatcher_send"
        ) as send,
        patch.object(hub.archive, "async_edit") as edit,
    ):
        hub.emit_edit("fake", "c1", 901, "secret edit", None)
        send.assert_not_called()
        edit.assert_not_called()


async def test_stop_during_send(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """Stop the outstanding gateway call before unloading the hub."""
    module, _, _, once = await _start(hass, hass_ws_client)
    entry = hass.config_entries.async_entries("chatassistant")[0]
    started = asyncio.Event()
    cancelled = asyncio.Event()

    async def slow_send(*_args: object) -> dict[str, int]:
        started.set()
        try:
            await asyncio.Event().wait()
        finally:
            cancelled.set()
        return {"id": 901}

    with patch.object(module, "async_send_text", side_effect=slow_send):
        task = asyncio.create_task(once.async_send("fake", "c1", "demo", 5))
        await started.wait()
        assert await hass.config_entries.async_unload(entry.entry_id)
        with pytest.raises(MessengerSendUnconfirmedError):
            await task
    assert cancelled.is_set() and not once._sends
    assert once._unsub is None


@pytest.mark.parametrize("native", [True, False])
async def test_no_forward_from_old_cards(
    hass: HomeAssistant, hass_ws_client: Any, native: bool
) -> None:
    """Both the single and batch commands must refuse a protected source."""
    key, chat_id = ("telegram", "-123") if native else ("matrix", "c1")
    module, ws, hub, once = await _start(hass, hass_ws_client, key)
    if native:
        module.capabilities |= {"forward"}
    assert hub.describe(module)["send_once_text"]
    await once.async_send(key, chat_id, "geheim", 1)
    fields = {
        "module": key,
        "chat_id": chat_id,
        "target_module": key,
        "target_chat_id": "other",
    }
    with (
        patch.object(module, "async_forward_message") as forward,
        patch.object(module, "async_get_forward_source") as fetch,
    ):
        result = await ws.cmd(
            "chatassistant/messenger/forward",
            **fields,
            message_id="0901" if native else "901",
            mode="native" if native else "copy",
        )
        assert not result["success"]
        many = await ws.cmd(
            "chatassistant/messenger/forward_many", **fields, message_ids=["901"]
        )
        assert many["result"]["results"] == [
            {"id": "901", "ok": False, "error": "not_allowed"}
        ]
        forward.assert_not_called()
        fetch.assert_not_called()
