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
    STATUS_STARTING,
    OutgoingMedia,
)
from homeassistant.components.hassio import SupervisorError
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.setup import async_setup_component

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
        (reply({"errcode": "FI.MAU.META_CONSENT_ERROR"}, 400), "facebook_checkpoint"),
        (reply({"type": "complete"}), "facebook_protocol"),
        (reply({**DONE, "complete": {"user_login_id": "7"}}), "facebook_account"),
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
    empty = await api.async_configure(fid, dict.fromkeys(fb.FIELDS, " "))
    assert empty["errors"]["base"] == "facebook_fields"
    wrong = await api.async_configure(fid, {**COOKIES, "facebook_c_user": "7"})
    assert wrong["errors"]["base"] == "facebook_account"
    with patch.object(
        hass.config_entries, "async_reload", AsyncMock(return_value=True)
    ):
        done = await api.async_configure(fid, COOKIES.copy())
    assert done["reason"] == "reauth_successful"


async def test_disabled_during_repair(hass: HomeAssistant, app: MagicMock) -> None:
    """A pending repair must not sign in after the module was disabled."""
    entry = MockConfigEntry(domain=DOMAIN, unique_id=DOMAIN, options={FLAG: True})
    entry.add_to_hass(hass)
    entry.async_start_reauth(hass, context={"module": "facebook"})
    await hass.async_block_till_done()
    api = hass.config_entries.flow
    fid = api.async_progress_by_handler(DOMAIN)[0]["flow_id"]
    hass.config_entries.async_update_entry(entry, options={FLAG: False})
    result = await api.async_configure(fid, COOKIES.copy())
    assert result["reason"] == "facebook_disabled"
    app.request.assert_not_called()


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
        (
            {"state_event": "BAD_CREDENTIALS", "error": "fb-challenge-required"},
            "checkpoint",
        ),
        (
            {"state_event": "BAD_CREDENTIALS", "error": "fb-consent-required"},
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
    module._since = "previous"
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
    own = {**event, "sender": "@facebook_42:meta.local", "event_id": "$own"}
    other_device = {"rooms": {"join": {ROOM: {"timeline": {"events": [own]}}}}}
    await module._prepare_sync(other_device)
    module._apply_sync(other_device, True)
    sent = hub.emit.call_args.args[0]
    assert sent["message"]["out"] and sent["chat"]["last_out"]
    assert "@facebook_" not in repr(sent)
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


async def test_invalid_portal_state(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """A malformed or reassigned portal revokes access without losing its siblings."""
    module = fb.FacebookModule(hass, MagicMock(), SESSION)
    module.status = STATUS_CONNECTED
    for content, reason in [
        (None, "unknown bridge"),
        ({"bridgebot": fb.BOT, "protocol": None}, "unknown protocol"),
        (
            {"bridgebot": fb.BOT, "protocol": {"id": "facebookgo"}, "channel": None},
            "unmatched account",
        ),
    ]:
        data = {"rooms": {"join": {ROOM: portal("dm")}}}
        await module._prepare_sync(data)
        module._apply_sync(data, False)
        module._since = "previous"
        assert ROOM in module._rooms
        marker = {"type": "m.bridge", "state_key": "bridge", "content": content}
        joined = {ROOM: {"timeline": {"events": [marker]}}, "!ok": portal("group_dm")}
        await module._prepare_sync({"rooms": {"join": joined}})
        assert set(joined) == {"!ok"}
        assert reason in caplog.text and ROOM not in caplog.text
        with pytest.raises(HomeAssistantError):
            await module.async_send_text(ROOM, "test")


async def test_stale_invitation(hass: HomeAssistant, app: MagicMock) -> None:
    module = fb.FacebookModule(hass, MagicMock(), SESSION)
    invite = {
        "state_key": fb.USER,
        "sender": fb.BOT,
        "content": {"membership": "invite"},
    }
    invitations = {"!stale": {"invite_state": {"events": [invite]}}}
    app.request.side_effect = [reply({}, 403), reply({}, 503)]
    data = {"rooms": {"invite": invitations, "join": {ROOM: portal("dm")}}}
    await module._prepare_sync(data)
    module._apply_sync(data, False)
    assert ROOM in module._rooms
    with pytest.raises(matrix.MatrixApiError):
        await module._prepare_sync({"rooms": {"invite": invitations}})


async def test_missing_app(
    hass: HomeAssistant, app: MagicMock, caplog: pytest.LogCaptureFixture
) -> None:
    """An unavailable app is distinct from expired credentials."""
    hub = MessengerHub(hass)
    await fb._store(hass).async_save(SESSION)
    app.request.side_effect = [aiohttp.ClientConnectionError("secret-cookie")]
    try:
        await hub.async_start({FLAG: True})
        await hass.async_block_till_done()
        mod = hub.modules["facebook"]
        assert mod.error == "app_missing" and mod.status == fb.STATUS_ERROR
        assert "secret-cookie" not in caplog.text
    finally:
        await hub.async_stop()


@pytest.mark.parametrize("stage", [0, 1, 2], ids=["pair", "start", "cookies"])
async def test_logout_during_repair(
    hass: HomeAssistant, app: MagicMock, stage: int
) -> None:
    """A delayed repair response cannot restore an explicitly removed session."""
    entry = MockConfigEntry(domain=DOMAIN, unique_id=DOMAIN, options={FLAG: True})
    entry.add_to_hass(hass)
    await fb._store(hass).async_save(SESSION)
    entry.async_start_reauth(hass, context={"module": "facebook"})
    await hass.async_block_till_done()
    api = hass.config_entries.flow
    fid = api.async_progress_by_handler(DOMAIN)[0]["flow_id"]
    options = hass.config_entries.options
    oid = (await options.async_init(entry.entry_id))["flow_id"]
    await options.async_configure(oid, {"next_step_id": "messengers"})
    await options.async_configure(oid, {"next_step_id": "facebook"})
    waiting, resume = asyncio.Event(), asyncio.Event()

    responses = [PAIR, STEP, DONE]

    async def delayed_response(**kwargs: object) -> object:
        waiting.set()
        await resume.wait()
        return responses[stage]

    pending = reply({})
    pending.json.side_effect = delayed_response
    app.request.side_effect = [
        *(reply(data) for data in responses[:stage]),
        pending,
        reply(PAIR),
        reply({}),
    ]
    with patch.object(hass.config_entries, "async_schedule_reload"):
        task = asyncio.create_task(api.async_configure(fid, COOKIES.copy()))
        try:
            async with asyncio.timeout(5):
                await waiting.wait()
                await options.async_configure(
                    oid, {FLAG: False, "facebook_forget": True}
                )
        finally:
            resume.set()
            result = await task
    assert result["reason"] == "facebook_disabled"
    assert not entry.options[FLAG] and not await fb.async_load_session(hass)
    assert app.request.call_count == 3 + stage
    assert app.request.call_args.args[1].endswith("/logout/all")


async def connected_portal(hass: HomeAssistant) -> fb.FacebookModule:
    hub = MagicMock()
    hub.is_deleted.return_value = False
    module = fb.FacebookModule(hass, hub, SESSION)
    module.status = STATUS_CONNECTED
    data = {"rooms": {"join": {ROOM: portal("dm")}}}
    await module._prepare_sync(data)
    module._apply_sync(data, False)
    module._since = "previous"
    return module


def message(sender: str = GHOST, kind: str = "m.text") -> dict[str, object]:
    return {
        "type": "m.room.message",
        "event_id": "$original",
        "sender": sender,
        "origin_server_ts": 1000,
        "content": {"msgtype": kind, "body": "before"},
    }


@pytest.mark.parametrize("before", [None, "ev:$original"])
async def test_late_history_after_revocation(
    hass: HomeAssistant, before: str | None
) -> None:
    module = await connected_portal(hass)

    async def delayed(*args: object, **kwargs: object) -> dict[str, object]:
        await module._prepare_sync({"rooms": {"join": {ROOM: portal("dm", "99")}}})
        return {"chunk": [message()], "event": message()}

    request = AsyncMock(side_effect=delayed)
    module._client.request = request
    with pytest.raises(HomeAssistantError):
        await module.async_get_messages(ROOM, 10, before)
    assert ROOM not in module._rooms and not module._events
    with pytest.raises(HomeAssistantError):
        await module.async_send_text(ROOM, "blocked")
    request.assert_awaited_once()


@pytest.mark.parametrize("stop_at", ["config", "upload", "retry"])
async def test_stop_during_send(hass: HomeAssistant, stop_at: str) -> None:
    module = await connected_portal(hass)

    async def request(method: str, path: str, **kwargs: object) -> dict[str, object]:
        if path.endswith("/config"):
            if stop_at == "config":
                await module.async_stop()
            return {"m.upload.size": 4096}
        if path.endswith("/upload") and stop_at == "upload":
            await module.async_stop()
            return {"content_uri": "mxc://meta.local/pic"}
        if method == "PUT" and stop_at == "retry" and not module._stopping:
            await module.async_stop()
            raise matrix.MessengerSendUnconfirmedError()
        pytest.fail("A stopped module issued another request")

    module._client.request = AsyncMock(side_effect=request)
    with pytest.raises(fb.MessengerError):
        if stop_at == "retry":
            await module.async_send_text(ROOM, "test")
        else:
            photo = OutgoingMedia(b"image", "image.png", "image/png", "photo")
            await module.async_send_media(ROOM, photo, "caption")


async def sync_events(module: fb.FacebookModule, *events: object) -> None:
    data = {"rooms": {"join": {ROOM: {"timeline": {"events": list(events)}}}}}
    await module._prepare_sync(data)
    module._apply_sync(data, True)


async def test_own_edits(hass: HomeAssistant) -> None:
    module = await connected_portal(hass)
    original = message("@facebook_42:meta.local")
    edit = {
        **original,
        "event_id": "$edit",
        "origin_server_ts": 2000,
        "content": {
            "msgtype": "m.text",
            "body": "* after",
            "m.new_content": {"msgtype": "m.text", "body": "after"},
            "m.relates_to": {"rel_type": "m.replace", "event_id": "$original"},
        },
    }
    await sync_events(module, original)
    await sync_events(module, {**edit, "sender": GHOST, "event_id": "$foreign"})
    module._hub.emit_edit.assert_not_called()
    await sync_events(module, edit)
    module._hub.emit_edit.assert_called_once()
    assert module._hub.emit_edit.call_args.args[3] == "after"
    fresh = await connected_portal(hass)
    fresh._client.request = AsyncMock(return_value={"chunk": [edit, original]})
    history = await fresh.async_get_messages(ROOM, 10, None)
    assert len(history) == 1 and history[0]["out"] and history[0]["text"] == "after"


async def test_bot_redaction(hass: HomeAssistant) -> None:
    module = await connected_portal(hass)
    await sync_events(module, message())
    await sync_events(
        module,
        message(fb.BOT),
        {"type": "m.room.redaction", "sender": fb.BOT, "redacts": "$original"},
    )
    module._hub.emit.assert_called_once()
    module._hub.emit_deleted.assert_called_once()
    assert module._hub.emit_deleted.call_args.args[:3] == (
        "facebook",
        ROOM,
        "$original",
    )


async def test_read_marker_for_hidden_video(hass: HomeAssistant) -> None:
    module = await connected_portal(hass)
    await sync_events(module, {**message(kind="m.video"), "event_id": "$video"})
    request = AsyncMock(side_effect=[{"chunk": [message()]}, {}])
    module._client.request = request
    assert len(await module.async_get_messages(ROOM, 10, None)) == 1
    assert module._rooms[ROOM].last_event is None
    await module.async_mark_read(ROOM)
    assert request.call_args.args[1].endswith("/read_markers")
    assert request.call_args.kwargs["json_body"] == {
        "m.read": "$video",
        "m.fully_read": "$video",
    }
    assert not module._rooms[ROOM].unread


@pytest.mark.parametrize(
    "damaged",
    [
        None,
        {"join": []},
        {"join": {ROOM: None}},
        {"invite": {"!invalid": {"invite_state": {"events": 1}}}},
        {"join": {ROOM: {"state": None}}},
        {"join": {ROOM: {"timeline": []}}},
        {"join": {ROOM: {"timeline": {"events": [{**message(), "content": [1]}]}}}},
    ],
)
async def test_malformed_sync(hass: HomeAssistant, damaged: object) -> None:
    """Retry a damaged batch with the previous cursor and keep syncing."""
    module = await connected_portal(hass)
    module._since = "previous"
    valid = portal("dm")
    valid["timeline"] = {"events": [None, message()]}
    rooms = {
        "invite": {"!invalid": {"invite_state": {"events": [None]}}},
        "join": {ROOM: {"state": {"events": [None]}}, "!ok": valid},
    }
    online = {"logins": [{"id": "42", "state": {"state_event": "CONNECTED"}}]}
    request = AsyncMock(
        side_effect=[
            online,
            {"next_batch": "bad", "rooms": damaged},
            online,
            {"next_batch": "good", "rooms": rooms},
            asyncio.CancelledError(),
        ]
    )
    module._client.request = request
    with (
        patch.object(matrix.asyncio, "sleep", new_callable=AsyncMock) as sleep,
        pytest.raises(asyncio.CancelledError),
    ):
        await module._run()
    sleep.assert_awaited_once_with(2)
    assert request.await_args_list[3].kwargs["params"]["since"] == "previous"
    assert "$original" in module._events
    assert module._since == "good" and module.status == STATUS_CONNECTED
    assert "!ok" in module._rooms


async def test_initial_sync_burst_and_429_retry_unupdated_app(
    hass: HomeAssistant,
) -> None:
    """Burst >10 invites with 429 waits retry_after_ms and keeps loading status."""
    from custom_components.chatassistant.messenger.base import STATUS_STARTING

    module = await connected_portal(hass)
    module._since = None
    module.status = STATUS_STARTING
    invites = {
        f"!inv{i}:meta.local": {
            "invite_state": {
                "events": [
                    {
                        "type": "m.room.member",
                        "state_key": fb.USER,
                        "sender": fb.BOT,
                        "content": {"membership": "invite"},
                    }
                ]
            }
        }
        for i in range(12)
    }
    online = {"logins": [{"id": "42", "state": {"state_event": "CONNECTED"}}]}
    sync_data = {
        "next_batch": "batch_1",
        "rooms": {"invite": invites, "join": {}, "leave": {}},
    }
    seen_statuses: list[tuple[str, str | None]] = []

    join_calls = 0

    async def fake_request(method: str, path: str, **kwargs):
        nonlocal join_calls
        if path == "/whoami":
            return online
        if path == "/_matrix/client/v3/sync":
            if not kwargs.get("params", {}).get("since"):
                return sync_data
            raise asyncio.CancelledError
        if path.startswith("/_matrix/client/v3/join/"):
            join_calls += 1
            if join_calls == 11:
                seen_statuses.append((module.status, module.error))
                raise matrix.MatrixApiError(
                    429, "M_LIMIT_EXCEEDED", "", retry_after_ms=1500
                )
            return {"room_id": path.rsplit("/", 1)[-1]}
        return {}

    module._client.request = AsyncMock(side_effect=fake_request)
    with (
        patch.object(fb.asyncio, "sleep", new_callable=AsyncMock) as sleep,
        pytest.raises(asyncio.CancelledError),
    ):
        await module._run()

    sleep.assert_awaited_once_with(1.5)
    assert join_calls == 13
    assert seen_statuses == [(STATUS_STARTING, "loading_chats")]
    assert module._since == "batch_1"
    assert module.status == STATUS_CONNECTED


async def test_unload_during_429_wait_keeps_sync_cursor(hass: HomeAssistant) -> None:
    """Stopping/unloading during a 429 wait must not advance the sync cursor."""
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(domain=DOMAIN, unique_id=DOMAIN, options={FLAG: True})
    entry.add_to_hass(hass)
    await fb._store(hass).async_save(SESSION)
    invite = {
        "state_key": fb.USER,
        "sender": fb.BOT,
        "content": {"membership": "invite"},
    }
    waiting = asyncio.Event()
    resumed = asyncio.Event()

    async def request(method: str, path: str, **kwargs: object) -> dict[str, object]:
        if path == "/whoami":
            return {"logins": [{"id": "42", "state": {"state_event": "CONNECTED"}}]}
        if path.endswith("/sync"):
            params = kwargs["params"]
            assert isinstance(params, dict)
            if params.get("since"):
                resumed.set()
                await asyncio.Event().wait()
            if waiting.is_set():
                return {"next_batch": "fresh", "rooms": {}}
            return {
                "next_batch": "lost",
                "rooms": {
                    "join": {ROOM: portal("dm")},
                    "invite": {"!room": {"invite_state": {"events": [invite]}}},
                },
            }
        if "/join/" in path:
            waiting.set()
            raise matrix.MatrixApiError(
                429, "M_LIMIT_EXCEEDED", "", retry_after_ms=30000
            )
        return {}

    with patch.object(matrix.MatrixClient, "request", side_effect=request):
        assert await hass.config_entries.async_setup(entry.entry_id)
        try:
            await asyncio.wait_for(waiting.wait(), 2)
            hub = entry.runtime_data.messenger_hub
            old = hub.modules["facebook"]
            assert isinstance(old, fb.FacebookModule)
            assert ROOM not in old._rooms
            assert await hass.config_entries.async_reload(entry.entry_id)
            await asyncio.wait_for(resumed.wait(), 2)
            assert old._since is None and old._task is None
            fresh = hub.modules["facebook"]
            assert isinstance(fresh, fb.FacebookModule) and fresh is not old
            assert fresh._since == "fresh" and not fresh._rooms
        finally:
            assert await hass.config_entries.async_unload(entry.entry_id)
        assert fresh._task is None


def test_gateway_configure_updates_existing_homeserver(tmp_path, monkeypatch) -> None:
    """Existing addon/meta installations get raised Synapse rate limits."""
    import importlib.util
    import json
    from pathlib import Path

    gateway_path = Path(__file__).resolve().parents[2] / "addon" / "meta" / "gateway.py"
    spec = importlib.util.spec_from_file_location("meta_gateway_test", gateway_path)
    assert spec and spec.loader
    gateway = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gateway)

    monkeypatch.chdir(tmp_path)
    (tmp_path / "homeserver.yaml").write_text(
        json.dumps({"server_name": "meta.local", "registration_shared_secret": "x"})
    )
    gateway.configure()
    updated = json.loads((tmp_path / "homeserver.yaml").read_text())
    assert updated["server_name"] == "meta.local"
    assert updated["rc_joins"]["local"]["burst_count"] == 1000
    assert updated["rc_message"]["burst_count"] == 1000
    assert updated["rc_login"]["address"]["burst_count"] == 1000
    assert "failed_attempts" not in updated["rc_login"]
    updated["rc_login"]["failed_attempts"] = {"burst_count": 1}
    updated["rc_joins"]["per_room"] = {"burst_count": 22}
    del updated["rc_joins"]["remote"]
    gateway.save("homeserver.yaml", updated)
    gateway.configure()
    updated = json.loads((tmp_path / "homeserver.yaml").read_text())
    assert updated["rc_login"]["failed_attempts"] == {"burst_count": 1}
    assert updated["rc_joins"]["per_room"] == {"burst_count": 22}
    assert updated["rc_joins"]["remote"]["burst_count"] == 1000


async def test_revocations_and_leaves_applied_before_throttled_join(
    hass: HomeAssistant,
) -> None:
    """Revoked or left portals are dropped before waiting on a throttled join."""
    module = await connected_portal(hass)
    module._rooms["!left:meta.local"] = matrix._Room()
    assert ROOM in module._rooms

    rooms_during_wait: dict[str, bool] = {}

    async def fake_request(method: str, path: str, **kwargs):
        if path.startswith("/_matrix/client/v3/join/"):
            rooms_during_wait["revoked"] = ROOM in module._rooms
            rooms_during_wait["left"] = "!left:meta.local" in module._rooms
            raise matrix.MatrixApiError(429, "M_LIMIT_EXCEEDED", "", retry_after_ms=500)
        return {}

    module._client.request = AsyncMock(side_effect=fake_request)
    moved_portal = portal("dm")
    moved_portal["state"]["events"][0]["content"]["channel"]["fi.mau.receiver"] = "other"
    data = {
        "next_batch": "b2",
        "rooms": {
            "invite": {
                "!inv0:meta.local": {
                    "invite_state": {
                        "events": [
                            {
                                "type": "m.room.member",
                                "state_key": fb.USER,
                                "sender": fb.BOT,
                                "content": {"membership": "invite"},
                            }
                        ]
                    }
                }
            },
            "join": {ROOM: moved_portal},
            "leave": {"!left:meta.local": {}},
        },
    }
    with (
        patch.object(fb.asyncio, "sleep", side_effect=asyncio.CancelledError),
        pytest.raises(asyncio.CancelledError),
    ):
        await module._prepare_sync(data)

    assert rooms_during_wait == {"revoked": False, "left": False}


async def test_429_switches_from_error_app_missing_to_loading_chats(
    hass: HomeAssistant,
) -> None:
    """Initial and subsequent imports switch from error/app_missing to loading_chats."""
    from custom_components.chatassistant.messenger.base import STATUS_ERROR

    module = await connected_portal(hass)
    for cursor in (None, "s_later"):
        module._since = cursor
        module._set_status(STATUS_ERROR, "app_missing")
        await module._prepare_sync({"rooms": {"invite": {}, "join": {}, "leave": {}}})
        assert module.status == STATUS_STARTING
        assert module.error == "loading_chats"


async def test_429_retries_log_debug_only_and_final_failure_warns_once(
    hass: HomeAssistant, caplog
) -> None:
    """Handled 429 retries log at debug; permanent throttling warns once."""
    import logging

    module = await connected_portal(hass)
    module._client.request = AsyncMock(
        side_effect=matrix.MatrixApiError(429, "M_LIMIT_EXCEEDED", "", retry_after_ms=200)
    )
    with (
        caplog.at_level(logging.WARNING, logger="custom_components.chatassistant.messenger"),
        patch.object(fb.asyncio, "sleep", new_callable=AsyncMock),
    ):
        for _ in range(2):
            with pytest.raises(matrix.MatrixApiError):
                await module._join_invite_with_retry("!inv0:meta.local")

    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1
    assert "HTTP 429" in warnings[0].getMessage()


@pytest.mark.parametrize(
    ("retry", "expected"), [(float("inf"), None), (10**400, 300_000)]
)
async def test_extreme_retry_after_ms_does_not_hide_401(
    hass: HomeAssistant, retry: float, expected: int | None
) -> None:
    """An extreme retry_after_ms must not raise OverflowError and hide 401."""
    fake_resp = MagicMock(status=401)
    fake_resp.__aenter__ = AsyncMock(return_value=fake_resp)
    fake_resp.__aexit__ = AsyncMock(return_value=False)
    fake_resp.json = AsyncMock(
        return_value={"errcode": "M_UNKNOWN_TOKEN", "retry_after_ms": retry}
    )
    session = MagicMock()
    session.request = MagicMock(return_value=fake_resp)
    client = matrix.MatrixClient(hass, "https://example.org")
    client.local_bridge = True
    with (
        patch.object(matrix, "async_get_clientsession", return_value=session),
        pytest.raises(matrix.MatrixApiError) as err_info,
    ):
        await client.request("POST", "/_matrix/client/v3/join/!r:meta.local")

    assert err_info.value.status == 401
    assert err_info.value.errcode == "M_UNKNOWN_TOKEN"
    assert err_info.value.retry_after_ms == expected


async def test_failed_first_import_does_not_keep_gone_rooms(
    hass: HomeAssistant,
) -> None:
    """A failed first import must not retain rooms that disappear before retry."""
    module = fb.FacebookModule(hass, MagicMock(), SESSION)
    module._since = None
    module._client.request = AsyncMock(
        side_effect=matrix.MatrixApiError(429, "M_LIMIT_EXCEEDED", "")
    )
    invite = {
        "state_key": fb.USER,
        "sender": fb.BOT,
        "content": {"membership": "invite"},
    }
    data = {
        "rooms": {
            "join": {"!gone:meta.local": portal("dm")},
            "invite": {"!inv:meta.local": {"invite_state": {"events": [invite]}}},
            "leave": {},
        }
    }
    with (
        patch.object(fb.asyncio, "sleep", new_callable=AsyncMock),
        pytest.raises(matrix.MatrixApiError),
    ):
        await module._prepare_sync(data)

    assert "!gone:meta.local" not in module._rooms


async def test_mark_read_waits_for_room_processing(hass: HomeAssistant) -> None:
    """read_event_id is updated only when the room is processed, not while throttled."""
    module = await connected_portal(hass)
    module._rooms[ROOM].read_event_id = "$old"
    entered = asyncio.Event()
    release = asyncio.Event()

    sent = []

    async def slow_join(method: str, path: str, **kwargs):
        if path.endswith("/messages"):
            return {"chunk": []}
        if path.endswith("/read_markers"):
            sent.append(kwargs["json_body"]["m.read"])
            return {}
        entered.set()
        await release.wait()
        return {}

    module._client.request = AsyncMock(side_effect=slow_join)
    invite = {
        "state_key": fb.USER,
        "sender": fb.BOT,
        "content": {"membership": "invite"},
    }
    msg = {
        "type": "m.room.message",
        "sender": GHOST,
        "event_id": "$new",
        "origin_server_ts": 200,
        "content": {"msgtype": "m.text", "body": "hello"},
    }
    data = {
        "rooms": {
            "join": {ROOM: {"timeline": {"events": [msg]}}},
            "invite": {"!inv:meta.local": {"invite_state": {"events": [invite]}}},
            "leave": {},
        }
    }
    task = asyncio.create_task(module._prepare_sync(data))
    try:
        await asyncio.wait_for(entered.wait(), 2)
        assert module._rooms[ROOM].read_event_id == "$old"
        assert await module.async_get_messages(ROOM, 10, "older") == []
        await module.async_mark_read(ROOM)
    finally:
        release.set()
        await task
    assert sent == ["$old"]
    assert module._rooms[ROOM].read_event_id == "$old"
    module._apply_sync(data, True)
    assert module._rooms[ROOM].read_event_id == "$new"


@pytest.mark.parametrize("during_apply", [True, False])
async def test_retry_requires_fresh_portal(
    hass: HomeAssistant, during_apply: bool
) -> None:
    """Neither preparation nor application failures can authorize a later import."""
    module = fb.FacebookModule(hass, MagicMock(), SESSION)
    broken = (
        {**portal("dm"), "summary": {"m.joined_member_count": "invalid"}}
        if during_apply
        else {"state": None}
    )
    retry = {} if during_apply else {ROOM: {"timeline": {"events": [message()]}}}
    online = {"logins": [{"id": "42", "state": {"state_event": "CONNECTED"}}]}
    module._client.request = AsyncMock(
        side_effect=[
            online,
            {
                "next_batch": "bad",
                "rooms": {"join": {ROOM: portal("dm"), "!bad": broken}},
            },
            online,
            {"next_batch": "good", "rooms": {"join": retry}},
            asyncio.CancelledError(),
        ]
    )
    with (
        patch.object(matrix.asyncio, "sleep", new_callable=AsyncMock) as sleep,
        pytest.raises(asyncio.CancelledError),
    ):
        await module._run()
    sleep.assert_awaited_once_with(2)
    assert module._since == "good"
    module._client.request = AsyncMock(return_value={})
    assert await module.async_list_chats(10) == []
    with pytest.raises(HomeAssistantError):
        await module.async_send_text(ROOM, "test")


@pytest.mark.parametrize("first_status", [200, 403])
async def test_throttled_batch_warns_once(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture, first_status: int
) -> None:
    module = await connected_portal(hass)
    event = {
        "state_key": fb.USER,
        "sender": fb.BOT,
        "content": {"membership": "invite"},
    }
    invite = {"invite_state": {"events": [event]}}

    async def request(method: str, path: str, **kwargs: object) -> dict[str, object]:
        if path.endswith("first"):
            if first_status == 200:
                return {}
            raise matrix.MatrixApiError(first_status, "", "")
        raise matrix.MatrixApiError(429, "", "")

    module._client.request = AsyncMock(side_effect=request)
    with patch.object(fb.asyncio, "sleep", new_callable=AsyncMock):
        for _ in range(2):
            invites = {"!first": invite, "!slow": invite}
            with pytest.raises(matrix.MatrixApiError):
                await module._prepare_sync({"rooms": {"invite": invites}})
        assert caplog.text.count("HTTP 429") == 1
        await module._prepare_sync({})
        with pytest.raises(matrix.MatrixApiError):
            await module._prepare_sync({"rooms": {"invite": {"!slow": invite}}})
        assert caplog.text.count("HTTP 429") == 2


async def test_late_read_response_preserves_new_unread(hass: HomeAssistant) -> None:
    module = await connected_portal(hass)
    module._rooms[ROOM].read_event_id = "$old"

    async def delayed(*args: object, **kwargs: object) -> dict[str, object]:
        await sync_events(module, message())
        return {}

    module._client.request = AsyncMock(side_effect=delayed)
    await module.async_mark_read(ROOM)
    assert module._rooms[ROOM].unread == 3


async def test_revocation_after_invalid_room(hass: HomeAssistant) -> None:
    module = await connected_portal(hass)
    joined = {"!bad": {"state": None}, ROOM: portal("dm", "99")}
    with pytest.raises(TypeError):
        await module._prepare_sync({"rooms": {"join": joined}})
    assert ROOM not in module._rooms


@pytest.mark.parametrize("broken", ["timeline", "state"])
async def test_revocation_in_damaged_portal(hass: HomeAssistant, broken: str) -> None:
    module = await connected_portal(hass)
    module._client.request = AsyncMock(return_value={})
    revoked = portal("dm", "99")["state"]
    intact = "state" if broken == "timeline" else "timeline"
    data = {"rooms": {"join": {ROOM: {broken: None, intact: revoked}}}}
    with pytest.raises(TypeError):
        await module._prepare_sync(data)
    await sync_events(module, message())
    assert await module.async_list_chats(10) == []
    with pytest.raises(HomeAssistantError):
        await module.async_send_text(ROOM, "test")


async def test_encryption_before_join(hass: HomeAssistant) -> None:
    module = await connected_portal(hass)
    invite = {
        "state_key": fb.USER,
        "sender": fb.BOT,
        "content": {"membership": "invite"},
    }
    encryption = {"type": "m.room.encryption", "state_key": "", "content": {}}
    rooms = {
        "join": {ROOM: {"state": {"events": [encryption]}}},
        "invite": {"!other": {"invite_state": {"events": [invite]}}},
    }

    async def request(method: str, path: str, **kwargs: object) -> dict[str, object]:
        if "/join/" in path:
            with pytest.raises(matrix.MessengerError):
                await module.async_send_text(ROOM, "test")
        return {"event_id": "$sent"}

    module._client.request = AsyncMock(side_effect=request)
    await module._prepare_sync({"rooms": rooms})
    assert module._client.request.await_count == 1


async def partial_sync(module: fb.FacebookModule) -> None:
    joined = {
        ROOM: {
            "timeline": {"events": [message()]},
            "unread_notifications": {"notification_count": 4},
        },
        "!broken": {**portal("dm"), "summary": {"m.joined_member_count": "bad"}},
    }
    data = {"rooms": {"join": joined}}
    await module._prepare_sync(data)
    with pytest.raises(ValueError):
        module._apply_sync(data, True)


async def test_partial_sync_marker(hass: HomeAssistant) -> None:
    module = await connected_portal(hass)
    room = module._rooms[ROOM]
    room.read_event_id = "$old"
    await partial_sync(module)
    data = {"rooms": {}}
    await module._prepare_sync(data)
    module._apply_sync(data, True)
    assert room.last_event and room.last_event["event_id"] == "$original"
    module._client.request = AsyncMock(return_value={})
    await module.async_mark_read(ROOM)
    assert module._client.request.await_args.kwargs["json_body"]["m.read"] == "$original"


async def test_partial_sync_late_read(hass: HomeAssistant) -> None:
    module = await connected_portal(hass)
    module._rooms[ROOM].read_event_id = "$old"

    async def delayed(*args: object, **kwargs: object) -> dict[str, object]:
        await partial_sync(module)
        assert module._rooms[ROOM].unread == 4
        return {}

    module._client.request = AsyncMock(side_effect=delayed)
    await module.async_mark_read(ROOM)
    assert module._rooms[ROOM].unread == 4


async def test_partial_sync_replay(hass: HomeAssistant) -> None:
    module = await connected_portal(hass)
    await partial_sync(module)
    await partial_sync(module)
    await sync_events(module, message(), {**message(), "event_id": "$next"})
    emitted = [
        call.args[0]["message"]["id"]
        for call in module._hub.emit.call_args_list
        if call.args[0]["type"] == "message"
    ]
    assert emitted == ["$original", "$next"]


async def test_failed_sync_does_not_publish_new_portal(hass: HomeAssistant) -> None:
    module = await connected_portal(hass)
    joined = {
        "!new": {**portal("dm"), "timeline": {"events": [message()]}},
        "!broken": {**portal("dm"), "summary": {"m.joined_member_count": "bad"}},
    }
    data = {"rooms": {"join": joined}}
    await module._prepare_sync(data)
    with pytest.raises(ValueError):
        module._apply_sync(data, True)
    assert "!new" not in module._rooms
    module._hub.emit.assert_not_called()


async def test_partial_sync_limited_retry(hass: HomeAssistant) -> None:
    module = await connected_portal(hass)
    await partial_sync(module)
    events = [{**message(), "event_id": f"${i}"} for i in range(30)]
    timeline = {"limited": True, "events": events}
    data = {"rooms": {"join": {ROOM: {"timeline": timeline}}}}
    await module._prepare_sync(data)
    module._apply_sync(data, True)
    emitted = [
        call.args[0]["message"]["id"] for call in module._hub.emit.call_args_list
    ]
    assert emitted == ["$original", *(event["event_id"] for event in events)]


async def test_same_room_late_read(hass: HomeAssistant) -> None:
    module = await connected_portal(hass)
    room = module._rooms[ROOM]
    room.read_event_id = "$old"

    async def delayed(*args: object, **kwargs: object) -> dict[str, object]:
        damaged = {**message(), "unsigned": {"m.relations": "bad"}}
        batch = {
            "timeline": {"events": [damaged]},
            "unread_notifications": {"notification_count": 4},
        }
        data = {"rooms": {"join": {ROOM: batch}}}
        await module._prepare_sync(data)
        with pytest.raises(AttributeError):
            module._apply_sync(data, True)
        assert room.unread == 4
        return {}

    module._client.request = AsyncMock(side_effect=delayed)
    await module.async_mark_read(ROOM)
    assert room.unread == 4


@pytest.mark.parametrize("redact", [False, True])
async def test_failed_portal_changes(hass: HomeAssistant, redact: bool) -> None:
    module = await connected_portal(hass)
    change = {
        **message(),
        "event_id": "$edit",
        "origin_server_ts": 2000,
        "content": {
            "msgtype": "m.text",
            "body": "* after",
            "m.new_content": {"msgtype": "m.text", "body": "after"},
            "m.relates_to": {"rel_type": "m.replace", "event_id": "$original"},
        },
    }
    if redact:
        change = {"type": "m.room.redaction", "redacts": "$original"}
    joined = {
        "!new": {**portal("dm"), "timeline": {"events": [message(), change]}},
        "!broken": {**portal("dm"), "summary": {"m.joined_member_count": "bad"}},
    }
    data = {"rooms": {"join": joined}}
    await module._prepare_sync(data)
    with pytest.raises(ValueError):
        module._apply_sync(data, True)
    assert "!new" not in module._rooms
    module._hub.emit_edit.assert_not_called()
    module._hub.emit_deleted.assert_not_called()
    retry = {"rooms": {"join": {"!new": joined["!new"]}}}
    await module._prepare_sync(retry)
    module._apply_sync(retry, True)
    if redact:
        module._hub.emit_deleted.assert_called_once()
        module._hub.emit.assert_not_called()
    else:
        module._hub.emit_edit.assert_called_once()
        module._hub.emit.assert_called_once()


async def test_failed_portal_cannot_be_quoted(hass: HomeAssistant) -> None:
    module = await connected_portal(hass)
    joined = {
        "!new": {**portal("dm"), "timeline": {"events": [message()]}},
        "!broken": {**portal("dm"), "summary": {"m.joined_member_count": "bad"}},
    }
    data = {"rooms": {"join": joined}}
    await module._prepare_sync(data)
    with pytest.raises(ValueError):
        module._apply_sync(data, True)
    reply = {
        **message(),
        "event_id": "$reply",
        "content": {
            "msgtype": "m.text",
            "body": "reply",
            "m.relates_to": {"m.in_reply_to": {"event_id": "$original"}},
        },
    }
    await sync_events(module, reply)
    assert not module._hub.emit.call_args.args[0]["message"]["reply"]["text"]
