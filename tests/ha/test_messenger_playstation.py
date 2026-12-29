"""Offline PlayStation fixtures. No network session is ever opened."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from time import time
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.chatassistant.const import (
    CONF_MSG_PLAYSTATION_ENABLED as FLAG,
    DOMAIN,
)
from custom_components.chatassistant.messenger import MessengerHub, playstation as ps
from custom_components.chatassistant.messenger.base import (
    STATUS_CONNECTED,
    STATUS_ERROR,
    STATUS_UNAUTHORIZED,
    MessengerSendUnconfirmedError,
    OutgoingMedia,
)
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

NPSSO = "x" * 64
TOKENS = {
    "access_token": "sample-access",
    "refresh_token": "sample-renew",
    "expires_in": 3600,
}
JPEG = b"\xff\xd8\xff\xe0fake"
PNG = b"\x89PNG\r\n\x1a\nfake"


@pytest.fixture(autouse=True)
def http() -> Iterator[MagicMock]:
    """Fail closed on unexpected requests, including during setup and reauth."""
    with patch.object(ps, "async_create_clientsession") as create:
        session = create.return_value
        session.request.side_effect = []
        yield session
        assert session.detach.call_count == session.request.call_count
        for request in session.request.call_args_list:
            assert request.kwargs["allow_redirects"] is False
            assert NPSSO not in request.args[1]


def response(data: object = None, status: int = 200, **headers: str) -> MagicMock:
    reply = MagicMock()
    reply.__aenter__.return_value = reply
    reply.status = status
    reply.headers = headers
    reply.json = AsyncMock(return_value=data)
    reply.content.iter_chunked.return_value.__aiter__.return_value = [data]
    return reply


def login(account: str = "self") -> list[MagicMock]:
    return [
        response(status=302, Location=f"{ps._REDIRECT}/?code=v3.fake"),
        response(TOKENS),
        response({"accountId": account}),
    ]


def session() -> ps.Session:
    return ps.Session(
        account="self", access="old", refresh="renew", expires=time() + 3600
    )


def message(number: int, sender: str = "peer") -> ps.Row:
    return {
        "messageUid": f"1#{number}",
        "createdTimestamp": str(1700000000000 + number),
        "messageType": 1,
        "body": f"sample {number}",
        "sender": {"accountId": sender, "onlineId": sender},
    }


def group(number: int, cid: str = "dm") -> ps.Row:
    return {
        "groupId": cid,
        "groupType": 0,
        "existsNewArrival": True,
        "members": [{"accountId": "self"}, {"accountId": "peer", "onlineId": "Player"}],
        "mainThread": {"latestMessage": message(number)},
    }


async def connected(hass: HomeAssistant, http: MagicMock) -> ps.PlayStationModule:
    module = ps.PlayStationModule(hass, MagicMock(), session())
    http.request.side_effect = [response({"groups": [group(1)]})]
    module.status = ps.STATUS_STARTING
    await module._refresh()
    return module


async def test_options(hass: HomeAssistant, http: MagicMock) -> None:
    entry = MockConfigEntry(domain=DOMAIN, data={}, options={})
    entry.add_to_hass(hass)
    api = hass.config_entries.options

    async def open_form() -> str:
        flow = await api.async_init(entry.entry_id)
        fid = flow["flow_id"]
        menu = await api.async_configure(fid, {"next_step_id": "messengers"})
        assert ps.KEY in menu["menu_options"]
        form = await api.async_configure(fid, {"next_step_id": ps.KEY})
        assert form["data_schema"]({})[FLAG] == entry.options.get(FLAG, False)
        return fid

    fid = await open_form()
    missing = await api.async_configure(fid, {FLAG: True})
    assert missing["errors"] == {"base": "playstation_missing_token"}
    invalid = await api.async_configure(fid, {FLAG: True, "playstation_npsso": "bad"})
    assert invalid["errors"] == {"base": "playstation_invalid_token"}
    assert not http.request.called
    http.request.side_effect = login()
    with patch.object(hass.config_entries, "async_schedule_reload"):
        done = await api.async_configure(fid, {FLAG: True, "playstation_npsso": NPSSO})
    assert done["type"] == FlowResultType.CREATE_ENTRY
    assert dict(entry.options) == {FLAG: True}
    assert not entry.data
    stored = await ps.async_load_session(hass)
    assert stored and stored["account"] == "self" and NPSSO not in repr(stored)
    assert http.request.call_args_list[0].kwargs["headers"] == {
        "Cookie": f"npsso={NPSSO}"
    }
    assert http.request.call_args_list[1].kwargs["data"]["code"] == "v3.fake"
    assert http.request.call_args_list[2].kwargs["headers"] == {
        "Authorization": "Bearer sample-access"
    }
    await api.async_configure(await open_form(), {FLAG: False})
    assert await ps.async_load_session(hass) == stored
    await api.async_configure(await open_form(), {FLAG: True})
    assert entry.options[FLAG]
    await api.async_configure(await open_form(), {"playstation_forget": True})
    assert not entry.options[FLAG] and await ps.async_load_session(hass) is None
    assert http.request.call_count == 3


async def test_reauth(hass: HomeAssistant, http: MagicMock) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=DOMAIN, data={}, options={FLAG: True}
    )
    entry.add_to_hass(hass)
    old = session()
    await ps._store(hass).async_save(old)
    hub = MessengerHub(hass)
    http.request.side_effect = [response(status=401)]
    await hub.async_start({FLAG: True}, entry=entry)
    await hass.async_block_till_done()
    module = hub.modules[ps.KEY]
    assert module.status == STATUS_UNAUTHORIZED
    assert "renew" not in repr(module.as_dict())
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert len(flows) == 1
    fid = flows[0]["flow_id"]
    await hub.async_stop()
    http.request.side_effect = [*login("other"), *login()]
    with patch.object(
        hass.config_entries, "async_reload", AsyncMock(return_value=True)
    ):
        failed = await hass.config_entries.flow.async_configure(
            fid, {"playstation_npsso": NPSSO}
        )
        assert failed["step_id"] == "reauth_playstation"
        assert failed["errors"] == {"base": "playstation_wrong_account"}
        assert await ps.async_load_session(hass) == old
        done = await hass.config_entries.flow.async_configure(
            fid, {"playstation_npsso": NPSSO}
        )
        assert done["reason"] == "reauth_successful"
        await hass.async_block_till_done()
    assert dict(entry.options) == {FLAG: True}


async def test_private_failures(
    hass: HomeAssistant, http: MagicMock, caplog: pytest.LogCaptureFixture
) -> None:
    redirect = login()[0]
    http.request.side_effect = [
        response(status=302, Location="https://invalid.example/?code=private"),
        aiohttp.ClientError(NPSSO),
        redirect,
        response({}),
        *login(""),
    ]
    assert await ps.async_login(hass, NPSSO) == "playstation_invalid_token"
    for _ in range(3):
        assert await ps.async_login(hass, NPSSO) == "playstation_cannot_connect"
    assert NPSSO not in caplog.text
    assert await ps.async_load_session(hass) is None


async def test_refresh(hass: HomeAssistant, http: MagicMock) -> None:
    old = session()
    old["expires"] = 0
    await ps._store(hass).async_save(old)
    client = ps._Client(hass, old)
    http.request.side_effect = [response(TOKENS), response({}), response({})]
    await asyncio.gather(client.request("/one"), client.request("/two"))
    assert http.request.call_count == 3
    assert http.request.call_args_list[0].kwargs["data"]["refresh_token"] == "renew"
    assert client.session == await ps.async_load_session(hass)
    assert client.session and client.session["refresh"] == "sample-renew"
    await ps.async_remove_session(hass)
    http.request.side_effect = [response(TOKENS)]
    with pytest.raises(ps.PlayStationError):
        await ps._Client(hass, old).request("/stale")
    assert await ps.async_load_session(hass) is None


async def test_chats_history_and_polling(hass: HomeAssistant, http: MagicMock) -> None:
    hub = MagicMock()
    module = ps.PlayStationModule(hass, hub, session())
    room = {
        **group(2, "room"),
        "groupType": 1,
        "groupName": {"value": "Team"},
        "groupIcon": {"resourceId": "image_1"},
        "notificationSetting": {"isMute": True},
        "isFavorite": True,
    }
    http.request.side_effect = [
        response({"groups": [group(1), room, group(3, "../no")]}),
        response(PNG),
        response({"messages": [message(2, "self"), message(1)], "previous": "1#1"}),
        response({"messages": [message(1), message(0)]}),
        response({"messages": [message(3), message(2), message(1)]}),
        response({"groups": [group(3), room]}),
        response({"groups": [group(4), group(5, "new")]}),
        response({"messages": [message(4), message(3)]}),
    ]
    await module.async_start()
    try:
        await hass.async_block_till_done()
        assert module.status == STATUS_CONNECTED
        assert module.capabilities == {"media_send"}
        assert hub.emit.call_count == 1
        team, dm = await module.async_list_chats(80)
        assert team["name"] == "Team" and team["kind"] == "group"
        assert team["muted"] and team["pinned"]
        assert dm["name"] == "Player" and dm["kind"] == "user" and dm["unread"] == 1
        assert (await module.async_chat_info("dm"))["kind"] == "direct"
        assert len((await module.async_chat_info("room"))["members"]) == 2
        assert await module.async_get_media("room", str(team["avatar_id"])) == (
            PNG,
            "image/png",
        )
        page = await module.async_get_messages("dm", 40, None)
        assert [m["id"] for m in page] == ["1:1", "1:2"]
        assert page[1]["out"] and not page[0]["out"]
        older = await module.async_get_messages("dm", 40, str(page[0]["cursor"]))
        assert [m["id"] for m in older] == ["1:0"]
        assert http.request.call_args.kwargs["params"]["before"] == "1#1"
        await module.async_poll_open_chat("dm")
        await module.async_poll_open_chat("dm")
        await module.async_mark_read("dm")
        await module._refresh()
        assert (await module.async_chat_info("dm"))["unread"] == 0
        await module._refresh()
        events = [
            c.args[0]["message"]["id"]
            for c in hub.emit.call_args_list
            if c.args[0]["type"] == "message"
        ]
        assert events == ["1:2", "1:3", "1:4", "1:5"]
        with pytest.raises(ps.PlayStationError):
            await module.async_get_messages("../no", 40, None)
    finally:
        await module.async_stop()
    assert module._task is None


async def test_send_and_media(hass: HomeAssistant, http: MagicMock) -> None:
    module = await connected(hass, http)
    ack = {"messageUid": "1#3", "createdTimestamp": "1700000000003"}
    photo = OutgoingMedia(JPEG, "sample.jpg", "image/jpeg", "photo")
    http.request.side_effect = [
        response(ack),
        response({"resourceId": "pic"}),
        response({**ack, "messageUid": "1#4"}),
        response(JPEG),
        response({"resourceId": "../invalid"}),
        response(PNG + b"x" * 1048576),
    ]
    sent = await module.async_send_text("dm", "text")
    assert sent["out"] and sent["text"] == "text"
    assert http.request.call_args.kwargs["json"] == {"messageType": 1, "body": "text"}
    assert http.request.call_args.args[1].endswith("/groups/dm/threads/dm/messages")
    image = await module.async_send_media("dm", photo, "")
    assert image["media"] == "photo" and image["id"] == "1:4"
    assert await module.async_get_media("dm", "1:4") == (JPEG, "image/jpeg")
    with pytest.raises(ps.PlayStationError):
        await module.async_send_media("dm", photo, "")
    with pytest.raises(ps.PlayStationError):
        await module.async_get_media("dm", "1:4")
    with pytest.raises(ps.PlayStationError):
        await module.async_get_media("dm", "missing")
    with pytest.raises(ps.PlayStationError):
        await module.async_send_media("dm", photo, "caption")
    with pytest.raises(ps.PlayStationError):
        await module.async_send_media(
            "dm", OutgoingMedia(b"bad", "bad", "image/jpeg", "photo"), ""
        )


@pytest.mark.parametrize(
    "answer",
    [
        TimeoutError(NPSSO),
        aiohttp.ClientPayloadError(NPSSO),
        response(status=502),
        response({}),
        response(None),
    ],
)
async def test_unclear_send(
    hass: HomeAssistant, http: MagicMock, answer: object
) -> None:
    module = await connected(hass, http)
    http.request.side_effect = [answer]
    with pytest.raises(MessengerSendUnconfirmedError) as err:
        await module.async_send_text("dm", "secret message")
    assert (
        err.value.__context__ is None
        and err.value.translation_key == "messenger_send_unconfirmed"
    )
    assert http.request.call_count == 2


async def test_backoff(hass: HomeAssistant, http: MagicMock) -> None:
    module = await connected(hass, http)
    http.request.side_effect = [
        response(status=429, **{"Retry-After": "120"}),
        response(status=503),
        response(status=403),
        response(status=401),
    ]
    with patch.object(ps, "monotonic", return_value=10) as clock:
        for _ in range(2):
            with pytest.raises(ps.PlayStationError):
                await module.async_get_messages("dm", 40, None)
        assert module._client.retry_at == 130 and http.request.call_count == 2
        clock.return_value = 130
        with pytest.raises(ps.PlayStationError):
            await module.async_get_messages("dm", 40, None)
        assert module._client.retry_at == 190
        clock.return_value = 190
        with pytest.raises(ps.PlayStationError):
            await module.async_send_text("dm", "example")
        assert module.status == STATUS_CONNECTED
        with pytest.raises(ps.PlayStationError):
            await module.async_get_messages("dm", 40, None)
        assert module.status == STATUS_UNAUTHORIZED
        with pytest.raises(ps.PlayStationError):
            await module._refresh()
        assert http.request.call_count == 5


async def test_startup_errors(hass: HomeAssistant, http: MagicMock) -> None:
    hub = MagicMock()
    module = ps.PlayStationModule(hass, hub, None)
    await module.async_start()
    assert module.status == STATUS_UNAUTHORIZED and not http.request.called
    module = ps.PlayStationModule(hass, hub, session())
    http.request.side_effect = [response({"groups": "invalid"})]
    await module.async_start()
    await hass.async_block_till_done()
    assert module.status == STATUS_ERROR
    await module.async_stop()


async def test_direct_chat_id(
    hass: HomeAssistant, http: MagicMock, caplog: pytest.LogCaptureFixture
) -> None:
    """PSN names direct chats with a tilde and a dot. Unusable IDs are reported."""
    direct = "~0123456789ABCDEF.FEDCBA9876543210"
    module = ps.PlayStationModule(hass, MagicMock(), session())
    module.status = ps.STATUS_STARTING
    bad = [group(1, cid) for cid in ("..", "a..b", "a/b", ".a", "a.", "a" * 256)]
    http.request.side_effect = [
        response({"groups": [group(1, direct), *bad]}),
        response({"messages": [message(1)]}),
        response({"messageUid": "1#2", "createdTimestamp": "1700000000002"}),
    ]
    await module._refresh()
    assert [chat["id"] for chat in await module.async_list_chats(80)] == [direct]
    assert "PlayStation chats with an unknown ID: 6" in caplog.text
    assert len(await module.async_get_messages(direct, 40, None)) == 1
    assert (await module.async_send_text(direct, "hi"))["out"]
    assert http.request.call_args.args[1].endswith(
        f"/groups/{direct}/threads/{direct}/messages"
    )


@pytest.mark.parametrize(
    ("reply", "problem"),
    [(response({}, 400), "HTTP 400"), (TimeoutError("private"), "TimeoutError")],
)
async def test_chat_list_failure_reason(
    hass: HomeAssistant,
    http: MagicMock,
    caplog: pytest.LogCaptureFixture,
    reply: MagicMock | TimeoutError,
    problem: str,
) -> None:
    """The card and the log name the reason, without any gateway data."""
    module = ps.PlayStationModule(hass, MagicMock(), session())
    http.request.side_effect = [reply]
    await module.async_start()
    await hass.async_block_till_done()
    assert module.as_dict()["error"] == problem
    assert f"PlayStation chat list failed: {problem}" in caplog.text
    assert "private" not in caplog.text
    # PSN rejects chat requests that do not name a language.
    headers = http.request.call_args.kwargs["headers"]
    assert headers["Accept-Language"] == "en-US"
    await module.async_stop()


async def test_open_poll_during_send_and_expiry(
    hass: HomeAssistant, http: MagicMock
) -> None:
    """A local send does not mask an incoming message or cause a second echo."""
    from custom_components.chatassistant import websocket_messenger as ws

    hub = MagicMock()
    module = ps.PlayStationModule(hass, hub, session())
    hub.modules = {ps.KEY: module}
    http.request.side_effect = [
        response({"groups": [group(1)]}),
        response(message(3, "self")),
        response({"messages": [message(3, "self"), message(2), message(1)]}),
        response({"groups": [group(1)]}),
        response(status=401),
    ]
    await module.async_start()
    await module.async_start()
    try:
        await hass.async_block_till_done()
        await module.async_send_text("dm", "sample 3")
        connection = MagicMock()
        connection.user.is_admin = True
        with patch.object(ws, "_hub", return_value=hub):
            ws.ws_messages(
                hass,
                connection,
                {
                    "id": 1,
                    "type": "chatassistant/messenger/messages",
                    "module": ps.KEY,
                    "chat_id": "dm",
                    "limit": 40,
                    "poll_open_chat": True,
                },
            )
            await hass.async_block_till_done()
            connection.send_result.assert_called_once_with(1, {"messages": []})
        events = [
            c.args[0]["message"]["id"]
            for c in hub.emit.call_args_list
            if c.args[0]["type"] == "message"
        ]
        assert events == ["1:2"]
        await module._refresh()
        assert (await module.async_chat_info("dm"))["last_message_id"] == "1:3"
        with pytest.raises(ps.PlayStationError):
            await module.async_get_messages("dm", 40, None)
        assert module.status == STATUS_UNAUTHORIZED
    finally:
        await module.async_stop()


async def test_unavailable_store_and_refused_refresh(
    hass: HomeAssistant, http: MagicMock
) -> None:
    module = await connected(hass, http)
    with patch.object(module._client, "request", side_effect=OSError("private")):
        with pytest.raises(ps.PlayStationError) as err:
            await module.async_get_messages("dm", 40, None)
        assert err.value.translation_key == "playstation_unavailable"
    old = session()
    old["expires"] = 0
    module = ps.PlayStationModule(hass, MagicMock(), old)
    http.request.side_effect = [response(status=400)]
    await module.async_start()
    await hass.async_block_till_done()
    assert module.status == STATUS_UNAUTHORIZED
    await module.async_stop()


async def test_malformed_and_unsupported_history(
    hass: HomeAssistant, http: MagicMock
) -> None:
    """Never use chat-supplied paths or fetch an unrecognized attachment."""
    module = await connected(hass, http)
    unsupported = {
        **message(2),
        "body": "",
        "messageType": 3,
        "messageDetail": {"imageMessageDetail": {"resourceId": "../elsewhere"}},
    }
    empty = {"groupId": "empty", "members": []}
    http.request.side_effect = [
        response({"messages": [unsupported, {"messageUid": "../unsafe"}, None]}),
        response({"messages": [message(0), message(3, "self")]}),
        response({"groups": [empty]}),
        response(status=302),
    ]
    page = await module.async_get_messages("dm", 40, None)
    assert len(page) == 1 and page[0]["media"] == "other"
    with pytest.raises(ps.PlayStationError):
        await module.async_get_media("dm", "1:2")
    await module.async_poll_open_chat("dm")
    assert (await module.async_chat_info("dm"))["last_message_id"] == "1:3"
    await module._refresh()
    assert (await module.async_chat_info("empty"))["unread"] == 0
    with pytest.raises(MessengerSendUnconfirmedError):
        await module.async_send_text("empty", "example")
