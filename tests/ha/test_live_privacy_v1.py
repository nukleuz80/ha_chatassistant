"""Privacy, URL masking, encrypted storage and endpoint hardening tests (v2.35.0)."""
from __future__ import annotations

import logging
from ssl import SSLCertVerificationError
from typing import Any
from urllib.parse import urlsplit

from aiohttp import ClientConnectorCertificateError, ClientConnectorError
from aiohttp.client_reqrep import ConnectionKey
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
)
from test_live_friends import _other_user_card
from test_live_transcripts import DOMAIN, _card

from custom_components.chatassistant.friends import FriendStore, encode_invite
from custom_components.chatassistant.privacy import (
    ENC_PREFIX,
    mask_host,
    mask_url,
    redact_sensitive_text,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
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

    ipv6_url = "https://[2001:db8::7]:8123/private-path"
    assert redact_sensitive_text(f"Invalid response from {ipv6_url}") == (
        f"Invalid response from {mask_url(ipv6_url)}"
    )


def test_redact_idna_host_keeps_unrelated_names() -> None:
    """The known host matches across IDNA spellings within display text."""
    url = "https://xn--bcher-kva.example"
    assert redact_sensitive_text("Gerät (BU\u0308CHER.example.)", url=url) == (
        "Gerät ([redacted])"
    )
    assert redact_sensitive_text("Lautsprecher (wohnzimmer.example)", url=url) == (
        "Lautsprecher (wohnzimmer.example)"
    )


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
    legacy_url = "https://legacy-friend.example"
    legacy_raw = {
        "friends": [{**raw["friends"][0], "url": legacy_url, "name": legacy_url}],
        "invites": [],
    }
    await store2._store.async_save(legacy_raw)
    store3 = FriendStore(hass)
    await store3.async_load()
    assert store3.friends[friend.friend_id].url == legacy_url
    stored = store3._data()["friends"][0]
    assert stored["name"] == "Freund"
    assert stored["url"].startswith(ENC_PREFIX)


@pytest.mark.parametrize(
    ("secret_url", "provider", "name_host"),
    [
        (
            "https://geheim-freund.ui.nabu.casa",
            "nabu_casa",
            "GEHEIM-FREUND.UI.NABU.CASA",
        ),
        ("https://geheim-freund.example:8123/ha", "custom", "GEHEIM-FREUND.EXAMPLE"),
        ("https://bücher.example", "custom", "XN--BCHER-KVA.EXAMPLE"),
        ("https://[2001:4860::7]", "custom", "[2001:4860:0:0:0:0:0:0007]"),
    ],
    ids=["nabu-casa", "custom", "idna", "ipv6"],
)
async def test_urls_never_leak_in_sensors_ws_logs_or_signals(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
    aioclient_mock: Any,
    caplog: pytest.LogCaptureFixture,
    secret_url: str,
    provider: str,
    name_host: str,
) -> None:
    """Cleartext URLs stay out of states, WS lists, non-admin users, routine signals and logs."""
    host = urlsplit(secret_url).hostname
    assert host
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
    code = encode_invite(secret_url, "t" * 40, f"Kontakt {secret_url}")
    acc = await admin_card.cmd("chatassistant/friends/accept", code=code, shared=True)
    assert acc["success"], acc
    assert "url" not in acc["result"]["friend"]
    assert acc["result"]["friend"]["provider"] == provider
    friend_id = acc["result"]["friend"]["friend_id"]

    updated = await admin_card.cmd(
        "chatassistant/friends/update", friend_id=friend_id, name=name_host
    )
    assert updated["success"]
    assert updated["result"]["friend"]["name"] == "Freund"

    friends_res = await admin_card.cmd("chatassistant/friends/list")
    assert friends_res["success"]
    assert friends_res["result"]["friends"][0]["name"] == "Freund"
    assert "url" not in friends_res["result"]["friends"][0]
    assert secret_url not in str(friends_res)
    assert host not in str(friends_res).lower()
    assert name_host.lower() not in str(friends_res).lower()

    # Station states and sensor attributes must not expose remote_url
    await admin_card.drain()
    stations = admin_card.of("stations_updated")[-1]["stations"]
    assert all("remote_url" not in st for st in stations)
    assert host not in str(stations).lower()
    online_sensor = hass.states.get("sensor.chatassistant_hub_online_stations") or next(
        s for s in hass.states.async_all("sensor") if s.entity_id.endswith("_online_stations") or "stations" in s.attributes
    )
    assert host not in str(online_sensor.attributes).lower()
    await hass.async_block_till_done()
    friend_sensor_id = er.async_get(hass).async_get_entity_id(
        "binary_sensor", DOMAIN, f"{entry.entry_id}_friend_{friend_id}"
    )
    assert friend_sensor_id is not None
    friend_sensor = hass.states.get(friend_sensor_id)
    assert friend_sensor is not None
    assert host not in str(friend_sensor.attributes).lower()

    # Friend signals must not send sender_nabu_url, and HTTP errors must mask URL
    aioclient_mock.clear_requests()
    aioclient_mock.mock_calls.clear()
    aioclient_mock.post(f"{secret_url}/api/chatassistant/remote_signal", status=500)
    manager = hass.data[DOMAIN]["session_manager"]
    caplog.clear()
    with caplog.at_level(logging.WARNING):
        await manager.async_send_to_remote("call_offer", {"session_id": "s1"}, target_url=secret_url)
    assert aioclient_mock.mock_calls
    sent_body = aioclient_mock.mock_calls[-1][2]
    assert "sender_nabu_url" not in sent_body
    assert host not in caplog.text.lower()
    assert f"[{provider}#" in caplog.text

    events = async_capture_events(hass, f"{DOMAIN}_call_event")
    friend = manager.friends.friends[friend_id]
    result = await manager.async_handle_remote_signal(
        {"action": "call_offer", "session_id": "s2", "caller_name": secret_url},
        friend,
    )
    assert result["status"] == "ringing"
    await hass.async_block_till_done()
    assert events[-1].data["caller_name"] == "Freund (Remote)"
    assert host not in str(events[-1].data).lower()
    await manager.async_handle_remote_signal(
        {"action": "call_end", "session_id": "s2"}, friend
    )

    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


@pytest.mark.parametrize("tls", [False, True], ids=["tcp", "tls-certificate"])
async def test_friend_connector_errors_hide_hosts(
    hass: HomeAssistant,
    hass_ws_client: Any,
    aioclient_mock: Any,
    caplog: pytest.LogCaptureFixture,
    tls: bool,
) -> None:
    """Both invite and signaling hide hosts in OS and quoted certificate errors."""
    host = "private-friend.example"
    secret_url = f"https://{host}"
    resolved_ip = "192.0.2.7"
    certificate_host = "unexpected-peer.example"
    connection = ConnectionKey(host, 443, True, True, None, None, None)
    if tls:
        error = ClientConnectorCertificateError(
            connection,
            SSLCertVerificationError(
                1, f"Hostname mismatch: '{host}' instead of '{certificate_host}'"
            ),
        )
    else:
        error = ClientConnectorError(
            connection, OSError(111, f"Connect call failed ('{resolved_ip}', 443)")
        )
    aioclient_mock.post(f"{secret_url}/api/chatassistant/remote_signal", exc=error)
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(
        domain=DOMAIN,
        options={"ai_summary": False, "my_nabu_url": "https://my-home.example"},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    card = await _card(hass_ws_client, "st_admin", "Tablet")
    invite = encode_invite(secret_url, "t" * 40, "Testkontakt")
    result = await card.cmd("chatassistant/friends/accept", code=invite, shared=True)
    assert result["error"]["code"] == ("friend_certificate" if tls else "unreachable")
    assert host not in str(result)

    manager = hass.data[DOMAIN]["session_manager"]
    manager.friends.add("Testkontakt", secret_url, "s" * 40, None)
    with caplog.at_level(logging.DEBUG, logger=f"custom_components.{DOMAIN}"):
        await manager._async_ping_friends()
    assert "Friend invite could not be redeemed:" in caplog.text
    assert "Failed to send remote signal 'ping'" in caplog.text
    assert host not in caplog.text
    assert resolved_ip not in caplog.text
    assert certificate_host not in caplog.text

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
