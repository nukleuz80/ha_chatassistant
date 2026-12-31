"""Exercise the ChatAssistant Xplora bridge through Home Assistant."""

from __future__ import annotations

from datetime import datetime, timedelta
from itertools import count
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock
from zoneinfo import ZoneInfo

import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
)

from custom_components.chatassistant.announce import CONF_XPLORA_ANNOUNCE, in_quiet_time
from custom_components.chatassistant.const import (
    CONF_ANNOUNCE_ECHOS,
    CONF_ANNOUNCE_QUIET_FROM,
    CONF_ANNOUNCE_QUIET_TO,
)
from custom_components.chatassistant.notify_channels import (
    CONF_XPLORA_NOTIFY,
    CONF_XPLORA_NOTIFY_TARGETS,
)
from custom_components.chatassistant.push import ACTION_EVENT
from custom_components.chatassistant.websocket_xplora import EVENT_XPLORA_MESSAGE
from homeassistant.auth.const import GROUP_ID_USER
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import Context, HomeAssistant, ServiceCall
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.setup import async_setup_component


async def test_xplora_notification_options(hass: HomeAssistant) -> None:
    """Keep both options off by default and persist explicit changes."""
    assistant = MockConfigEntry(domain="chatassistant", data={})
    assistant.add_to_hass(hass)
    phone = "mobile_app_example_phone"
    MockConfigEntry(
        domain="mobile_app", data={"device_name": "Example Phone"}
    ).add_to_hass(hass)
    hass.services.async_register("notify", phone, AsyncMock())

    flow = await hass.config_entries.options.async_init(assistant.entry_id)
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "notifications"}
    )
    form = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "push"}
    )
    assert form["data_schema"]({})[CONF_XPLORA_NOTIFY] is False
    result = await hass.config_entries.options.async_configure(
        flow["flow_id"], {CONF_XPLORA_NOTIFY: True, CONF_XPLORA_NOTIFY_TARGETS: [phone]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert assistant.options[CONF_XPLORA_NOTIFY] is True
    assert assistant.options[CONF_XPLORA_NOTIFY_TARGETS] == [phone]

    flow = await hass.config_entries.options.async_init(assistant.entry_id)
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "notifications"}
    )
    form = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "announce"}
    )
    assert form["data_schema"]({})[CONF_XPLORA_ANNOUNCE] is False
    result = await hass.config_entries.options.async_configure(
        flow["flow_id"], {CONF_XPLORA_ANNOUNCE: True}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert assistant.options[CONF_XPLORA_ANNOUNCE] is True


@pytest.mark.parametrize(("enabled", "hour"), [(False, 14), (True, 23), (True, 14)])
async def test_xplora_push_and_reply(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_client: Any,
    hass_client_no_auth: Any,
    hass_read_only_access_token: str,
    monkeypatch: pytest.MonkeyPatch,
    enabled: bool,
    hour: int,
) -> None:
    """Notify allowed users outside quiet time and route a reply to its watch."""
    assert await async_setup_component(hass, "http", {})
    hass.config.language = "de"
    owner = hass_admin_user
    unassigned = await hass.auth.async_create_user(
        "Unassigned", group_ids=[GROUP_ID_USER]
    )
    services = ["mobile_app_owner_phone", "mobile_app_other_phone"]
    registrations = {
        "owner-webhook": MockConfigEntry(
            domain="mobile_app",
            data={"device_name": "Owner Phone", "user_id": owner.id},
        ),
        "other-webhook": MockConfigEntry(
            domain="mobile_app",
            data={"device_name": "Other Phone", "user_id": unassigned.id},
        ),
    }
    notify = AsyncMock()
    hass.data["mobile_app"] = {
        "config_entries": registrations,
        "notify": SimpleNamespace(
            registered_targets=dict(zip(services, registrations, strict=True)),
            async_send_message=notify,
        ),
    }
    now = datetime(2026, 1, 1, hour, tzinfo=ZoneInfo("Europe/Berlin"))
    monkeypatch.setattr(
        "custom_components.chatassistant.websocket_xplora.in_quiet_time",
        lambda start, end: in_quiet_time(start, end, now),
    )
    assistant = MockConfigEntry(
        domain="chatassistant",
        data={},
        options={
            CONF_XPLORA_NOTIFY: enabled,
            CONF_XPLORA_NOTIFY_TARGETS: services,
            CONF_ANNOUNCE_QUIET_FROM: "22:00",
            CONF_ANNOUNCE_QUIET_TO: "07:00",
        },
    )
    assistant.add_to_hass(hass)
    xplora = MockConfigEntry(domain="xplora_watch", data={})
    xplora.add_to_hass(hass)
    watches = {}
    for watch in ("first", "second"):
        device = dr.async_get(hass).async_get_or_create(
            config_entry_id=xplora.entry_id,
            identifiers={("xplora_watch", watch)},
            name=watch.title(),
        )
        watches[watch] = er.async_get(hass).async_get_or_create(
            "sensor", "xplora_watch", f"{watch}_watch_message_account",
            config_entry=xplora, device_id=device.id, original_name="Message",
        )
    sent = AsyncMock()
    hass.services.async_register("xplora_watch", "send_message", sent)

    def set_history(watch: str, sequence: int, kind: str = "TEXT", *, outgoing=False):
        hass.states.async_set(
            watches[watch].entity_id,
            str(sequence),
            {
                "entry_id": xplora.entry_id,
                "wuid": watch,
                "account_user_id": "account",
                "list": [{
                    "msgId": f"{watch}-{sequence}",
                    "type": kind,
                    "create": 1_780_000_000 + sequence,
                    "sender": {"id": "account" if outgoing else watch},
                    "data": {"text": "Test message", "url": "https://example.test/a"},
                }],
            },
        )

    for watch in watches:
        set_history(watch, 0)
    assert await hass.config_entries.async_setup(assistant.entry_id)
    await hass.async_block_till_done()
    notify.assert_not_called()
    set_history("first", 1, outgoing=True)
    await hass.async_block_till_done()
    notify.assert_not_called()

    ws = await hass_ws_client()
    await ws.send_json({
        "id": 1, "type": "chatassistant/xplora/watch_open",
        "entity_id": watches["first"].entity_id,
    })
    assert (await ws.receive_json())["success"]
    set_history("first", 2)
    await hass.async_block_till_done()
    notify.assert_not_called()
    set_history("second", 1, "IMAGE")
    await hass.async_block_till_done()
    if not enabled or hour == 23:
        notify.assert_not_called()
        return
    assert notify.await_count == 1
    args, kwargs = notify.await_args
    assert args == ("Second: 📷 Bild",)
    data = kwargs["data"]
    assert kwargs["target"] == ["owner-webhook"]
    assert data["clickAction"] == data["url"]
    assert data["url"].endswith(
        f"?ca_tab=xplora&ca_xplora_watch={watches['second'].id}"
    )
    assert "image" not in data
    action = data["actions"][0]
    assert action["title"] == "Antworten"
    assert action["behavior"] == "textInput"
    response = {"action": action["action"], "reply_text": "  A test reply  "}
    hass.bus.async_fire(ACTION_EVENT, response, context=Context(user_id=unassigned.id))
    await hass.async_block_till_done()
    sent.assert_not_called()
    for _ in range(2):
        hass.bus.async_fire(ACTION_EVENT, response, context=Context(user_id=owner.id))
    await hass.async_block_till_done()
    assert sent.await_count == 1
    assert sent.await_args.args[0].data == {
        "entity_id": [watches["second"].entity_id], "message": "A test reply",
    }
    await ws.send_json({"id": 2, "type": "unsubscribe_events", "subscription": 1})
    assert (await ws.receive_json())["success"]
    set_history("first", 3)
    await hass.async_block_till_done()
    assert notify.await_count == 2
    assert notify.await_args.args == ("First: Test message",)

    media = AsyncMock(return_value={"mime_type": "image/png", "content_base64": "AAEC"})
    hass.data["xplora_watch_chat_actions"] = {"get_media": media}
    set_history("second", 2, "IMAGE")
    await hass.async_block_till_done()
    image = notify.await_args.kwargs["data"]["image"]
    assert image.startswith("/api/chatassistant/xplora/notification_image/")
    public = await hass_client_no_auth()
    assert (await public.get(image)).status == 401
    unpermitted = await hass_client(hass_read_only_access_token)
    assert (await unpermitted.get(image)).status == 404
    media.assert_not_called()
    permitted = await hass_client()
    response = await permitted.get(image)
    assert response.status == 200
    assert response.headers["Cache-Control"] == "private, no-store"
    assert await response.read() == b"\x00\x01\x02"
    media.assert_awaited_once_with(
        watches["second"].entity_id, owner.id, "second-2", "IMAGE"
    )


@pytest.mark.parametrize("announce", [False, True])
async def test_xplora_message_events(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, announce: bool
) -> None:
    """Persist the cursor, emit content-free events and announce only opted-in text."""
    assert await async_setup_component(hass, "http", {})
    now = datetime(2026, 1, 1, 14, tzinfo=ZoneInfo("Europe/Berlin"))
    monkeypatch.setattr(
        "custom_components.chatassistant.websocket_xplora.in_quiet_time",
        lambda start, end: in_quiet_time(start, end, now),
    )
    assistant = MockConfigEntry(
        domain="chatassistant",
        data={},
        options={
            CONF_XPLORA_ANNOUNCE: announce,
            CONF_ANNOUNCE_ECHOS: ["media_player.test_echo"],
            CONF_ANNOUNCE_QUIET_FROM: "22:00",
            CONF_ANNOUNCE_QUIET_TO: "07:00",
        },
        unique_id="chatassistant",
    )
    assistant.add_to_hass(hass)
    xplora = MockConfigEntry(domain="xplora_watch", data={})
    xplora.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=xplora.entry_id, identifiers={("xplora_watch", "test-watch")},
        name="Test Watch",
    )
    sensor = er.async_get(hass).async_get_or_create(
        "sensor",
        "xplora_watch",
        "test_watch_message_account",
        config_entry=xplora,
        device_id=device.id,
        original_name="Message",
    )
    refresh = AsyncMock()
    echo = AsyncMock()
    hass.services.async_register("xplora_watch", "read_message", refresh)
    hass.services.async_register("notify", "alexa_media_test_echo", echo)
    events = async_capture_events(hass, EVENT_XPLORA_MESSAGE)
    attributes = {
        "entry_id": xplora.entry_id,
        "wuid": "test-watch",
        "account_user_id": "test-account",
    }

    def row(message_id: str, kind: str, timestamp: int) -> dict[str, Any]:
        return {
            "msgId": message_id,
            "type": kind,
            "create": timestamp,
            "sender": {"userId": "test-watch", "name": "Private fixture name"},
            "data": {"text": "Private fixture message", "url": "https://example.test/a"},
        }

    def set_history(*rows: dict[str, Any]) -> None:
        hass.states.async_set(
            sensor.entity_id, "0", {**attributes, "list": list(rows)}
        )

    def payload(kind: str, timestamp_ms: int) -> dict[str, Any]:
        return {
            "device_id": device.id,
            "direction": "incoming",
            "media_type": kind,
            "timestamp_ms": timestamp_ms,
        }

    history = row("archived", "TEXT", 1_780_000_000)
    set_history(history)
    assert await hass.config_entries.async_setup(assistant.entry_id)
    await hass.async_block_till_done()
    assert not events

    text = row("incoming-text", "TEXT", 1_780_000_001)
    attachment = row("incoming-image", "IMAGE", 1_780_000_001_000)
    outgoing = {
        **row("outgoing", "TEXT", 1_780_000_010),
        "sender": {"id": "test-account"},
    }
    no_sender = {**row("unknown", "TEXT", 1_780_000_010), "sender": None}
    account_event = row("notice", "CALL_LOG", 1_780_000_010)
    set_history(text, attachment, text, history, outgoing, no_sender, account_event)
    await hass.async_block_till_done()
    expected = [
        payload("text", 1_780_000_001_000),
        payload("image", 1_780_000_001_000),
    ]
    assert [event.data for event in events] == expected

    # A shorter history, an unavailable sensor and changed read flags are harmless.
    set_history(history)
    hass.states.async_set(sensor.entity_id, STATE_UNAVAILABLE)
    tied = row("incoming-video", "SHORT_VIDEO", 1_780_000_001)
    set_history(attachment, {**text, "readFlag": 1}, tied, history)
    await hass.async_block_till_done()
    expected.append(payload("video", 1_780_000_001_000))
    assert [event.data for event in events] == expected

    assert await hass.config_entries.async_unload(assistant.entry_id)
    newest = row("incoming-voice", "MP3", 1_780_000_002)
    set_history(newest, tied, text, attachment)
    await hass.async_block_till_done()
    assert [event.data for event in events] == expected

    # Set up a fresh listener from Store with the watch sensor initially absent.
    hass.states.async_remove(sensor.entity_id)
    assert await hass.config_entries.async_setup(assistant.entry_id)
    set_history(attachment, tied, history, newest, text)
    await hass.async_block_till_done()
    expected.append(payload("voice", 1_780_000_002_000))
    assert [event.data for event in events] == expected
    set_history(newest, tied, history, text, attachment)
    await hass.async_block_till_done()
    assert [event.data for event in events] == expected
    refresh.assert_not_called()
    assert echo.await_count == int(announce)
    if announce:
        assert echo.await_args.args[0].data == {
            "message": "Test Watch: Private fixture message",
            "data": {"type": "announce"},
        }

    now = now.replace(hour=23)
    late_text = row("late-text", "TEXT", 1_780_000_003)
    set_history(newest, tied, late_text, text, attachment)
    await hass.async_block_till_done()
    assert [event.data for event in events] == [
        *expected, payload("text", 1_780_000_003_000)
    ]
    assert echo.await_count == int(announce)


async def test_xplora_chat(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """Discover the watch, read the current history and submit a targeted text."""
    assert await async_setup_component(hass, "http", {})
    assistant = MockConfigEntry(
        domain="chatassistant", data={}, unique_id="chatassistant"
    )
    assistant.add_to_hass(hass)
    assert await hass.config_entries.async_setup(assistant.entry_id)

    ws = await hass_ws_client()
    request_ids = count(1)

    async def command(kind: str, **fields: Any) -> dict[str, Any]:
        await ws.send_json(
            {"id": next(request_ids), "type": f"chatassistant/xplora/{kind}", **fields}
        )
        return await ws.receive_json()

    assert (await command("threads"))["result"] == {"threads": []}

    xplora = MockConfigEntry(domain="xplora_watch", data={})
    xplora.add_to_hass(hass)
    registry = er.async_get(hass)
    sensor = registry.async_get_or_create(
        "sensor", "xplora_watch", "test_message", config_entry=xplora
    )
    battery = registry.async_get_or_create(
        "sensor", "xplora_watch", "test_battery", config_entry=xplora
    )
    attributes = {
        "entry_id": xplora.entry_id,
        "wuid": "test-watch",
        "account_user_id": "test-account",
        "friendly_name": "Test watch messages",
    }
    hass.states.async_set(sensor.entity_id, "0", attributes)
    hass.states.async_set(battery.entity_id, "74")
    calls: list[ServiceCall] = []

    async def refresh(call: ServiceCall) -> None:
        calls.append(call)
        rows = [
            {
                "msgId": "sent",
                "type": "TEXT",
                "sender": {"id": "test-account"},
                "data": {"text": "Test reply"},
                "create": 1_780_000_001_000,
            },
            {
                "msgId": "received",
                "type": "TEXT",
                "sender": {"userId": "test-watch"},
                "data": {"Text": "Test message", "tm": 1_780_000_000},
            },
            {"msgId": "attachment", "type": "VOICE", "create": 1_779_999_999},
            {"msgId": "malformed", "type": "TEXT", "data": []},
        ]
        hass.states.async_set(sensor.entity_id, "1", {**attributes, "list": rows})

    async def send(call: ServiceCall) -> None:
        calls.append(call)
        if call.data["message"] == "Fail":
            raise HomeAssistantError("A provider error that must stay private")

    hass.services.async_register("xplora_watch", "read_message", refresh)
    hass.services.async_register("xplora_watch", "send_message", send)

    assert (await command("threads"))["result"] == {
        "threads": [
            {
                "entity_id": sensor.entity_id,
                "thread_id": sensor.id,
                "name": "Test watch messages",
                "status": "ready",
                "last_incoming_ms": 0,
                "unread": 0,
            }
        ]
    }
    assert (await command("messages", entity_id=sensor.entity_id))["result"] == {
        "messages": []
    }
    assert not calls

    other_browser = await hass_ws_client()
    await other_browser.send_json(
        {"id": 1, "type": "chatassistant/xplora/subscribe_threads"}
    )
    assert (await other_browser.receive_json())["success"]
    assert (await other_browser.receive_json())["event"] == {"refresh": True}
    result = await command("messages", entity_id=sensor.entity_id, refresh=True)
    update = await other_browser.receive_json()
    assert update["event"] == {"entity_id": sensor.entity_id}
    assert result["result"]["messages"] == [
        {
            "id": "attachment",
            "text": "",
            "timestamp_ms": 1_779_999_999_000,
            "outgoing": False,
            "kind": "voice",
        },
        {
            "id": "received",
            "text": "Test message",
            "timestamp_ms": 1_780_000_000_000,
            "outgoing": False,
        },
        {
            "id": "sent",
            "text": "Test reply",
            "timestamp_ms": 1_780_000_001_000,
            "outgoing": True,
        },
    ]
    assert [call.service for call in calls] == ["read_message"]
    assert calls[0].data == {"entity_id": [sensor.entity_id]}
    assert calls[0].context.user_id is not None

    thread = (await command("threads"))["result"]["threads"][0]
    assert (thread["unread"], thread["last_incoming_ms"]) == (2, 1_780_000_000_000)
    assert (await command(
        "mark_read",
        entity_id=sensor.entity_id,
        timestamp_ms=thread["last_incoming_ms"],
        message_ids=["received"],
    ))["success"]
    # A second browser logged in as the same user sees the saved cursor.
    assert (await other_browser.receive_json())["event"] == {}
    await other_browser.send_json({"id": 2, "type": "chatassistant/xplora/threads"})
    assert (await other_browser.receive_json())["result"]["threads"][0]["unread"] == 0

    invalid = await command("send", entity_id=battery.entity_id, text="Wrong target")
    assert invalid["error"]["code"] == "not_found"
    assert not (await command("send", entity_id=sensor.entity_id, text="  "))["success"]
    assert len(calls) == 1

    assert (await command("send", entity_id=sensor.entity_id, text="  Test message  "))[
        "result"
    ] == {"submitted": True}
    assert [call.service for call in calls] == ["read_message", "send_message"]
    assert calls[-1].data == {
        "entity_id": [sensor.entity_id],
        "message": "Test message",
    }

    failed = await command("send", entity_id=sensor.entity_id, text="Fail")
    assert failed["error"] == {
        "code": "xplora_send_failed",
        "message": "xplora_send_failed",
    }

    phrases = AsyncMock(return_value=["Test phrase"])
    media = AsyncMock()
    downloaded = {"mime_type": "audio/mpeg", "content_base64": "AAA="}
    get_media = AsyncMock(return_value=downloaded)
    hass.data["xplora_watch_chat_actions"] = {
        "get_phrases": phrases, "send_media": media, "get_media": get_media,
    }
    assert (await command("threads"))["result"]["threads"][0]["chat_actions"] is True
    result = await command("phrases", entity_id=sensor.entity_id)
    assert result["result"] == {"phrases": ["Test phrase"]}
    phrases.assert_awaited_once_with(sensor.entity_id, calls[0].context.user_id)
    result = await command("send_media", entity_id=sensor.entity_id, mime_type="image/jpeg", content_base64="AAA=")
    assert result["result"] == {"submitted": True}
    media.assert_awaited_once_with(sensor.entity_id, calls[0].context.user_id, "image/jpeg", "AAA=")
    denied = await command("send_media", entity_id=battery.entity_id, mime_type="image/jpeg", content_base64="AAA=")
    assert denied["error"]["code"] == "not_found"
    assert media.await_count == 1
    result = await command("get_media", entity_id=sensor.entity_id, message_id="attachment")
    assert result["result"] == downloaded
    get_media.assert_awaited_once_with(
        sensor.entity_id, calls[0].context.user_id, "attachment", "VOICE"
    )
    for unknown in ("another-watch", "sent"):
        result = await command("get_media", entity_id=sensor.entity_id, message_id=unknown)
        assert result["error"]["code"] == "not_found"
    assert get_media.await_count == 1


async def test_xplora_rejects_users_without_grants(
    hass: HomeAssistant, hass_ws_client: Any, hass_read_only_access_token: str
) -> None:
    """Check that unassigned users cannot discover, activate, read or send chats."""
    assert await async_setup_component(hass, "http", {})
    assistant = MockConfigEntry(
        domain="chatassistant", data={}, unique_id="chatassistant"
    )
    assistant.add_to_hass(hass)
    assert await hass.config_entries.async_setup(assistant.entry_id)
    ws = await hass_ws_client(access_token=hass_read_only_access_token)
    request_ids = count(1)
    for command in (
        {"type": "chatassistant/xplora/threads"},
        {"type": "chatassistant/xplora/enable", "entity_id": "sensor.watch"},
        {"type": "chatassistant/xplora/messages", "entity_id": "sensor.watch"},
        {"type": "chatassistant/xplora/get_media", "entity_id": "sensor.watch", "message_id": "attachment"},
        {
            "type": "chatassistant/xplora/send",
            "entity_id": "sensor.watch",
            "text": "Test",
        },
    ):
        await ws.send_json({"id": next(request_ids), **command})
        result = await ws.receive_json()
        if command["type"].endswith("/threads"):
            assert result["result"] == {"threads": []}
        else:
            assert result["error"]["code"] == "unauthorized"


async def test_discovers_default_disabled_message_sensor(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """Only explicit selection enables a default-disabled Xplora message sensor."""
    assert await async_setup_component(hass, "http", {})
    assistant = MockConfigEntry(
        domain="chatassistant", data={}, unique_id="chatassistant"
    )
    assistant.add_to_hass(hass)
    assert await hass.config_entries.async_setup(assistant.entry_id)

    xplora = MockConfigEntry(domain="xplora_watch", data={})
    xplora.add_to_hass(hass)
    devices = dr.async_get(hass)
    watch = devices.async_get_or_create(
        config_entry_id=xplora.entry_id,
        identifiers={("xplora_watch", "test-watch")},
        name="Test watch",
    )
    devices.async_update_device(watch.id, name_by_user="Renamed watch")
    registry = er.async_get(hass)
    sensor = registry.async_get_or_create(
        "sensor",
        "xplora_watch",
        "test_watch_message_watch_account",
        config_entry=xplora,
        device_id=watch.id,
        original_name="Message",
        disabled_by=er.RegistryEntryDisabler.INTEGRATION,
    )
    manually_disabled = registry.async_get_or_create(
        "sensor",
        "xplora_watch",
        "second_watch_message_watch_account",
        config_entry=xplora,
        original_name="Message",
        disabled_by=er.RegistryEntryDisabler.USER,
    )
    unrelated = registry.async_get_or_create(
        "sensor",
        "xplora_watch",
        "test_watch_battery_watch_account",
        config_entry=xplora,
        original_name="Battery",
        disabled_by=er.RegistryEntryDisabler.INTEGRATION,
    )

    async def unexpected_provider_call(call: ServiceCall) -> None:
        raise AssertionError(f"Unexpected Xplora request: {call.service}")

    hass.services.async_register(
        "xplora_watch", "read_message", unexpected_provider_call
    )
    hass.services.async_register(
        "xplora_watch", "send_message", unexpected_provider_call
    )
    ws = await hass_ws_client()
    request_ids = count(1)

    async def command(kind: str, **fields: Any) -> dict[str, Any]:
        await ws.send_json(
            {"id": next(request_ids), "type": f"chatassistant/xplora/{kind}", **fields}
        )
        return await ws.receive_json()

    found = (await command("threads"))["result"]["threads"]
    assert {item["entity_id"]: item["status"] for item in found} == {
        sensor.entity_id: "disabled",
        manually_disabled.entity_id: "unavailable",
    }
    assert next(
        item["name"] for item in found if item["entity_id"] == sensor.entity_id
    ) == ("Renamed watch")
    assert registry.async_get(sensor.entity_id).disabled
    assert not (await command("enable", entity_id=unrelated.entity_id))["success"]
    assert not (await command("enable", entity_id=manually_disabled.entity_id))[
        "success"
    ]
    assert (await command("enable", entity_id=sensor.entity_id))["result"] == {
        "enabled": True
    }
    assert not registry.async_get(sensor.entity_id).disabled

    hass.states.async_set(
        sensor.entity_id,
        "0",
        {
            "entry_id": xplora.entry_id,
            "wuid": "test-watch",
            "account_user_id": "test-account",
        },
    )
    found = (await command("threads"))["result"]["threads"]
    assert {item["entity_id"]: item["status"] for item in found}[
        sensor.entity_id
    ] == "ready"


async def test_xplora_per_watch_sharing(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_user: Any,
    hass_read_only_access_token: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Grant and revoke one watch without revealing the other conversation."""
    assert await async_setup_component(hass, "http", {})
    assistant = MockConfigEntry(
        domain="chatassistant", data={}, unique_id="chatassistant"
    )
    assistant.add_to_hass(hass)
    assert await hass.config_entries.async_setup(assistant.entry_id)

    member = await hass.auth.async_create_user("Recipient", group_ids=[GROUP_ID_USER])
    refresh_token = await hass.auth.async_create_refresh_token(
        member, "http://example.test/"
    )
    token = hass.auth.async_create_access_token(refresh_token)
    member_ws = await hass_ws_client(access_token=token)
    read_ws = await hass_ws_client(access_token=hass_read_only_access_token)
    normal_ids, read_ids = count(1), count(1)

    async def command(
        kind: str, *, read_only: bool = False, **fields: Any
    ) -> dict[str, Any]:
        ws, request_ids = (read_ws, read_ids) if read_only else (member_ws, normal_ids)
        await ws.send_json(
            {"id": next(request_ids), "type": f"chatassistant/xplora/{kind}", **fields}
        )
        return await ws.receive_json()

    xplora = MockConfigEntry(domain="xplora_watch", data={})
    xplora.add_to_hass(hass)
    registry = er.async_get(hass)
    entries = []
    overview_entities = {}
    for name in ("shared", "private"):
        device = dr.async_get(hass).async_get_or_create(
            config_entry_id=xplora.entry_id,
            identifiers={("xplora_watch", name)},
            sw_version="test-firmware",
        )
        sensor = registry.async_get_or_create(
            "sensor",
            "xplora_watch",
            f"{name}_watch_message_{name}_account",
            config_entry=xplora,
            device_id=device.id,
            original_name="Message",
        )
        entries.append(sensor)
        hass.states.async_set(
            sensor.entity_id,
            "1",
            {
                "entry_id": xplora.entry_id,
                "wuid": name,
                "account_user_id": "test-account",
                "list": [{"msgId": name, "type": "TEXT", "data": {"text": name}}],
            },
        )
        battery = registry.async_get_or_create(
            "sensor", "xplora_watch", f"{name}_watch_battery_{name}_account",
            config_entry=xplora, device_id=device.id, original_name="Battery",
        )
        disabled = registry.async_get_or_create(
            "sensor", "xplora_watch", f"{name}_watch_step_day_{name}_account",
            config_entry=xplora, device_id=device.id,
            disabled_by=er.RegistryEntryDisabler.USER, original_name="Steps",
        )
        wearable_button = registry.async_get_or_create(
            "button", "xplora_watch", f"{name}_test_button",
            config_entry=xplora, device_id=device.id, original_name="Refresh watch",
        )
        hass.states.async_set(battery.entity_id, "72", {"unit_of_measurement": "%"})
        hass.states.async_set(disabled.entity_id, "1000")
        overview_entities[name] = {sensor.entity_id, battery.entity_id, wearable_button.entity_id}
    shared, private = entries
    calls: list[ServiceCall] = []

    async def record(call: ServiceCall) -> None:
        calls.append(call)

    hass.services.async_register("xplora_watch", "read_message", record)
    hass.services.async_register("xplora_watch", "send_message", record)

    async def share_with(users: list[str]) -> None:
        flow = await hass.config_entries.options.async_init(assistant.entry_id)
        flow = await hass.config_entries.options.async_configure(
            flow["flow_id"], {"next_step_id": "messengers"}
        )
        configure = hass.config_entries.options.async_configure
        form = await configure(flow["flow_id"], {"next_step_id": "xplora_access"})
        assert form["step_id"] == "xplora_access"
        form = await configure(flow["flow_id"], {"watch": shared.id})
        assert form["step_id"] == "xplora_users"
        saved = await configure(flow["flow_id"], {"users": users})
        expected = {shared.id: users} if users else {}
        assert saved["data"]["xplora_access"] == expected
        await hass.async_block_till_done()

    assert (await command("threads"))["result"] == {"threads": []}
    await share_with([member.id, hass_read_only_user.id])
    unauthorized = await command("overview", entity_id=private.entity_id)
    assert unauthorized["error"]["code"] == "unauthorized"
    overview = (await command("overview", entity_id=shared.entity_id, read_only=True))["result"]
    assert overview["firmware"] == "test-firmware"
    assert {row["entity_id"] for row in overview["entities"]} == overview_entities["shared"]
    battery_row = next(row for row in overview["entities"] if row["metric"] == "battery")
    assert battery_row["state"] == "72"
    assert battery_row["unit"] == "%"
    assert "battery_time" not in battery_row
    assert "last_tracking" not in overview
    shared_tracker = registry.async_get_or_create(
        "device_tracker", "xplora_watch", "shared_watch_tracker_shared_account",
        config_entry=xplora, device_id=shared.device_id,
    )
    registry.async_get_or_create(
        "sensor", "xplora_watch", "shared_watch_location_history_shared_account",
        config_entry=xplora, device_id=shared.device_id,
        disabled_by=er.RegistryEntryDisabler.INTEGRATION,
    )
    shared_charging = registry.async_get_or_create(
        "binary_sensor", "xplora_watch", "shared_watch_charging_shared_account",
        config_entry=xplora, device_id=shared.device_id,
    )
    hass.states.async_set(shared_charging.entity_id, "on")
    last_tracking = "2026-03-01T10:00:00Z"
    hass.states.async_set(
        shared_tracker.entity_id, "not_home",
        {"latitude": 13.0, "longitude": 23.0, "last tracking": last_tracking},
    )
    battery_time = "2026-03-01T11:00:00Z"
    for measurement in (None, battery_time):
        hass.states.async_set(
            battery_row["entity_id"], "72",
            {"unit_of_measurement": "%", "battery_time": measurement},
        )
        overview = (
            await command("overview", entity_id=shared.entity_id, read_only=True)
        )["result"]
        assert overview["last_tracking"] == last_tracking
        battery = next(row for row in overview["entities"] if row["metric"] == "battery")
        if measurement is None:
            assert "battery_time" not in battery
        else:
            assert battery["battery_time"] == measurement
    unauthorized = await command("movement", entity_id=private.entity_id)
    assert unauthorized["error"]["code"] == "unauthorized"
    overview = (await command("movement", entity_id=shared.entity_id, read_only=True))["result"]
    today = datetime.now(ZoneInfo(hass.config.time_zone)).date().isoformat()
    assert overview["day"] == today
    # The card fetches the points with Xplora's own websocket command.
    assert overview["history"] == {"entry_id": xplora.entry_id, "wuid": "shared"}
    assert overview["points"] == []
    assert overview["fix"]["lat"] == 13
    unknown_day = await command("movement", entity_id=shared.entity_id, day="2026-01-01")
    assert unknown_day["error"]["code"] == "not_found"
    history_id = registry.async_get_entity_id(
        "sensor", "xplora_watch", "shared_watch_location_history_shared_account"
    )
    hass.states.async_set(
        history_id, "1", {"history_days": ["2026-01-01"], "timezone": "Asia/Tokyo"}
    )
    archived = (await command("movement", entity_id=shared.entity_id, day="2026-01-01"))["result"]
    assert archived["timezone"] == "Asia/Tokyo"
    assert archived["day"] == "2026-01-01"
    assert archived["fix"] is None

    silent_id, alarm_id = (
        registry.async_get_or_create(
            "sensor", "xplora_watch", f"shared_watch_{role}_shared_account",
            config_entry=xplora, device_id=shared.device_id,
            disabled_by=er.RegistryEntryDisabler.INTEGRATION,
        ).entity_id
        for role in ("silents", "alarms")
    )
    off = await command("school_times", entity_id=shared.entity_id)
    assert off["error"]["code"] == "xplora_schedules_disabled"
    admin_ws = await hass_ws_client()
    for number, (role, entity_id) in enumerate(
        (("silents", silent_id), ("alarms", alarm_id)), 1
    ):
        await admin_ws.send_json({
            "id": number, "type": "chatassistant/xplora/enable",
            "entity_id": shared.entity_id, "schedules": role,
        })
        assert (await admin_ws.receive_json())["success"]
        assert not registry.async_get(entity_id).disabled
    empty = await command("school_times", entity_id=shared.entity_id)
    assert empty["error"]["code"] == "not_found", "no state published yet"
    alarms = [{
        "id": "test-alarm", "name": "Pack sports bag", "start": "07:00",
        "weekRepeat": "0010000", "status": "ENABLE",
    }]
    schedules = [{
        "id": "test-schedule", "start": "08:00", "end": "13:00",
        "weekRepeat": "0111110", "status": "DISABLE",
    }]
    lists = {"silent": schedules, "alarm": alarms}

    def publish(kind: str, rows: list[dict[str, Any]]) -> None:
        lists[kind] = rows
        entity_id = silent_id if kind == "silent" else alarm_id
        hass.states.async_set(entity_id, str(len(rows)), {kind: rows})

    publish("silent", schedules)
    publish("alarm", alarms)

    async def change_schedule(call: ServiceCall) -> None:
        calls.append(call)
        publish("silent", [{**schedules[0], "status": "ENABLE"}])

    hass.services.async_register("xplora_watch", "set_silent_enabled", change_schedule)
    forbidden = await command("school_times", entity_id=private.entity_id)
    assert forbidden["error"]["code"] == "unauthorized"
    read = await command("school_times", entity_id=shared.entity_id, read_only=True)
    assert read["result"] == {
        "can_control": False,
        "can_edit": False,
        "can_create": False,
        "can_delete": False,
        "can_bulk": False,
        "schedules": [{
            "id": "test-schedule", "start": "08:00", "end": "13:00",
            "week": "0111110", "enabled": False,
        }],
    }
    for candidate in ("school_times", "call_target"):
        fields = {"silent_id": "test-schedule", "enabled": True} if candidate == "school_times" else {}
        denied = await command(candidate, entity_id=shared.entity_id, read_only=True, **fields)
        assert denied["error"]["code"] == "unauthorized"
    missing = await command("school_times", entity_id=shared.entity_id, silent_id="elsewhere", enabled=True)
    assert missing["error"]["code"] == "not_found"
    changed = await command("school_times", entity_id=shared.entity_id, silent_id="test-schedule", enabled=True)
    assert changed["result"]["schedules"][0]["enabled"] is True
    assert calls.pop().data == {"entity_id": [shared.entity_id], "silent_id": "test-schedule", "enabled": True}
    async def edit_schedule(call: ServiceCall) -> None:
        calls.append(call)
        publish("silent", [{
            **lists["silent"][0],
            "start": call.data["start"], "end": call.data["end"], "weekRepeat": "0100001",
        }])

    async def edit_alarm(call: ServiceCall) -> None:
        calls.append(call)
        publish("alarm", [{
            **alarms[0], "name": call.data["name"],
            "start": call.data["start"], "weekRepeat": "0100001",
        }])

    hass.services.async_register("xplora_watch", "update_silent", edit_schedule)
    hass.services.async_register("xplora_watch", "update_alarm", edit_alarm)
    school_edit = {"start": "08:15", "end": "13:45", "weekdays": ["mon", "sat"]}
    alarm_edit = {"name": "Take lunch", "start": "07:30", "weekdays": ["mon", "sat"]}
    read_alarm = (await command("reminders", entity_id=shared.entity_id, read_only=True))["result"]
    assert read_alarm == {
        "can_control": False, "can_edit": False, "can_create": False,
        "can_delete": False, "can_bulk": False,
        "schedules": [{
            "id": "test-alarm", "name": "Pack sports bag", "start": "07:00",
            "week": "0010000", "enabled": True,
        }],
    }
    for candidate, id_key, row_id, edit in (
        ("school_times", "silent_id", "test-schedule", school_edit),
        ("reminders", "alarm_id", "test-alarm", alarm_edit),
    ):
        fields = {id_key: row_id, "edit": edit}
        denied = await command(candidate, entity_id=shared.entity_id, read_only=True, **fields)
        assert denied["error"]["code"] == "unauthorized"
        denied = await command(candidate, entity_id=private.entity_id, **fields)
        assert denied["error"]["code"] == "unauthorized"
        missing = await command(candidate, entity_id=shared.entity_id, **{**fields, id_key: "elsewhere"})
        assert missing["error"]["code"] == "not_found"
        invalid = await command(candidate, entity_id=shared.entity_id, enabled=True, **fields)
        assert invalid["error"]["code"] == "invalid_format"
        updated = (await command(candidate, entity_id=shared.entity_id, **fields))["result"]
        assert updated["can_edit"] is True
        assert updated["schedules"] == [{
            "id": row_id, "enabled": True, "week": "0100001",
            **{key: value for key, value in edit.items() if key != "weekdays"},
        }]
        assert calls.pop().data == {"entity_id": [shared.entity_id], id_key: row_id, **edit}
    publish("silent", [])
    empty_school = (await command("school_times", entity_id=shared.entity_id))["result"]
    assert empty_school["schedules"] == []
    assert empty_school["can_create"] is False

    async def create_school_time(call: ServiceCall) -> None:
        calls.append(call)
        publish("silent", [{
            "id": "new-schedule", "start": call.data["start"], "end": call.data["end"],
            "weekRepeat": "0100001", "status": "ENABLE",
        }])

    hass.services.async_register("xplora_watch", "create_silent", create_school_time)
    empty_school = (await command("school_times", entity_id=shared.entity_id))["result"]
    assert empty_school["can_create"] is True
    denied = await command(
        "school_times", entity_id=shared.entity_id, read_only=True, create=school_edit,
    )
    assert denied["error"]["code"] == "unauthorized"
    denied = await command("school_times", entity_id=private.entity_id, create=school_edit)
    assert denied["error"]["code"] == "unauthorized"
    mixed = await command(
        "school_times", entity_id=shared.entity_id, create=school_edit, enabled=True,
    )
    assert mixed["error"]["code"] == "invalid_format"
    assert not calls
    added_school = (await command("school_times", entity_id=shared.entity_id, create=school_edit))["result"]
    assert calls.pop().data == {"entity_id": [shared.entity_id], **school_edit}
    assert added_school["schedules"] == [{
        "id": "new-schedule", "start": "08:15", "end": "13:45",
        "week": "0100001", "enabled": True,
    }]

    publish("alarm", [])
    empty = (await command("reminders", entity_id=shared.entity_id))["result"]
    assert empty["schedules"] == []
    assert empty["can_create"] is False

    async def create_alarm(call: ServiceCall) -> None:
        calls.append(call)
        publish("alarm", [{
            "id": "new-alarm", "name": call.data["name"],
            "start": call.data["start"], "weekRepeat": "0100001", "status": "ENABLE",
        }])

    hass.services.async_register("xplora_watch", "create_alarm", create_alarm)
    empty = (await command("reminders", entity_id=shared.entity_id))["result"]
    assert empty["schedules"] == []
    assert empty["can_create"] is True
    denied = await command("reminders", entity_id=shared.entity_id, read_only=True, create=alarm_edit)
    assert denied["error"]["code"] == "unauthorized"
    denied = await command("reminders", entity_id=private.entity_id, create=alarm_edit)
    assert denied["error"]["code"] == "unauthorized"
    mixed = await command(
        "reminders", entity_id=shared.entity_id, create=alarm_edit, alarm_id="test-alarm",
    )
    assert mixed["error"]["code"] == "invalid_format"
    assert not calls
    added = (await command("reminders", entity_id=shared.entity_id, create=alarm_edit))["result"]
    assert calls.pop().data == {"entity_id": [shared.entity_id], **alarm_edit}
    assert added["schedules"] == [{
        "id": "new-alarm", "name": "Take lunch", "start": "07:30",
        "week": "0100001", "enabled": True,
    }]

    # An existing matching row alone cannot confirm a successful creation.
    unconfirmed = await command("reminders", entity_id=shared.entity_id, create=alarm_edit)
    assert unconfirmed["error"]["code"] == "xplora_schedules_failed"
    assert calls.pop().data == {"entity_id": [shared.entity_id], **alarm_edit}

    missing = await command("call_target", entity_id=shared.entity_id)
    assert missing["error"]["code"] == "not_found"
    configure = hass.config_entries.options.async_configure
    form = await hass.config_entries.options.async_init(assistant.entry_id)
    for step in ("messengers", "xplora_access"):
        form = await configure(form["flow_id"], {"next_step_id": step})
    form = await configure(form["flow_id"], {"watch": shared.id})
    users = form["data_schema"]({})["users"]
    form = await configure(form["flow_id"], {"users": users, "phone": "call me"})
    assert form["errors"] == {"phone": "xplora_phone_invalid"}
    saved = await configure(
        form["flow_id"], {"users": users, "phone": "0049 (30) 555-0101"}
    )
    assert saved["type"] is FlowResultType.CREATE_ENTRY
    assert assistant.options["xplora_phones"] == {shared.id: "+49305550101"}
    await hass.async_block_till_done()
    dial = await command("call_target", entity_id=shared.entity_id)
    assert dial["result"] == {"number": "+49305550101"}
    rejected = await command("call_target", entity_id=private.entity_id)
    assert rejected["error"]["code"] == "unauthorized"
    media = AsyncMock()
    hass.data["xplora_watch_chat_actions"] = {
        "get_phrases": AsyncMock(return_value=["Test phrase"]),
        "send_media": media,
    }
    for entity_id, read_only in ((private.entity_id, False), (shared.entity_id, True)):
        denied = await command("send_media", read_only=read_only, entity_id=entity_id,
                               mime_type="image/jpeg", content_base64="AAA=")
        assert denied["error"]["code"] == "unauthorized"
    media.assert_not_awaited()
    assert [
        item["entity_id"] for item in (await command("threads"))["result"]["threads"]
    ] == [shared.entity_id]
    listed = (await command("threads", read_only=True))["result"]["threads"]
    assert [(item["entity_id"], item["read_only"]) for item in listed] == [
        (shared.entity_id, True)
    ]
    assert listed[0]["status_entities"] == {
        "battery": battery_row["entity_id"],
        "charging": shared_charging.entity_id,
        "tracker": shared_tracker.entity_id,
    }
    for kind, fields in [
        ("messages", {"refresh": True}),
        ("send", {"text": "No access"}),
    ]:
        assert not (await command(kind, entity_id=private.entity_id, **fields))[
            "success"
        ]
        assert not (
            await command(kind, entity_id=shared.entity_id, read_only=True, **fields)
        )["success"]
    assert not calls

    result = await command("messages", entity_id=shared.entity_id, read_only=True)
    assert [message["text"] for message in result["result"]["messages"]] == ["shared"]
    assert (await command("messages", entity_id=shared.entity_id, refresh=True))[
        "success"
    ]
    assert (await command("send", entity_id=shared.entity_id, text="Hello"))["success"]
    assert [call.service for call in calls] == ["read_message", "send_message"]
    assert all(call.context.user_id == member.id for call in calls)
    assert all(call.data["entity_id"] == [shared.entity_id] for call in calls)
    assert not (await command("enable", entity_id=shared.entity_id))["success"]

    await share_with([])
    assert (await command("threads"))["result"] == {"threads": []}
    assert not (await command("messages", entity_id=shared.entity_id))["success"]


async def test_arrival_conditions(hass: HomeAssistant) -> None:
    """Fail closed for unknown presence, check expiry and overnight boundaries."""
    from custom_components.chatassistant.websocket_xplora import _matches

    now = datetime(2026, 1, 1, 23)
    item = {
        "start": "22:00",
        "end": "07:00",
        "expires": "2026-01-01",
        "days": [3],
        "presence": "empty",
    }
    assert not _matches(hass, item, now)
    hass.states.async_set("person.example", "unknown")
    assert not _matches(hass, item, now)
    hass.states.async_set("person.example", "not_home")
    assert _matches(hass, item, now)
    assert not _matches(hass, item, now.replace(hour=7))
    assert not _matches(hass, dict(item, days=[4]), now)
    assert not _matches(hass, dict(item, expires="2025-12-31"), now)
    hass.states.async_set("person.example", "home")
    assert not _matches(hass, item, now)
    assert _matches(hass, dict(item, presence="person.example"), now)


async def test_watch_arrivals(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_admin_user: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Both triggers, per-watch opt-in, ordering, fallback, reload and quiet hours."""
    from custom_components.chatassistant import websocket_xplora as bridge

    phone = MockConfigEntry(
        domain="mobile_app", data={"user_id": hass_admin_user.id, "device_name": "Test"}
    )
    notify = AsyncMock()
    hass.data["mobile_app"] = {
        "config_entries": {"hook": phone},
        "notify": SimpleNamespace(
            registered_targets={"mobile_app_test": "hook"},
            async_send_message=notify,
        ),
    }
    assistant = MockConfigEntry(
        domain="chatassistant",
        data={},
        options={
            CONF_XPLORA_NOTIFY: True,
            CONF_XPLORA_NOTIFY_TARGETS: ["mobile_app_test"],
        },
    )
    assistant.add_to_hass(hass)
    xplora = MockConfigEntry(domain="xplora_watch", data={})
    xplora.add_to_hass(hass)
    watches = []
    for name in ("first", "second"):
        device = dr.async_get(hass).async_get_or_create(
            config_entry_id=xplora.entry_id,
            identifiers={("xplora_watch", name)},
            name=name,
        )
        watch = er.async_get(hass).async_get_or_create(
            "sensor",
            "xplora_watch",
            f"{name}_watch_message_account",
            config_entry=xplora,
            device_id=device.id,
            original_name="Message",
        )
        watches.append(watch)
        hass.states.async_set(
            watch.entity_id,
            "0",
            {
                "entry_id": xplora.entry_id,
                "wuid": name,
                "account_user_id": "account",
                "list": [],
            },
        )
    tracker = (
        er.async_get(hass)
        .async_get_or_create(
            "device_tracker",
            "xplora_watch",
            "first_watch_tracker_account",
            config_entry=xplora,
            device_id=watches[0].device_id,
        )
        .entity_id
    )
    hass.states.async_set(tracker, "not_home")
    assert await hass.config_entries.async_setup(assistant.entry_id)
    await hass.async_block_till_done()
    ws = await hass_ws_client()
    ids = count(1)

    async def command(action="list", **kwargs):
        await ws.send_json(
            {
                "id": next(ids),
                "type": "chatassistant/xplora/arrivals",
                "entity_id": watches[0].entity_id,
                "action": action,
                **kwargs,
            }
        )
        result = await ws.receive_json()
        assert result["success"], result
        return result["result"]

    assert not (await command())["enabled"]
    speaker = "media_player.test"
    await command("add", item={"player": speaker, "text": "once"})
    data = await command(
        "add", item={"player": speaker, "text": "again", "repeat": True}
    )
    await command("up", key=data["items"][1]["key"])
    await command("enable")
    hass.states.async_set(tracker, "home")
    await hass.async_block_till_done()
    assert len((await command())["items"]) == 2
    assert notify.await_count == 1
    assert "could not" in notify.await_args.args[0]
    hass.states.async_set(tracker, "not_home")
    assert await hass.config_entries.async_reload(assistant.entry_id)
    await hass.async_block_till_done()
    hass.states.async_set(speaker, "idle")
    announce = AsyncMock()
    hass.services.async_register("notify", "alexa_media_test", announce)

    def arrive(index):
        entity = watches[index].entity_id
        attrs = dict(hass.states.get(entity).attributes)
        attrs["list"] = [
            {
                "msgId": "new",
                "type": "TEXT",
                "create": 1_780_000_001,
                "sender": {"id": attrs["wuid"]},
                "data": {"text": "Bin da!"},
            }
        ]
        hass.states.async_set(entity, "1", attrs)

    arrive(1)
    await hass.async_block_till_done()
    announce.assert_not_called()
    arrive(0)
    await hass.async_block_till_done()
    assert [c.args[0].data["message"] for c in announce.await_args_list] == [
        "Welcome home, first!",
        "again",
        "once",
    ]
    assert "message played" in notify.await_args.args[0]
    assert [i["text"] for i in (await command())["items"]] == ["again"]
    hass.states.async_set(tracker, "home")
    await hass.async_block_till_done()
    assert announce.await_count == 3
    assert await hass.config_entries.async_reload(assistant.entry_id)
    monkeypatch.setattr(bridge, "in_quiet_time", lambda *_: True)
    hass.states.async_set(tracker, "not_home")
    hass.states.async_set(tracker, "home")
    await hass.async_block_till_done()
    assert announce.await_count == 3
    assert await hass.config_entries.async_unload(assistant.entry_id)
    assert bridge._ARRIVALS not in hass.data


async def test_arrival_audio(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_client_no_auth: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Test playback serves one WAV, expires its URL and keeps the one-shot."""
    from custom_components.chatassistant import websocket_xplora as bridge
    from custom_components.chatassistant.announce import VOLUME_DEFAULTS
    from homeassistant.components.media_player import MediaPlayerEntityFeature

    assert await async_setup_component(hass, "http", {})
    assistant = MockConfigEntry(
        domain="chatassistant",
        data={},
        options={**VOLUME_DEFAULTS, "announce_volume_enabled": True},
    )
    assistant.add_to_hass(hass)
    xplora = MockConfigEntry(domain="xplora_watch", data={})
    xplora.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=xplora.entry_id,
        identifiers={("xplora_watch", "test")},
    )
    watch = er.async_get(hass).async_get_or_create(
        "sensor",
        "xplora_watch",
        "test_watch_message_account",
        config_entry=xplora,
        device_id=device.id,
        original_name="Message",
    )
    assert await hass.config_entries.async_setup(assistant.entry_id)
    ws = await hass_ws_client()
    request = {"type": "chatassistant/xplora/arrivals", "entity_id": watch.entity_id}
    player = "media_player.test"
    levels = []

    def update_level(level: float) -> None:
        hass.states.async_set(
            player,
            "idle",
            {
                "is_volume_muted": False,
                "volume_level": level,
                "supported_features": MediaPlayerEntityFeature.VOLUME_SET,
            },
        )

    async def volume(call: ServiceCall) -> None:
        levels.append(call.data["volume_level"])
        update_level(levels[-1])

    update_level(0.17)
    hass.services.async_register("media_player", "volume_set", volume)
    client = await hass_client_no_auth()
    paths = []
    monkeypatch.setattr(bridge, "get_url", lambda _: "https://example.test")

    async def play(call: ServiceCall) -> None:
        path = call.data["media_content_id"].removeprefix("https://example.test")
        paths.append(path)
        response = await client.get(path)
        assert response.status == 200
        audio = await response.read()
        assert audio.startswith(b"RIFF") and audio[44:] == bytes(4)

    hass.services.async_register("media_player", "play_media", play)
    await ws.send_json(
        dict(
            request,
            id=1,
            action="add",
            item={
                "player": player,
                "audio": "AAAAAA==",
            },
        )
    )
    item = (await ws.receive_json())["result"]["items"][0]
    assert "audio" not in item
    await ws.send_json(dict(request, id=2, action="test", key=item["key"]))
    assert (await ws.receive_json())["result"]["items"] == [item]
    assert (await client.get(paths[0])).status == 404
    assert len(levels) == 2 and levels[0] > 0.17 and levels[1] == 0.17
    await ws.send_json(dict(request, id=3, action="delete", key=item["key"]))
    assert not (await ws.receive_json())["result"]["items"]


@pytest.mark.parametrize(
    "scenario",
    [
        "schedule",
        "away",
        "outside",
        "home",
        "holiday",
        "public",
        "school",
        "unavailable_calendar",
        "timed",
        "regular",
        "disabled_holidays",
        "quiet",
        "empty",
        "echo",
        "private",
        "local",
        "overnight",
    ],
)
async def test_arrival_check(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_admin_user: Any,
    monkeypatch: pytest.MonkeyPatch,
    scenario: str,
) -> None:
    """Exercise the per-watch schedule through chat, service and persisted deadlines."""
    from custom_components.chatassistant import websocket_xplora as bridge
    from homeassistant.auth.const import GROUP_ID_ADMIN
    from homeassistant.util import dt as dt_util

    other = await hass.auth.async_create_user("Other", group_ids=[GROUP_ID_ADMIN])
    parents = [hass_admin_user.id, other.id]
    phones = {
        str(i): MockConfigEntry(
            domain="mobile_app", data={"user_id": uid, "device_name": str(i)}
        )
        for i, uid in enumerate(parents)
    }
    targets = {"mobile_app_" + key: key for key in phones}
    notify = AsyncMock()
    hass.data["mobile_app"] = {
        "config_entries": phones,
        "notify": SimpleNamespace(
            registered_targets=targets,
            async_send_message=notify,
        ),
    }
    assistant = MockConfigEntry(
        domain="chatassistant",
        data={},
        options={
            CONF_XPLORA_NOTIFY: scenario != "local",
            bridge.CONF_ANONYMIZE_NOTIFICATIONS: scenario == "private",
            CONF_XPLORA_NOTIFY_TARGETS: list(targets),
        },
    )
    assistant.add_to_hass(hass)
    xplora = MockConfigEntry(domain="xplora_watch", data={})
    xplora.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=xplora.entry_id,
        identifiers={("xplora_watch", "test")},
        name="Watch",
    )

    def peer(role: str, domain: str = "sensor") -> str:
        return (
            er.async_get(hass)
            .async_get_or_create(
                domain,
                "xplora_watch",
                f"test_watch_{role}_account",
                config_entry=xplora,
                device_id=device.id,
                original_name=role.title(),
            )
            .entity_id
        )

    sensor = peer("message")
    tracker = peer("tracker", "device_tracker")
    hass.states.async_set(tracker, "home" if scenario == "home" else "School")
    hass.states.async_set(peer("battery"), "62")
    hass.states.async_set("calendar.test", "on" if scenario == "holiday" else "off")
    attrs = {
        "entry_id": xplora.entry_id,
        "wuid": "test",
        "account_user_id": "account",
        "list": [],
    }
    hass.states.async_set(sensor, "0", attrs)
    send = AsyncMock()
    hass.services.async_register("xplora_watch", "send_message", send)
    assert await hass.config_entries.async_setup(assistant.entry_id)
    await hass.async_block_till_done()
    ws = await hass_ws_client()
    ids = count(1)

    async def command(endpoint: str = "arrivals", **kwargs: Any) -> Any:
        await ws.send_json(
            {
                "id": next(ids),
                "type": "chatassistant/xplora/" + endpoint,
                "entity_id": sensor,
                **kwargs,
            }
        )
        result = await ws.receive_json()
        assert result["success"], result
        return result["result"]

    if scenario == "schedule":
        await ws.send_json(
            {
                "id": next(ids),
                "type": "chatassistant/xplora/arrivals",
                "entity_id": sensor,
                "action": "check",
                "check": {"enabled": True, "parents": [other.id, other.id]},
            }
        )
        assert (await ws.receive_json())["error"]["code"] == "invalid_format"
    assert (await command())["check"] is None
    now = dt_util.now().replace(hour=13, minute=20, second=0, microsecond=0)
    skip = scenario in {"public", "school", "unavailable_calendar", "timed", "regular"}
    if skip or scenario == "disabled_holidays":
        now = now.replace(year=2026, month=10, day=31 if scenario == "public" else 30)
        state = "on" if scenario in {"school", "timed", "disabled_holidays"} else "off"
        if scenario == "unavailable_calendar":
            state = STATE_UNAVAILABLE
        hass.states.async_set("calendar.school", state, {"all_day": scenario != "timed"})
    monkeypatch.setattr(dt_util, "now", lambda *args: now)
    plan = [""] * 7
    if scenario != "outside":
        plan[now.weekday()] = "23:55" if scenario == "overnight" else "13:30"
    result = await command(
        action="check",
        check={
            "enabled": True,
            "plan": plan,
            "parents": parents,
            "travel": 25,
            "calendar": "calendar.test",
            "holidays": skip,
            "region": "NI",
            "school_calendar": "calendar.school",
            "phrase": "Leaving",
            "echo": "media_player.test",
        },
        language="de",
    )
    assert result["labels"]["enable"] == "Ankunft prüfen"
    assert result["check"]["buffer"] == 15
    assert len(result["regions"]) == 16
    assert result["check"]["holidays"] is skip
    assert result["check"]["region"] == "NI"
    assert result["check"]["school_calendar"] == "calendar.school"

    async def message(text: str) -> None:
        row = {
            "msgId": text,
            "type": "TEXT",
            "create": int(now.timestamp()),
            "sender": {"id": "test"},
            "data": {"text": text},
        }
        hass.states.async_set(sensor, "1", {**attrs, "list": [row]})
        await hass.async_block_till_done()

    async def tick(hour: int, minute: int) -> None:
        nonlocal now
        now = now.replace(hour=hour, minute=minute)
        await hass.data[bridge._ARRIVALS].tick(dt_util.as_utc(now))
        await hass.async_block_till_done()

    if scenario == "overnight":
        await tick(23, 55)
        now += timedelta(days=1)
        await tick(0, 9)
        send.assert_not_called()
        await tick(0, 10)
        send.assert_awaited_once()
        await tick(0, 20)
        assert notify.await_count == 2
        hass.states.async_set(tracker, STATE_UNAVAILABLE)
        hass.states.async_set(tracker, "home")
        await tick(0, 21)
        assert notify.await_count == 4
        assert "All clear" in notify.await_args.args[0]
        await tick(0, 22)
        assert notify.await_count == 4
        await command(action="check", check={"enabled": False})
        return

    if scenario in ("private", "local"):
        hass.states.async_set(tracker, "not_home", {"address": "Example"})
        send.side_effect = bridge.HomeAssistantError("test")
        await tick(13, 45)
        await tick(13, 55)
        send.assert_awaited_once()
        if scenario == "local":
            notify.assert_not_called()
        else:
            assert notify.await_count == 2
            assert "Example" not in notify.await_args.args[0]
            assert "Watch" not in notify.await_args.args[0]
        notes = (await command("messages"))["messages"]
        assert len(notes) == 1 and "Example" in notes[0]["text"]
        await command(action="check", check={"enabled": False})
        return

    if scenario in ("quiet", "empty", "echo"):
        manager = hass.data[bridge._ARRIVALS]
        play = AsyncMock()
        monkeypatch.setattr(manager, "play", play)
        monkeypatch.setattr(bridge, "in_quiet_time", lambda *args: scenario == "quiet")
        hass.states.async_set(
            "person.test", "not_home" if scenario == "empty" else "home"
        )
        await message("Leaving!")
        if scenario == "echo":
            play.assert_awaited_once_with(
                {"player": "media_player.test", "text": "Watch is on the way."}
            )
        else:
            play.assert_not_called()
        assert notify.await_count == 2
        await tick(14, 0)
        send.assert_awaited_once()
        await message("Bin da!")
        await tick(14, 15)
        assert not any(
            row.get("call") or "hasn’t" in row["text"]
            for row in (await command("messages"))["messages"]
        )
        await command(action="check", check={"enabled": False})
        assert not any(
            row.get("notice") for row in (await command("messages"))["messages"]
        )
        return

    if scenario in ("away", "outside"):
        await message("Leaving!")
        assert notify.await_count == 2
        assert "13:45" in notify.await_args.args[0]
        notify.reset_mock()
    await tick(13, 44)
    send.assert_not_called()
    await tick(13, 45)
    if scenario in ("holiday", "school", "public"):
        send.assert_not_called()
        notify.assert_not_called()
    elif scenario == "home":
        send.assert_not_called()
        assert notify.await_count == 2
        assert "without pressing" in notify.await_args.args[0]
        await message("Bin da!")
        notify.reset_mock()
        now += timedelta(days=7)
        await tick(13, 45)
        assert notify.await_count == 2
    else:
        if scenario == "outside":
            await tick(14, 19)
            notify.assert_not_called()
            await tick(14, 20)
            send.assert_not_called()
        else:
            if scenario == "away":
                send.assert_not_called()
                await tick(14, 0)
            send.assert_awaited_once()
            assert "Bin da" in send.await_args.args[0].data["message"]
            manager = hass.data[bridge._ARRIVALS]
            assert await hass.config_entries.async_reload(assistant.entry_id)
            await hass.async_block_till_done()
            assert manager.cancel is None
            await tick(*((14, 9) if scenario == "away" else (13, 54)))
            notify.assert_not_called()
            await tick(*((14, 10) if scenario == "away" else (13, 55)))
            send.assert_awaited_once()
        await tick(14, 21)
        assert notify.await_count == 2
        assert "School" in notify.await_args.args[0]
        assert "62 %" in notify.await_args.args[0]
        notes = (await command("messages"))["messages"]
        assert not any(row.get("call") for row in notes)
        watch_id = er.async_get(hass).async_get(sensor).id
        hass.config_entries.async_update_entry(
            assistant,
            options={**assistant.options, "xplora_phones": {watch_id: "5550100"}},
        )
        await hass.async_block_till_done()
        notes = (await command("messages"))["messages"]
        assert sum(bool(row.get("call")) for row in notes) == 1
        await message("Bin da!")
        assert notify.await_count == 4
        assert "All clear" in notify.await_args.args[0]
        await tick(14, 30)
        assert notify.await_count == 4
    await command(action="check", check={"enabled": False})
    assert hass.data[bridge._ARRIVALS].cancel is None


@pytest.mark.parametrize(
    ("day", "region", "expected"),
    [
        ("2026-04-03", "NI", True),
        ("2026-04-05", "BB", True),
        ("2026-04-06", "BE", True),
        ("2026-05-14", "HH", True),
        ("2026-05-25", "HE", True),
        ("2026-06-04", "NW", True),
        ("2026-06-04", "NI", False),
        ("2026-10-31", "BY", False),
        ("2026-11-18", "SN", True),
        ("2026-11-19", "SN", False),
        ("2026-12-25", "TH", True),
    ],
)
def test_public_holidays(day: str, region: str, expected: bool) -> None:
    """Distinguish nationwide and state-specific holidays."""
    from custom_components.chatassistant.websocket_xplora import _public_holiday

    assert _public_holiday(datetime.fromisoformat(day).date(), region) is expected
