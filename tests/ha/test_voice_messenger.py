"""Messengers by voice through Assist (#478)."""

from __future__ import annotations

from typing import Any

from test_live_privacy_v3 import _setup

from custom_components.chatassistant.voice_messenger import Target, norm, parse
from homeassistant.components import conversation
from homeassistant.core import Context, HomeAssistant
from homeassistant.setup import async_setup_component

DOMAIN = "chatassistant"


class _Mod:
    enabled = True
    connected = True

    def __init__(self, key: str, name: str, chats: list[dict[str, Any]]) -> None:
        self.key = key
        self.name = name
        self.chats = chats
        self.sent: list[tuple[str, str]] = []
        self.messages: dict[str, list[dict[str, Any]]] = {}

    async def async_list_chats(self, limit: int) -> list[dict[str, Any]]:
        return [dict(c, module=self.key) for c in self.chats]

    async def async_get_messages(
        self, chat_id: str, limit: int, before: Any
    ) -> list[dict[str, Any]]:
        return self.messages.get(chat_id, [])[-limit:]

    async def async_send_text(
        self, chat_id: str, text: str, reply_to: str | None = None, mentions: Any = None
    ) -> dict[str, Any]:
        self.sent.append((chat_id, text))
        return {"id": len(self.sent), "chat_id": chat_id, "text": text, "out": True}

    async def async_unread_count(self, chat_id: str) -> int:
        return next(int(c["unread"]) for c in self.chats if c["id"] == chat_id)

    async def async_mark_read(self, chat_id: str) -> None:
        return None

    async def async_stop(self) -> None:
        return None


def _mods() -> tuple[_Mod, _Mod]:
    wa = _Mod(
        "whatsapp_waha",
        "WhatsApp",
        [
            {"id": "a1", "name": "Anna Müller", "unread": 0},
            {"id": "f1", "name": "Familie", "kind": "group", "unread": 1, "last_ts": "2026-12-22T10:00"},
        ],
    )
    tg = _Mod(
        "telegram_user",
        "Telegram",
        [
            {"id": "a2", "name": "Anna Schmidt", "unread": 2, "last_ts": "2026-12-22T11:00"},
            {"id": "b1", "name": "Burak", "unread": 0},
            {"id": "import_x", "name": "Burak alt", "unread": 0},
        ],
    )
    wa.messages = {
        "f1": [{"id": 1, "text": "Essen ist fertig", "sender": "Mama", "out": False}],
        "a1": [{"id": 2, "text": "Hallo", "out": False}, {"id": 3, "text": "ich", "out": True}],
    }
    tg.messages = {
        "a2": [
            {"id": 4, "text": "Kommst du?", "out": False},
            {"id": 5, "text": "Ich warte", "out": False},
        ],
        "b1": [],
    }
    return wa, tg


def _targets(*mods: _Mod) -> list[Target]:
    return [Target(m, dict(c)) for m in mods for c in m.chats]


def test_parse_name_messenger_and_text() -> None:
    """Full names, first names, the messenger and fillers are split off."""
    wa, tg = _mods()
    chats = _targets(wa, tg)
    assert norm("Anna-Müller!") == "anna müller"
    one = parse("Anna Müller auf WhatsApp dass ich gleich komme", chats, True)
    assert [t.key for t in one.targets] == [("whatsapp_waha", "a1")]
    assert one.text == "Ich gleich komme"
    two = parse("Anna per Telegram: bin unterwegs", chats, True)
    assert [t.key for t in two.targets] == [("telegram_user", "a2")]
    assert two.text == "Bin unterwegs"
    both = parse("Anna hallo", chats, True)
    assert len(both.targets) == 2
    lead = parse("WhatsApp an Familie mit dem Text Tisch ist gedeckt", chats, True)
    assert [t.key for t in lead.targets] == [("whatsapp_waha", "f1")]
    assert lead.text == "Tisch ist gedeckt"
    none = parse("Zoe hallo", chats, True)
    assert none.targets == [] and none.unknown == "Zoe hallo"
    reader = parse("Burak", chats, False)
    assert [t.key for t in reader.targets] == [("telegram_user", "b1")]


async def _ready(hass: HomeAssistant, **options: Any) -> tuple[_Mod, _Mod]:
    assert await async_setup_component(hass, "homeassistant", {})
    assert await async_setup_component(hass, "conversation", {})
    await _setup(hass, voice_messages=True, **options)
    wa, tg = _mods()
    hass.data[DOMAIN]["messenger_hub"].modules = {wa.key: wa, tg.key: tg}
    return wa, tg


async def _say(hass: HomeAssistant, text: str, device: str = "sat1") -> str:
    result = await conversation.async_converse(
        hass, text, None, Context(), language="de", device_id=device
    )
    return result.response.speech["plain"]["speech"]


async def test_send_with_confirmation(hass: HomeAssistant) -> None:
    """Send asks first; "senden" sends, "nicht senden" discards."""
    wa, tg = await _ready(hass)
    answer = await _say(hass, "Schick eine Nachricht an Anna Müller auf WhatsApp bin gleich da")
    assert "Anna Müller (WhatsApp)" in answer and "Bin gleich da" in answer
    assert wa.sent == []
    # Another device has nothing waiting
    assert "keine Nachricht" in await _say(hass, "senden", device="sat2")
    assert "Gesendet an Anna Müller" in await _say(hass, "senden")
    assert wa.sent == [("a1", "Bin gleich da")]
    await _say(hass, "Nachricht an Burak komme später")
    assert "nicht gesendet" in await _say(hass, "nicht senden")
    assert tg.sent == []
    assert "mehreren Chats" in await _say(hass, "Nachricht an Anna hallo")
    assert "keinen Chat" in await _say(hass, "Nachricht an Zoe hallo")


async def test_read_and_reply_without_confirmation(hass: HomeAssistant) -> None:
    """Reading remembers the chat; "Antworte" goes there right away."""
    _wa, tg = await _ready(hass, voice_confirm=False)
    answer = await _say(hass, "Was hat Anna Schmidt geschrieben")
    assert answer == "Anna Schmidt (Telegram): Kommst du? Ich warte"
    assert "Gesendet an Anna Schmidt" in await _say(hass, "Antworte bin gleich da")
    assert tg.sent == [("a2", "Bin gleich da")]
    assert "keine Nachrichten" in await _say(hass, "Was hat Burak geschrieben")
    assert "Wem soll ich" in await _say(hass, "Antworte hallo", device="sat9")


async def test_read_new_messages(hass: HomeAssistant) -> None:
    """Newest unread chat first; afterwards they count as read."""
    await _ready(hass)
    answer = await _say(hass, "Lies meine neuen Nachrichten vor")
    assert answer.startswith("Anna Schmidt (Telegram): Kommst du? Ich warte")
    assert answer.endswith("Familie (WhatsApp): Mama: Essen ist fertig")
    assert await _say(hass, "Habe ich neue Nachrichten") == "Keine neuen Nachrichten."


async def test_off_by_default(hass: HomeAssistant) -> None:
    """Without the option the sentences are not registered."""
    assert await async_setup_component(hass, "homeassistant", {})
    assert await async_setup_component(hass, "conversation", {})
    entry = await _setup(hass)
    answer = await _say(hass, "Lies meine neuen Nachrichten vor")
    assert "Keine neuen" not in answer and "Anna" not in answer
    assert entry.options.get("voice_messages") is None


async def test_unload_removes_sentences(hass: HomeAssistant) -> None:
    """After unloading the entry the sentences are gone."""
    from homeassistant.components.conversation.agent_manager import get_agent_manager

    await _ready(hass)
    manager = get_agent_manager(hass)

    def sentences() -> list[str]:
        if hasattr(manager, "trigger_sentences"):
            return list(manager.trigger_sentences)
        # HA before 2026.10 kept TriggerDetails objects instead.
        return [s for d in manager.triggers_details for s in d.sentences]

    assert any("Nachricht an {query}" in s for s in sentences())
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert not any("{query}" in s for s in sentences())


async def test_non_admin_users_are_refused(hass: HomeAssistant) -> None:
    """Typed Assist as a non-admin (e.g. a child account) can neither read nor send."""
    wa, _tg = await _ready(hass, voice_confirm=False)
    # The first user becomes the owner, so create the admin first.
    admin = await hass.auth.async_create_user("Mama", group_ids=["system-admin"])
    child = await hass.auth.async_create_user("Kind", group_ids=["system-users"])
    assert not child.is_admin

    async def say_as(user_id: str, text: str) -> str:
        result = await conversation.async_converse(
            hass, text, None, Context(user_id=user_id), language="de"
        )
        return result.response.speech["plain"]["speech"]

    assert "nur Administratoren" in await say_as(child.id, "Was hat Anna Müller geschrieben")
    assert "nur Administratoren" in await say_as(child.id, "Nachricht an Anna Müller auf WhatsApp hallo")
    assert wa.sent == []
    assert "Anna Müller (WhatsApp)" in await say_as(admin.id, "Was hat Anna Müller geschrieben")
