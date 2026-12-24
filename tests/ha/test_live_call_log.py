"""Call log in a real Home Assistant (v2.22.0).

Cards connect over real websockets and call each other: answered call, missed
call (ring timeout), declined call, ring-all call picked up by one station,
house conference. Checked: the stored records with their durations and
statuses, who may read them, browser import, clearing, switching it off.
"""
from __future__ import annotations

from datetime import timedelta
import time
from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)
from test_live_transcripts import Card, _card

from custom_components.chatassistant.message_stats import MonitorUsage
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

DOMAIN = "chatassistant"


class Clock:
    """time.time() for call_log and session_manager; moves only by tick()."""

    def __init__(self) -> None:
        self.now = time.time()

    def time(self) -> float:
        return self.now

    def tick(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    fake = Clock()
    for module in ("call_log", "session_manager"):
        monkeypatch.setattr(f"custom_components.chatassistant.{module}.time", fake)
    return fake


SDP = {"type": "offer", "sdp": "v=0"}


async def _setup(hass: HomeAssistant, **options: Any) -> MockConfigEntry:
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={"ai_summary": False, "show_user_name": False, **options},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _log(card: Card) -> dict[str, Any]:
    res = await card.cmd("chatassistant/call_log/list", station_id=card.station_id)
    assert res["success"], res
    return res["result"]


async def test_call_log_records_calls(
    hass: HomeAssistant, hass_ws_client: Any, hass_storage: dict[str, Any], clock: Clock, freezer: Any
) -> None:
    await _setup(hass)
    a = await _card(hass_ws_client, "st_a", "Küche")
    b = await _card(hass_ws_client, "st_b", "Flur")
    c = await _card(hass_ws_client, "st_c", "Büro")

    # 1) answered: rings 4 s, talks 65 s
    assert (await a.cmd("chatassistant/call_offer", caller_id="st_a", target_id="st_b", sdp=SDP, call_mode="audio"))["success"]
    clock.tick(4)
    assert (await b.cmd("chatassistant/call_answer", callee_id="st_b", target_id="st_a", sdp=SDP, accepted_mode="audio"))["success"]
    clock.tick(65)
    assert (await a.cmd("chatassistant/call_end", sender_id="st_a", target_id="st_b"))["success"]

    # 2) declined by Büro
    clock.tick(100)
    assert (await a.cmd("chatassistant/call_offer", caller_id="st_a", target_id="st_c", sdp=SDP))["success"]
    clock.tick(3)
    assert (await c.cmd("chatassistant/call_reject", callee_id="st_c", target_id="st_a"))["success"]

    # 3) missed: nobody answers until the ring timeout
    clock.tick(100)
    assert (await b.cmd("chatassistant/call_offer", caller_id="st_b", target_id="st_c", sdp=SDP))["success"]
    clock.tick(60)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=61))
    await hass.async_block_till_done()

    # 4) ring-all from Küche, Büro picks up, talks 30 s
    clock.tick(100)
    assert (await a.cmd("chatassistant/call_offer", caller_id="st_a", target_id="all", sdp=SDP))["success"]
    clock.tick(2)
    assert (await c.cmd("chatassistant/call_answer", callee_id="st_c", target_id="st_a", sdp=SDP))["success"]
    clock.tick(30)
    assert (await c.cmd("chatassistant/call_end", sender_id="st_c", target_id="st_a"))["success"]

    # 5) house conference: Küche and Flur together for 120 s
    clock.tick(100)
    assert (await a.cmd("chatassistant/conference_join", station_id="st_a"))["success"]
    clock.tick(5)
    assert (await b.cmd("chatassistant/conference_join", station_id="st_b"))["success"]
    clock.tick(120)
    assert (await b.cmd("chatassistant/conference_leave", station_id="st_b"))["success"]
    assert (await a.cmd("chatassistant/conference_leave", station_id="st_a"))["success"]
    await hass.async_block_till_done()

    log = await _log(a)  # test users are administrators: everything
    assert log["enabled"] and log["everything"]
    records = log["records"]
    assert [r["kind"] for r in records] == ["conference", "broadcast", "call", "call", "call"]
    conf, broadcast, missed, declined, answered = records

    assert answered["status"] == "answered"
    assert answered["caller"] == "st_a" and answered["mode"] == "audio"
    assert answered["ring_s"] == 4 and answered["talk_s"] == 65
    assert {p["id"] for p in answered["participants"]} == {"st_a", "st_b"}
    assert all(p["answered"] for p in answered["participants"])

    assert declined["status"] == "declined" and declined["talk_s"] == 0
    assert missed["status"] == "missed" and missed["caller"] == "st_b"
    assert missed["ring_s"] >= 30

    assert broadcast["status"] == "answered" and broadcast["talk_s"] == 30
    parts = {p["id"]: p for p in broadcast["participants"]}
    assert parts["st_c"]["answered"] and not parts["st_b"]["answered"]

    assert conf["status"] == "answered"
    assert {p["id"] for p in conf["participants"]} == {"st_a", "st_b"}
    assert conf["talk_s"] == 125

    # Stored in .storage
    await hass.async_block_till_done()
    freezer.tick(5)  # let the delayed save run
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert len(hass_storage["chatassistant.call_log"]["data"]["records"]) == 5


async def test_call_log_visibility_import_and_off(
    hass: HomeAssistant, hass_ws_client: Any, hass_admin_user: Any, clock: Clock
) -> None:
    entry = await _setup(hass)
    a = await _card(hass_ws_client, "st_a", "Küche")
    b = await _card(hass_ws_client, "st_b", "Flur")
    assert (await a.cmd("chatassistant/call_offer", caller_id="st_a", target_id="st_b", sdp=SDP))["success"]
    assert (await b.cmd("chatassistant/call_answer", callee_id="st_b", target_id="st_a", sdp=SDP))["success"]
    clock.tick(10)
    assert (await b.cmd("chatassistant/call_end", sender_id="st_b", target_id="st_a"))["success"]

    # Browser history of this device: taken over once, no doubles
    now_ms = clock.now * 1000
    items = [
        {"timestamp": now_ms - 86400e3, "peerName": "Oma", "mode": "video", "status": "connected", "duration": 300, "snapshotData": "x" * 50},
        {"timestamp": now_ms - 2 * 86400e3, "peerName": "Oma", "mode": "audio", "status": "missed", "duration": 0},
    ]
    res = await a.cmd("chatassistant/call_log/add", station_id="st_a", items=items)
    assert res["result"]["added"] == 2
    res = await a.cmd("chatassistant/call_log/add", station_id="st_a", items=items)
    assert res["result"]["added"] == 0
    records = (await _log(a))["records"]
    assert [r["source"] for r in records] == ["live", "browser", "browser"]
    oma = records[1]
    assert oma["talk_s"] == 300 and oma["participants"][1]["name"] == "Oma"
    assert records[2]["status"] == "missed"

    # Not an administrator, visibility "own": only calls with own stations
    hass_admin_user.groups = []
    manager = hass.data[DOMAIN]["session_manager"]
    assert len(manager.call_log.records("st_x", "nobody", False)) == 0
    assert len(manager.call_log.records("st_b", None, False)) == 1
    manager.call_log.visibility = "all"
    assert len(manager.call_log.records("st_x", "nobody", False)) == 3

    # Switched off: nothing listed, nothing new recorded
    hass.config_entries.async_update_entry(entry, options={**entry.options, "call_log_enabled": False})
    await hass.async_block_till_done()
    assert not manager.call_log.enabled
    assert manager.call_log.records("st_a", None, True)  # kept until cleared

    # Retention: entries older than the configured days go away
    hass.config_entries.async_update_entry(entry, options={**entry.options, "call_log_enabled": True, "call_log_days": 1})
    await hass.async_block_till_done()
    manager = hass.data[DOMAIN]["session_manager"]
    clock.tick(7 * 3600)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(hours=7))
    await hass.async_block_till_done()
    assert [r["source"] for r in manager.call_log.records("st_a", None, True)] == ["live"]


async def test_call_log_options_step(hass: HomeAssistant, hass_ws_client: Any) -> None:
    entry = await _setup(hass)
    manager = hass.data[DOMAIN]["session_manager"]
    a = await _card(hass_ws_client, "st_a", "Küche")
    await a.cmd("chatassistant/call_log/add", station_id="st_a", items=[{"timestamp": dt_util.utcnow().timestamp() * 1000, "peerName": "Oma", "status": "connected", "duration": 5}])
    assert len(manager.call_log.records(None, None, True)) == 1

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "data_privacy"}
    )
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "statistics"})
    assert result["step_id"] == "statistics"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {"call_log_enabled": True, "call_log_days": 30, "call_log_visibility": "all", "call_log_clear": True},
    )
    await hass.async_block_till_done()
    assert entry.options["call_log_days"] == 30 and entry.options["call_log_visibility"] == "all"
    assert "call_log_clear" not in entry.options
    manager = hass.data[DOMAIN]["session_manager"]
    assert manager.call_log.records(None, None, True) == []
    assert manager.call_log.visibility == "all" and manager.call_log.retention_days == 30


async def test_call_log_partner_call(hass: HomeAssistant, hass_ws_client: Any, clock: Clock) -> None:
    """A call from the remote partner: one local leg, the partner as participant."""
    await _setup(
        hass,
        remote_enabled=True,
        remote_name="Kumpel",
        remote_url="https://partner.example",
        shared_secret="s" * 32,
    )
    manager = hass.data[DOMAIN]["session_manager"]
    sent: list[str] = []

    async def fake_send(action: str, *_args: Any, **_kwargs: Any) -> bool:
        sent.append(action)
        return True

    manager.async_send_to_remote = fake_send
    a = await _card(hass_ws_client, "st_a", "Küche")
    res = await manager._async_handle_partner_signal(
        {"action": "call_offer", "caller_name": "Kumpel", "call_mode": "video", "sdp": SDP}, None
    )
    assert res["status"] == "ringing"
    clock.tick(5)
    rid = next(s.station_id for s in manager._stations.values() if s.is_remote)
    assert (await a.cmd("chatassistant/call_answer", callee_id="st_a", target_id=rid, sdp=SDP))["success"]
    clock.tick(42)
    await manager._async_handle_partner_signal({"action": "call_end"}, None)
    await hass.async_block_till_done()

    record = manager.call_log.records(None, None, True)[0]
    assert record["status"] == "answered" and record["caller"] == rid
    assert record["ring_s"] == 5 and record["talk_s"] == 42
    remote = next(p for p in record["participants"] if p["remote"])
    assert remote["name"].startswith("Kumpel") and remote["answered"]


async def test_message_counter_and_sensors(
    hass: HomeAssistant, hass_ws_client: Any, clock: Clock, freezer: Any, hass_storage: dict[str, Any]
) -> None:
    """Stage 3 (v2.23.0): messenger counter and statistics sensors, both opt-in."""
    entry = await _setup(hass)
    hub = hass.data[DOMAIN]["messenger_hub"]
    # Off by default: nothing counted, no statistics sensors
    hub.emit({"type": "message", "module": "telegram", "chat": {"id": "1", "name": "Familie"}, "message": {"id": 1, "out": False}})
    assert hub.stats.days() == {}
    assert hass.states.get("sensor.chatassistant_hub_gesprachszeit_heute") is None
    assert not [s for s in hass.states.async_entity_ids("sensor") if s.endswith("_today")]

    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "message_stats_enabled": True, "stats_sensors": True}
    )
    await hass.async_block_till_done()
    hub = hass.data[DOMAIN]["messenger_hub"]
    assert hub.stats.enabled

    # Received, sent via the card and echoed by the module (counted once), invitation without message
    hub.emit({"type": "message", "module": "telegram", "chat": {"id": "1", "name": "Familie"}, "message": {"id": 10, "out": False, "text": "geheim"}})
    hub.emit({"type": "message", "module": "telegram", "chat": {"id": "1", "name": "Familie"}, "message": {"id": 11, "out": False}})
    hub.emit({"type": "sent", "module": "telegram", "message": {"id": 12, "chat_id": "1", "out": True}})
    hub.emit({"type": "message", "module": "telegram", "chat": {"id": "1", "name": "Familie"}, "message": {"id": 12, "out": True}})
    hub.emit({"type": "message", "module": "matrix", "chat": {"id": "!r"}})
    hub.emit({"type": "message", "module": "whatsapp", "chat": {"id": "9@c.us", "name": "Oma"}, "message": {"id": "a", "out": False}})
    hub.emit({"type": "read", "module": "whatsapp", "chat_id": "9@c.us"})
    day = dt_util.now().date().isoformat()
    counts = hub.stats.days()[day]
    assert counts["telegram|1"] == {"module": "telegram", "chat": "1", "name": "Familie", "in": 2, "out": 1}
    assert counts["whatsapp|9@c.us"]["in"] == 1
    assert hub.stats.totals(day) == {"in": 3, "out": 1}

    # Admin card gets the counts with the call log
    a = await _card(hass_ws_client, "st_a", "Küche")
    b = await _card(hass_ws_client, "st_b", "Flur")
    log = await _log(a)
    assert log["messages"]["enabled"] and log["messages"]["days"][day]["telegram|1"]["out"] == 1

    # One answered call of 90 s and one missed call
    assert (await a.cmd("chatassistant/call_offer", caller_id="st_a", target_id="st_b", sdp=SDP))["success"]
    assert (await b.cmd("chatassistant/call_answer", callee_id="st_b", target_id="st_a", sdp=SDP))["success"]
    clock.tick(90)
    assert (await a.cmd("chatassistant/call_end", sender_id="st_a", target_id="st_b"))["success"]
    clock.tick(10)
    assert (await b.cmd("chatassistant/call_offer", caller_id="st_b", target_id="st_a", sdp=SDP))["success"]
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=61))
    await hass.async_block_till_done()

    registry = er.async_get(hass)

    def state(key: str) -> Any:
        entity_id = registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_{key}")
        assert entity_id, key
        return hass.states.get(entity_id)

    assert float(state("talk_time_today").state) == 1.5
    assert state("talk_time_today").attributes["unit_of_measurement"] == "min"
    assert float(state("talk_time_month").state) == 1.5
    assert state("calls_today").state == "1"
    missed = state("missed_calls_today")
    assert missed.state == "1" and missed.attributes["last_caller"] == "Flur"
    msgs = state("messages_today")
    assert msgs.state == "4" and msgs.attributes == {**msgs.attributes, "received": 3, "sent": 1}

    # Stored without any text
    freezer.tick(10)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert "geheim" not in str(hass_storage["chatassistant.message_stats"])

    # Not an administrator: no message counts in the list
    from custom_components.chatassistant.websocket import _message_stats

    assert _message_stats(hass, False) == {"enabled": False, "days": {}}

    monitors = entry.runtime_data.session_manager.babyphones.stats
    monitors.record(MonitorUsage("cam", "Camera"), day, starts=1)
    assert monitors.days(None, ())

    # Clearing in the options step removes the counts as well; switching
    # the sensors off removes them from the registry
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "data_privacy"}
    )
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "statistics"})
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {"call_log_enabled": True, "call_log_days": 365, "call_log_visibility": "own",
         "message_stats_enabled": True, "stats_sensors": False, "call_log_clear": True},
    )
    await hass.async_block_till_done()
    assert hass.data[DOMAIN]["messenger_hub"].stats.days() == {}
    monitors = entry.runtime_data.session_manager.babyphones.stats
    assert monitors.days(None, ()) == {}
    for key in ("talk_time_today", "talk_time_month", "calls_today", "missed_calls_today", "messages_today"):
        assert registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_{key}") is None
