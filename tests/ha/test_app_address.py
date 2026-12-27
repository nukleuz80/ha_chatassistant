"""Proposed address of the WAHA and Signal apps in the options flow."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.chatassistant import const as c
from custom_components.chatassistant.app_address import (
    APP_SIGNAL,
    APP_WAHA,
    async_app_url,
)
from homeassistant.config_entries import SOURCE_REAUTH
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

_HASSIO = "custom_components.chatassistant.app_address.is_hassio"
_CLIENT = "homeassistant.components.hassio.get_supervisor_client"


def _app(slug: str, state: str = "started") -> SimpleNamespace:
    return SimpleNamespace(slug=slug, state=state)


def _supervisor(hass: HomeAssistant, *apps: SimpleNamespace) -> MagicMock:
    hass.config.components.add("hassio")
    client = MagicMock()
    client.addons.list = AsyncMock(return_value=list(apps))
    return client


async def test_without_supervisor_keeps_default(hass: HomeAssistant) -> None:
    """Container and Core: no Supervisor, the default as before."""
    client = MagicMock()
    with patch(_HASSIO, return_value=False), patch(_CLIENT, return_value=client):
        assert await async_app_url(hass, APP_WAHA, None) == c.DEFAULT_WAHA_URL
        assert await async_app_url(hass, APP_SIGNAL, "") == c.DEFAULT_SIGNAL_URL
    client.addons.list.assert_not_called()


async def test_supervisor_integration_not_loaded(hass: HomeAssistant) -> None:
    """is_hassio, but the hassio integration did not load: no call."""
    client = MagicMock()
    with patch(_HASSIO, return_value=True), patch(_CLIENT, return_value=client):
        assert await async_app_url(hass, APP_WAHA, None) == c.DEFAULT_WAHA_URL
    client.addons.list.assert_not_called()


async def test_repository_app(hass: HomeAssistant) -> None:
    """Installed from a repository: its hostname, with the default port."""
    client = _supervisor(
        hass, _app("core_mosquitto"), _app("1a2b3c4d_waha"), _app("1a2b3c4d_signal")
    )
    with patch(_HASSIO, return_value=True), patch(_CLIENT, return_value=client):
        assert await async_app_url(hass, APP_WAHA, None) == "http://1a2b3c4d-waha:3000"
        assert (
            await async_app_url(hass, APP_SIGNAL, "")
            == "http://1a2b3c4d-signal:8080"
        )


async def test_old_default_is_replaced(hass: HomeAssistant) -> None:
    """The old default never resolves next to a repository app."""
    client = _supervisor(hass, _app("1a2b3c4d_waha"))
    with patch(_HASSIO, return_value=True), patch(_CLIENT, return_value=client):
        assert (
            await async_app_url(hass, APP_WAHA, c.DEFAULT_WAHA_URL + "/")
            == "http://1a2b3c4d-waha:3000"
        )


async def test_local_app_keeps_default(hass: HomeAssistant) -> None:
    """A local app answers at the default, even next to a repository app."""
    client = _supervisor(hass, _app("1a2b3c4d_waha"), _app("local_waha", "stopped"))
    with patch(_HASSIO, return_value=True), patch(_CLIENT, return_value=client):
        assert await async_app_url(hass, APP_WAHA, None) == c.DEFAULT_WAHA_URL


async def test_saved_address_is_never_replaced(hass: HomeAssistant) -> None:
    """A saved address other than the default always stays."""
    client = _supervisor(hass, _app("1a2b3c4d_waha"))
    with patch(_HASSIO, return_value=True), patch(_CLIENT, return_value=client):
        assert (
            await async_app_url(hass, APP_WAHA, " http://192.0.2.5:3000/ ")
            == "http://192.0.2.5:3000"
        )
    client.addons.list.assert_not_called()


async def test_running_app_first(hass: HomeAssistant) -> None:
    """Two repository apps: the running one, else the first by name."""
    client = _supervisor(
        hass, _app("aaaa1111_signal", "stopped"), _app("bbbb2222_signal")
    )
    with patch(_HASSIO, return_value=True), patch(_CLIENT, return_value=client):
        assert (
            await async_app_url(hass, APP_SIGNAL, None)
            == "http://bbbb2222-signal:8080"
        )
        client.addons.list.return_value = [
            _app("bbbb2222_signal", "stopped"),
            _app("aaaa1111_signal", "stopped"),
        ]
        assert (
            await async_app_url(hass, APP_SIGNAL, None)
            == "http://aaaa1111-signal:8080"
        )


async def test_no_app_or_error_keeps_default(hass: HomeAssistant) -> None:
    """No such app, or the Supervisor does not answer: the default."""
    client = _supervisor(hass, _app("core_mosquitto"), _app("1a2b3c4d_wahaplus"))
    with patch(_HASSIO, return_value=True), patch(_CLIENT, return_value=client):
        assert await async_app_url(hass, APP_WAHA, None) == c.DEFAULT_WAHA_URL
        client.addons.list.side_effect = RuntimeError("supervisor down")
        assert await async_app_url(hass, APP_WAHA, None) == c.DEFAULT_WAHA_URL


def _entry(hass: HomeAssistant, **options: Any) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=c.DOMAIN, data={}, options=dict(options), unique_id=c.DOMAIN
    )
    entry.add_to_hass(hass)
    return entry


def _default(form: Any, key: str) -> Any:
    marker = next(k for k in form["data_schema"].schema if k == key)
    return marker.default()


async def _open(hass: HomeAssistant, entry: MockConfigEntry, step: str) -> Any:
    from custom_components.chatassistant import config_flow

    res = await hass.config_entries.options.async_init(entry.entry_id)
    parent = next(k for k, steps in config_flow._MENUS.items() if step in steps)
    if step not in res["menu_options"]:
        res = await hass.config_entries.options.async_configure(
            res["flow_id"], {"next_step_id": parent}
        )
    return await hass.config_entries.options.async_configure(
        res["flow_id"], {"next_step_id": step}
    )


async def test_options_forms_propose_repository_app(hass: HomeAssistant) -> None:
    """Both forms show the detected address and save it when left empty."""
    entry = _entry(hass)
    client = _supervisor(hass, _app("1a2b3c4d_waha"), _app("1a2b3c4d_signal"))
    with (
        patch(_HASSIO, return_value=True),
        patch(_CLIENT, return_value=client),
        patch(
            "custom_components.chatassistant.config_flow.async_test_connection",
            AsyncMock(return_value=None),
        ) as waha_test,
    ):
        wa = await _open(hass, entry, "whatsapp")
        assert _default(wa, c.CONF_WAHA_URL) == "http://1a2b3c4d-waha:3000"
        assert wa["description_placeholders"] == {
            "app_url": "http://1a2b3c4d-waha:3000"
        }
        done = await hass.config_entries.options.async_configure(
            wa["flow_id"],
            {c.CONF_MSG_WHATSAPP_ENABLED: True, c.CONF_WAHA_URL: ""},
        )
        assert done["type"] is FlowResultType.CREATE_ENTRY
        assert entry.options[c.CONF_WAHA_URL] == "http://1a2b3c4d-waha:3000"
        assert waha_test.await_args.args[1] == "http://1a2b3c4d-waha:3000"

        sig = await _open(hass, entry, "signal")
        assert _default(sig, c.CONF_SIGNAL_URL) == "http://1a2b3c4d-signal:8080"
        assert sig["description_placeholders"] == {
            "app_url": "http://1a2b3c4d-signal:8080"
        }


async def test_options_forms_keep_saved_address(hass: HomeAssistant) -> None:
    """A saved address stays in the form, with or without Supervisor."""
    entry = _entry(
        hass,
        **{
            c.CONF_WAHA_URL: "http://192.0.2.5:3000",
            c.CONF_SIGNAL_URL: "http://192.0.2.5:8080",
        },
    )
    client = _supervisor(hass, _app("1a2b3c4d_waha"), _app("1a2b3c4d_signal"))
    for hassio in (True, False):
        with patch(_HASSIO, return_value=hassio), patch(_CLIENT, return_value=client):
            wa = await _open(hass, entry, "whatsapp")
            assert _default(wa, c.CONF_WAHA_URL) == "http://192.0.2.5:3000"
            hass.config_entries.options.async_abort(wa["flow_id"])
            sig = await _open(hass, entry, "signal")
            assert _default(sig, c.CONF_SIGNAL_URL) == "http://192.0.2.5:8080"
            hass.config_entries.options.async_abort(sig["flow_id"])
    client.addons.list.assert_not_called()


async def test_options_forms_without_supervisor(hass: HomeAssistant) -> None:
    """Container and Core: the forms propose the default as before."""
    entry = _entry(hass)
    with patch(_HASSIO, return_value=False):
        wa = await _open(hass, entry, "whatsapp")
        assert _default(wa, c.CONF_WAHA_URL) == c.DEFAULT_WAHA_URL
        hass.config_entries.options.async_abort(wa["flow_id"])
        sig = await _open(hass, entry, "signal")
        assert _default(sig, c.CONF_SIGNAL_URL) == c.DEFAULT_SIGNAL_URL


async def test_reauth_proposes_repository_app(hass: HomeAssistant) -> None:
    """Reauthentication replaces the old default with the detected app."""
    entry = _entry(hass, **{c.CONF_WAHA_URL: c.DEFAULT_WAHA_URL})
    client = _supervisor(hass, _app("1a2b3c4d_waha"))
    with patch(_HASSIO, return_value=True), patch(_CLIENT, return_value=client):
        form = await hass.config_entries.flow.async_init(
            c.DOMAIN,
            context={
                "source": SOURCE_REAUTH,
                "entry_id": entry.entry_id,
                "module": "whatsapp",
            },
            data=dict(entry.data),
        )
    assert form["step_id"] == "reauth_whatsapp"
    assert _default(form, c.CONF_WAHA_URL) == "http://1a2b3c4d-waha:3000"


async def test_typed_address_stays_after_an_error(hass: HomeAssistant) -> None:
    """The form keeps what the user typed when the app cannot be reached."""
    entry = _entry(hass)
    client = _supervisor(hass, _app("1a2b3c4d_waha"), _app("1a2b3c4d_signal"))
    with patch(_HASSIO, return_value=True), patch(_CLIENT, return_value=client):
        for step, enabled, key in (
            ("whatsapp", c.CONF_MSG_WHATSAPP_ENABLED, c.CONF_WAHA_URL),
            ("signal", c.CONF_MSG_SIGNAL_ENABLED, c.CONF_SIGNAL_URL),
        ):
            form = await _open(hass, entry, step)
            form = await hass.config_entries.options.async_configure(
                form["flow_id"], {enabled: True, key: "192.0.2.7:9"}
            )
            assert form["errors"] == {key: "waha_invalid_url"}
            assert _default(form, key) == "192.0.2.7:9"
            hass.config_entries.options.async_abort(form["flow_id"])
