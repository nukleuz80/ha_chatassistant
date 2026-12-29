from __future__ import annotations

import asyncio
from collections.abc import Iterator
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.chatassistant.const import (
    CONF_MSG_FACEBOOK_ENABLED as FLAG,
    CONF_MSG_MATRIX_ENABLED,
    DOMAIN,
)
from custom_components.chatassistant.messenger import (
    MessengerHub,
    facebook as fb,
    matrix,
)
from custom_components.chatassistant.messenger.base import (
    STATUS_CONNECTED,
    OutgoingMedia,
)
from homeassistant.components.hassio import SupervisorError
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

# mautrix-meta v0.2612.0 / bridgev2 v0.34.0 provisioning v3.
PAIR = {"user_id": fb.USER, "access_token": "device"}
SESSION = {**PAIR, "homeserver": "http://local-meta:8099", "account": "42"}
COOKIES = {
    "facebook_xs": "secret-cookie",
    "facebook_c_user": "42",
    "facebook_datr": "test",
}
STEP = {"type": "cookies", "step_id": "fi.mau.meta.cookies", "login_id": "process"}
DONE = {"type": "complete", "complete": {"user_login_id": "42"}}
ROOM = "!unexpected+format:meta.local"
GHOST = "@facebook_2:meta.local"


def reply(data: object, status: int = 200) -> MagicMock:
    obj = MagicMock(status=status)
    obj.__aenter__.return_value = obj
    obj.json = AsyncMock(return_value=data)
    return obj


@pytest.fixture
def app(hass: HomeAssistant) -> Iterator[MagicMock]:
    hass.config.components.add("hassio")
    with (
        patch("homeassistant.components.hassio.get_supervisor_client") as supervisor,
        patch.object(matrix, "async_get_clientsession") as http,
    ):
        addons = supervisor.return_value.addons
        addons.list = AsyncMock(
            return_value=[MagicMock(url=fb.APP_URL, slug="local_meta", state="started")]
        )
        addons.write_addon_stdin = AsyncMock()
        client = http.return_value
        client.addons = addons
        client.request.side_effect = []
        yield client
        for request in client.request.call_args_list:
            assert not request.kwargs["allow_redirects"]
            assert "secret-cookie" not in request.args[1]


async def test_options(
    hass: HomeAssistant, app: MagicMock, caplog: pytest.LogCaptureFixture
) -> None:
    entry = MockConfigEntry(domain=DOMAIN, data={}, options={})
    entry.add_to_hass(hass)
    api = hass.config_entries.options

    async def open_form() -> str:
        fid = (await api.async_init(entry.entry_id))["flow_id"]
        menu = await api.async_configure(fid, {"next_step_id": "messengers"})
        assert "facebook" in menu["menu_options"]
        form = await api.async_configure(fid, {"next_step_id": "facebook"})
        assert form["data_schema"]({})[FLAG] == entry.options.get(FLAG, False)
        return fid

    fid = await open_form()
    app.request.side_effect = [reply(PAIR)]
    assert (await api.async_configure(fid, {FLAG: True}))["errors"][
        "base"
    ] == "facebook_fields"
    app.request.side_effect = [reply(PAIR), reply(STEP), reply(DONE)]
    with patch.object(hass.config_entries, "async_schedule_reload"):
        await api.async_configure(fid, {FLAG: True, **COOKIES})
    assert dict(entry.options) == {FLAG: True}
    assert not entry.data and await fb.async_load_session(hass) == SESSION
    assert app.request.call_args.args[1].endswith(
        "/login/step/process/fi.mau.meta.cookies/cookies"
    )
    assert app.request.call_args.kwargs["json"] == {
        "c_user": "42",
        "xs": "secret-cookie",
        "datr": "test",
    }
    assert "secret-cookie" not in caplog.text
    await api.async_configure(await open_form(), {FLAG: False})
    assert not entry.options[FLAG]
    app.request.side_effect = [reply(PAIR), reply(PAIR), reply({})]
    assert await fb.async_configure(hass, {}) is None
    with patch.object(hass.config_entries, "async_schedule_reload"):
        await api.async_configure(
            await open_form(), {FLAG: False, "facebook_forget": True}
        )
    assert app.request.call_args.args[1].endswith("/logout/all")
    assert not await fb.async_load_session(hass)


async def test_discovery(hass: HomeAssistant, app: MagicMock) -> None:
    app.request.side_effect = [reply({}), aiohttp.ClientConnectionError()]
    assert await fb.async_configure(hass, {}) == "facebook_missing"
    assert await fb.async_configure(hass, {}) == "facebook_missing"
    app.request.side_effect = [reply({}, 401), reply(PAIR)]
    assert await fb.async_configure(hass, {}) == "facebook_fields"
    app.request.side_effect = [reply({}, 403)]
    assert await fb.async_configure(hass, {}) == "facebook_login"
    app.addons.list.side_effect = [[], SupervisorError()]
    assert await fb.async_configure(hass, {}) == "facebook_missing"
    assert await fb.async_configure(hass, {}) == "facebook_missing"
    hass.config.components.remove("hassio")
    assert await fb.async_configure(hass, {}) == "facebook_missing"


async def test_login_errors(
    hass: HomeAssistant, app: MagicMock, caplog: pytest.LogCaptureFixture
) -> None:
    for result, error in [
        (
            reply(
                {"errcode": "FI.MAU.META_CHECKPOINT_ERROR", "error": "secret-cookie"},
                400,
            ),
            "facebook_checkpoint",
        ),
        (reply({"error": "secret-cookie"}, 403), "facebook_login"),
        (reply(STEP), "facebook_checkpoint"),
        (reply({}), "facebook_protocol"),
    ]:
        app.request.side_effect = [reply(PAIR), reply(STEP), result]
        assert await fb.async_configure(hass, COOKIES.copy()) == error
    app.request.side_effect = [reply(PAIR), reply({"type": "password"})]
    assert await fb.async_configure(hass, COOKIES.copy()) == "facebook_protocol"
    assert "secret-cookie" not in caplog.text and "HTTP 403" in caplog.text
    assert not await fb.async_load_session(hass)


async def test_reauth(hass: HomeAssistant, app: MagicMock) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=DOMAIN, data={}, options={FLAG: True}
    )
    entry.add_to_hass(hass)
    await fb._store(hass).async_save(SESSION)
    hub = MessengerHub(hass)
    app.request.side_effect = [reply({"logins": []})]
    await hub.async_start({FLAG: True}, entry=entry)
    await hass.async_block_till_done()
    assert hub.modules["facebook"].status == fb.STATUS_UNAUTHORIZED
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    await hub.async_stop()
    assert len(flows) == 1
    fid = flows[0]["flow_id"]
    app.request.side_effect = [reply(PAIR), reply(PAIR), reply(STEP), reply(DONE)]
    api = hass.config_entries.flow
    wrong = await api.async_configure(fid, {**COOKIES, "facebook_c_user": "7"})
    assert wrong["errors"]["base"] == "facebook_account"
    with patch.object(
        hass.config_entries, "async_reload", AsyncMock(return_value=True)
    ):
        done = await api.async_configure(fid, COOKIES.copy())
    assert done["reason"] == "reauth_successful"


async def test_status_logout(hass: HomeAssistant, app: MagicMock) -> None:
    module = fb.FacebookModule(hass, MagicMock(), {})
    assert not await module._before_sync()
    module = fb.FacebookModule(hass, MagicMock(), SESSION)
    app.request.side_effect = [
        reply({}),
        reply({"logins": [{"id": "42", "state": "bad"}]}),
    ]
    for _ in range(2):
        assert not await module._before_sync()
        assert module.error == "bridge_offline"
    for state, error in [
        (
            {"state_event": "BAD_CREDENTIALS", "error": "fb-checkpoint-required"},
            "checkpoint",
        ),
        ({"state_event": "LOGGED_OUT"}, "session_expired"),
        ({"state_event": "CONNECTING"}, None),
        ({"state_event": "UNKNOWN_ERROR"}, "bridge_offline"),
        ({"state_event": "CONNECTED"}, None),
    ]:
        app.request.side_effect = [reply({"logins": [{"id": "42", "state": state}]})]
        if await module._before_sync():
            assert state["state_event"] == "CONNECTED"
        else:
            assert module.error == error
    app.request.side_effect = [reply({}), reply(PAIR), reply({})]
    with pytest.raises(HomeAssistantError):
        await module.async_logout()
    await module.async_logout()


def portal(kind: str, receiver: str = "42") -> dict[str, object]:
    # bridgev2/portal.go getBridgeInfo and event/state.go BridgeEventContent
    return {
        "state": {
            "events": [
                {
                    "type": "m.bridge",
                    "state_key": "bridge",
                    "content": {
                        "bridgebot": fb.BOT,
                        "protocol": {"id": "facebookgo"},
                        "channel": {
                            "id": "opaque:thread",
                            "fi.mau.receiver": receiver,
                            "displayname": "Club",
                            "avatar_url": "mxc://meta.local/photo",
                        },
                        "com.beeper.room_type.v2": kind,
                    },
                },
                {"type": "m.room.create", "state_key": "", "content": {}},
                {
                    "type": "m.room.member",
                    "state_key": GHOST,
                    "content": {"displayname": "Member"},
                },
            ]
        },
        "unread_notifications": {"notification_count": 3},
    }


async def test_portals(hass: HomeAssistant, caplog: pytest.LogCaptureFixture) -> None:
    hub = MagicMock()
    hub.is_deleted.return_value = False
    module = fb.FacebookModule(hass, hub, SESSION)
    module.status = STATUS_CONNECTED
    normal = matrix.MatrixModule(hass, hub, SESSION)
    assert normal.key == "matrix" and module.key == "facebook"
    assert not module.can_new_chat and module.capabilities == {"media_send"}
    request = AsyncMock(return_value={"m.upload.size": 12345})
    module._client.request = request
    module._management = "!manage"
    await module._prepare_sync({})
    batch = {
        "rooms": {
            "invite": {
                "!new": {
                    "invite_state": {
                        "events": [
                            {
                                "sender": fb.BOT,
                                "state_key": fb.USER,
                                "content": {"membership": "invite"},
                            }
                        ]
                    }
                }
            },
            "join": {
                ROOM: portal("group_dm"),
                "!direct": portal("dm"),
                "!manage": portal("dm"),
                "!space": portal("space"),
                "!other": {},
                "!old": portal("group_dm", "99"),
            },
        }
    }
    await module._prepare_sync(batch)
    module._apply_sync(batch, False)
    assert "/join/" in request.call_args.args[1]
    # Unknown rooms leave one warning without an ID, spaces and management do not.
    await module._prepare_sync({"rooms": {"join": {"!other": {}, "!manage": {}}}})
    assert caplog.text.count("Facebook chat skipped") == 2
    assert "!other" not in caplog.text and "!old" not in caplog.text
    chats = await module.async_list_chats(10)
    assert len(chats) == 2 and not normal._rooms
    assert chats[0]["name"] == "Club" and chats[0]["unread"] == 3
    assert chats[0]["avatar_id"].startswith("avatar-")
    assert [c["kind"] for c in chats] == ["group", "user"]
    event = {
        "type": "m.room.message",
        "sender": GHOST,
        "event_id": "$img",
        "origin_server_ts": 123,
        "content": {
            "msgtype": "m.image",
            "url": "mxc://meta.local/pic",
            "body": "image.jpg",
        },
    }
    hidden = {**event, "sender": fb.BOT}
    delta = {"rooms": {"join": {ROOM: {"timeline": {"events": [event, hidden]}}}}}
    await module._prepare_sync(delta)
    module._apply_sync(delta, True)
    message = hub.emit.call_args.args[0]["message"]
    assert message["module"] == "facebook" and message["sender"] == "Member"
    assert GHOST not in repr(message) and module._sender_name(None, GHOST) == "Facebook"
    request.side_effect = [
        {"chunk": [event, hidden]},
        {"event_id": "$out"},
        {"content_uri": "mxc://meta.local/pic"},
        {"event_id": "$sent"},
        (b"image", "image/png"),
        {},
    ]
    history = await module.async_get_messages(ROOM, 10, None)
    assert len(history) == 1 and history[0]["id"] == "$img"
    assert (await module.async_send_text(ROOM, "hello"))["module"] == "facebook"
    photo = OutgoingMedia(b"image", "image.png", "image/png", "photo")
    assert (await module.async_send_media(ROOM, photo, ""))["out"]
    assert await module.async_get_media(ROOM, "$img") == (b"image", "image/png")
    assert module._message({**event, "sender": "@facebook_42:meta.local"}, ROOM).out
    await module.async_mark_read(ROOM)
    assert module._rooms[ROOM].unread == 0
    with pytest.raises(HomeAssistantError):
        await module.async_send_media(
            ROOM, OutgoingMedia(b"x", "a", "audio/ogg", "audio"), ""
        )
    with pytest.raises(HomeAssistantError):
        await module.async_get_messages("!manage", 1, None)


async def test_parallel_sync(hass: HomeAssistant) -> None:
    """Both listeners may see the same room ID without sharing state or sessions."""
    normal = {
        "homeserver": "https://matrix.example.org",
        "user_id": "@user:example.org",
        "access_token": "ordinary",
    }
    await matrix.async_save_session(hass, normal)
    await fb._store(hass).async_save(SESSION)
    hub = MessengerHub(hass)
    flags = {CONF_MSG_MATRIX_ENABLED: True}
    with patch.object(matrix.MatrixClient, "request", autospec=True) as request:

        async def fake(
            client: matrix.MatrixClient, method: str, path: str, **kwargs: object
        ) -> dict[str, object]:
            if path == "/whoami":
                assert client.token == "device"
                return {"logins": [{"id": "42", "state": {"state_event": "CONNECTED"}}]}
            if path.endswith("/config"):
                return {"m.upload.size": 4096}
            assert path.endswith("/sync")
            params = kwargs["params"]
            if isinstance(params, dict) and params.get("since"):
                await asyncio.Event().wait()
            if client.token == "ordinary":
                room = {
                    "state": {
                        "events": [
                            {"type": "m.room.name", "content": {"name": "Matrix room"}}
                        ]
                    }
                }
            else:
                room = portal("dm")
            return {"next_batch": "next", "rooms": {"join": {ROOM: room}}}

        request.side_effect = fake
        try:
            await hub.async_start(flags)
            await hass.async_block_till_done()
            assert set(hub.modules) == {"matrix"}
            await hub.async_start({**flags, FLAG: True})
            await hass.async_block_till_done()
            for key, name in (("facebook", "Club"), ("matrix", "Matrix room")):
                mod = hub.modules[key]
                assert mod.status == STATUS_CONNECTED
                chats = await mod.async_list_chats(10)
                assert [(c["module"], c["name"]) for c in chats] == [(key, name)]
        finally:
            await hub.async_stop()
    assert await matrix.async_load_session(hass) == normal
    assert await fb.async_load_session(hass) == SESSION
