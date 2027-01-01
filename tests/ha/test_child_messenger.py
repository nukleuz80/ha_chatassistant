from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from telethon.tl.types import PeerUser, User
from test_announce_with_replies import _phones
from test_live_messengers import _attach_runtime_data

from custom_components.chatassistant.const import CONF_CHILD_MESSENGER
from custom_components.chatassistant.messenger import MessengerHub
from custom_components.chatassistant.messenger.base import STATUS_CONNECTED
from custom_components.chatassistant.messenger.telegram_user import TelegramUserModule
from custom_components.chatassistant.websocket_messenger import (
    async_setup_messenger_websocket,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.setup import async_setup_component

NOTIFY = (
    "custom_components.chatassistant.messenger.persistent_notification.async_create"
)
TIMER = "custom_components.chatassistant.messenger.monotonic"


async def test_child_messenger(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_user: Any,
    hass_read_only_access_token: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Exercise the options flow, the card API and a still-open subscription."""
    assert await async_setup_component(hass, "websocket_api", {})
    # Register frontend routes before the first WebSocket client freezes the router.
    assert await async_setup_component(hass, "frontend", {})
    assert await async_setup_component(hass, "panel_custom", {})
    hub = MessengerHub(hass)
    entry = _attach_runtime_data(hass, messenger_hub=hub)
    entry.runtime_data.session_manager.async_unload = AsyncMock()
    await hub.async_start({}, entry=entry)
    module = TelegramUserModule(hass, hub, 1, "test", "test")
    hub.modules["telegram"] = module
    module.status = STATUS_CONNECTED
    module._user_id = 55
    client = module._client = MagicMock()

    async def dialogs(limit: int) -> Any:
        assert limit == 200
        for peer in (
            User(11, contact=True),
            User(22, contact=True, bot=True),
            User(33, contact=False),
            User(55, contact=True),
            User(66, contact=True, verified=True),
            PeerUser(77),
        ):
            yield SimpleNamespace(entity=peer, name="Test")

    client.disconnect = AsyncMock()
    client.iter_dialogs = dialogs
    assert await module.async_child_contacts() == {"11": "Test"}
    async_setup_messenger_websocket(hass)
    guest = await hass_ws_client(hass, hass_read_only_access_token)
    admin = await hass_ws_client(hass)
    seq = 0

    async def command(name: str, **data: Any) -> Any:
        nonlocal seq
        seq += 1
        await guest.send_json(
            {"id": seq, "type": f"chatassistant/messenger/{name}", **data}
        )
        return await guest.receive_json()

    async def configure(**data: Any) -> None:
        api = hass.config_entries.options
        flow = await api.async_init(entry.entry_id)
        fid = flow["flow_id"]
        await api.async_configure(fid, {"next_step_id": "messengers"})
        form = await api.async_configure(fid, {"next_step_id": CONF_CHILD_MESSENGER})
        assert form["step_id"] == CONF_CHILD_MESSENGER
        saved = await api.async_configure(fid, data)
        assert saved["type"] == "create_entry"
        await hass.async_block_till_done()

    # Reading the modules without contacts is quiet: no tab, no logged error
    assert (await command("modules"))["result"] == []
    assert "Unauthorized" not in caplog.text
    for action in ("subscribe", "chats"):
        response = await command(action)
        assert response["error"]["code"] == "unauthorized", response
    uid = hass_read_only_user.id
    await configure(user=uid, contacts=["11"])
    assert entry.options[CONF_CHILD_MESSENGER] == {
        "user": uid,
        "account": 55,
        "contacts": {"11": "Test"},
        "parent_phones": [],
        "limit_10min": 20,
        "limit_24h": 200,
    }
    assert (await command("modules"))["result"] == [
        {
            "key": "telegram",
            "name": "Telegram",
            "status": STATUS_CONNECTED,
            "capabilities": [],
            "send_typing": False,
        }
    ]
    assert (await command("chats"))["result"]["chats"] == [
        {
            "module": "telegram",
            "id": "11",
            "kind": "user",
            "name": "Test",
            "unread": 0,
        }
    ]
    target = {"module": "telegram", "chat_id": "11"}
    for action, extra in (
        ("messages", {"chat_id": "33"}),
        ("messages", {"archive_context_id": "1"}),
        ("messages", {"before": "arch:1"}),
        ("send", {"module": "signal", "text": "test"}),
        ("send", {"chat_id": "-11", "text": "test"}),
        ("send", {"reply_to": "123", "text": "test"}),
        ("send", {"mentions": [{"id": "33"}], "text": "test"}),
        ("contacts", {}),
    ):
        data = {"module": "telegram"} if action == "contacts" else target
        response = await command(action, **{**data, **extra})
        assert response["error"]["code"] == "unauthorized", response
    client.get_messages.assert_not_called()
    client.send_message.assert_not_called()

    def message(**changes: Any) -> SimpleNamespace:
        return SimpleNamespace(
            **{
                "chat_id": 11,
                "sender_id": 11,
                "out": False,
                "id": 8,
                "message": "Test",
                "date": datetime.now(UTC),
                "fwd_from": None,
                "media": None,
                **changes,
            }
        )

    client.get_messages = AsyncMock(
        return_value=[
            message(),
            message(sender_id=33),
            message(chat_id=33),
            message(fwd_from=True),
            message(media=True),
        ]
    )
    history = (await command("messages", **target))["result"]["messages"]
    assert len(history) == 1 and history[0]["text"] == "Test"
    client.get_messages.assert_awaited_once_with(PeerUser(11), limit=40, max_id=0)
    client.send_message = AsyncMock(return_value=message(out=True))
    sent = await command("send", **target, text="Test")
    assert sent["result"]["message"]["out"]
    client.send_message.assert_awaited_once_with(
        PeerUser(11), "Test", parse_mode=None, link_preview=False
    )
    await configure(user=uid, contacts=["11"], limit_10min=1, limit_24h=0)
    await configure(user=uid, contacts=["11"])
    assert entry.options[CONF_CHILD_MESSENGER]["limit_10min"] == 1
    assert entry.options[CONF_CHILD_MESSENGER]["limit_24h"] == 0
    with patch(NOTIFY) as notify:
        for language, expected in (
            ("de", "Zu viele Nachrichten. Versuch es später noch einmal."),
            ("en", "Too many messages. Please try again later."),
        ):
            hass.config.language = language
            blocked = await command("send", **target, text="private")
            assert blocked["error"] == {"code": "rate_limited", "message": expected}
        notify.assert_called_once()
        assert "10 Minuten" in notify.call_args.args[1]
        assert "private" not in str(notify.call_args)
    client.send_message.assert_awaited_once()
    assert (await command("messages", **target))["success"]
    phones = ["mobile_app_first", "mobile_app_second"]
    for name in ("First", "Second"):
        MockConfigEntry(domain="mobile_app", data={"device_name": name}).add_to_hass(
            hass
        )
        hass.services.async_register(
            "notify", f"mobile_app_{name.lower()}", AsyncMock()
        )
    push = _phones(hass)
    await configure(
        user=uid, contacts=["11"], limit_10min=0, limit_24h=1, parent_phones=phones
    )
    hass.services.async_remove("notify", phones[1])
    await configure(user=uid, contacts=["11"])
    assert entry.options[CONF_CHILD_MESSENGER]["parent_phones"] == phones
    with patch(NOTIFY) as notify:
        for _ in range(2):
            blocked = await command("send", **target, text="private")
            assert blocked["error"]["code"] == "rate_limited"
        await hass.async_block_till_done()
        notify.assert_not_called()
    assert push.await_count == 2
    assert {call.kwargs["target"][0] for call in push.await_args_list} == {
        "first",
        "second",
    }
    for call in push.await_args_list:
        assert call.kwargs["title"] == "Child messenger"
        assert call.args[0] == (
            f"{hass_read_only_user.name} reached the message limit for Test "
            "(1 in 24 hours)."
        )
    assert "private" not in str(push.await_args_list)
    await configure(user=uid, contacts=["11"], limit_24h=0, parent_phones=[])
    assert entry.options[CONF_CHILD_MESSENGER]["parent_phones"] == []
    assert (await command("send", **target, text="Test"))["success"]
    client.get_messages.side_effect = ValueError("private")
    failure = await command("messages", **target)
    assert failure["error"]["code"] == "messenger_error"
    assert "private" not in str(failure)

    async def revoke_during_read(*args: Any, **kwargs: Any) -> list[Any]:
        profile = {**entry.options[CONF_CHILD_MESSENGER], "contacts": {"88": "Other"}}
        hass.config_entries.async_update_entry(
            entry, options={CONF_CHILD_MESSENGER: profile}
        )
        return [message()]

    client.get_messages.side_effect = revoke_during_read
    assert (await command("messages", **target))["error"]["code"] == "unauthorized"
    await configure(user=uid, contacts=["11"])
    assert (await command("subscribe"))["success"]
    await admin.send_json({"id": 1, "type": "chatassistant/messenger/subscribe"})
    assert (await admin.receive_json())["success"]

    def emit(**extra: Any) -> None:
        hub.emit(
            {
                "type": "message",
                "module": "telegram",
                "message": {**history[0], "reply": {"text": "private"}, **extra},
            }
        )

    emit(chat_id="33")
    assert (await admin.receive_json())["event"]["message"]["chat_id"] == "33"
    hub.emit({"type": "sent", "module": "telegram", "message": history[0]})
    emit(forwarded=True)
    emit()
    event = (await guest.receive_json())["event"]
    assert event["message"] == history[0]
    assert "private" not in str(event)
    assert not hub.child_contacts("different-user", 55)
    module._user_id = None
    assert (await command("modules"))["result"] == []
    module._user_id = 99
    assert (await command("modules"))["result"] == []
    module._user_id = 55
    await configure(user=uid, contacts=[])
    emit()
    assert (await command("messages", **target))["error"]["code"] == "unauthorized"
    await configure(user=uid, contacts=["11"])
    client.iter_dialogs = MagicMock(side_effect=TimeoutError)
    await configure(revoke=True)
    assert entry.options[CONF_CHILD_MESSENGER] == {}
    await hub.async_stop()


async def test_parallel_child_sends(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_user: Any,
    hass_read_only_access_token: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A pending Telegram call reserves the last slot across connections."""
    assert await async_setup_component(hass, "websocket_api", {})
    hub = MessengerHub(hass)
    entry = _attach_runtime_data(hass, messenger_hub=hub)
    profile = {
        "user": hass_read_only_user.id,
        "account": 55,
        "contacts": {"11": "Test"},
        "parent_phones": ["mobile_app_first", "mobile_app_second"],
        "limit_10min": 0,
        "limit_24h": 1,
    }
    hass.config_entries.async_update_entry(
        entry, options={CONF_CHILD_MESSENGER: profile}
    )
    await hub.async_start({}, entry=entry)
    module = TelegramUserModule(hass, hub, 1, "test", "test")
    hub.modules["telegram"] = module
    module.status = STATUS_CONNECTED
    module._user_id = 55
    async_setup_messenger_websocket(hass)
    first = await hass_ws_client(hass, hass_read_only_access_token)
    second = await hass_ws_client(hass, hass_read_only_access_token)
    request = {
        "id": 1,
        "type": "chatassistant/messenger/send",
        "module": "telegram",
        "chat_id": "11",
        "text": "Test",
    }
    started = asyncio.Event()
    release = asyncio.Event()
    push = _phones(hass)

    async def deliver(message: str, *, target: list[str], title: str) -> None:
        if target == ["first"]:
            await release.wait()
            raise RuntimeError(f"private provider error: {message}")

    push.side_effect = deliver

    async def send(*args: Any) -> list[Any]:
        started.set()
        await release.wait()
        return []

    with (
        patch.object(module, "async_child_texts", side_effect=send) as telegram,
        patch(NOTIFY) as notify,
    ):
        async with asyncio.timeout(5):
            await first.send_json(request)
            await started.wait()
            await second.send_json(request)
            assert (await second.receive_json())["error"]["code"] == "rate_limited"
            release.set()
            assert (await first.receive_json())["success"]
        telegram.assert_awaited_once()
        await hass.async_block_till_done()
        notify.assert_not_called()
    assert push.await_count == 2
    assert "parent push failed (RuntimeError)" in caplog.text
    assert "private provider error" not in caplog.text
    assert push.await_args.args[0] not in caplog.text
    await hub.async_stop()


async def test_parent_push_privacy(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """Keep identifiers private and skip unavailable and child-owned devices."""
    hass.config.language = "de"
    hub = MessengerHub(hass)
    entry = _attach_runtime_data(hass, messenger_hub=hub)
    push = _phones(hass)
    profile = {
        "user": "second",
        "contacts": {"12345": "12345", "67890": "Test (+00 123-456)"},
        "limit_10min": 1,
        "parent_phones": [
            "mobile_app_missing",
            "mobile_app_second",
            "mobile_app_first",
            "mobile_app_first",
        ],
    }
    hass.config_entries.async_update_entry(
        entry, options={CONF_CHILD_MESSENGER: profile}
    )
    await hub.async_start({}, entry=entry)
    with patch(TIMER) as clock, patch(NOTIFY) as notify:
        for now, chat_id in ((0, "12345"), (0, "67890"), (600, "12345")):
            clock.return_value = now
            await hub.async_check_child_send(chat_id)
            for _ in range(2):
                with pytest.raises(ServiceValidationError):
                    await hub.async_check_child_send(chat_id)
            await hass.async_block_till_done()
        notify.assert_not_called()
    assert push.await_count == 3
    for call in push.await_args_list:
        assert call.kwargs == {"target": ["first"], "title": "Kinder-Messenger"}
        assert call.args[0] == (
            "Das Kind hat das Sendelimit für einen Kontakt erreicht (1 in 10 Minuten)."
        )
    assert "parent phone unavailable or invalid" in caplog.text
    assert "mobile_app_missing" not in caplog.text
    await hub.async_stop()


@pytest.mark.parametrize(
    ("limit", "seconds", "step"),
    [(20, 600, 1), (200, 86400, 60)],
)
async def test_child_send_windows(
    hass: HomeAssistant, limit: int, seconds: int, step: int
) -> None:
    """Existing grants get rolling defaults per child and contact."""
    hub = MessengerHub(hass)
    entry = _attach_runtime_data(hass, messenger_hub=hub)
    await hub.async_start({}, entry=entry)

    def select_child(user: str) -> None:
        hass.config_entries.async_update_entry(
            entry, options={CONF_CHILD_MESSENGER: {"user": user}}
        )

    async def blocked() -> None:
        with pytest.raises(ServiceValidationError) as err:
            await hub.async_check_child_send("11")
        assert err.value.translation_key == "child_send_limit"

    select_child("first")
    with patch(TIMER) as clock, patch(NOTIFY) as notify:
        for index in range(limit):
            clock.return_value = index * step
            await hub.async_check_child_send("11")
        await blocked()
        await hub.async_check_child_send("22")
        select_child("second")
        await hub.async_check_child_send("11")
        select_child("first")
        clock.return_value = seconds - 1
        await blocked()
        notify.assert_called_once()
        # Exactly one slot expires, even though the next send is still blocked.
        clock.return_value = seconds
        await hub.async_check_child_send("11")
        await blocked()
        notify.assert_called_once()
        for index in range(1, limit):
            clock.return_value = seconds + index * step
            await hub.async_check_child_send("11")
        await blocked()
        assert notify.call_count == 2
    await hub.async_stop()


async def test_child_unread(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    hass_read_only_user: Any,
    hass_read_only_access_token: str,
) -> None:
    """Count the child's own unread texts, apart from Telegram's shared state."""
    assert await async_setup_component(hass, "websocket_api", {})
    hub = MessengerHub(hass)
    entry = _attach_runtime_data(hass, messenger_hub=hub)
    uid = hass_read_only_user.id
    profile = {"user": uid, "account": 55, "contacts": {"11": "Test", "22": "Other"}}

    def grant(**changes: Any) -> None:
        hass.config_entries.async_update_entry(
            entry, options={CONF_CHILD_MESSENGER: {**profile, **changes}}
        )

    async def start() -> TelegramUserModule:
        await hub.async_start({}, entry=entry)
        module = TelegramUserModule(hass, hub, 1, "test", "test")
        hub.modules["telegram"] = module
        module.status = STATUS_CONNECTED
        module._user_id = 55
        hub.emit({"type": "status", **module.as_dict()})
        return module

    module = await start()
    async_setup_messenger_websocket(hass)
    child = await hass_ws_client(hass, hass_read_only_access_token)
    seq = 0

    async def command(name: str, **data: Any) -> Any:
        nonlocal seq
        seq += 1
        await child.send_json(
            {"id": seq, "type": f"chatassistant/messenger/{name}", **data}
        )
        return await child.receive_json()

    def emit(chat_id: str = "11", **extra: Any) -> None:
        item = {"module": "telegram", "chat_id": chat_id, "id": 1, "text": "private"}
        hub.emit({"type": "message", "module": "telegram", "message": item | extra})

    async def total() -> int:
        return (await asyncio.wait_for(child.receive_json(), 3))["event"]["total"]

    emit()
    # Without contacts the sidebar counter subscribes quietly and hears nothing
    assert (await command("subscribe_unread"))["success"]
    with pytest.raises(TimeoutError):
        await asyncio.wait_for(child.receive_json(), 0.2)
    grant()
    emit()
    assert (await command("subscribe_unread"))["success"]
    assert await total() == 1
    for extra in ({"out": True}, {"media": "image"}, {"deleted": True}, {"text": ""}):
        emit(**extra)
    emit("33")
    emit("22")
    assert await total() == 2
    chats = (await command("chats"))["result"]["chats"]
    assert [chat["unread"] for chat in chats] == [1, 1]

    await hub.async_stop()
    stored = hass_storage["chatassistant.child_unread"]["data"]
    assert stored == {"user": uid, "account": 55, "counts": {"11": 1, "22": 1}}
    module = await start()
    # Not connected for a moment, then the saved numbers are back.
    assert [await total(), await total()] == [0, 2]

    target = {"module": "telegram", "chat_id": "11"}
    with patch.object(module, "async_mark_read") as telegram:
        assert (await command("mark_read", module="signal", chat_id="11"))["error"]
        assert (await command("mark_read", **target | {"chat_id": "33"}))["error"]
        await child.send_json(
            {"id": 90, "type": "chatassistant/messenger/mark_read", **target}
        )
        assert await total() == 1
        assert (await child.receive_json())["result"] == {"suppressed": True}
        telegram.assert_not_called()
    seq = 90
    grant(contacts={"11": "Test"})
    assert hub.child_unread.total(uid) == 0
    assert hub.child_unread.total("other-user") == 0
    grant(account=66)
    module._user_id = 66
    emit()
    assert hub.child_unread.counts(uid) == {"11": 1}
    await hub.async_stop()
