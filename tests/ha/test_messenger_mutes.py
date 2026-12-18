"""Messenger access and per-user chat mutes (#324)."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any
from unittest.mock import AsyncMock

import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed
from test_live_mutes_conf import _setup
from test_live_transcripts import DOMAIN, Card

from homeassistant.auth.const import GROUP_ID_ADMIN
from homeassistant.core import Event, HomeAssistant, callback


async def test_messenger_recipients(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
    freezer: Any,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Mutes affect notifications, while only admins can subscribe to messages."""
    # HA core traces entire WebSocket frames at DEBUG, including auth and payloads.
    caplog.set_level(logging.INFO, logger="homeassistant.components.websocket_api")
    await _setup(hass)
    hub = hass.data[DOMAIN]["messenger_hub"]
    chat = {"module": "whatsapp", "id": "room", "name": "Test"}
    module = AsyncMock(key="whatsapp", enabled=True, connected=True)
    module.async_list_chats.return_value = [chat]
    hub.modules["whatsapp"] = module

    user = await hass.auth.async_create_user("Test", group_ids=[GROUP_ID_ADMIN])
    refresh = await hass.auth.async_create_refresh_token(user, "https://example.test/")
    token = hass.auth.async_create_access_token(refresh)
    first = Card(await hass_ws_client(), "first")
    second = Card(await hass_ws_client(access_token=token), "second")
    reader = Card(
        await hass_ws_client(access_token=hass_read_only_access_token), "read"
    )
    subscribe = "chatassistant/messenger/subscribe"
    denied = await reader.cmd(subscribe)
    assert not denied["success"] and denied["error"]["code"] == "unauthorized"
    for card in (first, second):
        assert (await card.cmd(subscribe))["success"]

    async def mute(card: Card, duration: str) -> None:
        result = await card.cmd(
            "chatassistant/mutes/set",
            kind="chats",
            target="whatsapp:room",
            duration=duration,
        )
        assert result["success"]

    async def check(card: Card, muted: bool) -> None:
        result = await card.cmd("chatassistant/messenger/chats")
        (row,) = result["result"]["chats"]
        assert row["ca_muted"] is muted
        assert row["muted"] is muted

    await mute(first, "8h")
    await check(first, True)
    await check(second, False)

    marker = "private-test-payload-324"
    leaks: list[str] = []

    @callback
    def observe(event: Event) -> None:
        if marker in repr(event.data):
            leaks.append(event.event_type)

    unsubscribe = hass.bus.async_listen("*", observe)
    try:
        for mid, payload in (
            ("text", {"text": marker}),
            ("file", {"media": "document", "file": {"name": marker}}),
            (
                "poll",
                {
                    "poll": {
                        "question": marker,
                        "options": [{"text": "A"}, {"text": "B"}],
                    }
                },
            ),
        ):
            hub.emit(
                {
                    "type": "message",
                    "module": "whatsapp",
                    "message": {"chat_id": "room", "id": mid, **payload},
                }
            )
        await hass.async_block_till_done()
        for card in (first, second, reader):
            await card.drain()
            ids = [
                e["message"]["id"] for e in card.events if e.get("type") == "message"
            ]
            assert ids == ([] if card is reader else ["text", "file", "poll"])
        assert not leaks
        assert marker not in caplog.text
    finally:
        unsubscribe()

    await mute(second, "always")
    freezer.tick(timedelta(hours=8, seconds=1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    await check(first, False)
    await check(second, True)
    await mute(second, "off")
    await check(second, False)
