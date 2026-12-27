"""A WhatsApp QR code that ran out before linking can be renewed by an admin."""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock, Mock

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.chatassistant.messenger import MessengerHub
from custom_components.chatassistant.messenger.base import (
    QR_EXPIRED,
    STATUS_ERROR,
    STATUS_PAIRING,
    STATUS_STARTING,
    MessengerError,
    MessengerModule,
)
from custom_components.chatassistant.messenger.whatsapp_waha import WahaWhatsAppModule
from custom_components.chatassistant.runtime_data import ChatAssistantRuntimeData
from custom_components.chatassistant.websocket_messenger import (
    async_setup_messenger_websocket,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component


def _module() -> tuple[WahaWhatsAppModule, MagicMock]:
    hub = MagicMock()
    hub.is_deleted.return_value = False
    mod = WahaWhatsAppModule(MagicMock(), hub, "http://127.0.0.1:3000", "key", "default")
    return mod, hub


def test_failed_after_qr_without_link_is_expired() -> None:
    """The code was shown, nobody scanned it, WAHA gave up."""
    mod, hub = _module()
    mod._set_status("SCAN_QR_CODE")
    mod._set_status("FAILED")
    assert (mod.status, mod.error) == (STATUS_ERROR, QR_EXPIRED)
    assert hub.emit.call_args.args[0]["error"] == QR_EXPIRED


def test_failed_without_qr_or_after_link_stays_failed() -> None:
    """Other failures and linked sessions keep today's message."""
    mod, _ = _module()
    mod._set_status("FAILED")
    assert mod.error == "failed"

    mod, _ = _module()
    mod._set_status("SCAN_QR_CODE")
    mod._set_status("WORKING")
    mod._set_status("FAILED")
    assert mod.error == "failed"


async def test_linked_session_from_gateway_info_stays_failed() -> None:
    """A session that reports its own account was linked before."""
    mod, _ = _module()
    mod._restarted_failed = True
    mod._qr_shown = True
    mod._client.request = AsyncMock(
        return_value={"status": "FAILED", "me": {"id": "15550000001@s.whatsapp.net"}}
    )
    await mod._ensure_session()
    assert mod.error == "failed"


async def test_restart_pairing() -> None:
    """Only an expired code restarts the session, once per press."""
    mod, hub = _module()
    mod._client.request = AsyncMock(return_value={})
    with pytest.raises(MessengerError):
        await mod.async_restart_pairing()
    mod._client.request.assert_not_awaited()

    mod._set_status("SCAN_QR_CODE")
    mod._set_status("FAILED")
    await mod.async_restart_pairing()
    mod._client.request.assert_awaited_once_with(
        "POST", "/api/sessions/default/restart"
    )
    assert (mod.status, mod.error) == (STATUS_STARTING, None)
    assert hub.emit.call_args.args[0]["status"] == STATUS_STARTING
    # No automatic second restart through the reconnect loop
    assert mod._restarted_failed is True
    # The next code that runs out is reported again
    mod._set_status("SCAN_QR_CODE")
    mod._set_status("FAILED")
    assert mod.error == QR_EXPIRED


async def test_new_code_during_restart_request_is_kept() -> None:
    """WAHA can report the new code before the restart request returns."""
    mod, _ = _module()
    mod._set_status("SCAN_QR_CODE")
    mod._set_status("FAILED")

    async def restart(*_args: Any) -> dict[str, Any]:
        mod._set_status("SCAN_QR_CODE")
        return {}

    mod._client.request = AsyncMock(side_effect=restart)
    await mod.async_restart_pairing()
    assert (mod.status, mod.error) == (STATUS_PAIRING, None)


async def test_failed_restart_request_keeps_the_button() -> None:
    """A refused restart leaves the expired state for another try."""
    mod, hub = _module()
    mod._set_status("SCAN_QR_CODE")
    mod._set_status("FAILED")
    mod._client.request = AsyncMock(side_effect=MessengerError("WAHA not reachable"))
    with pytest.raises(MessengerError):
        await mod.async_restart_pairing()
    assert (mod.status, mod.error) == (STATUS_ERROR, QR_EXPIRED)
    assert hub.emit.call_args.args[0]["error"] == QR_EXPIRED


async def test_base_module_cannot_restart_pairing() -> None:
    """Modules without a QR session refuse the request."""
    module = Mock(spec=MessengerModule)
    module.name = "Test"
    with pytest.raises(MessengerError):
        await MessengerModule.async_restart_pairing(module)


async def test_restart_pairing_websocket(
    hass: HomeAssistant, hass_ws_client: Any, hass_read_only_access_token: str
) -> None:
    """Admins only, and only while the code is expired."""
    assert await async_setup_component(hass, "websocket_api", {})
    hub = MessengerHub(hass)
    module = Mock(spec=WahaWhatsAppModule)
    module.key = "whatsapp"
    module.error = "failed"
    hub.modules["whatsapp"] = module
    entry = MockConfigEntry(domain="chatassistant", data={}, unique_id="chatassistant")
    entry.add_to_hass(hass)
    entry.mock_state(hass, ConfigEntryState.LOADED)
    entry.runtime_data = ChatAssistantRuntimeData(
        session_manager=MagicMock(),
        stt_bridge=MagicMock(),
        messenger_hub=hub,
        scheduled=MagicMock(),
        transcriber=MagicMock(),
    )
    async_setup_messenger_websocket(hass)
    guest = await hass_ws_client(hass, hass_read_only_access_token)
    admin = await hass_ws_client(hass)
    request = {
        "id": 1,
        "type": "chatassistant/messenger/restart_pairing",
        "module": "whatsapp",
    }

    await guest.send_json(request)
    assert (await guest.receive_json())["error"]["code"] == "unauthorized"

    await admin.send_json(request)
    error = (await admin.receive_json())["error"]
    assert error["code"] == "messenger_error"
    assert "expired QR code" in error["message"]
    module.async_restart_pairing.assert_not_awaited()

    module.error = QR_EXPIRED
    await admin.send_json({**request, "id": 2})
    assert (await admin.receive_json())["success"] is True
    module.async_restart_pairing.assert_awaited_once()

    module.async_restart_pairing.side_effect = MessengerError("WAHA not reachable")
    await admin.send_json({**request, "id": 3})
    assert (await admin.receive_json())["error"]["code"] == "messenger_error"


def test_strings_have_the_error() -> None:
    """The refusal is translated in every language."""
    from pathlib import Path

    base = Path(__file__).parents[2] / "custom_components" / "chatassistant"
    for name in ("strings.json", "translations/en.json", "translations/de.json"):
        data = json.loads((base / name).read_text(encoding="utf-8"))
        assert data["exceptions"]["messenger_pairing_not_expired"]["message"]
