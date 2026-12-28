"""Another account in a messenger: the card has to notice, without seeing its IDs."""
from __future__ import annotations

import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from test_live_privacy_v3 import _setup
from test_live_transcripts import DOMAIN, Card

from custom_components.chatassistant.messenger import MessengerHub
from custom_components.chatassistant.messenger.base import (
    STATUS_CONNECTED,
    STATUS_STARTING,
)
from custom_components.chatassistant.messenger.discord import DiscordModule
from custom_components.chatassistant.messenger.matrix import MatrixModule
from custom_components.chatassistant.messenger.whatsapp_waha import WahaWhatsAppModule
from custom_components.chatassistant.privacy import UrlCipher
from homeassistant.core import HomeAssistant

PHONE_A = "15550000001@c.us"
PHONE_B = "15550000002@c.us"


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
    assert "1555" not in sent and "@lid" not in sent

    # A new process reads the same local key
    again = MessengerHub(hass)
    await again._cipher.async_load()
    assert again.describe(module)["account"] == other["account"]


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


def test_matrix_and_discord_know_their_account() -> None:
    """Both know it from the saved login, Discord also from the gateway."""
    session = {"homeserver": "https://example.org", "access_token": "x", "user_id": "@a:example.org"}
    assert MatrixModule(MagicMock(), MagicMock(), session).account_ids == ("@a:example.org",)
    discord = DiscordModule(MagicMock(), AsyncMock(), {"token": "x", "bot_id": "1"})
    assert discord.account_ids == ("1",)
    discord._hub = MagicMock()
    discord._dispatch("READY", {"user": {"id": "2"}})
    assert discord.account_ids == ("2",)
