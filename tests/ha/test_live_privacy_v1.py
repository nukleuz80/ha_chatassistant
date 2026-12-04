"""Privacy, URL masking, encrypted storage and endpoint hardening tests (v2.35.0)."""
from __future__ import annotations

import logging
from typing import Any

from custom_components.chatassistant.privacy import (
    ENC_PREFIX,
    mask_host,
    mask_url,
    redact_sensitive_text,
)
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_live_friends import _other_user_card
from test_live_transcripts import DOMAIN, _card

from custom_components.chatassistant.friends import FriendStore, encode_invite
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component


def test_mask_and_redact_helpers() -> None:
    """Nabu Casa, Cloudflare, Tailscale and invite codes never appear in cleartext."""
    nabu = "https://abc123secret.ui.nabu.casa"
    ts = "https://my-ha.tail9999.ts.net"
    ts_ip = "http://100.101.102.103:8123"
    cf = "https://ha.cloudflareaccess.com"

    assert mask_url(nabu).startswith("[nabu_casa#")
    assert "abc123secret" not in mask_url(nabu)
    assert mask_url(ts).startswith("[tailscale#")
    assert "tail9999" not in mask_url(ts)
    assert mask_url(ts_ip).startswith("[tailscale#")
    assert "100.101" not in mask_url(ts_ip)
    assert mask_url(cf).startswith("[cloudflare#")
    assert "my-ha.tail9999.ts.net" not in mask_host("my-ha.tail9999.ts.net")

    err_msg = (
        f"Cannot connect to host abc123secret.ui.nabu.casa:443 via {ts} or "
        f"100.64.12.34:8123; X-ChatAssistant-Key: supersecretkey123; "
        f"CAF1.abcdef1234567890"
    )
    redacted = redact_sensitive_text(err_msg)
    for leaked in ("abc123secret", "my-ha.tail9999", "100.64.12.34", "supersecretkey123", "CAF1."):
        assert leaked not in redacted, redacted


async def test_encrypted_friend_url_storage_and_migration(hass: HomeAssistant) -> None:
    """Saved friend URLs are encrypted on disk and legacy plaintext migrates automatically."""
    store = FriendStore(hass)
    await store.async_load()
    friend = store.add("Alex", "https://secret-friend.ui.nabu.casa", "x" * 40, None)
    assert friend.url == "https://secret-friend.ui.nabu.casa"
    raw = store._data()
    stored_url = raw["friends"][0]["url"]
    assert stored_url.startswith(ENC_PREFIX)
    assert "secret-friend" not in stored_url

    # Persist encrypted payload and reload in a fresh FriendStore instance
    await store._store.async_save(raw)
    store2 = FriendStore(hass)
    await store2.async_load()
    loaded = store2.friends[friend.friend_id]
    assert loaded.url == "https://secret-friend.ui.nabu.casa"

    # Legacy plaintext URL on disk is transparently migrated to encrypted storage
    legacy_raw = {"friends": [{**raw["friends"][0], "url": "https://legacy.ui.nabu.casa"}], "invites": []}
    await store2._store.async_save(legacy_raw)
    store3 = FriendStore(hass)
    await store3.async_load()
    assert store3.friends[friend.friend_id].url == "https://legacy.ui.nabu.casa"
    assert store3._data()["friends"][0]["url"].startswith(ENC_PREFIX)


async def test_urls_never_leak_in_sensors_ws_logs_or_signals(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
    aioclient_mock: Any,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Cleartext URLs stay out of states, WS lists, non-admin users, routine signals and logs."""
    secret_url = "https://geheim-freund.ui.nabu.casa"
    my_url = "https://mein-haus.ui.nabu.casa"
    aioclient_mock.post(
        f"{secret_url}/api/chatassistant/remote_signal",
        json={"status": "ok", "secret": "s" * 40},
    )

    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={"ai_summary": False, "my_nabu_url": my_url},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    admin_card = await _card(hass_ws_client, "st_admin", "Admin Tablet")
    user_card = await _other_user_card(
        hass, hass_ws_client, hass_read_only_access_token, "st_user"
    )

    # Non-admin must not receive my_nabu_url or access my_addresses
    reg_user = await user_card.cmd("chatassistant/register", station_id="st_user2", name="Gast")
    assert reg_user["result"]["my_nabu_url"] == ""
    addr_denied = await user_card.cmd("chatassistant/my_addresses")
    assert not addr_denied["success"] and addr_denied["error"]["code"] == "unauthorized"

    # Admin still receives my_addresses
    addr_ok = await admin_card.cmd("chatassistant/my_addresses")
    assert addr_ok["success"]

    # Add a friend and check public WS, stations and HA sensor attributes
    code = encode_invite(secret_url, "t" * 40, "Geheimer Freund")
    acc = await admin_card.cmd("chatassistant/friends/accept", code=code, shared=True)
    assert acc["success"], acc
    assert "url" not in acc["result"]["friend"]
    assert acc["result"]["friend"]["provider"] == "nabu_casa"

    friends_res = await admin_card.cmd("chatassistant/friends/list")
    assert "url" not in friends_res["result"]["friends"][0]

    # Station states and sensor attributes must not expose remote_url
    await admin_card.drain()
    stations = admin_card.of("stations_updated")[-1]["stations"]
    assert all("remote_url" not in st for st in stations)
    online_sensor = hass.states.get("sensor.chatassistant_hub_online_stations") or next(
        s for s in hass.states.async_all("sensor") if s.entity_id.endswith("_online_stations") or "stations" in s.attributes
    )
    assert "geheim-freund" not in str(online_sensor.attributes)

    # Friend signals must not send sender_nabu_url, and HTTP errors must mask URL
    aioclient_mock.clear_requests()
    aioclient_mock.mock_calls.clear()
    aioclient_mock.post(f"{secret_url}/api/chatassistant/remote_signal", status=500)
    manager = hass.data[DOMAIN]["session_manager"]
    with caplog.at_level(logging.WARNING):
        await manager.async_send_to_remote("call_offer", {"session_id": "s1"}, target_url=secret_url)
    assert aioclient_mock.mock_calls
    sent_body = aioclient_mock.mock_calls[-1][2]
    assert "sender_nabu_url" not in sent_body
    assert "geheim-freund" not in caplog.text
    assert "[nabu_casa#" in caplog.text

    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_remote_signal_rate_limit(
    hass: HomeAssistant, hass_client_no_auth: Any
) -> None:
    """Repeated unauthorized remote_signal requests trigger HTTP 429 rate limiting."""
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(domain=DOMAIN, data={}, options={}, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    http = await hass_client_no_auth()
    for _ in range(30):
        resp = await http.post(
            "/api/chatassistant/remote_signal",
            json={"action": "ping"},
            headers={"X-ChatAssistant-Key": "wrong" * 8},
        )
        assert resp.status == 401
        body = await resp.json()
        assert body["error"] == "unauthorized"

    limited = await http.post(
        "/api/chatassistant/remote_signal",
        json={"action": "ping"},
        headers={"X-ChatAssistant-Key": "wrong" * 8},
    )
    assert limited.status == 429

    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
