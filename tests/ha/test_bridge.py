"""Family group bridges (#439): mirror messages between messenger chats."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock

import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.chatassistant.const import SIGNAL_MESSENGER_EVENT
from custom_components.chatassistant.messenger import bridge as bridge_mod
from custom_components.chatassistant.messenger.base import (
    STATUS_CONNECTED,
    MessengerError,
    MessengerModule,
    MessengerSendUnconfirmedError,
    OutgoingMedia,
)
from custom_components.chatassistant.messenger.bridge import mirror_text
from custom_components.chatassistant.messenger.whatsapp_waha import WahaWhatsAppModule
from custom_components.chatassistant.runtime_data import get_runtime_data
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.storage import Store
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

    async def async_get_messages(
        self, chat_id: str, limit: int, before: Any
    ) -> list[dict[str, Any]]:
        return []

    async def async_send_text(
        self, chat_id: str, text: str, reply_to: str | None = None, mentions: Any = None
    ) -> dict[str, Any]:
        if self.fail:
            raise MessengerError("down")
        self.texts.append((chat_id, text))
        self._n += 1
        return {"id": f"{self.key}-out-{self._n}", "text": text}

    async def async_send_media(
        self,
        chat_id: str,
        media: OutgoingMedia,
        caption: str,
        reply_to: str | None = None,
    ) -> dict[str, Any]:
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
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    if result["type"] is FlowResultType.FORM:
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    if result.get("step_id") == "card":
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"place": "none"}
        )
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


async def _bridge(fb: Any, *, join: bool = True, **extra: Any) -> dict[str, Any]:
    bridge = await fb.async_set(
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
    if join:
        for member in bridge["members"]:
            _incoming(fb.hass, member["module"], member["chat_id"], "join", "YES")
            await _settle(fb.hass)
        for member in bridge["members"]:
            fb.hub.get(member["module"]).texts.clear()
        return fb.as_list()[0]
    return bridge


def _incoming(
    hass: HomeAssistant, module: str, chat_id: str, mid: str, text: str, **extra: Any
) -> None:
    msg = {
        "module": module,
        "chat_id": chat_id,
        "id": mid,
        "text": text,
        "out": False,
        "sender": "Oma",
        **extra,
    }
    async_dispatcher_send(
        hass,
        SIGNAL_MESSENGER_EVENT,
        {"type": "message", "module": module, "message": msg},
    )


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
    async_dispatcher_send(
        hass,
        SIGNAL_MESSENGER_EVENT,
        {
            "type": "message",
            "message": {
                "module": "whatsapp",
                "chat_id": "fam@g.us",
                "id": "whatsapp-out-1",
                "text": "Oma: Hallo",
                "out": True,
            },
        },
    )
    await _settle(hass)
    assert len(mods["whatsapp"].texts) == 1
    assert len(mods["telegram"].texts) == 1
    assert mods["signal"].texts == []


async def test_own_message_from_phone_uses_self_name(hass: HomeAssistant) -> None:
    fb, mods = await _setup(hass)
    await _bridge(fb, self_name="Jan")
    async_dispatcher_send(
        hass,
        SIGNAL_MESSENGER_EVENT,
        {
            "type": "message",
            "message": {
                "module": "telegram",
                "chat_id": "-100",
                "id": "77",
                "text": "Bin unterwegs",
                "out": True,
            },
        },
    )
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


async def test_once_text_not_mirrored(hass: HomeAssistant) -> None:
    """A copy in another messenger would never be deleted."""
    fb, mods = await _setup(hass)
    await _bridge(fb)
    mods["telegram"].capabilities = frozenset({"delete_for_all"})
    await fb.hub.once_texts.async_send("telegram", "-100", "geheim", 5)
    mid = fb.hub.once_texts._items[0]["message_id"]
    _incoming(hass, "telegram", "-100", mid, "geheim", out=True)
    _incoming(hass, "telegram", "-100", "78", "normal", out=True)
    await _settle(hass)
    assert [text for _, text in mods["whatsapp"].texts] == ["normal"]


async def test_media_and_fallback_label(hass: HomeAssistant) -> None:
    hass.config.language = "de"
    fb, mods = await _setup(hass)
    await _bridge(fb)
    _incoming(hass, "telegram", "-100", "5", "Schau", media="photo")
    await _settle(hass)
    assert mods["whatsapp"].media == [("fam@g.us", "photo", "Oma: Schau")]
    assert mods["signal"].texts == [("oma", "Oma: Schau [Foto]")]


async def test_unconfirmed_media_is_not_sent_again_as_text(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The media may have arrived, so no text copy follows it."""
    hass.config.language = "de"
    fb, mods = await _setup(hass)
    await _bridge(fb)

    async def unconfirmed(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
        raise MessengerSendUnconfirmedError("Signal gateway sent no valid answer")

    monkeypatch.setattr(mods["whatsapp"], "async_send_media", unconfirmed)
    _incoming(hass, "telegram", "-100", "5", "Schau", media="photo")
    await _settle(hass)
    assert mods["whatsapp"].texts == []
    assert mods["signal"].texts == [("oma", "Oma: Schau [Foto]")]


async def test_failing_target_does_not_block_others(hass: HomeAssistant) -> None:
    fb, mods = await _setup(hass)
    await _bridge(fb)
    mods["whatsapp"].fail = True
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


async def test_websocket_save_send_delete(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    _fb, mods = await _setup(hass)
    ws = await hass_ws_client(hass)
    await ws.send_json(
        {
            "id": 1,
            "type": "chatassistant/bridge/save",
            "name": "Familie",
            "members": [
                {"module": "whatsapp", "chat_id": "fam@g.us"},
                {"module": "telegram", "chat_id": "-100"},
            ],
        }
    )
    res = await ws.receive_json()
    assert res["success"], res
    bid = res["result"]["id"]
    _incoming(hass, "whatsapp", "fam@g.us", "join", "OK")
    await _settle(hass)
    mods["whatsapp"].texts.clear()
    await ws.send_json(
        {
            "id": 2,
            "type": "chatassistant/bridge/send",
            "bridge_id": bid,
            "text": "Essen ist fertig",
        }
    )
    res = await ws.receive_json()
    assert res["success"] and res["result"] == {"sent": 1}
    assert mods["whatsapp"].texts == [("fam@g.us", "Essen ist fertig")]
    await ws.send_json({"id": 3, "type": "chatassistant/bridge/list"})
    members = (await ws.receive_json())["result"][0]["members"]
    assert [m["state"] for m in members] == ["active", "invited"]
    assert members[1]["invite_expires_at"]
    await ws.send_json(
        {"id": 4, "type": "chatassistant/bridge/delete", "bridge_id": bid}
    )
    assert (await ws.receive_json())["success"]
    await ws.send_json(
        {
            "id": 5,
            "type": "chatassistant/bridge/save",
            "name": "X",
            "members": [
                {"module": "whatsapp", "chat_id": "a"},
                {"module": "whatsapp", "chat_id": "a"},
            ],
        }
    )
    res = await ws.receive_json()
    assert not res["success"] and res["error"]["message"] == "bridge_two_chats"


async def test_consent(hass: HomeAssistant) -> None:
    hass.config.language = "de"
    fb, mods = await _setup(hass)
    b = await _bridge(
        fb,
        join=False,
        self_name="Alex",
        members=[
            {"module": "telegram", "chat_id": "t", "title": "A"},
            {"module": "signal", "chat_id": "s", "title": "B"},
            {"module": "whatsapp", "chat_id": "w", "title": "C"},
        ],
    )
    for mod in mods.values():
        assert len(mod.texts) == 1
        invitation = mod.texts.pop()[1]
        assert all(
            word in invitation
            for word in ("Alex", "Familie", "B (Signal)", "JA", "NEIN", "7 Tage")
        )
    b["members"][0]["state"] = "active"
    await fb.async_set(b, None)
    assert await fb.async_send(b["id"], "Hallo") == 0
    _incoming(hass, "telegram", "t", "0", "JA", out=True)
    _incoming(hass, "telegram", "t", "1", "JA!", media="photo")
    _incoming(hass, "signal", "s", "2", "Ja klar")
    _incoming(hass, "whatsapp", "w", "3", "nEiN")
    await _settle(hass)
    assert [m["state"] for m in fb.as_list()[0]["members"]] == [
        "invited",
        "invited",
        "declined",
    ]
    assert all(not m.texts and not m.media for m in mods.values())
    _incoming(hass, "telegram", "t", "4", " ja ")
    await _settle(hass)
    _incoming(hass, "telegram", "t", "5", "privat", media="photo")
    _incoming(hass, "signal", "s", "6", "privat", media="photo")
    await _settle(hass)
    assert all(not m.texts and not m.media for m in mods.values())
    _incoming(hass, "signal", "s", "7", "Ja Bitte")
    await _settle(hass)
    assert mods["telegram"].texts.pop()[1] == "B ist beigetreten."
    _incoming(hass, "signal", "s", "8", "Stopp")
    await _settle(hass)
    assert mods["telegram"].texts.pop()[1] == "B hat die Gruppe verlassen."
    assert "Familie" in mods["signal"].texts.pop()[1]
    assert not mods["whatsapp"].texts
    assert fb.as_list()[0]["members"][1]["state"] == "left"
    assert await fb.async_send(b["id"], "Test") == 1


async def test_expiry_reinvite(hass: HomeAssistant, freezer: Any) -> None:
    fb, mods = await _setup(hass)
    b = await _bridge(fb, join=False)
    freezer.tick(timedelta(days=7))
    _incoming(hass, "signal", "oma", "late", "YES")
    await _settle(hass)
    assert all(m["state"] == "expired" for m in fb.as_list()[0]["members"])
    assert len(mods["signal"].texts) == 1
    b["members"][1]["reinvite"] = True
    b = await fb.async_set(b, None)
    assert len(mods["signal"].texts) == 2
    assert b["members"][1]["state"] == "invited"
    _incoming(hass, "signal", "oma", "decline", "NO")
    await _settle(hass)
    b["members"][1]["reinvite"] = True
    with pytest.raises(ValueError, match="bridge_cooldown"):
        await fb.async_set(b, None)
    await fb.async_set({**b, "members": b["members"][::2]}, None)
    with pytest.raises(ValueError, match="bridge_cooldown"):
        await fb.async_set(b, None)
    freezer.tick(timedelta(days=1))
    b = await fb.async_set(b, None)
    assert b["members"][1]["state"] == "invited"
    assert len(mods["signal"].texts) == 3


async def test_migrate_bridge(hass: HomeAssistant) -> None:
    fb, mods = await _setup(hass)
    fb.async_stop()
    legacy = bridge_mod.clean_bridge(
        {
            "name": "Test",
            "members": [
                {"module": "telegram", "chat_id": "t"},
                {"module": "signal", "chat_id": "s"},
            ],
        },
        None,
    )
    await Store(hass, 1, bridge_mod.STORAGE_KEY).async_save({"bridges": [legacy]})
    fresh = bridge_mod.FamilyBridge(hass, fb.hub)
    await fresh.async_load()
    assert all(m["state"] == "invited" for m in fresh.as_list()[0]["members"])
    assert await fresh.async_send(legacy["id"], "Hallo") == 0
    await fresh.async_load()
    assert len(mods["signal"].texts) == 1


async def test_multiple_invitations_and_failed_delivery(hass: HomeAssistant) -> None:
    fb, mods = await _setup(hass)
    mods["telegram"].fail = True
    first = await _bridge(fb, join=False)
    assert first["members"][2]["state"] == "expired"
    assert "Reply YES" in mods["signal"].texts[0][1]
    await _bridge(fb, join=False, name="Second")
    _incoming(hass, "signal", "oma", "1", "yes")
    _incoming(hass, "telegram", "-100", "2", "OK")
    await _settle(hass)
    assert all(m["state"] != "active" for b in fb.as_list() for m in b["members"])
    reply = {"id": "signal-out-2"}
    _incoming(hass, "signal", "oma", "3", "yes", reply=reply)
    await _settle(hass)
    assert [b["members"][1]["state"] for b in fb.as_list()] == ["invited", "active"]


async def test_old_messages_and_stop_while_paused(hass: HomeAssistant) -> None:
    fb, mods = await _setup(hass)
    bridge = await _bridge(fb)
    _incoming(hass, "signal", "oma", "old", "Privat", ts="2020-01-01T00:00:00Z")
    await _settle(hass)
    assert not mods["telegram"].texts
    bridge["members"][1]["enabled"] = False
    await fb.async_set(bridge, None)
    _incoming(hass, "signal", "oma", "leave", "STOP")
    await _settle(hass)
    assert fb.as_list()[0]["members"][1]["state"] == "left"
    assert len(mods["signal"].texts) == 1
    assert len(mods["telegram"].texts) == 1


async def test_invite_timer_and_restart(hass: HomeAssistant, freezer: Any) -> None:
    fb, mods = await _setup(hass)
    await _bridge(fb, join=False)
    freezer.tick(timedelta(days=7, seconds=1))
    async_fire_time_changed(hass)
    await _settle(hass)
    assert all(
        m["state"] == "expired" for m in next(iter(fb.bridges.values()))["members"]
    )
    fb.async_stop()
    await fb.async_load()
    assert all(m["state"] == "expired" for m in fb.as_list()[0]["members"])
    assert len(mods["telegram"].texts) == 1


async def test_stop_during_media_download(
    hass: HomeAssistant, monkeypatch: Any
) -> None:
    fb, mods = await _setup(hass)
    await _bridge(fb)
    started = asyncio.Event()
    release = asyncio.Event()

    async def download(*args: Any) -> tuple[bytes, str]:
        started.set()
        await release.wait()
        return b"jpeg", "image/jpeg"

    monkeypatch.setattr(fb.hub, "async_get_media", download)
    _incoming(hass, "signal", "oma", "photo", "Privat", media="photo")
    await asyncio.wait_for(started.wait(), 2)
    _incoming(hass, "telegram", "-100", "stop", "STOP")
    await _settle(hass)
    release.set()
    await _settle(hass)
    assert not mods["telegram"].media
    assert len(mods["whatsapp"].media) == 1
    started.clear()
    release.clear()
    _incoming(hass, "signal", "oma", "photo2", "Privat", media="photo")
    await asyncio.wait_for(started.wait(), 2)
    _incoming(hass, "signal", "oma", "stop", "STOP")
    await _settle(hass)
    release.set()
    await _settle(hass)
    assert len(mods["whatsapp"].media) == 1


async def test_invalid_events_and_media_failure(
    hass: HomeAssistant, monkeypatch: Any
) -> None:
    fb, mods = await _setup(hass)
    b = await _bridge(fb)
    assert await fb.async_send(b["id"], " ") == 0
    for event in (
        {"type": "status"},
        {"type": "message"},
        {"type": "message", "message": {"text": "STOP"}},
    ):
        async_dispatcher_send(hass, SIGNAL_MESSENGER_EVENT, event)
    _incoming(hass, "signal", "oma", "old", "Privat", ts=1234567890)
    _incoming(hass, "signal", "oma", "bad", "Privat", ts="invalid")
    _incoming(hass, "signal", "oma", "empty", "", sender="")
    monkeypatch.setattr(
        fb.hub, "async_get_media", AsyncMock(side_effect=MessengerError("offline"))
    )
    _incoming(hass, "signal", "oma", "media", "Hallo", media="photo")
    await _settle(hass)
    assert mods["telegram"].texts == [("-100", "Oma: Hallo [Photo]")]


async def test_ws_reinvite_and_missing_bridge(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    fb, mods = await _setup(hass)
    b = await _bridge(fb, join=False)
    _incoming(hass, "signal", "oma", "decline", "NO")
    await _settle(hass)
    ws = await hass_ws_client(hass)
    req = {
        "bridge_id": b["id"],
        "name": b["name"],
        "members": [
            {
                "module": m["module"],
                "chat_id": m["chat_id"],
                "reinvite": m["module"] == "signal",
            }
            for m in b["members"]
        ],
    }
    await ws.send_json({"id": 1, "type": "chatassistant/bridge/save", **req})
    assert (await ws.receive_json())["result"]["members"][1]["state"] == "invited"
    assert len(mods["signal"].texts) == 2
    assert len(mods["telegram"].texts) == 1
    await fb.async_delete(b["id"])
    for i, (cmd, extra) in enumerate([("delete", {}), ("send", {"text": "Hallo"})], 2):
        await ws.send_json(
            {
                "id": i,
                "type": f"chatassistant/bridge/{cmd}",
                "bridge_id": b["id"],
                **extra,
            }
        )
        assert (await ws.receive_json())["error"]["code"] == "not_found"
    runtime = get_runtime_data(hass)
    assert runtime is not None
    runtime.family_bridge = None
    try:
        for i, (cmd, extra) in enumerate(
            [
                ("save", req),
                ("delete", {"bridge_id": b["id"]}),
                ("send", {"bridge_id": b["id"], "text": "Hallo"}),
            ],
            4,
        ):
            await ws.send_json(
                {"id": i, "type": f"chatassistant/bridge/{cmd}", **extra}
            )
            assert (await ws.receive_json())["error"]["code"] == "not_loaded"
    finally:
        runtime.family_bridge = fb


def test_invalid_bridge_members() -> None:
    with pytest.raises(ValueError, match="bridge_name_missing"):
        bridge_mod.clean_bridge({}, None)
    with pytest.raises(ValueError, match="bridge_two_chats"):
        bridge_mod.clean_bridge({"name": "A", "members": [{}]}, None)
    with pytest.raises(ValueError, match="bridge_too_many"):
        bridge_mod.clean_bridge(
            {
                "name": "A",
                "members": [{"module": "signal", "chat_id": str(i)} for i in range(9)],
            },
            None,
        )


async def test_direct_send_skips_a_module_swapped_meanwhile(
    hass: HomeAssistant, monkeypatch: Any
) -> None:
    """A module swapped by an earlier send of the same message gets nothing."""
    fb, mods = await _setup(hass)
    b = await _bridge(fb)
    newer = FakeModule("signal")
    first = mods["whatsapp"].async_send_text

    async def swap(*args: Any, **kwargs: Any) -> dict[str, Any]:
        fb.hub.modules["signal"] = newer
        return await first(*args, **kwargs)

    monkeypatch.setattr(mods["whatsapp"], "async_send_text", swap)
    assert await fb.async_send(b["id"], "Hallo") == 2
    assert mods["signal"].texts == [] and newer.texts == []
    assert mods["telegram"].texts == [("-100", "Hallo")]


async def test_once_text_short_wa_quote(hass: HomeAssistant) -> None:
    """A WAHA stanza ID alone identifies the protected quoted message."""
    fb, mods = await _setup(hass)
    await _bridge(fb)
    wa = WahaWhatsAppModule(hass, fb.hub, "http://localhost", "", "test")
    fb.hub.modules["whatsapp"] = wa
    wa.status = STATUS_CONNECTED
    wa._client.request = AsyncMock(
        return_value={"id": "true_fam@g.us_ABC", "timestamp": 12345, "body": "secret"}
    )
    await fb.hub.once_texts.async_send("whatsapp", "fam@g.us", "secret", 5)
    reply = wa._visible_reply({"replyTo": {"id": "ABC", "body": "secret"}}, "fam@g.us")
    assert reply and reply["text"] == "secret"
    fb.hub.emit(
        {
            "type": "message",
            "module": "whatsapp",
            "message": {
                "id": "false_fam@g.us_DEF",
                "chat_id": "fam@g.us",
                "out": False,
                "text": "ordinary reply",
                "reply": reply,
            },
        }
    )
    await _settle(hass)
    for target in ("telegram", "signal"):
        assert [text for _, text in mods[target].texts] == ["ordinary reply"]
