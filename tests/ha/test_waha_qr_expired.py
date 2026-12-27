"""A WhatsApp QR code that ran out before linking can be renewed by an admin."""

from __future__ import annotations

import asyncio
import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock, Mock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.chatassistant.const import (
    CONF_MSG_WHATSAPP_ENABLED,
    CONF_WAHA_URL,
    SIGNAL_MESSENGER_EVENT,
)
from custom_components.chatassistant.messenger import MessengerHub
from custom_components.chatassistant.messenger.base import (
    QR_EXPIRED,
    STATUS_CONNECTED,
    STATUS_ERROR,
    STATUS_PAIRING,
    STATUS_STARTING,
    MessengerError,
    MessengerModule,
    error_summary,
)
from custom_components.chatassistant.messenger.whatsapp_waha import WahaWhatsAppModule
from custom_components.chatassistant.runtime_data import ChatAssistantRuntimeData
from custom_components.chatassistant.websocket_messenger import (
    async_setup_messenger_websocket,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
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
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
    caplog: pytest.LogCaptureFixture,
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

    module.async_restart_pairing.side_effect = MessengerError(
        "WAHA error 502: https://gateway.invalid/private"
    )
    await admin.send_json({**request, "id": 3})
    error = (await admin.receive_json())["error"]
    assert error["code"] == "messenger_error"
    # Neither the answer nor the log carries the gateway's text
    assert "private" not in error["message"]
    assert "new pairing" in error["message"]
    assert "WAHA error 502" in caplog.text
    assert "private" not in caplog.text


def test_strings_have_the_error() -> None:
    """The refusal is translated in every language."""
    from pathlib import Path

    base = Path(__file__).parents[2] / "custom_components" / "chatassistant"
    for name in ("strings.json", "translations/en.json", "translations/de.json"):
        data = json.loads((base / name).read_text(encoding="utf-8"))
        assert data["exceptions"]["messenger_pairing_not_expired"]["message"]
        assert data["exceptions"]["messenger_pairing_restart_failed"]["message"]


def _expired() -> WahaWhatsAppModule:
    mod, _ = _module()
    mod._set_status("SCAN_QR_CODE")
    mod._set_status("FAILED")
    return mod


async def _event(
    mod: WahaWhatsAppModule,
    status: str,
    *,
    me: dict[str, str] | None = None,
    **payload: Any,
) -> None:
    await mod._handle_event(
        {
            "event": "session.status",
            "session": "default",
            "me": me,
            "payload": {"status": status, **payload},
        }
    )


@pytest.mark.parametrize(
    ("status", "expected"),
    [("WORKING", (STATUS_CONNECTED, None)), ("SCAN_QR_CODE", (STATUS_PAIRING, None))],
)
async def test_late_timeout_keeps_newer_status(
    status: str, expected: tuple[str, str | None]
) -> None:
    """A restart request that times out after an event keeps that event."""
    mod = _expired()

    async def slow(*_args: Any) -> None:
        await _event(mod, status)
        await asyncio.sleep(10)

    mod._client.request = AsyncMock(side_effect=slow)
    with pytest.raises(TimeoutError):
        await asyncio.wait_for(mod.async_restart_pairing(), 0.05)
    assert (mod.status, mod.error) == expected


async def test_account_in_first_answer_means_linked() -> None:
    """``me`` before the automatic restart already proves a linked account."""
    mod, _ = _module()
    mod._client.request = AsyncMock(
        side_effect=[
            {"status": "FAILED", "me": {"id": "15550000001@c.us"}},
            {},
            {"status": "SCAN_QR_CODE", "me": None},
        ]
    )
    await mod._ensure_session()
    await _event(mod, "FAILED")
    assert mod.error == "failed"


async def test_account_or_history_in_event_means_linked() -> None:
    """The status event can carry the account and WAHA's own history."""
    mod, _ = _module()
    await _event(mod, "SCAN_QR_CODE")
    await _event(
        mod,
        "FAILED",
        me={"id": "15550000001@c.us"},
        statuses=[{"status": "SCAN_QR_CODE"}, {"status": "WORKING"}, {"status": "FAILED"}],
    )
    assert mod.error == "failed"


async def test_history_in_event_shows_the_code() -> None:
    """WAHA's history proves the code even if this module missed the event."""
    mod, _ = _module()
    await _event(
        mod, "FAILED", statuses=[{"status": "SCAN_QR_CODE"}, {"status": "FAILED"}]
    )
    assert mod.error == QR_EXPIRED
    mod, _ = _module()
    await _event(mod, "FAILED", statuses="broken")
    assert mod.error == "failed"


async def test_other_reason_stays_failed() -> None:
    """WAHA names other causes; only a reason-less failure is the code."""
    mod, _ = _module()
    await _event(mod, "SCAN_QR_CODE")
    await _event(mod, "FAILED", data={"reason": {"event": "ClientOutdated"}})
    assert mod.error == "failed"


async def test_reconnect_waits_for_the_button() -> None:
    """An expired code is never restarted by the reconnect loop."""
    mod = _expired()
    mod._client.request = AsyncMock(return_value={"status": "FAILED"})
    await mod._ensure_session()
    assert [call.args[0] for call in mod._client.request.await_args_list] == ["GET"]
    assert mod.error == QR_EXPIRED


async def test_button_refused_during_automatic_restart() -> None:
    """Automatic and manual restart share one lock."""
    mod, _ = _module()
    started, finish = asyncio.Event(), asyncio.Event()
    methods: list[str] = []

    async def request(method: str, _path: str) -> dict[str, Any]:
        methods.append(method)
        if method == "POST":
            started.set()
            await finish.wait()
            return {}
        return {"status": "FAILED" if len(methods) == 1 else "SCAN_QR_CODE"}

    mod._client.request = request
    reconnect = asyncio.create_task(mod._ensure_session())
    await started.wait()
    # The code of the automatic restart runs out while its request hangs
    await _event(mod, "SCAN_QR_CODE")
    await _event(mod, "FAILED")
    assert mod.error == QR_EXPIRED
    try:
        with pytest.raises(MessengerError):
            await mod.async_restart_pairing()
    finally:
        finish.set()
        await reconnect
    assert methods.count("POST") == 1
    # The late session info does not hide the expired code
    assert mod.error == QR_EXPIRED


async def test_restart_answer_without_event() -> None:
    """The status in the restart answer counts when no event follows."""
    mod = _expired()
    mod._client.request = AsyncMock(return_value={"status": "SCAN_QR_CODE", "me": None})
    await mod.async_restart_pairing()
    assert mod.status == STATUS_PAIRING
    await _event(mod, "FAILED")
    assert mod.error == QR_EXPIRED


async def test_stale_session_info_is_dropped() -> None:
    """A slow reconnect answer does not undo the restart button."""
    mod = _expired()
    started, finish = asyncio.Event(), asyncio.Event()

    async def request(method: str, _path: str) -> dict[str, Any]:
        if method == "GET":
            started.set()
            await finish.wait()
            return {"status": "FAILED"}
        return {"status": "STARTING"}

    mod._client.request = request
    reconnect = asyncio.create_task(mod._ensure_session())
    await started.wait()
    await mod.async_restart_pairing()
    finish.set()
    await reconnect
    assert mod.status == STATUS_STARTING


async def test_second_press_is_refused() -> None:
    """Two presses at once send one request."""
    mod = _expired()
    started, finish = asyncio.Event(), asyncio.Event()

    async def request(*_args: Any) -> None:
        started.set()
        await finish.wait()

    mod._client.request = AsyncMock(side_effect=request)
    first = asyncio.create_task(mod.async_restart_pairing())
    await started.wait()
    try:
        with pytest.raises(MessengerError):
            await mod.async_restart_pairing()
    finally:
        finish.set()
        await first
    mod._client.request.assert_awaited_once()


async def test_unknown_history_after_reload_stays_failed(hass: HomeAssistant) -> None:
    """A new module that only reads a waiting code cannot tell it ran out."""
    hub = MessengerHub(hass)
    options = {CONF_MSG_WHATSAPP_ENABLED: True, CONF_WAHA_URL: "http://example.invalid"}
    try:
        with patch.object(WahaWhatsAppModule, "async_start", AsyncMock()):
            await hub.async_start(options)
            await hass.async_block_till_done()
            old = hub.get("whatsapp")
            assert isinstance(old, WahaWhatsAppModule)
            await _event(old, "WORKING")
            await _event(old, "SCAN_QR_CODE")
            await _event(old, "FAILED")
            assert old.error == "failed"
            await hub.async_stop()
            await hub.async_start(options)
            await hass.async_block_till_done()
            new = hub.get("whatsapp")
            assert isinstance(new, WahaWhatsAppModule)
            assert new is not old
            new._client.request = AsyncMock(
                return_value={"status": "SCAN_QR_CODE", "me": None}
            )
            await new._ensure_session()
            await _event(new, "FAILED")
            assert new.error == "failed"
    finally:
        await hub.async_stop()


async def test_stopped_module_stays_silent(hass: HomeAssistant) -> None:
    """After a reload the old module neither reports nor keeps its request."""
    hub = MessengerHub(hass)
    old = WahaWhatsAppModule(hass, hub, "http://example.invalid", "key", "default")
    hub.modules["whatsapp"] = old
    old._set_status("SCAN_QR_CODE")
    old._set_status("FAILED")
    events: list[tuple[str, str | None]] = []

    @callback
    def capture(event: dict[str, Any]) -> None:
        if event["type"] == "status":
            events.append((event["status"], event["error"]))

    unsub = async_dispatcher_connect(hass, SIGNAL_MESSENGER_EVENT, capture)
    started = asyncio.Event()

    async def hang(*_args: Any) -> None:
        started.set()
        await asyncio.Event().wait()

    old._client.request = AsyncMock(side_effect=hang)
    task = asyncio.create_task(old.async_restart_pairing())
    await started.wait()
    await hub.async_stop()

    async def start(self: WahaWhatsAppModule) -> None:
        self._set_status("WORKING")

    try:
        with patch.object(WahaWhatsAppModule, "async_start", start):
            await hub.async_start(
                {CONF_MSG_WHATSAPP_ENABLED: True, CONF_WAHA_URL: "http://example.invalid"}
            )
            await hass.async_block_till_done()
            current = hub.modules["whatsapp"]
            assert current.status == STATUS_CONNECTED
            with pytest.raises(MessengerError):
                await task
            await old._handle_event(
                {"event": "session.status", "payload": {"status": "FAILED"}}
            )
            await hass.async_block_till_done()
            assert events[-1] == (STATUS_CONNECTED, None)
    finally:
        unsub()
        await hub.async_stop()


async def test_status_is_read_after_the_handshake() -> None:
    """Changes during the WebSocket handshake send no event."""
    mod = _expired()
    server = {"status": "FAILED"}
    mod._restarted_failed = True

    async def request(method: str, _path: str) -> dict[str, Any]:
        return {"status": server["status"], "me": None}

    mod._client.request = request
    pending, ready, listening = asyncio.Event(), asyncio.Event(), asyncio.Event()

    async def handshake() -> MagicMock:
        pending.set()
        await ready.wait()
        return MagicMock()

    async def listen(_ws: Any) -> None:
        listening.set()
        await asyncio.Event().wait()

    mod._listen = listen  # type: ignore[method-assign]
    with patch(
        "custom_components.chatassistant.messenger.whatsapp_waha.async_get_clientsession"
    ) as session:
        session.return_value.ws_connect.return_value.__aenter__.side_effect = handshake
        task = asyncio.create_task(mod._run())
        try:
            await asyncio.wait_for(pending.wait(), 1)
            # Somebody restarted the session meanwhile, the code waits
            mod._own_start = True
            server["status"] = "SCAN_QR_CODE"
            ready.set()
            await asyncio.wait_for(listening.wait(), 1)
            assert mod.status == STATUS_PAIRING
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)


def test_error_summary_keeps_only_the_kind() -> None:
    """Gateway pages and connection details never leave the module."""
    assert error_summary(MessengerError("WAHA error 502: https://x.invalid/p")) == (
        "WAHA error 502"
    )
    assert error_summary(MessengerError("WAHA not reachable: host:1")) == (
        "WAHA not reachable"
    )
    assert error_summary(MessengerError("WhatsApp was stopped")) == (
        "WhatsApp was stopped"
    )
    assert error_summary(MessengerError()) == "MessengerError"


async def test_gateway_error_status_has_no_gateway_text() -> None:
    """A failed session request shows only its kind in the status event."""
    mod, hub = _module()
    mod._client.request = AsyncMock(
        side_effect=MessengerError("WAHA error 502: https://x.invalid/private")
    )

    async def stop(_delay: float) -> None:
        mod._stopping = True

    with (
        patch(
            "custom_components.chatassistant.messenger.whatsapp_waha.async_get_clientsession"
        ),
        patch(
            "custom_components.chatassistant.messenger.whatsapp_waha.asyncio.sleep",
            stop,
        ),
    ):
        await mod._run()
    assert (mod.status, mod.error) == (STATUS_ERROR, "WAHA error 502")
    assert "private" not in str(hub.emit.call_args_list)


@pytest.mark.parametrize("between", ["STOPPED", "STARTING", "PASSKEY_REQUIRED"])
async def test_code_must_be_shown_right_before_failed(between: str) -> None:
    """Another state between the code and FAILED: not an expired code."""
    mod, _ = _module()
    await _event(mod, "SCAN_QR_CODE")
    await _event(mod, between)
    await _event(mod, "FAILED")
    assert mod.error == "failed"


async def test_late_account_hides_the_button() -> None:
    """An answer that names the account turns the expired code into a failure."""
    mod, hub = _module()

    async def request(_method: str, _path: str) -> dict[str, Any]:
        # The code runs out while the restart request is still running
        await _event(mod, "SCAN_QR_CODE")
        await _event(mod, "FAILED")
        return {"status": "WORKING", "me": {"id": "1@c.us"}}

    await _event(mod, "SCAN_QR_CODE")
    await _event(mod, "FAILED")
    mod._client.request = AsyncMock(side_effect=request)
    await mod.async_restart_pairing()
    assert mod._paired
    assert (mod.status, mod.error) == (STATUS_ERROR, "failed")
    assert hub.emit.call_args.args[0]["error"] == "failed"
    with pytest.raises(MessengerError):
        await mod.async_restart_pairing()
    assert mod._client.request.await_count == 1


async def test_button_refused_once_the_account_is_known() -> None:
    """A linked session never offers a new pairing, whatever its error says."""
    mod = _expired()
    mod._paired = True
    mod._client.request = AsyncMock()
    with pytest.raises(MessengerError):
        await mod.async_restart_pairing()
    mod._client.request.assert_not_awaited()


async def test_stopped_module_keeps_quiet_about_the_account() -> None:
    """A late account after the stop changes nothing the card sees."""
    mod, hub = _module()
    await _event(mod, "SCAN_QR_CODE")
    await _event(mod, "FAILED")
    hub.emit.reset_mock()
    mod._stopping = True
    mod._note_account({"id": "1@c.us"})
    assert mod.error == QR_EXPIRED
    hub.emit.assert_not_called()
