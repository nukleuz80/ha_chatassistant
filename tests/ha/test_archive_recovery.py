from __future__ import annotations

from contextlib import closing
from io import BytesIO
from pathlib import Path
import sqlite3
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from custom_components.chatassistant import archive
from homeassistant.core import HomeAssistant


def test_import_limits_and_timestamps(monkeypatch: pytest.MonkeyPatch) -> None:
    assert archive.parse_whatsapp_export("", chat_id="a") == []
    assert archive._extract_whatsapp_text(b"\xef\xbb\xbftext", "chat.txt") == "text"
    assert archive._parse_wa_timestamp(
        "2025-01-02", "12:00"
    ) == archive._parse_wa_timestamp("02.01.2025", "12:00")
    assert archive._parse_wa_timestamp("invalid", "bad") > 0
    monkeypatch.setattr(archive, "MAX_IMPORT_BYTES", 512)
    with pytest.raises(ValueError, match="export_too_large"):
        archive._extract_whatsapp_text(b"x" * 513, "chat.txt")
    for filename, error in [
        ("chat.bin", "no_txt_in_zip"),
        ("chat.txt", "export_too_large"),
    ]:
        buf = BytesIO()
        with ZipFile(buf, "w", ZIP_DEFLATED) as z:
            z.writestr(filename, b"x" * 1024)
        with pytest.raises(ValueError, match=error):
            archive._extract_whatsapp_text(buf.getvalue(), "export.zip")


def test_ephemeral_expiry() -> None:
    expiry = archive.MessageArchive._extract_expires_at
    assert expiry({"ephemeral": {"seconds": "60"}}, 100) == 160
    assert expiry({"ephemeral": {"seconds": "bad"}, "expires_at": "bad"}, 100) is None


@pytest.fixture
def store(hass: HomeAssistant, tmp_path: Path) -> archive.MessageArchive:
    store = archive.MessageArchive(hass)
    store._path = tmp_path / "archive.db"
    store.configure(True)
    return store


async def test_empty_archive(store: archive.MessageArchive) -> None:
    assert await store.async_clear() == 0
    assert await store.async_get_poll("test", "a", "1") is None
    assert await store.async_get_messages_by_ids("test", "a", []) == []
    assert await store.async_get_messages_by_ids("test", "a", ["1"]) == []
    assert await store.async_record_many([]) == 0
    assert await store.async_get_messages("test", "a") == []
    assert await store.async_search("test") == []
    assert await store.async_list_chats() == []
    assert not await store._hass.async_add_executor_job(store._path.exists)


async def test_backup_replays_edits_and_deletions(
    store: archive.MessageArchive,
) -> None:
    await store.async_begin_backup()
    for mid in ("1", "2"):
        await store.async_record(
            {
                "module": "test",
                "chat_id": "a",
                "id": mid,
                "text": "old",
                "ts": 1700000000,
            }
        )
    await store.async_edit("test", "a", "1", "updated", "2025-01-01")
    await store.async_delete("test", "a", "2", [])
    assert await store.async_end_backup() == 2
    assert await store.async_get_messages("test", "a", before=1700000000) == []
    rows = await store.async_get_messages("test", "a", before=1700000001)
    assert rows[0]["text"] == "updated"
    assert rows[1]["deleted"]
    assert len(await store.async_search("updated", modules=["test"])) == 1
    assert not await store.async_search("updated", modules=["other"])
    assert await store.async_clear("other") == 0
    assert await store.async_clear("test", "a") == 2


def test_legacy_schema_and_corrupt_metadata(store: archive.MessageArchive) -> None:
    with closing(sqlite3.connect(store._path)) as conn, conn:
        conn.execute("""CREATE TABLE messages (
        pk INTEGER PRIMARY KEY, module TEXT, chat_id TEXT, chat_name TEXT,
        msg_id TEXT, ts INTEGER, out INTEGER, sender TEXT, text TEXT, media TEXT,
        file_name TEXT, sort_key INTEGER, UNIQUE(module,chat_id,msg_id))""")
    assert store._record_sync([]) == 0
    assert (
        store._record_sync(
            [{}, {"module": "test", "chat_id": "a", "id": "1", "text": "kept"}]
        )
        == 1
    )
    with closing(sqlite3.connect(store._path)) as conn, conn:
        conn.execute(
            "UPDATE messages SET poll_json='?', contact_json='?', group_event_json='?'"
        )
    assert store._get_poll_sync("test", "a", "1") is None
    assert store._get_messages_sync("test", "a", 5, None, False)[0]["text"] == "kept"
