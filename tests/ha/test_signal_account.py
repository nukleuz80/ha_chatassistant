"""ChatAssistant opens one Signal account and never changes to another by itself."""

from __future__ import annotations

import logging
from typing import Any
from unittest.mock import AsyncMock, patch

from aiohttp import web
from aiohttp.test_utils import TestServer
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_live_messengers import _wait

from custom_components.chatassistant.const import (
    CONF_MSG_SIGNAL_ENABLED,
    CONF_SIGNAL_NUMBER,
    CONF_SIGNAL_URL,
    DOMAIN,
)
from custom_components.chatassistant.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.chatassistant.messenger import MessengerHub
from custom_components.chatassistant.messenger.signal_cli import (
    MessengerError,
    SignalModule,
    _without_numbers,
)
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.setup import async_setup_component

FIRST = "+4915550100001"
SECOND = "+4915550100002"
CHECK = "custom_components.chatassistant.config_flow.async_test_signal"


class Gateway:
    """A Signal app whose accounts change while ChatAssistant is running."""

    def __init__(self, *accounts: str) -> None:
        self.accounts = list(accounts)
        self.opened: list[str] = []
        self.sockets: list[web.WebSocketResponse] = []
        app = web.Application()
        app.router.add_get("/v1/about", self._about)
        app.router.add_get("/v1/accounts", self._accounts)
        app.router.add_get("/v1/receive/{number}", self._receive)
        app.router.add_get("/v1/{kind}/{number}", self._empty)
        self.server = TestServer(app, host="127.0.0.1")

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server.port}"

    async def _about(self, request: web.Request) -> web.Response:
        return web.json_response({"mode": "json-rpc", "version": "0.102"})

    async def _accounts(self, request: web.Request) -> web.Response:
        return web.json_response(self.accounts)

    async def _empty(self, request: web.Request) -> web.Response:
        return web.json_response([])

    async def _receive(self, request: web.Request) -> web.WebSocketResponse:
        self.opened.append(request.match_info["number"])
        socket = web.WebSocketResponse()
        await socket.prepare(request)
        self.sockets.append(socket)
        async for _ in socket:
            pass
        return socket


async def _start(
    hass: HomeAssistant, gateway: Gateway, number: str | None = None
) -> tuple[MockConfigEntry, SignalModule]:
    await gateway.server.start_server()
    assert await async_setup_component(hass, "http", {})
    options: dict[str, Any] = {
        CONF_MSG_SIGNAL_ENABLED: True,
        CONF_SIGNAL_URL: gateway.url,
    }
    if number is not None:
        options[CONF_SIGNAL_NUMBER] = number
    entry = MockConfigEntry(domain=DOMAIN, options=options, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    return entry, _module(hass)


def _module(hass: HomeAssistant) -> SignalModule:
    module = hass.data[DOMAIN]["messenger_hub"].modules["signal"]
    assert isinstance(module, SignalModule)
    return module


@pytest.mark.parametrize("number", [None, ""])
async def test_existing_setup_remembers_its_only_account(
    hass: HomeAssistant,
    socket_enabled: None,
    caplog: pytest.LogCaptureFixture,
    number: str | None,
) -> None:
    """The number is stored without a reload, which would end running calls."""
    caplog.set_level(logging.DEBUG)
    logging.getLogger("homeassistant.config_entries").setLevel(logging.INFO)
    gateway = Gateway(FIRST)
    try:
        with patch.object(
            hass.config_entries, "async_reload", AsyncMock(return_value=True)
        ) as reload:
            entry, module = await _start(hass, gateway, number)
            await _wait(lambda: module.status == "connected", "Signal")
            await hass.async_block_till_done()
            assert entry.options[CONF_SIGNAL_NUMBER] == FIRST
            reload.assert_not_awaited()
            assert _module(hass) is module
            # Any other change still reloads
            hass.config_entries.async_update_entry(
                entry, options={**entry.options, "remote_name": "Test"}
            )
            await hass.async_block_till_done()
            reload.assert_awaited_once()

        # A second account comes, then the own one disappears
        gateway.accounts = [SECOND, FIRST]
        await gateway.sockets[-1].close()
        await _wait(lambda: len(gateway.opened) == 2, "reconnect")
        gateway.accounts = [SECOND]
        await gateway.sockets[-1].close()
        await _wait(lambda: module.status == "unauthorized", "missing account")
        assert module.error == "not_registered"
        assert set(gateway.opened) == {FIRST}
        diagnostics = await async_get_config_entry_diagnostics(hass, entry)
        own_log = "".join(
            r.getMessage() for r in caplog.records if "chatassistant" in r.name
        )
        for trace in (str(diagnostics), own_log):
            assert FIRST not in trace and SECOND not in trace
    finally:
        await hass.config_entries.async_unload(entry.entry_id)
        await gateway.server.close()


async def test_several_accounts_wait_for_a_choice(
    hass: HomeAssistant, socket_enabled: None
) -> None:
    gateway = Gateway(FIRST, SECOND)
    try:
        entry, module = await _start(hass, gateway)
        await _wait(lambda: module.error == "choose_account", "choice")
        await hass.async_block_till_done()
        assert module.status == "unauthorized" and gateway.opened == []
        assert not entry.options.get(CONF_SIGNAL_NUMBER)

        # Home Assistant asks for the account and offers both
        [flow] = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
        page = await hass.config_entries.flow.async_configure(flow["flow_id"])
        assert _offered(page) == [FIRST, SECOND]
        data = {CONF_SIGNAL_URL: gateway.url, CONF_SIGNAL_NUMBER: ""}
        page = await hass.config_entries.flow.async_configure(flow["flow_id"], data)
        assert page["errors"] == {CONF_SIGNAL_NUMBER: "signal_choose_account"}
        assert _offered(page) == [FIRST, SECOND]
        done = await hass.config_entries.flow.async_configure(
            flow["flow_id"], {**data, CONF_SIGNAL_NUMBER: SECOND}
        )
        assert done["reason"] == "reauth_successful"
        await _wait(lambda: gateway.opened == [SECOND], "chosen account")
        assert entry.options[CONF_SIGNAL_NUMBER] == SECOND
    finally:
        await hass.config_entries.async_unload(entry.entry_id)
        await gateway.server.close()


def _offered(page: Any) -> list[str]:
    [field] = [v for k, v in page["data_schema"].schema.items() if k == CONF_SIGNAL_NUMBER]
    return [] if field is str else field.config["options"]


async def test_options_form_offers_and_fills_in_the_account(
    hass: HomeAssistant,
) -> None:
    entry = MockConfigEntry(domain=DOMAIN, options={}, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    data = {
        CONF_MSG_SIGNAL_ENABLED: True,
        CONF_SIGNAL_URL: "http://signal:8080",
        CONF_SIGNAL_NUMBER: "",
        "signal_action": "keep",
    }

    async def form() -> Any:
        flow = await hass.config_entries.options.async_init(entry.entry_id)
        handler = hass.config_entries.options._progress[flow["flow_id"]]
        page = await handler.async_step_signal()  # type: ignore[attr-defined]
        actions = page["data_schema"].schema["signal_action"].config["options"]
        assert actions == ["keep", "register", "register_voice", "link"]
        assert _offered(page) == []
        return handler

    handler = await form()
    with patch(CHECK, AsyncMock(return_value=[FIRST, SECOND])):
        page = await handler.async_step_signal(data)
        assert page["errors"] == {CONF_SIGNAL_NUMBER: "signal_choose_account"}
        assert _offered(page) == [FIRST, SECOND]
        # What was typed stays in the form
        assert page["data_schema"]({"signal_action": "keep"})[CONF_SIGNAL_URL] == (
            "http://signal:8080"
        )
        done = await handler.async_step_signal({**data, CONF_SIGNAL_NUMBER: SECOND})
        assert done["type"] is FlowResultType.CREATE_ENTRY
        assert done["data"][CONF_SIGNAL_NUMBER] == SECOND
    for accounts, expected in (([FIRST], FIRST), ([], "")):
        handler = await form()
        with patch(CHECK, AsyncMock(return_value=accounts)):
            done = await handler.async_step_signal(data)
        assert done["data"][CONF_SIGNAL_NUMBER] == expected


async def test_reauth_form_opens_without_the_signal_app(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN, options={CONF_SIGNAL_URL: "http://signal:8080"}, unique_id=DOMAIN
    )
    entry.add_to_hass(hass)
    with patch(CHECK, AsyncMock(side_effect=MessengerError("down"))):
        entry.async_start_reauth(hass, context={"module": "signal"})
        await hass.async_block_till_done()
        [flow] = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
        page = await hass.config_entries.flow.async_configure(flow["flow_id"])
    assert page["step_id"] == "reauth_signal" and _offered(page) == []


def test_errors_never_name_a_number(hass: HomeAssistant) -> None:
    text = f"Account {FIRST} at ws://signal/v1/receive/%2B4915550100002"
    assert _without_numbers(MessengerError(text)) == (
        "Account [number] at ws://signal/v1/receive/[number]"
    )
    # Without an entry there is nothing to store the number in
    hub = MessengerHub(hass)
    hub.remember_signal_number(FIRST)
    assert hub.take_skip_reload() is False
