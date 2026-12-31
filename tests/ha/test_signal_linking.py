"""Signal: link a new phone on purpose, ACI-only accounts, removal cleanup."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_config_flow_coverage import _open_step

from custom_components.chatassistant import async_remove_entry, const as c
from custom_components.chatassistant.messenger import MessengerHub, signal_cli
from homeassistant.config_entries import SOURCE_REAUTH
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.storage import STORAGE_DIR
from homeassistant.setup import async_setup_component

URL = "http://sig.invalid:8080"
NUM_A = "+15550000001"
NUM_B = "+15550000002"
ACI_A = "aaaaaaaa-0000-4000-8000-000000000001"
ACI_C = "cccccccc-0000-4000-8000-000000000003"
ACI_D = "dddddddd-0000-4000-8000-000000000004"
TEST_SIGNAL = "custom_components.chatassistant.config_flow.async_test_signal"


def _entry(hass: HomeAssistant, **options: Any) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=c.DOMAIN,
        data={},
        options={c.CONF_MSG_SIGNAL_ENABLED: True, c.CONF_SIGNAL_URL: URL, **options},
        unique_id=c.DOMAIN,
    )
    entry.add_to_hass(hass)
    return entry


def _module(
    hass: HomeAssistant, number: str = "", known: list[str] | None = None
) -> signal_cli.SignalModule:
    hub = MagicMock()
    hub.signal_linked.return_value = True
    return signal_cli.SignalModule(hass, hub, URL, number, known)


async def test_accounts_without_number_are_listed(hass: HomeAssistant) -> None:
    """Gateway 0.102 lists an account with only an ACI; it is not dropped."""
    client = signal_cli.SignalClient(hass, URL)
    answer = [
        {"number": NUM_A, "aci": ACI_A},
        {"number": "", "aci": ACI_C},
        {"number": None, "aci": ""},
        {"number": "", "aci": "not-an-aci"},
        {"number": "+15550000008", "aci": "not-an-aci"},
        "+15550000009",
        "<",
        5,
    ]
    with patch.object(client, "request", AsyncMock(return_value=answer)):
        assert await client.account_identities() == {
            NUM_A: ACI_A, ACI_C: ACI_C, "+15550000008": None, "+15550000009": None,
        }


@pytest.mark.parametrize("answer", ["<html>login</html>", {"error": "x"}, None])
async def test_no_account_list_decides_nothing(hass: HomeAssistant, answer: Any) -> None:
    """A proxy page with HTTP 200 is no account list: nothing is picked."""
    client = signal_cli.SignalClient(hass, URL)
    with (
        patch.object(client, "request", AsyncMock(return_value=answer)),
        pytest.raises(signal_cli.MessengerError),
    ):
        await client.account_identities()
    mod = _module(hass, known=[NUM_A])
    with (
        patch.object(mod._client, "request", AsyncMock(return_value=answer)),
        pytest.raises(signal_cli.MessengerError),
    ):
        await mod._find_account()
    mod._hub.signal_linked.assert_not_called()
    assert mod._number == ""


def test_valid_account() -> None:
    """A phone number or an ACI names an account; anything else does not."""
    assert signal_cli.valid_account(NUM_A)
    assert signal_cli.valid_account(ACI_C.upper())
    assert not signal_cli.valid_account("123")
    assert not signal_cli.valid_account("not-an-aci")


async def test_link_waits_for_a_new_account(hass: HomeAssistant) -> None:
    """Existing accounts are never opened while a new phone is linked."""
    mod = _module(hass, known=[NUM_A])
    mod._client.account_identities = AsyncMock(return_value={NUM_A: ACI_A})
    assert await mod._find_account() is None
    mod._hub.signal_linked.assert_not_called()

    mod._client.account_identities = AsyncMock(
        return_value={NUM_A: ACI_A, NUM_B: None}
    )
    assert await mod._find_account() == NUM_B
    mod._hub.signal_linked.assert_called_once_with(NUM_B, URL, frozenset({NUM_A}))
    # Afterwards it behaves like a configured number
    assert mod._number == NUM_B and mod._link_known is None
    assert await mod._find_account() == NUM_B
    mod._hub.signal_linked.assert_called_once()


async def test_link_knows_accounts_by_aci(hass: HomeAssistant) -> None:
    """An account remembered by its ACI is not taken for a new one."""
    mod = _module(hass, known=[ACI_A])
    mod._client.account_identities = AsyncMock(return_value={NUM_A: ACI_A})
    assert await mod._find_account() is None


async def test_late_link_is_not_taken(hass: HomeAssistant) -> None:
    """The hub refused the link (ended meanwhile): the module opens nothing."""
    mod = _module(hass, known=[NUM_A])
    mod._hub.signal_linked.return_value = False
    mod._client.account_identities = AsyncMock(return_value={NUM_A: ACI_A, NUM_B: None})
    assert await mod._find_account() is None
    assert mod._number == "" and mod._link_known == frozenset({NUM_A})


async def test_only_account_without_number_is_not_taken(hass: HomeAssistant) -> None:
    """No link, no stored number, a single ACI-only account: ask, never guess."""
    mod = _module(hass)
    mod._client.account_identities = AsyncMock(return_value={ACI_C: ACI_C})
    assert await mod._find_account() is None
    assert mod._choose_account


async def test_link_stores_an_account_without_number(hass: HomeAssistant) -> None:
    """A link started on purpose still takes a new ACI-only account."""
    mod = _module(hass, known=[NUM_A])
    mod._client.account_identities = AsyncMock(return_value={NUM_A: ACI_A, ACI_C: ACI_C})
    assert await mod._find_account() == ACI_C
    assert mod._number == ACI_C


async def test_lost_phone_account_sends_nothing_as_another(
    hass: HomeAssistant,
) -> None:
    """The phone account is gone and only an ACI-only one is left.

    A scheduled message (sent through async_send_text) must not go out
    under the other account; the module asks for a choice instead.
    """
    mod = _module(hass)
    mod._client.account_identities = AsyncMock(return_value={ACI_C: ACI_C})
    send = AsyncMock(return_value={"timestamp": 1})
    statuses: list[tuple[str, str | None]] = []
    with (
        patch.object(
            mod,
            "_set_status",
            lambda status, error=None: statuses.append((status, error)),
        ),
        patch.object(signal_cli.asyncio, "sleep", AsyncMock(side_effect=asyncio.CancelledError)),
        pytest.raises(asyncio.CancelledError),
    ):
        await mod._run()
    assert statuses == [(signal_cli.STATUS_UNAUTHORIZED, "choose_account")]
    assert mod.account is None
    with (
        patch.object(mod._client, "request", send),
        pytest.raises(signal_cli.MessengerError),
    ):
        await mod.async_send_text("+15550000003", "scheduled")
    send.assert_not_called()


@pytest.mark.parametrize(
    "accounts",
    [
        {ACI_C: ACI_C, NUM_A: ACI_A},
        {NUM_A: ACI_A, ACI_C: ACI_C},
        {ACI_C: ACI_C, NUM_A: ACI_A, NUM_B: None},
    ],
)
async def test_without_choice_several_accounts_are_never_guessed(
    hass: HomeAssistant, accounts: dict[str, str | None]
) -> None:
    """No stored number and several accounts: nothing goes out until one is chosen.

    Gateway 0.102 also lists accounts without a number, possibly first.
    """
    mod = _module(hass)
    mod._client.account_identities = AsyncMock(return_value=accounts)
    assert await mod._find_account() is None
    assert mod._choose_account


async def test_several_accounts_without_number_ask_for_a_choice(
    hass: HomeAssistant,
) -> None:
    """Never guess between accounts without a number: ask in the options."""
    mod = _module(hass)
    mod._client.account_identities = AsyncMock(
        return_value={ACI_C: ACI_C, ACI_D: ACI_D}
    )
    assert await mod._find_account() is None
    assert mod._choose_account
    statuses: list[tuple[str, str | None]] = []
    with (
        patch.object(
            mod,
            "_set_status",
            lambda status, error=None: statuses.append((status, error)),
        ),
        patch.object(signal_cli.asyncio, "sleep", AsyncMock(side_effect=asyncio.CancelledError)),
        pytest.raises(asyncio.CancelledError),
    ):
        await mod._run()
    assert statuses == [(signal_cli.STATUS_UNAUTHORIZED, "choose_account")]
    # No account at all: waiting for a link, as before
    mod._client.account_identities = AsyncMock(return_value={})
    assert await mod._find_account() is None
    assert not mod._choose_account


async def test_hub_stores_the_linked_account(hass: HomeAssistant) -> None:
    """The new account replaces the empty number and ends the link."""
    entry = _entry(hass, **{c.CONF_SIGNAL_NUMBER: "", c.CONF_SIGNAL_LINK_KNOWN: [NUM_A]})
    hub = MessengerHub(hass)
    known = frozenset({NUM_A})
    # no entry yet: nothing happens
    assert not hub.signal_linked(NUM_B, URL, known)
    hub._entry = entry
    assert hub.signal_linked(NUM_B, URL, known)
    assert entry.options[c.CONF_SIGNAL_NUMBER] == NUM_B
    assert c.CONF_SIGNAL_LINK_KNOWN not in entry.options
    assert entry.options[c.CONF_SIGNAL_URL] == URL

    hub._stopping = True
    assert not hub.signal_linked(NUM_A, URL, known)
    assert entry.options[c.CONF_SIGNAL_NUMBER] == NUM_B


@pytest.mark.parametrize(
    ("options", "url", "known"),
    [
        # The user chose an account and ended the link meanwhile
        ({c.CONF_SIGNAL_NUMBER: NUM_A, c.CONF_SIGNAL_LINK_KNOWN: None}, URL, [NUM_A]),
        # A number is stored although the link marker is still there
        ({c.CONF_SIGNAL_NUMBER: NUM_A, c.CONF_SIGNAL_LINK_KNOWN: [NUM_A]}, URL, [NUM_A]),
        # A newer link with other known accounts
        ({c.CONF_SIGNAL_NUMBER: "", c.CONF_SIGNAL_LINK_KNOWN: [NUM_A, NUM_B]}, URL, [NUM_A]),
        # Signal was turned off during the link
        ({c.CONF_MSG_SIGNAL_ENABLED: False, c.CONF_SIGNAL_NUMBER: "", c.CONF_SIGNAL_LINK_KNOWN: [NUM_A]}, URL, [NUM_A]),
        # A link for another gateway
        ({c.CONF_SIGNAL_NUMBER: "", c.CONF_SIGNAL_LINK_KNOWN: [NUM_A]}, "http://other.invalid:8080", [NUM_A]),
    ],
)
async def test_hub_ignores_a_link_that_is_no_longer_active(
    hass: HomeAssistant, options: dict[str, Any], url: str, known: list[str]
) -> None:
    """A late answer of an ended link never overwrites the chosen account."""
    entry = _entry(hass, **options)
    before = dict(entry.options)
    hub = MessengerHub(hass)
    hub._entry = entry
    assert not hub.signal_linked(ACI_C, url, frozenset(known))
    assert dict(entry.options) == before


async def test_late_link_after_a_manual_choice_keeps_the_choice(
    hass: HomeAssistant,
) -> None:
    """The account query of a link answers after the user chose an account."""
    entry = _entry(hass, **{c.CONF_SIGNAL_NUMBER: "", c.CONF_SIGNAL_LINK_KNOWN: [NUM_A]})
    hub = MessengerHub(hass)
    hub._entry = entry
    with patch.object(signal_cli.SignalModule, "async_start", AsyncMock()):
        await hub.async_start(dict(entry.options))
    mod = hub.modules["signal"]
    assert isinstance(mod, signal_cli.SignalModule)
    # Meanwhile the options flow stored account A and ended the link
    hass.config_entries.async_update_entry(
        entry,
        options={**entry.options, c.CONF_SIGNAL_NUMBER: NUM_A, c.CONF_SIGNAL_LINK_KNOWN: None},
    )
    mod._client.account_identities = AsyncMock(return_value={NUM_A: ACI_A, NUM_B: None})
    assert await mod._find_account() is None
    assert entry.options[c.CONF_SIGNAL_NUMBER] == NUM_A
    await hub.async_stop()


async def test_hub_passes_the_link_to_the_module(hass: HomeAssistant) -> None:
    """The module is built with the accounts to skip."""
    hub = MessengerHub(hass)
    options = {
        c.CONF_MSG_SIGNAL_ENABLED: True,
        c.CONF_SIGNAL_URL: URL,
        c.CONF_SIGNAL_NUMBER: "",
        c.CONF_SIGNAL_LINK_KNOWN: [NUM_A],
    }
    with patch.object(signal_cli.SignalModule, "async_start", AsyncMock()):
        await hub.async_start(options)
    mod = hub.modules["signal"]
    assert isinstance(mod, signal_cli.SignalModule)
    assert mod._link_known == frozenset({NUM_A})
    await hub.async_stop()


async def _signal_step(hass: HomeAssistant, entry: MockConfigEntry, **form: Any) -> Any:
    step = await _open_step(hass, entry.entry_id, "signal")
    return await hass.config_entries.options.async_configure(
        step["flow_id"],
        {c.CONF_MSG_SIGNAL_ENABLED: True, c.CONF_SIGNAL_URL: URL, **form},
    )


async def test_options_link_remembers_existing_accounts(hass: HomeAssistant) -> None:
    """"Link to phone" with an account present waits for a new one."""
    entry = _entry(hass, **{c.CONF_SIGNAL_NUMBER: NUM_A})
    with (
        patch(TEST_SIGNAL, AsyncMock(return_value=[NUM_B, NUM_A])),
        patch.object(hass.config_entries, "async_reload", AsyncMock(return_value=True)),
    ):
        result = await _signal_step(
            hass, entry, **{c.CONF_SIGNAL_NUMBER: NUM_A, "signal_action": "link"}
        )
        assert result["type"] is FlowResultType.CREATE_ENTRY
        assert entry.options[c.CONF_SIGNAL_NUMBER] == ""
        assert entry.options[c.CONF_SIGNAL_LINK_KNOWN] == [NUM_A, NUM_B]

        # Saving again without a number keeps waiting for the phone
        result = await _signal_step(
            hass, entry, **{c.CONF_SIGNAL_NUMBER: "", "signal_action": "keep"}
        )
        assert entry.options[c.CONF_SIGNAL_LINK_KNOWN] == [NUM_A, NUM_B]

        # Choosing an existing account ends the link
        result = await _signal_step(
            hass, entry, **{c.CONF_SIGNAL_NUMBER: NUM_B, "signal_action": "keep"}
        )
        assert result["type"] is FlowResultType.CREATE_ENTRY
        assert entry.options[c.CONF_SIGNAL_NUMBER] == NUM_B
        assert entry.options[c.CONF_SIGNAL_LINK_KNOWN] is None


async def test_options_accept_an_aci_account(hass: HomeAssistant) -> None:
    """An account without a number can be chosen, but not registered again."""
    entry = _entry(hass, **{c.CONF_SIGNAL_NUMBER: ""})
    with (
        patch(TEST_SIGNAL, AsyncMock(return_value=[ACI_C])),
        patch.object(hass.config_entries, "async_reload", AsyncMock(return_value=True)),
    ):
        bad = await _signal_step(
            hass, entry, **{c.CONF_SIGNAL_NUMBER: ACI_C, "signal_action": "register"}
        )
        assert bad["errors"] == {c.CONF_SIGNAL_NUMBER: "telegram_invalid_phone"}
        ok = await hass.config_entries.options.async_configure(
            bad["flow_id"],
            {
                c.CONF_MSG_SIGNAL_ENABLED: True,
                c.CONF_SIGNAL_URL: URL,
                c.CONF_SIGNAL_NUMBER: ACI_C,
                "signal_action": "keep",
            },
        )
        assert ok["type"] is FlowResultType.CREATE_ENTRY
        assert entry.options[c.CONF_SIGNAL_NUMBER] == ACI_C


async def test_options_never_take_an_aci_account_unasked(hass: HomeAssistant) -> None:
    """Saving without a number keeps the only phone account, not an ACI-only one."""
    entry = _entry(hass, **{c.CONF_SIGNAL_NUMBER: ""})
    keep = {c.CONF_SIGNAL_NUMBER: "", "signal_action": "keep"}
    with patch.object(hass.config_entries, "async_reload", AsyncMock(return_value=True)):
        with patch(TEST_SIGNAL, AsyncMock(return_value=[ACI_C])):
            asked = await _signal_step(hass, entry, **keep)
        assert asked["errors"] == {c.CONF_SIGNAL_NUMBER: "signal_choose_account"}
        # The account can be picked from a list, nobody knows its ID by heart
        field = asked["data_schema"].schema[c.CONF_SIGNAL_NUMBER]
        assert field.config["options"] == [ACI_C]
        with patch(TEST_SIGNAL, AsyncMock(return_value=[NUM_A])):
            saved = await _signal_step(hass, entry, **keep)
        assert saved["type"] is FlowResultType.CREATE_ENTRY
        assert entry.options[c.CONF_SIGNAL_NUMBER] == NUM_A


async def test_two_new_accounts_during_a_link_ask_for_a_choice(
    hass: HomeAssistant,
) -> None:
    """Nothing tells which one the phone linked: store neither."""
    mod = _module(hass, known=[])
    mod._client.account_identities = AsyncMock(return_value={NUM_A: ACI_A, NUM_B: None})
    assert await mod._find_account() is None
    assert mod._choose_account and mod._number == ""
    mod._hub.signal_linked.assert_not_called()


async def test_another_app_address_ends_a_link(hass: HomeAssistant) -> None:
    """Accounts of another Signal app are not new just because of an old link."""
    entry = _entry(
        hass, **{c.CONF_SIGNAL_NUMBER: "", c.CONF_SIGNAL_LINK_KNOWN: [NUM_A]}
    )
    other = {
        c.CONF_SIGNAL_NUMBER: "",
        c.CONF_SIGNAL_URL: "http://other.invalid:8080",
        "signal_action": "keep",
    }
    with patch.object(hass.config_entries, "async_reload", AsyncMock(return_value=True)):
        with patch(TEST_SIGNAL, AsyncMock(return_value=[NUM_A, NUM_B])):
            asked = await _signal_step(hass, entry, **other)
        assert asked["errors"] == {c.CONF_SIGNAL_NUMBER: "signal_choose_account"}
        with patch(TEST_SIGNAL, AsyncMock(return_value=[NUM_B])):
            saved = await _signal_step(hass, entry, **other)
        assert saved["type"] is FlowResultType.CREATE_ENTRY
        assert entry.options[c.CONF_SIGNAL_NUMBER] == NUM_B
        assert entry.options[c.CONF_SIGNAL_LINK_KNOWN] is None


async def test_reauth_can_link_again(hass: HomeAssistant) -> None:
    """The repair offers a real way to the QR code."""
    entry = _entry(hass, **{c.CONF_SIGNAL_NUMBER: NUM_A})
    with patch(TEST_SIGNAL, AsyncMock(return_value=[NUM_B])):
        result = await hass.config_entries.flow.async_init(
            c.DOMAIN,
            context={
                "source": SOURCE_REAUTH,
                "entry_id": entry.entry_id,
                "module": "signal",
            },
            data=dict(entry.data),
        )
    assert result["step_id"] == "reauth_signal"
    with (
        patch(TEST_SIGNAL, AsyncMock(return_value=[NUM_B])),
        patch.object(hass.config_entries, "async_reload", AsyncMock(return_value=True)),
    ):
        done = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {c.CONF_SIGNAL_URL: URL, c.CONF_SIGNAL_NUMBER: "", "signal_relink": True},
        )
    assert done["type"] is FlowResultType.ABORT
    assert done["reason"] == "reauth_successful"
    assert entry.options[c.CONF_SIGNAL_NUMBER] == ""
    assert entry.options[c.CONF_SIGNAL_LINK_KNOWN] == [NUM_B]


async def test_reauth_with_existing_number_ends_a_link(hass: HomeAssistant) -> None:
    """Picking an existing account in the repair clears a pending link."""
    entry = _entry(
        hass, **{c.CONF_SIGNAL_NUMBER: "", c.CONF_SIGNAL_LINK_KNOWN: [NUM_A]}
    )
    with patch(TEST_SIGNAL, AsyncMock(return_value=[NUM_B])):
        result = await hass.config_entries.flow.async_init(
            c.DOMAIN,
            context={"source": SOURCE_REAUTH, "entry_id": entry.entry_id, "module": "signal"},
            data=dict(entry.data),
        )
    with (
        patch(TEST_SIGNAL, AsyncMock(return_value=[NUM_A])),
        patch.object(hass.config_entries, "async_reload", AsyncMock(return_value=True)),
    ):
        done = await hass.config_entries.flow.async_configure(
            result["flow_id"], {c.CONF_SIGNAL_URL: URL, c.CONF_SIGNAL_NUMBER: NUM_A}
        )
    assert done["reason"] == "reauth_successful"
    assert entry.options[c.CONF_SIGNAL_NUMBER] == NUM_A
    assert entry.options[c.CONF_SIGNAL_LINK_KNOWN] is None


async def test_removal_deletes_only_signal_histories(hass: HomeAssistant) -> None:
    """Removing the integration deletes the histories of every account."""
    folder = Path(hass.config.path(STORAGE_DIR))
    folder.mkdir(parents=True, exist_ok=True)
    key = c.SIGNAL_HISTORY_STORE_KEY
    gone = [key, f"{key}.0123456789abcdef", f"{key}_accounts"]
    kept = [
        f"{key}_other",
        f"{key}.manual-backup",
        f"{key}.0123456789ABCDEF",
        f"{key}_accounts.bak",
        f"{c.DOMAIN}.scheduled",
        "core.config_entries",
    ]
    for name in gone + kept:
        (folder / name).write_text("{}")
    entry = _entry(hass)
    await async_remove_entry(hass, entry)
    assert sorted(p.name for p in folder.iterdir() if p.name in gone + kept) == sorted(kept)
    # Nothing to delete is fine as well
    await async_remove_entry(hass, entry)


async def test_removal_survives_a_file_error(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """A file that cannot be deleted does not break the removal."""
    folder = Path(hass.config.path(STORAGE_DIR))
    folder.mkdir(parents=True, exist_ok=True)
    key = c.SIGNAL_HISTORY_STORE_KEY
    names = [key, f"{key}.0123456789abcdef", f"{key}_accounts"]
    for name in names:
        (folder / name).write_text("{}")
    unlink = Path.unlink

    def fail_first(path: Path, missing_ok: bool = False) -> None:
        if path.name == key:
            raise PermissionError("denied")
        unlink(path, missing_ok=missing_ok)

    with patch.object(Path, "unlink", fail_first):
        await signal_cli.async_remove_history(hass)
    assert "Could not delete the Signal chat history" in caplog.text
    # The other files are still deleted
    assert sorted(p.name for p in folder.iterdir() if p.name in names) == [key]
    # An error listing the folder is logged as well
    with patch.object(Path, "glob", side_effect=PermissionError("denied")):
        await signal_cli.async_remove_history(hass)


async def test_only_removal_deletes_histories(hass: HomeAssistant) -> None:
    """Turning Signal off, reloading or unloading keeps every history."""
    assert await async_setup_component(hass, "http", {})
    folder = Path(hass.config.path(STORAGE_DIR))
    folder.mkdir(parents=True, exist_ok=True)
    key = c.SIGNAL_HISTORY_STORE_KEY
    files = [key, f"{key}.0123456789abcdef", f"{key}_accounts"]
    for name in files:
        (folder / name).write_text("{}")

    def present() -> list[str]:
        return sorted(p.name for p in folder.iterdir() if p.name in files)

    entry = _entry(hass, **{c.CONF_SIGNAL_NUMBER: NUM_A})
    with (
        patch.object(signal_cli.SignalModule, "async_start", AsyncMock()),
        patch.object(signal_cli.SignalModule, "async_stop", AsyncMock()),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, c.CONF_MSG_SIGNAL_ENABLED: False}
        )
        await hass.async_block_till_done()
        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
        assert present() == sorted(files)

        await hass.config_entries.async_remove(entry.entry_id)
        await hass.async_block_till_done()
    assert present() == []


async def test_link_during_setup_keeps_receiving(hass: HomeAssistant) -> None:
    """The phone is linked while the entry still sets up.

    The options are stored before the update listener exists, so no reload
    follows: the receive loop binds the new account itself.
    """
    assert await async_setup_component(hass, "http", {})
    entry = _entry(hass, **{c.CONF_SIGNAL_NUMBER: "", c.CONF_SIGNAL_LINK_KNOWN: [NUM_A]})
    linked = asyncio.Event()
    bound = asyncio.Event()
    store_link = MessengerHub.signal_linked
    forward = hass.config_entries.async_forward_entry_setups

    def signal_linked(hub: MessengerHub, *args: Any) -> bool:
        stored = store_link(hub, *args)
        linked.set()
        return stored

    async def late_platforms(*args: Any) -> None:
        # The platforms are slow: the link arrives first
        await linked.wait()
        await forward(*args)

    async def receive(_mod: signal_cli.SignalModule) -> None:
        bound.set()
        await asyncio.Event().wait()

    with (
        patch.object(MessengerHub, "signal_linked", signal_linked),
        patch.object(hass.config_entries, "async_forward_entry_setups", late_platforms),
        patch.object(
            signal_cli.SignalClient,
            "account_identities",
            AsyncMock(return_value={NUM_A: ACI_A, NUM_B: ACI_C}),
        ),
        patch.object(signal_cli.SignalModule, "_refresh_edit_capability", receive),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await asyncio.wait_for(bound.wait(), 5)
        mod = entry.runtime_data.messenger_hub.modules["signal"]
        assert isinstance(mod, signal_cli.SignalModule)
        assert entry.options[c.CONF_SIGNAL_NUMBER] == NUM_B
        assert mod.account_ids == (ACI_C, NUM_B)
        assert mod._task is not None and not mod._task.done()
        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


async def test_two_new_accounts_during_a_link_ask_for_a_choice(
    hass: HomeAssistant,
) -> None:
    """Nothing tells which one the phone linked: store neither."""
    mod = _module(hass, known=[])
    mod._client.account_identities = AsyncMock(
        return_value={NUM_A: ACI_A, NUM_B: None}
    )
    assert await mod._find_account() is None
    assert mod._choose_account and mod._number == ""
    mod._hub.signal_linked.assert_not_called()


async def test_another_app_address_ends_a_link(hass: HomeAssistant) -> None:
    """Accounts of another Signal app are not new just because of an old link."""
    entry = _entry(hass, **{c.CONF_SIGNAL_NUMBER: "", c.CONF_SIGNAL_LINK_KNOWN: [NUM_A]})
    with (
        patch.object(hass.config_entries, "async_reload", AsyncMock(return_value=True)),
        patch(TEST_SIGNAL, AsyncMock(return_value=[NUM_A, NUM_B])),
    ):
        same = await _signal_step(hass, entry, signal_action="keep")
        assert same["type"] is FlowResultType.CREATE_ENTRY
        # Still waiting for the phone at the same app
        assert entry.options[c.CONF_SIGNAL_LINK_KNOWN] == [NUM_A]
        step = await _open_step(hass, entry.entry_id, "signal")
        other = await hass.config_entries.options.async_configure(
            step["flow_id"],
            {
                c.CONF_MSG_SIGNAL_ENABLED: True,
                c.CONF_SIGNAL_URL: "http://other.invalid:8080",
                "signal_action": "keep",
            },
        )
    assert other["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[c.CONF_SIGNAL_URL] == "http://other.invalid:8080"
    assert entry.options[c.CONF_SIGNAL_LINK_KNOWN] is None


async def test_turning_off_with_another_address_ends_a_link(
    hass: HomeAssistant,
) -> None:
    """Switching Signal off and the app address at once also ends the link."""
    entry = _entry(hass, **{c.CONF_SIGNAL_NUMBER: "", c.CONF_SIGNAL_LINK_KNOWN: [NUM_A]})
    with patch.object(
        hass.config_entries, "async_reload", AsyncMock(return_value=True)
    ):
        step = await _open_step(hass, entry.entry_id, "signal")
        off = await hass.config_entries.options.async_configure(
            step["flow_id"],
            {
                c.CONF_MSG_SIGNAL_ENABLED: False,
                c.CONF_SIGNAL_URL: "http://other.invalid:8080",
                "signal_action": "keep",
            },
        )
    assert off["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[c.CONF_SIGNAL_LINK_KNOWN] is None
