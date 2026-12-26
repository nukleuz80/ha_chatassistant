"""Unit tests for F12 per-user starred messages store and WebSocket commands."""
from __future__ import annotations

from datetime import timedelta
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from custom_components.chatassistant.const import DOMAIN
from custom_components.chatassistant.runtime_data import ChatAssistantRuntimeData
from custom_components.chatassistant.starred import (
    MAX_STARRED_PER_USER,
    StarredStore,
    async_setup_starred_lifecycle,
    starred_store,
)
from custom_components.chatassistant.websocket_messenger import (
    _annotate_starred,
    ws_star,
    ws_starred_list,
    ws_unstar,
)
from homeassistant.config_entries import ConfigEntryState


@pytest.mark.asyncio
async def test_starred_store_isolation_limit_and_cleanup() -> None:
    """Test save/load, per-user isolation, 2000 limit, delete/chat/user/retention cleanup."""
    hass = MagicMock()
    hass.data = {DOMAIN: {}}
    store = StarredStore(hass)
    store._store.async_load = AsyncMock(  # type: ignore[method-assign]
        return_value={
            "users": {
                "user-a": [
                    {
                        "module": "matrix",
                        "chat_id": "!r1",
                        "message_id": "$m1",
                        "starred_at": 100.0,
                        "text": "Saved",
                    },
                    "corrupt-entry",
                ]
            }
        }
    )
    store._store.async_delay_save = MagicMock()  # type: ignore[method-assign]
    await store.async_load()
    assert len(store.list_starred("user-a")["items"]) == 1
    # User B cannot see User A's stars
    assert store.list_starred("user-b")["total"] == 0

    # 2000 limit per user drops oldest
    for i in range(MAX_STARRED_PER_USER + 10):
        store.star("user-a", module="telegram", chat_id="123", message_id=str(i), text=f"m{i}")
    assert store.list_starred("user-a")["total"] == MAX_STARRED_PER_USER

    # Deleting a message removes stars across users
    store.star("user-b", module="whatsapp", chat_id="1555@c.us", message_id="true_1555@c.us_ABC")
    assert store.remove_message("whatsapp", "1555@c.us", "true_1555@c.us_ABC") == 1
    assert store.list_starred("user-b")["total"] == 0

    # Removing a chat and removing a user
    store.star("user-b", module="discord", chat_id="c1", message_id="1")
    assert store.remove_chat("discord", "c1") == 1
    store.star("user-b", module="discord", chat_id="c2", message_id="2")
    assert store.remove_user("user-b") == 1

    # Retention pruning
    store._users["user-c"] = [
        {"module": "matrix", "chat_id": "!r", "message_id": "$old", "starred_at": 1.0}
    ]
    assert store.prune_retention(30, now=time.time()) == 1


@pytest.mark.asyncio
async def test_starred_ws_commands_and_annotation() -> None:
    """Test ws_star, ws_unstar, ws_starred_list permissions and message annotation."""
    hass = MagicMock()
    hass.data = {DOMAIN: {}}
    hass.config_entries.async_entries.return_value = [
        SimpleNamespace(
            state=ConfigEntryState.LOADED,
            runtime_data=ChatAssistantRuntimeData(
                session_manager=MagicMock(),
                stt_bridge=MagicMock(),
                messenger_hub=MagicMock(),
                scheduled=MagicMock(),
                transcriber=MagicMock(),
            ),
        )
    ]
    from custom_components.chatassistant.starred import starred_store

    store = starred_store(hass)
    store._store.async_load = AsyncMock(return_value={})  # type: ignore[method-assign]
    store._store.async_delay_save = MagicMock()  # type: ignore[method-assign]

    conn_a = MagicMock()
    conn_a.user = SimpleNamespace(id="user-a")
    conn_b = MagicMock()
    conn_b.user = SimpleNamespace(id="user-b")
    conn_anon = MagicMock()
    conn_anon.user = None

    await ws_star.__wrapped__.__wrapped__(
        hass,
        conn_anon,
        {"id": 1, "type": "chatassistant/messenger/star", "module": "matrix", "chat_id": "!r", "message_id": "$1"},
    )
    conn_anon.send_error.assert_called_once()

    await ws_star.__wrapped__.__wrapped__(
        hass,
        conn_a,
        {
            "id": 2,
            "type": "chatassistant/messenger/star",
            "module": "matrix",
            "chat_id": "!r",
            "message_id": "$1",
            "text": "Important",
            "sender": "Alice",
        },
    )
    conn_a.send_result.assert_called_once()

    # User B sees 0 stars
    await ws_starred_list.__wrapped__.__wrapped__(
        hass,
        conn_b,
        {"id": 3, "type": "chatassistant/messenger/starred/list", "limit": 50, "offset": 0},
    )
    assert conn_b.send_result.call_args.args[1]["total"] == 0

    # User A sees 1 star and message gets annotated
    msgs = [{"id": "$1", "text": "Important"}, {"id": "$2", "text": "Other"}]
    await _annotate_starred(hass, "user-a", "matrix", "!r", msgs)
    assert msgs[0].get("starred") is True
    assert "starred" not in msgs[1]

    await ws_unstar.__wrapped__.__wrapped__(
        hass,
        conn_a,
        {"id": 4, "type": "chatassistant/messenger/unstar", "module": "matrix", "chat_id": "!r", "message_id": "$1"},
    )
    assert conn_a.send_result.call_args.args[1]["removed"] is True


@pytest.mark.asyncio
async def test_starred_lifecycle_retention_and_user_removed() -> None:
    """Test startup/daily retention pruning, user_removed event cleanup, and unload."""
    hass = MagicMock()
    hass.data = {DOMAIN: {}}
    hass.config_entries.async_entries.return_value = [
        SimpleNamespace(
            state=ConfigEntryState.LOADED,
            runtime_data=ChatAssistantRuntimeData(
                session_manager=MagicMock(),
                stt_bridge=MagicMock(),
                messenger_hub=MagicMock(),
                scheduled=MagicMock(),
                transcriber=MagicMock(),
            ),
        )
    ]
    listeners: dict[str, list] = {}
    unsub_calls: list[str] = []

    def fake_listen(event_type: str, cb):
        listeners.setdefault(event_type, []).append(cb)
        return lambda: unsub_calls.append(f"bus:{event_type}")

    hass.bus.async_listen = fake_listen

    store = starred_store(hass)
    old_ts = 100.0
    fresh_ts = time.time()
    store._store.async_load = AsyncMock(  # type: ignore[method-assign]
        return_value={
            "users": {
                "user-old": [
                    {"module": "matrix", "chat_id": "!r", "message_id": "$old", "starred_at": old_ts}
                ],
                "user-keep": [
                    {"module": "matrix", "chat_id": "!r", "message_id": "$new", "starred_at": fresh_ts}
                ],
            }
        }
    )
    store._store.async_delay_save = MagicMock()  # type: ignore[method-assign]

    on_unload: list = []
    entry = MagicMock()
    entry.async_on_unload = lambda fn: on_unload.append(fn)

    scheduled_cbs: list = []

    def fake_track(_hass, cb, interval):
        assert interval == timedelta(days=1)
        scheduled_cbs.append(cb)
        return lambda: unsub_calls.append("timer")

    with patch("custom_components.chatassistant.starred.async_track_time_interval", side_effect=fake_track):
        await async_setup_starred_lifecycle(hass, entry, 30)

    # Expired item pruned on startup; fresh item kept
    assert store.list_starred("user-old")["total"] == 0
    assert store.list_starred("user-keep")["total"] == 1
    assert len(scheduled_cbs) == 1
    assert len(on_unload) == 3

    # Daily timer also prunes
    store._users["user-keep"][0]["starred_at"] = 1.0
    await scheduled_cbs[0](None)
    assert store.list_starred("user-keep")["total"] == 0

    # user_removed cleans up all stars of that user
    store.star("user-gone", module="telegram", chat_id="1", message_id="9", text="hi")
    assert store.list_starred("user-gone")["total"] == 1
    await listeners["user_removed"][0](SimpleNamespace(data={"user_id": "user-gone"}))
    assert store.list_starred("user-gone")["total"] == 0

    assert on_unload[0] == store.async_flush
    for unsub in on_unload[1:]:
        unsub()
    assert unsub_calls == ["timer", "bus:user_removed"]
