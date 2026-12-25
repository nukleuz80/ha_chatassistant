"""Timers, view-once media, calls and status updates of the messengers (F20–F23)."""
from __future__ import annotations

import asyncio
import base64
from datetime import UTC, datetime, timedelta
import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, call, patch

import aiohttp
import pytest
from pytest_homeassistant_custom_component.common import async_capture_events
from telethon import TelegramClient
from telethon.errors import RPCError
from telethon.tl import functions, types
from test_live_messengers import _attach_runtime_data

from custom_components.chatassistant.const import (
    EVENT_MESSENGER_CALL,
    MESSENGER_MEDIA_MAX_BYTES,
    SIGNAL_MESSENGER_EVENT,
)
from custom_components.chatassistant.messenger import ENDED_CALLS, MessengerHub
from custom_components.chatassistant.messenger.base import (
    STATUS_CONNECTED,
    STATUS_ERROR,
    CallRejectUnsupportedError,
    DisappearingUnsupportedError,
    MemberTagUnsupportedError,
    MessageDeleteNotAllowed,
    MessengerError,
    OutgoingMedia,
    StatusUnsupportedError,
)
from custom_components.chatassistant.messenger.signal_cli import (
    SignalModule,
    group_chat_id,
)
from custom_components.chatassistant.messenger.telegram_user import (
    VIEW_ONCE_TTL,
    TelegramUserModule,
)
from custom_components.chatassistant.messenger.whatsapp_waha import WahaWhatsAppModule
from custom_components.chatassistant.views import ChatAssistantMessengerUploadView
from custom_components.chatassistant.websocket_messenger import (
    async_setup_messenger_websocket,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.setup import async_setup_component

pytestmark = pytest.mark.usefixtures("german_texts")

ANNA = "15550000002@c.us"
ME = "15550000001@c.us"
LID = "88800000003@lid"
WA_GROUP = "120363000001@g.us"
SIG_USER = "u:22222222-2222-2222-2222-222222222222"
SIG_GROUP = group_chat_id(base64.b64encode(b"family-group-01").decode())
PHOTO = OutgoingMedia(b"image", "p.jpg", "image/jpeg", "photo")
ONCE = OutgoingMedia(b"image", "p.jpg", "image/jpeg", "photo", view_once=True)


@pytest.fixture
def hub(hass: HomeAssistant) -> MessengerHub:
    """Provide a hub without a config entry."""
    return MessengerHub(hass)


@pytest.fixture
def events(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Collect the messenger events sent to the card."""
    seen: list[dict[str, Any]] = []

    @callback  # without it, threads collect the events in any order
    def collect(event: dict[str, Any]) -> None:
        seen.append(event)

    async_dispatcher_connect(hass, SIGNAL_MESSENGER_EVENT, collect)
    return seen


@pytest.fixture
def waha(hass: HomeAssistant, hub: MessengerHub) -> WahaWhatsAppModule:
    """Provide a connected WhatsApp module with a simulated gateway."""
    mod = WahaWhatsAppModule(hass, hub, "http://waha.invalid", "key", "default")
    mod.status = STATUS_CONNECTED
    mod._own_jids = {ME}
    mod._names[ANNA] = "Anna"
    mod._client.request = AsyncMock(return_value=None)  # type: ignore[method-assign]
    hub.modules["whatsapp"] = mod
    return mod


@pytest.fixture
def signal(hass: HomeAssistant, hub: MessengerHub) -> SignalModule:
    """Provide a connected Signal module with a simulated gateway."""
    mod = SignalModule(hass, hub, "http://signal.invalid", "+15550000001")
    mod.account = "+15550000001"
    mod.status = STATUS_CONNECTED
    mod._names[SIG_USER] = "Anna"
    mod._save = MagicMock()  # type: ignore[method-assign]
    mod.capabilities |= {"disappearing", "view_once"}
    mod._client.request = AsyncMock(  # type: ignore[method-assign]
        return_value={"timestamp": "1700000000000"}
    )
    hub.modules["signal"] = mod
    return mod


@pytest.fixture
def telegram(hass: HomeAssistant, hub: MessengerHub) -> TelegramUserModule:
    """Provide a connected Telegram module with a simulated client."""
    mod = TelegramUserModule(hass, hub, 1, "hash", "session")
    mod.status = STATUS_CONNECTED
    mod._user_id = 100
    client = AsyncMock(spec=TelegramClient)
    client.get_input_entity.return_value = types.InputPeerUser(200, 1)
    client.get_entity.return_value = types.User(200, first_name="Anna")
    mod._client = client
    hub.modules["telegram"] = mod
    return mod


async def _ws(hass: HomeAssistant, hub: MessengerHub, hass_ws_client: Any) -> Any:
    assert await async_setup_component(hass, "http", {})
    async_setup_messenger_websocket(hass)
    _attach_runtime_data(hass, messenger_hub=hub)
    client = await hass_ws_client(hass)

    async def send(command: str, **data: Any) -> dict[str, Any]:
        await client.send_json_auto_id(
            {"type": f"chatassistant/messenger/{command}", **data}
        )
        return dict(await client.receive_json())

    return send


# ---- timers and view-once media (F20) --------------------------------------


@pytest.mark.parametrize(
    ("version", "expected"),
    [
        ("0.89", set()),
        ("0.90", {"disappearing"}),
        ("0.94.1", {"disappearing", "view_once"}),
        ("dev", set()),
    ],
)
async def test_signal_gateway_version_decides(
    signal: SignalModule, version: str, expected: set[str]
) -> None:
    """Older gateways drop these fields silently, so they are not offered."""
    signal._client.about = AsyncMock(  # type: ignore[method-assign]
        return_value={"version": version}
    )
    await signal._refresh_edit_capability()
    assert signal.capabilities & {"disappearing", "view_once"} == expected


async def test_signal_timer(
    hass: HomeAssistant,
    hub: MessengerHub,
    signal: SignalModule,
    hass_ws_client: Any,
) -> None:
    """Contacts and groups use their own endpoint; "off" is not possible."""
    request = signal._client.request
    assert isinstance(request, AsyncMock)
    send = await _ws(hass, hub, hass_ws_client)
    info = (await send("chat_info", module="signal", chat_id=SIG_USER))["result"]
    assert info["chat_timer"] is None
    assert info["chat_timer_options"] == [86400, 604800, 7776000]

    result = await send(
        "chat_timer_set", module="signal", chat_id=SIG_USER, seconds=86400
    )
    assert result["result"] == {"chat_id": SIG_USER, "seconds": 86400}
    await signal.async_set_chat_timer(SIG_GROUP, 604800)
    contact, group = request.await_args_list[-2:]
    assert contact.kwargs["json_body"] == {
        "recipient": SIG_USER[2:],
        "expiration_in_seconds": 86400,
    }
    assert contact.args[1].startswith("/v1/contacts/")
    assert group.args[1].startswith("/v1/groups/")
    assert group.kwargs["json_body"] == {"expiration_time": 604800}

    info = (await send("chat_info", module="signal", chat_id=SIG_USER))["result"]
    assert info["chat_timer"] == 86400
    signal._groups[SIG_GROUP] = {"description": " Regeln "}
    details = await signal.async_chat_info(SIG_GROUP)
    assert (details["kind"], details["description"]) == ("group", "Regeln")
    current = (await send("chat_timer_get", module="signal", chat_id=SIG_USER))["result"]
    assert (current["seconds"], current["allowed_seconds"]) == (
        86400,
        [86400, 604800, 7776000],
    )

    request.reset_mock()
    failed = await send("chat_timer_set", module="signal", chat_id=SIG_USER, seconds=0)
    assert failed["success"] is False
    assert "Signal app" in failed["error"]["message"]
    request.assert_not_awaited()


async def test_signal_follows_timer_set_on_phone(signal: SignalModule) -> None:
    """The timer arrives with messages, also with an update without text."""
    signal._handle_data(
        {"message": "Hallo", "timestamp": 1, "expiresInSeconds": 3600},
        {}, SIG_USER, "Anna", SIG_USER,
    )
    assert (await signal.async_chat_info(SIG_USER))["chat_timer"] == 3600
    signal._handle_sync(
        {
            "sentMessage": {
                "destinationUuid": SIG_USER[2:],
                "message": "",
                "expiresInSeconds": 0,
                "timestamp": 2,
            }
        }
    )
    assert (await signal.async_chat_info(SIG_USER))["chat_timer"] == 0


async def test_signal_view_once_keeps_no_copy(signal: SignalModule) -> None:
    """The photo goes out marked and is not stored in Home Assistant."""
    request = signal._client.request
    assert isinstance(request, AsyncMock)
    with patch.object(signal, "_write_sent") as write:
        sent = await signal.async_send_media(SIG_USER, ONCE, "")
        write.assert_not_called()
    assert request.await_args.kwargs["json_body"]["view_once"] is True
    assert sent["view_once"] is True
    assert sent["text"]
    assert not sent.get("media")
    with pytest.raises(HomeAssistantError) as err:
        await signal.async_send_media(
            SIG_USER,
            OutgoingMedia(b"x", "a.pdf", "application/pdf", "document", view_once=True),
            "",
        )
    assert err.value.translation_key == "messenger_view_once_media_only"


async def test_telegram_timer(telegram: TelegramUserModule) -> None:
    """Set, switch off and read the auto-delete timer."""
    client = telegram._client
    assert telegram.chat_timer_options("200") == (0, 86400, 604800, 7776000)
    assert await telegram.async_set_chat_timer("200", 0) == {
        "chat_id": "200",
        "seconds": 0,
    }
    request = client.await_args.args[0]
    assert isinstance(request, functions.messages.SetHistoryTTLRequest)
    assert request.period == 0

    client.side_effect = RPCError(None, "CHAT_NOT_MODIFIED", 400)
    await telegram.async_set_chat_timer("200", 86400)
    client.side_effect = RPCError(None, "CHAT_ADMIN_REQUIRED", 400)
    with pytest.raises(DisappearingUnsupportedError):
        await telegram.async_set_chat_timer("200", 86400)


@pytest.mark.parametrize(
    ("entity", "result", "expected"),
    [
        (
            types.User(200),
            SimpleNamespace(full_user=SimpleNamespace(ttl_period=86400)),
            86400,
        ),
        (
            types.Chat(5, "G", types.ChatPhotoEmpty(), 2, None, 1),
            SimpleNamespace(full_chat=SimpleNamespace(ttl_period=None)),
            0,
        ),
        (types.User(200), OSError("offline"), None),
        (object(), None, None),
    ],
)
async def test_telegram_reads_timer(
    telegram: TelegramUserModule, entity: Any, result: Any, expected: int | None
) -> None:
    """The timer is only part of the full information; errors mean unknown."""
    telegram._client.side_effect = [result]
    assert await telegram._chat_timer(entity) == expected


async def test_telegram_view_once(telegram: TelegramUserModule) -> None:
    """Private chats get the marker; files are refused before the upload."""
    client = telegram._client
    with patch.object(telegram, "_dicts", return_value=[{"id": 1}]):
        await telegram.async_send_media("200", ONCE, "")
        assert client.send_file.await_args.kwargs["ttl"] == VIEW_ONCE_TTL
        await telegram.async_send_media("200", PHOTO, "")
        assert client.send_file.await_args.kwargs["ttl"] is None
    client.send_file.reset_mock()
    with pytest.raises(HomeAssistantError) as err:
        await telegram.async_send_media(
            "200",
            OutgoingMedia(b"x", "a.pdf", "application/pdf", "document", view_once=True),
            "",
        )
    assert err.value.translation_key == "messenger_view_once_media_only"
    client.send_file.assert_not_awaited()


# ---- member tags in WhatsApp (F22) -----------------------------------------


@pytest.mark.parametrize(
    ("member", "tag", "key"),
    [
        (ANNA, "Chef", "messenger_member_tag_self_only"),
        (ME, "X", "messenger_member_tag_format"),
        (ME, "x" * 31, "messenger_member_tag_format"),
        (ME, "50 %", "messenger_member_tag_format"),
    ],
)
async def test_whatsapp_tag_rules(
    waha: WahaWhatsAppModule, member: str, tag: str, key: str
) -> None:
    """WhatsApp only knows the own tag, with 2 to 30 plain characters."""
    with pytest.raises(MemberTagUnsupportedError) as err:
        await waha.async_set_member_tag(WA_GROUP, member, tag)
    assert err.value.translation_key == key


# ---- calls (F23) -----------------------------------------------------------


async def test_whatsapp_call(
    hass: HomeAssistant,
    hub: MessengerHub,
    waha: WahaWhatsAppModule,
    events: list[dict[str, Any]],
    hass_ws_client: Any,
) -> None:
    """A call reaches card and automations and can be rejected."""
    bus = async_capture_events(hass, EVENT_MESSENGER_CALL)
    send = await _ws(hass, hub, hass_ws_client)
    offer = {
        "event": "call.received",
        "session": "default",
        "payload": {
            "id": "C1", "from": ANNA, "timestamp": time.time(),
            "isVideo": True, "isGroup": False,
        },
    }
    await waha._handle_event(offer)
    await waha._handle_event(offer)  # gateways repeat the offer
    ringing = (await send("calls"))["result"]["calls"]
    assert ringing == [
        {
            "module": "whatsapp", "id": "C1", "chat_id": ANNA, "name": "Anna",
            "video": True, "group": False, "can_reject": True,
        }
    ]
    assert (await send("call_reject", module="whatsapp", call_id="C1"))["success"]
    assert waha._client.request.await_args == call(  # type: ignore[attr-defined]
        "POST", "/api/default/calls/reject", json_body={"from": ANNA, "id": "C1"}
    )
    await waha._handle_event({**offer, "event": "call.rejected"})
    await waha._handle_event(offer)  # late repetition must not ring again
    await hass.async_block_till_done()
    assert [e["state"] for e in events if e["type"] == "call"] == ["ringing", "ended"]
    assert [e.data["state"] for e in bus] == ["ringing", "ended"]
    assert bus[0].data == {
        "module": "whatsapp", "chat_id": ANNA, "name": "Anna",
        "video": True, "group": False, "state": "ringing",
    }
    assert hub.calls == []
    failed = await send("call_reject", module="whatsapp", call_id="unknown")
    assert "messenger app" in failed["error"]["message"]


@pytest.mark.parametrize(
    ("session", "payload"),
    [
        ("other", {"from": ANNA}),
        ("default", {"from": ME}),
        ("default", {"from": ""}),
        ("default", {"from": ANNA, "timestamp": 1}),
        ("default", {"from": ANNA, "id": ""}),
    ],
)
async def test_whatsapp_ignores_other_calls(
    hub: MessengerHub, waha: WahaWhatsAppModule, session: str, payload: dict[str, Any]
) -> None:
    """Own, old and foreign calls do not ring."""
    await waha._handle_event(
        {
            "event": "call.received",
            "session": session,
            "payload": {"id": "C2", "timestamp": time.time(), **payload},
        }
    )
    assert hub.calls == []


@pytest.mark.parametrize(
    ("answer", "chat_id", "name"),
    [
        ({"lid": LID, "pn": ANNA}, ANNA, "Anna"),
        ({"lid": LID, "pn": "4915112@s.whatsapp.net"}, "4915112@c.us", "4915112"),
        ({"lid": LID, "pn": None}, LID, ""),
        (None, LID, ""),
        (MessengerError("404"), LID, ""),
        (TimeoutError(), LID, ""),
        ({"lid": LID, "pn": ME}, None, None),
    ],
)
async def test_whatsapp_call_from_internal_id(
    hass: HomeAssistant,
    hub: MessengerHub,
    waha: WahaWhatsAppModule,
    answer: Any,
    chat_id: str | None,
    name: str | None,
) -> None:
    """An internal id never shows up as if it was a phone number."""
    request = AsyncMock(side_effect=[answer, None])
    waha._client.request = request  # type: ignore[method-assign]
    payload = {"id": "L1", "from": LID, "timestamp": time.time()}
    waha._handle_call("call.received", payload)
    waha._handle_call("call.received", payload)
    await hass.async_block_till_done(wait_background_tasks=True)
    request.assert_awaited_once_with("GET", f"/api/default/lids/{LID}")
    assert [(c["chat_id"], c["name"]) for c in hub.calls] == (
        [] if chat_id is None else [(chat_id, name)]
    )
    if hub.calls:  # WhatsApp only knows the call under the id it came from
        await waha.async_reject_call("L1")
        assert request.await_args == call(
            "POST", "/api/default/calls/reject", json_body={"from": LID, "id": "L1"}
        )


async def test_whatsapp_call_from_known_internal_id(
    hub: MessengerHub, waha: WahaWhatsAppModule
) -> None:
    """A chat that is listed under the internal id already has a name."""
    waha._names[LID] = "Ben"
    waha._handle_call("call.received", {"id": "L2", "from": LID})
    assert [(c["chat_id"], c["name"]) for c in hub.calls] == [(LID, "Ben")]
    hub.end_call("whatsapp", "L2")


@pytest.mark.parametrize("stopping", [False, True])
async def test_whatsapp_call_over_before_the_lookup(
    hass: HomeAssistant, hub: MessengerHub, waha: WahaWhatsAppModule, stopping: bool
) -> None:
    """Whoever hangs up during the lookup does not ring afterwards."""
    release = asyncio.Event()

    async def request(*_: Any, **__: Any) -> dict[str, str]:
        await release.wait()
        return {"lid": LID, "pn": ANNA}

    waha._client.request = request  # type: ignore[method-assign,assignment]
    waha._handle_call("call.received", {"id": "L3", "from": LID})
    await asyncio.sleep(0)
    if stopping:
        waha._stopping = True
    else:
        waha._handle_call("call.rejected", {"id": "L3"})
    release.set()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hub.calls == []


async def test_call_ends_without_the_messenger(
    hass: HomeAssistant, hub: MessengerHub, waha: WahaWhatsAppModule
) -> None:
    """A lost connection, the timeout and unloading stop the announcement."""
    for number in range(ENDED_CALLS + 25):
        hub.end_call("whatsapp", f"old{number}")
    assert len(hub._ended_calls) == ENDED_CALLS
    for number in range(25):
        waha._handle_call("call.received", {"id": f"C{number}", "from": ANNA})
    assert len(waha._callers) == 20
    waha.status = STATUS_ERROR
    hub.emit({"type": "status", "key": "whatsapp", "status": STATUS_ERROR})
    assert hub.calls == []
    with patch(
        "custom_components.chatassistant.messenger.CALL_RING_SECONDS", 0
    ):
        hub.emit_call(waha, "T1", ANNA, "Anna")
    await hass.async_block_till_done(wait_background_tasks=True)
    await asyncio.sleep(0.01)
    assert hub.calls == []


async def test_unload_reports_the_end_of_a_ringing_call(
    hass: HomeAssistant,
    hub: MessengerHub,
    waha: WahaWhatsAppModule,
    events: list[dict[str, Any]],
) -> None:
    """Cards and automations wait for it, and nothing rings afterwards."""
    fired = async_capture_events(hass, EVENT_MESSENGER_CALL)
    hub.emit_call(waha, "S1", ANNA, "Anna")

    async def late_offer() -> None:
        hub.emit_call(waha, "S2", ANNA, "Anna")

    with patch.object(waha, "async_stop", late_offer):
        await hub.async_stop()
    await hass.async_block_till_done()
    assert hub.calls == []
    states = ["ringing", "ended"]
    assert [event["state"] for event in events if event["type"] == "call"] == states
    assert [event.data["state"] for event in fired] == states


async def test_signal_call(hub: MessengerHub, signal: SignalModule) -> None:
    """Signal announces calls; rejecting is only possible on the phone."""
    now = int(time.time() * 1000)
    base = {"sourceUuid": SIG_USER[2:], "sourceName": "Anna", "timestamp": now}
    offer = {"offerMessage": {"id": 7, "type": "VIDEO_CALL"}}
    await signal._handle({"envelope": {**base, "timestamp": 1000, "callMessage": offer}})
    await signal._handle({"envelope": {**base, "callMessage": {"iceUpdateMessages": []}}})
    assert hub.calls == []
    await signal._handle({"envelope": {**base, "callMessage": offer}})
    [ringing] = hub.calls
    assert (ringing["name"], ringing["video"], ringing["can_reject"]) == (
        "Anna", True, False,
    )
    with pytest.raises(CallRejectUnsupportedError):
        await signal.async_reject_call("7")
    await signal._handle(
        {"envelope": {**base, "callMessage": {"hangupMessage": {"id": 7}}}}
    )
    assert hub.calls == []


async def test_telegram_call(hub: MessengerHub, telegram: TelegramUserModule) -> None:
    """Announce, reject and end Telegram calls."""
    protocol = types.PhoneCallProtocol(1, 1, ["1"])

    def requested(call_id: int, admin: int, age: int = 0) -> Any:
        return SimpleNamespace(
            phone_call=types.PhoneCallRequested(
                call_id, 9, datetime.now(UTC) - timedelta(seconds=age), admin, 100,
                b"", protocol, video=True,
            )
        )

    await telegram._on_phone_call(requested(1, 100))
    await telegram._on_phone_call(requested(2, 200, age=300))
    assert hub.calls == []
    await telegram._on_phone_call(requested(3, 200))
    assert (hub.calls[0]["name"], hub.calls[0]["chat_id"]) == ("Anna", "200")
    await telegram.async_reject_call("3")
    request = telegram._client.await_args.args[0]
    assert isinstance(request, functions.phone.DiscardCallRequest)
    assert (request.peer.id, request.peer.access_hash) == (3, 9)
    assert hub.calls == []
    with pytest.raises(CallRejectUnsupportedError):
        await telegram.async_reject_call("3")

    telegram._client.get_entity.side_effect = ValueError("unknown")
    for number in range(10, 35):
        await telegram._on_phone_call(requested(number, 200))
    assert len(telegram._calls) == 20
    assert hub.calls[-1]["name"] == ""
    await telegram._on_phone_call(
        SimpleNamespace(phone_call=types.PhoneCallDiscarded(34))
    )
    assert "34" not in {item["id"] for item in hub.calls}
    waiting = types.PhoneCallWaiting(
        33, 9, datetime.now(UTC), 200, 100, protocol
    )
    await telegram._on_phone_call(SimpleNamespace(phone_call=waiting))
    assert "33" in {item["id"] for item in hub.calls}
    await hub.async_stop()


# ---- status updates (F21) --------------------------------------------------


async def test_whatsapp_status(
    hass: HomeAssistant,
    hub: MessengerHub,
    waha: WahaWhatsAppModule,
    signal: SignalModule,
    hass_ws_client: Any,
) -> None:
    """List, publish and take back status updates."""
    request = waha._client.request
    assert isinstance(request, AsyncMock)
    now = int(time.time())
    own_id = "true_status@broadcast_S2_15550000001@c.us"
    request.return_value = [
        {"id": "S1", "participant": ANNA, "timestamp": now - 60, "body": "Moin"},
        {"id": own_id, "fromMe": True, "timestamp": now, "body": "Ich"},
        {"id": "S3", "participant": "49@lid", "timestamp": now - 90, "hasMedia": True,
         "media": {"mimetype": "image/jpeg"}},
        {"id": "S4", "participant": ANNA, "timestamp": now - 90000, "body": "alt"},
        {"id": "S5", "participant": ANNA, "timestamp": now},
        {"id": "S6", "participant": ANNA, "timestamp": now, "type": "revoked"},
        {"id": "S7", "participant": ANNA, "body": "ohne Zeit"},
        "bad",
    ]
    send = await _ws(hass, hub, hass_ws_client)
    result = (await send("status_list"))["result"]
    assert result["errors"] == []
    assert [(i["id"], i["author"], i["out"], i["media"]) for i in result["items"]] == [
        (own_id, "", True, None),
        ("S1", "Anna", False, None),
        ("S3", "49", False, "photo"),
    ]
    assert result["items"][0]["module"] == "whatsapp"

    request.return_value = None
    assert (await send("status_send", module="whatsapp", text="Hallo"))["success"]
    assert request.await_args.args[1] == "/api/default/status/text"
    assert (await send("status_delete", module="whatsapp", status_id=own_id))["success"]
    assert request.await_args == call(
        "POST", "/api/default/status/delete", json_body={"id": "S2"}
    )
    foreign = await send("status_delete", module="whatsapp", status_id="S1")
    assert foreign["success"] is False
    assert not (await send("status_send", module="signal", text="Hallo"))["success"]

    request.side_effect = MessengerError("offline")
    assert (await send("status_list"))["result"] == {
        "items": [], "errors": ["whatsapp"],
    }


async def test_status_photo_upload(
    hass: HomeAssistant,
    hub: MessengerHub,
    waha: WahaWhatsAppModule,
    signal: SignalModule,
    hass_client: Any,
) -> None:
    """Photos use the upload view and never end up in a chat."""
    assert await async_setup_component(hass, "http", {})
    _attach_runtime_data(hass, messenger_hub=hub)
    hass.http.register_view(ChatAssistantMessengerUploadView(hass))
    client = await hass_client()

    async def upload(module: str, chat: str, mime: str) -> int:
        form = aiohttp.FormData()
        form.add_field("file", b"image", filename="p.jpg", content_type=mime)
        form.add_field("caption", " Hallo ")
        form.add_field("status", "1")
        response = await client.post(
            f"/api/chatassistant/messenger/upload/{module}/{chat}", data=form
        )
        return int(response.status)

    assert await upload("whatsapp", "status@broadcast", "image/jpeg") == 200
    request = waha._client.request
    assert isinstance(request, AsyncMock)
    assert request.await_args.args[1] == "/api/default/status/image"
    assert request.await_args.kwargs["json_body"]["caption"] == "Hallo"
    assert request.await_count == 1
    assert await upload("whatsapp", "status@broadcast", "application/pdf") == 400
    assert await upload("signal", SIG_USER, "image/jpeg") == 400
    assert request.await_count == 1


async def test_telegram_stories(telegram: TelegramUserModule) -> None:
    """Read, publish and delete stories without marking them as seen."""
    client = telegram._client
    now = datetime.now(UTC)
    photo = types.MessageMediaPhoto()
    video = types.MessageMediaDocument()

    def story(number: int, media: Any, minutes: int) -> Any:
        return types.StoryItem(
            number, now - timedelta(minutes=minutes), now, media, caption=f"T{number}"
        )

    skipped = types.StoryItemSkipped(2, now, now)
    anna = types.PeerStories(types.PeerUser(200), [story(1, photo, 5), skipped])
    bob = types.PeerStories(types.PeerUser(300), [skipped])
    listing = SimpleNamespace(
        peer_stories=[anna, bob], users=[types.User(200, first_name="Anna")], chats=[]
    )
    own = SimpleNamespace(
        stories=types.PeerStories(types.PeerUser(100), [story(9, photo, 1)])
    )
    client.side_effect = [
        listing, own, SimpleNamespace(stories=[story(2, video, 3)]), OSError("gone"),
    ]
    items = await telegram.async_list_status()
    assert [(i["id"], i["author"], i["out"], i["media"]) for i in items] == [
        ("9", "", True, "photo"), ("2", "Anna", False, "video"),
        ("1", "Anna", False, "photo"),
    ]
    sent = [args.args[0] for args in client.await_args_list]
    assert not any(isinstance(r, functions.stories.ReadStoriesRequest) for r in sent)

    client.side_effect = None
    client.upload_file.return_value = types.InputFile(1, 1, "p.jpg", "")
    await telegram.async_send_status("Hallo", PHOTO)
    request = client.await_args.args[0]
    assert isinstance(request, functions.stories.SendStoryRequest)
    assert request.caption == "Hallo"
    assert isinstance(request.privacy_rules[0], types.InputPrivacyValueAllowContacts)
    with pytest.raises(StatusUnsupportedError):
        await telegram.async_send_status("Nur Text", None)
    await telegram.async_delete_status("9")
    assert client.await_args.args[0].id == [9]
    with pytest.raises(MessageDeleteNotAllowed):
        await telegram.async_delete_status("x")


async def test_telegram_story_media(telegram: TelegramUserModule) -> None:
    """Stories use the normal media URL with a prefix before the peer."""
    client = telegram._client
    now = datetime.now(UTC)

    def result(media: Any) -> Any:
        return SimpleNamespace(stories=[types.StoryItem(1, now, now, media)])

    client.return_value = result(types.MessageMediaPhoto())
    client.download_media.return_value = b"jpg"
    assert await telegram.async_get_media("story:200", "1") == (b"jpg", "image/jpeg")
    client.download_media.return_value = None
    with pytest.raises(MessengerError, match="No attachment"):
        await telegram.async_get_media("story:200", "1")
    big = types.Document(
        1, 1, b"", now, "video/mp4", MESSENGER_MEDIA_MAX_BYTES + 1, 1, []
    )
    client.return_value = result(types.MessageMediaDocument(document=big))
    with pytest.raises(MessengerError, match="Too large"):
        await telegram.async_get_media("story:200", "1")
    client.return_value = SimpleNamespace(stories=[types.StoryItemDeleted(1)])
    with pytest.raises(MessengerError, match="No story"):
        await telegram.async_get_media("story:200", "1")
    with pytest.raises(MessengerError, match="Invalid story"):
        await telegram.async_get_media("story:200", "x")


async def test_modules_without_status(signal: SignalModule) -> None:
    """The defaults refuse what a messenger does not have."""
    with pytest.raises(StatusUnsupportedError):
        await signal.async_list_status()
    with pytest.raises(StatusUnsupportedError):
        await signal.async_send_status("x", None)
    with pytest.raises(StatusUnsupportedError):
        await signal.async_delete_status("x")
