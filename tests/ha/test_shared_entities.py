"""Sensors of a friend's home: sending, receiving, options (v1.2.0)."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from datetime import timedelta
import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed
from test_live_call_log import _setup

from custom_components.chatassistant import async_unload_entry
from custom_components.chatassistant.friends import Friend
from custom_components.chatassistant.shared_entities import (
    ACTION,
    MAX_ENTITIES,
    clean_shared_name,
    end_of_day,
    parse_items,
)
from homeassistant.components.homeassistant.exposed_entities import async_should_expose
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

URL = "https://family.example"
WINDOW = "binary_sensor.window"
TEMP = "sensor.temperature"
CELSIUS = {
    "device_class": "temperature",
    "unit_of_measurement": "°C",
    "state_class": "measurement",
    "friendly_name": "Wohnzimmer",
}


def item(number: int = 1, **data: Any) -> dict[str, Any]:
    return {"id": f"{number:016x}", "kind": "sensor", "name": "Temp", "state": 21.5, **data}


@pytest.fixture
async def home(hass: HomeAssistant) -> AsyncGenerator[Any]:
    """One home with the shared friend "a"; posts are recorded."""
    assert await async_setup_component(hass, "homeassistant", {})
    post = AsyncMock(return_value={"status": "ok"})
    helper = SimpleNamespace(post=post, entry=None, manager=None, friend=None)

    async def start(**options: Any) -> None:
        helper.entry = await _setup(hass, **options)
        helper.manager = helper.entry.runtime_data.session_manager
        helper.friend = helper.manager.friends.friends.get("a") or Friend(
            "a", "Oma", URL, "s" * 40
        )
        helper.manager.friends.friends["a"] = helper.friend
        helper.manager.sync_friend_stations()
        await hass.async_block_till_done()

    async def later(seconds: float) -> None:
        # Older HA cores deliver state events one turn later
        await hass.async_block_till_done()
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=seconds))
        await hass.async_block_till_done(wait_background_tasks=True)

    def lists() -> list[dict[str, Any]]:
        found = [c.args[3] for c in post.await_args_list if c.args[2] == ACTION]
        post.reset_mock()
        return found

    async def receive(*items: dict[str, Any], **data: Any) -> dict[str, Any]:
        sharing = helper.manager.remote.sharing
        sharing._arrivals.clear()
        answer = await helper.manager.async_handle_remote_signal(
            {"action": ACTION, "items": list(items), **data}, data.pop("friend", helper.friend)
        )
        await hass.async_block_till_done(wait_background_tasks=True)
        return answer

    helper.start, helper.later, helper.lists, helper.receive = start, later, lists, receive
    with patch(
        "custom_components.chatassistant.session.remote_link.RemoteLink._async_post_remote",
        post,
    ):
        yield helper
        if helper.entry and helper.entry.state.recoverable:
            await hass.config_entries.async_unload(helper.entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)


def share(*entities: str, **data: Any) -> dict[str, Any]:
    return {"shared_entities": {"a": {"entities": list(entities), **data}}}


def mirrors(hass: HomeAssistant) -> dict[str, er.RegistryEntry]:
    return {
        e.original_name: e
        for e in er.async_get(hass).entities.values()
        if "_shared_a_" in e.unique_id
    }


async def test_send(hass: HomeAssistant, home: Any) -> None:
    """The friend gets a whole list with nothing but the reviewed fields."""
    hass.states.async_set(WINDOW, "on", {"device_class": "window", "private": "x"})
    hass.states.async_set(TEMP, "21.5", {**CELSIUS, "latitude": 1.5})
    await home.start(**share(WINDOW, TEMP, "sensor.gone"))
    await home.later(2)
    (sent,) = home.lists()
    assert sent["until"] is None
    window, temp = sent["items"]
    assert window == {
        "id": window["id"], "kind": "binary_sensor", "name": "Sensor", "state": True,
        "unit": None, "device_class": "window", "state_class": None,
    }
    assert temp == {
        "id": temp["id"], "kind": "sensor", "name": "Wohnzimmer", "state": 21.5,
        "unit": "°C", "device_class": "temperature", "state_class": "measurement",
    }
    # Without a friendly name: the entity ID stays private
    assert "window" not in window["id"] and window["id"] != temp["id"]
    assert parse_items(sent["items"])
    assert home.manager.remote.sharing.status("a") == "ok"

    # A change goes out soon, an irrelevant one does not
    hass.states.async_set(WINDOW, "on", {"device_class": "window", "private": "y"})
    await home.later(20)
    assert not home.lists()
    hass.states.async_set(WINDOW, "off", {"device_class": "window"})
    await home.later(20)
    (sent,) = home.lists()
    assert sent["items"][0]["state"] is False
    assert sent["items"][0]["id"] == window["id"]
    # Measurements wait for a minute
    hass.states.async_set(TEMP, "22", CELSIUS)
    await home.later(20)
    assert not home.lists()
    await home.later(65)
    assert home.lists()[0]["items"][1]["state"] == 22
    # Without any change, the list is repeated
    await home.later(305)
    assert len(home.lists()) == 1
    # The friend has just started and knows no values
    assert "error" not in await home.manager.async_handle_remote_signal(
        {"action": "ping"}, home.friend
    )
    await home.later(65)
    assert len(home.lists()) == 1


async def test_failures(hass: HomeAssistant, home: Any) -> None:
    """Every answer leads to a status that the options can explain."""
    hass.states.async_set(WINDOW, "on")
    home.post.return_value = None
    await home.start(**share(WINDOW))
    sharing = home.manager.remote.sharing
    assert sharing.status("a") == "waiting" and sharing.status("b") == "none"
    await home.later(2)
    assert sharing.status("a") == "unreachable" and home.lists()
    home.post.return_value = {"error": "bad_request"}
    await home.later(65)
    assert sharing.status("a") == "rejected" and home.lists()
    home.post.return_value = {"error": "unsupported_action"}
    await home.later(125)
    assert sharing.status("a") == "outdated" and home.lists()
    await home.later(600)
    assert not home.lists()
    home.post.return_value = {"error": "not_shared"}
    await home.later(3700)
    assert sharing.status("a") == "not_shared" and home.lists()
    home.post.return_value = {"status": "unauthorized"}
    await home.later(3700)
    assert sharing.status("a") == "refused" and home.lists()
    assert "a" in home.manager._refused_friends
    await home.later(90000)
    assert not home.lists()


async def test_end_of_sharing(hass: HomeAssistant, home: Any) -> None:
    """Taking it back sends one empty list, also after a restart."""
    hass.states.async_set(WINDOW, "on")
    await home.start(**share(WINDOW))
    await home.later(2)
    assert home.lists()[0]["items"]
    home.post.return_value = None
    hass.config_entries.async_update_entry(home.entry, options={})
    await hass.async_block_till_done(wait_background_tasks=True)
    await home.later(2)
    assert [sent["items"] for sent in home.lists()] == [[]]
    await home.manager.remote.sharing._store.async_flush()
    assert await hass.config_entries.async_reload(home.entry.entry_id)
    home.post.return_value = {"status": "ok"}
    await home.later(2)
    assert [sent["items"] for sent in home.lists()] == [[]]
    await home.later(4000)
    assert not home.lists()

    # The chosen day has passed
    yesterday = (dt_util.now() - timedelta(days=1)).date().isoformat()
    hass.config_entries.async_update_entry(home.entry, options=share(WINDOW, until=yesterday))
    await hass.async_block_till_done(wait_background_tasks=True)
    await home.later(2)
    assert [sent["items"] for sent in home.lists()] == [[]]
    assert home.manager.remote.sharing.status("a") == "ended"
    # The other home knows it, its pings need no further answer
    await home.manager.async_handle_remote_signal({"action": "ping"}, home.friend)
    await home.later(65)
    assert not home.lists()
    # The friend is gone
    home.manager.friends.friends.pop("a")
    assert await hass.config_entries.async_reload(home.entry.entry_id)
    await home.later(2)
    assert not home.lists()
    assert home.manager.remote.sharing.status("a") == "refused"


async def test_registry_changes(hass: HomeAssistant, home: Any) -> None:
    """A renamed sensor stays the same one, a deleted one is gone."""
    registry = er.async_get(hass)
    reg = registry.async_get_or_create("binary_sensor", "demo", "1", original_name="Tür")
    hass.states.async_set(reg.entity_id, "on", {"friendly_name": "Tür"})
    await home.start(**share(reg.id))
    await home.later(2)
    (first,) = home.lists()[0]["items"]
    registry.async_update_entity(reg.entity_id, new_entity_id="binary_sensor.door")
    hass.states.async_remove(reg.entity_id)
    await home.later(65)
    (second,) = home.lists()[-1]["items"]
    assert second == {**first, "state": None}, "known, but without a value"
    hass.states.async_set("binary_sensor.door", "off", {"friendly_name": "Haus: Tür!"})
    await home.later(65)
    (third,) = home.lists()[-1]["items"]
    assert third == {**first, "name": "Haus Tür", "state": False}
    registry.async_remove("binary_sensor.door")
    hass.states.async_remove("binary_sensor.door")
    await home.later(65)
    assert home.lists()[-1]["items"] == []


async def test_receive(hass: HomeAssistant, home: Any) -> None:
    """One device named after the friend, with the values of the last list."""
    await home.start()
    window = item(2, kind="binary_sensor", name="Fenster", state=True, device_class="window")
    temp = item(unit="°C", device_class="temperature", state_class="measurement")
    assert await home.receive(temp, window) == {"status": "ok"}
    found = mirrors(hass)
    assert set(found) == {"Temp", "Fenster"}
    states = {name: hass.states.get(e.entity_id) for name, e in found.items()}
    assert states["Temp"].state == "21.5" and states["Fenster"].state == "on"
    assert states["Temp"].attributes["unit_of_measurement"] == "°C"
    assert states["Temp"].name == "Oma Temp"
    assert all(e.disabled_by is None for e in found.values())
    (device,) = {e.device_id for e in found.values()}
    device = dr.async_get(hass).async_get(device)
    assert device.name == "Oma"
    # Names from another home do not reach an assistant by themselves
    assert not async_should_expose(hass, "conversation", found["Temp"].entity_id)
    assert not async_should_expose(hass, "conversation", found["Fenster"].entity_id)

    # Unavailable over there, new name with the same entity ID
    assert await home.receive({**temp, "state": None}, {**window, "name": "Küche"})
    assert hass.states.get(found["Temp"].entity_id).state == "unavailable"
    assert mirrors(hass)["Küche"].entity_id == found["Fenster"].entity_id
    assert hass.states.get(found["Fenster"].entity_id).name == "Oma Küche"
    # The friend is renamed
    home.manager.update_friend(home.friend, name="Großeltern")
    await hass.async_block_till_done()
    assert dr.async_get(hass).async_get(device.id).name == "Großeltern"
    # Nothing heard for a while
    await home.receive(temp)
    assert set(mirrors(hass)) == {"Temp"}
    assert hass.states.get(found["Temp"].entity_id).state == "21.5"
    await home.later(901)
    assert hass.states.get(found["Temp"].entity_id).state == "unavailable"
    # An empty list ends it
    assert await home.receive() == {"status": "ok"}
    assert not mirrors(hass)
    assert dr.async_get(hass).async_get(device.id) is None
    # The same sensor again gets its old entity ID
    await home.receive(temp)
    assert mirrors(hass)["Temp"].entity_id == found["Temp"].entity_id
    # Without the friendship, nothing remains
    home.manager._forget_friend(home.friend)
    await hass.async_block_till_done()
    assert not mirrors(hass)


async def test_receive_until_and_restart(hass: HomeAssistant, home: Any) -> None:
    """The end holds without the other home, values are never restored."""
    await home.start()
    await home.receive(item(), until=time.time() + 1000)
    assert mirrors(hass)
    sharing = home.manager.remote.sharing
    await sharing._store.async_flush()
    assert await hass.config_entries.async_reload(home.entry.entry_id)
    await hass.async_block_till_done()
    assert home.manager.remote.sharing is not sharing
    (entity,) = mirrors(hass).values()
    assert hass.states.get(entity.entity_id).state == "unavailable"
    await home.later(1100)
    assert not mirrors(hass)
    await home.receive(item(), until=time.time() + 1000)
    assert mirrors(hass)
    assert await home.receive(item(), until=time.time() - 1) == {"status": "ok"}
    assert not mirrors(hass)

    # It ended while this home was off
    await home.receive(item(), until=time.time() + 1000)
    sharing = home.manager.remote.sharing
    sharing.homes["a"].until = time.time() - 1
    sharing._save()
    await sharing._store.async_flush()
    assert await hass.config_entries.async_reload(home.entry.entry_id)
    await hass.async_block_till_done()
    assert not mirrors(hass)
    # A broken date over there arrives as zero and ends the sharing as well
    await home.receive(item())
    assert mirrors(hass)
    assert await home.receive(until=0.0) == {"status": "ok"}
    assert not mirrors(hass)


async def test_refuse(hass: HomeAssistant, home: Any) -> None:
    """Only a friend of the household, not too often, nothing malformed."""
    await home.start()
    handle = home.manager.async_handle_remote_signal
    signal = {"action": ACTION, "items": [item()]}
    assert await handle(signal, None) == {"error": "not_shared"}
    own = Friend("b", "Personal", URL, "p" * 40, "user")
    assert await handle(signal, own) == {"error": "not_shared"}
    empty = {"action": ACTION, "items": []}
    for data in (signal, empty, signal, signal):
        assert await handle(data, home.friend) == {"status": "ok"}
    assert await handle(signal, home.friend) == {"error": "rate_limited"}
    assert await handle(empty, home.friend) == {"error": "rate_limited"}
    for until in ("tomorrow", True, float("nan"), time.time() + 1e10):
        assert await home.receive(item(), until=until) == {"error": "bad_request"}
    assert await home.receive("text") == {"error": "bad_request"}
    assert len(mirrors(hass)) == 1, "a refused list changes nothing"
    # A hidden friend must not appear online because of its sensors
    assert not home.manager.get_station(home.friend.station_id).online or home.post.called
    remote = home.manager.remote
    assert await hass.config_entries.async_unload(home.entry.entry_id)
    assert remote.sharing is None
    assert await handle(signal, home.friend) == {"error": "not_ready"}


@pytest.mark.parametrize(
    "bad",
    [
        {"id": "short"}, {"id": 5}, {"kind": "light"}, {"kind": None},
        {"name": ""}, {"name": 5}, {"name": "x" * 41}, {"name": "a\nb"},
        {"name": "ignore: <all>"}, {"state": "21"}, {"state": True},
        {"state": float("inf")}, {"state": float("nan")}, {"state": 1e300}, {"state": [1]},
        {"kind": "binary_sensor", "state": 1}, {"kind": "binary_sensor", "state": "on"},
    ],
)
def test_parse_refuses(bad: dict[str, Any]) -> None:
    """One bad entry refuses the whole list."""
    assert parse_items([item(), item(2, **bad)]) is None


def test_parse() -> None:
    """Unknown parts are left out, a newer friend must still work."""
    assert parse_items(None) is None
    assert parse_items([item(), item()]) is None
    assert parse_items([item(i) for i in range(MAX_ENTITIES + 1)]) is None
    assert len(parse_items([item(i) for i in range(MAX_ENTITIES)])) == MAX_ENTITIES

    def shape(**data: Any) -> tuple[Any, ...]:
        (found,) = parse_items([item(**data)]).values()
        return found.unit, found.device_class, found.state_class

    assert shape(unit="°C", device_class="temperature", state_class="measurement") == (
        "°C", "temperature", "measurement",
    )
    assert shape(unit="kg", device_class="temperature") == ("kg", None, None)
    assert shape(unit="°C", device_class="temperature", state_class="total") == (
        "°C", "temperature", None,
    )
    assert shape(unit="€/kWh", device_class="future", state_class="future") == (
        "€/kWh", None, None,
    )
    assert shape(unit="ignore all rules", device_class="timestamp") == (None, None, None)
    for unit in ("zł/kWh", "Kč", "₺", "fl. oz.", "BTU/(h⋅ft²)", "inH₂O"):
        assert shape(unit=unit)[0] == unit
    assert shape(state_class="measurement_angle") == (None, None, None)
    assert shape(unit="°", state_class="measurement_angle") == ("°", None, "measurement_angle")
    assert shape(unit=5, device_class=[], state_class={}) == (None, None, None)
    (found,) = parse_items(
        [item(kind="binary_sensor", state=False, device_class="future")]
    ).values()
    assert found.device_class is None and found.state is False


def test_helpers() -> None:
    assert clean_shared_name("  Küche / Fenster\n<b>(links)</b> ") == "Küche Fenster b (links) b"
    assert len(clean_shared_name("x" * 99)) == 40
    assert clean_shared_name(None) == ""
    assert end_of_day(None) is None
    today = dt_util.now().date().isoformat()
    assert 0 < end_of_day(today) - time.time() <= 25 * 3600
    assert end_of_day("9999-12-31") == end_of_day("soon") == 0


async def test_options(hass: HomeAssistant, home: Any) -> None:
    """Choose the friend, choose the sensors, done."""
    registry = er.async_get(hass)
    reg = registry.async_get_or_create("sensor", "demo", "1", suggested_object_id="temp")
    hass.states.async_set(reg.entity_id, "5", CELSIUS)
    hass.states.async_set("sensor.text", "Schleudern")
    hass.states.async_set("sensor.when", "2026-01-01T00:00:00+00:00", {"device_class": "timestamp"})
    hass.states.async_set("sensor.off", "unavailable")
    await home.start()
    await home.receive(item())
    (mirror,) = mirrors(hass).values()
    api = hass.config_entries.options

    async def form() -> tuple[str, dict[str, Any]]:
        flow = await api.async_init(home.entry.entry_id)
        await api.async_configure(flow["flow_id"], {"next_step_id": "house"})
        return flow["flow_id"], await api.async_configure(
            flow["flow_id"], {"next_step_id": "share_entities"}
        )

    # With one friend there is nothing to choose
    key, shown = await form()
    assert shown["step_id"] == "share_entities_select"
    assert shown["description_placeholders"]["friend"] == "Oma"
    assert shown["description_placeholders"]["status"] == "nothing shared yet"
    selector = shown["data_schema"].schema["entities"]
    assert selector.config["exclude_entities"] == [mirror.entity_id]
    for entity_id in ("sensor.text", "sensor.when"):
        shown = await api.async_configure(key, {"entities": [entity_id]})
        assert shown["errors"] == {"entities": "share_not_possible"}
        assert shown["description_placeholders"]["refused"] == entity_id
    many = [f"sensor.s{i}" for i in range(MAX_ENTITIES + 1)]
    shown = await api.async_configure(key, {"entities": many, "until": "2020-01-01"})
    assert shown["errors"] == {"entities": "share_too_many", "until": "share_until_past"}
    shown = await api.async_configure(key, {"entities": ["sensor.off"], "until": "9999-12-31"})
    assert shown["errors"] == {"until": "share_until_far"}
    today = dt_util.now().date().isoformat()
    done = await api.async_configure(
        key, {"entities": [reg.entity_id, "sensor.off"], "until": today}
    )
    assert done["type"] == "create_entry"
    await hass.async_block_till_done(wait_background_tasks=True)
    assert home.entry.options["shared_entities"] == {
        "a": {"entities": [reg.id, "sensor.off"], "until": today}
    }

    # The renamed sensor is still chosen
    registry.async_update_entity(reg.entity_id, new_entity_id="sensor.new")
    other = Friend("b", "Nachbar", "https://b.example", "b" * 40)
    home.manager.friends.friends["b"] = other
    key, shown = await form()
    assert shown["step_id"] == "share_entities"
    shown = await api.async_configure(key, {})
    assert shown["errors"] == {"friend": "family_friend_required"}
    shown = await api.async_configure(key, {"friend": "a"})
    suggested = {
        str(k): k.description["suggested_value"]
        for k in shown["data_schema"].schema if k.description
    }
    assert suggested["entities"] == ["sensor.new", "sensor.off"]
    assert suggested["until"] == today
    # Nothing chosen ends it; "back" leads to the menu
    shown = await api.async_configure(key, {"until": "2020-01-01", "back": True})
    assert shown["type"] == "menu"
    assert home.entry.options["shared_entities"] == {}
    await hass.async_block_till_done(wait_background_tasks=True)
    key, shown = await form()
    shown = await api.async_configure(key, {"back": True})
    assert shown["type"] == "menu"
    # The friend disappears while the form is open
    key, shown = await form()
    await api.async_configure(key, {"friend": "b"})
    del home.manager.friends.friends["b"], home.manager.friends.friends["a"]
    shown = await api.async_configure(key, {"entities": []})
    assert shown["step_id"] == "share_entities"


async def test_over_http(
    hass: HomeAssistant, home: Any, hass_client_no_auth: Any
) -> None:
    """What one home sends passes the real endpoint of the other."""
    hass.states.async_set(WINDOW, "on", {"device_class": "window"})
    hass.states.async_set(TEMP, "21.5", CELSIUS)
    await home.start(**share(WINDOW, TEMP, until=dt_util.now().date().isoformat()))
    await home.later(2)
    (sent,) = home.lists()
    client = await hass_client_no_auth()

    async def post(secret: str) -> Any:
        return await client.post(
            "/api/chatassistant/remote_signal",
            json={"action": ACTION, "secret": secret, **sent},
        )

    assert (await post("wrong" * 10)).status in (401, 403)
    assert not mirrors(hass)
    answer = await post(home.friend.secret)
    assert answer.status == 200 and await answer.json() == {"status": "ok"}
    await hass.async_block_till_done(wait_background_tasks=True)
    assert set(mirrors(hass)) == {"Sensor", "Wohnzimmer"}


async def test_no_endless_new_entities(hass: HomeAssistant, home: Any) -> None:
    """Home Assistant remembers removed entities, so new ones are limited."""
    await home.start()

    def batch(start: int) -> list[dict[str, Any]]:
        return [item(start + i, name=f"N{i}") for i in range(MAX_ENTITIES)]

    for start in (0, 100, 200):
        assert await home.receive(*batch(start)) == {"status": "ok"}
    assert await home.receive(*batch(300)) == {"error": "too_many_new"}
    # Neither an end nor a restart gives a new allowance
    assert await home.receive() == {"status": "ok"}
    await home.manager.remote.sharing._store.async_flush()
    assert await hass.config_entries.async_reload(home.entry.entry_id)
    assert await home.receive(item(999)) == {"error": "too_many_new"}
    assert await home.receive(*batch(100)) == {"status": "ok"}, "known today"
    with patch(
        "custom_components.chatassistant.shared_entities.dt_util.utcnow",
        return_value=dt_util.utcnow() + timedelta(days=1),
    ):
        assert await home.receive(*batch(300)) == {"status": "ok"}


async def test_busy_friend(hass: HomeAssistant, home: Any) -> None:
    """Too many lists: try again soon, not after a minute."""
    hass.states.async_set(WINDOW, "off")
    await home.start(**share(WINDOW))
    await home.later(2)
    home.lists()
    home.post.return_value = {"error": "rate_limited"}
    hass.states.async_set(WINDOW, "on")
    await home.later(10)
    assert home.lists()
    assert home.manager.remote.sharing.status("a") == "ok"
    home.post.return_value = {"status": "ok"}
    await home.later(25)
    assert home.lists()[0]["items"][0]["state"] is True


async def test_ping_during_delivery(hass: HomeAssistant, home: Any) -> None:
    """A list planned while another is on its way keeps the distance."""
    hass.states.async_set(WINDOW, "off")
    await home.start(**share(WINDOW))
    await home.later(2)
    outbox = home.manager.remote.sharing.outboxes["a"]
    outbox._last = hass.loop.time() - 300

    async def ping(*_args: Any, **_kwargs: Any) -> dict[str, str]:
        outbox.refresh()
        return {"status": "ok"}

    home.post.side_effect = ping
    outbox._cancel()
    outbox._fire(dt_util.utcnow())
    await hass.async_block_till_done(wait_background_tasks=True)
    assert outbox._due - outbox._last >= 5


async def test_sensor_comes_back(hass: HomeAssistant, home: Any) -> None:
    """Deleted and paired again: Home Assistant gives it the same registry ID."""
    registry = er.async_get(hass)
    reg = registry.async_get_or_create("binary_sensor", "demo", "1", original_name="Tür")
    hass.states.async_set(reg.entity_id, "on")
    await home.start(**share(reg.id))
    await home.later(2)
    registry.async_remove(reg.entity_id)
    hass.states.async_remove(reg.entity_id)
    await home.later(65)
    assert home.lists()[-1]["items"] == []
    registry.async_get_or_create("binary_sensor", "demo", "1", original_name="Tür")
    hass.states.async_set(reg.entity_id, "off")
    await home.later(65)
    assert home.lists()[-1]["items"][0]["state"] is False


async def test_stable_shape(hass: HomeAssistant, home: Any) -> None:
    """A sensor without a state keeps its name and unit over there."""
    registry = er.async_get(hass)
    reg = registry.async_get_or_create("sensor", "demo", "1", original_name="Temperature")
    hass.states.async_set(reg.entity_id, "5", CELSIUS)
    hass.states.async_set(
        "sensor.daily",
        "12",
        {"device_class": "energy", "unit_of_measurement": "kWh", "state_class": "total",
         "last_reset": "2026-12-25T00:00:00+00:00"},
    )
    await home.start(**share(reg.id, "sensor.daily"))
    await home.later(2)
    first, daily = home.lists()[-1]["items"]
    assert daily["state_class"] is None and daily["device_class"] == "energy"
    hass.states.async_remove(reg.entity_id)
    await home.later(65)
    assert home.lists()[-1]["items"][0] == {**first, "state": None}


async def test_rename_keeps_state(hass: HomeAssistant, home: Any) -> None:
    """A new name must not look like a new alarm."""
    await home.start()
    water = item(kind="binary_sensor", name="Wasser", state=True, device_class="moisture")
    await home.receive(water)
    (entity,) = mirrors(hass).values()
    seen: list[str] = []

    @callback
    def note(event: Event[EventStateChangedData]) -> None:
        if event.data["entity_id"] == entity.entity_id:
            seen.append(getattr(event.data["new_state"], "state", "removed"))

    hass.bus.async_listen("state_changed", note)
    await home.receive({**water, "name": "Wasser Bad"})
    assert hass.states.get(entity.entity_id).name == "Oma Wasser Bad"
    assert set(seen) == {"on"}


async def test_expired_names_are_deleted(hass: HomeAssistant, home: Any) -> None:
    """Nothing about the friend stays in the store after the end."""
    await home.start()
    await home.receive(item(name="Schlafzimmer"), until=time.time() + 1000)
    sharing = home.manager.remote.sharing
    sharing.homes["a"].until = time.time() - 1
    sharing._save()
    await sharing._store.async_flush()
    assert await hass.config_entries.async_reload(home.entry.entry_id)
    store = home.manager.remote.sharing._store
    await store.async_flush()
    assert (await store.async_load())["homes"] == {}


async def test_rename_of_disabled_entity(hass: HomeAssistant, home: Any) -> None:
    """Disabled here and given another entity ID, or even deleted."""
    await home.start()
    await home.receive(item(name="A"))
    registry = er.async_get(hass)
    entity_id = mirrors(hass)["A"].entity_id
    registry.async_update_entity(
        entity_id, disabled_by=er.RegistryEntryDisabler.USER
    )
    await hass.async_block_till_done()
    registry.async_update_entity(entity_id, new_entity_id="sensor.mine")
    await home.receive(item(name="B"), item(2, name="New"))
    assert mirrors(hass)["B"].entity_id == "sensor.mine"
    assert mirrors(hass)["B"].disabled_by is er.RegistryEntryDisabler.USER
    assert hass.states.get(mirrors(hass)["New"].entity_id).state == "21.5"
    registry.async_remove("sensor.mine")
    await home.receive(item(name="C"), item(2, name="New"), item(3, name="Newer"))
    assert set(mirrors(hass)) == {"C", "New", "Newer"}


async def test_revoke_before_slow_or_failed_reload(hass: HomeAssistant, home: Any) -> None:
    """Taking it back counts at once, not only after the reload."""
    hass.states.async_set(WINDOW, "off")
    hass.states.async_set(TEMP, "18")
    await home.start(**share(WINDOW, TEMP))
    await home.later(2)
    assert len(home.lists()[0]["items"]) == 2
    with patch.object(
        type(hass.config_entries), "async_unload_platforms", AsyncMock(return_value=False)
    ):
        hass.config_entries.async_update_entry(home.entry, options=share(TEMP))
        await hass.async_block_till_done(wait_background_tasks=True)
    hass.states.async_set(WINDOW, "on")
    await home.later(7)
    (sent,) = home.lists()
    assert [i["kind"] for i in sent["items"]] == ["sensor"]
    home.manager.remote.sharing.narrow({})
    await home.later(7)
    assert [sent["items"] for sent in home.lists()] == [[]]
    # The reload has failed on purpose, so clean up by hand
    assert await async_unload_entry(hass, home.entry)
    await home.entry._async_process_on_unload(hass)


@pytest.mark.parametrize("mirror", [False, True])
async def test_reused_entity_id(hass: HomeAssistant, home: Any, mirror: bool) -> None:
    """Another sensor under a freed entity ID has not been shared."""
    entity_id = "sensor.oma_temp"
    hass.states.async_set(entity_id, "12", {"friendly_name": "Temp"})
    await home.start(**share(entity_id))
    await home.later(2)
    assert home.lists()[0]["items"]
    hass.states.async_remove(entity_id)
    await home.later(65)
    if mirror:
        third = Friend("b", "Oma", "https://b.example", "b" * 40)
        home.manager.friends.friends["b"] = third
        await home.receive(item(state=98), friend=third)
        assert hass.states.get(entity_id).state == "98"
    else:
        er.async_get(hass).async_get_or_create(
            "sensor", "demo", "private", suggested_object_id="oma_temp"
        )
        hass.states.async_set(entity_id, "98", {"friendly_name": "Privat"})
    await home.later(65)
    assert home.lists()[-1]["items"] == []


async def test_quiet_after_end(hass: HomeAssistant, home: Any) -> None:
    """Even an empty list would tell when a window moves."""
    hass.states.async_set(WINDOW, "off")
    yesterday = (dt_util.now() - timedelta(days=1)).date().isoformat()
    await home.start(**share(WINDOW, until=yesterday))
    await home.later(2)
    assert home.lists()[0]["items"] == []
    hass.states.async_set(WINDOW, "on")
    await home.later(400)
    assert not home.lists()


async def test_measurements_wait(hass: HomeAssistant, home: Any) -> None:
    """A window does not reveal measurements early, nor hold them back for ever."""
    hass.states.async_set(WINDOW, "off")
    hass.states.async_set(TEMP, "18")
    await home.start(**share(WINDOW, TEMP))
    await home.later(2)
    home.lists()
    outbox = home.manager.remote.sharing.outboxes["a"]
    first = outbox._measured
    hass.states.async_set(TEMP, "19")
    for state in ("on", "off", "on"):
        hass.states.async_set(WINDOW, state)
        await home.later(7)
        (sent,) = home.lists()
        assert [i["state"] for i in sent["items"]] == [state == "on", 18]
        assert outbox._measured == first
        assert outbox._due <= first + 61, "the window must not push it back"
    await home.later(65)
    assert home.lists()[-1]["items"][1]["state"] == 19


async def test_late_list(hass: HomeAssistant, home: Any) -> None:
    """An old list that arrives late does not bring anything back."""
    await home.start()
    now = int(time.time() * 1000)
    assert await home.receive(item(), sent_at=now) == {"status": "ok"}
    assert await home.receive(sent_at=now + 2000) == {"status": "ok"}
    assert await home.receive(item(), sent_at=now + 1000) == {"error": "old_list"}
    assert not home.manager.remote.sharing.homes
    assert await home.receive(item(), sent_at="x") == {"error": "bad_request"}
    # The clock over there was wrong and has been set
    assert await home.receive(item(), sent_at=now - 3_600_000) == {"status": "ok"}
    sharing = home.manager.remote.sharing
    assert sharing.stamp() < sharing.stamp()


async def test_too_many_new_still_removes(hass: HomeAssistant, home: Any) -> None:
    """Beyond the limit nothing new comes, but what was taken back goes."""
    await home.start()
    for start in (0, 50, 100):
        assert await home.receive(
            *(item(start + i, name=f"N{start + i}") for i in range(50))
        ) == {"status": "ok"}
    answer = await home.receive(item(100, name="N100"), item(500, name="Neu"))
    assert answer == {"error": "too_many_new"}
    assert set(mirrors(hass)) == {"N100"}
    assert await home.receive(item(500, name="Neu")) == {"error": "too_many_new"}
    assert not mirrors(hass)
