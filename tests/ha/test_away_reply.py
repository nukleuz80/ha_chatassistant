"""Automatic reply while nobody is home, in a real Home Assistant.

The messenger modules are mocks: nothing is sent anywhere. Checked: who gets a
reply and who not, one reply per contact and absence (also after a reload),
the cap per hour, failed sends, the period mode, the own chat between two
cards and the websocket commands with their rights.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import timedelta, timezone
import logging
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from telethon.tl import types
from test_bridge import FakeModule as BridgeModule, _bridge, _incoming
from test_live_call_log import _setup
from test_live_transcripts import Card, _card

from custom_components.chatassistant.away_reply import (
    MAX_PER_HOUR,
    AwayReply,
    check_setting,
)
from custom_components.chatassistant.const import PRESENCE_AWAY, PRESENCE_ONLINE
from custom_components.chatassistant.messenger.base import STATUS_CONNECTED
from custom_components.chatassistant.messenger.discord import DiscordModule
from custom_components.chatassistant.messenger.matrix import (
    MatrixApiError,
    MatrixModule,
)
from custom_components.chatassistant.messenger.telegram_user import TelegramUserModule
from custom_components.chatassistant.messenger.whatsapp_waha import WahaWhatsAppModule
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

SECRET = "the-secret-message-text"
SETTING: dict[str, Any] = {
    "enabled": True,
    "text": "Back on Monday.",
    "mode": "away",
    "contacts": ["friend@chat"],
}


class FakeModule:
    """A messenger module that only records what it would send."""

    key = "telegram"
    account_ids = ("test",)
    status = STATUS_CONNECTED

    def __init__(self, error: Exception | None = None) -> None:
        self.sent: list[tuple[str, str]] = []
        self.error = error

    async def async_send_text(self, chat_id: str, text: str) -> dict[str, Any]:
        if self.error is not None:
            raise self.error
        self.sent.append((chat_id, text))
        return {"id": f"r{len(self.sent)}", "chat_id": chat_id, "text": text}

    async def async_stop(self) -> None:
        """Nothing to stop."""


class HangingModule(FakeModule):
    """Sends until the test ends."""

    async def async_send_text(self, chat_id: str, text: str) -> dict[str, Any]:
        await asyncio.Event().wait()
        return {}


@pytest.fixture(autouse=True)
async def unload_after(hass: HomeAssistant) -> AsyncIterator[None]:
    """Unload the entry, so no timer outlives the test."""
    yield
    for entry in hass.config_entries.async_entries("chatassistant"):
        await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


def _event(
    chat_id: str = "friend@chat",
    *,
    kind: str = "user",
    text: str = SECRET,
    ago: float = 0,
    **extra: Any,
) -> dict[str, Any]:
    ts = (dt_util.utcnow() - timedelta(seconds=ago)).isoformat()
    return {
        "type": "message",
        "module": "telegram",
        "chat": {"module": "telegram", "id": chat_id, "name": "Chat", "kind": kind},
        "message": {
            "module": "telegram",
            "chat_id": chat_id,
            "id": "m1",
            "text": text,
            "ts": ts,
            "out": False,
            **extra,
        },
    }


async def _away(
    hass: HomeAssistant, module: FakeModule, setting: dict[str, Any] | None = None
) -> tuple[MockConfigEntry, AwayReply]:
    entry = await _setup(hass)
    hub = hass.data["chatassistant"]["messenger_hub"]
    hub.modules["telegram"] = module
    away = entry.runtime_data.away_reply
    assert away is not None
    away.set("telegram", setting or SETTING)
    return entry, away


def _set_house(hass: HomeAssistant, entry: MockConfigEntry, presence: str) -> None:
    entry.runtime_data.session_manager.set_hub_presence(presence)


async def _emit(hass: HomeAssistant, event: dict[str, Any]) -> None:
    hass.data["chatassistant"]["messenger_hub"].emit(event)
    await hass.async_block_till_done()
    entry = hass.config_entries.async_entries("chatassistant")[0]
    await _settle(entry.runtime_data.away_reply)


async def _settle(away: AwayReply) -> None:
    if away._tasks:
        await asyncio.gather(*away._tasks)


async def test_messenger_reply_once_per_absence(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    module = FakeModule()
    entry, away = await _away(hass, module)
    hub = hass.data["chatassistant"]["messenger_hub"]
    # At home: nothing
    await _emit(hass, _event())
    assert module.sent == [] and away.active("telegram") is False
    _set_house(hass, entry, PRESENCE_AWAY)
    await hass.async_block_till_done()
    assert away.active("telegram") is True
    # Written before the absence began, or loaded history: nothing
    await _emit(hass, _event(ago=30))
    # Not selected, own message, an earlier reply, group event, channel, group
    await _emit(hass, _event("stranger@chat"))
    await _emit(hass, _event(out=True))
    await _emit(hass, _event(out=None))
    await _emit(hass, _event(sender_unknown=True))
    await _emit(hass, {**_event(), "module": "signal"})
    invite = _event()
    invite["chat"]["invite"] = True
    await _emit(hass, invite)
    await _emit(hass, _event(text="🤖 Automatic reply: elsewhere"))
    await _emit(hass, _event(group_event=True))
    await _emit(hass, _event(kind="channel"))
    await _emit(hass, _event(kind="group"))
    await _emit(hass, {"type": "typing", "module": "telegram"})
    await _emit(hass, {"type": "message", "chat": None, "message": None})
    assert module.sent == []
    sent: list[dict[str, Any]] = []
    hub_emit = hub.emit
    hub.emit = lambda event: (sent.append(event), hub_emit(event))[1]
    await _emit(hass, _event())
    assert module.sent == [("friend@chat", "🤖 Automatic reply: Back on Monday.")]
    assert sent[-1]["type"] == "sent" and sent[-1]["message"]["auto"] is True
    hub.emit = hub_emit
    # A new text on the way keeps who was answered
    away.set("telegram", {**SETTING, "text": "Back on Tuesday."})
    # The same contact again: no second reply, also after a reload
    await _emit(hass, _event())
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    hass.data["chatassistant"]["messenger_hub"].modules["telegram"] = module
    await _emit(hass, _event())
    assert len(module.sent) == 1
    # Home and away again: a new absence answers again
    entry = hass.config_entries.async_get_entry(entry.entry_id)
    assert entry is not None
    _set_house(hass, entry, PRESENCE_ONLINE)
    await hass.async_block_till_done()
    _set_house(hass, entry, PRESENCE_AWAY)
    await hass.async_block_till_done()
    await _emit(hass, _event())
    assert len(module.sent) == 2
    own = " ".join(
        r.getMessage()
        for r in caplog.records
        if r.name.startswith("custom_components.chatassistant")
    )
    assert SECRET not in own and "friend@chat" not in own


async def test_only_chosen_groups(hass: HomeAssistant) -> None:
    module = FakeModule()
    entry, away = await _away(
        hass, module, {**SETTING, "groups": True, "contacts": ["family@group"]}
    )
    _set_house(hass, entry, PRESENCE_AWAY)
    await hass.async_block_till_done()
    await _emit(hass, _event("club@group", kind="group"))
    await _emit(hass, _event("family@group", kind="group"))
    assert [chat for chat, _ in module.sent] == ["family@group"]
    # Another mode starts a new absence: answered again
    away.set(
        "telegram",
        {
            **SETTING,
            "groups": True,
            "contacts": ["family@group"],
            "mode": "period",
            "start": (dt_util.utcnow() - timedelta(hours=1)).isoformat(),
            "end": (dt_util.utcnow() + timedelta(hours=1)).isoformat(),
        },
    )
    away.set("telegram", {**SETTING, "groups": True, "contacts": ["family@group"]})
    await _emit(hass, _event("family@group", kind="group"))
    assert len(module.sent) == 2


async def test_everyone_groups_and_old_messages(hass: HomeAssistant) -> None:
    module = FakeModule()
    entry, away = await _away(
        hass, module, {**SETTING, "everyone": True, "groups": True, "contacts": []}
    )
    _set_house(hass, entry, PRESENCE_AWAY)
    await hass.async_block_till_done()
    away.now = lambda: dt_util.utcnow().timestamp() + 900
    # Fifteen minutes old: loaded history
    await _emit(hass, _event("old@chat"))
    away.now = lambda: dt_util.utcnow().timestamp()
    await _emit(hass, _event("anyone@chat"))
    await _emit(hass, _event("club@group", kind="group"))
    assert [chat for chat, _ in module.sent] == ["anyone@chat"]
    away.set(
        "telegram",
        {**SETTING, "everyone": True, "groups": True, "contacts": ["family@group"]},
    )
    await _emit(hass, _event("family@group", kind="group"))
    assert [chat for chat, _ in module.sent] == ["anyone@chat", "family@group"]
    # Switched off: nothing
    away.set("telegram", {**SETTING, "enabled": False})
    await _emit(hass, _event("third@chat"))
    away.set("telegram", None)
    await _emit(hass, _event("fourth@chat"))
    assert len(module.sent) == 2 and away.describe("telegram") is None


async def test_cap_per_hour(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    module = FakeModule()
    entry, away = await _away(hass, module, {**SETTING, "everyone": True})
    _set_house(hass, entry, PRESENCE_AWAY)
    await hass.async_block_till_done()
    for number in range(MAX_PER_HOUR + 3):
        await _emit(hass, _event(f"c{number}@chat"))
    assert len(module.sent) == MAX_PER_HOUR
    assert caplog.text.count("paused") == 1
    # An hour later it answers again
    later = dt_util.utcnow().timestamp() + 3601
    away.now = lambda: later
    event = _event("late@chat")
    event["message"]["ts"] = dt_util.utc_from_timestamp(later).isoformat()
    await _emit(hass, event)
    assert len(module.sent) == MAX_PER_HOUR + 1


async def test_failed_send_is_not_repeated(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.WARNING)
    module = FakeModule(HomeAssistantError("offline " + SECRET))
    entry, away = await _away(hass, module)
    _set_house(hass, entry, PRESENCE_AWAY)
    await hass.async_block_till_done()
    await _emit(hass, _event())
    await _emit(hass, _event())
    assert (
        caplog.text.count("Automatic reply via telegram failed: HomeAssistantError")
        == 1
    )
    assert SECRET not in caplog.text
    # A module that went away
    away.set("telegram", {**SETTING, "contacts": ["other@chat"]})
    del hass.data["chatassistant"]["messenger_hub"].modules["telegram"]
    await _emit(hass, _event("other@chat"))
    assert not away.active("telegram")
    assert caplog.text.count("Automatic reply via telegram failed:") == 1
    with pytest.raises(HomeAssistantError):
        away.set("telegram", SETTING)


async def test_period(hass: HomeAssistant) -> None:
    module = FakeModule()
    now = dt_util.utcnow()
    period = {
        **SETTING,
        "mode": "period",
        "start": (now - timedelta(hours=1)).isoformat(),
        "end": (now + timedelta(hours=1)).isoformat(),
    }
    _entry, away = await _away(hass, module, period)
    assert away.active("telegram") is True
    await _emit(hass, _event())
    assert len(module.sent) == 1
    away.set("telegram", {**period, "end": (now - timedelta(minutes=1)).isoformat()})
    assert away.active("telegram") is False
    await _emit(hass, _event())
    assert len(module.sent) == 1
    with pytest.raises(HomeAssistantError) as err:
        check_setting({**period, "start": period["end"], "end": period["start"]})
    assert err.value.translation_key == "away_reply_period"
    with pytest.raises(HomeAssistantError):
        check_setting({**SETTING, "mode": "period"})


async def test_own_chat(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    away = entry.runtime_data.away_reply
    assert away is not None
    home = await _card(hass_ws_client, "st_home", "Tablet")
    guest = await _card(
        hass_ws_client, "st_guest", "Phone", access_token=hass_read_only_access_token
    )
    owner = manager.get_station("st_home")
    writer = manager.get_station("st_guest")
    assert owner is not None and writer is not None
    state = (await home.cmd("chatassistant/away_reply/get"))["result"]
    ref = state["people"][0]["id"]
    assert writer.user_id not in str(state)
    res = await home.cmd(
        "chatassistant/away_reply/set",
        target="chat",
        revision=away.revision(f"chat:{owner.user_id}"),
        setting={**SETTING, "contacts": [ref]},
    )
    assert res["success"], res

    async def write(card: Card, target: str) -> None:
        res = await card.cmd(
            "chatassistant/chat_message",
            sender_id=card.station_id,
            target_id=target,
            text=None,
            timestamp=dt_util.utcnow().timestamp() * 1000,
            direct=True,
            encrypted={"iv": "x", "data": "y"},
            meta={"away_reply": True},
        )
        assert res["success"], res
        await _settle(away)
        await home.drain()
        await guest.drain()

    await _card(hass_ws_client, "st_other", "Other")
    manager.set_station_presence("st_other", PRESENCE_AWAY)
    await hass.async_block_till_done()
    await write(guest, "st_home")
    assert guest.of("chat_auto_reply") == []
    manager.set_station_presence("st_home", PRESENCE_AWAY)
    await hass.async_block_till_done()
    await write(guest, "st_home")
    await write(guest, "st_home")
    replies = guest.of("chat_auto_reply")
    assert len(replies) == 1
    assert replies[0]["text"] == "🤖 Automatic reply: Back on Monday."
    assert replies[0]["auto"] is True and replies[0]["sender_id"] == "st_home"
    assert home.of("chat_auto_reply") == []
    # The owner writing from home is no contact
    await write(home, "st_guest")
    assert home.of("chat_auto_reply") == []
    # Unknown stations and a station that cannot get it
    away.on_chat_message("nobody", "st_home", away.now())
    manager.send_to_station = lambda *_: False
    away.settings[f"chat:{owner.user_id}"]["everyone"] = True
    away.on_chat_message("st_home", "st_guest", away.now())
    away._absence.clear()
    away.sync_presence()
    away.on_chat_message("st_guest", "st_home", away.now())
    await _settle(away)
    assert "Automatic reply via chat failed" in caplog.text


async def test_commands(
    hass: HomeAssistant, hass_ws_client: Any, hass_read_only_access_token: str
) -> None:
    entry = await _setup(hass)
    hass.data["chatassistant"]["messenger_hub"].modules["telegram"] = FakeModule()
    hub = entry.runtime_data.messenger_hub
    hub.modules["playstation"] = FakeModule()
    hub.modules["facebook"] = FakeModule()
    admin = Card(await hass_ws_client(), "")
    user = Card(await hass_ws_client(access_token=hass_read_only_access_token), "")
    res = await admin.cmd("chatassistant/away_reply/get")
    revision = res["result"]["revisions"]["telegram"]
    assert res["result"]["chat"] is None
    assert res["result"]["modules"] == ["telegram"]
    assert res["result"]["messengers"]["telegram"] is None
    assert res["result"]["active"] == []
    res = await user.cmd("chatassistant/away_reply/get")
    assert set(res["result"]) == {"chat", "people", "active", "revisions"}
    own = res["result"]["revisions"]["chat"]
    assert res["result"]["chat"] is None
    res = await user.cmd(
        "chatassistant/away_reply/set", target="telegram", setting=SETTING
    )
    assert res["error"]["code"] == "unauthorized"
    res = await admin.cmd(
        "chatassistant/away_reply/set", target="nothing", setting=SETTING
    )
    assert res["error"]["code"] == "unknown_target"
    res = await admin.cmd(
        "chatassistant/away_reply/set",
        target="telegram",
        revision=revision,
        setting={**SETTING, "text": ""},
    )
    assert res["error"]["code"] == "invalid_format"
    res = await admin.cmd(
        "chatassistant/away_reply/set",
        target="telegram",
        revision=revision,
        setting={**SETTING, "mode": "period"},
    )
    assert res["error"] == {
        "code": "invalid_format",
        "message": "The period needs a start before its end.",
    }
    res = await admin.cmd(
        "chatassistant/away_reply/set",
        target="telegram",
        setting=SETTING,
        revision=revision,
    )
    assert res["result"]["setting"]["groups"] is False
    assert res["result"]["setting"]["everyone"] is False
    res = await user.cmd(
        "chatassistant/away_reply/set", target="chat", setting=SETTING, revision=own
    )
    assert "active" not in res["result"]["setting"]
    # What get returns goes back to set unchanged, e.g. to switch it off
    for target in ("chat", "telegram"):
        got = (await admin.cmd("chatassistant/away_reply/get"))["result"]
        setting = got["chat"] if target == "chat" else got["messengers"][target]
        res = await admin.cmd(
            "chatassistant/away_reply/set",
            target=target,
            revision=got["revisions"][target],
            setting={**(setting or SETTING), "enabled": False},
        )
        assert res["success"], res
        assert res["result"]["setting"]["enabled"] is False
    own = (await user.cmd("chatassistant/away_reply/get"))["result"]["revisions"][
        "chat"
    ]
    res = await user.cmd(
        "chatassistant/away_reply/set", target="chat", setting=None, revision=own
    )
    assert res["result"] == {"setting": None}
    # Not loaded
    entry.runtime_data.away_reply = None
    for card in (admin, user):
        res = await card.cmd("chatassistant/away_reply/get")
        assert res["error"]["code"] == "not_loaded"
    res = await admin.cmd("chatassistant/away_reply/set", target="chat", setting=None)
    assert res["error"]["code"] == "not_loaded"


async def test_stored_data_survives_bad_values(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    hass_storage["chatassistant.away_reply"] = {
        "version": 1,
        "key": "chatassistant.away_reply",
        "data": {
            "settings": {
                "telegram": SETTING,
                "broken": "x",
                "chat:bad": {**SETTING, "everyone": "false"},
                "chat:incomplete": _period(everyone=True),
            },
            "absence": {
                "telegram": {"since": 5, "answered": []},
                "chat:incomplete": {"since": 5, "answered": [None]},
            },
            "sent": {"telegram": [1.0, "x"], "bad": "x"},
        },
    }
    entry = await _setup(hass)
    away = entry.runtime_data.away_reply
    assert away is not None
    assert set(away.settings) == {"telegram", "chat:incomplete"}
    assert not away.settings["chat:incomplete"]["enabled"]
    # At home: the stored absence ends
    assert away._absence == {}
    assert away._sent == {"telegram": [1.0]}


async def test_task_cancelled_on_unload(hass: HomeAssistant) -> None:
    module = HangingModule()
    entry, _away_reply = await _away(hass, module)
    _set_house(hass, entry, PRESENCE_AWAY)
    await hass.async_block_till_done()
    hass.data["chatassistant"]["messenger_hub"].emit(_event())
    await hass.async_block_till_done(wait_background_tasks=False)
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_people_follow_what_the_user_sees(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
    hass_read_only_user: Any,
    hass_admin_user: Any,
) -> None:
    """Restricted users and children only get people they see as a station."""
    entry = await _setup(hass)
    home = await _card(hass_ws_client, "st_home", "Tablet")
    guest = await _card(
        hass_ws_client, "st_guest", "Phone", access_token=hass_read_only_access_token
    )

    async def people(card: Card) -> list[str]:
        res = await card.cmd("chatassistant/away_reply/get")
        assert res["success"], res
        return [p["id"] for p in res["result"]["people"]]

    # Each sees the other, never themselves; users without a station are no one
    home_refs, guest_refs = await people(home), await people(guest)
    assert len(home_refs) == len(guest_refs) == 1
    assert home_refs != guest_refs
    assert hass_read_only_user.id not in home_refs
    assert hass_admin_user.id not in guest_refs

    async def areas(saved: dict[str, list[str]]) -> None:
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, "user_areas": saved}
        )
        await hass.async_block_till_done()

    # Restricted to the chat: same as before
    await areas({hass_read_only_user.id: ["chat"]})
    assert await people(guest) == guest_refs
    assert await people(home) == home_refs
    # Without chat: the station is no contact and the user may not ask at all
    await areas({hass_read_only_user.id: ["calls"]})
    assert await people(home) == []
    res = await guest.cmd("chatassistant/away_reply/get")
    assert res["success"] is False


def _period(**changes: object) -> dict[str, Any]:
    now = dt_util.utcnow()
    return {
        **SETTING,
        "mode": "period",
        "start": (now - timedelta(hours=1)).isoformat(),
        "end": (now + timedelta(hours=1)).isoformat(),
        **changes,
    }


@pytest.mark.parametrize("direct", [True, False])
async def test_matrix_room_membership(hass: HomeAssistant, direct: bool) -> None:
    runtime = (await _setup(hass)).runtime_data
    hub = runtime.messenger_hub
    module = hub.modules["matrix"] = MatrixModule(
        hass,
        hub,
        {
            "homeserver": "https://example.invalid",
            "access_token": "test",
            "user_id": "@owner:test",
        },
    )
    module.status = STATUS_CONNECTED
    module._client.request = AsyncMock(return_value={"event_id": "$out"})
    room = "!selected:test"
    marked = {room} if direct else set()
    module._apply_joined(room, {"summary": {"m.joined_member_count": 2}}, False, marked)
    other = "!approved:test"
    runtime.away_reply.set(
        "matrix", _period(contacts=[room, other], groups=True, group_contacts=[other])
    )
    module._rooms[room].encrypted = False
    assert module.can_auto_reply(room, "user")
    msg = {
        "type": "m.room.message",
        "event_id": "$in",
        "sender": "@peer:test",
        "origin_server_ts": int(dt_util.utcnow().timestamp() * 1000),
        "content": {"msgtype": "m.text", "body": "Hello"},
    }
    module._apply_joined(
        room,
        {"summary": {"m.joined_member_count": 3}, "timeline": {"events": [msg]}},
        True,
        marked,
    )
    await hass.async_block_till_done()
    await _settle(runtime.away_reply)
    module._client.request.assert_not_awaited()
    if not direct:
        # Only an explicit group selection may authorize the expanded room.
        runtime.away_reply.set(
            "matrix", _period(contacts=[room], groups=True, group_contacts=[room])
        )
        module._apply_joined(
            room,
            {"timeline": {"events": [{**msg, "event_id": "$group"}]}},
            True,
            marked,
        )
        await _settle(runtime.away_reply)
        module._client.request.assert_awaited_once()
        return
    # Membership is now safe again, but an invite or unknown encryption is not.
    current = module._rooms[room]
    current.joined = 2
    current.invite = True
    assert not module.can_auto_reply(room, "user")
    current.invite = False
    for current.encrypted in (True, None):
        assert not module.can_auto_reply(room, "user")
    current.encrypted = False
    module._apply_joined(
        room, {"timeline": {"events": [{**msg, "event_id": "$new"}]}}, True, {room}
    )
    await _settle(runtime.away_reply)
    module._client.request.assert_awaited_once()


async def test_unresolved_telegram_chat(hass: HomeAssistant) -> None:
    runtime = (await _setup(hass)).runtime_data
    hub = runtime.messenger_hub
    module = hub.modules["telegram"] = TelegramUserModule(hass, hub, 1, "test", "test")
    module.status = STATUS_CONNECTED
    module._user_id = 1
    module.account_ids = ("1",)
    module._client = AsyncMock()
    module._client.get_input_entity.return_value = types.InputPeerChat(123)
    module._dicts = AsyncMock(return_value=[{}])
    runtime.away_reply.set("telegram", _period(contacts=["-123"]))
    msg = types.Message(
        id=7,
        peer_id=types.PeerChat(123),
        message="Hi",
        date=dt_util.utcnow(),
        out=False,
        from_id=types.PeerUser(45),
    )
    await module._on_new_message(
        SimpleNamespace(
            message=msg,
            chat_id=-123,
            chat=None,
            get_sender=AsyncMock(),
            get_chat=AsyncMock(side_effect=TimeoutError()),
        )
    )
    await hass.async_block_till_done()
    await _settle(runtime.away_reply)
    module._client.send_message.assert_not_awaited()


@pytest.mark.parametrize(("kind", "bot"), [(0, False), (1, True)])
async def test_discord_channels_and_bots(
    hass: HomeAssistant, kind: int, bot: bool
) -> None:
    runtime = (await _setup(hass)).runtime_data
    hub = runtime.messenger_hub
    module = hub.modules["discord"] = DiscordModule(
        hass, hub, {"token": "test", "bot_id": "1"}
    )
    module.status = STATUS_CONNECTED
    module._post = AsyncMock(return_value={})
    cid = "123456789012345678"
    module._add_channel({"id": cid, "type": kind, "name": "room"})
    runtime.away_reply.set("discord", _period(contacts=[cid], groups=True))
    module._on_message(
        {
            "id": str((int(dt_util.utcnow().timestamp() * 1000) - 1420070400000) << 22),
            "channel_id": cid,
            "author": {"id": "2", "bot": bot},
            "content": "Hi",
        }
    )
    await hass.async_block_till_done()
    await _settle(runtime.away_reply)
    module._post.assert_not_awaited()
    if kind == 0:
        chat = (await module.async_list_chats(10))[0]
        assert chat["kind"] == "group" and chat["server_channel"] is True
        await module.async_send_text(cid, "Manual reply", reply_to=cid)
        module._post.assert_awaited_once()
        assert module._post.await_args.args[1]["message_reference"]["message_id"] == cid


async def test_bridge_skips_automatic_echo(hass: HomeAssistant) -> None:
    runtime = (await _setup(hass)).runtime_data
    modules = runtime.messenger_hub.modules
    for key in ("whatsapp", "signal", "telegram"):
        modules[key] = BridgeModule(key)
    await _bridge(runtime.family_bridge)
    _incoming(
        hass, "whatsapp", "fam@g.us", "echo", "🤖 Automatic reply: away", out=True
    )
    await hass.async_block_till_done()
    _incoming(hass, "whatsapp", "fam@g.us", "de", "🤖 Automatische Antwort: weg")
    _incoming(hass, "whatsapp", "fam@g.us", "flag", "Away", auto=True)
    await hass.async_block_till_done()
    assert not modules["signal"].texts and not modules["telegram"].texts
    normal = "🤖 Robot workshop today?"
    _incoming(hass, "whatsapp", "fam@g.us", "normal", normal)
    await hass.async_block_till_done()
    for key in ("signal", "telegram"):
        assert len(modules[key].texts) == 1
        assert modules[key].texts[0][1].endswith(normal)


@pytest.mark.parametrize("change", ["account", "session", "event"])
async def test_changed_messenger_account(hass: HomeAssistant, change: str) -> None:
    entry = await _setup(hass)

    def connect(session: str) -> WahaWhatsAppModule:
        hub = entry.runtime_data.messenger_hub
        module = hub.modules["whatsapp"] = WahaWhatsAppModule(
            hass, hub, "https://example.invalid", "test", session
        )
        module._note_account({"id": "account@c.us"})
        module.status = STATUS_CONNECTED
        module._client.request = AsyncMock(return_value={"id": "out"})
        return module

    connect("first")
    entry.runtime_data.away_reply.set("whatsapp", _period(everyone=True))
    assert await hass.config_entries.async_reload(entry.entry_id)
    module = connect("second" if change == "session" else "first")
    if change == "account":
        module._note_account({"id": "other-account@c.us"})
    await module._handle_event(
        {
            "session": "first" if change == "account" else "second",
            "event": "message.any",
            "payload": {
                "id": "in",
                "timestamp": int(dt_util.utcnow().timestamp()),
                "body": "hi",
                "fromMe": False,
                "from": "other@c.us",
            },
        }
    )
    await hass.async_block_till_done()
    await _settle(entry.runtime_data.away_reply)
    module._client.request.assert_not_awaited()
    assert entry.runtime_data.away_reply.active("whatsapp") == (change == "event")


async def test_hidden_names(
    hass: HomeAssistant, hass_ws_client: Any, hass_read_only_access_token: str
) -> None:
    await _setup(hass, show_user_name=False)
    await _card(hass_ws_client, "st_home", "Tablet")
    guest = await _card(
        hass_ws_client, "st_guest", "Phone", access_token=hass_read_only_access_token
    )
    result = await guest.cmd("chatassistant/away_reply/get")
    assert result["result"]["people"][0]["name"] == "Tablet"


async def test_stop_pending_reply(hass: HomeAssistant) -> None:
    started = asyncio.Event()
    release = asyncio.Event()

    class Pending(FakeModule):
        async def async_send_text(self, chat_id: str, text: str) -> dict[str, Any]:
            started.set()
            await release.wait()
            return await super().async_send_text(chat_id, text)

    module = Pending()
    _, away = await _away(hass, module, _period())
    hass.data["chatassistant"]["messenger_hub"].emit(_event())
    await asyncio.wait_for(started.wait(), 2)
    away.set("telegram", None)
    release.set()
    await asyncio.sleep(0)
    assert not module.sent


async def test_messenger_error(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    module = FakeModule(MatrixApiError(403, "M_FORBIDDEN", SECRET))
    await _away(hass, module, _period())
    await _emit(hass, _event())
    assert "Automatic reply via telegram failed: MatrixApiError" in caplog.text
    assert SECRET not in caplog.text


@pytest.mark.parametrize("period", [False, True])
async def test_same_absence(hass: HomeAssistant, period: bool) -> None:
    module = FakeModule()
    setting = _period() if period else SETTING
    entry, away = await _away(hass, module, setting)
    _set_house(hass, entry, PRESENCE_AWAY)
    await hass.async_block_till_done()
    await _emit(hass, _event())
    if period:
        offset = timezone(timedelta(hours=2))
        setting = {
            **setting,
            **{
                k: dt_util.parse_datetime(setting[k]).astimezone(offset).isoformat()
                for k in ("start", "end")
            },
        }
    else:
        away.set("telegram", {**setting, "enabled": False})
    away.set("telegram", setting)
    await _emit(hass, _event())
    assert len(module.sent) == 1


async def test_reservation_saved_before_send(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    module = FakeModule()
    _, away = await _away(hass, module, _period())
    await away._store.async_flush()
    await _emit(hass, _event())
    assert len(module.sent) == 1
    saved = hass_storage["chatassistant.away_reply"]["data"]
    assert saved["absence"]["telegram"]["answered"] == ["friend@chat"]


async def test_unload_waits_for_cleanup(hass: HomeAssistant) -> None:
    started = asyncio.Event()
    finished = asyncio.Event()

    class Pending(FakeModule):
        async def async_send_text(self, chat_id: str, text: str) -> dict[str, Any]:
            try:
                started.set()
                await asyncio.Event().wait()
            finally:
                await asyncio.sleep(0.01)
                finished.set()
            return {}

    _, away = await _away(hass, Pending(), _period())
    hass.data["chatassistant"]["messenger_hub"].emit(_event())
    await asyncio.wait_for(started.wait(), 2)
    await away.async_stop()
    assert finished.is_set()


async def test_stale_settings(hass: HomeAssistant, hass_ws_client: Any) -> None:
    _, away = await _away(hass, FakeModule(), {**SETTING, "everyone": True})
    admin = Card(await hass_ws_client(), "")
    previous = (await admin.cmd("chatassistant/away_reply/get"))["result"]
    away.set("telegram", {**SETTING, "enabled": False})
    result = await admin.cmd(
        "chatassistant/away_reply/set",
        target="telegram",
        revision=previous["revisions"]["telegram"],
        setting={**previous["messengers"]["telegram"], "text": "Updated"},
    )
    assert result["error"]["code"] == "stale_setting"
    assert not away.settings["telegram"]["enabled"]
    assert not away.settings["telegram"]["everyone"]


async def test_station_absence_after_restart(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    hass_ws_client: Any,
    hass_admin_user: Any,
) -> None:
    key = f"chat:{hass_admin_user.id}"
    since = dt_util.utcnow().timestamp() - 60
    record = {"since": since, "answered": ["previous"]}
    for name, data in (
        ("presence", {"stations": {"st_home": {"presence": PRESENCE_AWAY}}}),
        ("away_reply", {"settings": {key: SETTING}, "absence": {key: record}}),
    ):
        storage = f"chatassistant.{name}"
        hass_storage[storage] = {"key": storage, "version": 1, "data": data}
    away = (await _setup(hass)).runtime_data.away_reply
    assert not away.active(key)
    await _card(hass_ws_client, "st_home", "Tablet")
    assert away.active(key)
    assert away._absence[key] == {**record, "stations": ["st_home"]}


@pytest.mark.parametrize("reason", ["history", "activity", "legacy"])
async def test_direct_chat_requires_fresh_message(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
    reason: str,
) -> None:
    runtime = (await _setup(hass)).runtime_data
    await _card(hass_ws_client, "st_home", "Tablet")
    guest = await _card(
        hass_ws_client, "st_guest", "Phone", access_token=hass_read_only_access_token
    )
    owner = runtime.session_manager.get_station("st_home")
    runtime.away_reply.set(f"chat:{owner.user_id}", _period(everyone=True))

    async def write(age: int, **extra: object) -> None:
        result = await guest.cmd(
            "chatassistant/chat_message",
            sender_id="st_guest",
            target_id="st_home",
            timestamp=(dt_util.utcnow().timestamp() - age) * 1000,
            direct=True,
            encrypted={"iv": "x", "data": "y"},
            **extra,
        )
        assert result["success"]
        await _settle(runtime.away_reply)
        await guest.drain()

    if reason == "history":
        await write(7200, meta={"away_reply": True})
    elif reason == "activity":
        await write(0, meta={"act": "typing"})
    else:
        await write(0)
    assert not guest.of("chat_auto_reply")
    await write(0, meta={"away_reply": True})
    assert len(guest.of("chat_auto_reply")) == 1


async def test_failed_storage(hass: HomeAssistant) -> None:
    """A silent write failure cannot authorize a setting or a delivery."""
    module = FakeModule()
    _, away = await _away(hass, module, _period())
    await away._store.async_flush()
    with patch.object(away._store, "async_save", AsyncMock()):
        await _emit(hass, _event())
        assert not module.sent
        with pytest.raises(HomeAssistantError) as err:
            await away.async_set("telegram", _period(everyone=True))
        assert err.value.translation_key == "away_reply_storage"
        assert not away.active("telegram")


async def test_unload_before_platforms(hass: HomeAssistant) -> None:
    """Even a slow, unsuccessful platform unload must block new sends."""
    from custom_components.chatassistant import async_unload_entry

    module = FakeModule()
    entry, away = await _away(hass, module, _period())

    async def platforms(*args: object) -> bool:
        assert entry.runtime_data.away_reply is None
        assert not away.active("telegram")
        away._on_event(_event())
        await _settle(away)
        assert not module.sent
        return False

    with patch.object(hass.config_entries, "async_unload_platforms", platforms):
        assert not await async_unload_entry(hass, entry)
    await _emit(hass, _event())
    assert len(module.sent) == 1


async def test_whatsapp_alias(hass: HomeAssistant) -> None:
    """A learned phone alias must not allow a second reply."""
    runtime = (await _setup(hass)).runtime_data
    hub = runtime.messenger_hub
    module = hub.modules["whatsapp"] = WahaWhatsAppModule(
        hass, hub, "https://example.invalid", "test", "first"
    )
    module._note_account({"id": "account@c.us"})
    module.status = STATUS_CONNECTED
    module.async_send_text = AsyncMock(return_value={})
    runtime.away_reply.set("whatsapp", _period(contacts=["peer@lid"]))

    async def incoming(chat_id: str) -> None:
        event = _event(chat_id)
        event["module"] = event["chat"]["module"] = event["message"]["module"] = (
            "whatsapp"
        )
        await _emit(hass, event)

    await incoming("peer@lid")
    module._phones["peer@lid"] = "peer@c.us"
    await incoming("peer@c.us")
    module.async_send_text.assert_awaited_once()


async def test_recheck_before_send(hass: HomeAssistant) -> None:
    """A provider can lose the grant while waiting for a peer lookup."""
    from custom_components.chatassistant.messenger import check_action_allowed

    class Changed(FakeModule):
        async def async_send_text(self, chat_id: str, text: str) -> dict[str, Any]:
            self.account_ids = ("other",)
            check_action_allowed()
            return await super().async_send_text(chat_id, text)

    module = Changed()
    _, away = await _away(hass, module, _period())
    await _emit(hass, _event())
    assert not module.sent and away.describe("telegram") is None


async def test_remove_private_settings(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Removing the entry clears reply bodies as well as recipients."""
    entry, away = await _away(hass, FakeModule(), _period())
    await away._store.async_flush()
    assert "chatassistant.away_reply" in hass_storage
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert "chatassistant.away_reply" not in hass_storage


async def test_pending_change(hass: HomeAssistant) -> None:
    """Do not reply or accept another edit while storage is pending."""
    module = FakeModule()
    _, away = await _away(hass, module, _period())
    started, release = asyncio.Event(), asyncio.Event()
    write = away._write

    async def delayed() -> dict[str, Any]:
        started.set()
        await release.wait()
        return await write()

    with patch.object(away, "_write", delayed):
        task = asyncio.create_task(away.async_set("telegram", _period()))
        await asyncio.wait_for(started.wait(), 2)
        try:
            away._on_event(_event())
            assert not away._tasks
            with pytest.raises(HomeAssistantError) as err:
                await away.async_set("telegram", None)
            assert err.value.translation_key == "away_reply_changed"
        finally:
            release.set()
            await task
    await _emit(hass, _event())
    assert len(module.sent) == 1


async def test_cancel_during_reservation(hass: HomeAssistant) -> None:
    """An unload cannot orphan a private write or allow late delivery."""
    module = FakeModule()
    _, away = await _away(hass, module, _period())
    started, release = asyncio.Event(), asyncio.Event()
    write = away._write

    async def delayed() -> dict[str, Any]:
        started.set()
        await release.wait()
        return await write()

    with patch.object(away, "_write", delayed):
        away._on_event(_event())
        await asyncio.wait_for(started.wait(), 2)
        away.stop()
        await asyncio.sleep(0)
        release.set()
        await away.async_stop()
    assert not away._tasks
    assert not module.sent


async def test_non_mapping_storage(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    key = "chatassistant.away_reply"
    hass_storage[key] = {"key": key, "version": 1, "data": [SETTING]}
    entry = await _setup(hass)
    assert entry.runtime_data.away_reply.settings == {}


@pytest.mark.parametrize("remove", [True, False])
async def test_pending_setting_during_unload(
    hass: HomeAssistant, hass_storage: dict[str, Any], remove: bool
) -> None:
    """A failed readback cannot recreate removed data or overwrite a new instance."""
    module = FakeModule()
    entry, away = await _away(hass, module, _period())
    started, release = asyncio.Event(), asyncio.Event()
    write = away._write

    async def failed_readback() -> dict[str, Any]:
        await write()
        started.set()
        await release.wait()
        raise OSError

    with patch.object(away, "_write", failed_readback):
        edit = asyncio.create_task(away.async_set("chat:owner", _period()))
        await asyncio.wait_for(started.wait(), 2)
        operation = (
            hass.config_entries.async_remove
            if remove
            else hass.config_entries.async_reload
        )
        unload = asyncio.create_task(operation(entry.entry_id))
        try:
            async with asyncio.timeout(3):
                while away._unsubs:
                    await asyncio.sleep(0)
            with pytest.raises(HomeAssistantError):
                await away.async_set("telegram", None)
            assert not unload.done()
        finally:
            release.set()
            with pytest.raises(HomeAssistantError) as err:
                await edit
            assert err.value.translation_key == "away_reply_storage"
            await unload
    key = "chatassistant.away_reply"
    if not remove:
        current = entry.runtime_data.away_reply
        assert not current.settings["chat:owner"]["enabled"]
        await current.async_set("telegram", None)
    await away._store.async_flush()
    if remove:
        assert key not in hass_storage
    else:
        assert "telegram" not in hass_storage[key]["data"]["settings"]


async def test_unrelated_offline_station(
    hass: HomeAssistant, hass_ws_client: Any, hass_read_only_access_token: str
) -> None:
    runtime = (await _setup(hass)).runtime_data
    manager, away = runtime.session_manager, runtime.away_reply
    await _card(hass_ws_client, "st_home", "Tablet")
    guest = await _card(
        hass_ws_client, "st_guest", "Phone", access_token=hass_read_only_access_token
    )
    await _card(
        hass_ws_client, "st_offline", "Other", access_token=hass_read_only_access_token
    )
    manager.set_station_presence("st_offline", PRESENCE_AWAY)
    manager.unregister_station("st_offline", immediate=True)
    key = f"chat:{manager.get_station('st_home').user_id}"
    away.set(key, {**SETTING, "everyone": True})
    for _ in range(2):
        manager.set_station_presence("st_home", PRESENCE_AWAY)
        await hass.async_block_till_done()
        away.on_chat_message("st_guest", "st_home", away.now())
        await _settle(away)
        manager.set_station_presence("st_home", PRESENCE_ONLINE)
        await hass.async_block_till_done()
    await guest.drain()
    assert len(guest.of("chat_auto_reply")) == 2


async def test_whatsapp_conflicting_event_identity(hass: HomeAssistant) -> None:
    runtime = (await _setup(hass)).runtime_data
    hub = runtime.messenger_hub
    module = hub.modules["whatsapp"] = WahaWhatsAppModule(
        hass, hub, "https://example.invalid", "test", "first"
    )
    module._note_account({"id": "account@c.us"})
    module.status = STATUS_CONNECTED
    module.async_send_text = AsyncMock(return_value={})
    runtime.away_reply.set("whatsapp", _period(everyone=True))

    async def incoming(mid: str, identity: str) -> None:
        await module._handle_event(
            {
                "event": "message.any",
                "session": "first",
                "me": {"id": identity},
                "payload": {
                    "id": mid,
                    "timestamp": int(dt_util.utcnow().timestamp()),
                    "body": "hi",
                    "fromMe": False,
                    "from": "other@c.us",
                },
            }
        )
        await hass.async_block_till_done()
        await _settle(runtime.away_reply)

    await incoming("first", "different@c.us")
    await incoming("delayed", "account@c.us")
    module.async_send_text.assert_not_awaited()
    assert not runtime.away_reply.active("whatsapp")
    module._note_account({"id": "account@c.us"})
    await incoming("confirmed", "account:2@s.whatsapp.net")
    module.async_send_text.assert_awaited_once()


async def test_refresh_other_cards(
    hass: HomeAssistant, hass_ws_client: Any, hass_read_only_access_token: str
) -> None:
    runtime = (await _setup(hass)).runtime_data
    first = await _card(hass_ws_client, "st_home", "Tablet")
    second = await _card(hass_ws_client, "st_other", "Other")
    guest = await _card(
        hass_ws_client, "st_guest", "Phone", access_token=hass_read_only_access_token
    )
    state = (await first.cmd("chatassistant/away_reply/get"))["result"]
    uid = runtime.session_manager.get_station("st_guest").user_id
    result = await first.cmd(
        "chatassistant/away_reply/set",
        target="chat",
        revision=state["revisions"]["chat"],
        setting={**SETTING, "contacts": [uid]},
    )
    assert result["result"]["setting"]["contacts"] == [state["people"][0]["id"]]
    assert uid not in str((await second.cmd("chatassistant/away_reply/get"))["result"])
    assert second.of("away_reply_updated") == [{"event_type": "away_reply_updated"}]
    module = runtime.messenger_hub.modules["telegram"] = FakeModule()
    module.account_ids = ()
    await second.cmd("chatassistant/away_reply/get")
    module.account_ids = ("linked",)
    for _ in range(2):
        runtime.away_reply._on_event({"type": "status", "key": "telegram"})
    await second.drain()
    await guest.drain()
    assert len(second.of("away_reply_updated")) == 2
    assert not guest.of("away_reply_updated")
