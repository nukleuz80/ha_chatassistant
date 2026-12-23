from __future__ import annotations

from unittest.mock import AsyncMock, Mock

import pytest

from custom_components.chatassistant import ringtones
from custom_components.chatassistant.call_log import CallLog
from custom_components.chatassistant.message_stats import MessageStats
from custom_components.chatassistant.starred import StarredStore
from custom_components.chatassistant.transcript_index import TranscriptIndex
from homeassistant.core import HomeAssistant


async def test_shared_ringtone_store(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    hass.data["chatassistant"] = {}
    store = await ringtones.async_get_ringtones(hass)
    assert await ringtones.async_get_ringtones(hass) is store
    store._store = Mock(async_load=AsyncMock(return_value={"tones": [{}, None]}))
    await store.async_load()
    assert store.tones == {}
    assert not await store.async_delete("missing")
    assert not await store.async_rename("missing", "new")
    assert store.path("../bad") is None
    with pytest.raises(ValueError, match="invalid"):
        await store.async_add(b"", "audio/mpeg", "name", "owner")
    monkeypatch.setattr(ringtones, "RINGTONE_MAX_COUNT", 0)
    with pytest.raises(ValueError, match="full"):
        await store.async_add(b"x", "audio/mpeg", "name", "owner")


async def test_deleted_transcript_index(hass: HomeAssistant) -> None:
    index = TranscriptIndex(hass)
    index._items = []
    assert await index.async_count_up("gone", "brainstorm", 1) == 0
    assert await index.async_set_suggestions("gone", [{}]) is None
    assert await index.async_suggestions("gone") == []
    await index.async_remove_many([])
    assert index._items == []


def test_phone_transcript_lifecycle(hass: HomeAssistant) -> None:
    log = CallLog(hass)
    log._store = Mock()
    phone = {"kind": "phone", "phone_call_id": "a"}
    log._records = [{"kind": "local"}, phone]
    assert log.add_phone_transcript("a", "call.txt", -1)
    assert phone["transcript_lines"] == 0
    assert log.remove_phone_transcripts(["other"]) == 0
    assert log.remove_phone_transcripts(["call.txt"]) == 1
    assert phone["transcript_file"] is None
    assert log._store.async_delay_save.call_count == 2


def test_unstar_keeps_other_messages(hass: HomeAssistant) -> None:
    store = StarredStore(hass)
    store._store = Mock()
    store._users["user"] = [
        {"module": "test", "chat_id": "a", "message_id": mid} for mid in ("1", "2")
    ]
    assert not store.unstar("unknown", "test", "a", "1")
    assert not store.unstar("user", "test", "a", "3")
    assert store.unstar("user", "test", "a", "1")
    assert [item["message_id"] for item in store._users["user"]] == ["2"]


def test_statistics_inclusive_range(hass: HomeAssistant) -> None:
    stats = MessageStats(hass)
    stats._days = {
        day: {"chat": {"in": 2, "out": 1}}
        for day in ("2025-01-01", "2025-01-02", "2025-01-03")
    }
    assert list(stats.days("2025-01-03")) == ["2025-01-03"]
    assert stats.totals("2025-01-02", "2025-01-02") == {"in": 2, "out": 1}


def test_statistics_ignore_unidentified_chats(hass: HomeAssistant) -> None:
    stats = MessageStats(hass)
    stats._loaded = True
    stats.configure(True, 0)
    stats.observe({"type": "message", "message": {"id": "a"}})
    assert stats.days() == {}


@pytest.mark.parametrize(
    "broken",
    [
        None,
        {"started": "invalid", "participants": []},
        {"started": 1, "participants": [None]},
        {"started": 1, "participants": [{}]},
        {"started": 1, "ended": "invalid", "participants": []},
        {"started": 1, "talk_s": "invalid", "participants": []},
    ],
)
async def test_call_log_keeps_valid_records(
    hass: HomeAssistant, broken: object
) -> None:
    """A damaged row must not block setup or the participant visibility check."""
    log = CallLog(hass)
    valid = {"id": "ok", "started": 2, "participants": [{"id": "desk"}]}
    await log._store.async_save({"records": [broken, valid]})
    log.configure(True, 0, "own")
    await log.async_load()
    assert log.records("desk", None, False) == [valid]
    assert log.records(None, None, True) == [valid]


@pytest.mark.parametrize("data", [["bad"], {"records": 42}])
async def test_call_log_invalid_container(hass: HomeAssistant, data: object) -> None:
    """A damaged store can be opened even with retention enabled."""
    log = CallLog(hass)
    log._store = Mock(async_load=AsyncMock(return_value=data))
    await log.async_load()
    assert log.records(None, None, True) == []
