"""Signal keeps a separate history file per account."""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from custom_components.chatassistant.messenger import MessengerHub, signal_cli
from custom_components.chatassistant.messenger.base import (
    MessengerError,
    MessengerSendUnconfirmedError,
    OutgoingMedia,
)
from homeassistant.const import EVENT_HOMEASSISTANT_FINAL_WRITE
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

KEY = signal_cli.SIGNAL_HISTORY_STORE_KEY
INDEX = signal_cli._INDEX_KEY
NUM_A = "+15550000001"
NUM_B = "+15550000002"
ACI_A = "aaaaaaaa-0000-4000-8000-000000000001"
ACI_B = "bbbbbbbb-0000-4000-8000-000000000002"
CHAT_A = {"u:peer-a": {"name": "Peer A", "messages": [{"id": "1", "text": "a"}]}}
CHAT_B = {"u:peer-b": {"name": "Peer B", "messages": [{"id": "2", "text": "b"}]}}


def _stored(hass_storage: dict[str, Any], key: str = KEY) -> dict[str, Any]:
    data: dict[str, Any] = hass_storage[key]["data"]
    return data


def _put(hass_storage: dict[str, Any], key: str, data: dict[str, Any]) -> None:
    hass_storage[key] = {"version": 1, "key": key, "data": data}


def _module(hass: HomeAssistant, number: str = "") -> signal_cli.SignalModule:
    hub = MagicMock()
    hub.is_deleted.return_value = False
    return signal_cli.SignalModule(hass, hub, "http://example.invalid", number)


async def _start(
    hass: HomeAssistant, number: str = "", mod: signal_cli.SignalModule | None = None
) -> signal_cli.SignalModule:
    mod = mod or _module(hass, number)
    with patch.object(mod, "_run", AsyncMock()):
        await mod.async_start()
    return mod


async def _bind(
    mod: signal_cli.SignalModule, accounts: dict[str, str | None]
) -> signal_cli.SignalModule:
    """Bind as _run does; on another account, swap as the hub does.

    Returns the instance that serves the account.
    """
    if mod._number and mod._number not in accounts:
        # The module keeps its account: only a choice switches to another one
        mod._number = next(filter(signal_cli.valid_phone, accounts))
    mod._client.account_identities = AsyncMock(return_value=accounts)
    account = await mod._find_account()
    assert account is not None
    if await mod._bind_account(account):
        return mod
    hub = mod._hub
    assert isinstance(hub, MagicMock)
    old, new = hub.replace_module.call_args.args
    assert old is mod and not new._show_last and new._number == mod._number
    hub.replace_module.reset_mock()
    await mod.async_stop()
    return await _bind(await _start(mod.hass, mod=new), accounts)


async def _connect(
    hass: HomeAssistant, accounts: dict[str, str | None], number: str = ""
) -> signal_cli.SignalModule:
    return await _bind(await _start(hass, number), accounts)


def _entries(hass_storage: dict[str, Any]) -> list[dict[str, str]]:
    entries: list[dict[str, str]] = _stored(hass_storage, INDEX)["entries"]
    return entries


def _history_keys(hass_storage: dict[str, Any]) -> set[str]:
    return {k for k in hass_storage if k == KEY or k.startswith(f"{KEY}.")}


def _files_in(hass_storage: dict[str, Any]) -> Any:
    """Let the index rebuild see the mocked storage instead of the disk."""
    return patch.object(
        signal_cli, "_history_files", lambda _folder: sorted(_history_keys(hass_storage))
    )


async def test_single_account_keeps_old_history(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """The usual update: one account, its history is there and stays in place."""
    _put(hass_storage, KEY, {"chats": CHAT_A, "names": {"x": "X"}})
    mod = await _connect(hass, {NUM_A: ACI_A})
    assert mod._chats == CHAT_A and mod._names == {"x": "X"}
    await mod.async_stop()
    assert _stored(hass_storage)["chats"] == CHAT_A
    assert _stored(hass_storage)["account"] == {"aci": ACI_A, "number": NUM_A}
    assert _entries(hass_storage) == [{"key": KEY, "number": NUM_A, "aci": ACI_A}]
    # After a restart the history is shown before the gateway answers
    again = await _start(hass)
    assert again._chats == CHAT_A


async def test_unclear_old_history_is_set_aside(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """With several accounts the old history is neither shown nor touched."""
    old = {"chats": CHAT_A, "attachment_cleanup": ["att1"]}
    _put(hass_storage, KEY, old)
    mod = await _connect(hass, {NUM_A: ACI_A, NUM_B: ACI_B}, NUM_B)
    assert mod._chats == {} and mod._attachment_cleanup == set()
    mod._chats = dict(CHAT_B)
    await mod.async_stop()
    assert _stored(hass_storage) == old
    assert _stored(hass_storage, INDEX)["legacy"] == "set_aside"
    # A later single account does not get it either
    other = await _connect(hass, {NUM_A: ACI_A}, NUM_A)
    assert other._chats == {}
    await other.async_stop()
    assert _stored(hass_storage) == old


async def test_fresh_install_with_several_accounts(hass: HomeAssistant) -> None:
    """Nothing to take over: the chosen account just gets its own file."""
    mod = await _connect(hass, {NUM_A: ACI_A, NUM_B: ACI_B}, NUM_A)
    assert mod._chats == {}
    assert mod._history_key is not None and mod._history_key.startswith(f"{KEY}.")
    assert NUM_A not in mod._history_key and ACI_A not in mod._history_key


async def test_switching_accounts_never_moves_a_file(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """A to B to A: a new instance each time, every file keeps its own account."""
    _put(hass_storage, KEY, {"chats": CHAT_A})
    mod_a = await _connect(hass, {NUM_A: ACI_A})
    mod_b = await _bind(mod_a, {NUM_B: ACI_B})
    assert mod_b is not mod_a and mod_b._chats == {}
    assert _stored(hass_storage)["chats"] == CHAT_A
    mod_b._chats = dict(CHAT_B)
    mod_b._save()
    mod_a2 = await _bind(mod_b, {NUM_A: ACI_A})
    assert mod_a2._chats == CHAT_A
    keys = _history_keys(hass_storage)
    assert len(keys) == 2
    (key_b,) = keys - {KEY}
    assert _stored(hass_storage, key_b)["chats"] == CHAT_B
    assert _stored(hass_storage)["chats"] == CHAT_A
    await mod_a2.async_stop()
    assert _history_keys(hass_storage) == keys


async def test_pending_save_writes_its_own_file(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """A delayed save from before a switch still writes the old account's data."""
    _put(hass_storage, KEY, {"chats": CHAT_A})
    mod_a = await _connect(hass, {NUM_A: ACI_A})
    mod_a._chats["u:late"] = {"messages": []}
    mod_a._save()
    mod_b = await _bind(mod_a, {NUM_B: ACI_B})
    mod_b._chats = dict(CHAT_B)
    mod_b._save()
    # Write everything still pending, as on shutdown
    hass.bus.async_fire(EVENT_HOMEASSISTANT_FINAL_WRITE)
    await hass.async_block_till_done()
    assert set(_stored(hass_storage)["chats"]) == {"u:peer-a", "u:late"}
    assert mod_b._history_key is not None
    assert _stored(hass_storage, mod_b._history_key)["chats"] == CHAT_B


async def test_lost_index_write_is_noticed_and_retried(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Store only logs a failed write: the index is read back before use."""
    _put(hass_storage, KEY, {"chats": CHAT_A})
    mod = await _start(hass)
    with (
        patch.object(mod._index_store, "async_save", AsyncMock()),
        pytest.raises(OSError),
    ):
        await _bind(mod, {NUM_A: ACI_A})
    assert mod._history_key is None and mod._chats == {}
    assert mod._index == {"entries": []}
    assert INDEX not in hass_storage
    # The next attempt still sees a change to write
    assert await _bind(mod, {NUM_A: ACI_A}) is mod
    assert mod._chats == CHAT_A
    assert _entries(hass_storage) == [{"key": KEY, "number": NUM_A, "aci": ACI_A}]


async def test_failed_history_read_loads_nothing(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """An unreadable history file is neither shown nor overwritten."""
    _put(hass_storage, KEY, {"chats": CHAT_A})
    mod = _module(hass, NUM_A)
    load = AsyncMock(side_effect=HomeAssistantError("broken"))
    with (
        patch.object(signal_cli.Store, "async_load", load),
        pytest.raises(HomeAssistantError),
    ):
        await mod._async_open_history(KEY)
    assert mod._chats == {} and mod._history_key is None
    await mod.async_stop()
    assert _stored(hass_storage) == {"chats": CHAT_A}


async def test_open_history_only_once(hass: HomeAssistant) -> None:
    """An instance never swaps its file: a second key is ignored."""
    mod = await _connect(hass, {NUM_A: ACI_A}, NUM_A)
    key = mod._history_key
    await mod._async_open_history(f"{KEY}.0123456789abcdef")
    assert mod._history_key == key


async def test_missing_aci_keeps_the_known_one(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """A gateway answer without ACI finds the account by number, forgets nothing."""
    _put(hass_storage, KEY, {"chats": CHAT_A})
    mod = await _connect(hass, {NUM_A: ACI_A})
    await mod.async_stop()
    again = await _connect(hass, {NUM_A: None})
    assert again._chats == CHAT_A
    assert again._by_number[NUM_A] == ACI_A
    assert _entries(hass_storage) == [{"key": KEY, "number": NUM_A, "aci": ACI_A}]


async def test_number_only_entry_learns_the_aci(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """An older gateway gave no ACI; the number decides until it does."""
    _put(hass_storage, KEY, {"chats": CHAT_A})
    mod = await _connect(hass, {NUM_A: None})
    assert mod._chats == CHAT_A
    await mod.async_stop()
    again = await _connect(hass, {NUM_A: ACI_A})
    assert again._chats == CHAT_A
    assert _entries(hass_storage) == [{"key": KEY, "number": NUM_A, "aci": ACI_A}]


async def test_same_aci_with_new_number_keeps_history(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """A changed phone number is still the same account."""
    _put(hass_storage, KEY, {"chats": CHAT_A})
    mod = await _connect(hass, {NUM_A: ACI_A})
    await mod.async_stop()
    again = await _connect(hass, {NUM_B: ACI_A})
    assert again._chats == CHAT_A
    assert _entries(hass_storage) == [{"key": KEY, "number": NUM_B, "aci": ACI_A}]


async def test_number_registered_again_is_another_account(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Same number with another ACI: old chats stay apart, in their file."""
    _put(hass_storage, KEY, {"chats": CHAT_A})
    mod = await _connect(hass, {NUM_A: ACI_A})
    await mod.async_stop()
    again = await _connect(hass, {NUM_A: ACI_B})
    assert again._chats == {}
    assert again._history_key != KEY
    assert _stored(hass_storage)["chats"] == CHAT_A
    assert len(_entries(hass_storage)) == 2


async def test_switch_starts_with_an_empty_mapping(hass: HomeAssistant) -> None:
    """Numbers, contacts and groups of the previous account stay behind."""
    mod = await _connect(hass, {NUM_A: ACI_A})
    mod._by_number["+15550000009"] = "peer-uuid"
    mod._contacts = {"u:peer-uuid": "+15550000009"}
    mod._groups = {"g:x": {}}
    new = await _bind(mod, {NUM_B: ACI_B})
    assert new._by_number == {NUM_B: ACI_B}
    assert new._contacts == {} and new._groups == {}


async def test_files_are_private(hass: HomeAssistant) -> None:
    """Index and history files are written for the owner only."""
    mod = await _connect(hass, {NUM_A: ACI_A}, NUM_A)
    assert mod._index_store._private
    assert mod._store._private


async def test_nothing_written_before_an_account_is_known(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Before binding, saving and stopping leave every file alone."""
    _put(hass_storage, KEY, {"chats": CHAT_A})
    mod = await _start(hass)
    mod._save()
    await mod.async_stop()
    assert _stored(hass_storage) == {"chats": CHAT_A}
    assert INDEX not in hass_storage


async def test_start_survives_an_unreadable_index(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """A broken index does not stop the module; the receive loop reads it again."""
    mod = _module(hass)
    load = AsyncMock(side_effect=HomeAssistantError("broken"))
    with (
        patch.object(mod._index_store, "async_load", load),
        patch.object(mod, "_run", AsyncMock()),
    ):
        await mod.async_start()
    assert mod._history_key is None and not mod._index_loaded
    assert "Could not read the Signal history" in caplog.text


async def test_read_error_retries_instead_of_ending(hass: HomeAssistant) -> None:
    """A history error in the receive loop is retried, not the end of receiving."""
    mod = _module(hass, NUM_A)
    mod._client.account_identities = AsyncMock(return_value={NUM_A: ACI_A})
    calls = 0
    errors: list[str | None] = []

    async def bind(_number: str) -> bool:
        nonlocal calls
        calls += 1
        errors.append(mod.error)
        if calls == 1:
            raise HomeAssistantError("broken")
        mod._stopping = True
        raise MessengerError("stop")

    with (
        patch.object(mod, "_bind_account", bind),
        patch.object(signal_cli.asyncio, "sleep", AsyncMock()),
    ):
        await mod._run()
    assert calls == 2
    assert errors[1] == "history_unavailable"


async def test_receive_loop_ends_for_another_account(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """The old instance asks for a swap and stops receiving at once."""
    _put(hass_storage, KEY, {"chats": CHAT_A})
    mod = await _connect(hass, {NUM_A: ACI_A})
    mod.status = signal_cli.STATUS_CONNECTED
    mod._client.account_identities = AsyncMock(return_value={NUM_B: ACI_B})
    mod._number = NUM_B  # chosen by the user
    sleep = AsyncMock()
    with patch.object(signal_cli.asyncio, "sleep", sleep):
        await mod._run()
    hub = mod._hub
    assert isinstance(hub, MagicMock)
    hub.replace_module.assert_called_once()
    assert mod.status == signal_cli.STATUS_STARTING
    sleep.assert_not_called()
    # Nothing of B was written by A's instance
    assert _entries(hass_storage) == [{"key": KEY, "number": NUM_A, "aci": ACI_A}]


async def _late_send(
    hass: HomeAssistant, hass_storage: dict[str, Any], *, meanwhile: str = ""
) -> tuple[signal_cli.SignalModule, signal_cli.SignalModule]:
    """Send on A, swap to B, then let Signal confirm the send."""
    mod = await _connect(hass, {NUM_A: ACI_A})
    mod.account = NUM_A
    mod.status = signal_cli.STATUS_CONNECTED
    gate = asyncio.Event()

    async def request(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
        await gate.wait()
        return {"timestamp": 1700000000000}

    with patch.object(mod._client, "request", request):
        send = asyncio.create_task(mod.async_send_text("n:15550000009", "hello"))
        await asyncio.sleep(0)
        new = await _bind(mod, {NUM_B: ACI_B})
        if meanwhile == "reopened":
            # A newer instance of account A has opened its file meanwhile
            again = _module(hass)
            assert mod._history_key is not None
            await again._async_open_history(mod._history_key)
        elif meanwhile == "removed":
            # The integration was removed while Signal had not answered
            await signal_cli.async_remove_history(hass)
        hub = mod._hub
        assert isinstance(hub, MagicMock)
        hub.emit.reset_mock()
        gate.set()
        with pytest.raises(MessengerSendUnconfirmedError):
            await send
    # No event: the card shows account B by now
    assert not any(
        call.args[0].get("chat_id") == "n:15550000009"
        for call in hub.emit.call_args_list
    )
    assert new._chats == {}
    return mod, new


async def test_late_send_answer_after_a_switch(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """A send confirmed after the swap is kept in the history of its account."""
    mod, _new = await _late_send(hass, hass_storage)
    assert mod._history_key is not None
    chats = _stored(hass_storage, mod._history_key)["chats"]
    assert [m["text"] for m in chats["n:15550000009"]["messages"]] == ["hello"]


async def test_late_send_does_not_overwrite_a_newer_instance(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Once a newer instance opened the file, the old one writes nothing."""
    mod, _new = await _late_send(hass, hass_storage, meanwhile="reopened")
    assert mod._history_key is not None
    stored = hass_storage.get(mod._history_key, {}).get("data", {})
    assert "n:15550000009" not in stored.get("chats", {})


async def test_late_send_after_removal_writes_nothing(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """A removed integration's history is not written back by a late send."""
    mod, _new = await _late_send(hass, hass_storage, meanwhile="removed")
    assert mod._history_key is not None
    stored = hass_storage.get(mod._history_key, {}).get("data", {})
    assert "n:15550000009" not in stored.get("chats", {})


async def test_send_keeps_the_account_it_started_with(hass: HomeAssistant) -> None:
    """A voice message converted while the account changed is not sent."""
    mod = await _connect(hass, {NUM_A: ACI_A})
    mod.account = NUM_A
    mod.status = signal_cli.STATUS_CONNECTED
    media = OutgoingMedia(data=b"ogg", mime="audio/ogg", filename="v.ogg", kind="voice")

    async def convert(*_args: Any) -> OutgoingMedia:
        mod.account = NUM_B
        return media

    request = AsyncMock()
    with (
        patch.object(signal_cli, "async_convert_voice", convert),
        patch.object(mod._client, "request", request),
        pytest.raises(MessengerError),
    ):
        await mod.async_send_media("n:15550000009", media, "")
    request.assert_not_called()


async def test_html_answer_decides_nothing(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """A proxy page instead of the account list neither binds nor sets aside."""
    _put(hass_storage, KEY, {"chats": CHAT_A})
    mod = _module(hass)
    with patch.object(
        mod._client, "request", AsyncMock(return_value="<html>login</html>")
    ), pytest.raises(MessengerError):
        await mod._find_account()
    with patch.object(
        mod._client, "request", AsyncMock(return_value=["<", NUM_A, 5])
    ):
        assert await mod._client.account_identities() == {NUM_A: None}
    assert INDEX not in hass_storage


def test_index_entries_are_matched_carefully() -> None:
    """ACI first; the number only where no other ACI is known."""
    entries = [
        {"key": "k1", "number": NUM_A, "aci": ACI_A},
        {"key": "k2", "number": NUM_B},
    ]
    assert signal_cli._find_entry(entries, NUM_B, ACI_A) is entries[0]
    assert signal_cli._find_entry(entries, NUM_A, None) is entries[0]
    assert signal_cli._find_entry(entries, NUM_A, ACI_B) is None
    assert signal_cli._find_entry(entries, NUM_B, ACI_B) is entries[1]


async def test_broken_index_entries_are_ignored(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Foreign values in the index do not count as an account or a file."""
    _put(
        hass_storage,
        INDEX,
        {
            "entries": [
                "x",
                {"number": NUM_A},
                {"key": 5},
                {"key": "", "number": NUM_A},
                {"key": "../../secrets", "number": NUM_A},
                {"key": f"{KEY}.0123456789abcdef", "number": 5},
            ]
        },
    )
    mod = _module(hass)
    await mod._async_load_index()
    assert mod._index["entries"] == [{"key": f"{KEY}.0123456789abcdef"}]


async def test_lost_index_is_rebuilt_from_the_files(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Each history file names its account, so a lost index costs nothing."""
    _put(hass_storage, KEY, {"chats": CHAT_A})
    mod_a = await _connect(hass, {NUM_A: ACI_A})
    mod_b = await _bind(mod_a, {NUM_B: ACI_B})
    mod_b._chats = dict(CHAT_B)
    await mod_b.async_stop()
    key_b = mod_b._history_key
    # A file no account ever wrote stays unused
    _put(hass_storage, f"{KEY}.ffffffffffffffff", {"chats": {}})
    del hass_storage[INDEX]
    with _files_in(hass_storage):
        again = await _connect(hass, {NUM_B: ACI_B})
        assert again._history_key == key_b and again._chats == CHAT_B
        first = await _connect(hass, {NUM_A: ACI_A})
    assert first._chats == CHAT_A
    index = _stored(hass_storage, INDEX)
    assert index["legacy"] == "adopted"
    assert {e["key"] for e in index["entries"]} == {KEY, key_b}


async def test_rebuild_without_known_files(
    hass: HomeAssistant, hass_storage: dict[str, Any], caplog: pytest.LogCaptureFixture
) -> None:
    """Only unnamed files: the old history is set aside, never guessed."""
    _put(hass_storage, KEY, {"chats": CHAT_A})
    _put(hass_storage, f"{KEY}.ffffffffffffffff", {"chats": CHAT_B})
    mod = _module(hass)
    with _files_in(hass_storage):
        await mod._async_load_index()
    assert mod._index == {"entries": []}
    # One account written by a version with an index, the old file not adopted
    _put(hass_storage, f"{KEY}.eeeeeeeeeeeeeeee", {"account": {"number": NUM_B}})
    mod = _module(hass)
    with _files_in(hass_storage), caplog.at_level(logging.WARNING):
        await mod._async_load_index()
    assert mod._index["legacy"] == "set_aside"
    assert "rebuilt from 1 files" in caplog.text


def test_history_files_on_disk(tmp_path: Path) -> None:
    """Only real history files count, not the index or moved-aside copies."""
    for name in (
        KEY,
        f"{KEY}.0123456789abcdef",
        INDEX,
        f"{KEY}.corrupt.2026-12-28",
        f"{KEY}.0123456789abcdef.corrupt.x",
        "other",
    ):
        (tmp_path / name).write_text("{}")
    assert signal_cli._history_files(tmp_path) == [KEY, f"{KEY}.0123456789abcdef"]


async def test_account_ids_follow_the_bound_account(hass: HomeAssistant) -> None:
    """The card learns of a new number even when the status stays connected."""
    mod = await _connect(hass, {NUM_A: ACI_A})
    assert mod.account_ids == (ACI_A, NUM_A)
    mod.status = signal_cli.STATUS_CONNECTED
    hub = mod._hub
    assert isinstance(hub, MagicMock)
    hub.emit.reset_mock()
    assert await _bind(mod, {NUM_A: None}) is mod
    hub.emit.assert_not_called()
    assert await _bind(mod, {NUM_B: ACI_A}) is mod
    assert mod.account_ids == (ACI_A, NUM_B)
    hub.emit.assert_called_once()
    assert hub.emit.call_args.args[0]["type"] == "status"


# ---- the hub swaps the module ----------------------------------------------


def _fake_module(key: str = "signal") -> MagicMock:
    module = MagicMock()
    module.key = key
    module.async_start = AsyncMock()
    module.async_stop = AsyncMock()
    module.as_dict.return_value = {"key": key, "status": "starting"}
    return module


async def test_hub_swaps_the_module(hass: HomeAssistant) -> None:
    """The old instance is stopped first, then the new one starts."""
    hub = MessengerHub(hass)
    old, new = _fake_module(), _fake_module()
    hub.modules["signal"] = old
    order: list[str] = []
    old.async_stop.side_effect = lambda: order.append("stop")
    new.async_start.side_effect = lambda: order.append("start")
    hub.replace_module(old, new)
    await hass.async_block_till_done()
    assert order == ["stop", "start"]
    assert hub.modules["signal"] is new
    assert not hub._start_tasks


async def test_hub_swaps_even_if_stop_fails(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """A failing stop is logged; the account switch still happens."""
    hub = MessengerHub(hass)
    old, new = _fake_module(), _fake_module()
    old.async_stop.side_effect = RuntimeError("boom")
    hub.modules["signal"] = old
    hub.replace_module(old, new)
    await hass.async_block_till_done()
    assert hub.modules["signal"] is new
    assert "did not stop cleanly" in caplog.text


async def test_hub_does_not_swap_while_stopping(hass: HomeAssistant) -> None:
    """No swap when the hub stops, restarts or the module is no longer active."""
    hub = MessengerHub(hass)
    old, new = _fake_module(), _fake_module()
    hub.replace_module(old, new)
    hub.modules["signal"] = old
    hub._stopping = True
    hub.replace_module(old, new)
    await hass.async_block_till_done()
    old.async_stop.assert_not_called()
    new.async_start.assert_not_called()


async def test_hub_stop_during_a_swap(hass: HomeAssistant) -> None:
    """Stopping the hub mid-swap cancels it; the new module never starts."""
    hub = MessengerHub(hass)
    old, new = _fake_module(), _fake_module()
    hub.modules["signal"] = old
    stopping = asyncio.Event()
    release = asyncio.Event()

    async def slow_stop() -> None:
        stopping.set()
        await release.wait()

    old.async_stop.side_effect = slow_stop
    hub.replace_module(old, new)
    await stopping.wait()
    old.async_stop.side_effect = None
    await hub.async_stop()
    new.async_start.assert_not_called()
    assert hub.modules == {}


async def test_hub_skips_a_swap_that_lost_its_module(hass: HomeAssistant) -> None:
    """A restart that replaced the module meanwhile keeps its own module."""
    hub = MessengerHub(hass)
    old, new, other = _fake_module(), _fake_module(), _fake_module()
    hub.modules["signal"] = old

    async def replaced() -> None:
        hub.modules["signal"] = other

    old.async_stop.side_effect = replaced
    hub.replace_module(old, new)
    await hass.async_block_till_done()
    assert hub.modules["signal"] is other
    new.async_start.assert_not_called()


async def test_replacement_keeps_a_running_link(hass: HomeAssistant) -> None:
    """A swapped-in instance still skips the accounts known before the link."""
    mod = signal_cli.SignalModule(
        hass, MagicMock(), "http://example.invalid", "", [NUM_A]
    )
    new = mod._replacement()
    assert new._link_known == frozenset({NUM_A}) and not new._show_last


async def _run_once(mod: signal_cli.SignalModule) -> list[tuple[str, str | None]]:
    """One pass of the receive loop; a wait ends it."""
    statuses: list[tuple[str, str | None]] = []
    with (
        patch.object(
            mod, "_set_status", lambda status, error=None: statuses.append((status, error))
        ),
        patch.object(signal_cli.asyncio, "sleep", AsyncMock(side_effect=asyncio.CancelledError)),
        patch.object(mod, "_refresh_edit_capability", AsyncMock(side_effect=asyncio.CancelledError)),
        pytest.raises(asyncio.CancelledError),
    ):
        await mod._run()
    return statuses


async def test_stored_link_binds_like_any_account(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """A link stored while another account's history is shown.

    The receive loop does not wait for a reload that may never come: the
    new account is bound as usual, here by a swap. A reload, if one comes,
    replaces both instances anyway.
    """
    shown = await _connect(hass, {NUM_A: ACI_A})
    await shown.async_stop()
    hub = MagicMock()
    hub.is_deleted.return_value = False
    hub.signal_linked.return_value = True
    mod = signal_cli.SignalModule(hass, hub, "http://example.invalid", "", [NUM_A])
    mod = await _start(hass, mod=mod)
    assert mod._history_key == KEY  # the last account's history is shown
    mod._client.account_identities = AsyncMock(
        return_value={NUM_A: ACI_A, NUM_B: ACI_B}
    )
    await mod._run()  # returns: the swapped-in instance takes over
    hub.signal_linked.assert_called_once()
    old, new = hub.replace_module.call_args.args
    assert old is mod and new._number == NUM_B and new._link_known is None
    await mod.async_stop()


async def test_swap_never_takes_an_aci_only_account(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """The phone account is gone and only an ACI-only one is left.

    No silent switch: neither this instance nor a swap binds it; the module
    asks for a choice instead.
    """
    mod = await _connect(hass, {NUM_A: ACI_A})
    mod._client.account_identities = AsyncMock(return_value={ACI_B: ACI_B})
    assert await _run_once(mod) == [(signal_cli.STATUS_UNAUTHORIZED, "not_registered")]
    mod._hub.replace_module.assert_not_called()
    assert mod._history_key == KEY and mod._chats == {}
    # A swapped-in instance follows the same rule
    new = await _start(hass, mod=mod._replacement())
    new._client.account_identities = AsyncMock(return_value={ACI_B: ACI_B})
    assert await _run_once(new) == [(signal_cli.STATUS_UNAUTHORIZED, "not_registered")]
    assert new._history_key is None
    await mod.async_stop()
    await new.async_stop()


async def test_phone_account_is_bound_after_a_swap(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """A chosen phone account is bound by a swap, next to one without a number."""
    mod = await _connect(hass, {NUM_A: ACI_A})
    swapped = await _bind(mod, {ACI_B: ACI_B, NUM_B: None})
    assert swapped is not mod and swapped.account_ids == ("", NUM_B)
    await swapped.async_stop()


async def test_index_never_opens_a_file_it_does_not_list(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """A "current" pointer without an entry is dropped, not opened."""
    _put(hass_storage, KEY, {"chats": CHAT_A})
    _put(hass_storage, INDEX, {"entries": [], "current": KEY})
    mod = await _start(hass)
    assert "current" not in mod._index
    assert mod._history_key is None and mod._chats == {}
    await mod.async_stop()


@pytest.mark.parametrize("current", [["k"], {"k": 1}, 5])
async def test_index_current_of_another_type_is_dropped(
    hass: HomeAssistant, hass_storage: dict[str, Any], current: object
) -> None:
    """A "current" that is not a text is invalid, not a crash."""
    _put(hass_storage, KEY, {"chats": CHAT_A})
    _put(hass_storage, INDEX, {"entries": [{"key": KEY}], "current": current})
    mod = await _start(hass)
    assert "current" not in mod._index
    assert mod._history_key is None and mod._chats == {}
    await mod.async_stop()


def test_a_number_of_several_accounts_is_not_guessed() -> None:
    """Without ACI, a number of two accounts gets a history of its own."""
    entries = [
        {"key": "k1", "number": NUM_A, "aci": ACI_A},
        {"key": "k2", "number": NUM_A, "aci": ACI_B},
    ]
    assert signal_cli._find_entry(entries, NUM_A, None) is None
    assert signal_cli._find_entry(entries, NUM_A, None, "k2") is None
    # The history made for this case is found again on the next start
    entries.append({"key": "k3", "number": NUM_A})
    assert signal_cli._find_entry(entries, NUM_A, None, "k3") is entries[2]
    assert signal_cli._find_entry(entries, NUM_A, None) is None
