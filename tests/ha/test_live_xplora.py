"""Exercise the ChatAssistant Xplora bridge through Home Assistant."""

from __future__ import annotations

from itertools import count
from typing import Any

from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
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
        "threads": [{"entity_id": sensor.entity_id, "name": "Test watch messages"}]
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
