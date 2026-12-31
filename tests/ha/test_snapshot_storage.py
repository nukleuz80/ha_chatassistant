from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from custom_components.chatassistant import call_media, snapshots


@pytest.fixture
def storage(tmp_path):
    instance = Mock()
    instance.config.path = tmp_path.joinpath
    return instance


def test_snapshot_retention(storage, monkeypatch):
    assert snapshots.prune_snapshots(storage, 1) == 0
    assert snapshots.clear_snapshots(storage) == 0
    _, oldest = snapshots.save_snapshot(storage, b"old")
    os.utime(oldest, (1, 1))
    _, newer = snapshots.save_snapshot(storage, b"new")
    monkeypatch.setattr(snapshots, "SNAPSHOT_MAX_FILES", 1)
    assert snapshots.prune_snapshots(storage, 0) == 1
    assert not oldest.exists() and newer.exists()
    os.utime(newer, (1, 1))
    _, current = snapshots.save_snapshot(storage, b"current")
    assert not newer.exists() and current.read_bytes() == b"current"


def test_snapshot_io_errors(storage, monkeypatch, caplog):
    name, path = snapshots.save_snapshot(storage, b"keep")
    os.utime(path, (1, 1))
    monkeypatch.setattr(snapshots, "SNAPSHOT_MAX_FILES", 1)
    with patch.object(Path, "unlink", side_effect=PermissionError("denied")):
        snapshots.save_snapshot(storage, b"second")
        assert not snapshots.delete_snapshot(storage, name)
        assert snapshots.prune_snapshots(storage, 1) == 0
        assert snapshots.clear_snapshots(storage) == 0
    assert "PermissionError" in caplog.text
    assert "denied" not in caplog.text and name not in caplog.text
    assert snapshots.prune_snapshots(storage, 1) == 1
    assert snapshots.clear_snapshots(storage) == 1


def test_legacy_migration_retries_failed_moves(storage, tmp_path):
    legacy = tmp_path / "www/chatassistant/history"
    legacy.mkdir(parents=True)
    old = legacy / "snap_old.jpg"
    old.write_bytes(b"photo")
    other = legacy / "other.jpg"
    other.touch()
    with patch.object(Path, "replace", side_effect=PermissionError):
        snapshots.migrate_legacy_snapshots(storage)
    assert old.exists()
    snapshots.migrate_legacy_snapshots(storage)
    assert not old.exists() and other.exists()
    (new,) = snapshots.snapshot_dir(storage).iterdir()
    assert new.read_bytes() == b"photo" and new.name != old.name
    assert snapshots.snapshot_path(storage, new.name) == new


def test_call_media_expiry_and_invalid_files(storage):
    with pytest.raises(ValueError, match="bad size"):
        call_media.save_media(storage, b"", "audio/ogg", "voice")
    assert call_media.find_media(storage, "../invalid") is None
    item = call_media.save_media(storage, b"voice", "audio/ogg", "voice")
    path, _ = call_media.find_media(storage, item.media_id)
    os.utime(path, (1, 1))
    assert call_media.find_media(storage, item.media_id) is None
    with patch.object(Path, "unlink", side_effect=PermissionError):
        call_media.save_media(storage, b"new", "audio/ogg", "voice")
    assert path.exists()
    call_media.save_media(storage, b"new", "audio/ogg", "voice")
    assert not path.exists()
    path.with_suffix(".invalid").touch()
    assert call_media.find_media(storage, item.media_id) is None


def test_independent_ring_limits(storage, monkeypatch):
    monkeypatch.setattr(snapshots, "DOOR_MAX_FILES", 1)
    _, call = snapshots.save_snapshot(storage, b"call")
    other = call.parent / "door_notes.txt"
    other.write_text("demo")
    first = snapshots.save_door_snapshot(storage, "a" * 32, b"first")
    os.utime(snapshots.snapshot_path(storage, first.split("/")[-1]), (1, 1))
    url = snapshots.save_door_snapshot(storage, "b" * 32, b"second")
    assert call.exists()
    assert not snapshots.door_snapshot_url(storage, "a" * 32)
    assert snapshots.door_snapshot_url(storage, "b" * 32) == url
    os.utime(snapshots.snapshot_path(storage, url.split("/")[-1]), (1, 1))
    assert snapshots.prune_snapshots(storage, 1) == 1
    assert call.exists()
    with pytest.raises(ValueError):
        snapshots.save_door_snapshot(storage, "../invalid", b"")
    snapshots.save_door_snapshot(storage, "c" * 32, b"third")
    assert snapshots.clear_snapshots(storage) == 2
    assert other.exists()


def test_ring_picture_removed_during_pruning(storage, monkeypatch):
    """History deletion may win either before stat or before unlink."""
    snapshots.save_door_snapshot(storage, "a" * 32, b"photo")
    directory = snapshots.snapshot_dir(storage)
    picture = next(directory.glob("door_*"))
    os.utime(picture, (1, 1))

    def concurrent_removal(self, pattern):
        if pattern == "door_*":
            yield self / f"door_{'b' * 32}.jpg"
            yield picture
            picture.unlink()

    monkeypatch.setattr(Path, "glob", concurrent_removal)
    assert snapshots.prune_snapshots(storage, 1) == 0
    assert not picture.exists()
