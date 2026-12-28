"""Review findings on scheduled messages: durable marker, unconfirmed sends, privacy."""

from __future__ import annotations

from typing import Any, Self
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import pytest
from test_live_scheduled import RETRY_DELAY, _prepare, _tick
from test_messenger_discord import _make_module as _discord_module
from test_messenger_matrix import _FakeMatrixResp, _make_module as _matrix_module
from test_messenger_whatsapp import _FakeWahaResp, _make_module as _waha_module

from custom_components.chatassistant.messenger import whatsapp_waha
from custom_components.chatassistant.messenger.base import (
    STATUS_CONNECTED,
    MessengerError,
    MessengerSendUnconfirmedError,
)
from custom_components.chatassistant.messenger.matrix import MatrixApiError
from custom_components.chatassistant.messenger.signal_cli import sent_timestamp
from custom_components.chatassistant.messenger.whatsapp_waha import WahaClient
from custom_components.chatassistant.runtime_data import require_runtime_data
from custom_components.chatassistant.scheduled import UNCLEAR, ScheduledMessages
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

STORE = "chatassistant.scheduled"
LOST = aiohttp.ClientPayloadError("cut")


class _CutResp(_FakeWahaResp):
    """HTTP 200 whose body breaks off while it is read."""

    def __init__(self, err: Exception) -> None:
        super().__init__(200)
        self._err = err

    async def __aenter__(self) -> Self:
        return self

    async def json(self) -> Any:
        raise self._err


def _session(*responses: Any) -> MagicMock:
    session = MagicMock()
    session.request = MagicMock(side_effect=list(responses))
    return session


def _notes(hass: HomeAssistant) -> list[str]:
    notes = hass.data.get("persistent_notification") or {}
    return [str(n.get("message")) for n in notes.values()]


# ------------------------------------------------- finding 1: durable marker
async def test_marker_is_on_disk_before_the_send(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    hass_ws_client: Any,
    freezer: Any,
) -> None:
    """A crash right after a quick send must not lead to a second copy."""
    module, _ = await _prepare(hass, hass_ws_client)
    scheduled = require_runtime_data(hass).scheduled
    scheduled.add("fake", "c1", "chat", "Einmal", dt_util.utcnow(), None)
    await scheduled._store.async_flush()
    on_disk: list[Any] = []
    send = module.async_send_text

    async def look(chat_id: str, text: str, reply_to: Any = None) -> dict[str, Any]:
        on_disk.append(hass_storage[STORE]["data"]["items"][0].get("attempt"))
        return await send(chat_id, text, reply_to)

    with patch.object(module, "async_send_text", side_effect=look):
        await _tick(hass, freezer, 0.6)
    assert on_disk and on_disk[0] is not None
    assert module.sent == [("c1", "Einmal")]

    # Home Assistant dies before the delayed save: a fresh start from disk
    fresh = ScheduledMessages(hass, scheduled._hub)
    await fresh.async_start()
    await _tick(hass, freezer, RETRY_DELAY + 1)
    fresh.async_stop()
    assert module.sent == [("c1", "Einmal")]
    assert fresh.items()[0]["error"] == UNCLEAR


# ------------------------------------- finding 2: answer lost after sending
async def test_whatsapp_lost_answer_is_unconfirmed() -> None:
    """HTTP 200, then the body breaks off: the message may be in the chat."""
    mod, _ = _waha_module()
    mod.status = STATUS_CONNECTED
    with (
        patch.object(
            whatsapp_waha, "async_get_clientsession", return_value=_session(_CutResp(LOST))
        ),
        pytest.raises(MessengerSendUnconfirmedError),
    ):
        await mod.async_send_text("15550000001@c.us", "Hallo")


@pytest.mark.parametrize("err", [LOST, TimeoutError(), ValueError("bad json")])
async def test_whatsapp_client_send_switch(err: Exception) -> None:
    """Only a send turns a broken answer into an unconfirmed one."""
    client = WahaClient(MagicMock(), "http://127.0.0.1:3000", "key")
    with patch.object(
        whatsapp_waha, "async_get_clientsession",
        return_value=_session(_CutResp(err), _CutResp(err)),
    ):
        with pytest.raises(MessengerSendUnconfirmedError):
            await client.request("POST", "/api/sendText", send=True)
        with pytest.raises(MessengerError if isinstance(err, aiohttp.ClientError) else type(err)) as info:
            await client.request("GET", "/api/chats")
    assert not isinstance(info.value, MessengerSendUnconfirmedError)


@pytest.mark.parametrize(("status", "unclear"), [(502, True), (504, True), (500, False)])
async def test_whatsapp_proxy_error(status: int, unclear: bool) -> None:
    """A proxy that lost the answer proves nothing; WAHA's own error does."""
    client = WahaClient(MagicMock(), "http://127.0.0.1:3000", "key")
    page = {"text_data": "<p>gateway</p>", "content_type": "text/html"}
    with patch.object(
        whatsapp_waha, "async_get_clientsession",
        return_value=_session(_FakeWahaResp(status, **page), _FakeWahaResp(status, **page)),
    ):
        with pytest.raises(MessengerError) as info:
            await client.request("POST", "/api/sendText", send=True)
        assert isinstance(info.value, MessengerSendUnconfirmedError) is unclear
        with pytest.raises(MessengerError) as info:
            await client.request("GET", "/api/chats")
        assert not isinstance(info.value, MessengerSendUnconfirmedError)


async def test_whatsapp_no_connection_is_not_unconfirmed() -> None:
    """A gateway that was never reached got nothing: a retry is safe."""
    client = WahaClient(MagicMock(), "http://127.0.0.1:3000", "key")
    refused = aiohttp.ClientConnectorError(MagicMock(), OSError(111, "refused"))
    session = MagicMock()
    session.request = MagicMock(side_effect=refused)
    with (
        patch.object(whatsapp_waha, "async_get_clientsession", return_value=session),
        pytest.raises(MessengerError) as info,
    ):
        await client.request("POST", "/api/sendText", send=True)
    assert not isinstance(info.value, MessengerSendUnconfirmedError)


@pytest.mark.parametrize(
    "lost", [_FakeMatrixResp(json_error=LOST), _FakeMatrixResp(502), _FakeMatrixResp(504)]
)
async def test_matrix_retries_with_the_same_transaction(lost: Any) -> None:
    """A lost answer is asked again with the same ID, which the server dedupes."""
    mod, _ = _matrix_module()
    session = _session(lost, _FakeMatrixResp(json_data={"event_id": "$e1"}))
    with (
        patch.object(mod, "_check_writable"),
        patch(
            "custom_components.chatassistant.messenger.matrix.async_get_clientsession",
            return_value=session,
        ),
    ):
        event = await mod._post_message_event("!r:example.org", {"body": "Hallo"})
    assert event["event_id"] == "$e1"
    first, second = (c.args[1] for c in session.request.call_args_list)
    assert first == second and "/send/m.room.message/" in first


@pytest.mark.parametrize(
    "retry",
    [
        _FakeMatrixResp(json_error=LOST),
        _FakeMatrixResp(json_error=ValueError("bad json")),
        _FakeMatrixResp(503, json_data={"errcode": "M_UNKNOWN"}),
        _FakeMatrixResp(504),
        _FakeMatrixResp(json_data=None),
    ],
)
async def test_matrix_unconfirmed_after_the_retry(retry: Any) -> None:
    """When the second answer also fails, the first may still have arrived."""
    mod, _ = _matrix_module()
    session = _session(_FakeMatrixResp(json_error=LOST), retry)
    with (
        patch.object(mod, "_check_writable"),
        patch(
            "custom_components.chatassistant.messenger.matrix.async_get_clientsession",
            return_value=session,
        ),
        pytest.raises(MessengerSendUnconfirmedError),
    ):
        await mod._post_message_event("!r:example.org", {"body": "Hallo"})


async def test_matrix_refusal_and_other_calls_stay_plain() -> None:
    """No connection or a read outside a send keeps the old errors."""
    mod, _ = _matrix_module()
    refused = aiohttp.ClientConnectorError(MagicMock(), OSError(111, "refused"))
    session = MagicMock()
    session.request = MagicMock(side_effect=[refused, _FakeMatrixResp(json_error=LOST)])
    with (
        patch.object(mod, "_check_writable"),
        patch(
            "custom_components.chatassistant.messenger.matrix.async_get_clientsession",
            return_value=session,
        ),
    ):
        with pytest.raises(MessengerError) as info:
            await mod._post_message_event("!r:example.org", {"body": "Hallo"})
        assert not isinstance(info.value, MessengerSendUnconfirmedError)
        with pytest.raises(MessengerError) as info:
            await mod._client.request("GET", "/_matrix/client/v3/sync")
        assert not isinstance(info.value, MessengerSendUnconfirmedError)
    assert session.request.call_count == 2
    assert not isinstance(MatrixApiError(400, "", ""), MessengerSendUnconfirmedError)


# --------------------------------------------- finding 3: answer without proof
async def test_whatsapp_page_instead_of_message_is_unconfirmed() -> None:
    """A login page with HTTP 200 does not prove that WhatsApp took it."""
    mod, _ = _waha_module()
    mod.status = STATUS_CONNECTED
    page = _FakeWahaResp(200, text_data="<html>login</html>", content_type="text/html")
    with (
        patch.object(whatsapp_waha, "async_get_clientsession", return_value=_session(page)),
        pytest.raises(MessengerSendUnconfirmedError),
    ):
        await mod.async_send_text("15550000001@c.us", "Hallo")


@pytest.mark.parametrize(
    "answer",
    [
        # WEBJS: the message itself
        {"id": "true_15550000001@c.us_ABC", "timestamp": 1767000000, "body": "Hallo"},
        # NOWEB and older versions: an object without the flat id
        {"key": {"id": "ABC", "fromMe": True}, "messageTimestamp": "1767000000"},
        {},
    ],
)
async def test_whatsapp_object_answers_still_count_as_sent(answer: dict[str, Any]) -> None:
    """Every JSON object WAHA answers with stays a sent message."""
    mod, _ = _waha_module()
    mod.status = STATUS_CONNECTED
    with patch.object(
        whatsapp_waha, "async_get_clientsession",
        return_value=_session(_FakeWahaResp(200, answer)),
    ):
        sent = await mod.async_send_text("15550000001@c.us", "Hallo")
    assert sent["out"] is True and sent["text"] == "Hallo"


def test_signal_error_report_is_unconfirmed() -> None:
    """{"error": ...} with HTTP 200 is no send result."""
    with pytest.raises(MessengerSendUnconfirmedError):
        sent_timestamp({"error": "failed"}, group=False)
    with pytest.raises(MessengerSendUnconfirmedError):
        sent_timestamp([{"error": "failed"}], group=True)
    assert sent_timestamp({"timestamp": 1767000000123}, group=False) == 1767000000123


# ------------------------------------------- finding 4: notification privacy
@pytest.mark.parametrize("language", ["en", "de"])
@pytest.mark.parametrize(
    ("err", "kind"),
    [(TimeoutError(), "unclear"), (MessengerError("WAHA error 500: +15550000001"), "failed")],
)
async def test_notification_names_no_chat(
    hass: HomeAssistant,
    hass_ws_client: Any,
    freezer: Any,
    language: str,
    err: Exception,
    kind: str,
) -> None:
    """Every signed-in user can read it: module only, no chat, no gateway text."""
    hass.config.language = language
    module, _ = await _prepare(hass, hass_ws_client)
    scheduled = require_runtime_data(hass).scheduled
    with patch.object(module, "async_send_text", side_effect=err):
        item = scheduled.add(
            "fake", "+15550000001", "Geheimer Chat", "x", dt_util.utcnow(), None
        )
        if kind == "failed":
            await scheduled.async_send_now(item["id"])
        else:
            await _tick(hass, freezer, 1)
    texts = _notes(hass)
    assert len(texts) == 1
    assert "fake" in texts[0]
    assert "Geheimer Chat" not in texts[0] and "15550000001" not in texts[0]
    assert "WAHA" not in texts[0]
    starts = {
        ("en", "unclear"): "It is unclear",
        ("de", "unclear"): "Unklar",
        ("en", "failed"): "A scheduled",
        ("de", "failed"): "Eine geplante",
    }
    assert texts[0].startswith(starts[language, kind])


# ----------------------------------------------------------------- later
async def test_unreadable_answer_does_not_block_the_rest(
    hass: HomeAssistant, hass_ws_client: Any, freezer: Any
) -> None:
    """A ValueError counts as unclear and the next message still goes out."""
    module, _ = await _prepare(hass, hass_ws_client)
    scheduled = require_runtime_data(hass).scheduled
    send = module.async_send_text

    async def first_breaks(chat_id: str, text: str, reply_to: Any = None) -> dict[str, Any]:
        if text == "Eins":
            raise ValueError("bad json")
        return await send(chat_id, text, reply_to)

    with patch.object(module, "async_send_text", side_effect=first_breaks):
        scheduled.add("fake", "c1", "chat", "Eins", dt_util.utcnow(), None)
        scheduled.add("fake", "c1", "chat", "Zwei", dt_util.utcnow(), None)
        await _tick(hass, freezer, 1)
        # A new message must not send the first one again
        scheduled.add("fake", "c1", "chat", "Drei", dt_util.utcnow(), None)
        await _tick(hass, freezer, RETRY_DELAY + 1)
    assert module.sent == [("c1", "Zwei"), ("c1", "Drei")]
    item = scheduled.items()[0]
    assert item["status"] == "failed" and item["error"] == UNCLEAR


async def test_discord_partial_send_is_unconfirmed() -> None:
    """Once a first part arrived, sending all parts again would repeat it."""
    mod, _ = _discord_module()
    text = "a" * 2001
    post = AsyncMock(side_effect=[{"id": "1"}, MessengerError("Discord error 500")])
    with (
        patch.object(mod, "_require_connected"),
        patch.object(mod, "_require_channel"),
        patch.object(mod, "_post", post),
        pytest.raises(MessengerSendUnconfirmedError),
    ):
        await mod.async_send_text("800000000000000001", text)
    # A failing first part sent nothing: an ordinary error, may be retried
    post = AsyncMock(side_effect=MessengerError("Discord error 500"))
    with (
        patch.object(mod, "_require_connected"),
        patch.object(mod, "_require_channel"),
        patch.object(mod, "_post", post),
        pytest.raises(MessengerError) as info,
    ):
        await mod.async_send_text("800000000000000001", text)
    assert not isinstance(info.value, MessengerSendUnconfirmedError)
