"""Scheduled messenger messages (v2.24.0) in a real Home Assistant.

A fake module records what is sent. Checked: planning over the websocket,
sending at the due time, change/cancel/send now, retries while the module
fails, a missed message after a long downtime, and the stored data.
"""
from __future__ import annotations

from datetime import timedelta
from typing import Any

from pytest_homeassistant_custom_component.common import async_fire_time_changed
from test_live_media import FakeModule, _setup

from custom_components.chatassistant.messenger.base import MessengerError
from custom_components.chatassistant.scheduled import MAX_TRIES, RETRY_DELAY
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

DOMAIN = "chatassistant"


class SendingModule(FakeModule):
    """FakeModule that records sent texts and can fail on purpose."""

    def __init__(self) -> None:
        super().__init__()
        self.sent: list[tuple[str, str]] = []
        self.fail = 0

    async def async_send_text(self, chat_id: str, text: str, reply_to: str | None = None) -> dict[str, Any]:
        if self.fail:
            self.fail -= 1
            raise MessengerError("not connected")
        self.sent.append((chat_id, text))
        return {"module": "fake", "chat_id": chat_id, "id": 900 + len(self.sent), "text": text, "out": True}


class Ws:
    """Websocket client; a big freezer tick drops it, so cmd() reconnects then."""

    def __init__(self, factory: Any) -> None:
        self.factory = factory
        self.ws: Any = None
        self.n = 0
        self.stale = True

    async def cmd(self, type_: str, **data: Any) -> dict[str, Any]:
        if self.stale:
            self.ws = await self.factory()
            self.stale = False
        self.n += 1
        await self.ws.send_json({"id": self.n, "type": type_, **data})
        while True:
            msg = await self.ws.receive_json()
            if msg.get("id") == self.n and msg.get("type") == "result":
                return msg


async def _prepare(hass: HomeAssistant, hass_ws_client: Any) -> tuple[SendingModule, Ws]:
    await _setup(hass)
    module = SendingModule()
    hass.data[DOMAIN]["messenger_hub"].modules["fake"] = module
    WS.clear()
    WS.append(Ws(hass_ws_client))
    return module, WS[0]


def _later(seconds: float) -> str:
    return (dt_util.now() + timedelta(seconds=seconds)).isoformat()


WS: list[Ws] = []


async def _tick(hass: HomeAssistant, freezer: Any, seconds: float) -> None:
    for ws in WS:
        ws.stale = True
    freezer.tick(timedelta(seconds=seconds))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def test_schedule_send_change_cancel(
    hass: HomeAssistant, hass_ws_client: Any, freezer: Any, hass_storage: dict[str, Any]
) -> None:
    module, ws = await _prepare(hass, hass_ws_client)
    res = await ws.cmd("chatassistant/messenger/schedule", module="fake", chat_id="c1", chat_name="Oma", text="Guten Morgen!", due=_later(120))
    assert res["success"], res
    first = res["result"]["item"]
    assert first["status"] == "pending" and first["chat_name"] == "Oma"
    res = await ws.cmd("chatassistant/messenger/schedule", module="fake", chat_id="c1", text="Zweite", due=_later(300))
    second = res["result"]["item"]
    res = await ws.cmd("chatassistant/messenger/schedule", module="fake", chat_id="c2", text="Dritte", due=_later(600))
    third = res["result"]["item"]

    # Not in the past, not for a module that is off
    res = await ws.cmd("chatassistant/messenger/schedule", module="fake", chat_id="c1", text="x", due=_later(-3600))
    assert res["error"]["code"] == "past"
    res = await ws.cmd("chatassistant/messenger/schedule", module="telegram", chat_id="c1", text="x", due=_later(60))
    assert not res["success"]

    res = await ws.cmd("chatassistant/messenger/scheduled", module="fake", chat_id="c1")
    assert [i["text"] for i in res["result"]["items"]] == ["Guten Morgen!", "Zweite"]

    await _tick(hass, freezer, 60)
    assert module.sent == []
    await _tick(hass, freezer, 70)
    assert module.sent == [("c1", "Guten Morgen!")]

    # Change text and time of the second, cancel the third
    res = await ws.cmd("chatassistant/messenger/schedule_update", schedule_id=second["id"], text="Zweite, geändert", due=_later(30))
    assert res["success"] and res["result"]["item"]["text"] == "Zweite, geändert"
    res = await ws.cmd("chatassistant/messenger/schedule_update", schedule_id=third["id"], action="cancel")
    assert res["success"]
    res = await ws.cmd("chatassistant/messenger/schedule_update", schedule_id=third["id"], action="cancel")
    assert res["error"]["code"] == "not_found"
    await _tick(hass, freezer, 40)
    assert module.sent[-1] == ("c1", "Zweite, geändert")
    await _tick(hass, freezer, 600)
    assert len(module.sent) == 2  # the cancelled one stayed quiet

    # Send now
    res = await ws.cmd("chatassistant/messenger/schedule", module="fake", chat_id="c1", text="Sofort", due=_later(3600))
    res = await ws.cmd("chatassistant/messenger/schedule_update", schedule_id=res["result"]["item"]["id"], action="send_now")
    assert res["result"]["item"]["status"] == "sent" and module.sent[-1][1] == "Sofort"

    res = await ws.cmd("chatassistant/messenger/scheduled")
    assert res["result"]["items"] == []
    await _tick(hass, freezer, 5)
    assert hass_storage["chatassistant.scheduled"]["data"]["items"] == []
    assert first["id"]  # ids are handed out


async def test_schedule_retries_then_fails(
    hass: HomeAssistant, hass_ws_client: Any, freezer: Any
) -> None:
    module, ws = await _prepare(hass, hass_ws_client)
    module.fail = 2  # e.g. the module is still connecting after a restart
    await ws.cmd("chatassistant/messenger/schedule", module="fake", chat_id="c1", text="Später klappt es", due=_later(10))
    await _tick(hass, freezer, 15)
    assert module.sent == []
    await _tick(hass, freezer, RETRY_DELAY + 1)
    await _tick(hass, freezer, RETRY_DELAY + 1)
    assert module.sent == [("c1", "Später klappt es")]

    module.fail = 100
    res = await ws.cmd("chatassistant/messenger/schedule", module="fake", chat_id="c1", text="Klappt nie", due=_later(10))
    item_id = res["result"]["item"]["id"]
    await _tick(hass, freezer, 15)
    for _ in range(MAX_TRIES):
        await _tick(hass, freezer, RETRY_DELAY + 1)
    items = (await ws.cmd("chatassistant/messenger/scheduled"))["result"]["items"]
    assert len(items) == 1 and items[0]["status"] == "failed" and items[0]["error"] == "not connected"
    notes = hass.states.async_entity_ids("persistent_notification")
    assert notes or hass.data.get("persistent_notification")

    # Planning it again with a new time makes it pending again
    module.fail = 0
    res = await ws.cmd("chatassistant/messenger/schedule_update", schedule_id=item_id, due=_later(20))
    assert res["result"]["item"]["status"] == "pending"
    await _tick(hass, freezer, 25)
    assert module.sent[-1] == ("c1", "Klappt nie")


async def test_schedule_missed_after_downtime(hass: HomeAssistant, hass_storage: dict[str, Any], hass_ws_client: Any) -> None:
    now = dt_util.utcnow().timestamp()
    base = {"module": "fake", "chat_id": "c1", "chat_name": "Oma", "created": now - 90000, "user_id": None, "status": "pending", "tries": 0, "error": None, "finished": None}
    hass_storage["chatassistant.scheduled"] = {
        "version": 1,
        "key": "chatassistant.scheduled",
        "data": {"items": [
            {**base, "id": "old", "text": "Zu alt", "due": now - 86400},
            {**base, "id": "late", "text": "Etwas spät", "due": now - 3600},
        ]},
    }
    module, ws = await _prepare(hass, hass_ws_client)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=2))
    await hass.async_block_till_done()
    assert module.sent == [("c1", "Etwas spät")]
    items = (await ws.cmd("chatassistant/messenger/scheduled"))["result"]["items"]
    assert [(i["id"], i["status"], i["error"]) for i in items] == [("old", "failed", "missed")]
