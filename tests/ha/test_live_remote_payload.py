"""Polled partner signals get the same checks as pushed ones (D2, 06.12.2026)."""
from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import AsyncMock

from test_live_mutes_conf import _setup
from test_live_transcripts import DOMAIN

from custom_components.chatassistant.remote_payload import sanitize_remote_payload
from homeassistant.core import HomeAssistant

BAD_SIGNAL = {
    "action": "call_offer",
    "caller_name": "X" * 500,
    "call_mode": "<script>",
    "remote_provider": "evil",
    "sender_nabu_url": "javascript:alert(1)",
    "image": "data:text/html;base64,AAAA",
    "text": "y" * 5000,
}


def test_sanitize_trims_and_drops_untrusted_fields() -> None:
    """Names and text are cut, unknown provider/URL dropped, bad image cleared."""
    clean = sanitize_remote_payload(BAD_SIGNAL)
    assert len(clean["caller_name"]) == 64
    assert clean["call_mode"] == "audio"
    assert "remote_provider" not in clean
    assert "sender_nabu_url" not in clean
    assert clean["image"] is None
    assert len(clean["text"]) == 2000
    ok = sanitize_remote_payload(
        {"remote_provider": "nabu_casa", "sender_nabu_url": "https://a.ui.nabu.casa"}
    )
    assert ok["sender_nabu_url"] == "https://a.ui.nabu.casa"


async def test_poll_loop_sanitizes_polled_signals(hass: HomeAssistant) -> None:
    """The asymmetric (CGNAT) poll loop checks every signal before handling it."""
    entry = await _setup(hass)
    manager = hass.data[DOMAIN]["session_manager"]
    manager.asymmetric_reverse = True
    manager.remote_enabled = True
    manager.remote_url = "https://partner.example"
    manager.async_send_to_remote = AsyncMock(return_value={"signals": [BAD_SIGNAL]})
    handled: list[dict[str, Any]] = []

    async def _handle(sig: dict[str, Any]) -> None:
        handled.append(sig)
        raise asyncio.CancelledError  # ends the loop after one signal

    manager.async_handle_remote_signal = _handle
    try:
        await manager._async_asymmetric_poll_loop()
        assert len(handled) == 1
        assert len(handled[0]["caller_name"]) == 64
        assert "remote_provider" not in handled[0]
        assert "sender_nabu_url" not in handled[0]
    finally:
        manager.asymmetric_reverse = False
        manager.remote_enabled = False
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
