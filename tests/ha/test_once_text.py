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
from custom_components.chatassistant.messenger.whatsapp_waha import WahaWhatsAppModule
from custom_components.chatassistant.once_text import (
    GIVE_UP,
    IN_FLIGHT,
    KEEP_FAILED,
    MAX_TRIES,
    RETRY_DELAY,
    OnceTexts,
)
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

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
    values = {"module": key, "chat_id": "c1", "minutes": 5}
    assert (await ws.cmd(SEND, text="a*b*_c_", **values))["success"]
    assert module.sent == [("c1", expected)]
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
    with patch("custom_components.chatassistant.messenger.async_dispatcher_send") as send:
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
    freezer.tick(KEEP_FAILED)
    await once._async_run_due()
    assert once._items == []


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


@pytest.mark.parametrize(("key", "chat_id"), [("signal", "c1"), ("telegram", "123")])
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
    with patch.object(module, "async_send_text", return_value={"id": "true_1@lid_3"}):
        await once.async_send("whatsapp", "1@lid", "demo", 5)
    assert once.tracked("whatsapp", "2@c.us", "true_1@lid_3_suffix")
    assert not once.tracked("whatsapp", "4@c.us", "true_1@lid_3")
