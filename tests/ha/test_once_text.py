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
    MessengerSendUnconfirmedError,
)
from custom_components.chatassistant.once_text import (
    GIVE_UP,
    KEEP_FAILED,
    MAX_TRIES,
    RETRY_DELAY,
    OnceTexts,
)
from homeassistant.core import HomeAssistant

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
    return {"module": "fake", "chat_id": "c1", "id": mid, "text": text, "out": True, **extra}


async def test_sent_then_deleted_and_never_stored(
    hass: HomeAssistant, hass_ws_client: Any, hass_storage: dict[str, Any], freezer: Any
) -> None:
    """The text goes out once, only its ID is stored, later it is deleted."""
    module, ws, hub, once = await _start(hass, hass_ws_client)
    hub.archive.configure(True)
    result = await ws.cmd(SEND, module="fake", chat_id="c1", text=" geheim ", minutes=5)
    assert result["success"] and result["result"]["message"]["id"] == 901
    assert module.sent == [("c1", "geheim")]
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
    [{"text": " "}, {"text": "x" * 501}, {"minutes": 0}, {"minutes": 61}],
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
        assert once.is_once_text(_event())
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
    module, ws, _, once = await _start(hass, hass_ws_client)

    async def send(*_args: Any) -> dict[str, Any]:
        hass.loop.call_later(0.01, once.is_once_text, _event())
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
    module, _, _, once = await _start(hass, hass_ws_client)
    with (
        patch.object(
            module, "async_send_text", side_effect=MessengerSendUnconfirmedError("x")
        ),
        pytest.raises(MessengerSendUnconfirmedError),
    ):
        await once.async_send("fake", "c1", "geheim", 1)
    assert once._items == []
    assert once.is_once_text(_event(77))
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
        once._fire(None)  # type: ignore[arg-type]
        once.async_stop()
        await asyncio.sleep(0)
    assert len(once._items) == 1
    await once.async_start()
    await _tick(hass, freezer, 1)
    assert module.removed == [("c1", "901")]
