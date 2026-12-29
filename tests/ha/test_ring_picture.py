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
    assert await hass.async_add_executor_job(snapshots.delete_snapshot, hass, filename)
    assert (await view.get({"hass_user": user}, filename)).status == 404
