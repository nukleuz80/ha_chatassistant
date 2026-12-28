"""Unit tests for utility modules, Store edge cases, quiet hours, and privacy."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from cryptography.fernet import Fernet
from custom_components.chatassistant.addresses import _in_tailnet, _kind_of
from custom_components.chatassistant.archive import MessageArchive, message_timestamp
from custom_components.chatassistant.call_log import CallLog
from custom_components.chatassistant.error_text import async_error_text
from custom_components.chatassistant.message_stats import MessageStats
from custom_components.chatassistant.mute_store import UserMuteStore, mute_until
from custom_components.chatassistant.phonebook import normalize, parse_vcards
from custom_components.chatassistant.privacy import (
    UrlCipher,
    mask_host,
    mask_url,
    redact_sensitive_text,
    url_provider,
)
from custom_components.chatassistant.quiet import (
    DURATION_1H,
    DURATION_8H,
    DURATION_ALWAYS,
    DURATION_MORNING,
    QuietStore,
    quiet_until,
)
from custom_components.chatassistant.scheduled import ScheduledMessages
from custom_components.chatassistant.snapshots import (
    clear_snapshots,
    delete_snapshot,
    prune_snapshots,
    save_snapshot,
    snapshot_path,
)
import pytest

from homeassistant.exceptions import HomeAssistantError


def test_privacy_redaction_and_cipher() -> None:
    """Test URL/host/header/invite redaction and UrlCipher encryption edge cases."""
    assert url_provider("https://abc.ui.nabu.casa") == "nabu_casa"
    assert url_provider("https://node.ts.net") == "tailscale"
    assert url_provider("http://192.168.1.5:8123") == "local"
    assert url_provider("https://home.duckdns.org") == "duckdns"

    assert mask_host("127.0.0.1") == "[local]"
    assert mask_host("") == ""
    assert mask_url("") == ""
    assert mask_url("https://abc.ui.nabu.casa").startswith("[nabu_casa#")

    redacted = redact_sensitive_text(
        "X-ChatAssistant-Key: tok123 CAF2.abcdefghijk https://secret.example.org/path",
        url="https://secret.example.org",
    )
    assert "tok123" not in redacted
    assert "CAF2." not in redacted
    assert "secret.example.org" not in redacted
    assert (
        redact_sensitive_text("Cannot connect to host 10.0.0.5:8123 ssl:True")
        == "Cannot connect to host [redacted]"
    )

    cipher = UrlCipher(MagicMock())
    cipher._fernet = Fernet(Fernet.generate_key())
    enc = cipher.encrypt("https://ha.example.org")
    assert enc.startswith("enc:v1:")
    assert cipher.decrypt(enc) == "https://ha.example.org"
    assert cipher.decrypt("https://legacy.example.org") == "https://legacy.example.org"
    assert cipher.decrypt("enc:v1:invalid-token") == ""


@pytest.mark.asyncio
async def test_quiet_store_midnight_and_corrupt_data() -> None:
    """Test quiet_until durations across midnight and QuietStore corrupt load."""
    night = datetime(2026, 12, 13, 23, 30, tzinfo=UTC)
    assert quiet_until(DURATION_1H, night) == (night + timedelta(hours=1)).timestamp()
    assert quiet_until(DURATION_8H, night) == (night + timedelta(hours=8)).timestamp()
    assert quiet_until(DURATION_ALWAYS, night) is None
    morning_ts = quiet_until(DURATION_MORNING, night)
    assert morning_ts is not None and morning_ts > night.timestamp()

    with pytest.raises(ValueError):
        quiet_until(0, night)
    with pytest.raises(ValueError):
        quiet_until("invalid", night)

    hass = MagicMock()
    store = QuietStore(hass)
    store._store.async_load = AsyncMock(  # type: ignore[method-assign]
        return_value={
            "quiet": {"st1": None, "st2": "bad-type"},
            "stations": {"st1": {"name": "Kitchen", "seen": 9_999_999_999.0}, "bad": "not-a-dict"},
        }
    )
    store._store.async_save = AsyncMock()  # type: ignore[method-assign]
    await store.async_load()
    assert "st1" in store.quiet
    assert "st2" not in store.quiet
    assert "bad" not in store.stations


@pytest.mark.asyncio
async def test_message_stats_dedup_and_prune() -> None:
    """Test MessageStats deduplication and retention pruning."""
    hass = MagicMock()
    stats = MessageStats(hass)
    stats._store.async_load = AsyncMock(  # type: ignore[method-assign]
        return_value={"days": {"2000-01-01": {"matrix|!r": {"in": 1, "out": 0}}}}
    )
    stats._store.async_delay_save = MagicMock()  # type: ignore[method-assign]
    stats.retention_days = 30
    await stats.async_load()
    assert "2000-01-01" not in stats._days

    stats.configure(True, 30)
    ev = {
        "type": "message",
        "module": "matrix",
        "chat": {"id": "!r", "name": "Room"},
        "message": {"id": "$1", "chat_id": "!r", "out": False, "ts": datetime.now(UTC).isoformat()},
    }
    stats.observe(ev)
    stats.observe(ev)
    day = next(iter(stats._days))
    assert stats._days[day]["matrix|!r"]["in"] == 1
    await stats.async_clear()
    assert stats._days == {}


def test_snapshots_lifecycle_and_path_traversal(tmp_path: Path) -> None:
    """Test snapshot save, path traversal protection, prune, delete, and clear."""
    hass = MagicMock()
    hass.config.path = lambda *parts: str(tmp_path.joinpath(*parts))

    assert snapshot_path(hass, "../escape.jpg") is None
    assert snapshot_path(hass, "sub/file.jpg") is None

    fname, path = save_snapshot(hass, b"jpeg-bytes")
    assert path.exists()
    assert delete_snapshot(hass, fname) is True
    assert delete_snapshot(hass, fname) is False

    _fname2, path2 = save_snapshot(hass, b"old-bytes")
    assert prune_snapshots(hass, retention_days=1, now=path2.stat().st_mtime + 200_000) == 1
    save_snapshot(hass, b"bytes-3")
    assert clear_snapshots(hass) >= 1


@pytest.mark.asyncio
async def test_archive_mute_call_log_phonebook_scheduled_and_helpers(tmp_path: Path) -> None:
    """Test archive timestamps, mute store migration, call log, phonebook, addresses, error_text."""
    assert message_timestamp(1_700_000_000) == 1_700_000_000.0
    assert message_timestamp("2026-12-01T12:00:00+00:00") > 0
    assert message_timestamp("invalid") == 0.0

    hass = MagicMock()
    hass.config.path = lambda *parts: str(tmp_path.joinpath(*parts))
    arch = MessageArchive(hass)
    assert arch._hass is hass

    mutes = UserMuteStore(hass)
    mutes._store.async_load = AsyncMock(return_value=None)  # type: ignore[method-assign]
    await mutes.async_load()
    assert mutes.is_muted("user-1", "chats", "any") is False
    assert mute_until("8h") is not None

    clog = CallLog(hass)
    clog._store.async_load = AsyncMock(return_value={"entries": ["bad", {"id": "1"}]})  # type: ignore[method-assign]
    await clog.async_load()

    assert normalize("0170 12345") == "017012345"
    contacts = parse_vcards("BEGIN:VCARD\nFN:Alice\nTEL:+15550000001\nEND:VCARD\n")
    assert len(contacts) == 1
    assert contacts[0].name == "Alice"

    assert _kind_of("https://abc.ui.nabu.casa") == "nabu_casa"
    assert _in_tailnet("100.64.0.1") is True

    sched = ScheduledMessages(hass, MagicMock())
    sched._store.async_load = AsyncMock(return_value={"items": "corrupt"})  # type: ignore[method-assign]
    with patch(
        "custom_components.chatassistant.scheduled.async_get_translations",
        AsyncMock(return_value={}),
    ):
        await sched.async_start()

    hass.config.language = "en"
    err = HomeAssistantError("plain_error")
    text = await async_error_text(hass, err)
    assert "plain_error" in text
