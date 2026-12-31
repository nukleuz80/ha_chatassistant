"""Another account in a messenger: the card has to notice, without seeing its IDs."""
from __future__ import annotations

import asyncio
import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from test_live_privacy_v3 import _setup
from test_live_transcripts import DOMAIN, Card

from custom_components.chatassistant.const import (
    CONF_MSG_WHATSAPP_ENABLED,
    CONF_WAHA_URL,
)
from custom_components.chatassistant.messenger import MessengerHub
from custom_components.chatassistant.messenger.base import (
    STATUS_CONNECTED,
    STATUS_ERROR,
    STATUS_STARTING,
)
from custom_components.chatassistant.messenger.discord import DiscordModule
from custom_components.chatassistant.messenger.matrix import MatrixModule
from custom_components.chatassistant.messenger.signal_cli import SignalModule
from custom_components.chatassistant.messenger.whatsapp_waha import (
    QR_EXPIRED,
    WahaWhatsAppModule,
)
from custom_components.chatassistant.privacy import PRIVACY_KEY_STORE, UrlCipher
from homeassistant.core import HomeAssistant, is_callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store
from homeassistant.util.file import WriteError

SIGNAL = "custom_components.chatassistant.messenger.signal_cli"
PHONE_A = "15550000001@c.us"
PHONE_B = "15550000002@c.us"
# PHONE_A as one linked device reports it
DEVICE_A = "15550000001:7@c.us"


def _whatsapp(hass: Any, hub: Any) -> WahaWhatsAppModule:
    return WahaWhatsAppModule(hass, hub, "http://127.0.0.1:3000", "key", "default")


async def test_card_gets_marks_that_survive_a_restart(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """The same account keeps its marks, another one has others, no ID leaves."""
    await _setup(hass)
    hub: MessengerHub = hass.data[DOMAIN]["messenger_hub"]
    module = hub.modules["whatsapp"] = _whatsapp(hass, hub)
    card = Card(await hass_ws_client(), "card")
    assert (await card.cmd("chatassistant/messenger/subscribe"))["success"]
    (unknown,) = (await card.cmd("chatassistant/messenger/modules"))["result"]
    assert "account" not in unknown

    module._note_account({"id": PHONE_A, "lid": "1@lid"})
    module._set_status("WORKING")
    module._set_status("STARTING")
    module._set_status("WORKING")
    module._note_account({"id": PHONE_B})
    await card.drain()
    first, lost, back, other = card.events
    assert [event["status"] for event in card.events] == [
        STATUS_CONNECTED, STATUS_STARTING, STATUS_CONNECTED, STATUS_CONNECTED,
    ]
    assert first["account"] == lost["account"] == back["account"]
    assert len(set(first["account"])) == 2 and all(first["account"])
    assert other["account"][0] not in first["account"] and other["account"][1] == ""
    (listed,) = (await card.cmd("chatassistant/messenger/modules"))["result"]
    assert listed["account"] == other["account"]
    sent = json.dumps([card.events, listed])
    assert not [known for known in (PHONE_A, PHONE_B, "1@lid") if known in sent]

    # A new process reads the same local key
    again = MessengerHub(hass)
    await again._cipher.async_load()
    assert again.describe(module)["account"] == other["account"]


async def test_signal_reports_its_account_and_a_change(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """ACI and number keep their positions, also without a new status.

    Another account is served by a new instance (the hub swaps it in), which
    reports its own marks.
    """
    await _setup(hass)
    hub: MessengerHub = hass.data[DOMAIN]["messenger_hub"]
    module = hub.modules["signal"] = SignalModule(
        hass, hub, "http://127.0.0.1:8080", "+15550000001"
    )
    card = Card(await hass_ws_client(), "card")
    assert (await card.cmd("chatassistant/messenger/subscribe"))["success"]

    # The gateway closes the connection each time: the status stays connected
    socket = MagicMock()
    socket.__aenter__ = AsyncMock(return_value=socket)
    socket.__aexit__ = AsyncMock(return_value=False)
    socket.__aiter__.return_value = []

    async def run(mod: SignalModule, rounds: list[dict[str, str | None]]) -> None:
        async def identities() -> dict[str, str | None]:
            account = rounds.pop(0)
            mod._stopping = not rounds
            return account

        with (
            patch.object(mod._client, "account_identities", identities),
            patch.object(mod, "_refresh_edit_capability", AsyncMock()),
            patch.object(mod, "_refresh_directory", AsyncMock()),
            patch(f"{SIGNAL}.async_get_clientsession") as session,
            patch(f"{SIGNAL}.asyncio.sleep", AsyncMock()),
        ):
            session.return_value.ws_connect.return_value = socket
            await mod._run()

    await run(
        module,
        [
            {"+15550000001": None},
            {"+15550000001": "aci-a"},
            {"+15550000001": "aci-a"},
        ],
    )
    swapped = hub.modules["signal"] = module._replacement()
    # Registered again: the same number, another account
    await run(swapped, [{"+15550000001": "aci-b"}])
    await card.drain()
    number_only, both, other = [event["account"] for event in card.events]
    assert {event["status"] for event in card.events} == {STATUS_CONNECTED}
    assert number_only == ["", both[1]] and all(both)
    assert other[0] not in ("", both[0]) and other[1] == both[1]
    (listed,) = (await card.cmd("chatassistant/messenger/modules"))["result"]
    assert listed["account"] == other
    sent = json.dumps([card.events, listed])
    known = ("+15550000001", "+15550000002", "aci-a", "aci-b")
    assert not [item for item in known if item in sent]


async def test_marks_differ_between_messengers_and_installations(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Without the local key a mark says nothing about the ID."""
    cipher = UrlCipher(hass)
    assert cipher.fingerprint("a") == ""
    await cipher.async_load()
    mark = cipher.fingerprint("a")
    assert len(mark) == 16 and mark != cipher.fingerprint("b")
    assert cipher.fingerprint("") == ""
    hass_storage.clear()
    foreign = UrlCipher(hass)
    await foreign.async_load()
    assert foreign.fingerprint("a") != mark


async def test_first_key_is_shared_by_all_instances(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Loaded at once on a new installation, all use the key that is stored."""
    load = Store.async_load

    async def slow_load(self: Store[Any]) -> Any:
        data = await load(self)
        await asyncio.sleep(0)
        return data

    ciphers = [UrlCipher(hass) for _ in range(3)]
    with patch.object(Store, "async_load", slow_load):
        await asyncio.gather(*(cipher.async_load() for cipher in ciphers))
    stored = ciphers[0].encrypt("https://example.org")
    after_restart = UrlCipher(hass)
    await after_restart.async_load()
    assert {c.decrypt(stored) for c in [*ciphers, after_restart]} == {"https://example.org"}
    assert len({c.fingerprint("a") for c in [*ciphers, after_restart]}) == 1
    assert PRIVACY_KEY_STORE in hass_storage


async def test_no_marks_from_a_key_that_was_not_saved(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """After a restart they would look like another account."""
    with patch.object(Store, "_async_write_data", side_effect=WriteError("full")):
        unsaved = UrlCipher(hass)
        await unsaved.async_load()
    assert unsaved.ready and unsaved.fingerprint("a") == ""
    saved, after_restart = UrlCipher(hass), UrlCipher(hass)
    await saved.async_load()
    await after_restart.async_load()
    assert saved.fingerprint("a") == after_restart.fingerprint("a") != ""


@pytest.mark.parametrize("error", [HomeAssistantError("x"), OSError("x")])
async def test_messengers_start_without_the_key(
    hass: HomeAssistant, error: Exception
) -> None:
    """A storage error costs only the notice of another account."""
    hub = MessengerHub(hass)
    with (
        patch.object(UrlCipher, "async_load", side_effect=error),
        patch.object(WahaWhatsAppModule, "async_start", AsyncMock()) as start,
        patch.object(WahaWhatsAppModule, "async_stop", AsyncMock()),
    ):
        await hub.async_start(
            {CONF_MSG_WHATSAPP_ENABLED: True, CONF_WAHA_URL: "http://127.0.0.1:3000"}
        )
        await hass.async_block_till_done(wait_background_tasks=True)
        start.assert_awaited_once()
        hub.modules["whatsapp"].account_ids = (PHONE_A,)
        assert "account" not in hub.describe(hub.modules["whatsapp"])
        await hub.async_stop()


def test_events_stay_in_the_event_loop() -> None:
    """Modules emit through the dispatcher, which needs a callback."""
    assert is_callback(MessengerHub.emit)


@pytest.mark.parametrize(
    ("me", "ids", "emitted"),
    [
        ({"id": "15550000001:7@s.whatsapp.net", "lid": "1:7@lid"}, (PHONE_A, "1@lid"), 0),
        ({"lid": "2@lid"}, ("", "2@lid"), 1),
        ({}, (PHONE_A, "1@lid"), 0),
        (None, (PHONE_A, "1@lid"), 0),
    ],
)
def test_whatsapp_reports_a_change_while_connected(
    me: Any, ids: tuple[str, ...], emitted: int
) -> None:
    """A new link of the same phone is no other account; no status is lost."""
    hub = MagicMock()
    module = _whatsapp(MagicMock(), hub)
    module._note_account({"id": PHONE_A, "lid": "1@lid"})
    module._set_status("WORKING")
    hub.emit.reset_mock()
    module._note_account(me)
    assert module.account_ids == ids
    assert hub.emit.call_count == emitted


@pytest.mark.parametrize("late", ["GET", "POST"])
async def test_whatsapp_ignores_the_account_of_an_outdated_answer(late: str) -> None:
    """A status that arrived during the request already named the account."""
    module = _whatsapp(MagicMock(), MagicMock())
    account_a = {"id": PHONE_A, "lid": "1@lid"}

    async def request(method: str, _path: str) -> dict[str, Any]:
        if method == late:
            await module._handle_event({
                "event": "session.status", "me": account_a,
                "payload": {"status": "WORKING"},
            })
            return {"status": "WORKING", "me": {"id": PHONE_B, "lid": "2@lid"}}
        if module.account_ids:
            return {"status": "WORKING"}
        return {"status": "STOPPED"}

    with patch.object(module._client, "request", request):
        await module._ensure_session()
    assert module.account_ids == (PHONE_A, "1@lid")
    assert module._own_jids == {PHONE_A, "1@lid"}
    assert module.status == STATUS_CONNECTED


@pytest.mark.parametrize(
    ("event_me", "answer_me", "ids", "own"),
    [
        # Known: never replaced, also not by parts of another account
        ({"id": PHONE_A}, {"id": PHONE_B}, (PHONE_A, ""), {PHONE_A}),
        ({"id": PHONE_A}, {"id": PHONE_B, "lid": "2@lid"}, (PHONE_A, ""), {PHONE_A}),
        ({"id": PHONE_A}, {"lid": "2@lid"}, (PHONE_A, ""), {PHONE_A}),
        # The same number with a device number keeps the newer own ID
        ({"id": PHONE_A}, {"id": DEVICE_A}, (PHONE_A, ""), {PHONE_A}),
        ({"id": DEVICE_A}, {"id": PHONE_A}, (PHONE_A, ""), {DEVICE_A}),
        (
            {"id": PHONE_A},
            {"id": DEVICE_A, "lid": "1@lid"},
            (PHONE_A, "1@lid"),
            {PHONE_A, "1@lid"},
        ),
        (
            {"id": PHONE_A, "lid": "1@lid"},
            {"id": DEVICE_A, "lid": "1@lid"},
            (PHONE_A, "1@lid"),
            {PHONE_A, "1@lid"},
        ),
        # Still unknown: better the outdated answer than none
        (None, {"id": PHONE_A, "lid": "1@lid"}, (PHONE_A, "1@lid"), {PHONE_A, "1@lid"}),
        ({"id": PHONE_A}, {"id": PHONE_A, "lid": "1@lid"}, (PHONE_A, "1@lid"), {PHONE_A, "1@lid"}),
    ],
)
async def test_whatsapp_outdated_restart_answer_only_adds_to_the_account(
    event_me: Any, answer_me: Any, ids: tuple[str, str], own: set[str]
) -> None:
    """The answer to the button for a new code comes after a newer status."""
    module = _whatsapp(MagicMock(), MagicMock())
    module.status, module.error = STATUS_ERROR, QR_EXPIRED

    async def request(_method: str, _path: str) -> dict[str, Any]:
        await module._handle_event({
            "event": "session.status", "me": event_me,
            "payload": {"status": "WORKING"},
        })
        return {"status": "WORKING", "me": answer_me}

    with patch.object(module._client, "request", request):
        await module.async_restart_pairing()
    assert module.account_ids == ids
    assert module._own_jids == own
    assert module.status == STATUS_CONNECTED


def test_matrix_and_discord_know_their_account() -> None:
    """Both know it from the saved login, Discord also from the gateway."""
    session = {"homeserver": "https://example.org", "access_token": "x", "user_id": "@a:example.org"}
    assert MatrixModule(MagicMock(), MagicMock(), session).account_ids == ("@a:example.org",)
    discord = DiscordModule(MagicMock(), AsyncMock(), {"token": "x", "bot_id": "1"})
    assert discord.account_ids == ("1",)
    discord._hub = MagicMock()
    discord._dispatch("READY", {"user": {"id": "2"}})
    assert discord.account_ids == ("2",)
