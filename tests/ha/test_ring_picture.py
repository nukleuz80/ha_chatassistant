from __future__ import annotations

import asyncio
from datetime import timedelta
from io import BytesIO
import sys
import threading
from types import SimpleNamespace
from unittest.mock import AsyncMock

from PIL import Image
import pytest

from custom_components.chatassistant import doorbell, snapshots
from homeassistant.components.image import ImageEntity, _async_get_image
from homeassistant.const import EVENT_CALL_SERVICE
from homeassistant.core import callback
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

camera = SimpleNamespace(async_get_image=None)
image = SimpleNamespace(async_get_image=None)


@pytest.fixture(autouse=True)
def providers(hass, monkeypatch):
    hass.states.async_set("camera.demo", "idle")
    monkeypatch.setattr(doorbell, "RING_FRAME_INTERVAL", 0.005)
    monkeypatch.setitem(sys.modules, "homeassistant.components.camera", camera)
    monkeypatch.setitem(sys.modules, "homeassistant.components.image", image)


def profile(key="a"):
    return doorbell.DoorbellProfile.from_dict(
        {
            "id": key,
            "ring_picture": True,
            "live": {"camera_entity": "camera.demo"},
            "poster": {"image_entity": "image.demo"},
        }
    )


def picture(color="black"):
    data = BytesIO()
    Image.new("RGB", (2, 2), color).save(data, "PNG")
    return SimpleNamespace(content=data.getvalue(), content_type="image/png")


def phone(hass, service="mobile_app_mock"):
    pushes = []

    async def send(**kwargs):
        assert kwargs.pop("target") == ["fixture"]
        pushes.append(SimpleNamespace(data=kwargs))

    hass.data["mobile_app"] = {
        "config_entries": {
            "fixture": SimpleNamespace(
                data={"device_name": service.removeprefix("mobile_app_")}
            )
        },
        "notify": SimpleNamespace(
            registered_targets={service: "fixture"}, async_send_message=send
        ),
    }
    hass.services.async_register("notify", service, AsyncMock())
    return pushes


def live_camera(monkeypatch, provider):
    """Simulate a different first frame for each concurrent capture."""
    sessions = set()

    async def fetch(*args, **kwargs):
        task = asyncio.current_task()
        if task not in sessions:
            sessions.add(task)
            return picture("red")
        return await provider(*args, **kwargs)

    monkeypatch.setattr(camera, "async_get_image", fetch)


async def test_late_event_and_timeout(hass, monkeypatch):
    fetch = AsyncMock(return_value=picture())
    monkeypatch.setattr(image, "async_get_image", fetch)
    monkeypatch.setattr(camera, "async_get_image", AsyncMock(side_effect=OSError))
    now = dt_util.utcnow()
    hass.states.async_set("image.demo", now.isoformat())
    stop = asyncio.Event()
    task = asyncio.create_task(
        doorbell._ring_picture(hass, profile(), now.timestamp(), stop)
    )
    await asyncio.sleep(0.02)
    fetch.assert_not_called()
    hass.states.async_set("image.demo", (now + timedelta(seconds=1)).isoformat())
    assert (await task).data == picture().content
    fetch.assert_awaited_once()
    monkeypatch.setattr(doorbell, "RING_TIMEOUT", 0.02)
    hass.states.async_set("image.demo", "unknown")
    assert await doorbell._ring_picture(hass, profile(), now.timestamp(), stop) is None
    item = profile()
    item.image_entity = ""
    assert await doorbell._ring_picture(hass, item, now.timestamp(), stop) is None


async def test_parallel_rings_and_unload(hass, monkeypatch, tmp_path):
    gate = asyncio.Event()

    async def delayed(*args, **kwargs):
        await gate.wait()
        return picture()

    live_camera(monkeypatch, delayed)
    monkeypatch.setattr(snapshots, "snapshot_dir", lambda hass: tmp_path)
    manager = doorbell.DoorbellManager(hass, lambda *_: 0)
    a, b = profile(), profile("b")
    assert doorbell.DoorbellProfile.from_dict(a.as_dict()).ring_picture
    manager._ring(a, {}, test=False)
    await asyncio.sleep(0.01)
    manager._ring(b, {}, test=False)
    manager._ring(a, {}, test=False)
    gate.set()
    await asyncio.gather(*manager.listeners)
    assert len(list(tmp_path.glob("door_*"))) == 2
    gate.clear()
    manager._ring(a, {}, test=False)
    await asyncio.sleep(0.01)
    await manager.unload()
    gate.set()
    await asyncio.gather(*hass.data[doorbell._RING_READS].values())
    assert not manager.listeners
    assert len(list(tmp_path.glob("door_*"))) == 2


async def test_admin_only(hass, monkeypatch, tmp_path):
    from custom_components.chatassistant import views

    monkeypatch.setattr(views, "_may_use", lambda *_: True)
    monkeypatch.setattr(
        type(hass.config), "path", lambda self, *args: str(tmp_path.joinpath(*args))
    )
    view = views.ChatAssistantSnapshotView(hass)
    url = await hass.async_add_executor_job(
        snapshots.save_door_snapshot, hass, "b" * 32, picture().content
    )
    filename = url.split("/")[-1]
    user = SimpleNamespace(is_admin=False)
    assert (await view.get({"hass_user": user}, filename)).status == 403
    user.is_admin = True
    response = await view.get({"hass_user": user}, filename)
    assert response.status == 200 and response.content_type == "image/png"
    assert response.headers["Cache-Control"] == "no-store"
    assert await hass.async_add_executor_job(snapshots.delete_snapshot, hass, filename)
    assert (await view.get({"hass_user": user}, filename)).status == 404


async def test_ring_delivery(hass, monkeypatch, tmp_path):
    from test_messenger_action import JPEG, _ready, _wa

    from custom_components.chatassistant import messenger_action

    wa = _wa()
    entry, _ = await _ready(hass, wa)
    account = entry.runtime_data.messenger_hub.action_account(wa)
    target = f"{account}:whatsapp:c1"
    gate = asyncio.Event()

    async def delayed(*args, **kwargs):
        await gate.wait()
        return SimpleNamespace(content=JPEG, content_type="image/jpeg")

    live_camera(monkeypatch, delayed)
    monkeypatch.setattr(snapshots, "snapshot_dir", lambda hass: tmp_path)
    manager = doorbell.DoorbellManager(hass, lambda *_: 0)
    item = profile()
    item.notify_targets = ["mobile_app_mock"]
    item.notify_unlock = True
    item.unlock_script = "script.mock"
    pushes = phone(hass)
    services = []
    hass.bus.async_listen(
        EVENT_CALL_SERVICE, callback(lambda event: services.append(event.data))
    )
    outcomes = []
    rings = []
    hass.config.external_url = "https://example.test/"

    async def record(event):
        if event.data["action"] == "ring":
            rings.append(event.data["ring_id"])
        if event.data["action"] == "messenger":
            outcomes.append(event.data["results"])

    hass.bus.async_listen(doorbell.EVENT_DOORBELL, record)
    item.ring_message = {
        "link": True,
        "targets": [target, target, f"{account}:whatsapp:unapproved"],
        "text": "{doorbell} {time} {person} {visitor}",
    }
    item.name = "Demo"
    _, push = manager._ring(item, {"event_id": "first"}, test=False)
    await push
    first = pushes[0].data["data"]
    assert "image" not in first and not wa.sent
    gate.set()
    await asyncio.gather(*manager.listeners)
    await hass.async_block_till_done()
    assert len(pushes) == 2
    assert not any(event["domain"] == "notify" for event in services)
    update = pushes[1].data["data"]
    assert update["tag"] == first["tag"] and update["actions"] == first["actions"]
    assert update["alert_once"] and update["image"].endswith(".jpg")
    assert len(wa.sent) == 1 and wa.sent[0][:2] == ("c1", "photo")
    assert wa.sent[0][2].startswith("Demo ") and "UNLOCK" not in wa.sent[0][2]
    assert wa.sent[0][2].splitlines()[1:] == [
        f"https://example.test/chatassistant/home?ca_tab=cam%3Aa&ca_ring={rings[0]}"
    ]
    assert outcomes == [["sent", "failed"]]
    assert not manager._ring_targets(item)
    item.ring_message.update(cooldown=0, away=["person.demo"])
    assert not manager._ring_targets(item)
    hass.states.async_set("person.demo", "home")
    assert not manager._ring_targets(item)
    hass.states.async_set("person.demo", "not_home")
    item.ring_message.update(start="23:59:59", end="00:00:00")
    monkeypatch.setattr(dt_util, "now", lambda: dt_util.utcnow().replace(hour=12))
    assert not manager._ring_targets(item)
    item.ring_message.update(start="08:00:00", end="18:00:00")
    item.notify_targets = []
    item.image_entity = ""
    monkeypatch.setattr(doorbell, "RING_TIMEOUT", 0.03)
    monkeypatch.setattr(doorbell, "RING_LATE_TIMEOUT", 0.03)
    monkeypatch.setattr(camera, "async_get_image", AsyncMock(side_effect=OSError))
    manager._ring(item, {}, test=False)
    await asyncio.gather(*manager.listeners)
    assert len(wa.sent) == 2 and wa.sent[-1][1] == "text"
    assert wa.sent[-1][2].endswith(f"&ca_ring={rings[1]}")
    wa.status = "offline"
    assert await messenger_action.async_send_ring(
        hass, [target, target], "demo", None
    ) == ["failed", "duplicate"]
    assert len(wa.sent) == 2
    await manager.unload()


async def test_visitor_consent(hass):
    manager = doorbell.DoorbellManager(hass, lambda *_: 0)
    item = profile()
    item.ring_message = {"text": "Demo {visitor}"}
    manager.dialog = SimpleNamespace(
        consent=True,
        refused=False,
        visit=SimpleNamespace(event_id="one"),
        entries=[{"sender": "guest", "text": "hello"}],
        t={"guest": "guest"},
    )
    assert manager._ring_text(item, 1, "one") == "Demo hello"
    assert manager._ring_text(item, 1, "two") == "Demo"
    manager.dialog.refused = True
    assert manager._ring_text(item, 1, "one") == "Demo"


async def test_picture_delivery_failures(hass, monkeypatch, caplog):
    from custom_components.chatassistant import messenger_action

    assert await messenger_action.async_send_ring(
        hass, ["signal:private"], "private", None
    ) == ["failed"]
    manager = doorbell.DoorbellManager(hass, lambda *_: 0)
    item = profile()
    item.notify_targets = ["mobile_app_missing"]
    live_camera(monkeypatch, AsyncMock(return_value=picture()))

    def fail(*args):
        raise OSError("private")

    monkeypatch.setattr(doorbell, "save_door_snapshot", fail)
    _, task = manager._ring(item, {}, test=False)
    await task
    await asyncio.gather(*manager.listeners)
    assert "Could not store door picture" in caplog.text
    payload = manager._last_rings[item.id]
    await manager._update_push(item, payload, task, None, "demo")
    await manager._update_push(item, {}, task, None, "demo")
    ready = hass.loop.create_future()
    ready.set_result([{"result": "sent", "target": "mobile_app_missing"}])
    await manager._update_push(item, payload, ready, None, "demo")
    assert "Ring picture update failed" in caplog.text
    phone(hass, "mobile_app_missing")
    hass.data["mobile_app"]["notify"].async_send_message = AsyncMock(
        side_effect=OSError
    )
    await manager._update_push(item, payload, ready, None, "demo")
    results = await manager._async_push(item, "demo", None)
    assert results[0]["result"] == "failed"
    assert "Doorbell push failed (OSError)" in caplog.text
    assert "private" not in caplog.text
    await manager.unload()


async def test_ambiguous_phone_cannot_receive_private_push(hass):
    manager = doorbell.DoorbellManager(hass, lambda *_: 0)
    item = profile()
    item.notify_targets = ["mobile_app_mock"]
    pushes = phone(hass)
    hass.data["mobile_app"]["config_entries"]["other"] = SimpleNamespace(
        data={"device_name": "Mock"}
    )
    results = await manager._async_push(item, "demo", "action")
    assert results[0]["result"] == "missing"
    assert not pushes


async def test_ring_link_guards(hass, monkeypatch):
    manager = doorbell.DoorbellManager(hass, lambda *_: 0)
    item = profile("front & side")
    item.ring_message["link"] = True
    item.unlock_lock = "lock.demo"

    async def message():
        return await manager._with_ring_link(item, "abc", "demo")

    hass.config.external_url = None
    assert await message() == "demo"
    hass.config.external_url = "https://["
    assert await message() == "demo"
    hass.config.external_url = "https://user:pass@example.test"
    assert await message() == "demo"
    hass.config.external_url = "https://example.test/ha/?secret=test#fragment"
    monkeypatch.setattr(doorbell, "async_card_path", AsyncMock(return_value="/panel"))
    assert await message() == (
        "demo\nhttps://example.test/ha/panel?ca_tab=cam%3Afront+%26+side&ca_ring=abc"
    )
    long = await manager._with_ring_link(item, "abc", "x" * 1000)
    assert len(long) == 1000 and long.endswith("&ca_ring=abc")
    hass.config.external_url = "https://example.test/" + "a" * 1000
    assert await message() == "demo"
    hass.config.external_url = "https://example.test"
    item.unlock_lock = ""
    assert await message() == "demo"
    item.unlock_script = "script.demo"
    item.ring_message.clear()
    assert await message() == "demo"


async def test_ring_contacts_stay_bound_and_share_the_action_limit(hass, monkeypatch):
    """Stale selections never resolve as names or as another account's chats."""
    from test_messenger_action import JPEG, _Mod, _ready, _send, _wa

    from custom_components.chatassistant import messenger_action as action

    wa = _wa()
    wa.chats.append({"id": "safe", "name": "removed"})
    ps = _Mod("playstation", "PlayStation", [{"id": "~1", "name": "Demo"}])
    entry, _ = await _ready(hass, wa, ps)
    selections = {
        chat.chat_id: chat.ring_option(key)["value"]
        for key, chat in action.chosen_contacts(entry.options)
    }
    photo = await action.async_validate_picture(hass, JPEG, "image/jpeg")
    monkeypatch.setattr(action, "RATE_LIMIT", 2)
    await _send(hass, messenger="whatsapp", contact="c2", message="first")
    wrong = "other:" + selections["c1"].partition(":")[2]
    removed = selections["c1"].removesuffix("c1") + "removed"
    results = await action.async_send_ring(
        hass, [wrong, removed, selections["~1"], selections["c1"]], "ring", photo
    )
    assert results == ["failed", "failed", "sent", "failed"]
    assert ps.sent == [("~1", "text", "ring")]
    assert wa.sent == [("c2", "text", "first")]


async def test_superseded_ring_and_test_ring(hass, monkeypatch, tmp_path):
    """Only the newer real ring may attach a picture or update its push."""
    from test_messenger_action import JPEG, _ready, _wa

    from custom_components.chatassistant import messenger_action as action

    wa = _wa()
    entry, _ = await _ready(hass, wa)
    key, chat = action.chosen_contacts(entry.options)[0]
    item = profile()
    item.ring_message = {
        "targets": [chat.ring_option(key)["value"]],
        "cooldown": 0,
        "text": "ring",
    }
    item.notify_targets = ["mobile_app_mock"]
    pushes = phone(hass)
    waiting = asyncio.Event()
    release = asyncio.Event()

    async def delayed(*args, **kwargs):
        waiting.set()
        await release.wait()
        return SimpleNamespace(content=JPEG, content_type="image/jpeg")

    fetch = AsyncMock(side_effect=delayed)
    live_camera(monkeypatch, fetch)
    monkeypatch.setattr(snapshots, "snapshot_dir", lambda hass: tmp_path)
    manager = doorbell.DoorbellManager(hass, lambda *_: 0)
    await manager.async_test_profile(item, push=False)
    assert not manager.listeners and not wa.sent and not fetch.called
    _, first = manager._ring(item, {}, test=False)
    await first
    await waiting.wait()
    _, second = manager._ring(item, {}, test=False)
    await second
    release.set()
    await asyncio.gather(*manager.listeners)
    assert sorted(wa.sent) == [("c1", "photo", "ring"), ("c1", "text", "ring")]
    assert len(pushes) == 3
    assert ["image" in push.data["data"] for push in pushes] == [False, False, True]
    assert len(list(tmp_path.glob("door_*"))) == 1
    await manager.unload()


@pytest.mark.parametrize(("all_home", "state"), [(True, "home"), (False, "unknown")])
async def test_group_members_block_delivery(hass, all_home, state):
    hass.states.async_set("person.first", "not_home")
    hass.states.async_set("person.second", state)
    group = {"entities": ["person.first", "person.second"], "all": all_home}
    assert await async_setup_component(hass, "group", {"group": {"demo": group}})
    await hass.async_block_till_done()
    assert hass.states.get("group.demo").state == "not_home"
    manager = doorbell.DoorbellManager(hass, lambda *_: 0)
    item = profile()
    item.ring_message = {"targets": ["chat"], "away": ["group.demo"], "cooldown": 0}
    assert not manager._ring_targets(item)
    hass.states.async_set("person.second", "not_home")
    await hass.async_block_till_done()
    assert manager._ring_targets(item) == ["chat"]
    hass.states.async_set("group.demo", "not_home", {"entity_id": ["group.demo"]})
    assert not manager._ring_targets(item)


async def test_return_during_capture(hass, monkeypatch, tmp_path):
    from custom_components.chatassistant import messenger_action

    send = AsyncMock()
    monkeypatch.setattr(messenger_action, "async_send_ring", send)
    monkeypatch.setattr(snapshots, "snapshot_dir", lambda hass: tmp_path)
    hass.states.async_set("person.demo", "not_home")

    async def returning(*args, **kwargs):
        hass.states.async_set("person.demo", "home")
        return picture()

    live_camera(monkeypatch, returning)
    manager = doorbell.DoorbellManager(hass, lambda *_: 0)
    item = profile()
    item.ring_message = {"targets": ["chat"], "away": ["person.demo"]}
    manager._ring(item, {}, test=False)
    await asyncio.gather(*manager.listeners)
    assert len(list(tmp_path.glob("door_*"))) == 1
    send.assert_not_awaited()


async def test_unload_drains_snapshot_write_before_clear(hass, monkeypatch, tmp_path):
    entered = asyncio.Event()
    release = threading.Event()
    monkeypatch.setattr(snapshots, "snapshot_dir", lambda hass: tmp_path)
    live_camera(monkeypatch, AsyncMock(return_value=picture()))

    def delayed(*args):
        hass.loop.call_soon_threadsafe(entered.set)
        assert release.wait(5)
        return snapshots.save_door_snapshot(*args)

    monkeypatch.setattr(doorbell, "save_door_snapshot", delayed)
    manager = doorbell.DoorbellManager(hass, lambda *_: 0)
    manager._ring(profile(), {}, test=False)
    await asyncio.wait_for(entered.wait(), 5)
    unloading = asyncio.create_task(manager.unload())
    try:
        await asyncio.sleep(0.02)
        assert not unloading.done()
    finally:
        release.set()
        await unloading
    assert await hass.async_add_executor_job(snapshots.clear_snapshots, hass) == 1
    await hass.async_block_till_done()
    assert not list(tmp_path.glob("door_*"))


async def test_cached_camera_cannot_win_or_supply_a_picture(hass, monkeypatch):
    now = dt_util.utcnow()
    repeated = asyncio.Event()
    frame = picture("red")

    async def read_cached(*args, **kwargs):
        if cached.await_count > 1:
            repeated.set()
        return frame

    cached = AsyncMock(side_effect=read_cached)
    monkeypatch.setattr(camera, "async_get_image", cached)
    monkeypatch.setattr(image, "async_get_image", AsyncMock(return_value=picture()))
    item = profile()
    task = asyncio.create_task(
        doorbell._ring_picture(hass, item, now.timestamp(), asyncio.Event())
    )
    await asyncio.wait_for(repeated.wait(), 5)
    assert not task.done()
    hass.states.async_set("image.demo", (now + timedelta(seconds=1)).isoformat())
    assert (await task).data == picture().content
    item.image_entity = ""
    monkeypatch.setattr(doorbell, "RING_TIMEOUT", 0.03)
    assert not await doorbell._ring_picture(
        hass, item, now.timestamp(), asyncio.Event()
    )


@pytest.mark.parametrize(
    ("start", "end", "hour", "allowed"),
    [
        ("8:00", "18:00", 3, False),
        ("8:00", "18:00", 8, True),
        ("8:00", "18:00", 18, False),
        ("18:00", "8:00", 3, True),
        ("8:00", "08:00:00", 3, True),
        ("invalid", "18:00", 12, False),
    ],
)
async def test_local_window(hass, monkeypatch, start, end, hour, allowed):
    local = dt_util.now().replace(hour=hour, minute=0, second=0, microsecond=0)
    monkeypatch.setattr(dt_util, "now", lambda: local)
    manager = doorbell.DoorbellManager(hass, lambda *_: 0)
    item = profile()
    item.ring_message = {"targets": ["chat"], "start": start, "end": end}
    assert bool(manager._ring_targets(item)) is allowed


async def test_cooldown_survives_reload(hass, monkeypatch):
    from custom_components.chatassistant import messenger_action

    send = AsyncMock(return_value=["sent"])
    monkeypatch.setattr(messenger_action, "async_send_ring", send)
    item = profile()
    item.trigger_entity = "binary_sensor.demo"
    item.ring_picture = False
    item.ring_message = {"targets": ["chat"]}
    for previous in ("off", "unavailable"):
        hass.states.async_set(item.trigger_entity, previous)
        manager = doorbell.DoorbellManager(hass, lambda *_: 0)
        manager.configure({"doorbell_profiles": [item.as_dict()]})
        hass.states.async_set(item.trigger_entity, "on")
        await hass.async_block_till_done()
        await asyncio.gather(*manager.listeners)
        await manager.unload()
        send.assert_awaited_once()


async def test_dashboard_error_preserves_message_and_result(hass, monkeypatch):
    from test_messenger_action import _ready, _wa

    wa = _wa()
    entry, _ = await _ready(hass, wa)
    account = entry.runtime_data.messenger_hub.action_account(wa)
    hass.config.external_url = "https://example.test"
    monkeypatch.setattr(doorbell, "async_card_path", AsyncMock(side_effect=OSError))
    manager = doorbell.DoorbellManager(hass, lambda *_: 0)
    item = profile()
    item.ring_picture = False
    item.unlock_script = "script.mock"
    item.ring_message = {
        "text": "ring",
        "link": True,
        "targets": [f"{account}:whatsapp:c1"],
    }
    events = []
    hass.bus.async_listen(
        doorbell.EVENT_DOORBELL, callback(lambda e: events.append(e.data))
    )
    manager._ring(item, {}, test=False)
    await asyncio.gather(*manager.listeners)
    await hass.async_block_till_done()
    assert wa.sent == [("c1", "text", "ring")]
    assert events[-1]["results"] == ["sent"]


@pytest.mark.parametrize("change", ["account", "revoke", "unload", "home"])
async def test_ring_rechecks_each_recipient(hass, change):
    from test_messenger_action import _ready, _wa

    from custom_components.chatassistant import messenger_action

    wa = _wa()
    entry, _ = await _ready(hass, wa)
    account = entry.runtime_data.messenger_hub.action_account(wa)
    targets = [f"{account}:whatsapp:{cid}" for cid in ("c1", "c2")]
    manager = doorbell.DoorbellManager(hass, lambda *_: 0)
    item = profile()
    item.ring_message = {"away": ["person.demo"]}
    hass.states.async_set("person.demo", "not_home")
    original = wa.async_send_text

    async def first(*args):
        result = await original(*args)
        if change == "account":
            wa.account_ids = ("another",)
        elif change == "revoke":
            hass.config_entries.async_update_entry(
                entry, options={"action_contacts": []}
            )
        elif change == "unload":
            assert await hass.config_entries.async_unload(entry.entry_id)
        else:
            hass.states.async_set("person.demo", "home")
        return result

    wa.async_send_text = first
    assert await messenger_action.async_send_ring(
        hass, targets, "ring", None, allowed=lambda: manager._ring_allowed(item)
    ) == ["sent", "failed"]
    assert wa.sent == [("c1", "text", "ring")]


async def test_eufy_whole_second_image_and_waking_camera(hass, monkeypatch):
    fetch = AsyncMock(return_value=picture("blue"))
    monkeypatch.setattr(image, "async_get_image", fetch)
    monkeypatch.setattr(camera, "async_get_image", AsyncMock(side_effect=OSError))
    now = (dt_util.utcnow() - timedelta(seconds=1)).replace(microsecond=500_000)
    started = now.timestamp()
    hass.states.async_set("image.demo", (now - timedelta(seconds=3)).isoformat())
    stop = asyncio.Event()
    task = asyncio.create_task(doorbell._ring_picture(hass, profile(), started, stop))
    await asyncio.sleep(0.02)
    # Previous visitor's timestamp (3s old) must be ignored even if state updates.
    hass.states.async_set(
        "image.demo", (now - timedelta(seconds=3)).isoformat(), {"bump": 1}
    )
    await asyncio.sleep(0.02)
    fetch.assert_not_called()
    # Whole-second truncated Eufy timestamp after wake is accepted.
    hass.states.async_set("image.demo", now.replace(microsecond=0).isoformat())
    assert (await task).data == picture("blue").content
    fetch.assert_awaited_once()

    # Sleeping camera (unavailable -> transient error -> baseline -> live frame).
    item = profile()
    item.image_entity = ""
    hass.states.async_set("camera.demo", "unavailable")
    calls = 0

    async def waking(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise OSError("waking")
        if calls == 2:
            return picture("red")
        return picture("green")

    monkeypatch.setattr(camera, "async_get_image", waking)
    cam_task = asyncio.create_task(doorbell._ring_picture(hass, item, started, stop))
    await asyncio.sleep(0.02)
    assert not cam_task.done()
    hass.states.async_set("camera.demo", "idle")
    assert (await cam_task).data == picture("green").content


async def test_late_eufy_snapshot_backfill_and_missing_reasons(
    hass, monkeypatch, tmp_path
):
    monkeypatch.setattr(doorbell, "RING_TIMEOUT", 0.02)
    monkeypatch.setattr(doorbell, "RING_LATE_TIMEOUT", 0.15)
    monkeypatch.setattr(snapshots, "snapshot_dir", lambda hass: tmp_path)
    monkeypatch.setattr(camera, "async_get_image", AsyncMock(side_effect=OSError))
    monkeypatch.setattr(
        image, "async_get_image", AsyncMock(return_value=picture("white"))
    )

    now = dt_util.utcnow()
    hass.states.async_set("image.demo", "unknown")
    manager = doorbell.DoorbellManager(hass, lambda *_: 0)
    item = profile()
    item.camera_entity = ""
    item.notify_targets = ["mobile_app_mock"]
    pushes = phone(hass)
    events = []
    hass.bus.async_listen(
        doorbell.EVENT_DOORBELL, callback(lambda e: events.append(dict(e.data)))
    )

    _, push = manager._ring(item, {"ring_changed_at": now.timestamp()}, test=False)
    await push
    assert len(pushes) == 1 and "image" not in pushes[0].data["data"]
    # Wait past RING_TIMEOUT (0.02s), then arrive inside RING_LATE_TIMEOUT (0.15s).
    await asyncio.sleep(0.04)
    assert not list(tmp_path.glob("door_*"))
    hass.states.async_set("image.demo", (now + timedelta(seconds=1)).isoformat())
    await asyncio.gather(*manager.listeners)
    assert len(list(tmp_path.glob("door_*"))) == 1
    assert len(pushes) == 2 and pushes[1].data["data"]["image"].endswith(".png")
    snap_events = [e for e in events if e.get("action") == "snapshot"]
    assert snap_events[-1]["status"] == "saved"

    # Timeout emits snapshot status="timeout".
    events.clear()
    hass.states.async_set("image.demo", "unknown")
    monkeypatch.setattr(doorbell, "RING_LATE_TIMEOUT", 0.02)
    manager._ring(item, {"ring_changed_at": now.timestamp()}, test=False)
    await asyncio.gather(*manager.listeners)
    assert [e for e in events if e.get("action") == "snapshot"][-1][
        "status"
    ] == "timeout"

    # Missing camera/image entity emits status="no_camera".
    events.clear()
    item.image_entity = ""
    manager._ring(item, {"ring_changed_at": now.timestamp()}, test=False)
    await asyncio.gather(*manager.listeners)
    assert [e for e in events if e.get("action") == "snapshot"][-1][
        "status"
    ] == "no_camera"


@pytest.mark.parametrize("provider", ["camera", "ha_image"])
async def test_blocked_capture_unload_and_reload(hass, monkeypatch, provider):
    entered = asyncio.Event()
    release = asyncio.Event()
    finished = asyncio.Event()
    calls = 0

    async def blocked(*args, **kwargs):
        nonlocal calls
        calls += 1
        entered.set()
        try:
            while not release.is_set():
                try:
                    await release.wait()
                except asyncio.CancelledError:
                    if provider == "ha_image":
                        raise
            if provider == "camera":
                raise asyncio.CancelledError
            return picture().content
        finally:
            finished.set()

    async def fetch(*args, timeout):
        entity = SimpleNamespace(async_image=blocked, content_type="image/png")
        return await _async_get_image(entity, timeout)

    monkeypatch.setattr(doorbell, "RING_TIMEOUT", 0.03)
    monkeypatch.setattr(camera, "async_get_image", blocked)
    monkeypatch.setattr(image, "async_get_image", fetch)
    manager = doorbell.DoorbellManager(hass, lambda *_: 0)
    item = profile()
    if provider == "ha_image":
        item.camera_entity = ""
    else:
        item.image_entity = ""
        hass.states.async_set("camera.demo", "idle")
    manager._ring(item, {}, test=False)
    hass.states.async_set(
        "image.demo", (dt_util.utcnow() + timedelta(seconds=1)).isoformat()
    )
    await asyncio.wait_for(entered.wait(), 2)
    await asyncio.sleep(0.06)
    unload = asyncio.create_task(manager.unload())
    try:
        done, _ = await asyncio.wait([unload], timeout=2.5)
        assert unload in done
        assert not manager.listeners and not manager._captures
        manager.configure({"doorbell_profiles": [item.as_dict()]})
    finally:
        release.set()
        await unload
        await asyncio.wait_for(finished.wait(), 1)
        await manager.unload()
    assert calls == 1


@pytest.mark.parametrize("attribute_only", [True, False])
async def test_reject_stale_event_image(hass, monkeypatch, attribute_only):
    item = profile()
    item.camera_entity = ""
    fetch = AsyncMock(return_value=picture())
    monkeypatch.setattr(image, "async_get_image", fetch)
    now = dt_util.utcnow()
    stamp = (now + timedelta(seconds=1)).isoformat()
    hass.states.async_set("image.demo", stamp if attribute_only else "unknown")
    start = (
        now
        if attribute_only
        else (now - timedelta(seconds=1)).replace(microsecond=800000)
    )
    task = asyncio.create_task(
        doorbell._ring_picture(hass, item, start.timestamp(), asyncio.Event(), 0.15)
    )
    await asyncio.sleep(0.01)
    if not attribute_only:
        stamp = start.replace(microsecond=100000).isoformat()
    hass.states.async_set("image.demo", stamp, {"changed": True})
    assert await task is None
    fetch.assert_not_called()


async def test_invalid_event_timestamp_allows_camera(hass, monkeypatch):
    hass.states.async_set("image.demo", "2026-02-31T12:00:00+00:00")
    live_camera(monkeypatch, AsyncMock(return_value=picture()))
    result = await doorbell._ring_picture(
        hass, profile(), dt_util.utcnow().timestamp(), asyncio.Event(), 1
    )
    assert result.data == picture().content


async def test_ring_records_disabled_capture(hass):
    item = profile()
    item.ring_picture = False
    events = []
    hass.bus.async_listen(
        doorbell.EVENT_DOORBELL, callback(lambda e: events.append(e.data))
    )
    manager = doorbell.DoorbellManager(hass, lambda *_: 0)
    manager._ring(item, {}, test=False)
    await hass.async_block_till_done()
    assert events[0]["ring_picture"] is False


async def test_late_picture_saved_during_slow_send(hass, monkeypatch, tmp_path):
    from custom_components.chatassistant import messenger_action

    sending = asyncio.Event()
    release = asyncio.Event()
    saved = asyncio.Event()

    async def send(hass, targets, text, media, **kwargs):
        assert media is None
        sending.set()
        await release.wait()
        return ["sent"]

    @callback
    def observe(event):
        if event.data.get("status") == "saved":
            saved.set()

    hass.bus.async_listen(doorbell.EVENT_DOORBELL, observe)
    monkeypatch.setattr(snapshots, "snapshot_dir", lambda _: tmp_path)
    monkeypatch.setattr(doorbell, "RING_TIMEOUT", 0.03)
    monkeypatch.setattr(doorbell, "RING_LATE_TIMEOUT", 1)
    monkeypatch.setattr(messenger_action, "async_send_ring", send)
    monkeypatch.setattr(image, "async_get_image", AsyncMock(return_value=picture()))
    manager = doorbell.DoorbellManager(hass, lambda *_: 0)
    item = profile()
    item.camera_entity = ""
    item.ring_message = {"targets": ["demo"]}
    manager._ring(item, {}, test=False)
    try:
        await asyncio.wait_for(sending.wait(), 1)
        hass.states.async_set(
            "image.demo", (dt_util.utcnow() + timedelta(seconds=1)).isoformat()
        )
        await asyncio.wait_for(saved.wait(), 2)
    finally:
        hass.states.async_set("image.demo", "unknown")
        item.image_entity = ""
        manager._ring(item, {}, test=False)
        release.set()
        await asyncio.gather(*manager.listeners)
    assert len(list(tmp_path.glob("door_*"))) == 1


async def test_invalid_camera_frame_allows_event_photo(hass, monkeypatch, tmp_path):
    from test_messenger_action import JPEG, _ready, _wa

    wa = _wa()
    entry, _ = await _ready(hass, wa)
    account = entry.runtime_data.messenger_hub.action_account(wa)
    monkeypatch.setattr(snapshots, "snapshot_dir", lambda _hass: tmp_path)
    monkeypatch.setattr(doorbell, "RING_TIMEOUT", 2)
    invalid = asyncio.Event()
    cam_calls = 0

    async def invalid_after_baseline(*_args, **_kwargs):
        nonlocal cam_calls
        cam_calls += 1
        if cam_calls == 1:
            return picture("red")
        if cam_calls >= 4:
            invalid.set()
        return SimpleNamespace(content=b"not-an-image", content_type="image/jpeg")

    monkeypatch.setattr(camera, "async_get_image", invalid_after_baseline)
    monkeypatch.setattr(
        image,
        "async_get_image",
        AsyncMock(
            return_value=SimpleNamespace(content=JPEG, content_type="image/jpeg")
        ),
    )
    now = dt_util.utcnow()
    hass.states.async_set("image.demo", "unknown")
    manager = doorbell.DoorbellManager(hass, lambda *_: 0)
    item = profile()
    item.ring_message = {"text": "ring", "targets": [f"{account}:whatsapp:c1"]}
    events = []
    hass.bus.async_listen(
        doorbell.EVENT_DOORBELL, callback(lambda e: events.append(dict(e.data)))
    )
    manager._ring(item, {"ring_changed_at": now.timestamp()}, test=False)
    await asyncio.wait_for(invalid.wait(), 1)
    hass.states.async_set("image.demo", (now + timedelta(seconds=1)).isoformat())
    await asyncio.gather(*manager.listeners)
    assert wa.sent == [("c1", "photo", "ring")]
    assert [e for e in events if e.get("action") == "snapshot"][-1]["status"] == "saved"


async def test_batch_ring_and_image(hass, monkeypatch, tmp_path):
    monkeypatch.setattr(snapshots, "snapshot_dir", lambda _: tmp_path)
    monkeypatch.setattr(image, "async_get_image", AsyncMock(return_value=picture()))
    monkeypatch.setattr(doorbell, "RING_TIMEOUT", 0.1)
    monkeypatch.setattr(doorbell, "RING_LATE_TIMEOUT", 0.1)
    item = profile()
    item.camera_entity = ""
    item.trigger_entity = "binary_sensor.demo"
    item.trigger_state = "on"
    item.enabled = True
    manager = doorbell.DoorbellManager(hass, lambda *_: 0)
    manager.profiles = [item]
    hass.states.async_set(item.trigger_entity, "off")
    remove = doorbell.async_track_state_change_event(
        hass, [item.trigger_entity], manager._on_state
    )

    @callback
    def together(event):
        hass.states.async_set(item.trigger_entity, "on")
        hass.states.async_set(item.image_entity, dt_util.utcnow().isoformat())

    hass.bus.async_listen_once("demo_batch", together)
    hass.bus.async_fire("demo_batch")
    await hass.async_block_till_done()
    await asyncio.gather(*manager.listeners)
    remove()
    await manager.unload()
    assert len(list(tmp_path.glob("door_*"))) == 1


async def test_slow_stills(hass, monkeypatch):
    item = profile()
    item.image_entity = ""
    hass.states.async_set(item.camera_entity, "idle")
    attempts = []

    async def slow(*args, timeout):
        attempts.append(timeout)
        if timeout < 6:
            raise TimeoutError
        return picture("red" if len(attempts) == 1 else "blue")

    monkeypatch.setattr(camera, "async_get_image", slow)
    result = await asyncio.wait_for(
        doorbell._ring_picture(hass, item, 0, asyncio.Event(), timeout=45), 2
    )
    assert result.data == picture("blue").content
    assert len(attempts) == 2


@pytest.mark.parametrize("event", [False, True])
async def test_repeated_reload_blocks_duplicate_reads(
    hass, monkeypatch, tmp_path, event
):
    monkeypatch.setattr(snapshots, "snapshot_dir", lambda _: tmp_path)
    item = profile()
    if event:
        item.camera_entity = ""
    else:
        item.image_entity = ""
    release = asyncio.Event()
    reads = set()

    async def blocked(*args, **kwargs):
        reads.add(asyncio.current_task())
        while not release.is_set():
            try:
                await release.wait()
            except asyncio.CancelledError:
                continue
        return picture()

    monkeypatch.setattr(image if event else camera, "async_get_image", blocked)
    try:
        for _ in range(3):
            manager = doorbell.DoorbellManager(hass, lambda *_: 0)
            manager._ring(item, {}, test=False)
            if event:
                hass.states.async_set(item.image_entity, dt_util.utcnow().isoformat())
            await asyncio.sleep(0.03)
            await asyncio.wait_for(manager.unload(), 1)
        assert len(reads) == 1
    finally:
        release.set()
        await asyncio.gather(*reads, return_exceptions=True)
    assert not list(tmp_path.iterdir())
    if event:
        monkeypatch.setattr(image, "async_get_image", AsyncMock(return_value=picture()))
    else:
        live_camera(monkeypatch, AsyncMock(return_value=picture()))
    assert await doorbell._ring_picture(
        hass, item, 0, asyncio.Event(), 1, initial_stamp=0
    )


async def test_absent_camera_recovers_late(hass, monkeypatch, tmp_path):
    item = profile()
    item.image_entity = ""
    hass.states.async_remove(item.camera_entity)
    monkeypatch.setattr(snapshots, "snapshot_dir", lambda _: tmp_path)
    monkeypatch.setattr(doorbell, "RING_TIMEOUT", 0.03)
    monkeypatch.setattr(doorbell, "RING_LATE_TIMEOUT", 0.5)
    fetch = AsyncMock(side_effect=OSError)
    monkeypatch.setattr(camera, "async_get_image", fetch)
    manager = doorbell.DoorbellManager(hass, lambda *_: 0)
    manager._ring(item, {}, test=False)
    await asyncio.sleep(0.06)
    fetch.side_effect = [picture("red"), picture("blue")]
    hass.states.async_set(item.camera_entity, "idle")
    await asyncio.gather(*manager.listeners)
    assert list(tmp_path.glob("door_*"))
    assert fetch.await_count == 2


async def test_missing_camera_module_allows_image(hass, monkeypatch):
    monkeypatch.setitem(sys.modules, "homeassistant.components.camera", None)
    monkeypatch.setattr(image, "async_get_image", AsyncMock(return_value=picture()))
    hass.states.async_set("image.demo", dt_util.utcnow().isoformat())
    assert await doorbell._ring_picture(
        hass, profile(), 0, asyncio.Event(), 1, initial_stamp=0
    )


async def test_snapshot_write_failure(hass, monkeypatch, tmp_path):
    target = tmp_path / "file"
    target.touch()
    monkeypatch.setattr(snapshots, "snapshot_dir", lambda _: target)
    live_camera(monkeypatch, AsyncMock(return_value=picture()))
    manager = doorbell.DoorbellManager(hass, lambda *_: 0)
    events = []
    hass.bus.async_listen(
        doorbell.EVENT_DOORBELL, callback(lambda event: events.append(event.data))
    )
    manager._ring(profile(), {}, test=False)
    await asyncio.gather(*manager.listeners)
    assert [e["status"] for e in events if e["action"] == "snapshot"] == ["save_failed"]


async def test_executor_read_survives_reload(hass, monkeypatch, tmp_path):
    release = threading.Event()
    entered = asyncio.Event()
    calls = []

    class BlockingImage(ImageEntity):
        def image(self):
            calls.append(threading.get_ident())
            hass.loop.call_soon_threadsafe(entered.set)
            assert release.wait(8)
            return picture().content

    provider = BlockingImage(hass)
    provider.hass = hass

    async def fetch(*args, timeout):
        return await _async_get_image(provider, timeout)

    monkeypatch.setattr(image, "async_get_image", fetch)
    monkeypatch.setattr(snapshots, "snapshot_dir", lambda _: tmp_path)
    item = profile()
    item.camera_entity = ""
    try:
        for _ in range(3):
            manager = doorbell.DoorbellManager(hass, lambda *_: 0)
            manager._ring(item, {}, test=False)
            hass.states.async_set(item.image_entity, dt_util.utcnow().isoformat())
            await asyncio.wait_for(entered.wait(), 1)
            await asyncio.sleep(0.03)
            await asyncio.wait_for(manager.unload(), 1)
        assert len(calls) == 1
        assert item.image_entity in hass.data[doorbell._RING_READS]
    finally:
        release.set()
        await asyncio.gather(*hass.data[doorbell._RING_READS].values())
    assert not hass.data[doorbell._RING_READS]
    assert not list(tmp_path.iterdir())


async def test_event_failure_backoff_resets_on_new_stamp(hass, monkeypatch):
    item = profile()
    item.camera_entity = ""
    now = dt_util.utcnow()
    hass.states.async_set(item.image_entity, now.isoformat())
    fetch = AsyncMock(side_effect=OSError)
    monkeypatch.setattr(image, "async_get_image", fetch)
    task = asyncio.create_task(
        doorbell._ring_picture(hass, item, 0, asyncio.Event(), 4, initial_stamp=0)
    )
    await asyncio.sleep(1.6)
    count = fetch.await_count
    fetch.side_effect = None
    fetch.return_value = picture()
    hass.states.async_set(item.image_entity, (now + timedelta(seconds=1)).isoformat())
    assert await asyncio.wait_for(task, 0.8)
    assert count == 2


async def test_partial_snapshot_history(hass, monkeypatch, tmp_path):
    from pathlib import Path

    from pytest_homeassistant_custom_component.components.recorder.common import (
        async_wait_recording_done,
    )

    from custom_components.chatassistant.ws.calls import _camera_history
    from homeassistant.helpers.recorder import async_initialize_recorder

    async_initialize_recorder(hass)
    assert await async_setup_component(
        hass,
        "recorder",
        {
            "recorder": {
                "db_url": f"sqlite:///{tmp_path / 'history.db'}",
                "commit_interval": 0,
            }
        },
    )
    directory = tmp_path / "pictures"
    monkeypatch.setattr(snapshots, "snapshot_dir", lambda _: directory)
    live_camera(monkeypatch, AsyncMock(return_value=picture()))
    write = Path.write_bytes

    def partial(path, data):
        if path.parent == directory:
            write(path, data[:8])
            raise OSError("disk full")
        return write(path, data)

    manager = doorbell.DoorbellManager(hass, lambda *_: 0)
    item = profile()
    with monkeypatch.context() as patch:
        patch.setattr(Path, "write_bytes", partial)
        manager._ring(item, {}, test=False)
        await asyncio.gather(*manager.listeners)
    await async_wait_recording_done(hass)
    rows = await hass.async_add_executor_job(_camera_history, hass, item.id, True)
    assert rows[0].get("snapshot_reason") == "save_failed"
    assert not list(directory.iterdir())
    # Older versions could leave a truncated file under the final name.
    (directory / f"door_{rows[0]['ring_id']}.png").write_bytes(b"partial")
    rows = await hass.async_add_executor_job(_camera_history, hass, item.id, True)
    assert rows[0]["snapshot_reason"] == "save_failed"
    assert "snapshot" not in rows[0]
