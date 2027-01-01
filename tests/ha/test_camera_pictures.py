"""Tests for manual camera/doorbell picture capture, storage index, and sending."""
from __future__ import annotations

from io import BytesIO
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from PIL import Image
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.chatassistant import doorbell, snapshots, views
from custom_components.chatassistant.const import DOMAIN, SNAPSHOT_MAX_BYTES
from custom_components.chatassistant.snapshot_index import SnapshotIndex
from homeassistant.core import HomeAssistant


def _jpeg_bytes(color: tuple[int, int, int] = (40, 80, 120)) -> bytes:
    buf = BytesIO()
    Image.new("RGB", (8, 8), color).save(buf, format="JPEG")
    return buf.getvalue()


def _png_bytes(color: tuple[int, int, int] = (20, 110, 60)) -> bytes:
    buf = BytesIO()
    Image.new("RGB", (8, 8), color).save(buf, format="PNG")
    return buf.getvalue()


def _storage_hass(tmp_path) -> Mock:
    hass = Mock()
    hass.config.path = tmp_path.joinpath
    return hass


def test_cam_snapshot_storage_atomic_limits_and_kept(tmp_path, monkeypatch) -> None:
    hass = _storage_hass(tmp_path)
    jpg = _jpeg_bytes()
    png = _png_bytes()

    with pytest.raises(ValueError):
        snapshots.save_cam_snapshot(hass, "bad_id", jpg)
    with pytest.raises(ValueError):
        snapshots.save_cam_snapshot(hass, "a" * 32, b"not an image")
    with pytest.raises(ValueError):
        snapshots.save_cam_snapshot(hass, "a" * 32, b"\xff\xd8\xff" + b"0" * SNAPSHOT_MAX_BYTES)

    name1, url1, rem1 = snapshots.save_cam_snapshot(hass, "0" * 32, jpg)
    assert name1 == f"cam_{'0' * 32}.jpg"
    assert url1.endswith(name1)
    assert rem1 == []
    assert snapshots.read_snapshot_bytes(hass, name1) == jpg

    name2, _, _ = snapshots.save_cam_snapshot(hass, "1" * 32, png)
    assert name2 == f"cam_{'1' * 32}.png"

    monkeypatch.setattr(snapshots, "CAM_MAX_FILES", 1)
    # Kept file is protected from pruning; unkept older file is removed and returned
    name3, _, rem3 = snapshots.save_cam_snapshot(
        hass, "2" * 32, jpg, keep_names={name1}
    )
    assert name2 in rem3
    assert snapshots.snapshot_path(hass, name1).is_file()
    assert snapshots.snapshot_path(hass, name3).is_file()
    assert not snapshots.snapshot_path(hass, name2).is_file()

    # Kept doorbell picture survives >50 subsequent rings
    monkeypatch.setattr(snapshots, "DOOR_MAX_FILES", 1)
    d1_url, _ = snapshots.save_door_snapshot_with_pruned(hass, "a" * 32, jpg)
    d1_name = d1_url.rsplit("/", 1)[-1]
    d2_url, _ = snapshots.save_door_snapshot_with_pruned(hass, "b" * 32, jpg, keep_names={d1_name})
    d3_url, d3_rem = snapshots.save_door_snapshot_with_pruned(hass, "c" * 32, jpg, keep_names={d1_name})
    assert snapshots.snapshot_path(hass, d1_name).is_file()
    assert d2_url.rsplit("/", 1)[-1] in d3_rem
    assert d3_url.rsplit("/", 1)[-1] not in d3_rem

    # Retention pruning returns removed names and still protects kept files
    removed = snapshots.prune_snapshots_removed(
        hass, retention_days=1, now=10**12, keep_names={name1}
    )
    assert name3 in removed
    assert name1 not in removed
    assert snapshots.snapshot_path(hass, name1).is_file()
    assert snapshots.clear_snapshots(hass) >= 1


async def test_snapshot_index_store_and_broken_timestamp(hass: HomeAssistant, tmp_path) -> None:
    index = SnapshotIndex(hass)
    await index.async_add("cam_1.jpg", "cam_a", "manual", 100.0)
    await index.async_add("door_2.jpg", "door_b", "ring", 200.0)
    assert await index.async_kept() == set()
    assert await index.async_set_kept("cam_1.jpg", True) is True
    assert await index.async_set_kept("missing.jpg", True) is False
    assert await index.async_kept() == {"cam_1.jpg"}
    listed = await index.async_list()
    assert [item["filename"] for item in listed] == ["door_2.jpg", "cam_1.jpg"]

    # Broken timestamp in store does not break loading
    await index._store.async_save(
        {
            "entries": {
                "cam_1.jpg": {"filename": "cam_1.jpg", "profile_id": "cam_a", "kind": "manual", "timestamp": "bad", "kept": True},
            }
        }
    )
    reloaded = SnapshotIndex(hass)
    items = await reloaded.async_list()
    assert len(items) == 1 and items[0]["timestamp"] == 0.0 and items[0]["kept"] is True

    # Index survives missing files on disk and removes entries explicitly
    assert await index.async_remove_many(["door_2.jpg"]) == 1
    assert [item["filename"] for item in await index.async_list()] == ["cam_1.jpg"]


async def test_snapshot_view_protects_cam_pictures(hass: HomeAssistant, tmp_path) -> None:
    view = views.ChatAssistantSnapshotView(hass)
    with patch.object(hass.config, "path", side_effect=tmp_path.joinpath):
        fname, _, _ = snapshots.save_cam_snapshot(hass, "b" * 32, _jpeg_bytes())

    req_user = {"hass_user": SimpleNamespace(id="u1", is_admin=False)}
    req_admin = {"hass_user": SimpleNamespace(id="a1", is_admin=True)}
    with patch("custom_components.chatassistant.views._may_use", return_value=True), patch.object(
        hass.config, "path", side_effect=tmp_path.joinpath
    ):
        resp_forbidden = await view.get(req_user, fname)
        assert resp_forbidden.status == 403
        resp_ok = await view.get(req_admin, fname)
        assert resp_ok.status == 200
        assert resp_ok.headers["Cache-Control"] == "no-store"


async def test_camera_picture_ws_permissions_capture_send_and_logs(
    hass: HomeAssistant,
    hass_ws_client,
    hass_read_only_access_token: str,
    tmp_path,
    caplog,
    monkeypatch,
) -> None:
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    manager = entry.runtime_data.session_manager
    cam_profile = doorbell.DoorbellProfile.from_dict(
        {
            "id": "front_cam",
            "name": "FrontSecretCam",
            "kind": "camera",
            "live": {"camera_entity": "camera.secret_front"},
            "enabled": True,
        }
    )
    bell_profile = doorbell.DoorbellProfile.from_dict(
        {
            "id": "bell_1",
            "name": "Doorbell",
            "kind": "doorbell",
            "live": {"camera_entity": "camera.broken_bell"},
            "poster": {"image_entity": "image.bell_event"},
            "enabled": True,
        }
    )
    manager.doorbells.profiles = [cam_profile, bell_profile]

    admin_client = await hass_ws_client(hass)
    user_client = await hass_ws_client(hass, hass_read_only_access_token)

    await admin_client.send_json({"id": 1, "type": "chatassistant/register", "station_id": "st1", "name": "AdminTab"})
    assert (await admin_client.receive_json())["success"]
    await user_client.send_json({"id": 2, "type": "chatassistant/register", "station_id": "st2", "name": "UserTab"})
    assert (await user_client.receive_json())["success"]

    # Non-admin rejected
    await user_client.send_json(
        {"id": 3, "type": "chatassistant/camera_picture", "station_id": "st2", "profile_id": "front_cam"}
    )
    assert (await user_client.receive_json())["error"]["code"] == "unauthorized"

    # Unknown camera & wrong station
    await admin_client.send_json(
        {"id": 4, "type": "chatassistant/camera_picture", "station_id": "st1", "profile_id": "nope"}
    )
    assert (await admin_client.receive_json())["error"]["code"] == "not_found"

    # Mock camera & image providers
    jpg = _jpeg_bytes()
    cam_mod = SimpleNamespace(
        async_get_image=AsyncMock(return_value=SimpleNamespace(content=jpg, content_type="image/jpeg"))
    )
    img_mod = SimpleNamespace(
        async_get_image=AsyncMock(return_value=SimpleNamespace(content=_png_bytes(), content_type="image/png"))
    )
    monkeypatch.setitem(sys.modules, "homeassistant.components.camera", cam_mod)
    monkeypatch.setitem(sys.modules, "homeassistant.components.image", img_mod)

    with patch.object(snapshots, "snapshot_dir", return_value=tmp_path):
        # Success + 2s cooldown
        await admin_client.send_json(
            {"id": 5, "type": "chatassistant/camera_picture", "station_id": "st1", "profile_id": "front_cam"}
        )
        res = await admin_client.receive_json()
        assert res["success"], res
        filename = res["result"]["filename"]
        assert filename.startswith("cam_")

        # Identical cached image rejected as stale_picture
        manager._camera_picture_locks.clear()
        await admin_client.send_json(
            {"id": 6, "type": "chatassistant/camera_picture", "station_id": "st1", "profile_id": "front_cam"}
        )
        assert (await admin_client.receive_json())["error"]["code"] == "stale_picture"

        await admin_client.send_json(
            {"id": 7, "type": "chatassistant/camera_picture", "station_id": "st1", "profile_id": "front_cam"}
        )
        assert (await admin_client.receive_json())["error"]["code"] == "too_soon"

        # Doorbell fallback to image_entity when camera_entity fails
        cam_mod.async_get_image = AsyncMock(side_effect=OSError("offline"))
        await admin_client.send_json(
            {"id": 8, "type": "chatassistant/camera_picture", "station_id": "st1", "profile_id": "bell_1"}
        )
        res_bell = await admin_client.receive_json()
        assert res_bell["success"]
        assert res_bell["result"]["filename"].endswith(".png")

        # Invalid image content / oversized rejected
        cam_mod.async_get_image = AsyncMock(
            return_value=SimpleNamespace(content=b"invalid", content_type="text/plain")
        )
        manager._camera_picture_locks.clear()
        await admin_client.send_json(
            {"id": 9, "type": "chatassistant/camera_picture", "station_id": "st1", "profile_id": "front_cam"}
        )
        assert (await admin_client.receive_json())["error"]["code"] == "picture_failed"

        # Targets + Send
        hass.services.async_register("notify", "mobile_app_phone1", AsyncMock())
        await admin_client.send_json(
            {"id": 10, "type": "chatassistant/camera_picture_targets", "station_id": "st1"}
        )
        tgt_res = await admin_client.receive_json()
        assert tgt_res["success"]
        assert tgt_res["result"]["phones"][0]["id"] == "notify.mobile_app_phone1"

        await admin_client.send_json(
            {
                "id": 11,
                "type": "chatassistant/camera_picture_send",
                "station_id": "st1",
                "profile_id": "front_cam",
                "filename": filename,
                "targets": ["notify.mobile_app_phone1", "notify.mobile_app_missing", "unknown:target"],
            }
        )
        send_res = await admin_client.receive_json()
        assert send_res["success"]
        assert send_res["result"]["results"] == [
            {"target": "notify.mobile_app_phone1", "status": "sent"},
            {"target": "notify.mobile_app_missing", "status": "failed"},
            {"target": "unknown:target", "status": "unsupported"},
        ]

        # Sending under wrong profile_id rejected
        await admin_client.send_json(
            {
                "id": 12,
                "type": "chatassistant/camera_picture_send",
                "station_id": "st1",
                "profile_id": "bell_1",
                "filename": filename,
                "targets": ["notify.mobile_app_phone1"],
            }
        )
        assert (await admin_client.receive_json())["error"]["code"] == "not_found"

    integration_logs = "\n".join(
        record.getMessage()
        for record in caplog.records
        if record.name.startswith("custom_components.chatassistant")
    )
    assert "FrontSecretCam" not in integration_logs
    assert "camera.secret_front" not in integration_logs
    assert filename not in integration_logs


async def test_ring_capture_ignores_index_failure(
    hass: HomeAssistant, tmp_path, monkeypatch
) -> None:
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    manager = entry.runtime_data.session_manager
    prof = doorbell.DoorbellProfile.from_dict(
        {"id": "bell_idx", "name": "Bell", "ring_picture": True, "enabled": True}
    )
    pic = SimpleNamespace(data=_jpeg_bytes())
    monkeypatch.setattr(doorbell, "_ring_picture", AsyncMock(return_value=pic))
    monkeypatch.setattr(manager.snapshot_index, "async_add", AsyncMock(side_effect=RuntimeError("disk")))
    sent_calls = []
    monkeypatch.setattr(
        "custom_components.chatassistant.messenger_action.async_send_ring",
        AsyncMock(side_effect=lambda *a, **kw: sent_calls.append(a) or ["sent"]),
    )

    with patch.object(snapshots, "snapshot_dir", return_value=tmp_path):
        await manager.doorbells._capture(
            prof, "a" * 32, 100.0, AsyncMock(is_set=lambda: False), ["acct:tg:1"], {}, None, None
        )
    assert len(sent_calls) == 1
