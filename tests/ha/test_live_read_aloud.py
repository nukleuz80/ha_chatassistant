"""Read chats aloud on Echos and speakers (v2.58.0)."""

from __future__ import annotations

from typing import Any

import pytest
from test_live_privacy_v3 import _setup

from custom_components.chatassistant.read_aloud import blocks, chat_texts, describe
from custom_components.chatassistant.texts import async_load_texts
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError

pytestmark = pytest.mark.usefixtures("german")

DOMAIN = "chatassistant"
ECHO = "media_player.echo_show_kuche"
SPEAKER = "media_player.kueche_sonos"


class _FakeMod:
    key = "telegram"
    name = "Telegram"
    enabled = True
    connected = True

    def __init__(self) -> None:
        self.unread = {"c1": 2, "c2": 1, "c3": 9}

    async def async_list_chats(self, limit: int) -> list[dict[str, Any]]:
        return [
            {"module": "telegram", "id": "c1", "name": "Burak", "unread": self.unread["c1"], "kind": "user", "last_ts": "2026-12-06T11:00:00+00:00"},
            {"module": "telegram", "id": "c2", "name": "Familie", "unread": self.unread["c2"], "kind": "group", "last_ts": "2026-12-06T10:00:00+00:00"},
            {"module": "telegram", "id": "c3", "name": "Bot", "unread": self.unread["c3"], "kind": "bot", "muted": True, "last_ts": "2026-12-06T12:00:00+00:00"},
        ]

    async def async_get_messages(self, chat_id: str, limit: int, before: Any) -> list[dict[str, Any]]:
        data = {
            "c1": [
                {"id": 1, "text": "alt", "out": False},
                {"id": 2, "text": "Hallo, siehe https://x.de", "out": False},
                {"id": 3, "media": "photo", "text": "", "out": False},
            ],
            "c2": [{"id": 9, "text": "Essen ist fertig", "sender": "Anna", "out": False}],
            "c3": [{"id": 5, "text": "Bot", "out": False}],
        }[chat_id]
        return data[-limit:]

    async def async_unread_count(self, chat_id: str) -> int:
        return self.unread[chat_id]

    async def async_mark_read(self, chat_id: str) -> None:
        raise AssertionError("no receipts without the option")

    async def async_stop(self) -> None:
        return None


async def test_texts_and_blocks(hass: HomeAssistant) -> None:
    """Spoken form: links, media, long messages, group senders, blocks."""
    await async_load_texts(hass)
    assert describe(hass, {"text": "Schau https://a.b/c"}, 300) == "Schau Link"
    assert describe(hass, {"media": "voice", "transcript": "Bin gleich da"}, 300) == "Sprachnachricht: Bin gleich da"
    long = describe(hass, {"text": "Wort " * 200}, 300)
    assert long.endswith("lange Nachricht, einzeln anhören.") and len(long) < 260
    assert len(describe(hass, {"text": "Wort " * 200}, None)) > 900
    lines = chat_texts(hass, {"name": "Familie", "kind": "group"}, [{"text": "Hi", "sender": "Anna"}], {"sender": True, "long": 300})
    assert lines == ["Familie, eine neue Nachricht.", "Anna: Hi"]
    parts = blocks(["a" * 700, "b" * 700, "kurz"], 1200)
    assert len(parts) == 2 and all(len(p) <= 1200 for p in parts)


async def _ready(hass: HomeAssistant, **options: Any) -> tuple[_FakeMod, list[ServiceCall], list[ServiceCall]]:
    await _setup(hass, **options)
    mod = _FakeMod()
    hass.data[DOMAIN]["messenger_hub"].modules = {"telegram": mod}
    echo_calls: list[ServiceCall] = []
    tts_calls: list[ServiceCall] = []
    hass.services.async_register("notify", "alexa_media_echo_show_kuche", echo_calls.append)
    hass.services.async_register("tts", "speak", tts_calls.append)
    hass.states.async_set(ECHO, "idle")
    hass.states.async_set(SPEAKER, "idle")
    hass.states.async_set("tts.home_assistant_cloud", "unknown")
    return mod, echo_calls, tts_calls


async def test_service_reads_unread_on_echo_and_marks_read(hass: HomeAssistant) -> None:
    """Newest first, muted skipped, then the local read marker hides them."""
    mod, echo_calls, _tts = await _ready(hass)
    res = await hass.services.async_call(
        DOMAIN, "read_unread", {"target": ECHO}, blocking=True, return_response=True
    )
    await hass.async_block_till_done()
    assert res == {"chats": 2}
    spoken = " ".join(c.data["message"] for c in echo_calls)
    assert spoken.startswith("2 ungelesene Chats. Burak, 2 neue Nachrichten.")
    assert "Hallo, siehe Link Foto" in spoken and "Anna: Essen ist fertig" in spoken
    assert "Bot" not in spoken
    assert echo_calls[0].data["data"] == {"type": "announce"}
    found = hass.data[DOMAIN]["messenger_hub"].read_markers
    chats = await mod.async_list_chats(10)
    found.apply(chats)
    assert [c["unread"] for c in chats] == [0, 0, 9]


@pytest.mark.freeze_time("2026-01-02T12:00:00Z")
async def test_service_speaker_uses_tts_and_quiet_time(hass: HomeAssistant) -> None:
    """Other speakers get one tts.speak with the chosen voice; quiet time refuses."""
    _mod, _echo, tts_calls = await _ready(
        hass, announce_quiet_from="00:00:00", announce_quiet_to="23:59:59"
    )
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call(
            DOMAIN, "read_unread", {"target": SPEAKER}, blocking=True
        )
    assert err.value.translation_key == "read_quiet_time"
    await hass.services.async_call(
        DOMAIN, "read_unread", {"target": SPEAKER, "ignore_quiet": True, "mark_read": False}, blocking=True
    )
    assert len(tts_calls) == 1
    call = tts_calls[0]
    assert call.data["entity_id"] in ("tts.home_assistant_cloud", ["tts.home_assistant_cloud"])
    assert call.data["media_player_entity_id"] == SPEAKER
    assert "Burak" in call.data["message"]


async def test_ws_info_and_speak_only_configured(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """The card may only use speakers from the settings."""
    _mod, echo_calls, _tts = await _ready(hass, read_targets=[ECHO])
    client = await hass_ws_client()
    await client.send_json({"id": 1, "type": "chatassistant/read/info"})
    info = (await client.receive_json())["result"]
    assert info["engine"] == "tts.home_assistant_cloud"
    assert info["targets"][0]["entity_id"] == ECHO and info["targets"][0]["echo"] is True
    await client.send_json({"id": 2, "type": "chatassistant/read/speak", "target": SPEAKER, "texts": ["x"]})
    assert (await client.receive_json())["error"]["code"] == "not_allowed"
    await client.send_json({"id": 3, "type": "chatassistant/read/speak", "target": ECHO, "texts": ["Hallo"]})
    assert (await client.receive_json())["result"] == {"started": True}
    await hass.async_block_till_done(wait_background_tasks=True)
    assert echo_calls[-1].data["message"] == "Hallo"


async def test_options_step_read_aloud(hass: HomeAssistant) -> None:
    """Settings are saved in their own step."""
    entry = await _setup(hass)
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "notifications"}
    )
    assert "read_aloud" in flow["menu_options"]
    flow = await hass.config_entries.options.async_configure(flow["flow_id"], {"next_step_id": "read_aloud"})
    assert flow["type"] is FlowResultType.FORM
    res = await hass.config_entries.options.async_configure(
        flow["flow_id"],
        {"read_targets": [ECHO], "read_long_chars": 250, "read_sender": False, "read_skip_muted": True},
    )
    assert res["type"] is FlowResultType.CREATE_ENTRY
    # Saving options schedules a config entry reload that must finish before teardown.
    await hass.async_block_till_done()
    assert entry.options["read_targets"] == [ECHO] and entry.options["read_long_chars"] == 250
