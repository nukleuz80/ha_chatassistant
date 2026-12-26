"""Tests for Bronze PR 4: test-before-configure, test-before-setup, appropriate-polling (#122)."""

from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.chatassistant import async_setup_entry
from custom_components.chatassistant.const import (
    CONF_REMOTE_ENABLED,
    CONF_REMOTE_NAME,
    CONF_REMOTE_PROVIDER,
    CONF_REMOTE_URL,
    CONF_SHARED_SECRET,
    CONF_TURN_SERVER,
    DOMAIN,
    REMOTE_PROVIDER_CUSTOM,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.setup import async_setup_component


async def test_setup_entry_raises_not_ready_on_storage_error(hass: HomeAssistant) -> None:
    """Local storage failures raise ConfigEntryNotReady with translated key."""
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(domain=DOMAIN, data={}, options={}, unique_id=DOMAIN)
    entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.chatassistant.call_log.CallLog.async_load",
            AsyncMock(side_effect=OSError("disk read failed")),
        ),
        pytest.raises(ConfigEntryNotReady) as err,
    ):
        await async_setup_entry(hass, entry)

    assert err.value.translation_domain == DOMAIN
    assert err.value.translation_key == "storage_not_ready"


async def test_setup_entry_survives_unreachable_messenger(hass: HomeAssistant) -> None:
    """Unreachable optional messenger gateways do not fail ConfigEntry setup."""
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(domain=DOMAIN, data={}, options={}, unique_id=DOMAIN)
    entry.add_to_hass(hass)

    with patch(
        "custom_components.chatassistant.messenger.MessengerHub.async_start",
        AsyncMock(side_effect=OSError("gateway unreachable")),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_remote_step_validates_url_and_turn_server(hass: HomeAssistant) -> None:
    """Remote options validate external URL and TURN URI syntax without network I/O."""
    entry = MockConfigEntry(domain=DOMAIN, data={}, options={}, unique_id=DOMAIN)
    entry.add_to_hass(hass)

    init_res = await hass.config_entries.options.async_init(entry.entry_id)
    form = await hass.config_entries.options.async_configure(
        init_res["flow_id"], {"next_step_id": "remote"}
    )
    base_remote = {
        CONF_REMOTE_ENABLED: True,
        CONF_REMOTE_PROVIDER: REMOTE_PROVIDER_CUSTOM,
        CONF_REMOTE_NAME: "Home",
        CONF_SHARED_SECRET: "",
        "own_addresses": {},
        "room": {},
        "cloudflare": {},
        "notify_bridges": {},
    }

    bad_url = await hass.config_entries.options.async_configure(
        form["flow_id"],
        {**base_remote, CONF_REMOTE_URL: "ftp://bad", "turn": {}},
    )
    assert bad_url["errors"] == {CONF_REMOTE_URL: "remote_invalid_url"}

    bad_turn = await hass.config_entries.options.async_configure(
        bad_url["flow_id"],
        {
            **base_remote,
            CONF_REMOTE_URL: "https://ha.example.com",
            "turn": {CONF_TURN_SERVER: "http://not-turn:3478"},
        },
    )
    assert bad_turn["errors"] == {"base": "turn_invalid_server"}

    ok = await hass.config_entries.options.async_configure(
        bad_turn["flow_id"],
        {
            **base_remote,
            CONF_REMOTE_URL: "https://ha.example.com",
            "turn": {CONF_TURN_SERVER: "turn:t.example:3478"},
        },
    )
    assert ok["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_REMOTE_URL] == "https://ha.example.com"
    assert entry.options[CONF_TURN_SERVER] == "turn:t.example:3478"


async def test_friend_ping_polling_interval_and_backoff(hass: HomeAssistant) -> None:
    """Friend reachability polls every 5 minutes and stops on unauthorized response."""
    from custom_components.chatassistant.friend_manager import FriendsMixin

    class _DummyManager(FriendsMixin):
        def __init__(self) -> None:
            self.hass = hass
            self._friends_loaded = False
            self._friend_ping_unsub = None
            self._stations: dict[str, object] = {}
            self._refused_friends: set[str] = set()
            self._async_post_remote = AsyncMock(side_effect=[None, {"status": "unauthorized"}])
            self.friends = MagicMock()
            self.friends.async_load = AsyncMock()
            self.friends.friends = {
                "f1": SimpleNamespace(
                    friend_id="f1",
                    station_id="friend_f1",
                    kind="ha",
                    name="F1",
                    url="https://f1.example",
                    secret="s1",
                    owner=None,
                ),
                "f2": SimpleNamespace(
                    friend_id="f2",
                    station_id="friend_f2",
                    kind="ha",
                    name="F2",
                    url="https://f2.example",
                    secret="s2",
                    owner=None,
                ),
            }

        def get_my_nabu_url(self) -> str:
            return "https://home.example"

        def broadcast_station_list(self) -> None:
            return None

    mgr = _DummyManager()
    with patch(
        "custom_components.chatassistant.friend_manager.async_track_time_interval"
    ) as track_mock:
        await mgr.async_setup_friends()
        await hass.async_block_till_done()

    assert track_mock.call_args.args[2] == timedelta(minutes=5)
    assert "f2" in mgr._refused_friends
    assert "f1" not in mgr._refused_friends


@pytest.mark.parametrize(
    ("address", "turn", "error"),
    [
        ("https://[bad", "", "remote_invalid_url"),
        ("https://:8123", "", "remote_invalid_url"),
        ("https://ha.example:65536", "", "remote_invalid_url"),
        ("https://ha.example:", "", "remote_invalid_url"),
        ("https://bad host.example", "", "remote_invalid_url"),
        ("https://user@ha.example", "", "remote_invalid_url"),
        ("http://partner.example", "", "remote_https_required"),
        ("http://203.0.113.1", "", "remote_https_required"),
        ("http://192.168.1.2:8123", "", ""),
        ("http://100.101.102.103:8123", "", ""),
        ("http://[fd00::1]", "turns:[2001:db8::1]:5349?transport=tcp", ""),
        ("https://ha.example", "turn:", "turn_invalid_server"),
        ("https://ha.example", "turns::3478", "turn_invalid_server"),
        ("https://ha.example", "turn:relay.example:0", "turn_invalid_server"),
        ("https://ha.example", "turn:[bad", "turn_invalid_server"),
        ("https://ha.example", "turn:bad host", "turn_invalid_server"),
        ("https://ha.example", "turn:relay.example/path", "turn_invalid_server"),
    ],
)
async def test_remote_address_form(
    hass: HomeAssistant, address: str, turn: str, error: str
) -> None:
    """Only unchanged legacy URLs may keep external HTTP."""
    legacy = "http://legacy.example"
    entry = MockConfigEntry(domain=DOMAIN, options={CONF_REMOTE_URL: legacy})
    entry.add_to_hass(hass)
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    options = hass.config_entries.options
    await options.async_configure(flow["flow_id"], {"next_step_id": "remote"})
    values = {
        "own_addresses": {},
        "room": {},
        "cloudflare": {},
        "notify_bridges": {},
        "turn": {CONF_TURN_SERVER: turn},
        CONF_REMOTE_URL: address,
    }
    result = await options.async_configure(flow["flow_id"], values)
    if error:
        field = "base" if error == "turn_invalid_server" else CONF_REMOTE_URL
        assert result["errors"] == {field: error}
        assert entry.options[CONF_REMOTE_URL] == legacy
        result = await options.async_configure(
            flow["flow_id"], {**values, "turn": {}, CONF_REMOTE_URL: legacy}
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_REMOTE_URL] == (legacy if error else address)


async def test_classic_pairing_rejects_redirects() -> None:
    """A partner must answer at the configured endpoint."""
    from custom_components.chatassistant.session.remote_link import RemoteLink

    manager = MagicMock(remote_url="https://partner.example", shared_secret="test")
    manager.friends.by_url.return_value = None
    with patch(
        "custom_components.chatassistant.session.remote_link.async_get_clientsession"
    ) as client:
        post = client.return_value.post
        post.return_value.__aenter__.return_value.status = 307
        result = await RemoteLink(manager)._async_post_remote(
            manager.remote_url, manager.shared_secret, "ping", {}, 5, False
        )
        assert result is None
        assert post.call_args.kwargs["allow_redirects"] is False
