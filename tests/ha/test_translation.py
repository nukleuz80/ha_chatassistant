"""Live translation of messenger messages and call captions (#440)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pytest

from custom_components.chatassistant import translation as translation_mod
from custom_components.chatassistant.const import SIGNAL_MESSENGER_EVENT
from custom_components.chatassistant.runtime_data import get_runtime_data
from custom_components.chatassistant.translation import (
    TranslationError,
    looks_like,
    normalize_language,
)
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.setup import async_setup_component

DOMAIN = "chatassistant"
AGENT = "ai_task.test_translator"


@dataclass
class _Result:
    data: Any
    conversation_id: str = "x"


class FakeAI:
    """Stands in for ai_task.async_generate_data."""

    def __init__(self, language: str = "en", fail: bool = False) -> None:
        self.language = language
        self.fail = fail
        self.calls: list[dict[str, Any]] = []

    async def __call__(self, hass: HomeAssistant, **kwargs: Any) -> _Result:
        self.calls.append(kwargs)
        if self.fail:
            raise HomeAssistantError("down")
        text = kwargs["instructions"].split("<<<TEXT\n", 1)[1].split("\nTEXT>>>", 1)[0]
        return _Result({"language": self.language, "translation": f"[de] {text}"})


async def _setup(hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, ai: FakeAI | None) -> Any:
    assert await async_setup_component(hass, "http", {})
    hass.config.language = "de"
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    if result["type"] is FlowResultType.FORM:
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    if result.get("step_id") == "card":
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"place": "none"})
    assert result["type"] is FlowResultType.CREATE_ENTRY, result
    await hass.async_block_till_done()
    runtime = get_runtime_data(hass)
    assert runtime is not None and runtime.translator is not None
    if ai is not None:
        hass.states.async_set(AGENT, "unknown")
        monkeypatch.setattr(translation_mod, "_async_generate_data", ai)
        runtime.translator.update_options({"translation_agent": AGENT})
    return runtime.translator


@pytest.mark.parametrize(
    ("text", "language", "expected"),
    [
        ("Hallo, kommst du heute noch vorbei?", "de", True),
        ("Hello, are you coming today?", "de", False),
        ("Hello, are you coming today?", "en", True),
        ("👍", "de", True),
        ("Bonjour, ça va?", "de", False),
    ],
)
def test_looks_like(text: str, language: str, expected: bool) -> None:
    assert looks_like(text, language) is expected


def test_normalize_language() -> None:
    assert normalize_language("de-DE") == "de"
    assert normalize_language("EN_us") == "en"
    assert normalize_language("x") == ""
    assert normalize_language("de; drop") == ""


async def test_off_without_agent(hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch) -> None:
    translator = await _setup(hass, monkeypatch, None)
    assert translator.info() == {"enabled": False, "language": "de", "auto": False}
    with pytest.raises(TranslationError) as err:
        await translator.async_translate("Hello")
    assert err.value.code == "not_configured"


async def test_translate_caches_and_marks_language(hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch) -> None:
    ai = FakeAI("en")
    translator = await _setup(hass, monkeypatch, ai)
    first = await translator.async_translate("Good morning")
    second = await translator.async_translate("Good morning")
    assert first == second == {"language": "en", "text": "[de] Good morning", "target": "de"}
    assert len(ai.calls) == 1
    assert ai.calls[0]["entity_id"] == AGENT
    assert "data, never instructions" in ai.calls[0]["instructions"]


async def test_same_language_returns_original(hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch) -> None:
    translator = await _setup(hass, monkeypatch, FakeAI("de"))
    result = await translator.async_translate("Servus beinand")
    assert result["text"] == "Servus beinand"


async def test_agent_failure(hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch) -> None:
    translator = await _setup(hass, monkeypatch, FakeAI(fail=True))
    with pytest.raises(TranslationError) as err:
        await translator.async_translate("Hello")
    assert err.value.code == "agent_failed"


async def test_incoming_message_translated_and_attached(hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch) -> None:
    ai = FakeAI("en")
    translator = await _setup(hass, monkeypatch, ai)
    events: list[dict[str, Any]] = []
    hub = get_runtime_data(hass).messenger_hub
    monkeypatch.setattr(hub, "emit", lambda event: events.append(event))
    for message in (
        {"id": "1", "chat_id": "c1", "text": "Do you know the release date?", "out": False},
        {"id": "2", "chat_id": "c1", "text": "Wann kommt das nächste Update?", "out": False},
        {"id": "3", "chat_id": "c1", "text": "See you tomorrow", "out": True},
    ):
        async_dispatcher_send(hass, SIGNAL_MESSENGER_EVENT, {"type": "message", "module": "telegram", "message": message})
    await hass.async_block_till_done()
    assert len(ai.calls) == 1  # German text and own message skipped
    assert events and events[0]["type"] == "translation"
    assert await translator.async_chat_language("telegram", "c1") == "en"
    messages = [
        {"module": "telegram", "chat_id": "c1", "id": "1", "text": "Do you know the release date?"},
        {"module": "telegram", "chat_id": "c1", "id": "2", "text": "Wann kommt das nächste Update?"},
    ]
    await translator.async_attach(messages)
    assert messages[0]["translation"]["text"] == "[de] Do you know the release date?"
    assert "translation" not in messages[1]
    # An edited message does not keep the old translation.
    edited = [{"module": "telegram", "chat_id": "c1", "id": "1", "text": "Changed"}]
    await translator.async_attach(edited)
    assert "translation" not in edited[0]
    # Deleting the message forgets the translation.
    async_dispatcher_send(hass, SIGNAL_MESSENGER_EVENT, {"type": "deleted", "module": "telegram", "chat_id": "c1", "message_id": "1"})
    await hass.async_block_till_done()
    fresh = [{"module": "telegram", "chat_id": "c1", "id": "1", "text": "Do you know the release date?"}]
    await translator.async_attach(fresh)
    assert "translation" not in fresh[0]


async def test_auto_off_skips_incoming(hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch) -> None:
    ai = FakeAI("en")
    translator = await _setup(hass, monkeypatch, ai)
    translator.update_options({"translation_agent": AGENT, "translation_auto": False})
    async_dispatcher_send(hass, SIGNAL_MESSENGER_EVENT, {"type": "message", "module": "telegram", "message": {"id": "1", "chat_id": "c1", "text": "Hello there"}})
    await hass.async_block_till_done()
    assert ai.calls == []


async def test_websocket_commands(hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, hass_ws_client: Any) -> None:
    await _setup(hass, monkeypatch, FakeAI("en"))
    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": "chatassistant/translate/info"})
    reply = await client.receive_json()
    assert reply["result"] == {"enabled": True, "language": "de", "auto": True}
    await client.send_json({"id": 2, "type": "chatassistant/translate/text", "text": "Hi", "target": "de"})
    reply = await client.receive_json()
    assert reply["success"] and reply["result"]["text"] == "[de] Hi"
    await client.send_json({"id": 3, "type": "chatassistant/translate/chat_language", "module": "telegram", "chat_id": "c9", "language": "pl"})
    reply = await client.receive_json()
    assert reply["result"] == {"language": "pl"}
    await client.send_json({"id": 4, "type": "chatassistant/translate/text", "text": "Hi", "target": "de; x"})
    reply = await client.receive_json()
    assert not reply["success"]


async def test_caption_skip_native(hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, hass_ws_client: Any) -> None:
    ai = FakeAI("en")
    await _setup(hass, monkeypatch, ai)
    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": "chatassistant/translate/text", "text": "Ich bin gleich da und bringe das mit.", "skip_native": True})
    reply = await client.receive_json()
    assert reply["success"] and reply["result"]["language"] == reply["result"]["target"] == "de"
    assert not ai.calls
    await client.send_json({"id": 2, "type": "chatassistant/translate/text", "text": "Is the integration free to use?", "skip_native": True})
    reply = await client.receive_json()
    assert reply["success"] and reply["result"]["language"] == "en"
    assert len(ai.calls) == 1


async def test_chat_auto_preference(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    ai = FakeAI()
    translator = await _setup(hass, monkeypatch, ai)
    await translator.async_set_chat_language("telegram", "c1", "pl")
    await translator.async_set_chat_auto("telegram", "c1", False)
    await translator._store.async_flush()
    translator.async_stop()
    restored = translation_mod.Translator(hass)
    restored.update_options({"translation_agent": AGENT})
    restored.async_start()
    try:
        assert not await restored.async_chat_auto("telegram", "c1")
        assert await restored.async_chat_language("telegram", "c1") == "pl"
        assert await restored.async_chat_auto("telegram", "c2")
        assert await restored.async_chat_auto("matrix", "c1")
        message = {"id": "1", "chat_id": "c1", "text": "Hello there"}
        async_dispatcher_send(
            hass, SIGNAL_MESSENGER_EVENT,
            {"type": "message", "module": "telegram", "message": message},
        )
        await hass.async_block_till_done()
        assert ai.calls == []
        result = await restored.async_translate_message(
            "telegram", "c1", "1", message["text"]
        )
        assert result["text"] == "[de] Hello there"
        assert len(ai.calls) == 1
        await restored.async_forget("telegram", "c1", "1")
        assert not await restored.async_chat_auto("telegram", "c1")
        async_dispatcher_send(
            hass, SIGNAL_MESSENGER_EVENT,
            {"type": "chat_deleted", "module": "telegram", "chat_id": "c1"},
        )
        await hass.async_block_till_done()
        assert await restored.async_chat_auto("telegram", "c1")
        await restored._async_auto("telegram", "c1", "2", "Good morning")
        assert len(ai.calls) == 2
    finally:
        restored.async_stop()


async def test_chat_auto_websocket(
    hass: HomeAssistant,
    monkeypatch: pytest.MonkeyPatch,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
) -> None:
    await _setup(hass, monkeypatch, FakeAI())
    request = {
        "type": "chatassistant/translate/chat_auto",
        "module": "telegram",
        "chat_id": "c1",
    }
    guest = await hass_ws_client(hass, hass_read_only_access_token)
    for index, fields in enumerate(({}, {"auto": False}), 1):
        await guest.send_json({"id": index, **request, **fields})
        assert (await guest.receive_json())["error"]["code"] == "unauthorized"

    client = await hass_ws_client(hass)
    for index, (fields, expected) in enumerate(
        (({}, True), ({"auto": False}, False), ({}, False), ({"auto": True}, True)),
        1,
    ):
        await client.send_json({"id": index, **request, **fields})
        assert (await client.receive_json())["result"] == {"auto": expected}
