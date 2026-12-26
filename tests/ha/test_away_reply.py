"""Automatic reply while nobody is home, in a real Home Assistant.

The messenger modules are mocks: nothing is sent anywhere. Checked: who gets a
reply and who not, one reply per contact and absence (also after a reload),
the cap per hour, failed sends, the period mode, the own chat between two
cards and the websocket commands with their rights.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import timedelta
import logging
from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_live_call_log import _setup
from test_live_transcripts import Card, _card

from custom_components.chatassistant.away_reply import (
    MAX_PER_HOUR,
    AwayReply,
    check_setting,
)
from custom_components.chatassistant.const import PRESENCE_AWAY, PRESENCE_ONLINE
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
    del hass.data["chatassistant"]["messenger_hub"].modules["telegram"]
    away.set("telegram", {**SETTING, "contacts": ["other@chat"]})
    await _emit(hass, _event("other@chat"))
    assert caplog.text.count("Automatic reply via telegram failed:") == 2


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
    res = await home.cmd(
        "chatassistant/away_reply/set",
        target="chat",
        setting={**SETTING, "contacts": [writer.user_id]},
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
        )
        assert res["success"], res
        await home.drain()
        await guest.drain()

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
    away.on_chat_message("nobody", "st_home")
    manager.send_to_station = lambda *_: False
    away.settings[f"chat:{owner.user_id}"]["everyone"] = True
    away.on_chat_message("st_home", "st_guest")
    away._absence.clear()
    away.sync_presence()
    away.on_chat_message("st_guest", "st_home")
    assert "Automatic reply via chat failed" in caplog.text


async def test_commands(
    hass: HomeAssistant, hass_ws_client: Any, hass_read_only_access_token: str
) -> None:
    entry = await _setup(hass)
    hass.data["chatassistant"]["messenger_hub"].modules["telegram"] = FakeModule()
    admin = Card(await hass_ws_client(), "")
    user = Card(await hass_ws_client(access_token=hass_read_only_access_token), "")
    res = await admin.cmd("chatassistant/away_reply/get")
    assert res["result"]["chat"] is None
    assert "telegram" in res["result"]["modules"]
    assert res["result"]["messengers"]["telegram"] is None
    assert res["result"]["active"] == []
    res = await user.cmd("chatassistant/away_reply/get")
    assert set(res["result"]) == {"chat", "people", "active"}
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
        setting={**SETTING, "text": ""},
    )
    assert res["error"]["code"] == "invalid_format"
    res = await admin.cmd(
        "chatassistant/away_reply/set",
        target="telegram",
        setting={**SETTING, "mode": "period"},
    )
    assert res["error"] == {
        "code": "invalid_format",
        "message": "The period needs a start before its end.",
    }
    res = await admin.cmd(
        "chatassistant/away_reply/set", target="telegram", setting=SETTING
    )
    assert res["result"]["setting"]["groups"] is False
    assert res["result"]["setting"]["everyone"] is False
    res = await user.cmd("chatassistant/away_reply/set", target="chat", setting=SETTING)
    assert "active" not in res["result"]["setting"]
    # What get returns goes back to set unchanged, e.g. to switch it off
    for target in ("chat", "telegram"):
        got = (await admin.cmd("chatassistant/away_reply/get"))["result"]
        setting = got["chat"] if target == "chat" else got["messengers"][target]
        res = await admin.cmd(
            "chatassistant/away_reply/set",
            target=target,
            setting={**(setting or SETTING), "enabled": False},
        )
        assert res["success"], res
        assert res["result"]["setting"]["enabled"] is False
    res = await user.cmd("chatassistant/away_reply/set", target="chat", setting=None)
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
            "settings": {"telegram": SETTING, "broken": "x"},
            "absence": {"telegram": {"since": 5, "answered": []}, "bad": {}},
            "sent": {"telegram": [1.0, "x"], "bad": "x"},
        },
    }
    entry = await _setup(hass)
    away = entry.runtime_data.away_reply
    assert away is not None
    assert list(away.settings) == ["telegram"]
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
    assert await people(home) == [hass_read_only_user.id]
    assert await people(guest) == [hass_admin_user.id]

    async def areas(saved: dict[str, list[str]]) -> None:
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, "user_areas": saved}
        )
        await hass.async_block_till_done()

    # Restricted to the chat: same as before
    await areas({hass_read_only_user.id: ["chat"]})
    assert await people(guest) == [hass_admin_user.id]
    assert await people(home) == [hass_read_only_user.id]
    # Without chat: the station is no contact and the user may not ask at all
    await areas({hass_read_only_user.id: ["calls"]})
    assert await people(home) == []
    res = await guest.cmd("chatassistant/away_reply/get")
    assert res["success"] is False
