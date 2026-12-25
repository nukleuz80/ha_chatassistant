"""Tests for S-A1: clean messenger startup cancellation and unload."""

from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import AsyncMock

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.chatassistant.const import (
    CONF_MSG_WHATSAPP_ENABLED,
    CONF_WAHA_URL,
    DOMAIN,
)
from custom_components.chatassistant.messenger import MessengerHub
from custom_components.chatassistant.messenger.base import (
    STATUS_STOPPED,
    MessengerModule,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect


class _SlowMessenger(MessengerModule):
    key = "whatsapp"
    name = "WhatsApp"

    def __init__(self, started: asyncio.Event, gate: asyncio.Event) -> None:
        super().__init__()
        self._started = started
        self._gate = gate
        self.stop_calls = 0

    async def async_start(self) -> None:
        self._started.set()
        await self._gate.wait()

    async def async_stop(self) -> None:
        self.stop_calls += 1
        self.status = STATUS_STOPPED

    async def async_list_chats(self, limit: int) -> list[dict[str, Any]]:
        return []

    async def async_get_messages(
        self, chat_id: str, limit: int, before: int | str | None
    ) -> list[dict[str, Any]]:
        return []

    async def async_send_text(
        self, chat_id: str, text: str, reply_to: str | None = None
    ) -> dict[str, Any]:
        return {}

    async def async_get_media(
        self, chat_id: str, message_id: str
    ) -> tuple[bytes, str, str]:
        return b"", "application/octet-stream", "file"

    async def async_mark_read(self, chat_id: str) -> None:
        return None


async def test_unload_during_slow_messenger_start(hass: HomeAssistant) -> None:
    """Reload/unload while an adapter is still starting cancels tasks and calls stop()."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_MSG_WHATSAPP_ENABLED: True, CONF_WAHA_URL: "http://waha:3000"},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)

    hub = MessengerHub(hass)
    hub.async_load_deletions = AsyncMock()  # type: ignore[method-assign]

    started = asyncio.Event()
    gate = asyncio.Event()
    slow = _SlowMessenger(started, gate)

    events: list[dict[str, Any]] = []

    @callback
    def collect(event: dict[str, Any]) -> None:
        # Without @callback the events run in threads, in any order
        events.append(event)

    unsub = async_dispatcher_connect(hass, "chatassistant_messenger_event", collect)
    try:
        # Start slow module via hub internals
        hub.modules["whatsapp"] = slow
        task = entry.async_create_background_task(
            hass,
            hub._async_start_module(slow),
            name="chatassistant_messenger_whatsapp",
        )
        hub._start_tasks.add(task)
        task.add_done_callback(hub._start_tasks.discard)

        await asyncio.wait_for(started.wait(), timeout=2)
        assert len(hub._start_tasks) == 1

        # Unload / stop while still waiting on gate
        await hub.async_stop()
        assert slow.stop_calls == 1
        assert hub._start_tasks == set()
        assert hub.modules == {}
        assert task.done()
        assert events == []

        # Releasing the gate afterwards must not emit late events
        gate.set()
        await asyncio.sleep(0)
        assert events == []

        # Repeated start/stop cycles leave no dangling tasks
        for _ in range(3):
            await hub.async_start({}, entry=entry)
            await hub.async_stop()
            assert hub._start_tasks == set()
            assert hub.modules == {}
    finally:
        unsub()
