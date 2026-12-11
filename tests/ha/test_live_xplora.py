"""Exercise the ChatAssistant Xplora bridge through Home Assistant."""

from __future__ import annotations

from itertools import count
from typing import Any

from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.setup import async_setup_component


async def test_xplora_chat(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """Discover the watch, read the current history and submit a targeted text."""
    assert await async_setup_component(hass, "http", {})
    assistant = MockConfigEntry(
        domain="chatassistant", data={}, unique_id="chatassistant"
    )
    assistant.add_to_hass(hass)
    assert await hass.config_entries.async_setup(assistant.entry_id)

    ws = await hass_ws_client()
    request_ids = count(1)

    async def command(kind: str, **fields: Any) -> dict[str, Any]:
        await ws.send_json(
            {"id": next(request_ids), "type": f"chatassistant/xplora/{kind}", **fields}
        )
        return await ws.receive_json()

    assert (await command("threads"))["result"] == {"threads": []}

    xplora = MockConfigEntry(domain="xplora_watch", data={})
    xplora.add_to_hass(hass)
    registry = er.async_get(hass)
    sensor = registry.async_get_or_create(
        "sensor", "xplora_watch", "test_message", config_entry=xplora
    )
    battery = registry.async_get_or_create(
        "sensor", "xplora_watch", "test_battery", config_entry=xplora
    )
    attributes = {
        "entry_id": xplora.entry_id,
        "wuid": "test-watch",
        "account_user_id": "test-account",
        "friendly_name": "Test watch messages",
    }
    hass.states.async_set(sensor.entity_id, "0", attributes)
    hass.states.async_set(battery.entity_id, "74")
    calls: list[ServiceCall] = []

    async def refresh(call: ServiceCall) -> None:
        calls.append(call)
        rows = [
            {
                "msgId": "sent",
                "type": "TEXT",
                "sender": {"id": "test-account"},
                "data": {"text": "Test reply"},
                "create": 1_780_000_001_000,
            },
            {
                "msgId": "received",
                "type": "TEXT",
                "sender": {"userId": "test-watch"},
                "data": {"Text": "Test message", "tm": 1_780_000_000},
            },
            {"msgId": "attachment", "type": "VOICE"},
            {"msgId": "malformed", "type": "TEXT", "data": []},
        ]
        hass.states.async_set(sensor.entity_id, "1", {**attributes, "list": rows})

    async def send(call: ServiceCall) -> None:
        calls.append(call)
        if call.data["message"] == "Fail":
            raise HomeAssistantError("A provider error that must stay private")

    hass.services.async_register("xplora_watch", "read_message", refresh)
    hass.services.async_register("xplora_watch", "send_message", send)

    assert (await command("threads"))["result"] == {
        "threads": [
            {
                "entity_id": sensor.entity_id,
                "name": "Test watch messages",
                "status": "ready",
            }
        ]
    }
    assert (await command("messages", entity_id=sensor.entity_id))["result"] == {
        "messages": []
    }
    assert not calls

    result = await command("messages", entity_id=sensor.entity_id, refresh=True)
    assert result["result"]["messages"] == [
        {
            "id": "received",
            "text": "Test message",
            "timestamp_ms": 1_780_000_000_000,
            "outgoing": False,
        },
        {
            "id": "sent",
            "text": "Test reply",
            "timestamp_ms": 1_780_000_001_000,
            "outgoing": True,
        },
    ]
    assert [call.service for call in calls] == ["read_message"]
    assert calls[0].data == {"entity_id": [sensor.entity_id]}
    assert calls[0].context.user_id is not None

    invalid = await command("send", entity_id=battery.entity_id, text="Wrong target")
    assert invalid["error"]["code"] == "not_found"
    assert not (await command("send", entity_id=sensor.entity_id, text="  "))["success"]
    assert len(calls) == 1

    assert (await command("send", entity_id=sensor.entity_id, text="  Test message  "))[
        "result"
    ] == {"submitted": True}
    assert [call.service for call in calls] == ["read_message", "send_message"]
    assert calls[-1].data == {
        "entity_id": [sensor.entity_id],
        "message": "Test message",
    }

    failed = await command("send", entity_id=sensor.entity_id, text="Fail")
    assert failed["error"] == {
        "code": "xplora_send_failed",
        "message": "xplora_send_failed",
    }


async def test_xplora_requires_admin(
    hass: HomeAssistant, hass_ws_client: Any, hass_read_only_access_token: str
) -> None:
    """Prevent users outside the Messenger admin boundary from using the bridge."""
    assert await async_setup_component(hass, "http", {})
    assistant = MockConfigEntry(
        domain="chatassistant", data={}, unique_id="chatassistant"
    )
    assistant.add_to_hass(hass)
    assert await hass.config_entries.async_setup(assistant.entry_id)
    ws = await hass_ws_client(access_token=hass_read_only_access_token)
    request_ids = count(1)
    for command in (
        {"type": "chatassistant/xplora/threads"},
        {"type": "chatassistant/xplora/enable", "entity_id": "sensor.watch"},
        {"type": "chatassistant/xplora/messages", "entity_id": "sensor.watch"},
        {
            "type": "chatassistant/xplora/send",
            "entity_id": "sensor.watch",
            "text": "Test",
        },
    ):
        await ws.send_json({"id": next(request_ids), **command})
        result = await ws.receive_json()
        assert result["error"]["code"] == "unauthorized"


async def test_discovers_default_disabled_message_sensor(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """Only explicit selection enables a default-disabled Xplora message sensor."""
    assert await async_setup_component(hass, "http", {})
    assistant = MockConfigEntry(
        domain="chatassistant", data={}, unique_id="chatassistant"
    )
    assistant.add_to_hass(hass)
    assert await hass.config_entries.async_setup(assistant.entry_id)

    xplora = MockConfigEntry(domain="xplora_watch", data={})
    xplora.add_to_hass(hass)
    devices = dr.async_get(hass)
    watch = devices.async_get_or_create(
        config_entry_id=xplora.entry_id,
        identifiers={("xplora_watch", "test-watch")},
        name="Test watch",
    )
    devices.async_update_device(watch.id, name_by_user="Renamed watch")
    registry = er.async_get(hass)
    sensor = registry.async_get_or_create(
        "sensor",
        "xplora_watch",
        "test_watch_message_watch_account",
        config_entry=xplora,
        device_id=watch.id,
        original_name="Message",
        disabled_by=er.RegistryEntryDisabler.INTEGRATION,
    )
    manually_disabled = registry.async_get_or_create(
        "sensor",
        "xplora_watch",
        "second_watch_message_watch_account",
        config_entry=xplora,
        original_name="Message",
        disabled_by=er.RegistryEntryDisabler.USER,
    )
    unrelated = registry.async_get_or_create(
        "sensor",
        "xplora_watch",
        "test_watch_battery_watch_account",
        config_entry=xplora,
        original_name="Battery",
        disabled_by=er.RegistryEntryDisabler.INTEGRATION,
    )

    async def unexpected_provider_call(call: ServiceCall) -> None:
        raise AssertionError(f"Unexpected Xplora request: {call.service}")

    hass.services.async_register(
        "xplora_watch", "read_message", unexpected_provider_call
    )
    hass.services.async_register(
        "xplora_watch", "send_message", unexpected_provider_call
    )
    ws = await hass_ws_client()
    request_ids = count(1)

    async def command(kind: str, **fields: Any) -> dict[str, Any]:
        await ws.send_json(
            {"id": next(request_ids), "type": f"chatassistant/xplora/{kind}", **fields}
        )
        return await ws.receive_json()

    found = (await command("threads"))["result"]["threads"]
    assert {item["entity_id"]: item["status"] for item in found} == {
        sensor.entity_id: "disabled",
        manually_disabled.entity_id: "unavailable",
    }
    assert next(
        item["name"] for item in found if item["entity_id"] == sensor.entity_id
    ) == ("Renamed watch")
    assert registry.async_get(sensor.entity_id).disabled
    assert not (await command("enable", entity_id=unrelated.entity_id))["success"]
    assert not (await command("enable", entity_id=manually_disabled.entity_id))[
        "success"
    ]
    assert (await command("enable", entity_id=sensor.entity_id))["result"] == {
        "enabled": True
    }
    assert not registry.async_get(sensor.entity_id).disabled

    hass.states.async_set(
        sensor.entity_id,
        "0",
        {
            "entry_id": xplora.entry_id,
            "wuid": "test-watch",
            "account_user_id": "test-account",
        },
    )
    found = (await command("threads"))["result"]["threads"]
    assert {item["entity_id"]: item["status"] for item in found}[
        sensor.entity_id
    ] == "ready"
