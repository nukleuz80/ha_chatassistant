"""PIN-encrypted CAF2 friend invites and CAF1 backwards compatibility (v2.35.1)."""
from __future__ import annotations

import base64
from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_live_transcripts import DOMAIN, _card

from custom_components.chatassistant.friends import (
    InvitePinError,
    decode_invite,
    encode_invite,
    encode_invite_v2,
)
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component


def test_caf2_hides_url_and_requires_pin() -> None:
    """CAF2 invite code contains no readable URL and requires the matching PIN."""
    secret_url = "https://geheim123.ui.nabu.casa"
    pin = "482913"
    code = encode_invite_v2(secret_url, "t" * 40, "Alex", pin)
    assert code.startswith("CAF2.")
    body = code.removeprefix("CAF2.")
    raw_bytes = base64.urlsafe_b64decode(body + "=" * (-len(body) % 4))
    assert b"geheim123" not in raw_bytes
    assert b"nabu.casa" not in raw_bytes

    with pytest.raises(InvitePinError, match="pin_required"):
        decode_invite(code)
    with pytest.raises(InvitePinError, match="invalid_pin"):
        decode_invite(code, pin="000000")

    decoded = decode_invite(code, pin=pin)
    assert decoded == {"url": secret_url, "token": "t" * 40, "name": "Alex"}

    # Legacy CAF1 remains supported without PIN
    legacy = encode_invite(secret_url, "t" * 40, "Alt")
    assert legacy.startswith("CAF1.")
    assert decode_invite(legacy) == {"url": secret_url, "token": "t" * 40, "name": "Alt"}


async def test_ws_caf2_invite_accept_and_pin_errors(
    hass: HomeAssistant, hass_ws_client: Any, aioclient_mock: Any
) -> None:
    """WS invite creates CAF2+PIN and WS accept enforces PIN while keeping CAF1 working."""
    partner_url = "https://partner-caf2.ui.nabu.casa"
    aioclient_mock.post(
        f"{partner_url}/api/chatassistant/remote_signal",
        json={"status": "ok", "secret": "s" * 40},
    )
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={"ai_summary": False, "my_nabu_url": "https://me.ui.nabu.casa"},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    card = await _card(hass_ws_client, "st_a", "Tablet")
    inv = await card.cmd("chatassistant/friends/invite", shared=False)
    assert inv["success"]
    assert inv["result"]["code"].startswith("CAF2.")
    assert len(inv["result"]["pin"]) == 12
    assert "me.ui.nabu.casa" not in inv["result"]["qr"]

    code = encode_invite_v2(partner_url, "t" * 40, "Oma", "654321")
    no_pin = await card.cmd("chatassistant/friends/accept", code=code)
    assert no_pin["error"]["code"] == "pin_required"
    wrong_pin = await card.cmd("chatassistant/friends/accept", code=code, pin="111111")
    assert wrong_pin["error"]["code"] == "invalid_pin"

    ok = await card.cmd("chatassistant/friends/accept", code=code, pin="654321", shared=True)
    assert ok["success"], ok
    assert ok["result"]["friend"]["name"] == "Oma"
    assert "url" not in ok["result"]["friend"]

    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
