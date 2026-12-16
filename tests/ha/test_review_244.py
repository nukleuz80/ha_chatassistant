from __future__ import annotations

import time
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from custom_components.chatassistant.archive import MessageArchive
from custom_components.chatassistant.messenger.base import STATUS_CONNECTED
from custom_components.chatassistant.messenger.signal_cli import SignalModule
from homeassistant.core import HomeAssistant

CONTACT = "22222222-2222-2222-2222-222222222222"


@pytest.fixture
def signal(hass: HomeAssistant) -> SignalModule:
    hub = MagicMock()
    hub.is_deleted.return_value = False
    module = SignalModule(hass, hub, "http://signal.invalid", "+15550000001")
    module.account = "+15550000001"
    module.status = STATUS_CONNECTED
    return module


@pytest.mark.parametrize("field", ["view_once", "ephemeral"])
@pytest.mark.xfail(strict=True, reason="#246")
async def test_signal_archive_flags(signal: SignalModule, field: str) -> None:
    """Preserve privacy flags on the way from Signal to the archive."""
    stamp = int(time.time() * 1000)
    data = {"viewOnce": True} if field == "view_once" else {"expiresInSeconds": 60}
    with patch.object(signal, "_save"):
        signal._handle_data(
            {"message": "Test", "timestamp": stamp, **data},
            {"timestamp": stamp},
            f"u:{CONTACT}",
            "",
            CONTACT,
        )
    message = signal._hub.emit.call_args.args[0]["message"]
    assert message.get(field)


@pytest.mark.parametrize("field", ["contacts", "avatar"])
@pytest.mark.xfail(strict=True, reason="#248")
async def test_signal_refresh(signal: SignalModule, field: str) -> None:
    """A second directory snapshot revokes obsolete contact and avatar entries."""
    contact = {"uuid": CONTACT, "name": "Test", "profile": {"has_avatar": True}}
    changed = {"uuid": CONTACT, "blocked": True, "profile": {"has_avatar": False}}
    request = AsyncMock(side_effect=[[contact], [], [changed], []])
    with patch.object(signal._client, "request", request):
        await signal._refresh_directory()
        assert await signal.async_list_contacts()
        assert signal._chat_dict(f"u:{CONTACT}")["avatar_id"]
        await signal._refresh_directory()
    if field == "contacts":
        assert await signal.async_list_contacts() == []
    else:
        assert not signal._chat_dict(f"u:{CONTACT}")["avatar_id"]


@pytest.mark.parametrize("lookup", ["ids", "chats"])
async def test_archive_expiry(hass: HomeAssistant, lookup: str) -> None:
    """Respect expiry even before a normal history read triggers cleanup."""
    archive = MessageArchive(hass)
    archive.configure(True)
    now = int(time.time())
    assert (
        await archive.async_record(
            {
                "module": "whatsapp",
                "chat_id": "test",
                "id": "1",
                "ts": now,
                "text": "Test",
                "poll": {"question": "Test?"},
                "ephemeral": {"seconds": 60, "expires_at": now + 60},
            }
        )
        == 1
    )
    with patch("custom_components.chatassistant.archive.time") as clock:
        clock.time.return_value = now + 61
        if lookup == "ids":
            assert not await archive.async_get_messages_by_ids(
                "whatsapp", "test", ["1"]
            )
        else:
            assert not await archive.async_list_chats("whatsapp")


async def test_deleted_poll(hass: HomeAssistant) -> None:
    """A deletion marker must contain no poll content."""
    archive = MessageArchive(hass)
    archive.configure(True)
    assert (
        await archive.async_record(
            {
                "module": "telegram",
                "chat_id": "42",
                "id": "1",
                "ts": int(time.time()),
                "poll": {"question": "Test?"},
            }
        )
        == 1
    )
    await archive.async_delete("telegram", "42", "1", [])
    rows = await archive.async_get_messages("telegram", "42")
    assert len(rows) == 1 and rows[0]["deleted"]
    assert "poll" not in rows[0]

    def simulate_legacy_deletion() -> None:
        with archive._lock, archive._connect() as conn:
            row = conn.execute("SELECT poll_json FROM messages").fetchone()
            assert row["poll_json"] is None
            conn.execute(
                "UPDATE messages SET poll_json = ?", ('{"question":"Test?"}',)
            )

    await hass.async_add_executor_job(simulate_legacy_deletion)
    rows = await archive.async_get_messages("telegram", "42")
    assert "poll" not in rows[0]


@pytest.mark.xfail(strict=True, reason="#247")
async def test_poll_lookup(hass: HomeAssistant) -> None:
    """Read an archived poll without a live gateway."""
    archive = MessageArchive(hass)
    archive.configure(True)
    poll = {"question": "Test?"}
    assert (
        await archive.async_record(
            {
                "module": "whatsapp",
                "chat_id": "test",
                "id": "1",
                "ts": int(time.time()),
                "poll": poll,
            }
        )
        == 1
    )
    assert await archive.async_get_poll("whatsapp", "test", "1") == poll


async def test_poll_update_during_backup(hass: HomeAssistant) -> None:
    """Persist votes received during the backup write pause."""
    archive = MessageArchive(hass)
    archive.configure(True)
    poll = {"question": "Test?", "total_votes": 0}
    assert (
        await archive.async_record(
            {
                "module": "telegram",
                "chat_id": "42",
                "id": "1",
                "ts": int(time.time()),
                "poll": poll,
            }
        )
        == 1
    )
    updated = {**poll, "total_votes": 1}
    await archive.async_begin_backup()
    try:
        await archive.async_update_poll("telegram", "42", "1", updated)
        rows = await archive.async_get_messages("telegram", "42")
        assert rows[0]["poll"] == poll
        updated["total_votes"] = 2
    finally:
        await archive.async_end_backup()
    rows = await archive.async_get_messages("telegram", "42")
    assert rows[0]["poll"] == {**poll, "total_votes": 1}
