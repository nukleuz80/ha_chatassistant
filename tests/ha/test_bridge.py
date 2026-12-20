"""Family group bridges (#439): mirror messages between messenger chats."""
from __future__ import annotations

import asyncio
from typing import Any

from custom_components.chatassistant.const import SIGNAL_MESSENGER_EVENT
from custom_components.chatassistant.messenger import bridge as bridge_mod
from custom_components.chatassistant.messenger.base import (
    STATUS_CONNECTED,
    MessengerError,
    MessengerModule,
    OutgoingMedia,
)
from custom_components.chatassistant.messenger.bridge import mirror_text
from custom_components.chatassistant.runtime_data import get_runtime_data
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.setup import async_setup_component

DOMAIN = "chatassistant"


class FakeModule(MessengerModule):
    """Records what the bridge sends."""

    def __init__(self, key: str, media: bool = True, fail: bool = False) -> None:
        super().__init__()
        self.key = key
        self.name = key
        self.status = STATUS_CONNECTED
        self.texts: list[tuple[str, str]] = []
        self.media: list[tuple[str, str, str]] = []
        self.can_media = media
        self.fail = fail
        self._n = 0

    async def async_start(self) -> None:
        """Nothing to connect."""

    async def async_stop(self) -> None:
        """Nothing to disconnect."""

    async def async_list_chats(self, limit: int) -> list[dict[str, Any]]:
        return []

    async def async_get_messages(self, chat_id: str, limit: int, before: Any) -> list[dict[str, Any]]:
        return []

    async def async_send_text(self, chat_id: str, text: str, reply_to: str | None = None, mentions: Any = None) -> dict[str, Any]:
        if self.fail:
            raise MessengerError("down")
        self.texts.append((chat_id, text))
        self._n += 1
        return {"id": f"{self.key}-out-{self._n}", "text": text}

    async def async_send_media(self, chat_id: str, media: OutgoingMedia, caption: str, reply_to: str | None = None) -> dict[str, Any]:
        if not self.can_media:
            raise MessengerError("no files")
        self.media.append((chat_id, media.kind, caption))
        self._n += 1
        return {"id": f"{self.key}-out-{self._n}", "text": caption}

    async def async_mark_read(self, chat_id: str) -> None:
        """Nothing to mark."""

    async def async_get_media(self, chat_id: str, message_id: str) -> tuple[bytes, str]:
        return b"jpeg", "image/jpeg"


async def _setup(hass: HomeAssistant) -> tuple[Any, dict[str, FakeModule]]:
    assert await async_setup_component(hass, "http", {})
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    if result["type"] is FlowResultType.FORM:
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    if result.get("step_id") == "card":
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"place": "none"})
    assert result["type"] is FlowResultType.CREATE_ENTRY, result
    await hass.async_block_till_done()
    runtime = get_runtime_data(hass)
    assert runtime is not None and runtime.family_bridge is not None
    mods = {
        "whatsapp": FakeModule("whatsapp"),
        "signal": FakeModule("signal", media=False),
        "telegram": FakeModule("telegram"),
    }
    runtime.messenger_hub.modules.update(mods)
    return runtime.family_bridge, mods


async def _bridge(fb: Any, **extra: Any) -> dict[str, Any]:
    return await fb.async_set(
        {
            "name": "Familie",
            "members": [
                {"module": "whatsapp", "chat_id": "fam@g.us"},
                {"module": "signal", "chat_id": "oma"},
                {"module": "telegram", "chat_id": "-100"},
            ],
            **extra,
        },
        None,
    )


def _incoming(hass: HomeAssistant, module: str, chat_id: str, mid: str, text: str, **extra: Any) -> None:
    msg = {"module": module, "chat_id": chat_id, "id": mid, "text": text, "out": False, "sender": "Oma", **extra}
    async_dispatcher_send(hass, SIGNAL_MESSENGER_EVENT, {"type": "message", "module": module, "message": msg})


async def _settle(hass: HomeAssistant) -> None:
    await hass.async_block_till_done()
    await asyncio.sleep(0)
    await hass.async_block_till_done()


def test_mirror_text() -> None:
    assert mirror_text("Oma", "Hallo", None) == "Oma: Hallo"
    assert mirror_text("", "Hallo", None) == "Hallo"
    assert mirror_text("Oma", "Ja", {"text": "Kommt ihr?"}) == "Oma: ↪ „Kommt ihr?“\nJa"


async def test_mirrors_to_other_chats_with_name(hass: HomeAssistant) -> None:
    fb, mods = await _setup(hass)
    await _bridge(fb)
    _incoming(hass, "signal", "oma", "1", "Kommt ihr Sonntag?")
    await _settle(hass)
    assert mods["whatsapp"].texts == [("fam@g.us", "Oma: Kommt ihr Sonntag?")]
    assert mods["telegram"].texts == [("-100", "Oma: Kommt ihr Sonntag?")]
    assert mods["signal"].texts == []


async def test_no_loop_and_no_double(hass: HomeAssistant) -> None:
    fb, mods = await _setup(hass)
    await _bridge(fb)
    _incoming(hass, "signal", "oma", "1", "Hallo")
    _incoming(hass, "signal", "oma", "1", "Hallo")  # same message delivered twice
    await _settle(hass)
    # the echo of our own send comes back as an outgoing message
    async_dispatcher_send(hass, SIGNAL_MESSENGER_EVENT, {"type": "message", "message": {
        "module": "whatsapp", "chat_id": "fam@g.us", "id": "whatsapp-out-1", "text": "Oma: Hallo", "out": True}})
    await _settle(hass)
    assert len(mods["whatsapp"].texts) == 1
    assert len(mods["telegram"].texts) == 1
    assert mods["signal"].texts == []


async def test_own_message_from_phone_uses_self_name(hass: HomeAssistant) -> None:
    fb, mods = await _setup(hass)
    await _bridge(fb, self_name="Jan")
    async_dispatcher_send(hass, SIGNAL_MESSENGER_EVENT, {"type": "message", "message": {
        "module": "telegram", "chat_id": "-100", "id": "77", "text": "Bin unterwegs", "out": True}})
    await _settle(hass)
    assert mods["whatsapp"].texts == [("fam@g.us", "Jan: Bin unterwegs")]


async def test_paused_member_and_unbridged_chat(hass: HomeAssistant) -> None:
    fb, mods = await _setup(hass)
    b = await _bridge(fb)
    b["members"][2]["enabled"] = False
    await fb.async_set({**b, "id": b["id"]}, None)
    _incoming(hass, "signal", "oma", "1", "Hallo")
    _incoming(hass, "signal", "someone-else", "2", "Privat")
    await _settle(hass)
    assert mods["whatsapp"].texts == [("fam@g.us", "Oma: Hallo")]
    assert mods["telegram"].texts == []


async def test_disappearing_and_view_once_not_mirrored(hass: HomeAssistant) -> None:
    fb, mods = await _setup(hass)
    await _bridge(fb)
    _incoming(hass, "signal", "oma", "1", "geheim", ephemeral={"seconds": 60})
    _incoming(hass, "signal", "oma", "2", "", media="photo", view_once=True)
    await _settle(hass)
    assert mods["whatsapp"].texts == [] and mods["whatsapp"].media == []


async def test_media_and_fallback_label(hass: HomeAssistant) -> None:
    hass.config.language = "de"
    fb, mods = await _setup(hass)
    await _bridge(fb)
    _incoming(hass, "telegram", "-100", "5", "Schau", media="photo")
    await _settle(hass)
    assert mods["whatsapp"].media == [("fam@g.us", "photo", "Oma: Schau")]
    assert mods["signal"].texts == [("oma", "Oma: Schau [Foto]")]


async def test_failing_target_does_not_block_others(hass: HomeAssistant) -> None:
    fb, mods = await _setup(hass)
    mods["whatsapp"].fail = True
    await _bridge(fb)
    _incoming(hass, "signal", "oma", "1", "Hallo")
    await _settle(hass)
    assert mods["telegram"].texts == [("-100", "Oma: Hallo")]


async def test_rate_limit(hass: HomeAssistant, monkeypatch: Any) -> None:
    monkeypatch.setattr(bridge_mod, "MAX_PER_MINUTE", 3)
    fb, mods = await _setup(hass)
    await _bridge(fb)
    for i in range(5):
        _incoming(hass, "signal", "oma", str(i), f"N{i}")
    await _settle(hass)
    assert len(mods["telegram"].texts) == 3


async def test_websocket_save_send_delete(hass: HomeAssistant, hass_ws_client: Any) -> None:
    _fb, mods = await _setup(hass)
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "chatassistant/bridge/save", "name": "Familie", "members": [
        {"module": "whatsapp", "chat_id": "fam@g.us"}, {"module": "telegram", "chat_id": "-100"}]})
    res = await ws.receive_json()
    assert res["success"], res
    bid = res["result"]["id"]
    await ws.send_json({"id": 2, "type": "chatassistant/bridge/send", "bridge_id": bid, "text": "Essen ist fertig"})
    res = await ws.receive_json()
    assert res["success"] and res["result"] == {"sent": 2}
    assert mods["whatsapp"].texts == [("fam@g.us", "Essen ist fertig")]
    await ws.send_json({"id": 3, "type": "chatassistant/bridge/list"})
    assert len((await ws.receive_json())["result"]) == 1
    await ws.send_json({"id": 4, "type": "chatassistant/bridge/delete", "bridge_id": bid})
    assert (await ws.receive_json())["success"]
    await ws.send_json({"id": 5, "type": "chatassistant/bridge/save", "name": "X", "members": [
        {"module": "whatsapp", "chat_id": "a"}, {"module": "whatsapp", "chat_id": "a"}]})
    res = await ws.receive_json()
    assert not res["success"] and res["error"]["message"] == "bridge_two_chats"
