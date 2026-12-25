"""Reloading while the landline rings must not leave a push behind."""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from pytest_homeassistant_custom_component.common import async_mock_service
from test_live_call_log import _setup

from custom_components.chatassistant import push
from homeassistant.core import HomeAssistant


async def test_ringing_push_is_cleared_and_the_missed_call_reported(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    target = push.PhoneTarget("mobile_app_demo", "Demo", None, False)
    monkeypatch.setattr(push, "phone_targets", lambda _hass: [target])
    manager.push.targets = ["mobile_app_demo"]
    sent = async_mock_service(hass, "notify", "mobile_app_demo")
    phone = manager.phone
    phone._ami = MagicMock(
        connected=True,
        action=AsyncMock(return_value={"Response": "Success"}),
        # What the real connection reports when it is closed
        stop=AsyncMock(side_effect=lambda: phone._on_ami_state(False)),
    )
    phone._on_event(
        {
            "Event": "UserEvent", "UserEvent": "CAIncoming", "Uniqueid": "1",
            "Channel": "PJSIP/fritzbox-1", "Number": "0301234", "Line": "fritzbox",
        }
    )
    await hass.async_block_till_done()
    (ringing,) = sent
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    cleared, missed = sent[1:]
    assert cleared.data["message"] == "clear_notification"
    assert cleared.data["data"]["tag"] == ringing.data["data"]["tag"]
    assert "0301234" in missed.data["title"]
