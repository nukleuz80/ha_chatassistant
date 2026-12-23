"""Read chats stay read without read receipts (v2.56.1)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from test_live_privacy_v3 import _setup

from custom_components.chatassistant.messenger.read_markers import ReadMarkers
from custom_components.chatassistant.read_aloud import async_mark_read
from homeassistant.core import HomeAssistant

DOMAIN = "chatassistant"


class _FakeMod:
    key = "fake"
    name = "fake"
    enabled = True
    connected = True

    def __init__(self) -> None:
        self.unread = 5
        self.marked = 0

    async def async_list_chats(self, limit: int) -> list[dict[str, Any]]:
        return [{"module": "fake", "id": "c1", "name": "A", "unread": self.unread}]

    async def async_unread_count(self, chat_id: str) -> int:
        return self.unread

    async def async_mark_read(self, chat_id: str) -> None:
        self.marked += 1

    async def async_stop(self) -> None:
        return None


async def _unread(client: Any, msg_id: int) -> int:
    await client.send_json(
        {"id": msg_id, "type": "chatassistant/messenger/chats", "module": "fake"}
    )
    res = await client.receive_json()
    assert res["success"], res
    return res["result"]["chats"][0]["unread"]


async def test_read_chat_stays_read_after_reload(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """Only messages after reading count; reading on the phone resets it."""
    await _setup(hass)
    mod = _FakeMod()
    hass.data[DOMAIN]["messenger_hub"].modules["fake"] = mod
    client = await hass_ws_client()
    assert await _unread(client, 1) == 5
    await client.send_json(
        {"id": 2, "type": "chatassistant/messenger/mark_read", "module": "fake", "chat_id": "c1"}
    )
    res = await client.receive_json()
    assert res["result"]["suppressed"] is True and mod.marked == 0
    assert await _unread(client, 3) == 0
    mod.unread = 7  # two new messages
    assert await _unread(client, 4) == 2
    mod.unread = 1  # read on the phone, one new since
    assert await _unread(client, 5) == 1
    mod.unread = 3
    assert await _unread(client, 6) == 3


async def test_read_on_phone_drops_marker(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """New messages count in full, even if nothing loaded the list in between."""
    await _setup(hass)
    hub = hass.data[DOMAIN]["messenger_hub"]
    mod = _FakeMod()
    hub.modules["fake"] = mod
    client = await hass_ws_client()
    await async_mark_read(hass, mod, "c1")
    assert await _unread(client, 1) == 0
    hub.emit({"type": "read", "module": "fake", "chat_id": "c1", "outbox": True})
    assert await _unread(client, 2) == 0
    hub.emit({"type": "read", "module": "fake", "chat_id": "c1", "outbox": False})
    assert await _unread(client, 3) == 5


async def test_read_before_markers_are_loaded(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """A chat read elsewhere during startup does not get its old marker back."""
    hass_storage["chatassistant.read_markers"] = {
        "version": 1,
        "data": {"base": {"fake:c1": 5, "fake:c2": 2}},
    }
    markers = ReadMarkers(hass)
    markers.clear("fake", "c1")
    await markers.async_load()
    chats = [{"module": "fake", "id": cid, "unread": 5} for cid in ("c1", "c2")]
    markers.apply(chats)
    assert [chat["unread"] for chat in chats] == [5, 3]


def test_messenger_opens_at_newest_message() -> None:
    """Tab switch and re-render keep the chat at its end (v2.56.1)."""
    card = (
        Path(__file__).parents[2]
        / "custom_components/chatassistant/cards/chatassistant-card.js"
    ).read_text(encoding="utf-8")
    messenger = card.split("class ChatAssistantMessenger extends HTMLElement {", 1)[1]
    messenger = messenger.split("\n}", 1)[0]
    connected = messenger.split("\n  connectedCallback() {", 1)[1].split("\n  }", 1)[0]
    show_latest = messenger.split("\n  showLatest() {", 1)[1].split("\n  }", 1)[0]

    assert "this._messengerEl.showLatest()" in card
    assert "this._stick = true;" in show_latest
    assert "requestAnimationFrame(() => this._scrollEnd());" in show_latest
    scheduled = connected.index("requestAnimationFrame(")
    restore_scroll = connected.index(
        "box.scrollTop = this._stick ? box.scrollHeight : this._savedTop;"
    )
    assert connected.index("this._restoring = true;") < scheduled < restore_scroll
    assert restore_scroll < connected.index("this._restoring = false;")
    assert "if (this._restoring || !msgs.isConnected) return;" in messenger


def test_messenger_reads_aloud_with_ha_tts() -> None:
    """Read aloud uses HA TTS (cloud first), skips muted chats, marks read (v2.57.0)."""
    card = (
        Path(__file__).parents[2]
        / "custom_components/chatassistant/cards/chatassistant-card.js"
    ).read_text(encoding="utf-8")
    assert "if (states['tts.home_assistant_cloud']) return 'tts.home_assistant_cloud';" in card
    assert "callApi('POST', 'tts_get_url', body)" in card
    assert "!(skipMuted && c.muted)" in card
    assert "chatItems[chatItems.length - 1].done = () => this._markRead(chat);" in card
    assert 'class="icon-btn read-unread"' in card
    assert 'data-act="read"' in card


def test_card_long_press_reads_and_finger_sized_button() -> None:
    """v2.58.1: long press reads on release, finger-sized buttons on touch screens."""
    card = (
        Path(__file__).parents[2]
        / "custom_components/chatassistant/cards/chatassistant-card.js"
    ).read_text(encoding="utf-8")
    assert "const CA_READ_PRESS_MS = 450;" in card
    assert "this._openMsgMenu(press.el)" in card
    assert 'data-act="copy"' in card and "caCopyText(this._messageCopyText(m))" in card
    assert "msgs.addEventListener('pointerup'" in card
    assert 'class="msg-actions" aria-haspopup="menu"' in card
    assert "transform: translateY(-50%); width: 44px; height: 44px;" in card
    assert "-webkit-touch-callout: none" in card
    # v2.58.3: the silent unlock clip must not end the reading
    assert "if (this.active && !this._isSilent()) this._next();" in card


def test_card_quick_tiles_keep_icons_on_phones() -> None:
    """v2.58.5: conference and broadcast tiles show their icons when narrow."""
    card = (
        Path(__file__).parents[2]
        / "custom_components/chatassistant/cards/chatassistant-card.js"
    ).read_text(encoding="utf-8")
    assert ".card-box .ca-quick-icon { display: none; }" not in card
    assert ".card-box .ca-quick-icon { grid-row: auto; width: 32px;" in card
