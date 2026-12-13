"""Unit tests for Xplora Watch WebSocket helpers and access checks."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

from custom_components.chatassistant.websocket_xplora import (
    _chat_messages,
    _is_message_entry,
    _message_sensor,
    _message_timestamp_ms,
)


def _entry(**overrides: object) -> SimpleNamespace:
    defaults: dict[str, object] = {
        "entity_id": "sensor.kid_watch_message_123",
        "unique_id": "kid_watch_message_123",
        "platform": "xplora_watch",
        "domain": "sensor",
        "config_entry_id": "cfg-1",
        "original_name": "Message",
        "disabled": False,
    }
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def test_entry_identification_and_message_sensor_validation() -> None:
    """Test Xplora message sensor identification and incomplete state rejection."""
    valid = _entry()
    assert _is_message_entry(valid) is True  # type: ignore[arg-type]
    assert _is_message_entry(_entry(platform="other")) is False  # type: ignore[arg-type]
    assert _is_message_entry(_entry(original_name="Other")) is False  # type: ignore[arg-type]

    hass = MagicMock()
    # Missing required attributes (wuid / account_user_id) -> None
    incomplete_state = SimpleNamespace(
        state="ok", attributes={"entry_id": "cfg-1", "wuid": ""}
    )
    assert _message_sensor(hass, valid, state=incomplete_state) is None  # type: ignore[arg-type]

    # Disabled entry -> None
    assert _message_sensor(hass, _entry(disabled=True)) is None  # type: ignore[arg-type]


def test_chat_messages_parsing_and_malformed_rows() -> None:
    """Test parsing of text, image, voice, emoticon, and malformed message rows."""
    assert _message_timestamp_ms({"create": 1700000000}, {}) == 1700000000000
    assert _message_timestamp_ms({"create": "bad"}, {}) is None

    state = SimpleNamespace(
        state="ok",
        attributes={
            "entry_id": "cfg-1",
            "wuid": "w1",
            "account_user_id": "parent-1",
            "list": [
                "not-a-dict",
                {"type": "TEXT", "msgId": "", "data": {"text": "no id"}},
                {"type": "TEXT", "msgId": "m_empty", "data": {"text": ""}},
                {
                    "type": "TEXT",
                    "msgId": "m1",
                    "create": 1700000001,
                    "sender": {"id": "parent-1"},
                    "data": {"text": "Hi kid"},
                },
                {
                    "type": "IMAGE",
                    "msgId": "m2",
                    "create": 1700000002,
                    "sender": {"userId": "kid-1"},
                    "data": {},
                },
                {
                    "type": "EMOTICON",
                    "msgId": "m3",
                    "create": 1700000003,
                    "sender": {"id": "kid-1"},
                    "data": {"emoticon_id": "smile"},
                },
            ],
        },
    )
    media_types: dict[str, str] = {}
    parsed = _chat_messages(state, media_types=media_types)  # type: ignore[arg-type]
    assert [m["id"] for m in parsed] == ["m1", "m2", "m3"]
    assert parsed[0]["outgoing"] is True
    assert parsed[0]["text"] == "Hi kid"
    assert parsed[1]["kind"] == "image"
    assert parsed[1]["outgoing"] is False
    assert media_types == {"m2": "IMAGE"}
    assert parsed[2]["kind"] == "emoticon"
    assert parsed[2]["emoticon_id"] == "smile"
