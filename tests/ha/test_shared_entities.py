from __future__ import annotations

import asyncio
from datetime import timedelta
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import (
    async_fire_time_changed,
    async_test_home_assistant,
)
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMockResponse,
)
from test_live_call_log import _setup
from test_live_friends import _other_user_card
from test_live_transcripts import Card, _card

from custom_components.chatassistant.const import DOMAIN
from custom_components.chatassistant.logbook import async_describe_events
from custom_components.chatassistant.shared_entities import (
    CONTROL,
    EVENT_CONTROL,
    SHARING,
    Sender,
    controllable,
    deadline,
    selectable,
    sharing_store,
)
from homeassistant import loader
from homeassistant.components.cover import CoverEntity, CoverEntityFeature
from homeassistant.components.cover.const import DATA_COMPONENT
from homeassistant.components.homeassistant.exposed_entities import (
    async_expose_entity,
    async_should_expose,
)
from homeassistant.components.http.const import KEY_HASS_USER
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.http import current_request
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util, slugify

URL = "https://home-b.example"
PATH = "/api/chatassistant/remote_signal"
SECRET = "a" * 40
TEMP = "sensor.secret_source"
WINDOW = "binary_sensor.secret_window"
ATTRS = {
    "friendly_name": "Indoor temperature",
    "device_class": "temperature",
    "unit_of_measurement": "°C",
    "state_class": "measurement",
    "private": "never sent",
}
BINARY = {"friendly_name": "Window", "device_class": "window"}
ITEM = {
    "key": "1" * 32,
    "domain": "sensor",
    "name": "Küche (1)",
    "value": 21.5,
    "device_class": "temperature",
    "state_class": "measurement",
    "unit": "°C",
}
SNAPSHOT = {"action": SHARING, "sent_at": 1, "entities": [ITEM], "expires": None}


def mirrors(hass: HomeAssistant) -> list[er.RegistryEntry]:
    return [
        e
        for e in er.async_get(hass).entities.values()
        if e.platform == DOMAIN and e.translation_key == "shared_reading"
    ]


async def form(hass: HomeAssistant, entry: Any, friend: Any) -> Any:
    api = hass.config_entries.options
    flow = await api.async_init(entry.entry_id)
    key = flow["flow_id"]
    await api.async_configure(key, {"next_step_id": "house"})
    choices = await api.async_configure(key, {"next_step_id": SHARING})
    assert choices["data_schema"].schema["friend"].config["options"] == [
        {"value": friend.friend_id, "label": friend.name}
    ]
    error = await api.async_configure(key, {})
    assert error["errors"]["friend"] == "family_friend_required"
    return await api.async_configure(key, {"friend": friend.friend_id})


@pytest.mark.parametrize("origin", [URL, "https://192.168.10.45"])
async def test_two_homes(
    hass: HomeAssistant,
    hass_client_no_auth: Any,
    aioclient_mock: Any,
    tmp_path: Path,
    origin: str,
) -> None:
    """Bridge the outgoing HTTPS mock to the other HA's actual remote view."""
    receiver = await _setup(hass)
    manager = receiver.runtime_data.session_manager
    peer = manager.friends.add("Other home", "https://home-a.example", SECRET, None)
    client = await hass_client_no_auth()
    assert (await client.post(PATH, json=SNAPSHOT)).status == 403
    assert (await client.post(PATH, json={**SNAPSHOT, "secret": "wrong"})).status == 401
    assert not mirrors(hass)
    sent = []

    async def route(method: str, url: str, body: dict[str, Any]) -> Any:
        if body["action"] != SHARING:
            return AiohttpClientMockResponse(method, url, json={"status": "ok"})
        response = await client.post(PATH, json=body)
        result = await response.json()
        sent.append((body, result))
        return AiohttpClientMockResponse(method, url, json=result)

    aioclient_mock.post(origin + PATH, side_effect=route)
    async with async_test_home_assistant(config_dir=str(tmp_path)) as home:
        home.data.pop(loader.DATA_CUSTOM_COMPONENTS)
        source = await _setup(home, friend_origins=[origin])
        sender = source.runtime_data.session_manager
        friend = sender.friends.add("Neighbour", origin, SECRET, None)
        sender.friends.add("Personal", origin, "p" * 40, "user")
        sender.friends.add_room("Room", "test_room_123", None)
        home.states.async_set(TEMP, "21.5", ATTRS)
        home.states.async_set(WINDOW, "on", BINARY)
        home.states.async_set("sensor.text", "private", {"friendly_name": "Text"})
        assert not sent
        selection = await form(home, source, friend)
        options = selection["data_schema"].schema["entities"].config
        assert TEMP in options["include_entities"]
        assert "sensor.text" not in options["include_entities"]
        today = dt_util.now().date().isoformat()
        await home.config_entries.options.async_configure(
            selection["flow_id"], {"entities": [TEMP, WINDOW], "until": today}
        )
        await home.async_block_till_done()
        await hass.async_block_till_done()
        assert len(sent) == 2, sent
        body, result = sent[-1]
        assert result == {"status": "ok"}
        assert body["expires"] == deadline(today)
        assert all(
            term not in json.dumps(body)
            for term in (TEMP, WINDOW, "never sent", "private", "home-b")
        )
        rows = mirrors(hass)
        assert len(rows) == 2, rows
        assert len({e.device_id for e in rows}) == 1
        device = dr.async_get(hass).async_get(rows[0].device_id)
        assert device.name == peer.name
        assert {hass.states.get(e.entity_id).state for e in rows} == {"21.5", "on"}
        for row in rows:
            assert row.entity_id.endswith("_guest_" + slugify(peer.name))
            assert not row.disabled
            for assistant in ("conversation", "cloud.alexa", "cloud.google_assistant"):
                assert not row.options[assistant]["should_expose"]
        selection = await form(home, source, friend)
        with patch.object(
            dt_util, "utcnow", return_value=dt_util.utcnow() + timedelta(seconds=10)
        ):
            await home.config_entries.options.async_configure(
                selection["flow_id"], {"entities": []}
            )
            await home.async_block_till_done()
            async_fire_time_changed(home, dt_util.utcnow())
            await home.async_block_till_done()
            await hass.async_block_till_done()
        assert not mirrors(hass), sent
        assert not dr.async_get(hass).async_get(device.id)
        assert await home.config_entries.async_unload(source.entry_id)
        await home.async_stop()
    assert await hass.config_entries.async_unload(receiver.entry_id)


async def test_reject_untrusted_snapshots(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    receive = manager.async_handle_remote_signal
    friend = manager.friends.add("Shared", URL, SECRET, None)
    personal = manager.friends.add("Personal", URL, "other", "owner")
    room = manager.friends.add_room("Room", "test_room_123", None)
    for peer in (personal, room, None):
        assert await receive(SNAPSHOT, peer) == {"error": "forbidden"}
    for invalid in (
        {"domain": "switch"},
        {"domain": "binary_sensor", "value": 1, "unit": None, "state_class": None},
        {
            "domain": "binary_sensor",
            "value": False,
            "device_class": "mystery",
            "unit": None,
            "state_class": None,
        },
        {"domain": "binary_sensor", "value": True},
        {"key": "sensor.local"},
        {"key": "F" * 32},
        {"device_class": "enum"},
        {"device_class": "mystery"},
        {"device_class": []},
        {"device_class": None, "unit": "private text"},
        {"device_class": None, "unit": "%", "state_class": "made up"},
        {"unit": "V"},
        {"name": "Invalid :"},
        {"name": "a\n"},
        {"name": ""},
        {"name": "x" * 41},
        {"name": " "},
        {"name": "🔔"},
        {"name": ["x"]},
        {"value": "a private note"},
        {"value": True},
        {"value": 10**400},
        {"value": 10**256},
        {"device_class": None, "unit": "%", "state_class": "measurement_angle"},
        {"value": float("inf")},
        {"value": float("nan")},
        {"state_class": "total_increasing"},
        {"entity_id": TEMP},
    ):
        result = await receive({**SNAPSHOT, "entities": [{**ITEM, **invalid}]}, friend)
        assert result == {"error": "invalid_snapshot"}, invalid
    for invalid in (
        {"entities": [None]},
        {"entities": [ITEM, ITEM]},
        {"entities": [ITEM] * 51},
        {"entities": {}},
        {"entities": [{"name": "x"}]},
        {"entities": [], "command": "unlock"},
        {"expires": True},
        {"expires": 2**64},
        {"entities": [{**ITEM, "name": "z" * 26000}]},
    ):
        assert await receive({**SNAPSHOT, **invalid}, friend) == {
            "error": "invalid_snapshot"
        }
    assert await receive({**SNAPSHOT, "expires": 1}, friend) == {"error": "expired"}
    assert not mirrors(hass)
    assert "private note" not in caplog.text
    manager._forget_friend(friend)
    assert await receive(SNAPSHOT, friend) == {"error": "forbidden"}
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert await receive(SNAPSHOT, personal) == {"error": "unsupported_action"}


async def test_lifecycle(hass: HomeAssistant, aioclient_mock: Any) -> None:
    assert await async_setup_component(hass, "homeassistant", {})
    aioclient_mock.post(URL + PATH, json={"status": "ok"})
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    friend = manager.friends.add("Peer", URL, SECRET, None)
    now = dt_util.utcnow()

    async def push(
        seconds: int, items: list[dict[str, Any]], end: int | None = None
    ) -> None:
        with patch.object(
            dt_util, "utcnow", return_value=now + timedelta(seconds=seconds)
        ):
            result = await manager.async_handle_remote_signal(
                {**SNAPSHOT, "entities": items, "expires": end, "sent_at": seconds + 1},
                friend,
            )
            assert result == {"status": "ok"}
            await hass.async_block_till_done()

    await push(0, [ITEM])
    (row,) = mirrors(hass)
    eid = row.entity_id
    assert not async_should_expose(hass, "conversation", eid)
    assert not selectable(hass, eid)
    async_expose_entity(hass, "conversation", eid, True)
    assert await manager.async_handle_remote_signal(SNAPSHOT, friend) == {
        "error": "rate_limited"
    }
    await push(5, [{**ITEM, "value": 24}])
    assert float(hass.states.get(eid).state) == 24
    await push(10, [{**ITEM, "name": "Renamed", "value": None}])
    assert hass.states.get(eid).state == "unavailable"
    assert hass.states.get(eid).attributes["friendly_name"].endswith("Renamed")
    assert async_should_expose(hass, "conversation", eid)
    manager.update_friend(friend, "New home", None)
    await hass.async_block_till_done()
    assert dr.async_get(hass).async_get(row.device_id).name == friend.name
    await push(15, [ITEM])
    async_fire_time_changed(hass, now + timedelta(seconds=916))
    await hass.async_block_till_done()
    assert hass.states.get(eid).state == "unavailable"
    await push(920, [ITEM])
    assert hass.states.get(eid).state == "21.5"
    await push(925, [])
    assert not mirrors(hass)
    assert hass.states.get(eid) is None
    with patch.object(dt_util, "utcnow", return_value=now + timedelta(seconds=930)):
        assert await manager.async_handle_remote_signal(SNAPSHOT, friend) == {
            "error": "out_of_order"
        }
    await push(930, [ITEM])
    assert mirrors(hass)[0].entity_id == eid
    manager._forget_friend(friend)
    await hass.async_block_till_done()
    assert not mirrors(hass)
    assert (
        len(dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)) == 1
    )
    assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize("expire_while_off", [True, False])
async def test_restart_expiry(
    hass: HomeAssistant, aioclient_mock: Any, expire_while_off: bool
) -> None:
    aioclient_mock.post(URL + PATH, json={"status": "ok"})
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    friend = manager.friends.add("Peer", URL, SECRET, None)
    end = dt_util.utcnow() + timedelta(minutes=3)
    snapshot = {**SNAPSHOT, "expires": int(end.timestamp())}
    assert await manager.async_handle_remote_signal(snapshot, friend) == {
        "status": "ok"
    }
    await hass.async_block_till_done()
    (row,) = mirrors(hass)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert manager.remote.sharing is None
    with patch.object(
        dt_util, "utcnow", return_value=end if expire_while_off else dt_util.utcnow()
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    if not expire_while_off:
        assert hass.states.get(row.entity_id).state == "unavailable"
        async_fire_time_changed(hass, end)
        await hass.async_block_till_done()
    assert not mirrors(hass)
    assert not dr.async_get(hass).async_get(row.device_id)
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_no_shared_household(hass: HomeAssistant) -> None:
    """Explain how to qualify and pick up a conversion without a reload."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    friend = manager.friends.add("Personal", URL, SECRET, "owner")
    manager.friends.add_room("Room", "ca-abcd-efgh-jkmn", None)
    api = hass.config_entries.options
    key = (await api.async_init(entry.entry_id))["flow_id"]
    await api.async_configure(key, {"next_step_id": "house"})
    empty = await api.async_configure(key, {"next_step_id": SHARING})
    assert "friend" not in empty["data_schema"].schema
    assert empty["errors"] == {"base": "share_no_friend"}
    assert (await api.async_configure(key, {"back": True}))["step_id"] == "house"
    manager.update_friend(friend, shared=True)
    choices = await api.async_configure(key, {"next_step_id": SHARING})
    assert choices["data_schema"].schema["friend"].config["options"] == [
        {"value": friend.friend_id, "label": friend.name}
    ]
    assert SHARING not in entry.options
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_options_validation(hass: HomeAssistant) -> None:
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    friend = manager.friends.add("Neighbour", URL, SECRET, None)
    hass.states.async_set(TEMP, "21", ATTRS)
    choice = await form(hass, entry, friend)
    api = hass.config_entries.options

    async def submit(**values: Any) -> Any:
        return await api.async_configure(choice["flow_id"], values)

    error = await submit(entities=[TEMP], until="2000-01-01")
    assert error["errors"] == {"until": "share_past"}
    error = await submit(entities=[TEMP, TEMP])
    assert error["errors"] == {"entities": "share_limit"}
    hass.states.async_set(TEMP, "private text", ATTRS)
    error = await submit(entities=[TEMP])
    assert error["errors"] == {"entities": "share_invalid"}
    hass.states.async_set(TEMP, "21", ATTRS)
    for reason, expected in (
        ("unsupported_action", "share_update"),
        ("forbidden", "family_friend_required"),
    ):
        with patch.object(
            manager, "_async_post_remote", return_value={"error": reason}
        ) as send:
            error = await submit(entities=[TEMP])
            assert error["errors"] == {"base": expected}
            assert send.call_args.args[3] == {"probe": True}
    assert SHARING not in entry.options
    manager._forget_friend(friend)
    assert (await submit(entities=[TEMP]))["step_id"] == SHARING
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_sender_timing_and_identity(
    hass: HomeAssistant, freezer: Any, aioclient_mock: Any
) -> None:
    aioclient_mock.post(URL + PATH, json={"status": "ok"})
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    peer = manager.friends.add("Peer", URL, SECRET, None)
    sharing = manager.remote.sharing
    registry = er.async_get(hass)
    registered = registry.async_get_or_create(
        "sensor", "demo", "one", suggested_object_id="heat"
    )
    eid = registered.entity_id
    hass.states.async_set(eid, "18", ATTRS)
    hass.states.async_set(WINDOW, "off", BINARY)
    sender = Sender(sharing, peer, {"sources": [registered.id, WINDOW]})
    sharing.senders[peer.friend_id] = sender
    sender.start()

    async def tick(seconds: int) -> None:
        # Some HA versions dispatch state and registry callbacks on the next turn.
        await hass.async_block_till_done()
        freezer.tick(seconds)
        async_fire_time_changed(hass)
        await hass.async_block_till_done()

    def lists() -> list[list[dict[str, Any]]]:
        return [
            data["entities"]
            for _, _, data, _ in aioclient_mock.mock_calls
            if data["action"] == SHARING
        ]

    await tick(1)
    (first,) = lists()
    key = first[0]["key"]
    assert first[0]["value"] == 18
    hass.states.async_set(eid, "19", ATTRS)
    hass.states.async_set(WINDOW, "on", BINARY)
    await tick(3)
    assert len(lists()) == 1
    await tick(2)
    assert len(lists()) == 2
    assert lists()[-1][1]["value"] is True
    assert lists()[-1][0]["value"] == 18
    await tick(55)
    assert lists()[-1][0]["value"] == 19
    assert len(lists()) == 3
    hass.states.async_set(WINDOW, "unavailable")
    await tick(6)
    assert lists()[-1][1] == {**first[1], "value": None}
    registry.async_update_entity(eid, new_entity_id="sensor.changed")
    hass.states.async_remove(eid)
    hass.states.async_set("sensor.changed", "20", {**ATTRS, "friendly_name": "New"})
    hass.states.async_set(eid, "42", ATTRS)
    await tick(61)
    assert lists()[-1][0]["key"] == key
    assert lists()[-1][0]["name"] == "New"
    assert lists()[-1][0]["value"] == 20
    registry.async_remove("sensor.changed")
    await tick(6)
    assert len(lists()[-1]) == 1
    count = len(lists())
    await tick(301)
    assert len(lists()) == count + 1
    await tick(65)
    await manager.async_handle_remote_signal({"action": "ping"}, peer)
    await tick(1)
    assert len(lists()) == count + 2
    manager._forget_friend(peer)
    await tick(305)
    assert len(lists()) == count + 2
    assert sender.stopped
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_sender_expiry_and_retries(hass: HomeAssistant, freezer: Any) -> None:
    await hass.config.async_set_time_zone("Europe/Berlin")
    assert deadline("2026-03-29") - deadline("2026-03-28") == 23 * 3600
    day = dt_util.now().date().isoformat()
    end = dt_util.utc_from_timestamp(deadline(day))
    freezer.move_to(end - timedelta(seconds=12))
    assert deadline("2026-10-25") - deadline("2026-10-24") == 25 * 3600
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    peer = manager.friends.add("Peer", URL, SECRET, None)
    sharing = manager.remote.sharing
    hass.states.async_set(TEMP, "12", ATTRS)
    sender = Sender(sharing, peer, {"sources": [TEMP], "until": day})
    sharing.senders[peer.friend_id] = sender
    sharing.outgoing.add(peer.friend_id)
    with patch.object(
        manager,
        "_async_post_remote",
        side_effect=[None, {"error": "rate_limited"}, {"status": "ok"}],
    ) as send:
        await sender._send()
        assert sender.due == end
        freezer.tick(12)
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
        assert send.call_args.args[3]["entities"] == []
        assert send.call_args.args[3]["expires"] is None
        assert not sender.stopped
        freezer.tick(5)
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
        assert sender.stopped
        assert not sharing.outgoing
        assert send.call_args.args[3]["entities"] == []
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_disabled_device(hass: HomeAssistant, aioclient_mock: Any) -> None:
    aioclient_mock.post(URL + PATH, json={"status": "ok"})
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    peer = manager.friends.add("Peer", URL, SECRET, None)
    assert await manager.async_handle_remote_signal(SNAPSHOT, peer) == {"status": "ok"}
    await hass.async_block_till_done()
    (row,) = mirrors(hass)
    devices = dr.async_get(hass)
    devices.async_update_device(row.device_id, disabled_by=dr.DeviceEntryDisabler.USER)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    changed = {**SNAPSHOT, "sent_at": 2, "entities": [{**ITEM, "value": 44}]}
    assert await manager.async_handle_remote_signal(changed, peer) == {"status": "ok"}
    await hass.async_block_till_done()
    assert mirrors(hass)[0].disabled
    assert not hass.states.get(row.entity_id)
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_registry_churn_and_names(hass: HomeAssistant, freezer: Any) -> None:
    """Bound live IDs and daily additions without touching local entities."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    peer = manager.friends.add("Peer", URL, SECRET, None)
    hass.states.async_set(TEMP, "42", ATTRS)
    sharing = manager.remote.sharing
    assert await sharing.receive(peer, {**SNAPSHOT, "probe": True}) == {
        "error": "invalid_snapshot"
    }
    assert await sharing.receive(peer, {**SNAPSHOT, "secret": "wrong"}) == {
        "error": "forbidden"
    }
    for index in range(4):
        items = [
            {**ITEM, "name": f"Meter {n}", "key": f"{index * 50 + n:032x}"}
            for n in range(50)
        ]
        assert await sharing.receive(
            peer, {**SNAPSHOT, "entities": items, "sent_at": index + 1}
        ) == {"status": "ok"}
        await hass.async_block_till_done()
        assert len(mirrors(hass)) == (50 if index < 3 else 0)
        freezer.tick(6)
    assert hass.states.get(TEMP).state == "42"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_removed_source_and_auth_failure(hass: HomeAssistant) -> None:
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    peer = manager.friends.add("Peer", URL, SECRET, None)
    sharing = manager.remote.sharing
    hass.states.async_set(TEMP, "7")
    hass.states.async_set(WINDOW, "bad", BINARY)
    assert not selectable(hass, WINDOW)
    assert not selectable(hass, "sensor.missing")
    assert selectable(hass, TEMP)
    sender = Sender(sharing, peer, {"sources": [TEMP]})
    sharing.senders[peer.friend_id] = sender
    with patch.object(
        manager, "_async_post_remote", return_value={"status": "ok"}
    ) as send:
        sender.start()
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
        assert send.call_args.args[3]["entities"][0]["name"] == "Sensor"
        hass.states.async_remove(TEMP)
        hass.states.async_set(TEMP, "99", ATTRS)
        await hass.async_block_till_done()
        send.return_value = {"status": "unauthorized"}
        await sender._send()
        assert send.call_args.args[3]["entities"] == []
        assert sender.stopped
        sharing.changing_grant(peer.friend_id)
        await sender._send()
        assert send.await_count == 2
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_admin_only(hass: HomeAssistant) -> None:
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    peer = manager.friends.add("Peer", URL, SECRET, None)
    api = hass.config_entries.options
    menu = await api.async_init(entry.entry_id)
    key = menu["flow_id"]
    await api.async_configure(key, {"next_step_id": "house"})
    selection = await form(hass, entry, peer)
    member = {KEY_HASS_USER: SimpleNamespace(is_admin=False)}
    token = current_request.set(member)
    try:
        assert (await api.async_configure(key, {"next_step_id": SHARING}))[
            "reason"
        ] == "friend_admin_only"
        assert (await api.async_configure(selection["flow_id"], {}))[
            "reason"
        ] == "friend_admin_only"
    finally:
        current_request.reset(token)
    assert SHARING not in entry.options
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_storage_and_removal(hass: HomeAssistant, aioclient_mock: Any) -> None:
    """Never persist a live reading, never restore corrupt or orphaned lists."""
    aioclient_mock.post(URL + PATH, json={"status": "ok"})
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    peer = manager.friends.add("Peer", URL, SECRET, None)
    await manager.async_handle_remote_signal(SNAPSHOT, peer)
    await hass.async_block_till_done()
    key = entry.entry_id
    assert await hass.config_entries.async_unload(key)
    store = sharing_store(hass, key)
    data = await store.async_load()
    snapshot = data["received"][peer.friend_id]
    assert snapshot["entities"][0]["value"] is None
    data["received"]["orphan"] = snapshot
    data["received"][peer.friend_id] = {"entities": ["bad"], "expires": None}
    await store.async_save(data)
    assert await hass.config_entries.async_setup(key)
    await hass.async_block_till_done()
    assert not mirrors(hass)
    assert not manager.remote.sharing.received
    await hass.config_entries.async_remove(key)
    await hass.async_block_till_done()
    assert await sharing_store(hass, key).async_load() is None


async def test_offline_revocation_and_reselection(
    hass: HomeAssistant, aioclient_mock: Any
) -> None:
    """Require new consent for replacements and retry revocations after reload."""
    aioclient_mock.post(URL + PATH, json={"status": "ok"})
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    peer = manager.friends.add("Peer", URL, SECRET, None)
    hass.states.async_set(TEMP, "1", ATTRS)

    async def save(ids: list[str]) -> None:
        page = await form(hass, entry, peer)
        await hass.config_entries.options.async_configure(
            page["flow_id"], {"entities": ids}
        )
        await hass.async_block_till_done()
        async_fire_time_changed(hass)
        await hass.async_block_till_done()

    await save([TEMP])
    previous = manager.remote.sharing
    hass.states.async_remove(TEMP)
    hass.states.async_set(TEMP, "3", ATTRS)
    await hass.async_block_till_done()
    assert previous.retired[peer.friend_id] == [TEMP]
    await save([TEMP])
    assert manager.remote.sharing is not previous
    assert manager.remote.sharing.senders[peer.friend_id].keys == [TEMP]
    with patch.object(manager, "_async_post_remote", return_value=None):
        await save([])
        assert peer.friend_id in manager.remote.sharing.outgoing
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert not manager.remote.sharing.outgoing
    assert [
        body for _, _, body, _ in aioclient_mock.mock_calls if body["action"] == SHARING
    ][-1]["entities"] == []
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_chat_display(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_read_only_access_token: str,
    aioclient_mock: Any,
) -> None:
    """Only incoming, visible mirrors are orderable, independently per viewer."""
    aioclient_mock.post(URL + PATH, json={"status": "ok"})
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    admin = await _card(hass_ws_client, "st_viewer", "Tablet")
    other = await _other_user_card(
        hass, hass_ws_client, hass_read_only_access_token, "st_b"
    )
    peer = manager.friends.add("Peer", URL, SECRET, None)
    private = manager.friends.add("Hidden", URL, "private", "different_user")
    fid = peer.friend_id
    display = "chatassistant/friends/display"
    directory = "chatassistant/friends/list"
    keys = [str(n) * 32 for n in range(1, 6)]

    async def send(seq: int, numbers: list[int]) -> None:
        items = [
            {**ITEM, "key": keys[n], "name": f"Room {n}", "value": seq} for n in numbers
        ]
        snapshot = {**SNAPSHOT, "sent_at": seq, "entities": items}
        now = dt_util.utcnow() + timedelta(seconds=seq * 10)
        with patch.object(dt_util, "utcnow", return_value=now):
            assert await manager.async_handle_remote_signal(snapshot, peer) == {
                "status": "ok"
            }
        await hass.async_block_till_done()

    async def read(card: Card, tiles: bool = False) -> list[str]:
        result = (await card.cmd(directory))["result"]
        assert result["tiles"] is tiles
        (friend,) = result["friends"]
        assert friend["friend_id"] == fid
        sensors = friend.get("sensors", [])
        for sensor in sensors:
            assert set(sensor) == {"name", "key", "entity_id"}
            assert hass.states.get(sensor["entity_id"]) is not None
        return [s["key"] for s in sensors]

    assert await read(admin) == []
    await send(1, [2, 1, 3, 0])
    assert await read(admin) == keys[:4]
    assert len(admin.of("friends_changed")) == 1
    await send(2, [3, 1, 2, 0])
    assert await read(admin) == keys[:4]
    assert len(admin.of("friends_changed")) == 1
    order = keys[:4][::-1]
    with patch.object(hass_admin_user.permissions, "check_entity", return_value=False):
        assert await read(admin) == []
        assert not (await admin.cmd(display, friend_id=fid, order=order))["success"]
    for bad in (
        {"order": order, "friend_id": private.friend_id},
        {"order": order, "friend_id": "missing"},
        {"order": keys[1:], "friend_id": fid},
        {"order": [keys[0]] * 4, "friend_id": fid},
        {"tiles": True, "user_id": "someone_else"},
        {"tiles": True, "friend_id": fid},
        {},
    ):
        assert not (await admin.cmd(display, **bad))["success"]
    tablet = await _other_user_card(
        hass, hass_ws_client, hass_read_only_access_token, "st_tablet"
    )
    assert (await other.cmd(display, tiles=True))["success"]
    assert (await other.cmd(display, friend_id=fid, order=order))["success"]
    assert await read(admin) == keys[:4]
    assert await read(other, True) == order
    assert await read(tablet, True) == order
    assert len(tablet.of("friends_changed")) == 2
    assert len(admin.of("friends_changed")) == 1
    registry = er.async_get(hass)
    original = mirrors(hass)[0].entity_id
    registry.async_update_entity(original, new_entity_id="sensor.renamed_mirror")
    await hass.async_block_till_done()
    hass.states.async_set(original, "123")
    info = (await other.cmd(directory))["result"]["friends"][0]["sensors"]
    assert {s["entity_id"] for s in info} == {item.entity_id for item in mirrors(hass)}
    assert original not in {s["entity_id"] for s in info}
    assert len(other.of("friends_changed")) == 2
    await send(3, [4, 3, 1, 0])
    expected = [keys[i] for i in (3, 1, 0, 4)]
    assert await read(other, True) == expected
    assert not (await other.cmd(display, friend_id=fid, order=order))["success"]
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    second = await _other_user_card(
        hass, hass_ws_client, hass_read_only_access_token, "st_c"
    )
    assert await read(second, True) == expected
    assert await read(admin) == [keys[i] for i in (0, 1, 3, 4)]
    assert (await second.cmd(display, tiles=False))["success"]
    manager = entry.runtime_data.session_manager
    peer = manager.friends.friends[fid]
    await send(4, [0, 1, 3])
    assert not (await second.cmd(display, friend_id=fid, order=expected[:3]))["success"]
    await send(5, [])
    assert await read(second) == []
    assert fid not in manager.remote.sharing.orders
    assert await hass.config_entries.async_unload(entry.entry_id)


OPEN_CLOSE = CoverEntityFeature.OPEN | CoverEntityFeature.CLOSE
ALL_ACTIONS = OPEN_CLOSE | CoverEntityFeature.STOP


def actuator(hass: HomeAssistant, domain: str, name: str) -> str:
    row = er.async_get(hass).async_get_or_create(
        domain, "demo", name, suggested_object_id=name
    )
    hass.states.async_set(
        row.entity_id,
        "closed" if domain == "cover" else "off",
        {
            "friendly_name": name,
            "private": "never sent",
            "supported_features": int(ALL_ACTIONS),
        },
    )
    return row.entity_id


async def test_control_authorization(
    hass: HomeAssistant,
    hass_client_no_auth: Any,
    aioclient_mock: Any,
    freezer: Any,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Exercise the real HTTP view, options reload and the local service boundary."""
    aioclient_mock.post(URL + PATH, json={"status": "ok", "control": "v1"})
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    peer = manager.friends.add("Private alias", URL, SECRET, None)
    fid = peer.friend_id
    manager.friends.add("Personal", URL, "b" * 40, "owner")
    client = await hass_client_no_auth()
    registry = er.async_get(hass)
    lamp = actuator(hass, "light", "lamp")
    blind = actuator(hass, "cover", "blind")
    view = actuator(hass, "switch", "view")
    for domain in ("lock", "alarm_control_panel", "script", "scene", "button"):
        eid = actuator(hass, domain, "excluded")
        assert not controllable(hass, eid)
        assert not selectable(hass, eid)
    hass.states.async_set("switch.unregistered", "off")
    assert not controllable(hass, "switch.unregistered")
    for device_class in ("door", "garage", "gate"):
        eid = actuator(hass, "cover", device_class)
        hass.states.async_set(eid, "closed", {"device_class": device_class})
        assert not selectable(hass, eid)
        assert not controllable(hass, eid)
    page = await form(hass, entry, peer)
    options = page["data_schema"].schema
    assert set(options["controls"].config["include_entities"]) == {lamp, blind, view}
    save = hass.config_entries.options.async_configure
    error = await save(page["flow_id"], {"entities": [view], "controls": [lamp]})
    assert error["errors"] == {"controls": "share_control_invalid"}
    await save(
        page["flow_id"],
        {
            "entities": [lamp, blind, view],
            "controls": [lamp, blind],
            "until": dt_util.now().date().isoformat(),
        },
    )
    await hass.async_block_till_done()
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    sharing = manager.remote.sharing
    peer = manager.friends.friends[fid]
    sender = sharing.senders[fid]
    sent = [body for _, _, body, _ in aioclient_mock.mock_calls if "entities" in body][
        -1
    ]
    assert all(
        term not in json.dumps(sent) for term in (lamp, blind, view, "never sent")
    )
    rows = {r["name"]: r for r in sent["entities"]}
    assert rows["view"]["domain"] == "binary_sensor"
    assert rows["lamp"]["domain"] == "switch"
    assert rows["blind"]["domain"] == "cover"
    calls = []
    audit = []
    descriptions = {}
    async_describe_events(hass, lambda _, event, fn: descriptions.setdefault(event, fn))
    hass.bus.async_listen(EVENT_CONTROL, callback(lambda event: audit.append(event)))

    async def perform(call: ServiceCall) -> None:
        calls.append((call.domain, call.service, dict(call.data)))
        if call.service == "turn_off":
            raise HomeAssistantError("private failure")

    for domain, action in (
        ("light", "turn_on"),
        ("light", "turn_off"),
        ("cover", "open_cover"),
    ):
        hass.services.async_register(domain, action, perform)

    def command(n: int, name: str = "lamp", **changes: object) -> dict[str, object]:
        return {
            "action": CONTROL,
            "secret": SECRET,
            "session": sent["session"],
            "key": rows[name]["key"],
            "operation": "on",
            "nonce": f"{n:032x}",
            "sent_at": int(dt_util.utcnow().timestamp() * 1000),
            **changes,
        }

    async def send(body: dict[str, object]) -> dict[str, str]:
        response = await client.post(PATH, json=body)
        return await response.json()

    assert (await client.post(PATH, json=command(1, secret="wrong"))).status == 401
    assert await send(command(1, secret="b" * 40)) == {"error": "forbidden"}
    unknown = SimpleNamespace(friend_id="missing", owner=None, kind="ha", secret=SECRET)
    assert await sharing.receive(unknown, command(1)) == {"error": "forbidden"}
    for change in (
        {"session": "bad"},
        {"sent_at": 1},
        {"nonce": []},
        {"key": lamp},
        {"entity_id": lamp},
        {"data": {"brightness": 50}},
        {"operation": []},
        {"secret": "wrong"},
    ):
        assert await sharing.receive(peer, command(1, **change)) == {
            "error": "forbidden"
        }
    assert await send(command(1, "view")) == {"error": "forbidden"}
    assert await send(command(2, operation="toggle")) == {"error": "forbidden"}
    assert await send(command(3, "blind")) == {"error": "forbidden"}
    assert await send(command(4, key="f" * 32)) == {"error": "forbidden"}
    assert not calls
    assert await send(command(5)) == {"status": "ok"}
    assert await send(command(5)) == {"error": "replay"}
    assert calls == [("light", "turn_on", {"entity_id": lamp})]
    assert await send(command(6, "blind", operation="open")) == {"status": "ok"}
    assert calls[-1] == ("cover", "open_cover", {"entity_id": blind})
    hass.states.async_set(blind, "closed", {"device_class": "garage"})
    assert await send(command(7, "blind", operation="open")) == {"error": "forbidden"}
    hass.states.async_set(blind, "closed", {"device_class": "blind"})
    registry.async_update_entity(blind, original_device_class="door")
    assert await send(command(8, "blind", operation="open")) == {"error": "forbidden"}
    assert await send(command(9, operation="off")) == {"error": "failed"}
    assert await send(command(10)) == {"status": "ok"}
    assert await send(command(11)) == {"error": "rate_limited"}
    assert len(calls) == 4
    await hass.async_block_till_done()
    assert len(audit) == 19
    assert all(
        SECRET not in str(e.data) and peer.name not in str(e.data) for e in audit
    )
    describe = descriptions[EVENT_CONTROL]
    log = describe(audit[-2])
    assert log["name"] == peer.name and log["entity_id"] == lamp
    assert "Turn on" in log["message"]
    assert "failed" in describe(audit[-1])["message"]
    assert "private failure" not in caplog.text
    for record in caplog.records:
        if record.name.startswith("custom_components.chatassistant"):
            assert peer.name not in record.message and SECRET not in record.message
    freezer.tick(61)
    assert await send(command(12)) == {"status": "ok"}
    registry.async_update_entity(lamp, new_entity_id="light.renamed")
    hass.states.async_set("light.renamed", "off")
    hass.states.async_set(lamp, "off")
    assert await send(command(13)) == {"status": "ok"}
    assert calls[-1][-1] == {"entity_id": "light.renamed"}
    registry.async_remove("light.renamed")
    assert await send(command(14)) == {"error": "forbidden"}
    freezer.move_to(dt_util.utc_from_timestamp(sender.expires))
    assert await send(command(15)) == {"error": "forbidden"}
    sharing.changing_grant(fid)
    assert await send(command(16)) == {"error": "forbidden"}
    assert len(calls) == 6
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_control_mirrors(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
    aioclient_mock: Any,
    freezer: Any,
) -> None:
    """Chat is manual. HA service access requires local opt-in and live state."""
    aioclient_mock.post(URL + PATH, json={"status": "ok"})
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    admin = await _card(hass_ws_client, "st_manual", "Tablet")
    reader = await _other_user_card(
        hass, hass_ws_client, hass_read_only_access_token, "st_read"
    )
    friend = manager.friends.add("Peer", URL, SECRET, None)
    fid = friend.friend_id
    one, two = "1" * 32, "2" * 32
    lamp = {
        **ITEM,
        "domain": "switch",
        "unit": None,
        "device_class": None,
        "state_class": None,
        "value": False,
    }
    blind = {
        **lamp,
        "key": two,
        "domain": "cover",
        "name": "Blind",
        "value": "opening",
        "cover_features": int(ALL_ACTIONS),
    }
    snapshot = {**SNAPSHOT, "session": "3" * 32, "entities": [lamp, blind]}
    receive = manager.async_handle_remote_signal
    for malformed in (
        {"session": None},
        {"entities": [{**lamp, "value": 1}]},
        {"entities": [{**blind, "value": "bad"}]},
        {"entities": [{**blind, "cover_features": 4}]},
        {"entities": [{**blind, "cover_features": True}]},
        {"entities": [{**lamp, "cover_features": 1}]},
        {"entities": [ITEM]},
    ):
        assert await receive({**snapshot, **malformed}, friend) == {
            "error": "invalid_snapshot"
        }
    assert await receive(snapshot, friend) == {"status": "ok"}
    await hass.async_block_till_done()
    directory = "chatassistant/friends/list"
    command = "chatassistant/friends/control"
    rows = (await admin.cmd(directory))["result"]["friends"][0]["sensors"]
    assert {s["control"] for s in rows} == {"cover", "switch"}
    assert "session" not in str(rows)
    assert all(
        "control" not in s
        for s in (await reader.cmd(directory))["result"]["friends"][0]["sensors"]
    )
    ids = {s["control"]: s["entity_id"] for s in rows}
    for eid in ids.values():
        assert not selectable(hass, eid)
        assert (
            not er.async_get(hass)
            .async_get(eid)
            .options["conversation"]["should_expose"]
        )
    assert hass.states.get(ids["cover"]).state == "opening"
    assert hass.states.get(ids["switch"]).state == "off"

    async def service(domain: str, name: str) -> None:
        await hass.services.async_call(
            domain, name, {"entity_id": ids[domain]}, blocking=True
        )

    with pytest.raises(HomeAssistantError) as err:
        await service("switch", "turn_on")
    assert err.value.translation_key == "share_not_exposed"
    with patch.object(
        manager, "_async_post_remote", return_value={"status": "ok"}
    ) as post:
        for card, key, op in (
            (reader, one, "on"),
            (admin, one, "open"),
            (admin, "4" * 32, "off"),
        ):
            assert not (await card.cmd(command, friend_id=fid, key=key, operation=op))[
                "success"
            ]
        post.assert_not_awaited()
        assert (await admin.cmd(command, friend_id=fid, key=one, operation="on"))[
            "success"
        ]
        assert post.call_args.args[2] == CONTROL
        body = post.call_args.args[3]
        assert set(body) == {"key", "operation", "nonce", "sent_at", "session"}
        assert body["key"] == one and body["session"] == snapshot["session"]
        assert post.call_args.kwargs == {"queueable": False, "quiet": True}
        assert hass.states.get(ids["switch"]).state == "off"
        post.return_value = {"error": "forbidden"}
        assert not (await admin.cmd(command, friend_id=fid, key=two, operation="stop"))[
            "success"
        ]
    page = await form(hass, entry, friend)
    await hass.config_entries.options.async_configure(
        page["flow_id"], {"expose": [one, two]}
    )
    await hass.async_block_till_done()
    peer = manager.friends.friends[fid]
    assert hass.states.get(ids["switch"]).state == "unavailable"
    assert not manager.remote.sharing.sessions
    reading = {
        **snapshot,
        "sent_at": 2,
        "entities": [{**lamp, "value": True}, {**blind, "value": "closed"}],
    }
    assert await receive(reading, peer) == {"status": "ok"}
    await hass.async_block_till_done()
    assert hass.states.get(ids["switch"]).state == "on"
    assert hass.states.get(ids["cover"]).state == "closed"
    with patch.object(
        manager, "_async_post_remote", return_value={"status": "ok"}
    ) as post:
        for name in ("open_cover", "stop_cover", "close_cover"):
            await service("cover", name)
        for name in ("turn_off", "turn_on"):
            await service("switch", name)
        assert [c.args[3]["operation"] for c in post.await_args_list] == [
            "open",
            "stop",
            "close",
            "off",
            "on",
        ]
        assert len({c.args[3]["nonce"] for c in post.await_args_list}) == 5
        post.return_value = None
        with pytest.raises(HomeAssistantError) as err:
            await service("switch", "turn_off")
        assert err.value.translation_key == "share_command_failed"
        assert hass.states.get(ids["switch"]).state == "on"
    freezer.tick(6)
    assert await receive({**SNAPSHOT, "sent_at": 3, "entities": []}, peer) == {
        "status": "ok"
    }
    await hass.async_block_till_done()
    assert not any(hass.states.get(eid) for eid in ids.values())
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_control_legacy_and_revocation(
    hass: HomeAssistant, aioclient_mock: Any
) -> None:
    aioclient_mock.post(URL + PATH, json={"status": "ok"})
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    friend = manager.friends.add("Peer", URL, SECRET, None)
    fid = friend.friend_id
    ids = [
        actuator(hass, domain, "demo") for domain in ("input_boolean", "fan", "cover")
    ]
    page = await form(hass, entry, friend)
    await hass.config_entries.options.async_configure(
        page["flow_id"], {"entities": ids, "controls": ids}
    )
    await hass.async_block_till_done()
    sender = manager.remote.sharing.senders[fid]
    await sender._send()
    assert sender.supported is False
    assert {r.domain for r in sender.cache.values()} == {"binary_sensor"}
    assert "session" not in aioclient_mock.mock_calls[-1][2]
    sender.supported = True
    with patch.object(
        manager, "_async_post_remote", return_value={"error": "invalid_snapshot"}
    ):
        await sender._send()
    assert sender.supported is False and not sender.cache
    page = await form(hass, entry, manager.friends.friends[fid])
    with patch.object(manager, "_async_post_remote", return_value=None):
        await hass.config_entries.options.async_configure(
            page["flow_id"], {"entities": ids}
        )
        assert sender.stopped
        await hass.async_block_till_done()
    assert not manager.remote.sharing.senders[fid].controls
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_control_round_trip(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_client_no_auth: Any,
    aioclient_mock: Any,
    freezer: Any,
) -> None:
    """Loop HTTPS back through the HA view for both directions of the protocol."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    peer = manager.friends.add("Peer", URL, SECRET, None)
    fid = peer.friend_id
    client = await hass_client_no_auth()
    commands = []

    async def route(
        method: str, url: str, body: dict[str, object]
    ) -> AiohttpClientMockResponse:
        if body["action"] == CONTROL:
            commands.append(body)
        result = await client.post(PATH, json=body)
        return AiohttpClientMockResponse(method, url, json=await result.json())

    aioclient_mock.post(URL + PATH, side_effect=route)
    fan = actuator(hass, "fan", "test_fan")
    calls = []

    async def turn_on(call: ServiceCall) -> None:
        calls.append(dict(call.data))

    hass.services.async_register("fan", "turn_on", turn_on)
    api = hass.config_entries.options
    page = await form(hass, entry, peer)
    await api.async_configure(page["flow_id"], {"entities": [fan], "controls": [fan]})
    await hass.async_block_till_done()
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    card = await _card(hass_ws_client, "st_control", "Tablet")
    result = await card.cmd("chatassistant/friends/list")
    row = result["result"]["friends"][0]["sensors"][0]
    assert row["control"] == "switch"
    assert (
        await card.cmd(
            "chatassistant/friends/control",
            friend_id=fid,
            key=row["key"],
            operation="on",
        )
    )["success"]
    assert calls == [{"entity_id": fan}]
    assert fan not in json.dumps(commands)
    assert hass.states.get(row["entity_id"]).state == "off"
    hass.states.async_set(fan, "on")
    await hass.async_block_till_done()
    freezer.tick(6)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get(row["entity_id"]).state == "on"
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    # A session-bound nonce remains unusable even after the replay cache resets.
    old = await client.post(PATH, json=commands[0])
    assert await old.json() == {"error": "forbidden"}
    peer = manager.friends.friends[fid]
    page = await form(hass, entry, peer)
    field = next(k for k in page["data_schema"].schema if k == "controls")
    assert field.description["suggested_value"] == [fan]
    freezer.tick(6)
    await api.async_configure(page["flow_id"], {"entities": [fan]})
    await hass.async_block_till_done()
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get(row["entity_id"]) is None
    assert mirrors(hass)[0].domain == "binary_sensor"
    assert calls == [{"entity_id": fan}]
    assert await hass.config_entries.async_unload(entry.entry_id)


async def grant_control(hass: HomeAssistant, entity_id: str) -> Sender:
    """Set up a single grant via the real options flow and send its first list."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    peer = manager.friends.add("Peer", URL, SECRET, None)
    page = await form(hass, entry, peer)
    await hass.config_entries.options.async_configure(
        page["flow_id"], {"entities": [entity_id], "controls": [entity_id]}
    )
    await hass.async_block_till_done()
    sender = manager.remote.sharing.senders[peer.friend_id]
    await sender._send()
    return sender


def remote_command(sender: Sender, operation: str, nonce: int = 1) -> dict[str, object]:
    return {
        "action": CONTROL,
        "session": sender.session,
        "key": next(iter(sender.cache.values())).key,
        "sent_at": int(dt_util.utcnow().timestamp() * 1000),
        "nonce": f"{nonce:032x}",
        "operation": operation,
    }


async def test_control_exposure_bound_to_domain(
    hass: HomeAssistant, aioclient_mock: Any
) -> None:
    """Only a new local opt-in can enable HA services for a different domain."""
    aioclient_mock.post(URL + PATH, json={"status": "ok"})
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    peer = manager.friends.add("Peer", URL, SECRET, None)
    fid = peer.friend_id
    row = {
        **ITEM,
        "domain": "switch",
        "unit": None,
        "device_class": None,
        "state_class": None,
        "value": True,
    }
    msg = {**SNAPSHOT, "session": "2" * 32, "entities": [row]}
    receive = manager.async_handle_remote_signal
    assert await receive(msg, peer) == {"status": "ok"}
    await hass.async_block_till_done()
    page = await form(hass, entry, peer)
    save = hass.config_entries.options.async_configure
    await save(page["flow_id"], {"expose": [row["key"]]})
    await hass.async_block_till_done()
    peer = manager.friends.friends[fid]
    stale = await form(hass, entry, peer)
    cover = {
        **row,
        "domain": "cover",
        "value": "closed",
        "cover_features": int(OPEN_CLOSE),
    }
    assert await receive({**msg, "sent_at": 2, "entities": [cover]}, peer) == {
        "status": "ok"
    }
    await hass.async_block_till_done()
    mirror = manager.remote.sharing.mirrors[fid][row["key"]]
    with patch.object(manager, "_async_post_remote") as post:
        with pytest.raises(HomeAssistantError) as err:
            await hass.services.async_call(
                "cover", "open_cover", {"entity_id": mirror.entity_id}, blocking=True
            )
        assert err.value.translation_key == "share_not_exposed"
        post.assert_not_awaited()
    error = await save(stale["flow_id"], {"expose": [row["key"]]})
    assert error["errors"] == {"expose": "share_control_invalid"}
    field = next(k for k in error["data_schema"].schema if k == "expose")
    assert field.description["suggested_value"] == []
    assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize("domain", ["light", "sensor"])
async def test_control_stale_state_selection(hass: HomeAssistant, domain: str) -> None:
    """A view-only selection must still identify the entry offered in the form."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    peer = manager.friends.add("Peer", URL, SECRET, None)
    registry = er.async_get(hass)
    original = registry.async_get_or_create(
        domain, "demo", "first", suggested_object_id="sample"
    )
    eid = original.entity_id
    value = "on" if domain == "light" else "21"
    hass.states.async_set(eid, value)
    page = await form(hass, entry, peer)
    registry.async_remove(eid)
    hass.states.async_remove(eid)
    await hass.async_block_till_done()
    replacement = registry.async_get_or_create(
        domain, "demo", "second", suggested_object_id="sample"
    )
    assert replacement.id != original.id and replacement.entity_id == eid
    hass.states.async_set(eid, value, {"friendly_name": "Replacement"})
    with patch.object(manager, "_async_post_remote") as post:
        error = await hass.config_entries.options.async_configure(
            page["flow_id"], {"entities": [eid]}
        )
        assert error["errors"] == {"entities": "share_invalid"}
        field = next(k for k in error["data_schema"].schema if k == "entities")
        assert field.description["suggested_value"] == []
        assert SHARING not in entry.options
        post.assert_not_awaited()
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_control_unload_window(hass: HomeAssistant, aioclient_mock: Any) -> None:
    """Block a real platform unload and try a fresh command in that interval."""
    aioclient_mock.post(URL + PATH, json={"status": "ok", "control": "v1"})
    sender = await grant_control(hass, actuator(hass, "light", "lamp"))
    entry = sender.owner.entry
    manager = sender.owner.manager
    busy, release = asyncio.Event(), asyncio.Event()
    unload = hass.config_entries.async_forward_entry_unload

    async def delayed(config: Any, domain: str) -> bool:
        if domain == "cover":
            busy.set()
            await release.wait()
        return await unload(config, domain)

    calls = []

    async def perform(call: ServiceCall) -> None:
        calls.append(call)

    hass.services.async_register("light", "turn_on", perform)
    with patch.object(
        hass.config_entries, "async_forward_entry_unload", side_effect=delayed
    ):
        task = asyncio.create_task(hass.config_entries.async_unload(entry.entry_id))
        try:
            await asyncio.wait_for(busy.wait(), timeout=5)
            result = await manager.async_handle_remote_signal(
                remote_command(sender, "on"), sender.friend
            )
            assert "error" in result
            assert not calls
        finally:
            release.set()
            assert await task


async def test_control_failed_unload_stays_closed(
    hass: HomeAssistant, aioclient_mock: Any
) -> None:
    """A partially unloaded entry must not resume command handling."""
    from custom_components.chatassistant import async_unload_entry

    aioclient_mock.post(URL + PATH, json={"status": "ok", "control": "v1"})
    sender = await grant_control(hass, actuator(hass, "light", "lamp"))
    entry = sender.owner.entry
    with patch.object(
        hass.config_entries, "async_unload_platforms", return_value=False
    ):
        assert not await async_unload_entry(hass, entry)
    assert sender.stopped and not sender.owner.ready
    assert await sender.owner.receive(sender.friend, remote_command(sender, "on")) == {
        "error": "forbidden"
    }
    assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize("outage", ["unavailable", "unknown", None])
async def test_control_offline_reload(
    hass: HomeAssistant, aioclient_mock: Any, freezer: Any, outage: str | None
) -> None:
    """A missing value must not be interpreted as withdrawal of a registered light."""
    aioclient_mock.post(URL + PATH, json={"status": "ok", "control": "v1"})
    lamp = actuator(hass, "light", "lamp")
    sender = await grant_control(hass, lamp)
    entry, manager = sender.owner.entry, sender.owner.manager
    fid = sender.friend.friend_id

    async def loopback() -> None:
        payload = aioclient_mock.mock_calls[-1][2]
        friend = manager.friends.friends[fid]
        assert await manager.async_handle_remote_signal(payload, friend) == {
            "status": "ok"
        }
        await hass.async_block_till_done()
        freezer.tick(6)

    await loopback()
    eid = next(iter(manager.remote.sharing.mirrors[fid].values())).entity_id
    registry = er.async_get(hass)
    original = registry.async_get(eid)
    assert hass.states.get(eid).state == "off"
    if outage is None:
        hass.states.async_remove(lamp)
    else:
        hass.states.async_set(lamp, outage)
    await sender._send()
    await loopback()
    assert hass.states.get(eid).state == "unavailable"
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    sender = manager.remote.sharing.senders[fid]
    await sender._send()
    await loopback()
    assert hass.states.get(eid).state == "unavailable"
    assert registry.async_get(eid).id == original.id
    assert (await sender.command(remote_command(sender, "on")))[0] == {
        "error": "forbidden"
    }
    hass.states.async_set(lamp, "on")
    await sender._send()
    await loopback()
    assert hass.states.get(eid).state == "on"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_control_offline_options(
    hass: HomeAssistant, aioclient_mock: Any
) -> None:
    """An existing offline grant remains visible and can still be removed."""
    aioclient_mock.post(URL + PATH, json={"status": "ok", "control": "v1"})
    lamp = actuator(hass, "light", "lamp")
    sender = await grant_control(hass, lamp)
    entry, manager = sender.owner.entry, sender.owner.manager
    fid = sender.friend.friend_id
    hass.states.async_set(lamp, "unavailable")
    other = actuator(hass, "switch", "other")
    hass.states.async_set(other, "unavailable")
    page = await form(hass, entry, sender.friend)
    schema = page["data_schema"].schema
    defaults = {
        str(key): key.description["suggested_value"]
        for key in schema
        if key.description and key.description.get("suggested_value") is not None
    }
    assert defaults["entities"] == defaults["controls"] == [lamp]
    assert schema["controls"].config["include_entities"] == [lamp]
    save = hass.config_entries.options.async_configure
    await save(page["flow_id"], defaults)
    await hass.async_block_till_done()
    hass.states.async_set(lamp, "on")
    sender = manager.remote.sharing.senders[fid]
    await sender._send()
    assert next(iter(sender.cache.values())).domain == "switch"
    hass.states.async_set(lamp, "unknown")
    page = await form(hass, entry, sender.friend)
    await save(page["flow_id"], {"entities": [lamp], "controls": []})
    await hass.async_block_till_done()
    sender = manager.remote.sharing.senders[fid]
    await sender._send()
    reading = next(iter(sender.cache.values()))
    assert reading.domain == "binary_sensor" and reading.value is None
    assert not sender.controls
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_control_peer_upgrade(
    hass: HomeAssistant, aioclient_mock: Any, freezer: Any
) -> None:
    """Retry a negative capability probe at the next refresh, never per change."""
    aioclient_mock.post(URL + PATH, json={"status": "ok"})
    sender = await grant_control(hass, actuator(hass, "light", "lamp"))
    assert sender.supported is False
    with patch.object(
        sender.owner.manager,
        "_async_post_remote",
        return_value={"status": "ok", "control": "v1"},
    ) as post:
        freezer.tick(6)
        await sender._send()
        assert post.await_count == 1
        assert post.call_args.args[3]["entities"][0]["domain"] == "binary_sensor"
        freezer.tick(295)
        await sender._send()
        assert post.await_count == 3
        assert post.await_args_list[1].args[3] == {"probe": True}
        assert post.call_args.args[3]["entities"][0]["domain"] == "switch"
    assert await hass.config_entries.async_unload(sender.owner.entry.entry_id)


async def test_control_cover_features(
    hass: HomeAssistant, aioclient_mock: Any, hass_ws_client: Any, freezer: Any
) -> None:
    """Check capabilities at the device, on the wire, on the mirror and in Chat."""
    aioclient_mock.post(URL + PATH, json={"status": "ok", "control": "v1"})
    assert await async_setup_component(hass, "cover", {})

    class SimpleCover(CoverEntity):
        _attr_name = "Shade"
        _attr_unique_id = "shade"
        _attr_supported_features = OPEN_CLOSE
        _attr_is_closed = True
        _attr_should_poll = False

        async def async_open_cover(self, **kwargs: object) -> None:
            self._attr_is_closed = False

        async def async_close_cover(self, **kwargs: object) -> None:
            self._attr_is_closed = True

    device = SimpleCover()
    await hass.data[DATA_COMPONENT].async_add_entities([device])
    sender = await grant_control(hass, device.entity_id)
    manager = sender.owner.manager
    peer = sender.friend
    body = aioclient_mock.mock_calls[-1][2]
    row = body["entities"][0]
    assert row["domain"] == "cover" and row["cover_features"] == OPEN_CLOSE
    assert (await sender.command(remote_command(sender, "stop")))[0] == {
        "error": "forbidden"
    }
    assert await manager.async_handle_remote_signal(body, peer) == {"status": "ok"}
    await hass.async_block_till_done()
    mirror = sender.owner.mirrors[peer.friend_id][row["key"]]
    assert (
        hass.states.get(mirror.entity_id).attributes["supported_features"] == OPEN_CLOSE
    )
    card = await _card(hass_ws_client, "st_shade", "Tablet")
    directory = (await card.cmd("chatassistant/friends/list"))["result"]
    assert directory["friends"][0]["sensors"][0]["actions"] == ["open", "close"]
    with patch.object(
        manager, "_async_post_remote", return_value={"status": "ok"}
    ) as post:
        result = await card.cmd(
            "chatassistant/friends/control",
            friend_id=peer.friend_id,
            key=row["key"],
            operation="stop",
        )
        assert not result["success"]
        post.assert_not_awaited()
    # The source must also reject an operation lost since its last snapshot.
    device._attr_supported_features = CoverEntityFeature.CLOSE
    device.async_write_ha_state()
    assert (await sender.command(remote_command(sender, "open", 2)))[0] == {
        "error": "forbidden"
    }
    freezer.tick(6)
    await sender._send()
    body = aioclient_mock.mock_calls[-1][2]
    assert await manager.async_handle_remote_signal(body, peer) == {"status": "ok"}
    await hass.async_block_till_done()
    assert (
        hass.states.get(mirror.entity_id).attributes["supported_features"]
        == CoverEntityFeature.CLOSE
    )
    # Registry metadata is sufficient while an actuator is starting up.
    hass.states.async_set(device.entity_id, "unavailable")
    sender.cache.clear()
    await sender._send()
    offline = aioclient_mock.mock_calls[-1][2]["entities"][0]
    assert offline["domain"] == "cover" and offline["value"] is None
    assert offline["cover_features"] == CoverEntityFeature.CLOSE
    assert await hass.config_entries.async_unload(sender.owner.entry.entry_id)


async def test_control_group_sources(hass: HomeAssistant, aioclient_mock: Any) -> None:
    """Reject integration groups both at selection and after granting control."""
    aioclient_mock.post(URL + PATH, json={"status": "ok", "control": "v1"})
    registry = er.async_get(hass)
    group = registry.async_get_or_create(
        "cover", "homematicip_cloud", "shuttergroup", original_device_class="shutter"
    )
    attrs = {"device_class": "shutter", "supported_features": int(ALL_ACTIONS)}
    hass.states.async_set(group.entity_id, "closed", attrs)
    assert not controllable(hass, group.entity_id)
    assert not selectable(hass, group.entity_id)
    blind = actuator(hass, "cover", "blind")
    sender = await grant_control(hass, blind)
    page = await form(hass, sender.owner.entry, sender.friend)
    assert (
        group.entity_id
        not in page["data_schema"].schema["controls"].config["include_entities"]
    )
    for nonce, marker in enumerate(
        ({"is_group": True}, {"is_hue_group": True}, {"entity_id": ["cover.member"]})
    ):
        hass.states.async_set(blind, "closed", {**attrs, **marker})
        assert not controllable(hass, blind)
        assert (await sender.command(remote_command(sender, "open", nonce)))[0] == {
            "error": "forbidden"
        }
    assert await hass.config_entries.async_unload(sender.owner.entry.entry_id)
