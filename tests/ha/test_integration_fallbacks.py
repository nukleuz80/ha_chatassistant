from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from custom_components.chatassistant import entity, logbook, runtime_data
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.loader import IntegrationNotFound


async def test_device_version_when_integration_unavailable(hass):
    hub = entity.ChatAssistantEntity(SimpleNamespace(version="test"), "entry", "id")
    hub.hass = hass
    with patch.object(
        entity,
        "async_get_loaded_integration",
        side_effect=IntegrationNotFound("chatassistant"),
    ):
        assert hub.device_info == DeviceInfo(
            identifiers={("chatassistant", "entry")},
            name="ChatAssistant Hub",
            manufacturer="Home Assistant Community",
            model="ChatAssistant E2EE Intercom",
            sw_version="test",
        )


def test_runtime_unavailable_before_entry_initialization():
    assert runtime_data.get_runtime_data(SimpleNamespace()) is None
    entries = Mock()
    entries.async_entries.return_value = None
    assert (
        runtime_data.get_runtime_data(SimpleNamespace(config_entries=entries)) is None
    )


@pytest.mark.parametrize(
    ("action", "expected"),
    [
        ("unlock", "Tür öffnen angefordert"),
        ("other", "other"),
        ("push", " (Test)"),
    ],
)
async def test_doorbell_logbook_messages(hass, action, expected):
    await hass.config.async_update(language="de")
    register = Mock()
    logbook.async_describe_events(hass, register)
    describe = register.call_args.args[2]
    result = describe(SimpleNamespace(data={"action": action, "test": True}))
    assert result[logbook.LOGBOOK_ENTRY_MESSAGE].endswith(expected)
