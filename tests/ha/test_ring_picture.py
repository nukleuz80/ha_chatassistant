from __future__ import annotations

import asyncio
from datetime import timedelta
from io import BytesIO
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock

from PIL import Image
import pytest

from custom_components.chatassistant import doorbell, snapshots
from homeassistant.util import dt as dt_util

camera = SimpleNamespace(async_get_image=None)
image = SimpleNamespace(async_get_image=None)


@pytest.fixture(autouse=True)
def providers(monkeypatch):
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


def picture():
    data = BytesIO()
    Image.new("RGB", (2, 2)).save(data, "PNG")
    return SimpleNamespace(content=data.getvalue(), content_type="image/png")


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

    monkeypatch.setattr(camera, "async_get_image", delayed)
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

    monkeypatch.setattr(camera, "async_get_image", delayed)
    monkeypatch.setattr(snapshots, "snapshot_dir", lambda hass: tmp_path)
    manager = doorbell.DoorbellManager(hass, lambda *_: 0)
    item = profile()
    item.notify_targets = ["mobile_app_mock"]
    item.notify_unlock = True
    item.unlock_script = "script.mock"
    pushes = []
    outcomes = []
    rings = []
    hass.config.external_url = "https://example.test/"

    async def record(event):
        if event.data["action"] == "ring":
            rings.append(event.data["ring_id"])
        if event.data["action"] == "messenger":
            outcomes.append(event.data["results"])

    hass.bus.async_listen(doorbell.EVENT_DOORBELL, record)
    hass.services.async_register("notify", "mobile_app_mock", pushes.append)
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
    monkeypatch.setattr(camera, "async_get_image", AsyncMock(return_value=picture()))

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
    hass.services.async_register("notify", "mobile_app_missing", fail)
    results = await manager._async_push(item, "demo", None)
    assert results[0]["result"] == "failed"
    assert "Doorbell push failed (OSError)" in caplog.text
    assert "private" not in caplog.text
    await manager.unload()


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
    pushes = []
    hass.services.async_register("notify", "mobile_app_mock", pushes.append)
    waiting = asyncio.Event()
    release = asyncio.Event()

    async def delayed(*args, **kwargs):
        waiting.set()
        await release.wait()
        return SimpleNamespace(content=JPEG, content_type="image/jpeg")

    fetch = AsyncMock(side_effect=delayed)
    monkeypatch.setattr(camera, "async_get_image", fetch)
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
