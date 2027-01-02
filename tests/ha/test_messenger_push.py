"""New messenger messages on the phone, answered from the notification."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from datetime import UTC, datetime, timedelta
import logging
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_live_privacy_v3 import _setup

from custom_components.chatassistant.messenger import (
    MessengerHub,
    push as module_under_test,
)
from custom_components.chatassistant.messenger.base import STATUS_CONNECTED
from custom_components.chatassistant.runtime_data import require_runtime_data
from homeassistant.auth.const import GROUP_ID_USER
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import Context, HomeAssistant

CHAT = "49123456789@c.us"
OPTIONS = {"messenger_push_targets": ["mobile_app_mine", "mobile_app_guest"]}


class Phones:
    """Two registered phones: one of an administrator, one of a plain user."""

    def __init__(self, hass: HomeAssistant, admin: str, guest: str) -> None:
        self.hass = hass
        self.admin = admin
        self.guest = guest
        self.send = AsyncMock()
        hass.data["mobile_app"] = {
            "config_entries": {
                f"hook-{name}": MockConfigEntry(
                    domain="mobile_app", data={"device_name": name, "user_id": user}
                )
                for name, user in (("Mine", admin), ("Guest", guest))
            },
            "notify": SimpleNamespace(
                registered_targets={
                    "mobile_app_mine": "hook-Mine",
                    "mobile_app_guest": "hook-Guest",
                },
                async_send_message=self.send,
            ),
        }

    async def settle(self) -> None:
        await self.hass.async_block_till_done(wait_background_tasks=True)
        for _ in range(8):
            await module_under_test.asyncio.sleep(0.01)
        await self.hass.async_block_till_done(wait_background_tasks=True)

    @property
    def shown(self) -> list[tuple[str, str]]:
        """Title and text of every push, without the ones that clear."""
        return [
            (call.kwargs["title"], call.args[0])
            for call in self.send.await_args_list
            if "title" in call.kwargs
        ]

    @property
    def cleared(self) -> int:
        return sum(
            call.args[0] == "clear_notification" for call in self.send.await_args_list
        )

    @property
    def action(self) -> str:
        """The reply button of the latest push."""
        latest = [c for c in self.send.await_args_list if "title" in c.kwargs][-1]
        return str(latest.kwargs["data"]["actions"][0]["action"])

    async def reply(self, action: str, text: str, user: str | None = None) -> None:
        self.hass.bus.async_fire(
            "mobile_app_notification_action",
            {"action": action, "reply_text": text},
            context=Context(user_id=user or self.admin),
        )
        await self.settle()


@pytest.fixture(autouse=True)
def fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(module_under_test, "DELAY", 0.0)
    monkeypatch.setattr(module_under_test, "PAUSE", 0.0)


@pytest.fixture
async def phones(hass: HomeAssistant, hass_admin_user: Any) -> AsyncGenerator[Phones]:
    guest = await hass.auth.async_create_user("Guest", group_ids=[GROUP_ID_USER])
    yield Phones(hass, hass_admin_user.id, guest.id)


async def _start(
    hass: HomeAssistant, **options: Any
) -> tuple[MockConfigEntry, MessengerHub, AsyncMock]:
    entry = await _setup(hass, **{**OPTIONS, **options})
    hub = require_runtime_data(hass).messenger_hub
    module = AsyncMock(
        key="whatsapp", capabilities=frozenset(), status=STATUS_CONNECTED
    )
    module.name = "WhatsApp"
    module.async_list_chats.return_value = [{"id": "quiet@c.us", "muted": True}]
    module.async_send_text.side_effect = lambda chat_id, text, _reply: {
        "module": "whatsapp",
        "chat_id": chat_id,
        "id": "true_x_9",
        "text": text,
        "out": True,
    }
    hub.modules["whatsapp"] = module
    return entry, hub, module


def _emit(
    hub: MessengerHub,
    text: str = "Kommst du?",
    *,
    mid: str = "false_x_1",
    chat_id: str = CHAT,
    kind: str = "user",
    name: str = "Anna",
    age: int = 0,
    **extra: Any,
) -> None:
    hub.emit(
        {
            "type": "message",
            "module": "whatsapp",
            "chat": {"id": chat_id, "name": name, "kind": kind},
            "message": {
                "module": "whatsapp",
                "chat_id": chat_id,
                "id": mid,
                "text": text,
                "out": False,
                "sender": "Anna",
                "ts": (datetime.now(UTC) - timedelta(seconds=age)).isoformat(),
                **extra,
            },
        }
    )


async def test_push_and_reply(
    hass: HomeAssistant, phones: Phones, caplog: pytest.LogCaptureFixture
) -> None:
    """The administrator gets the message, the answer goes to the same chat."""
    caplog.set_level(logging.DEBUG)
    _, hub, module = await _start(hass)
    # With read receipts, the messenger marks the chat as read as well
    require_runtime_data(hass).session_manager.messenger_send_read_receipts = True
    _emit(hub)
    await phones.settle()
    assert phones.shown == [("Anna · WhatsApp", "„Kommst du?“")]
    call = phones.send.await_args
    assert call.kwargs["target"] == ["hook-Mine"]
    data = call.kwargs["data"]
    assert "ca_tab=chat%3Awhatsapp" in data["url"]
    assert data["url"] == data["clickAction"]
    # Neither the link nor the tag shows whom the chat is with
    assert "49123456789" not in str(call)
    assert data["actions"][0]["behavior"] == "textInput"

    action = phones.action
    await phones.reply(action, "  Bin gleich da  ")
    module.async_send_text.assert_awaited_once_with(CHAT, "Bin gleich da", None)
    module.async_mark_read.assert_awaited_once_with(CHAT)
    assert phones.cleared == 1
    # Once only: a second tap must not send it again, but says so
    await phones.reply(action, "Bin gleich da")
    module.async_send_text.assert_awaited_once()
    assert len(phones.shown) == 2
    own = [r for r in caplog.records if r.name.startswith("custom_components")]
    assert not any(
        part in r.getMessage() for r in own for part in ("Kommst", "gleich da", "49123")
    )


async def test_reply_only_by_the_phones_own_user(
    hass: HomeAssistant, phones: Phones
) -> None:
    """Other accounts cannot answer, and foreign or empty actions do nothing."""
    _, hub, module = await _start(hass)
    _emit(hub)
    await phones.settle()
    action = phones.action
    other = await hass.auth.async_create_user("Other", group_ids=["system-admin"])
    for user, name, text in (
        (phones.guest, action, "x"),
        (other.id, action, "x"),
        (phones.admin, action, "   "),
        (phones.admin, "SOMETHING", "x"),
        ("missing", action, "x"),
    ):
        await phones.reply(name, text, user)
    module.async_send_text.assert_not_awaited()
    assert len(phones.shown) == 1
    await phones.reply(action, "Ja")
    module.async_send_text.assert_awaited_once()


@pytest.mark.parametrize("case", ["offline", "error", "restart", "expired", "long"])
async def test_lost_reply_is_reported(
    hass: HomeAssistant, phones: Phones, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    """An answer that did not go out never disappears silently."""
    _, hub, module = await _start(hass)
    if case == "expired":
        monkeypatch.setattr(module_under_test, "REPLY_TTL", -1)
    _emit(hub)
    await phones.settle()
    action = phones.action
    text = "x" * 5000 if case == "long" else "Ja"
    if case == "offline":
        module.status = "error"
    elif case == "error":
        module.async_send_text.side_effect = RuntimeError("Ja")
    elif case == "restart":
        action = f"{module_under_test.ACTION}gone"
    await phones.reply(action, text)
    assert phones.shown[-1][0] == "Reply not confirmed"
    assert module.async_send_text.await_count == (case == "error")


async def test_read_failure_keeps_the_answer(
    hass: HomeAssistant, phones: Phones
) -> None:
    """The answer arrived, so a failed read mark is not reported."""
    _, hub, module = await _start(hass)
    require_runtime_data(hass).session_manager.messenger_send_read_receipts = True
    module.async_mark_read.side_effect = RuntimeError
    module.async_send_text.side_effect = None
    module.async_send_text.return_value = {"id": None}
    _emit(hub)
    await phones.settle()
    await phones.reply(phones.action, "Ja")
    module.async_send_text.assert_awaited_once()
    assert len(phones.shown) == 1
    assert phones.cleared == 1


async def test_what_is_not_reported(hass: HomeAssistant, phones: Phones) -> None:
    """Own, old, muted, archived, deleted and foreign messages stay silent."""
    _, hub, _ = await _start(hass, messenger_push_modules=["whatsapp"])
    data = require_runtime_data(hass)
    data.session_manager.user_mutes.set_mute(
        phones.admin, "chats", "whatsapp:ca@c.us", "8h"
    )
    _emit(hub, mid="1", out=True)
    _emit(hub, mid="2", age=3600)
    _emit(hub, mid="3", chat_id="quiet@c.us")
    _emit(hub, mid="4", chat_id="ca@c.us")
    _emit(hub, mid="5", chat_id="group@g.us", kind="group")
    _emit(hub, mid="6", chat_id="import_1")
    _emit(hub, mid="7", group_event={"type": "name"})
    hub.emit({"type": "message", "module": "matrix", "chat": {}})
    hub.emit(
        {
            "type": "message",
            "module": "telegram",
            "message": {"chat_id": "1", "id": 1, "text": "x", "out": False},
        }
    )
    await phones.settle()
    phones.send.assert_not_awaited()


async def test_groups(hass: HomeAssistant, phones: Phones) -> None:
    """A mention always counts, everything else only if chosen. Channels are read-only."""
    entry, hub, _ = await _start(hass)
    group = {"chat_id": "group@g.us", "kind": "group", "name": "Ausflug"}
    _emit(hub, "Hallo @du", mentioned_me=True, **group)
    await phones.settle()
    assert phones.shown == [("Ausflug · WhatsApp", "„Anna: Hallo @du“")]
    await hub.push.async_stop()
    hub.push.start({**entry.options, "messenger_push_groups": True})
    _emit(hub, "Wer fährt?", mid="2", **group)
    _emit(hub, "News", mid="3", chat_id="c", kind="channel", name="Kanal")
    await phones.settle()
    assert {title for title, _ in phones.shown[1:]} == {
        "Ausflug · WhatsApp",
        "Kanal · WhatsApp",
    }
    actions = ["actions" in c.kwargs["data"] for c in phones.send.await_args_list[1:]]
    assert sorted(actions) == [False, True]


async def test_burst_read_and_deleted(
    hass: HomeAssistant, phones: Phones, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A burst is one push with the latest texts; reading or deleting removes it."""
    _, hub, _ = await _start(hass)
    monkeypatch.setattr(module_under_test, "DELAY", 0.03)
    for number in range(5):
        _emit(hub, f"Nr {number}", mid=f"false_x_{number}")
    _emit(hub, "Nr 4", mid="false_x_4")
    await phones.settle()
    await phones.settle()
    assert phones.shown == [("Anna · WhatsApp", "„Nr 2“\n„Nr 3“\n„Nr 4“")]
    hub.emit({"type": "read", "module": "whatsapp", "chat_id": CHAT, "outbox": True})
    await phones.settle()
    assert not phones.cleared
    hub.emit({"type": "read", "module": "whatsapp", "chat_id": CHAT})
    await phones.settle()
    assert phones.cleared == 1

    _emit(hub, "Ups", mid="false_x_7")
    await phones.settle()
    await phones.settle()
    hub.emit_deleted("whatsapp", CHAT, "false_x_7")
    await phones.settle()
    assert phones.cleared == 2

    # Read on the screen before the push went out
    count = phones.send.await_count
    _emit(hub, "Gelesen", mid="false_x_8")
    hub.emit({"type": "read", "module": "whatsapp", "chat_id": CHAT})
    await phones.settle()
    assert phones.send.await_count == count


async def test_read_while_sending(hass: HomeAssistant, phones: Phones) -> None:
    """A push that was overtaken by reading is taken back."""
    _, hub, _ = await _start(hass)

    async def read(message: str, **_kwargs: Any) -> None:
        if message != "clear_notification":
            hub.emit({"type": "read", "module": "whatsapp", "chat_id": CHAT})

    phones.send.side_effect = read
    _emit(hub)
    await phones.settle()
    assert phones.send.await_args_list[-1].args[0] == "clear_notification"


@pytest.mark.parametrize(
    ("extra", "expected"),
    [
        ({"media": "photo"}, "„📷 Photo“"),
        ({"media": "sticker"}, "„New message“"),
        ({"media": "photo", "view_once": True, "text": "geheim"}, "„New message“"),
    ],
)
async def test_messages_without_text(
    hass: HomeAssistant, phones: Phones, extra: dict[str, Any], expected: str
) -> None:
    """Attachments get a label, view-once content never leaves the messenger."""
    _, hub, _ = await _start(hass)
    text = extra.pop("text", "")
    _emit(hub, text, **extra)
    await phones.settle()
    assert phones.shown[0][1] == expected


async def test_anonymous_and_quiet(hass: HomeAssistant, phones: Phones) -> None:
    """Hidden names mean no reply field; quiet devices keep the phone quiet."""
    await _start(hass)
    data = require_runtime_data(hass)
    manager = data.session_manager
    manager.anonymize_notifications = True
    manager._stations["s"] = SimpleNamespace(
        station_id="s", is_remote=False, user_id=phones.admin
    )
    manager.quiet.set("s", "1h")
    _emit(data.messenger_hub)
    await phones.settle()
    call = phones.send.await_args
    assert call.kwargs["title"] == "New messenger message"
    assert "Anna" not in str(call) and "Kommst" not in str(call)
    assert "actions" not in call.kwargs["data"]
    assert "icon_url" not in call.kwargs["data"]
    assert call.kwargs["data"]["push"]["sound"] == "none"
    del manager._stations["s"]


async def test_failures_and_limits(
    hass: HomeAssistant, phones: Phones, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A broken gateway or phone does not stop the next message."""
    _, hub, module = await _start(hass)
    monkeypatch.setattr(module_under_test, "MAX_CHATS", 1)
    monkeypatch.setattr(module_under_test, "MAX_REPLIES", 1)
    module.async_list_chats.side_effect = RuntimeError
    phones.send.side_effect = RuntimeError
    _emit(hub, "y" * 900)
    await phones.settle()
    assert len(phones.shown[0][1]) == module_under_test.MAX_LINE + 2
    assert not hub.push._replies
    phones.send.side_effect = None
    _emit(hub, mid="2", chat_id="b")
    _emit(hub, mid="3", chat_id="c")
    await phones.settle()
    assert len(hub.push._pending) == 1
    _emit(hub, mid="4", chat_id="d")
    await phones.settle()
    assert len(hub.push._replies) == 1
    hass.data["mobile_app"]["notify"] = None
    _emit(hub, mid="5", chat_id="d")
    await phones.settle()


async def test_unload_and_off(hass: HomeAssistant, phones: Phones) -> None:
    """Nothing listens without phones, and unloading drops a waiting push."""
    entry, hub, _ = await _start(hass)
    _emit(hub)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED
    await phones.settle()
    phones.send.assert_not_awaited()
    off = MessengerHub(hass)
    off.push.start({})
    assert not off.push._listeners


async def test_push_icon_per_module_and_static_route(
    hass: HomeAssistant, phones: Phones, hass_client_no_auth: Any
) -> None:
    """Every messenger module sends its own versioned path icon_url served publicly."""
    from custom_components.chatassistant.const import (
        CONF_MESSENGER_PUSH_MODULES,
        DEFAULT_MESSENGER_PUSH_MODULES,
        MESSENGER_PUSH_MODULES,
        PUSH_ICONS_URL_BASE,
        PUSH_ICONS_VERSION,
    )

    seven_keys = (
        "telegram",
        "whatsapp",
        "signal",
        "matrix",
        "discord",
        "facebook",
        "playstation",
    )
    assert set(MESSENGER_PUSH_MODULES) == set(seven_keys)
    assert "facebook" not in DEFAULT_MESSENGER_PUSH_MODULES
    assert "playstation" not in DEFAULT_MESSENGER_PUSH_MODULES

    _, hub, _ = await _start(hass)
    # Existing installation without CONF_MESSENGER_PUSH_MODULES does not push facebook
    assert "facebook" not in hub.push._modules
    # Opting into all seven enables them
    hub.push.start(
        {
            "messenger_push_targets": list(hub.push._targets),
            CONF_MESSENGER_PUSH_MODULES: list(seven_keys),
        }
    )
    client = await hass_client_no_auth()

    for idx, mod_key in enumerate(seven_keys):
        mod = SimpleNamespace(
            key=mod_key,
            name=mod_key.capitalize(),
            status=STATUS_CONNECTED,
            async_list_chats=AsyncMock(return_value=[]),
        )
        hub.modules[mod_key] = mod
        _emit(
            hub, text=f"Hi {mod_key}", module=mod_key, mid=f"m{idx}", chat_id=f"c{idx}"
        )
        await phones.settle()
        call = phones.send.await_args
        expected = f"{PUSH_ICONS_URL_BASE}/{PUSH_ICONS_VERSION}/{mod_key}.png"
        assert "?" not in expected
        assert call.kwargs["data"]["icon_url"] == expected

        resp = await client.get(expected)
        assert resp.status == 200
        body = await resp.read()
        assert body.startswith(b"\x89PNG\r\n\x1a\n")


async def test_in_flight_anonymize_switch_omits_content_and_icon(
    hass: HomeAssistant, phones: Phones
) -> None:
    """Enabling anonymization mid-flight still strips title, text, and icon_url."""
    await _start(hass)
    data = require_runtime_data(hass)
    manager = data.session_manager
    orig_admin = data.messenger_hub.push._async_admin

    async def flip_anonymize(user_id: str | None) -> Any:
        manager.anonymize_notifications = True
        return await orig_admin(user_id)

    data.messenger_hub.push._async_admin = flip_anonymize  # type: ignore[method-assign]
    _emit(data.messenger_hub)
    await phones.settle()
    call = phones.send.await_args
    assert call.kwargs["title"] == "New messenger message"
    assert "Anna" not in str(call) and "Kommst" not in str(call)
    assert "actions" not in call.kwargs["data"]
    assert "icon_url" not in call.kwargs["data"]


async def test_chat_list_names_the_mark(
    hass: HomeAssistant, phones: Phones, hass_ws_client: Any
) -> None:
    """The card finds the chat of a tapped push by the same mark."""
    _, hub, module = await _start(hass)
    module.async_list_chats.return_value = [
        {"module": "whatsapp", "id": CHAT, "name": "Anna", "unread": 1}
    ]
    _emit(hub)
    await phones.settle()
    client = await hass_ws_client()
    await client.send_json({"id": 1, "type": "chatassistant/messenger/chats"})
    chat = (await client.receive_json())["result"]["chats"][0]
    assert chat["ref"]
    assert f"ca_chat={chat['ref']}" in phones.send.await_args.kwargs["data"]["url"]


async def test_reload_applies_anonymization_immediately(
    hass: HomeAssistant, phones: Phones, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Enabling anonymization before/during reload omits sender, text, reply action, and icon."""
    import asyncio as aio

    entry, hub, _ = await _start(hass)
    data = require_runtime_data(hass)
    entered = aio.Event()
    release = aio.Event()

    async def slow_access_update(*_a: Any, **_kw: Any) -> None:
        entered.set()
        await release.wait()

    monkeypatch.setattr(data.session_manager.access, "async_update", slow_access_update)
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "anonymize_notifications": True}
    )
    await aio.wait_for(entered.wait(), 2)
    _emit(hub, text="Geheimtext")
    for _ in range(50):
        await module_under_test.asyncio.sleep(0.01)
        if phones.send.await_count >= 1 and not hub.push._tasks:
            break
    assert phones.send.await_count >= 1
    assert data.session_manager.anonymize_notifications is True
    for call in phones.send.await_args_list:
        if "title" in call.kwargs:
            assert call.kwargs["title"] == "New messenger message"
            assert "Anna" not in str(call) and "Geheimtext" not in str(call)
            assert "actions" not in call.kwargs["data"]
            assert "icon_url" not in call.kwargs["data"]
    release.set()
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_multiple_phones_receive_consistent_texts_without_duplicates(
    hass: HomeAssistant, hass_admin_user: Any
) -> None:
    """Burst messages during multi-phone send yield identical texts without duplicates."""
    import asyncio as aio

    second_admin = await hass.auth.async_create_user(
        "Admin2", group_ids=["system-admin"]
    )
    send = AsyncMock()
    hass.data["mobile_app"] = {
        "config_entries": {
            "hook-P1": MockConfigEntry(
                domain="mobile_app",
                data={"device_name": "P1", "user_id": hass_admin_user.id},
            ),
            "hook-P2": MockConfigEntry(
                domain="mobile_app",
                data={"device_name": "P2", "user_id": second_admin.id},
            ),
        },
        "notify": SimpleNamespace(
            registered_targets={"mobile_app_p1": "hook-P1", "mobile_app_p2": "hook-P2"},
            async_send_message=send,
        ),
    }
    entry = await _setup(
        hass, messenger_push_targets=["mobile_app_p1", "mobile_app_p2"]
    )
    hub = require_runtime_data(hass).messenger_hub
    module = AsyncMock(
        key="whatsapp", capabilities=frozenset(), status=STATUS_CONNECTED
    )
    module.name = "WhatsApp"
    module.async_list_chats.return_value = []
    hub.modules["whatsapp"] = module

    first_flush_done = aio.Event()
    second_emitted = False

    async def inject_second(message: str, **kwargs: Any) -> None:
        nonlocal second_emitted
        if kwargs.get("target") == ["hook-P1"] and not second_emitted:
            second_emitted = True
            _emit(hub, "Zwei", mid="false_x_2")
            first_flush_done.set()

    send.side_effect = inject_second
    _emit(hub, "Eins", mid="false_x_1")
    await aio.wait_for(first_flush_done.wait(), 2)
    for _ in range(10):
        await module_under_test.asyncio.sleep(0.01)
    await hass.async_block_till_done(wait_background_tasks=True)

    calls = [c for c in send.await_args_list if "title" in c.kwargs]
    # Flush 1 sent identical "Eins" to both phones; Flush 2 sent identical "Eins\nZwei" to both
    assert len(calls) == 4
    assert calls[0].args[0] == calls[1].args[0] == "„Eins“"
    assert calls[2].args[0] == calls[3].args[0] == "„Eins“\n„Zwei“"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_playstation_muted_chat_event_bypasses_stale_cache(
    hass: HomeAssistant, phones: Phones
) -> None:
    """A muted PlayStation event skips push even while a 10-minute cache says unmuted."""
    _, hub, _ = await _start(hass, messenger_push_modules=["whatsapp", "playstation"])
    ps_mod = AsyncMock(
        key="playstation", capabilities=frozenset(), status=STATUS_CONNECTED
    )
    ps_mod.name = "PlayStation"
    ps_mod.async_list_chats.return_value = [{"id": "ps_1", "muted": False}]
    hub.modules["playstation"] = ps_mod

    # Warm the 10-minute muted cache with an unmuted message first
    hub.emit(
        {
            "type": "message",
            "module": "playstation",
            "chat": {"id": "ps_1", "name": "PSN", "kind": "user", "muted": False},
            "message": {
                "module": "playstation",
                "chat_id": "ps_1",
                "id": "ps_m1",
                "text": "Ping",
                "out": False,
                "sender": "PSN",
            },
        }
    )
    await phones.settle()
    assert phones.shown == [("PSN · PlayStation", "„Ping“")]
    ps_mod.async_list_chats.assert_awaited_once()

    # Now chat reports muted=True in the event while cache is still fresh -> must NOT push
    before = len(phones.shown)
    hub.emit(
        {
            "type": "message",
            "module": "playstation",
            "chat": {"id": "ps_1", "name": "PSN", "kind": "user", "muted": True},
            "message": {
                "module": "playstation",
                "chat_id": "ps_1",
                "id": "ps_m2",
                "text": "Secret muted",
                "out": False,
                "sender": "PSN",
            },
        }
    )
    await phones.settle()
    assert len(phones.shown) == before


async def test_failed_unload_clears_reply_actions(
    hass: HomeAssistant, phones: Phones, monkeypatch: pytest.MonkeyPatch
) -> None:
    """When platform unload fails, old notification reply actions no longer work."""
    entry, hub, module = await _start(hass)
    _emit(hub)
    await phones.settle()
    action = phones.action

    orig_unload_platforms = hass.config_entries.async_unload_platforms
    monkeypatch.setattr(
        hass.config_entries, "async_unload_platforms", AsyncMock(return_value=False)
    )
    try:
        assert await hass.config_entries.async_unload(entry.entry_id) is False
        assert entry.state is ConfigEntryState.FAILED_UNLOAD
        assert not hub.push._replies

        await phones.reply(action, "Late reply")
        module.async_send_text.assert_not_awaited()
    finally:
        monkeypatch.setattr(
            hass.config_entries, "async_unload_platforms", orig_unload_platforms
        )
        entry.mock_state(hass, ConfigEntryState.LOADED)
        assert await hass.config_entries.async_unload(entry.entry_id) is True
        await hass.async_block_till_done()


async def test_permission_revoked_during_pending_send_skips_second_phone(
    hass: HomeAssistant, hass_admin_user: Any
) -> None:
    """Revoking admin permission while sending to phone 1 prevents sending to phone 2."""
    second_admin = await hass.auth.async_create_user(
        "Admin2", group_ids=["system-admin"]
    )
    send = AsyncMock()
    hass.data["mobile_app"] = {
        "config_entries": {
            "hook-P1": MockConfigEntry(
                domain="mobile_app",
                data={"device_name": "P1", "user_id": hass_admin_user.id},
            ),
            "hook-P2": MockConfigEntry(
                domain="mobile_app",
                data={"device_name": "P2", "user_id": second_admin.id},
            ),
        },
        "notify": SimpleNamespace(
            registered_targets={"mobile_app_p1": "hook-P1", "mobile_app_p2": "hook-P2"},
            async_send_message=send,
        ),
    }
    entry = await _setup(
        hass, messenger_push_targets=["mobile_app_p1", "mobile_app_p2"]
    )
    hub = require_runtime_data(hass).messenger_hub
    module = AsyncMock(
        key="whatsapp", capabilities=frozenset(), status=STATUS_CONNECTED
    )
    module.name = "WhatsApp"
    module.async_list_chats.return_value = []
    hub.modules["whatsapp"] = module

    async def revoke_second(_message: str, **kwargs: Any) -> None:
        if kwargs.get("target") == ["hook-P1"]:
            await hass.auth.async_update_user(second_admin, group_ids=[GROUP_ID_USER])

    send.side_effect = revoke_second
    _emit(hub, "Secret message", mid="perm_revoke_1")
    for _ in range(20):
        await module_under_test.asyncio.sleep(0.01)
        if send.await_count >= 1 and not hub.push._tasks:
            break
    await hass.async_block_till_done(wait_background_tasks=True)

    targets_sent = [c.kwargs.get("target") for c in send.await_args_list if "title" in c.kwargs]
    assert targets_sent == [["hook-P1"]]
    assert await hass.config_entries.async_unload(entry.entry_id)
