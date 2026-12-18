from __future__ import annotations

import asyncio
import io
import logging
import math
import struct
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID
import wave

import pytest

from custom_components.chatassistant import assist_media, transcripts
from custom_components.chatassistant.telephony import PhoneManager
from homeassistant.components import conversation, stt
from homeassistant.const import CONF_LLM_HASS_API
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.intent import IntentResponse


def request(uid: str) -> dict[str, str]:
    return {
        "Event": "UserEvent",
        "UserEvent": "CAAssist",
        "Channel": f"PJSIP/caassist-0000000{uid}",
        "Context": "ca-assist",
        "Exten": "*44",
        "Uniqueid": uid,
    }


@pytest.fixture
def phone(hass: HomeAssistant, socket_enabled: None) -> PhoneManager:
    manager = PhoneManager(hass, MagicMock())
    manager.host = "127.0.0.1"
    manager._ami = MagicMock(connected=True, stop=AsyncMock())
    manager._ami.action = AsyncMock(return_value={"Response": "Success"})
    return manager


async def connect(
    phone: PhoneManager, uid: str
) -> tuple[asyncio.StreamReader, asyncio.StreamWriter, bytes]:
    phone._on_event(request(uid))
    await asyncio.sleep(0)
    fields = phone._ami.action.call_args.args[0]
    assert fields["Action"] == "Setvar"
    assert fields["Channel"] == request(uid)["Channel"]
    assert fields["Variable"] == "CA_MEDIA"
    token, address = fields["Value"].split(",")
    host, port = address.split(":")
    assert host == "127.0.0.1"
    reader, writer = await asyncio.open_connection(host, int(port))
    return reader, writer, b"\x01\x00\x10" + UUID(token).bytes


def tone(hz: int) -> bytes:
    samples = [int(5000 * math.sin(math.tau * hz * i / 8000)) for i in range(160)]
    return b"\x10\x01\x40" + struct.pack("<160h", *samples)


async def test_two_calls_without_cards(phone, caplog) -> None:
    """Two separate test tones, AMI hangup, then entry unload during playback."""
    phone._fire = MagicMock()
    first, a, key_a = await connect(phone, "1")
    second, b, key_b = await connect(phone, "2")
    assert key_a != key_b
    phone._on_event(request("1"))
    phone._on_event(request("3"))
    assert phone._ami.action.call_count == 2
    a.write(key_a[:5])
    b.write(key_b + tone(600))
    assert await second.readexactly(323) == tone(600)
    a.write(key_a[5:] + tone(400))
    assert await first.readexactly(323) == tone(400)
    assert not phone.calls
    phone._fire.assert_not_called()
    phone._on_event({"Event": "Hangup", "Uniqueid": "1"})
    assert await first.read() == b""
    b.write(tone(800))
    assert await second.readexactly(323) == tone(800)
    await phone.async_stop()
    assert await second.read() == b""
    assert not phone._media
    assert str(UUID(bytes=key_a[3:])) not in caplog.text
    for writer in (a, b):
        writer.close()
        await writer.wait_closed()


@pytest.mark.parametrize(
    "reason", ["timeout", "wrong", "header", "oversize", "end", "eof"]
)
async def test_media_cleanup(phone, monkeypatch, reason) -> None:
    if reason == "timeout":
        monkeypatch.setattr(assist_media, "CALL_SECONDS", 0.3)
    reader, writer, key = await connect(phone, "1")
    data = {
        "timeout": key,
        "wrong": key[:3] + bytes(16),
        "header": b"\x10\x00\x00",
        "oversize": key + b"\x10\xff\xfe",
        "end": key + bytes(3),
        "eof": key[:6],
    }
    writer.write(data[reason])
    if reason == "eof":
        writer.write_eof()
    assert await asyncio.wait_for(reader.read(), 2) == b""
    writer.close()
    await writer.wait_closed()
    assert not phone._media


async def test_rejected_action(phone) -> None:
    phone._ami.action.return_value = {"Response": "Error"}
    phone._on_event(request("1"))
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    assert not phone._media


async def test_trunks_cannot_request_media(phone) -> None:
    for trunk in ("fritzbox", "siptrunk2"):
        event = dict(request("1"), Channel=f"PJSIP/{trunk}-0001")
        phone._on_event(event)
        phone._on_event(dict(request("1"), Context="from-fritz"))
    phone._on_event(dict(request("1"), Exten="*43"))
    phone.host = "remote.invalid"
    phone._on_event(request("1"))
    assert not phone._media


async def test_normal_ringing_on_both_lines(phone) -> None:
    for uid, trunk in enumerate(("fritzbox", "siptrunk2"), 1):
        phone._on_event(
            {
                "Event": "UserEvent",
                "UserEvent": "CAIncoming",
                "Channel": f"PJSIP/{trunk}-0001",
                "Line": trunk,
                "Uniqueid": str(uid),
                "Number": "*44",
            }
        )
        assert phone.calls[str(uid)].line == trunk
        assert phone._manager.push.phone_incoming.call_count == uid
    assert not phone._media


async def test_ami_disconnect_during_setup(phone) -> None:
    """Losing AMI also closes the listener before a peer has connected."""
    phone._on_event(request("1"))
    await asyncio.sleep(0)
    value = phone._ami.action.call_args.args[0]["Value"]
    port = int(value.rsplit(":", 1)[1])
    task = phone._media["1"]
    phone._on_ami_state(False)
    await asyncio.gather(task, return_exceptions=True)
    assert not phone._media
    with pytest.raises(ConnectionRefusedError):
        await asyncio.open_connection("127.0.0.1", port)


def voice(frames: int) -> tuple[str, bytes]:
    data = io.BytesIO()
    with wave.open(data, "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", ""))
        wav.writeframes(b"\x01\x00" * 320 * frames)
    return "wav", data.getvalue()


class LocalAgent(conversation.ConversationEntity):
    supported_languages = "*"

    def __init__(self) -> None:
        self.entry = SimpleNamespace(data={"url": "http://localhost"}, options={})
        self.entry.runtime_data = SimpleNamespace(
            show=AsyncMock(
                return_value={"modelinfo": {"general.architecture": "local"}}
            )
        )
        self.subentry = SimpleNamespace(data={"model": "local"})
        self.questions = []

    async def _async_handle_message(self, user_input, chat_log):
        assert not chat_log.llm_api
        assert len(chat_log.content) == 2
        self.questions.append(user_input.text)
        logging.getLogger(__name__).error(user_input.text)
        response = IntentResponse(language="de")
        response.async_set_speech(f"Private reply {len(self.questions)}")
        return conversation.ConversationResult(response=response)


@pytest.fixture
def local(hass, monkeypatch):
    pipeline = SimpleNamespace(
        name="*44",
        language="de",
        conversation_engine="conversation.local",
        stt_engine="stt.local",
        stt_language="de",
        tts_engine="tts.local",
        tts_language="de",
        tts_voice="test",
    )
    hass.config.components.add("assist_pipeline")
    pipelines = [pipeline]
    monkeypatch.setitem(
        sys.modules,
        "homeassistant.components.assist_pipeline.pipeline",
        SimpleNamespace(async_get_pipelines=lambda _: pipelines),
    )
    monkeypatch.setitem(
        sys.modules,
        "homeassistant.components.tts.const",
        SimpleNamespace(DATA_COMPONENT="tts"),
    )
    for domain, platform in (
        ("conversation", "ollama"),
        ("stt", "wyoming"),
        ("tts", "wyoming"),
    ):
        er.async_get(hass).async_get_or_create(
            domain, platform, "local", suggested_object_id="local"
        )
    agent = LocalAgent()
    monkeypatch.setattr(
        LocalAgent._async_handle_message,
        "__module__",
        "homeassistant.components.ollama.conversation",
    )
    for module in (assist_media, transcripts):
        monkeypatch.setattr(module, "get_transcript_agent", lambda *_: agent)
    listener = MagicMock()
    listener.service.host = "127.0.0.1"
    listener.async_process_audio_stream = AsyncMock()
    monkeypatch.setattr(stt, "async_get_speech_to_text_entity", lambda *_: listener)
    speaker = MagicMock()
    speaker.service.host = "core-piper"
    speaker.async_get_tts_audio = AsyncMock(return_value=voice(1))
    hass.data["tts"] = SimpleNamespace(get_entity=lambda _: speaker)
    return SimpleNamespace(
        agent=agent,
        listener=listener,
        pipelines=pipelines,
        speak=speaker.async_get_tts_audio,
        recognize=listener.async_process_audio_stream,
    )


QUESTION = tone(400) * 10 + tone(0) * 31
PLAYBACK = b"\x10\x01\x40" + b"\x01\x00" * 160


async def start_dialog(phone, local):
    reader, writer, key = await connect(phone, "1")
    writer.write(key + QUESTION)
    assert await asyncio.wait_for(reader.readexactly(323), 3) == PLAYBACK
    await asyncio.sleep(0.05)
    local.speak.assert_awaited_once()
    notice, language, options = local.speak.await_args.args
    assert "lokal" in notice.lower()
    assert language == "de" and options == {"voice": "test"}
    local.recognize.assert_not_called()
    return reader, writer


@pytest.mark.parametrize("interrupt", [False, True])
async def test_two_questions(phone, local, hass, caplog, interrupt):
    events = []

    @callback
    def capture(event):
        events.append(event.data)

    remove = hass.bus.async_listen("*", capture)
    phone._fire = MagicMock()

    async def recognize(metadata, stream):
        assert metadata.sample_rate == 16000
        assert len(b"".join([part async for part in stream])) > 24000
        return stt.SpeechResult(
            f"Private question {local.recognize.await_count}",
            stt.SpeechResultState.SUCCESS,
        )

    local.recognize.side_effect = recognize
    local.speak.side_effect = [voice(1), voice(100 if interrupt else 1), voice(1)]
    reader, writer = await start_dialog(phone, local)
    try:
        for _ in range(2):
            writer.write(tone(0) + QUESTION)
            assert await asyncio.wait_for(reader.readexactly(323), 2) == PLAYBACK
            if not interrupt:
                await asyncio.sleep(0.05)
        assert local.agent.questions == ["Private question 1", "Private question 2"]
        assert [c.args[0] for c in local.speak.await_args_list[1:]] == [
            "Private reply 1",
            "Private reply 2",
        ]
        writer.write(bytes(3))
        assert await reader.read() == b""
        phone._fire.assert_not_called()
        assert "Private" not in caplog.text + repr(events)
    finally:
        remove()
        writer.close()
        await writer.wait_closed()


@pytest.mark.parametrize("phase", ["stt", "tts"])
async def test_cancel_provider(phone, local, phase):
    started = asyncio.Event()
    cancelled = asyncio.Event()

    async def block(*args):
        started.set()
        try:
            await asyncio.Future()
        finally:
            cancelled.set()

    reader, writer = await start_dialog(phone, local)
    if phase == "stt":
        local.recognize.side_effect = block
    else:
        local.recognize.return_value = stt.SpeechResult(
            "Private", stt.SpeechResultState.SUCCESS
        )
        local.speak.side_effect = block
    writer.write(QUESTION)
    await asyncio.wait_for(started.wait(), 2)
    if phase == "tts":
        writer.write(QUESTION)
        await asyncio.wait_for(cancelled.wait(), 2)
    writer.write_eof()
    await asyncio.wait_for(cancelled.wait(), 2)
    assert await reader.read() == b""
    writer.close()
    await writer.wait_closed()
    assert not phone._media


@pytest.mark.parametrize(
    "reason",
    [
        "tools",
        "alias",
        "cloud",
        "remote",
        "missing_stt",
        "missing_tts",
        "ambiguous",
        "external",
        "wrong_key",
        "public_ip",
        "language",
        "bad_format",
        "no_weights",
    ],
)
async def test_dialog_denied(phone, local, reason):
    if reason == "tools":
        local.agent.entry.data[CONF_LLM_HASS_API] = ["assist"]
    elif reason == "alias":
        local.agent.entry.runtime_data.show.return_value = {
            "remote_host": "example.org",
            "modelinfo": {"general.architecture": "test"},
        }
    elif reason == "cloud":
        local.agent.subentry.data["model"] = "test:cloud"
    elif reason == "remote":
        local.agent.entry.options["url"] = "https://example.org"
    elif reason == "missing_stt":
        local.pipelines[0].stt_engine = None
    elif reason == "missing_tts":
        local.pipelines[0].tts_engine = None
    elif reason == "ambiguous":
        local.pipelines *= 2
    elif reason == "public_ip":
        local.listener.service.host = "2001:4860::1"
    elif reason == "language":
        local.pipelines[0].tts_language = None
    elif reason == "bad_format":
        local.listener.check_metadata.return_value = False
    elif reason == "no_weights":
        local.agent.entry.runtime_data.show.return_value = {}
    elif reason == "external":
        local.listener.service.host = "example.org"
    reader, writer, key = await connect(phone, "1")
    writer.write(key if reason != "wrong_key" else key[:3] + bytes(16))
    assert await asyncio.wait_for(reader.read(), 2) == b""
    local.speak.assert_not_called()
    local.recognize.assert_not_called()
    assert not local.agent.questions
    writer.close()
    await writer.wait_closed()


@pytest.mark.parametrize(
    "reason", ["tools", "changed_model", "stt", "provider", "tts", "empty_wav"]
)
async def test_failure_after_notice(phone, local, caplog, reason):
    """No fallback or speech in logs when an engine fails or changes."""
    reader, writer = await start_dialog(phone, local)
    local.recognize.return_value = stt.SpeechResult(
        "Private question", stt.SpeechResultState.SUCCESS
    )
    if reason == "tools":
        local.agent.subentry.data[CONF_LLM_HASS_API] = ["assist"]
    elif reason == "changed_model":
        local.agent.subentry.data["model"] = "different"
    elif reason == "stt":
        local.recognize.return_value = stt.SpeechResult(
            None, stt.SpeechResultState.ERROR
        )
    elif reason == "provider":
        local.recognize.side_effect = RuntimeError("Private question")
    elif reason == "tts":
        local.speak.return_value = (None, None)
    else:
        local.speak.return_value = voice(0)
    writer.write(QUESTION)
    assert await asyncio.wait_for(reader.read(), 2) == b""
    if reason in {"tools", "changed_model", "stt", "provider"}:
        assert not local.agent.questions
    assert "Private" not in caplog.text
    writer.close()
    await writer.wait_closed()


async def test_empty_recognition_then_question(phone, local):
    """Silence and empty results never reach the agent."""
    pipeline = local.pipelines[0]
    pipeline.language = pipeline.tts_language = pipeline.stt_language = "en"
    local.recognize.side_effect = [
        stt.SpeechResult(" ", stt.SpeechResultState.SUCCESS),
        stt.SpeechResult("Private", stt.SpeechResultState.SUCCESS),
    ]
    reader, writer, key = await connect(phone, "1")
    writer.write(key)
    assert await asyncio.wait_for(reader.readexactly(323), 3) == PLAYBACK
    notice, language, _ = local.speak.await_args.args
    assert "locally" in notice and language == "en"
    await asyncio.sleep(0.05)
    writer.write(tone(0) * 40 + QUESTION)
    await asyncio.sleep(0.05)
    writer.write(QUESTION)
    assert await asyncio.wait_for(reader.readexactly(323), 2) == PLAYBACK
    assert local.agent.questions == ["Private"]
    phone._on_event({"Event": "Hangup", "Uniqueid": "1"})
    assert await reader.read() == b""
    writer.close()
    await writer.wait_closed()


def keys(phone, sequence, uid="1", *, offset=0, repeat=False, **changes):
    for index, digit in enumerate(sequence, offset):
        event = dict(request(uid), Event="DTMFEnd", Direction="Received", Digit=digit)
        event.update(Timestamp=str(index))
        event.update(changes)
        phone._on_event(event)
        if repeat:
            phone._on_event(event.copy())


@pytest.fixture
def shortcut(hass, tmp_path, monkeypatch):
    secret = tmp_path / "secrets.yaml"
    secret.write_text('chatassistant_sun_pin: "070123"\n')
    monkeypatch.setattr(hass.config, "config_dir", str(tmp_path))
    return secret


@pytest.mark.parametrize("state", ["above_horizon", "below_horizon", "unknown"])
async def test_keypad_status_once(
    phone, local, shortcut, hass, caplog, state, monkeypatch
):
    queries = []
    original = type(hass.states).get

    def track(states, entity_id):
        if entity_id == "sun.sun":
            queries.append(entity_id)
        return original(states, entity_id)

    monkeypatch.setattr(type(hass.states), "get", track)
    if state != "unknown":
        hass.states.async_set("sun.sun", state)
    reader, writer = await start_dialog(phone, local)
    phone._fire = MagicMock()
    try:
        keys(phone, "070123*1#", repeat=True)
        keys(phone, "070123*1#")
        assert await asyncio.wait_for(reader.readexactly(323), 2) == PLAYBACK
        writer.write(QUESTION + bytes(3))
        assert await reader.read() == b""
        assert queries == ["sun.sun"]
        assert local.speak.await_count == 2
        expected = {
            "above_horizon": "über",
            "below_horizon": "unter",
            "unknown": "unbekannt",
        }
        assert expected[state] in local.speak.await_args.args[0]
        local.recognize.assert_not_called()
        phone._fire.assert_not_called()
        assert "070123" not in caplog.text
    finally:
        writer.close()
        await writer.wait_closed()
    assert not phone._keypads


@pytest.mark.parametrize(
    "sequence",
    ["070123*1", "070123*2#", "1#", "070123*lock.open#", "07012", "070123*10#"],
)
async def test_keypad_invalid(phone, local, shortcut, sequence):
    reader, writer = await start_dialog(phone, local)
    keys(phone, sequence)
    assert not phone._keypads["1"].authorized.is_set()
    writer.write(bytes(3))
    assert await reader.read() == b""
    local.speak.assert_awaited_once()
    assert not phone._pin_limit.failures
    writer.close()
    await writer.wait_closed()


async def test_keypad_bound_to_call(phone, local, shortcut):
    reader, writer = await start_dialog(phone, local)
    for changes in (
        {"uid": "2"},
        {"Channel": "PJSIP/caassist-00000002"},
        {"Context": "from-fritz"},
        {"Direction": "Sent"},
        {"Event": "DTMFBegin"},
    ):
        keys(phone, "070123*1#", **changes)
    keypad = phone._keypads["1"]
    assert not keypad.started
    keys(phone, "070")
    keypad._deadline = 0
    keys(phone, "123*1#", offset=3)
    assert not keypad.authorized.is_set()
    phone._on_event({"Event": "Hangup", "Uniqueid": "1"})
    keys(phone, "070123*1#")
    assert await reader.read() == b""
    local.speak.assert_awaited_once()
    writer.close()
    await writer.wait_closed()


async def test_keypad_limit_across_calls(phone, local, shortcut):
    for attempt in range(4):
        local.speak.reset_mock()
        reader, writer = await start_dialog(phone, local)
        keys(phone, "070123*1#" if attempt == 3 else "000000*1#")
        assert not phone._keypads["1"].authorized.is_set()
        writer.write(bytes(3))
        assert await reader.read() == b""
        local.speak.assert_awaited_once()
        writer.close()
        await writer.wait_closed()
    limit = phone._pin_limit
    assert limit.blocked_until > 0
    assert not limit.check("070123", "070123", limit.blocked_until - 1)
    assert limit.check("070123", "070123", limit.blocked_until)


def test_pin_disabled_by_default(tmp_path):
    path = tmp_path / "secrets.yaml"
    assert assist_media._read_pin(str(path)) is None
    for value in ("123456", '"12345"', '"12345a"', "["):
        path.write_text(f"chatassistant_sun_pin: {value}")
        assert assist_media._read_pin(str(path)) is None


async def test_pin_block_includes_already_open_call(phone, local, shortcut):
    reader, writer = await start_dialog(phone, local)
    keys(phone, "070123")
    for uid in ("2", "3", "4"):
        other, stream, key = await connect(phone, uid)
        keys(phone, "070123*1#", uid)
        assert not phone._keypads[uid].started
        stream.write(key)
        assert await asyncio.wait_for(other.readexactly(323), 2) == PLAYBACK
        await asyncio.sleep(0.05)
        keys(phone, "000000*1#", uid, repeat=True)
        stream.write(bytes(3))
        assert await other.read() == b""
        stream.close()
        await stream.wait_closed()
    assert phone._pin_limit.blocked_until > 0
    keys(phone, "*1#", offset=6)
    assert not phone._keypads["1"].authorized.is_set()
    await phone.async_stop()
    assert await reader.read() == b""
    assert not phone._keypads
    writer.close()
    await writer.wait_closed()
