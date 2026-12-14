from __future__ import annotations

from http import HTTPStatus
from unittest.mock import patch

from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.chatassistant.const import (
    CONF_PHONE_ENABLED,
    CONF_PHONE_HOST,
    CONF_PHONE_SECRET,
    DOMAIN,
)
from custom_components.chatassistant.telephony import AmiClient
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component


async def _setup_entry(hass: HomeAssistant, **options: str | bool) -> MockConfigEntry:
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(domain=DOMAIN, options=options, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def _state(hass: HomeAssistant, entry: MockConfigEntry, suffix: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id(
        "binary_sensor", DOMAIN, f"{entry.entry_id}_{suffix}"
    )
    assert entity_id is not None
    state = hass.states.get(entity_id)
    assert state is not None
    return state.state


async def test_friend_sensor_follows_reachability_checks(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Only a measured outage publishes off, even before the first success."""
    entry = await _setup_entry(hass)
    manager = entry.runtime_data.session_manager
    url = "https://friend.example"
    endpoint = f"{url}/api/chatassistant/remote_signal"
    friend = manager.friends.add("Test Friend", url, "x" * 40, None)
    suffix = f"friend_{friend.friend_id}"
    manager.sync_friend_stations()
    await hass.async_block_till_done()
    assert _state(hass, entry, suffix) == STATE_UNAVAILABLE

    aioclient_mock.post(endpoint, status=HTTPStatus.BAD_GATEWAY)
    await manager._async_ping_friends()
    await hass.async_block_till_done()
    assert _state(hass, entry, suffix) == STATE_OFF

    for reply, state in (
        ({"status": "ok"}, STATE_ON),
        ({"status": "offline", "availability": "hidden"}, STATE_UNAVAILABLE),
        ({"status": "ok"}, STATE_ON),
    ):
        aioclient_mock.clear_requests()
        aioclient_mock.post(endpoint, json=reply)
        await manager._async_ping_friends()
        await hass.async_block_till_done()
        assert _state(hass, entry, suffix) == state

    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_phone_sensor_follows_connection_and_registration(
    hass: HomeAssistant,
) -> None:
    """Check startup, measured failures, recovery, and disabled telephony."""
    with patch.object(AmiClient, "start"):
        entry = await _setup_entry(
            hass,
            **{
                CONF_PHONE_ENABLED: True,
                CONF_PHONE_HOST: "phone.example",
                CONF_PHONE_SECRET: "x" * 40,
            },
        )
    phone = entry.runtime_data.session_manager.phone
    ami = phone._ami
    assert ami is not None
    assert _state(hass, entry, "phone_connected") == STATE_UNAVAILABLE

    ami.error = "ami_unreachable"
    phone._on_ami_state(False)
    await hass.async_block_till_done()
    assert _state(hass, entry, "phone_connected") == STATE_OFF

    with patch.object(ami, "action", return_value={"Response": "Error"}):
        ami.connected = True
        ami.error = None
        phone._on_ami_state(True)
        await hass.async_block_till_done()
    assert _state(hass, entry, "phone_connected") == STATE_UNKNOWN

    for status, state in (("Rejected", STATE_OFF), ("Registered", STATE_ON)):
        phone._on_event({"Event": "Registry", "Status": status})
        await hass.async_block_till_done()
        assert _state(hass, entry, "phone_connected") == state

    phone.configure(False, phone.host, phone.ami_port, phone.ws_port, phone.secret)
    await hass.async_block_till_done()
    assert _state(hass, entry, "phone_connected") == STATE_UNAVAILABLE
    assert await hass.config_entries.async_unload(entry.entry_id)
