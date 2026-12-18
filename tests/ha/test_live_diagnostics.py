"""Anonymized diagnostics export for support/issue reports (v2.35.4)."""
from __future__ import annotations

import json
from typing import Any
from unittest.mock import Mock, patch

from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_live_transcripts import DOMAIN, Card

from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component


async def _setup(hass: HomeAssistant) -> MockConfigEntry:
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={
            "ai_summary": False,
            "remote_enabled": True,
            "remote_provider": "tailscale",
            "remote_url": "https://secret-friend.tail1234.ts.net",
            "my_nabu_url": "https://my-secret-home.ui.nabu.casa",
            "shared_secret": "supersecretpairingtokenvalue1234567890",
            "turn_server": "turn:my.turn.example:3478",
            "turn_secret": "turnsharedsecretvalue",
            "phone_host": "192.168.178.99",
            "phone_secret": "phonesecret123",
        },
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_diagnostics_requires_admin_and_scrubs_secrets(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: Any,
) -> None:
    """Diagnostics requires admin role and exports zero cleartext URLs or secrets."""
    entry = await _setup(hass)
    manager = hass.data[DOMAIN]["session_manager"]
    manager.friends.add(
        "Geheime Freundin",
        "https://hidden-friend-abc.ui.nabu.casa",
        "friend-secret-token-value-12345",
        None,
    )
    manager.friends.add(
        "private-friend.example",
        "https://private-friend.example:8123/ha",
        "custom-friend-secret-token-12345",
        None,
    )

    non_admin = Card(
        await hass_ws_client(hass, hass_read_only_access_token), "st_user"
    )
    denied = await non_admin.cmd("chatassistant/privacy/diagnostics")
    assert not denied["success"] and denied["error"]["code"] == "unauthorized"

    admin_ws = await hass_ws_client()
    await admin_ws.send_json({"id": 1, "type": "chatassistant/privacy/diagnostics"})
    msg = await admin_ws.receive_json()
    assert msg["success"], msg
    diag = msg["result"]

    assert diag["config_summary"]["remote_enabled"] is True
    assert diag["config_summary"]["remote_provider"] == "tailscale"
    assert diag["config_summary"]["ice_privacy_mode"] == "no_google"
    assert diag["config_summary"]["turn_auth_mode"] == "secret"
    assert diag["runtime_counts"]["friend_count"] == 2
    assert diag["runtime_counts"]["friends_by_provider"] == {"nabu_casa": 1, "custom": 1}

    serialized = json.dumps(diag)
    for forbidden in (
        "secret-friend",
        "tail1234.ts.net",
        "my-secret-home",
        "nabu.casa",
        "hidden-friend-abc",
        "private-friend.example",
        "supersecretpairingtoken",
        "turnsharedsecretvalue",
        "friend-secret-token",
        "192.168.178.99",
        "phonesecret123",
        "Geheime Freundin",
    ):
        assert forbidden not in serialized

    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_error_report(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: Any,
) -> None:
    """Only admins can collect the bounded, public projection of diagnostics."""
    entry = await _setup(hass)
    command = "chatassistant/error_report"
    user = Card(await hass_ws_client(hass, hass_read_only_access_token), "st_user")
    assert (await user.cmd(command))["error"]["code"] == "unauthorized"
    admin = Card(await hass_ws_client(), "st_admin")
    prefix = "custom_components.chatassistant"
    log = Mock()
    log.records.to_list.return_value = [
        {
            "name": name,
            "level": "ERROR",
            "source": ("/private/PrivateName.py", index),
            "message": [
                (
                    "PrivateName +49123456789 chat_id=99887766 privateMessage "
                    "https://private.example/?token=privateToken"
                )
            ],
            "exception": "TimeoutError: privateMessage",
            "count": 2,
        }
        for index, name in enumerate(
            [prefix + "_other", "other", prefix] + [prefix + ".websocket"] * 12
        )
    ]
    modules = entry.runtime_data.messenger_hub.modules
    with (
        patch.dict(hass.data, {"system_log": log}),
        patch.dict(modules, {"signal": Mock(status="connected"), "private": Mock()}),
    ):
        report = (await admin.cmd(command))["result"]
        again = (await admin.cmd(command))["result"]
    assert report["version"] and report["ha_version"]
    assert report["options"]["remote_enabled"] is True
    assert "phone" in report["modules"]
    assert report["modules"]["signal"] == {"enabled": True, "connected": True}
    with patch.dict(hass.data, {"system_log": None}):
        assert (await admin.cmd(command))["result"]["logs"] == []
    logs = report["logs"]
    assert [row["line"] for row in logs] == list(range(2, 12))
    assert logs[0]["category"] == "TimeoutError"
    assert logs[0]["chat_hash"] == logs[1]["chat_hash"]
    assert logs[0]["chat_hash"] != again["logs"][0]["chat_hash"]
    for value in ("private", "49123456789", "99887766", "secret", "https", "tail1234"):
        assert value not in json.dumps(report).lower()
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
