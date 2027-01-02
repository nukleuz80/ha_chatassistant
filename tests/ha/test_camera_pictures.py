"""Tests for manual camera/doorbell picture capture, storage index, and sending."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from io import BytesIO
import sys
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, Mock, patch

from PIL import Image
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.chatassistant import doorbell, snapshots, views
from custom_components.chatassistant.const import DOMAIN, SNAPSHOT_MAX_BYTES
from custom_components.chatassistant.snapshot_index import SnapshotIndex
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util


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
        snapshots.save_cam_snapshot(
            hass, "a" * 32, b"\xff\xd8\xff" + b"0" * SNAPSHOT_MAX_BYTES
        )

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
    d2_url, _ = snapshots.save_door_snapshot_with_pruned(
        hass, "b" * 32, jpg, keep_names={d1_name}
    )
    d3_url, d3_rem = snapshots.save_door_snapshot_with_pruned(
        hass, "c" * 32, jpg, keep_names={d1_name}
    )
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


async def test_snapshot_index_store_and_broken_timestamp(
    hass: HomeAssistant, tmp_path
) -> None:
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
                "cam_1.jpg": {
                    "filename": "cam_1.jpg",
                    "profile_id": "cam_a",
                    "kind": "manual",
                    "timestamp": "bad",
                    "kept": True,
                },
            }
        }
    )
    reloaded = SnapshotIndex(hass)
    items = await reloaded.async_list()
    assert len(items) == 1 and items[0]["timestamp"] == 0.0 and items[0]["kept"] is True

    # Index survives missing files on disk and removes entries explicitly
    assert await index.async_remove_many(["door_2.jpg"]) == 1
    assert [item["filename"] for item in await index.async_list()] == ["cam_1.jpg"]


async def test_snapshot_view_protects_cam_pictures(
    hass: HomeAssistant, tmp_path
) -> None:
    view = views.ChatAssistantSnapshotView(hass)
    with patch.object(hass.config, "path", side_effect=tmp_path.joinpath):
        fname, _, _ = snapshots.save_cam_snapshot(hass, "b" * 32, _jpeg_bytes())

    req_user = {"hass_user": SimpleNamespace(id="u1", is_admin=False)}
    req_admin = {"hass_user": SimpleNamespace(id="a1", is_admin=True)}
    with (
        patch("custom_components.chatassistant.views._may_use", return_value=True),
        patch.object(hass.config, "path", side_effect=tmp_path.joinpath),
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

    await admin_client.send_json(
        {
            "id": 1,
            "type": "chatassistant/register",
            "station_id": "st1",
            "name": "AdminTab",
        }
    )
    assert (await admin_client.receive_json())["success"]
    await user_client.send_json(
        {
            "id": 2,
            "type": "chatassistant/register",
            "station_id": "st2",
            "name": "UserTab",
        }
    )
    assert (await user_client.receive_json())["success"]

    # Non-admin rejected
    await user_client.send_json(
        {
            "id": 3,
            "type": "chatassistant/camera_picture",
            "station_id": "st2",
            "profile_id": "front_cam",
        }
    )
    assert (await user_client.receive_json())["error"]["code"] == "unauthorized"

    # Unknown camera & wrong station
    await admin_client.send_json(
        {
            "id": 4,
            "type": "chatassistant/camera_picture",
            "station_id": "st1",
            "profile_id": "nope",
        }
    )
    assert (await admin_client.receive_json())["error"]["code"] == "not_found"

    # Mock camera & image providers (patch frame interval/timeout for fast deterministic tests)
    from custom_components.chatassistant.ws import calls as ws_calls

    monkeypatch.setattr(ws_calls, "_CAMERA_PICTURE_FRAME_INTERVAL", 0.01)
    monkeypatch.setattr(ws_calls, "_CAMERA_PICTURE_TIMEOUT", 0.08)
    monkeypatch.setattr(ws_calls, "_CAMERA_PICTURE_SECOND_RESERVE", 0.03)
    jpg_base = _jpeg_bytes((40, 80, 120))
    jpg = _jpeg_bytes((60, 100, 140))
    cam_mod = SimpleNamespace(
        async_get_image=AsyncMock(
            side_effect=[
                SimpleNamespace(content=jpg_base, content_type="image/jpeg"),
                SimpleNamespace(content=jpg, content_type="image/jpeg"),
            ]
        )
    )
    img_mod = SimpleNamespace(
        async_get_image=AsyncMock(
            return_value=SimpleNamespace(content=_png_bytes(), content_type="image/png")
        )
    )
    monkeypatch.setitem(sys.modules, "homeassistant.components.camera", cam_mod)
    monkeypatch.setitem(sys.modules, "homeassistant.components.image", img_mod)

    with patch.object(snapshots, "snapshot_dir", return_value=tmp_path):
        # First capture with identical cached frames (last_hash is None) is rejected as stale
        cam_never = doorbell.DoorbellProfile.from_dict(
            {
                "id": "cached_cam",
                "name": "Cached",
                "kind": "camera",
                "live": {"camera_entity": "camera.cached_only"},
                "enabled": True,
            }
        )
        manager.doorbells.profiles.append(cam_never)
        cam_mod_static = AsyncMock(
            return_value=SimpleNamespace(content=jpg_base, content_type="image/jpeg")
        )
        orig_get = cam_mod.async_get_image
        cam_mod.async_get_image = cam_mod_static
        await admin_client.send_json(
            {
                "id": 5,
                "type": "chatassistant/camera_picture",
                "station_id": "st1",
                "profile_id": "cached_cam",
            }
        )
        assert (await admin_client.receive_json())["error"]["code"] == "stale_picture"
        assert list(tmp_path.glob("cam_*")) == []
        cam_mod.async_get_image = orig_get
        manager.doorbells.profiles.pop()

        # Success + 2s cooldown when camera delivers a new live frame
        await admin_client.send_json(
            {
                "id": 6,
                "type": "chatassistant/camera_picture",
                "station_id": "st1",
                "profile_id": "front_cam",
            }
        )
        res = await admin_client.receive_json()
        assert res["success"], res
        filename = res["result"]["filename"]
        assert filename.startswith("cam_")

        # Identical cached image rejected as stale_picture
        manager._camera_picture_locks.clear()
        cam_mod.async_get_image = AsyncMock(
            return_value=SimpleNamespace(content=jpg, content_type="image/jpeg")
        )
        await admin_client.send_json(
            {
                "id": 7,
                "type": "chatassistant/camera_picture",
                "station_id": "st1",
                "profile_id": "front_cam",
            }
        )
        assert (await admin_client.receive_json())["error"]["code"] == "stale_picture"

        await admin_client.send_json(
            {
                "id": 8,
                "type": "chatassistant/camera_picture",
                "station_id": "st1",
                "profile_id": "front_cam",
            }
        )
        assert (await admin_client.receive_json())["error"]["code"] == "too_soon"

        # Doorbell fallback to image_entity rejects missing/unavailable/old image states, succeeds when fresh
        cam_mod.async_get_image = AsyncMock(side_effect=OSError("offline"))
        hass.states.async_set("image.bell_event", "unavailable")
        await admin_client.send_json(
            {
                "id": 9,
                "type": "chatassistant/camera_picture",
                "station_id": "st1",
                "profile_id": "bell_1",
            }
        )
        assert (await admin_client.receive_json())["error"]["code"] == "stale_picture"

        manager._camera_picture_locks.clear()
        hass.states.async_set(
            "image.bell_event",
            (dt_util.utcnow() - timedelta(seconds=60)).isoformat(),
        )
        await admin_client.send_json(
            {
                "id": 10,
                "type": "chatassistant/camera_picture",
                "station_id": "st1",
                "profile_id": "bell_1",
            }
        )
        assert (await admin_client.receive_json())["error"]["code"] == "stale_picture"

        manager._camera_picture_locks.clear()
        hass.states.async_set("image.bell_event", dt_util.utcnow().isoformat())
        await admin_client.send_json(
            {
                "id": 11,
                "type": "chatassistant/camera_picture",
                "station_id": "st1",
                "profile_id": "bell_1",
            }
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
            {
                "id": 12,
                "type": "chatassistant/camera_picture",
                "station_id": "st1",
                "profile_id": "front_cam",
            }
        )
        assert (await admin_client.receive_json())["error"]["code"] == "picture_failed"

        # Unavailable camera_entity state is rejected as stale even if async_get_image would return frames
        manager._camera_picture_locks.clear()
        hass.states.async_set("camera.secret_front", "unavailable")
        cam_mod.async_get_image = AsyncMock(
            side_effect=[
                SimpleNamespace(content=jpg_base, content_type="image/jpeg"),
                SimpleNamespace(
                    content=_jpeg_bytes((10, 20, 30)), content_type="image/jpeg"
                ),
            ]
        )
        await admin_client.send_json(
            {
                "id": 13,
                "type": "chatassistant/camera_picture",
                "station_id": "st1",
                "profile_id": "front_cam",
            }
        )
        assert (await admin_client.receive_json())["error"]["code"] == "stale_picture"
        hass.states.async_set("camera.secret_front", "idle")

        # Targets + Send using real mobile_app registration (notify. prefix stripped properly)
        hass.services.async_register("notify", "mobile_app_phone1", AsyncMock())
        notifier = SimpleNamespace(
            async_send_message=AsyncMock(),
            registered_targets={"mobile_app_phone1": "wh1"},
        )
        hass.data["mobile_app"] = {
            "config_entries": {"wh1": MockConfigEntry(data={"device_name": "Phone1"})},
            "notify": notifier,
        }
        bus_events: list[dict[str, Any]] = []
        hass.bus.async_listen("call_service", lambda e: bus_events.append(dict(e.data)))
        await admin_client.send_json(
            {
                "id": 14,
                "type": "chatassistant/camera_picture_targets",
                "station_id": "st1",
            }
        )
        tgt_res = await admin_client.receive_json()
        assert tgt_res["success"]
        assert tgt_res["result"]["phones"][0]["id"] == "notify.mobile_app_phone1"

        await admin_client.send_json(
            {
                "id": 15,
                "type": "chatassistant/camera_picture_send",
                "station_id": "st1",
                "profile_id": "front_cam",
                "filename": filename,
                "targets": [
                    "notify.mobile_app_phone1",
                    "notify.mobile_app_missing",
                    "unknown:target",
                ],
            }
        )
        send_res = await admin_client.receive_json()
        assert send_res["success"]
        assert send_res["result"]["results"] == [
            {"target": "notify.mobile_app_phone1", "status": "submitted"},
            {"target": "notify.mobile_app_missing", "status": "failed"},
            {"target": "unknown:target", "status": "unsupported"},
        ]
        notifier.async_send_message.assert_awaited_once()
        assert notifier.async_send_message.call_args.kwargs["target"] == ["wh1"]
        assert not any(
            filename in str(ev) or "FrontSecretCam" in str(ev) for ev in bus_events
        )

        # Sending under wrong profile_id rejected
        await admin_client.send_json(
            {
                "id": 16,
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
    monkeypatch.setattr(
        manager.snapshot_index, "async_add", AsyncMock(side_effect=RuntimeError("disk"))
    )
    sent_calls = []
    monkeypatch.setattr(
        "custom_components.chatassistant.messenger_action.async_send_ring",
        AsyncMock(side_effect=lambda *a, **kw: sent_calls.append(a) or ["sent"]),
    )

    with patch.object(snapshots, "snapshot_dir", return_value=tmp_path):
        await manager.doorbells._capture(
            prof,
            "a" * 32,
            100.0,
            AsyncMock(is_set=lambda: False),
            ["acct:tg:1"],
            {},
            None,
            None,
        )
    assert len(sent_calls) == 1


async def test_camera_picture_toggles_ws_options_and_refusal(
    hass: HomeAssistant,
    hass_ws_client,
    hass_read_only_access_token: str,
    monkeypatch,
) -> None:
    from custom_components.chatassistant.const import (
        CONF_CAMERAS,
        CONF_DOORBELL_PROFILES,
    )

    legacy_profile = {
        "id": "bell_toggle",
        "name": "FrontDoor",
        "kind": "doorbell",
        "trigger": {"kind": "card", "card_button": True},
        "live": {"camera_entity": "camera.front_door"},
        "enabled": True,
    }
    cam_entry = {
        "id": "cam_toggle",
        "name": "GardenCam",
        "camera_entity": "camera.garden",
    }
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={
            CONF_DOORBELL_PROFILES: [legacy_profile],
            CONF_CAMERAS: [cam_entry],
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    hass.states.async_set("camera.front_door", "idle")
    hass.states.async_set("camera.garden", "idle")
    manager = entry.runtime_data.session_manager
    prof = next(p for p in manager.doorbells.profiles if p.id == "bell_toggle")
    assert prof.take_pictures is True
    assert prof.ring_picture is False
    assert doorbell._payload(prof, 1.0, "k1", "")["take_pictures"] is True

    admin_client = await hass_ws_client(hass)
    user_client = await hass_ws_client(hass, hass_read_only_access_token)
    await admin_client.send_json({"id": 1, "type": "chatassistant/register", "station_id": "st1", "name": "Admin"})
    assert (await admin_client.receive_json())["success"]
    await user_client.send_json({"id": 2, "type": "chatassistant/register", "station_id": "st2", "name": "User"})
    assert (await user_client.receive_json())["success"]

    # Non-admin cannot toggle picture settings
    await user_client.send_json(
        {
            "id": 3,
            "type": "chatassistant/camera_picture_settings",
            "station_id": "st2",
            "profile_id": "bell_toggle",
            "take_pictures": False,
        }
    )
    assert (await user_client.receive_json())["error"]["code"] == "unauthorized"

    # Standalone camera rejects ring_picture
    await admin_client.send_json(
        {
            "id": 4,
            "type": "chatassistant/camera_picture_settings",
            "station_id": "st1",
            "profile_id": "cam_toggle",
            "ring_picture": True,
        }
    )
    assert (await admin_client.receive_json())["error"]["code"] == "invalid_format"

    # Admin turns off manual pictures and turns on ring_picture for doorbell
    await admin_client.send_json(
        {
            "id": 5,
            "type": "chatassistant/camera_picture_settings",
            "station_id": "st1",
            "profile_id": "bell_toggle",
            "take_pictures": False,
            "ring_picture": True,
        }
    )
    res = await admin_client.receive_json()
    assert res["success"]
    assert res["result"] == {"take_pictures": False, "ring_picture": True}
    await hass.async_block_till_done()

    stored_bell = next(
        p for p in entry.options[CONF_DOORBELL_PROFILES] if p["id"] == "bell_toggle"
    )
    assert stored_bell["take_pictures"] is False
    assert stored_bell["ring_picture"] is True

    # Toggling does NOT reload the entry: st1 stays registered without re-registering.
    await admin_client.send_json(
        {
            "id": 7,
            "type": "chatassistant/camera_picture_settings",
            "station_id": "st1",
            "profile_id": "cam_toggle",
            "take_pictures": False,
        }
    )
    cam_res = await admin_client.receive_json()
    assert cam_res["success"]
    assert cam_res["result"] == {"take_pictures": False}
    await hass.async_block_till_done()

    stored_cam = next(c for c in entry.options[CONF_CAMERAS] if c["id"] == "cam_toggle")
    assert stored_cam["take_pictures"] is False

    # Reload (simulated restart) preserves the saved False values.
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert next(c for c in entry.options[CONF_CAMERAS] if c["id"] == "cam_toggle")["take_pictures"] is False
    assert next(p for p in entry.options[CONF_DOORBELL_PROFILES] if p["id"] == "bell_toggle")["take_pictures"] is False

    await admin_client.send_json({"id": 8, "type": "chatassistant/register", "station_id": "st1", "name": "Admin"})
    assert (await admin_client.receive_json())["success"]

    # Backend refuses camera_picture when take_pictures is off
    cam_mod = SimpleNamespace(
        async_get_image=AsyncMock(return_value=SimpleNamespace(content=_jpeg_bytes(), content_type="image/jpeg"))
    )
    monkeypatch.setitem(sys.modules, "homeassistant.components.camera", cam_mod)
    await admin_client.send_json(
        {"id": 9, "type": "chatassistant/camera_picture", "station_id": "st1", "profile_id": "bell_toggle"}
    )
    assert (await admin_client.receive_json())["error"]["code"] == "disabled"
    await admin_client.send_json(
        {"id": 10, "type": "chatassistant/camera_picture", "station_id": "st1", "profile_id": "cam_toggle"}
    )
    assert (await admin_client.receive_json())["error"]["code"] == "disabled"
    cam_mod.async_get_image.assert_not_awaited()

    # cameras list reflects stored flags
    await admin_client.send_json({"id": 11, "type": "chatassistant/cameras", "station_id": "st1"})
    cams_res = await admin_client.receive_json()
    assert cams_res["success"]
    by_id = {c["id"]: c for c in cams_res["result"]["cameras"]}
    assert by_id["bell_toggle"]["take_pictures"] is False
    assert by_id["bell_toggle"]["ring_picture"] is True
    assert by_id["cam_toggle"]["take_pictures"] is False


async def test_camera_picture_toggles_in_options_flow(hass: HomeAssistant) -> None:
    from custom_components.chatassistant.const import CONF_CAMERAS

    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={
            CONF_CAMERAS: [
                {"id": "cam_opt", "name": "OptCam", "camera_entity": "camera.opt"}
            ]
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "house"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "cameras"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "camera_choose"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"camera_id": "cam_opt"}
    )
    assert result["step_id"] == "camera_choose_edit"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "camera_entity": "camera.opt",
            "name": "OptCam",
            "take_pictures": False,
            "use_doorbell": False,
        },
    )
    assert result["type"] == "create_entry"
    saved_cam = next(c for c in entry.options[CONF_CAMERAS] if c["id"] == "cam_opt")
    assert saved_cam["take_pictures"] is False


async def test_camera_pictures_manage_list_thumb_keep_and_bulk_delete(
    hass: HomeAssistant,
    hass_ws_client,
    hass_client,
    hass_read_only_access_token: str,
    tmp_path,
    monkeypatch,
) -> None:
    from custom_components.chatassistant.const import (
        CAM_KEEP_MAX,
        CONF_SNAPSHOT_RETENTION_DAYS,
    )

    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={CONF_SNAPSHOT_RETENTION_DAYS: 21},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    manager = entry.runtime_data.session_manager
    prof = doorbell.DoorbellProfile.from_dict(
        {
            "id": "bell_mgr",
            "name": "FrontMgr",
            "kind": "doorbell",
            "live": {"camera_entity": "camera.front_mgr"},
            "enabled": True,
        }
    )
    manager.doorbells.profiles = [prof]

    admin_client = await hass_ws_client(hass)
    user_client = await hass_ws_client(hass, hass_read_only_access_token)
    await admin_client.send_json({"id": 1, "type": "chatassistant/register", "station_id": "st1", "name": "Admin"})
    assert (await admin_client.receive_json())["success"]
    await user_client.send_json({"id": 2, "type": "chatassistant/register", "station_id": "st2", "name": "User"})
    assert (await user_client.receive_json())["success"]

    jpg = _jpeg_bytes()
    with patch.object(hass.config, "path", side_effect=tmp_path.joinpath):
        c1, _, _ = snapshots.save_cam_snapshot(hass, "1" * 32, jpg)
        d1_url, _ = snapshots.save_door_snapshot_with_pruned(hass, "2" * 32, jpg)
        d1 = d1_url.rsplit("/", 1)[-1]
        # Unindexed file on disk (missing index entry)
        u1, _, _ = snapshots.save_cam_snapshot(hass, "3" * 32, jpg)

        await manager.snapshot_index.async_add(c1, "bell_mgr", "manual", 1000.0)
        await manager.snapshot_index.async_add(d1, "deleted_cam", "ring", 2000.0)

        # Non-admin rejected for all management commands
        await user_client.send_json({"id": 3, "type": "chatassistant/camera_pictures", "station_id": "st2"})
        assert (await user_client.receive_json())["error"]["code"] == "unauthorized"
        await user_client.send_json(
            {"id": 4, "type": "chatassistant/camera_picture_keep", "station_id": "st2", "filename": c1, "kept": True}
        )
        assert (await user_client.receive_json())["error"]["code"] == "unauthorized"
        await user_client.send_json(
            {"id": 5, "type": "chatassistant/camera_pictures_delete", "station_id": "st2", "filenames": [c1]}
        )
        assert (await user_client.receive_json())["error"]["code"] == "unauthorized"

        # Paginated list (limit=2)
        await admin_client.send_json(
            {"id": 6, "type": "chatassistant/camera_pictures", "station_id": "st1", "offset": 0, "limit": 2}
        )
        res1 = await admin_client.receive_json()
        assert res1["success"]
        assert len(res1["result"]["items"]) == 2
        assert res1["result"]["total"] == 3
        assert res1["result"]["has_more"] is True
        assert res1["result"]["stats"]["retention_days"] == 21
        assert res1["result"]["stats"]["keep_max"] == CAM_KEEP_MAX

        # Filter by kind=ring includes deleted camera picture
        await admin_client.send_json(
            {"id": 7, "type": "chatassistant/camera_pictures", "station_id": "st1", "kind": "ring"}
        )
        ring_res = await admin_client.receive_json()
        assert ring_res["success"]
        assert [i["filename"] for i in ring_res["result"]["items"]] == [d1]

        # Thumbnail preview via HTTP view without writing extra disk files
        http_client = await hass_client()
        thumb_resp = await http_client.get(f"/api/chatassistant/snapshot/{c1}?thumb=1")
        assert thumb_resp.status == 200
        assert thumb_resp.headers["Cache-Control"] == "no-store"
        assert thumb_resp.content_type == "image/jpeg"
        assert len(list(snapshots.snapshot_dir(hass).iterdir())) == 3

        # Keep & keep limit (seed actual files so existence check protects real entries)
        await admin_client.send_json(
            {"id": 8, "type": "chatassistant/camera_picture_keep", "station_id": "st1", "filename": u1, "kept": True}
        )
        assert (await admin_client.receive_json())["result"] == {"filename": u1, "kept": True}
        for i in range(CAM_KEEP_MAX - 1):
            extra_name, _, _ = snapshots.save_cam_snapshot(
                hass, f"{i + 100:032x}", jpg
            )
            await manager.snapshot_index.async_add(
                extra_name, "bell_mgr", "manual", float(i), kept=True
            )
        await admin_client.send_json(
            {"id": 9, "type": "chatassistant/camera_picture_keep", "station_id": "st1", "filename": c1, "kept": True}
        )
        assert (await admin_client.receive_json())["error"]["code"] == "keep_limit"

        # Bulk delete
        await admin_client.send_json(
            {"id": 10, "type": "chatassistant/camera_pictures_delete", "station_id": "st1", "filenames": [c1, d1]}
        )
        del_res = await admin_client.receive_json()
        assert del_res["success"]
        assert del_res["result"]["count"] == 2
        assert not (tmp_path / c1).exists()
        assert not (tmp_path / d1).exists()


async def test_linked_camera_sync_visibility_and_stale_options_form(
    hass: HomeAssistant, hass_ws_client
) -> None:
    """Linked camera & doorbell share take_pictures, hidden cameras are refused, stale forms cannot re-enable."""
    from custom_components.chatassistant.const import (
        CONF_CAMERAS,
        CONF_DOORBELL_PROFILES,
    )

    bell_raw = {
        "id": "bell_link",
        "name": "FrontLink",
        "kind": "doorbell",
        "enabled": True,
        "trigger": {"kind": "card", "card_button": True},
        "live": {"camera_entity": "camera.front_link"},
        "presentation": {"target_stations": ["st_allowed"]},
        "ring_picture": True,
    }
    cam_raw = {
        "id": "cam_link",
        "name": "FrontLink",
        "camera_entity": "camera.front_link",
        "doorbell_id": "bell_link",
    }
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={
            CONF_DOORBELL_PROFILES: [bell_raw],
            CONF_CAMERAS: [cam_raw],
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": "chatassistant/register", "station_id": "st_other", "name": "Other"})
    assert (await client.receive_json())["success"]
    await client.send_json({"id": 2, "type": "chatassistant/register", "station_id": "st_allowed", "name": "Allowed"})
    assert (await client.receive_json())["success"]

    # Hidden linked camera cannot be toggled from another station
    await client.send_json(
        {
            "id": 3,
            "type": "chatassistant/camera_picture_settings",
            "station_id": "st_other",
            "profile_id": "cam_link",
            "take_pictures": False,
        }
    )
    assert (await client.receive_json())["error"]["code"] == "not_found"

    # Open doorbell options form before toggling off via WS
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "doors"}
    )
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "doorbell"}
    )
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"profile_action": "bell_link"}
    )
    assert flow["step_id"] == "doorbell_edit"

    # Toggle off from the card while the options form is open
    await client.send_json(
        {
            "id": 4,
            "type": "chatassistant/camera_picture_settings",
            "station_id": "st_allowed",
            "profile_id": "bell_link",
            "take_pictures": False,
            "ring_picture": False,
        }
    )
    res = await client.receive_json()
    assert res["success"]
    assert res["result"] == {"take_pictures": False, "ring_picture": False}
    assert next(c for c in entry.options[CONF_CAMERAS] if c["id"] == "cam_link")["take_pictures"] is False

    # Submitting the stale options form with True must NOT re-enable the pictures
    result = await hass.config_entries.options.async_configure(
        flow["flow_id"],
        {
            "advanced": {
                "enabled": True,
                "name": "FrontLink",
                "adapter": "generic",
                "trigger_kind": "card",
                "card_button": True,
                "camera_entity": "camera.front_link",
                "timeout_s": 30,
                "take_pictures": True,
                "ring_picture": True,
            },
        },
    )
    assert result["type"] == "create_entry"
    saved_bell = next(
        p for p in entry.options[CONF_DOORBELL_PROFILES] if p["id"] == "bell_link"
    )
    saved_cam = next(c for c in entry.options[CONF_CAMERAS] if c["id"] == "cam_link")
    assert saved_bell["take_pictures"] is False
    assert saved_bell["ring_picture"] is False
    assert saved_cam["take_pictures"] is False


async def test_disabled_doorbell_link_and_second_camera_page_preserve_toggle_off(
    hass: HomeAssistant, hass_ws_client
) -> None:
    """Disabled doorbell links and camera_doorbell step must not overwrite a concurrent switch-off."""
    from custom_components.chatassistant.const import (
        CONF_CAMERAS,
        CONF_DOORBELL_PROFILES,
    )

    bell_disabled = {
        "id": "bell_off",
        "name": "DisabledBell",
        "kind": "doorbell",
        "enabled": False,
        "trigger": {"kind": "card", "card_button": True},
        "live": {"camera_entity": "camera.off_bell"},
    }
    cam_disabled = {
        "id": "cam_off",
        "name": "DisabledCam",
        "camera_entity": "camera.off_bell",
        "doorbell_id": "bell_off",
    }
    cam_upgrade = {
        "id": "cam_up",
        "name": "UpgradeCam",
        "camera_entity": "camera.upgrade",
    }
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={
            CONF_DOORBELL_PROFILES: [bell_disabled],
            CONF_CAMERAS: [cam_disabled, cam_upgrade],
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    client = await hass_ws_client(hass)
    await client.send_json(
        {"id": 1, "type": "chatassistant/register", "station_id": "st1", "name": "A"}
    )
    assert (await client.receive_json())["success"]

    # Case 1: Disabled doorbell link; toggle off camera via WS while camera form is open
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "house"}
    )
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "cameras"}
    )
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "camera_choose"}
    )
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"camera_id": "cam_off"}
    )
    assert flow["step_id"] == "camera_choose_edit"

    await client.send_json(
        {
            "id": 2,
            "type": "chatassistant/camera_picture_settings",
            "station_id": "st1",
            "profile_id": "cam_off",
            "take_pictures": False,
        }
    )
    assert (await client.receive_json())["success"]
    result = await hass.config_entries.options.async_configure(
        flow["flow_id"],
        {
            "camera_entity": "camera.off_bell",
            "name": "DisabledCam",
            "take_pictures": True,
            "use_doorbell": False,
        },
    )
    assert result["type"] == "create_entry"
    assert (
        next(c for c in entry.options[CONF_CAMERAS] if c["id"] == "cam_off")[
            "take_pictures"
        ]
        is False
    )

    # Case 2: Toggle off camera while on second camera options page (camera_doorbell)
    flow2 = await hass.config_entries.options.async_init(entry.entry_id)
    flow2 = await hass.config_entries.options.async_configure(
        flow2["flow_id"], {"next_step_id": "house"}
    )
    flow2 = await hass.config_entries.options.async_configure(
        flow2["flow_id"], {"next_step_id": "cameras"}
    )
    flow2 = await hass.config_entries.options.async_configure(
        flow2["flow_id"], {"next_step_id": "camera_choose"}
    )
    flow2 = await hass.config_entries.options.async_configure(
        flow2["flow_id"], {"camera_id": "cam_up"}
    )
    flow2 = await hass.config_entries.options.async_configure(
        flow2["flow_id"],
        {
            "camera_entity": "camera.upgrade",
            "name": "UpgradeCam",
            "take_pictures": True,
            "use_doorbell": True,
        },
    )
    assert flow2["step_id"] == "camera_doorbell"

    await client.send_json(
        {
            "id": 3,
            "type": "chatassistant/camera_picture_settings",
            "station_id": "st1",
            "profile_id": "cam_up",
            "take_pictures": False,
        }
    )
    assert (await client.receive_json())["success"]
    result2 = await hass.config_entries.options.async_configure(
        flow2["flow_id"],
        {"trigger_entity": "binary_sensor.up_bell"},
    )
    assert result2["type"] == "create_entry"
    saved_up = next(c for c in entry.options[CONF_CAMERAS] if c["id"] == "cam_up")
    saved_up_bell = next(
        p for p in entry.options[CONF_DOORBELL_PROFILES] if p["id"] == saved_up["doorbell_id"]
    )
    assert saved_up["take_pictures"] is False
    assert saved_up_bell["take_pictures"] is False


async def test_standalone_camera_shared_lock_and_fallback_on_stale(
    hass: HomeAssistant, hass_ws_client, tmp_path, monkeypatch
) -> None:
    """Standalone cameras take pictures, share lock by camera_entity, and fall back on stale."""
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    manager = entry.runtime_data.session_manager
    manager.cameras = [
        {"id": "cam_only", "name": "Garden", "camera_entity": "camera.shared"},
    ]
    manager.doorbells.profiles = [
        doorbell.DoorbellProfile.from_dict(
            {
                "id": "bell_shared",
                "name": "BellShared",
                "kind": "doorbell",
                "live": {"camera_entity": "camera.shared"},
                "poster": {"image_entity": "image.shared_event"},
                "target_stations": ["other_st"],
                "enabled": True,
            }
        )
    ]
    hass.states.async_set("camera.shared", "idle")
    admin_client = await hass_ws_client(hass)
    await admin_client.send_json(
        {
            "id": 1,
            "type": "chatassistant/register",
            "station_id": "st1",
            "name": "Admin",
        }
    )
    assert (await admin_client.receive_json())["success"]

    from custom_components.chatassistant.ws import calls as ws_calls

    monkeypatch.setattr(ws_calls, "_CAMERA_PICTURE_FRAME_INTERVAL", 0.01)
    monkeypatch.setattr(ws_calls, "_CAMERA_PICTURE_TIMEOUT", 0.08)
    monkeypatch.setattr(ws_calls, "_CAMERA_PICTURE_SECOND_RESERVE", 0.03)
    jpg_base = _jpeg_bytes((30, 70, 110))
    jpg = _jpeg_bytes((80, 120, 160))
    png = _png_bytes()
    cam_mod = SimpleNamespace(
        async_get_image=AsyncMock(
            side_effect=[
                SimpleNamespace(content=jpg_base, content_type="image/jpeg"),
                SimpleNamespace(content=jpg, content_type="image/jpeg"),
            ]
        )
    )
    img_mod = SimpleNamespace(
        async_get_image=AsyncMock(
            return_value=SimpleNamespace(content=png, content_type="image/png")
        )
    )
    monkeypatch.setitem(sys.modules, "homeassistant.components.camera", cam_mod)
    monkeypatch.setitem(sys.modules, "homeassistant.components.image", img_mod)

    with patch.object(snapshots, "snapshot_dir", return_value=tmp_path):
        # Standalone camera succeeds
        await admin_client.send_json(
            {
                "id": 2,
                "type": "chatassistant/camera_picture",
                "station_id": "st1",
                "profile_id": "cam_only",
            }
        )
        res = await admin_client.receive_json()
        assert res["success"], res
        fname = res["result"]["filename"]

        # Repeated frame on camera_entity falls back to fresh image_entity on bell_shared
        manager._camera_picture_locks.clear()
        hass.states.async_set("image.shared_event", dt_util.utcnow().isoformat())
        cam_mod.async_get_image = AsyncMock(
            return_value=SimpleNamespace(content=jpg, content_type="image/jpeg")
        )
        bell = manager.doorbells.profiles[0]
        bell.target_stations = []
        await admin_client.send_json(
            {
                "id": 3,
                "type": "chatassistant/camera_picture",
                "station_id": "st1",
                "profile_id": "bell_shared",
            }
        )
        res2 = await admin_client.receive_json()
        assert res2["success"]
        assert res2["result"]["filename"].endswith(".png")

        # Cooldown shares camera_entity across profiles
        await admin_client.send_json(
            {
                "id": 4,
                "type": "chatassistant/camera_picture",
                "station_id": "st1",
                "profile_id": "cam_only",
            }
        )
        assert (await admin_client.receive_json())["error"]["code"] == "too_soon"

        # Stale image entity (>300s old) rejected when camera fails
        manager._camera_picture_locks.clear()
        cam_mod.async_get_image = AsyncMock(side_effect=OSError("down"))
        hass.states.async_set("image.shared_event", "2020-01-01T00:00:00+00:00")
        await admin_client.send_json(
            {
                "id": 5,
                "type": "chatassistant/camera_picture",
                "station_id": "st1",
                "profile_id": "bell_shared",
            }
        )
        assert (await admin_client.receive_json())["error"]["code"] == "stale_picture"

        # Delete checks station visibility
        bell.target_stations = ["other_st"]
        await manager.snapshot_index.async_add(fname, "bell_shared", "manual", 100.0)
        await admin_client.send_json(
            {
                "id": 6,
                "type": "chatassistant/delete_snapshot",
                "station_id": "st1",
                "filename": fname,
            }
        )
        assert (await admin_client.receive_json())["error"]["code"] == "not_found"


async def test_capture_aborts_on_unload_and_cleanup_resilience(
    hass: HomeAssistant, hass_ws_client, tmp_path, monkeypatch
) -> None:
    """Unload aborts in-flight capture; failed delete/index error does not break cleanup."""
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    manager = entry.runtime_data.session_manager
    with patch.object(snapshots, "snapshot_dir", return_value=tmp_path):
        f1, _, _ = snapshots.save_cam_snapshot(hass, "a" * 32, _jpeg_bytes())
        await manager.snapshot_index.async_add(f1, "p1", "manual", 100.0)

        # Failed delete keeps index entry
        with patch("pathlib.Path.unlink", side_effect=OSError("locked")):
            await manager.async_clear_snapshots()
        assert await manager.snapshot_index.async_get(f1) is not None

        # Index read error does not block transcript cleanup
        with (
            patch.object(
                manager.snapshot_index,
                "async_kept",
                AsyncMock(side_effect=OSError("corrupt")),
            ),
            patch(
                "custom_components.chatassistant.session_manager.prune_transcripts",
                return_value=[],
            ) as pt,
        ):
            await manager.async_prune_privacy_files()
        pt.assert_called_once()

        # Clock set back: newly taken picture is never pruned even if existing files have future mtime
        import os

        future_ts = 2500000000.0
        for i in range(200):
            old_name, _, _ = snapshots.save_cam_snapshot(
                hass, f"{i:032x}", _jpeg_bytes()
            )
            os.utime(tmp_path / old_name, (future_ts, future_ts))
        fresh_name, _, _ = snapshots.save_cam_snapshot(hass, "f" * 32, _jpeg_bytes())
        assert (tmp_path / fresh_name).exists()

    # Unload during capture does not write file
    manager.cameras = [{"id": "c_unload", "name": "C", "camera_entity": "camera.u"}]
    entered = asyncio.Event()
    release = asyncio.Event()

    async def slow_cam(*_a, **_kw):
        entered.set()
        await release.wait()
        return SimpleNamespace(content=_jpeg_bytes(), content_type="image/jpeg")

    monkeypatch.setitem(
        sys.modules,
        "homeassistant.components.camera",
        SimpleNamespace(async_get_image=slow_cam),
    )
    admin_client = await hass_ws_client(hass)
    await admin_client.send_json(
        {
            "id": 1,
            "type": "chatassistant/register",
            "station_id": "st1",
            "name": "Admin",
        }
    )
    assert (await admin_client.receive_json())["success"]
    with patch.object(snapshots, "snapshot_dir", return_value=tmp_path):
        before_unload = len(list(tmp_path.glob("cam_*")))
        await admin_client.send_json(
            {
                "id": 2,
                "type": "chatassistant/camera_picture",
                "station_id": "st1",
                "profile_id": "c_unload",
            }
        )
        await asyncio.wait_for(entered.wait(), 2)
        await hass.config_entries.async_unload(entry.entry_id)
        release.set()
    assert len(list(tmp_path.glob("cam_*"))) == before_unload

    # Reload must unlock camera_picture and camera_picture_send again
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    from custom_components.chatassistant.ws import calls as ws_calls

    monkeypatch.setattr(ws_calls, "_CAMERA_PICTURE_FRAME_INTERVAL", 0.01)
    manager = entry.runtime_data.session_manager
    manager.cameras = [{"id": "c_unload", "name": "C", "camera_entity": "camera.u"}]
    manager._camera_picture_locks.clear()
    cam_reloaded = SimpleNamespace(
        async_get_image=AsyncMock(
            side_effect=[
                SimpleNamespace(
                    content=_jpeg_bytes((10, 20, 30)), content_type="image/jpeg"
                ),
                SimpleNamespace(
                    content=_jpeg_bytes((90, 140, 190)), content_type="image/jpeg"
                ),
            ]
        )
    )
    monkeypatch.setitem(sys.modules, "homeassistant.components.camera", cam_reloaded)
    reloaded_client = await hass_ws_client(hass)
    await reloaded_client.send_json(
        {
            "id": 1,
            "type": "chatassistant/register",
            "station_id": "st1",
            "name": "Admin",
        }
    )
    assert (await reloaded_client.receive_json())["success"]
    with patch.object(snapshots, "snapshot_dir", return_value=tmp_path):
        await reloaded_client.send_json(
            {
                "id": 2,
                "type": "chatassistant/camera_picture",
                "station_id": "st1",
                "profile_id": "c_unload",
            }
        )
        cap_after = await reloaded_client.receive_json()
        assert cap_after["success"], cap_after
        await reloaded_client.send_json(
            {
                "id": 3,
                "type": "chatassistant/camera_picture_send",
                "station_id": "st1",
                "profile_id": "c_unload",
                "filename": cap_after["result"]["filename"],
                "targets": ["unknown:target"],
            }
        )
        send_after = await reloaded_client.receive_json()
        assert send_after["success"], send_after


async def test_send_stops_after_reload_and_deleted_picture(
    hass: HomeAssistant, hass_ws_client, tmp_path
) -> None:
    """An in-flight send aborts remaining targets after reload or when deleted mid-send."""
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    manager = entry.runtime_data.session_manager
    manager.cameras = [{"id": "c_send", "name": "C", "camera_entity": "camera.s"}]
    sent_targets: list[list[str]] = []
    first_entered = asyncio.Event()
    release_first = asyncio.Event()

    async def slow_first_push(*_args, **kwargs):
        target = list(kwargs.get("target") or [])
        sent_targets.append(target)
        if target == ["wh1"]:
            first_entered.set()
            await release_first.wait()

    hass.services.async_register("notify", "mobile_app_p1", AsyncMock())
    hass.services.async_register("notify", "mobile_app_p2", AsyncMock())
    hass.data["mobile_app"] = {
        "config_entries": {
            "wh1": MockConfigEntry(data={"device_name": "P1"}),
            "wh2": MockConfigEntry(data={"device_name": "P2"}),
        },
        "notify": SimpleNamespace(
            registered_targets={
                "mobile_app_p1": "wh1",
                "mobile_app_p2": "wh2",
            },
            async_send_message=AsyncMock(side_effect=slow_first_push),
        ),
    }

    client = await hass_ws_client(hass)
    await client.send_json(
        {"id": 1, "type": "chatassistant/register", "station_id": "st1", "name": "A"}
    )
    assert (await client.receive_json())["success"]

    with patch.object(snapshots, "snapshot_dir", return_value=tmp_path):
        fname, _, _ = snapshots.save_cam_snapshot(
            hass, "d" * 32, _jpeg_bytes((20, 40, 60))
        )
        await manager.snapshot_index.async_add(fname, "c_send", "manual", 100.0)

        # Case 1: Delete picture during target 1 without reload -> target 2 is not sent
        await client.send_json(
            {
                "id": 2,
                "type": "chatassistant/camera_picture_send",
                "station_id": "st1",
                "profile_id": "c_send",
                "filename": fname,
                "targets": ["notify.mobile_app_p1", "notify.mobile_app_p2"],
            }
        )
        await asyncio.wait_for(first_entered.wait(), 2)
        snapshots.delete_snapshot(hass, fname)
        await manager.snapshot_index.async_remove_many([fname])
        release_first.set()
        res_del = await client.receive_json()
        assert res_del["success"]
        assert sent_targets == [["wh1"]]
        assert res_del["result"]["results"] == [
            {"target": "notify.mobile_app_p1", "status": "submitted"},
            {"target": "notify.mobile_app_p2", "status": "failed"},
        ]

        # Case 2: Reload + delete mid-send (even if first push swallows cancellation) -> target 2 is not sent
        sent_targets.clear()
        first_entered.clear()
        release_first.clear()
        fname2, _, _ = snapshots.save_cam_snapshot(
            hass, "e" * 32, _jpeg_bytes((30, 50, 70))
        )
        await manager.snapshot_index.async_add(fname2, "c_send", "manual", 101.0)

        async def swallow_cancel_push(*_args, **kwargs):
            target = list(kwargs.get("target") or [])
            sent_targets.append(target)
            if target == ["wh1"]:
                first_entered.set()
                try:
                    await release_first.wait()
                except asyncio.CancelledError:
                    return

        hass.data["mobile_app"]["notify"].async_send_message = AsyncMock(
            side_effect=swallow_cancel_push
        )
        await client.send_json(
            {
                "id": 3,
                "type": "chatassistant/camera_picture_send",
                "station_id": "st1",
                "profile_id": "c_send",
                "filename": fname2,
                "targets": ["notify.mobile_app_p1", "notify.mobile_app_p2"],
            }
        )
        await asyncio.wait_for(first_entered.wait(), 2)
        await hass.config_entries.async_unload(entry.entry_id)
        snapshots.delete_snapshot(hass, fname2)
        await manager.snapshot_index.async_remove_many([fname2])
        assert await hass.config_entries.async_setup(entry.entry_id)
        release_first.set()
        res_reload = await client.receive_json()
        assert res_reload["success"]
        assert sent_targets == [["wh1"]]


async def test_gallery_visibility_keep_races_missing_files_and_bulk_unload(
    hass: HomeAssistant, hass_ws_client, tmp_path
) -> None:
    """Gallery respects station visibility, async_add preserves kept, missing files free keep limit, bulk delete stops on unload."""
    from custom_components.chatassistant.const import CAM_KEEP_MAX

    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    manager = entry.runtime_data.session_manager
    hidden_prof = doorbell.DoorbellProfile.from_dict(
        {
            "id": "bell_hidden",
            "name": "Hidden",
            "kind": "doorbell",
            "enabled": True,
            "live": {"camera_entity": "camera.hidden"},
            "presentation": {"target_stations": ["st_other"]},
        }
    )
    vis_prof = doorbell.DoorbellProfile.from_dict(
        {
            "id": "bell_vis",
            "name": "Visible",
            "kind": "doorbell",
            "enabled": True,
            "live": {"camera_entity": "camera.vis"},
            "presentation": {"target_stations": ["st_vis"]},
        }
    )
    manager.doorbells.profiles = [hidden_prof, vis_prof]

    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": "chatassistant/register", "station_id": "st_vis", "name": "Vis"})
    assert (await client.receive_json())["success"]

    jpg = _jpeg_bytes()
    with patch.object(snapshots, "snapshot_dir", return_value=tmp_path):
        f_hidden, _, _ = snapshots.save_cam_snapshot(hass, "a" * 32, jpg)
        f_vis1, _, _ = snapshots.save_cam_snapshot(hass, "b" * 32, jpg)
        f_vis2, _, _ = snapshots.save_cam_snapshot(hass, "c" * 32, jpg)
        await manager.snapshot_index.async_add(f_hidden, "bell_hidden", "manual", 100.0)
        await manager.snapshot_index.async_add(f_vis1, "bell_vis", "manual", 200.0, kept=True)
        await manager.snapshot_index.async_add(f_vis2, "bell_vis", "manual", 300.0)

        # async_add(..., kept=False) must NOT clear existing kept=True
        await manager.snapshot_index.async_add(f_vis1, "bell_vis", "manual", 201.0, kept=False)
        assert (await manager.snapshot_index.async_get(f_vis1))["kept"] is True

        # Station visibility: gallery, keep, and delete exclude hidden camera pictures
        await client.send_json({"id": 2, "type": "chatassistant/camera_pictures", "station_id": "st_vis"})
        res = await client.receive_json()
        assert res["success"]
        listed = [i["filename"] for i in res["result"]["items"]]
        assert f_hidden not in listed
        assert f_vis1 in listed

        await client.send_json(
            {"id": 3, "type": "chatassistant/camera_picture_keep", "station_id": "st_vis", "filename": f_hidden, "kept": True}
        )
        assert (await client.receive_json())["error"]["code"] == "not_found"

        # Missing kept files must not permanently block keep_limit,
        # and a concurrent capture indexed during keep must NOT lose its index record
        for i in range(CAM_KEEP_MAX):
            await manager.snapshot_index.async_add(f"cam_{i:032x}.jpg", "bell_vis", "manual", float(i), kept=True)
        f_concurrent, _, _ = snapshots.save_cam_snapshot(hass, "d" * 32, jpg)
        await manager.snapshot_index.async_add(f_concurrent, "bell_vis", "manual", 400.0)
        await client.send_json(
            {"id": 4, "type": "chatassistant/camera_picture_keep", "station_id": "st_vis", "filename": f_vis2, "kept": True}
        )
        keep_res = await client.receive_json()
        assert keep_res["success"]
        assert keep_res["result"] == {"filename": f_vis2, "kept": True}
        assert await manager.snapshot_index.async_get(f_concurrent) is not None

        # Bulk delete stops after unload
        entered = asyncio.Event()
        release = asyncio.Event()
        deleted_names: list[str] = []

        async def tracked_exec(func, *args):
            if func is snapshots.delete_snapshot:
                deleted_names.append(args[1])
                entered.set()
                await release.wait()
            return func(*args)

        with patch.object(hass, "async_add_executor_job", side_effect=tracked_exec):
            await client.send_json(
                {
                    "id": 5,
                    "type": "chatassistant/camera_pictures_delete",
                    "station_id": "st_vis",
                    "filenames": [f_vis1, f_vis2],
                }
            )
            await asyncio.wait_for(entered.wait(), 2)
            await hass.config_entries.async_unload(entry.entry_id)
            release.set()
            del_res = await asyncio.wait_for(client.receive_json(), 2)
            assert del_res["success"]
            assert del_res["result"]["deleted"] == [f_vis1]
        assert len(deleted_names) == 1
        assert (tmp_path / f_vis2).exists()


async def test_capture_outage_mid_loop_and_unload_during_write_and_failed_push(
    hass: HomeAssistant, hass_ws_client, tmp_path, monkeypatch
) -> None:
    """Cover mid-capture camera outage, unload during write, and failed phone push."""
    from custom_components.chatassistant.ws import calls as ws_calls

    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    manager = entry.runtime_data.session_manager
    manager.cameras = [{"id": "c_edge", "name": "Edge", "camera_entity": "camera.e"}]
    hass.states.async_set("camera.e", "idle")
    monkeypatch.setattr(ws_calls, "_CAMERA_PICTURE_FRAME_INTERVAL", 0.01)
    monkeypatch.setattr(ws_calls, "_CAMERA_PICTURE_TIMEOUT", 0.2)

    client = await hass_ws_client(hass)
    await client.send_json(
        {"id": 1, "type": "chatassistant/register", "station_id": "st1", "name": "A"}
    )
    assert (await client.receive_json())["success"]

    # 1) Camera goes unavailable between baseline frame and second frame -> stale_picture
    jpg1 = _jpeg_bytes((10, 20, 30))
    jpg2 = _jpeg_bytes((90, 100, 110))
    call_idx = 0

    async def cam_drops(*_a, **_kw):
        nonlocal call_idx
        call_idx += 1
        if call_idx == 2:
            hass.states.async_set("camera.e", "unavailable")
            return SimpleNamespace(content=jpg2, content_type="image/jpeg")
        return SimpleNamespace(content=jpg1, content_type="image/jpeg")

    monkeypatch.setitem(
        sys.modules,
        "homeassistant.components.camera",
        SimpleNamespace(async_get_image=cam_drops),
    )
    with patch.object(snapshots, "snapshot_dir", return_value=tmp_path):
        await client.send_json(
            {
                "id": 2,
                "type": "chatassistant/camera_picture",
                "station_id": "st1",
                "profile_id": "c_edge",
            }
        )
        res_outage = await client.receive_json()
        assert res_outage["error"]["code"] == "stale_picture"
        assert list(tmp_path.glob("cam_*")) == []

    # 2) Unload while save_cam_snapshot runs leaves no unindexed file on disk
    hass.states.async_set("camera.e", "idle")
    manager._camera_picture_locks.clear()
    cam_ok = SimpleNamespace(
        async_get_image=AsyncMock(
            side_effect=[
                SimpleNamespace(content=jpg1, content_type="image/jpeg"),
                SimpleNamespace(content=jpg2, content_type="image/jpeg"),
            ]
        )
    )
    monkeypatch.setitem(sys.modules, "homeassistant.components.camera", cam_ok)
    orig_save = snapshots.save_cam_snapshot
    import threading

    writing = threading.Event()
    allow_finish = threading.Event()

    def slow_save(*args, **kwargs):
        writing.set()
        allow_finish.wait(timeout=2.0)
        return orig_save(*args, **kwargs)

    monkeypatch.setattr(ws_calls, "save_cam_snapshot", slow_save)
    with patch.object(snapshots, "snapshot_dir", return_value=tmp_path):
        await client.send_json(
            {
                "id": 3,
                "type": "chatassistant/camera_picture",
                "station_id": "st1",
                "profile_id": "c_edge",
            }
        )
        await hass.async_add_executor_job(writing.wait, 2.0)
        unload_task = asyncio.create_task(
            hass.config_entries.async_unload(entry.entry_id)
        )
        await asyncio.sleep(0.02)
        allow_finish.set()
        await unload_task
        assert list(tmp_path.glob("cam_*")) == []

    # 3) Real-style mobile_app notifier returning None reports "submitted" (not "sent");
    #    returning False reports "failed".
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    manager = entry.runtime_data.session_manager
    manager.cameras = [{"id": "c_edge", "name": "Edge", "camera_entity": "camera.e"}]
    hass.services.async_register("notify", "mobile_app_pf", AsyncMock())
    hass.data["mobile_app"] = {
        "config_entries": {"whf": MockConfigEntry(data={"device_name": "PF"})},
        "notify": SimpleNamespace(
            registered_targets={"mobile_app_pf": "whf"},
            async_send_message=AsyncMock(return_value=False),
        ),
    }
    client2 = await hass_ws_client(hass)
    await client2.send_json(
        {"id": 1, "type": "chatassistant/register", "station_id": "st1", "name": "A"}
    )
    assert (await client2.receive_json())["success"]
    with patch.object(snapshots, "snapshot_dir", return_value=tmp_path):
        fname, _, _ = snapshots.save_cam_snapshot(hass, "f" * 32, jpg2)
        await manager.snapshot_index.async_add(fname, "c_edge", "manual", 100.0)
        await client2.send_json(
            {
                "id": 2,
                "type": "chatassistant/camera_picture_send",
                "station_id": "st1",
                "profile_id": "c_edge",
                "filename": fname,
                "targets": ["notify.mobile_app_pf"],
            }
        )
        send_res = await client2.receive_json()
        assert send_res["success"]
        assert send_res["result"]["results"] == [
            {"target": "notify.mobile_app_pf", "status": "failed"}
        ]
        # 4) Unload between file write and snapshot_index.async_add deletes file and replies "unloaded"
        manager._camera_picture_locks.clear()
        monkeypatch.setattr(ws_calls, "save_cam_snapshot", orig_save)
        monkeypatch.setitem(
            sys.modules,
            "homeassistant.components.camera",
            SimpleNamespace(
                async_get_image=AsyncMock(
                    side_effect=[
                        SimpleNamespace(content=jpg1, content_type="image/jpeg"),
                        SimpleNamespace(content=jpg2, content_type="image/jpeg"),
                    ]
                )
            ),
        )
        in_index = asyncio.Event()
        release_index = asyncio.Event()

        async def slow_add(*_args, **_kwargs):
            in_index.set()
            await release_index.wait()

        monkeypatch.setattr(manager.snapshot_index, "async_add", slow_add)
        await client2.send_json(
            {
                "id": 3,
                "type": "chatassistant/camera_picture",
                "station_id": "st1",
                "profile_id": "c_edge",
            }
        )
        await asyncio.wait_for(in_index.wait(), 2)
        unload_task2 = asyncio.create_task(
            hass.config_entries.async_unload(entry.entry_id)
        )
        await asyncio.sleep(0.02)
        release_index.set()
        await unload_task2
        res_unloaded = await asyncio.wait_for(client2.receive_json(), 2)
        assert res_unloaded["error"]["code"] == "unloaded"
        assert list(tmp_path.glob("cam_*")) == [tmp_path / fname]
