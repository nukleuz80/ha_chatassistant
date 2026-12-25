"""Tests for F16 messenger polls WS commands, normalization, and archive (#147)."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from telethon.tl import types as tl_types

from custom_components.chatassistant.const import DOMAIN, SIGNAL_MESSENGER_EVENT
from custom_components.chatassistant.messenger import MessengerHub
from custom_components.chatassistant.messenger.base import (
    STATUS_CONNECTED,
    MessengerModule,
)
from custom_components.chatassistant.messenger.discord import DiscordModule
from custom_components.chatassistant.messenger.matrix import MatrixModule
from custom_components.chatassistant.messenger.telegram_user import TelegramUserModule
from custom_components.chatassistant.messenger.whatsapp_waha import WahaWhatsAppModule
from custom_components.chatassistant.runtime_data import ChatAssistantRuntimeData
from custom_components.chatassistant.websocket_messenger import (
    async_setup_messenger_websocket,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.setup import async_setup_component


class _UnsupportedPollModule(MessengerModule):
    """Module without poll support."""

    def __init__(self, key: str = "signal") -> None:
        super().__init__()
        self.key = key
        self.name = key.title()
        self.status = STATUS_CONNECTED

    async def async_start(self) -> None:
        self.status = STATUS_CONNECTED

    async def async_stop(self) -> None:
        return None

    async def async_list_chats(self, limit: int) -> list[dict[str, Any]]:
        return []

    async def async_get_messages(
        self, chat_id: str, limit: int, before: int | str | None = None
    ) -> list[dict[str, Any]]:
        return []

    async def async_send_text(
        self,
        chat_id: str,
        text: str,
        reply_to: int | str | None = None,
        mentions: list[str] | None = None,
    ) -> dict[str, Any]:
        return {}

    async def async_mark_read(self, chat_id: str) -> None:
        return None

    async def async_get_media(self, chat_id: str, message_id: str) -> tuple[bytes, str]:
        return b"", "application/octet-stream"


def _attach_hub(hass: HomeAssistant, hub: MessengerHub) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, data={}, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    entry.mock_state(hass, ConfigEntryState.LOADED)
    manager = MagicMock()
    manager.async_unload = AsyncMock()
    manager.user_mutes = MagicMock(is_muted=MagicMock(return_value=False))
    entry.runtime_data = ChatAssistantRuntimeData(
        session_manager=manager,
        stt_bridge=MagicMock(),
        messenger_hub=hub,
        scheduled=MagicMock(),
        transcriber=MagicMock(),
    )
    return entry


@pytest.mark.asyncio
async def test_polls_waha_create_vote_archive_and_event(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """WAHA poll_create persists in archive, poll_vote sends vote, and poll_update emits."""
    assert await async_setup_component(hass, "websocket_api", {})
    hub = MessengerHub(hass)
    hub.archive.configure(True, 30)

    wa = WahaWhatsAppModule(hass, hub, "http://127.0.0.1:3000", "key", "default")
    wa.status = STATUS_CONNECTED
    calls: list[tuple[str, str, Any]] = []

    async def fake_request(method: str, path: str, **kwargs: Any) -> Any:
        calls.append((method, path, kwargs.get("json_body")))
        if path == "/api/sendPoll":
            return {"id": "true_123@c.us_POLL1"}
        return {"ok": True}

    wa._client.request = AsyncMock(side_effect=fake_request)
    hub.modules["whatsapp"] = wa
    _attach_hub(hass, hub)
    async_setup_messenger_websocket(hass)
    client = await hass_ws_client(hass)

    events: list[dict[str, Any]] = []

    @callback
    def collect(event: dict[str, Any]) -> None:
        # Without @callback the events run in threads, in any order
        events.append(event)

    unsub = async_dispatcher_connect(hass, SIGNAL_MESSENGER_EVENT, collect)
    try:
        await client.send_json(
            {
                "id": 1,
                "type": "chatassistant/messenger/poll_create",
                "module": "whatsapp",
                "chat_id": "123@c.us",
                "question": "Wann treffen wir uns?",
                "options": ["Montag", "Dienstag"],
                "multiple_answers": True,
            }
        )
        res = await client.receive_json()
        assert res["success"] is True
        msg = res["result"]["message"]
        assert msg["id"] == "true_123@c.us_POLL1"
        assert msg["poll"]["question"] == "Wann treffen wir uns?"
        assert msg["poll"]["multiple_answers"] is True
        assert [o["text"] for o in msg["poll"]["options"]] == ["Montag", "Dienstag"]

        # The archive is written in the background
        await hass.async_block_till_done(wait_background_tasks=True)
        archived = await hub.archive.async_get_messages("whatsapp", "123@c.us", limit=10)
        assert archived[0]["poll"]["question"] == "Wann treffen wir uns?"

        await client.send_json(
            {
                "id": 2,
                "type": "chatassistant/messenger/poll_vote",
                "module": "whatsapp",
                "chat_id": "123@c.us",
                "message_id": "true_123@c.us_POLL1",
                "option_ids": ["1"],
            }
        )
        vote_res = await client.receive_json()
        assert vote_res["result"] == {"voted": True, "option_ids": ["1"]}
        vote_calls = [body for _, p, body in calls if p == "/api/sendPollVote"]
        assert len(vote_calls) == 1
        assert vote_calls[0]["votes"] == ["Dienstag"]

        # Unknown poll must fail instead of sending raw indices
        await client.send_json(
            {
                "id": 3,
                "type": "chatassistant/messenger/poll_vote",
                "module": "whatsapp",
                "chat_id": "123@c.us",
                "message_id": "unknown_poll_id",
                "option_ids": ["0"],
            }
        )
        unknown_res = await client.receive_json()
        assert unknown_res["success"] is False
        assert len([p for _, p, _ in calls if p == "/api/sendPollVote"]) == 1

        # Incoming poll.vote webhook emits poll_update and updates archive
        await wa._handle_event(
            {
                "event": "poll.vote",
                "session": "default",
                "payload": {
                    "pollId": "true_123@c.us_POLL1",
                    "chatId": "123@c.us",
                    "fromMe": True,
                    "selectedOptions": ["Dienstag"],
                },
            }
        )
        await hass.async_block_till_done(wait_background_tasks=True)
        poll_events = [e for e in events if e.get("type") == "poll_update"]
        assert len(poll_events) == 1
        assert poll_events[0]["poll"]["total_votes"] == 1
        assert poll_events[0]["poll"]["options"][1]["votes"] == 1
        assert poll_events[0]["poll"]["options"][1]["voted"] is True
        archived_after = await hub.archive.async_get_messages("whatsapp", "123@c.us", limit=10)
        assert archived_after[0]["poll"]["total_votes"] == 1
    finally:
        unsub()


@pytest.mark.asyncio
async def test_polls_telegram_normalize_create_and_vote(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """Telegram normalizes incoming MessageMediaPoll and supports create + vote."""
    assert await async_setup_component(hass, "websocket_api", {})
    hub = MessengerHub(hass)
    tg = TelegramUserModule(hass, hub, 1, "hash", "session")
    tg.status = STATUS_CONNECTED

    tg_poll = tl_types.Poll(
        id=777,
        hash=0,
        question=tl_types.TextWithEntities(text="Kaffee oder Tee?", entities=[]),
        answers=[
            tl_types.PollAnswer(
                text=tl_types.TextWithEntities(text="Kaffee", entities=[]),
                option=b"\xff\x00",
            ),
            tl_types.PollAnswer(
                text=tl_types.TextWithEntities(text="Tee", entities=[]),
                option=b"\xfe\x01",
            ),
        ],
    )
    tg_results = tl_types.PollResults(
        total_voters=3,
        results=[
            tl_types.PollAnswerVoters(option=b"\xff\x00", voters=2, chosen=True),
            tl_types.PollAnswerVoters(option=b"\xfe\x01", voters=1, chosen=False),
        ],
    )
    raw_msg = SimpleNamespace(
        id=55,
        text="",
        message="",
        date=datetime(2026, 12, 10, 10, 0, tzinfo=UTC),
        out=False,
        sender=SimpleNamespace(id=9, first_name="Mia", last_name="", username="mia"),
        media=tl_types.MessageMediaPoll(poll=tg_poll, results=tg_results),
        entities=None,
        reply_to=None,
        edit_date=None,
        fwd_from=None,
        reactions=None,
        via_bot_id=None,
        mentioned=False,
        action=None,
        web_preview=None,
        photo=None,
        sticker=None,
        voice=None,
        video=None,
        video_note=None,
        gif=None,
        audio=None,
        document=None,
        file=None,
        geo=None,
    )
    norm = tg._message(raw_msg, "100").to_dict()
    assert norm["poll"]["question"] == "Kaffee oder Tee?"
    assert norm["poll"]["total_votes"] == 3
    assert norm["poll"]["options"][0] == {"id": "ff00", "text": "Kaffee", "votes": 2, "voted": True}

    tg._entity = AsyncMock(return_value="peer_100")  # type: ignore[method-assign]
    tg_client = AsyncMock()
    tg_client.send_message = AsyncMock(
        return_value=SimpleNamespace(id=56, date=datetime(2026, 12, 10, 10, 5, tzinfo=UTC))
    )
    tg_client.disconnect = AsyncMock()
    tg._client = tg_client
    hub.modules["telegram"] = tg
    _attach_hub(hass, hub)
    async_setup_messenger_websocket(hass)
    client = await hass_ws_client(hass)

    events: list[dict[str, Any]] = []

    @callback
    def collect(event: dict[str, Any]) -> None:
        # Without @callback the events run in threads, in any order
        events.append(event)

    unsub = async_dispatcher_connect(hass, SIGNAL_MESSENGER_EVENT, collect)
    try:
        await client.send_json(
            {
                "id": 1,
                "type": "chatassistant/messenger/poll_create",
                "module": "telegram",
                "chat_id": "100",
                "question": "Mittag?",
                "options": ["Pizza", "Salat"],
            }
        )
        res = await client.receive_json()
        assert res["success"] is True
        assert res["result"]["message"]["poll"]["question"] == "Mittag?"
        assert res["result"]["message"]["poll"]["options"][0]["id"] == "30"

        await client.send_json(
            {
                "id": 2,
                "type": "chatassistant/messenger/poll_vote",
                "module": "telegram",
                "chat_id": "100",
                "message_id": "55",
                "option_ids": ["fe01"],
            }
        )
        assert (await client.receive_json())["result"] == {"voted": True, "option_ids": ["fe01"]}
        vote_req = tg_client.call_args_list[-1].args[0]
        assert vote_req.options == [b"\xfe\x01"]

        await tg._on_poll_update(
            tl_types.UpdateMessagePoll(
                poll_id=777,
                results=tl_types.PollResults(
                    total_voters=4,
                    results=[
                        tl_types.PollAnswerVoters(option=b"\xff\x00", voters=2, chosen=False),
                        tl_types.PollAnswerVoters(option=b"\xfe\x01", voters=2, chosen=True),
                    ],
                ),
            )
        )
        await hass.async_block_till_done()
        poll_events = [e for e in events if e.get("type") == "poll_update"]
        assert len(poll_events) == 1
        assert poll_events[0]["poll"]["total_votes"] == 4
        assert poll_events[0]["poll"]["options"][1] == {
            "id": "fe01",
            "text": "Tee",
            "votes": 2,
            "voted": True,
        }
    finally:
        unsub()


@pytest.mark.asyncio
async def test_polls_matrix_unencrypted_and_encrypted_blocked(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """Matrix supports m.poll in unencrypted rooms and rejects encrypted rooms."""
    assert await async_setup_component(hass, "websocket_api", {})
    hub = MessengerHub(hass)
    mx = MatrixModule(
        hass,
        hub,
        {"homeserver": "https://matrix.example.org", "access_token": "t", "user_id": "@alice:example.org"},
    )
    mx.status = STATUS_CONNECTED
    mx._room("!open:example.org")
    enc_room = mx._room("!enc:example.org")
    enc_room.encrypted = True

    ev = {
        "type": "m.poll.start",
        "event_id": "$poll_ev",
        "sender": "@bob:example.org",
        "origin_server_ts": 1700000000000,
        "content": {
            "m.poll": {
                "question": {"m.text": "Farbe?"},
                "max_selections": 1,
                "answers": [{"id": "a", "m.text": "Rot"}, {"id": "b", "m.text": "Blau"}],
            }
        },
    }
    norm = mx._message(ev, "!open:example.org").to_dict()
    assert norm["poll"]["question"] == "Farbe?"
    assert [o["text"] for o in norm["poll"]["options"]] == ["Rot", "Blau"]

    mx._client.request = AsyncMock(return_value={"event_id": "$new_poll"})
    hub.modules["matrix"] = mx
    _attach_hub(hass, hub)
    async_setup_messenger_websocket(hass)
    client = await hass_ws_client(hass)

    await client.send_json(
        {
            "id": 1,
            "type": "chatassistant/messenger/poll_create",
            "module": "matrix",
            "chat_id": "!open:example.org",
            "question": "Termin?",
            "options": ["Heute", "Morgen"],
        }
    )
    assert (await client.receive_json())["success"] is True

    await client.send_json(
        {
            "id": 2,
            "type": "chatassistant/messenger/poll_vote",
            "module": "matrix",
            "chat_id": "!open:example.org",
            "message_id": "$new_poll",
            "option_ids": ["0"],
        }
    )
    assert (await client.receive_json())["result"] == {"voted": True, "option_ids": ["0"]}

    await client.send_json(
        {
            "id": 3,
            "type": "chatassistant/messenger/poll_create",
            "module": "matrix",
            "chat_id": "!enc:example.org",
            "question": "Blockiert",
            "options": ["A", "B"],
        }
    )
    enc_err = await client.receive_json()
    assert enc_err["success"] is False
    assert enc_err["error"]["code"] == "messenger_error"

    # Matrix m.poll.response (latest per sender wins) + m.poll.end emit poll_update
    events: list[dict[str, Any]] = []

    @callback
    def collect(event: dict[str, Any]) -> None:
        # Without @callback the events run in threads, in any order
        events.append(event)

    unsub = async_dispatcher_connect(hass, SIGNAL_MESSENGER_EVENT, collect)
    try:
        mx._apply_joined(
            "!open:example.org",
            {
                "timeline": {
                    "events": [
                        {
                            "type": "m.poll.response",
                            "event_id": "$resp1",
                            "sender": "@bob:example.org",
                            "origin_server_ts": 1700000001000,
                            "content": {
                                "m.poll.response": {"answers": ["a"]},
                                "m.relates_to": {"rel_type": "m.reference", "event_id": "$poll_ev"},
                            },
                        },
                        {
                            "type": "m.poll.response",
                            "event_id": "$resp2",
                            "sender": "@bob:example.org",
                            "origin_server_ts": 1700000002000,
                            "content": {
                                "m.poll.response": {"answers": ["b"]},
                                "m.relates_to": {"rel_type": "m.reference", "event_id": "$poll_ev"},
                            },
                        },
                        {
                            "type": "m.poll.response",
                            "event_id": "$resp3",
                            "sender": "@alice:example.org",
                            "origin_server_ts": 1700000003000,
                            "content": {
                                "m.poll.response": {"answers": ["b"]},
                                "m.relates_to": {"rel_type": "m.reference", "event_id": "$poll_ev"},
                            },
                        },
                    ]
                }
            },
            emit=True,
            direct_rooms=set(),
        )
        await hass.async_block_till_done()
        poll_events = [e for e in events if e.get("type") == "poll_update"]
        assert len(poll_events) == 1
        assert poll_events[0]["poll"]["total_votes"] == 2
        assert poll_events[0]["poll"]["options"] == [
            {"id": "a", "text": "Rot", "votes": 0, "voted": False},
            {"id": "b", "text": "Blau", "votes": 2, "voted": True},
        ]

        mx._apply_joined(
            "!open:example.org",
            {
                "timeline": {
                    "events": [
                        {
                            "type": "m.poll.end",
                            "event_id": "$end1",
                            "sender": "@bob:example.org",
                            "origin_server_ts": 1700000004000,
                            "content": {
                                "m.poll.end": {},
                                "m.relates_to": {"rel_type": "m.reference", "event_id": "$poll_ev"},
                            },
                        }
                    ]
                }
            },
            emit=True,
            direct_rooms=set(),
        )
        await hass.async_block_till_done()
        poll_events = [e for e in events if e.get("type") == "poll_update"]
        assert len(poll_events) == 2
        assert poll_events[-1]["poll"]["closed"] is True
    finally:
        unsub()


@pytest.mark.asyncio
async def test_polls_discord_no_bot_vote_signal_unsupported_and_permissions(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
) -> None:
    """Discord normalizes polls but blocks bot voting; Signal unsupported; non-admin rejected."""
    assert await async_setup_component(hass, "websocket_api", {})
    hub = MessengerHub(hass)
    dc = DiscordModule(hass, hub, {"token": "t", "bot_id": "1"})
    dc.status = STATUS_CONNECTED
    dc._add_channel({"id": "555", "type": 0, "name": "general"})
    norm_dc = dc._message(
        {
            "id": "900",
            "channel_id": "555",
            "author": {"id": "2", "username": "Bob"},
            "content": "",
            "poll": {
                "question": {"text": "Discord Umfrage"},
                "allow_multiselect": False,
                "answers": [
                    {"answer_id": 1, "poll_media": {"text": "Ja"}},
                    {"answer_id": 2, "poll_media": {"text": "Nein"}},
                ],
                "results": {"is_finalized": False, "answer_counts": [{"id": 1, "count": 4}]},
            },
        },
        "555",
    ).to_dict()
    assert norm_dc["poll"]["question"] == "Discord Umfrage"
    assert norm_dc["poll"]["options"][0]["votes"] == 4

    hub.modules["discord"] = dc
    hub.modules["signal"] = _UnsupportedPollModule("signal")
    _attach_hub(hass, hub)
    async_setup_messenger_websocket(hass)

    guest = await hass_ws_client(hass, hass_read_only_access_token)
    await guest.send_json(
        {
            "id": 1,
            "type": "chatassistant/messenger/poll_create",
            "module": "discord",
            "chat_id": "555",
            "question": "Q?",
            "options": ["A", "B"],
        }
    )
    assert (await guest.receive_json())["error"]["code"] == "unauthorized"

    admin = await hass_ws_client(hass)
    await admin.send_json(
        {
            "id": 2,
            "type": "chatassistant/messenger/poll_vote",
            "module": "discord",
            "chat_id": "555",
            "message_id": "900",
            "option_ids": ["1"],
        }
    )
    dc_vote_err = await admin.receive_json()
    assert dc_vote_err["success"] is False
    assert dc_vote_err["error"]["code"] == "messenger_error"

    await admin.send_json(
        {
            "id": 3,
            "type": "chatassistant/messenger/poll_create",
            "module": "signal",
            "chat_id": "s1",
            "question": "Q?",
            "options": ["A", "B"],
        }
    )
    sig_err = await admin.receive_json()
    assert sig_err["success"] is False
    assert sig_err["error"]["code"] == "messenger_error"
