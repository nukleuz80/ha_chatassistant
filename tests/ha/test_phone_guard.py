"""Phone doorman: announced, off by default, never in the way of a call."""

from __future__ import annotations

import asyncio
import gc
import json
import sys
import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID

import pytest
from test_assist_media import LocalAgent, tone, voice
from test_live_call_log import _setup

from custom_components.chatassistant import phone_guard, transcripts
from custom_components.chatassistant.assist_media import _telephone_audio
from custom_components.chatassistant.phone_guard import parse_summary
from custom_components.chatassistant.telephony import PhoneManager
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

SPEECH = tone(400) * 20
SECRET_WORDS = "Pssst, geheime Worte"


class Agent(LocalAgent):
    """Answers with prepared JSON."""

    answers: list[Any]

    async def _async_handle_message(self, user_input: Any, chat_log: Any) -> Any:
        answer = self.answers.pop(0)
        result = await super()._async_handle_message(user_input, chat_log)
        text = answer if isinstance(answer, str) else json.dumps(answer)
        result.response.async_set_speech(text)
        return result


@pytest.fixture
def speech(hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch) -> Any:
    """German assistant whose parts can be made to fail."""
    pipeline = SimpleNamespace(
        id="p", name="Home", conversation_engine="conversation.local",
        stt_engine="stt.local", stt_language="de", tts_engine="tts.local",
        tts_language="de-DE", tts_voice="",
    )
    hass.config.components.add("assist_pipeline")
    monkeypatch.setitem(
        sys.modules,
        "homeassistant.components.assist_pipeline.pipeline",
        SimpleNamespace(async_get_pipelines=lambda _: [pipeline]),
    )
    monkeypatch.setitem(
        sys.modules,
        "homeassistant.components.tts.const",
        SimpleNamespace(DATA_COMPONENT="tts"),
    )
    agent = Agent()
    agent.answers = []
    monkeypatch.setattr(
        Agent._async_handle_message, "__module__",
        "homeassistant.components.ollama.conversation",
    )
    for module in (phone_guard, transcripts):
        monkeypatch.setattr(module, "get_transcript_agent", lambda *_: agent)
    speaker = MagicMock()
    speaker.async_get_tts_audio = AsyncMock(return_value=voice(1))
    hass.data["tts"] = SimpleNamespace(get_entity=lambda _: speaker)
    recognize = AsyncMock(return_value=SECRET_WORDS)
    monkeypatch.setattr(
        phone_guard, "Transcriber",
        lambda _: SimpleNamespace(
            resolve=lambda _: None, async_transcribe_stream=recognize
        ),
    )
    monkeypatch.setattr(phone_guard, "local_pipeline", lambda *_: False)

    async def telephone(_: Any, data: bytes) -> bytes:
        return _telephone_audio(data)  # no ffmpeg on the test machine

    monkeypatch.setattr(phone_guard.PhoneGuard, "_telephone", telephone)
    monkeypatch.setattr(phone_guard, "SILENT_S", 0.4)
    monkeypatch.setattr(phone_guard, "PAUSE_S", 0.2)
    return SimpleNamespace(
        agent=agent, speak=speaker.async_get_tts_audio, recognize=recognize,
        spoken=lambda: [call.args[0] for call in speaker.async_get_tts_audio.await_args_list],
    )


@pytest.fixture
async def phone(hass: HomeAssistant, socket_enabled: None, speech: Any) -> Any:
    manager = PhoneManager(hass, MagicMock())
    manager.host = "127.0.0.1"
    manager._ami = MagicMock(connected=True, stop=AsyncMock())
    manager._ami.action = AsyncMock(return_value={"Response": "Success"})
    manager.guard.configure({"enabled": True, "pipeline": "p", "delay": 25})
    yield manager
    await manager.async_stop()


def _values(phone: PhoneManager, name: str) -> list[str]:
    calls = [call.args[0] for call in phone._ami.action.await_args_list]
    return [c["Value"] for c in calls if c.get("Variable") == name]


async def _ring(phone: PhoneManager, uid: str = "1", number: str = "0301234", **data: str) -> Any:
    phone._on_event(
        {
            "Event": "UserEvent", "UserEvent": "CAIncoming", "Uniqueid": uid,
            "Channel": f"PJSIP/fritzbox-{uid}", "Number": number, "Line": "fritzbox", **data,
        }
    )
    await asyncio.sleep(0.01)
    return phone.calls[uid]


def _hand_over(phone: PhoneManager, uid: str = "1", **data: str) -> None:
    phone._on_event(
        {
            "Event": "UserEvent", "UserEvent": "CAGuard", "Uniqueid": uid,
            "Channel": f"PJSIP/fritzbox-{uid}", "Context": "ca-guard", **data,
        }
    )


async def _until(check: Any) -> None:
    async with asyncio.timeout(5):
        while not check():
            await asyncio.sleep(0.01)


class Caller:
    """The app's end of the sound."""

    async def connect(self, phone: PhoneManager, uid: str = "1") -> Caller:
        await _until(lambda: _values(phone, "CA_MEDIA"))
        self.phone, self.uid = phone, uid
        token, address = _values(phone, "CA_MEDIA")[-1].split(",")
        self.reader, self.writer = await asyncio.open_connection(
            "127.0.0.1", int(address.split(":")[1])
        )
        self.writer.write(b"\x01\x00\x10" + UUID(token).bytes)
        phone._on_event({"Event": "Newstate", "ChannelState": "6", "Uniqueid": uid})
        return self

    async def after_tone(self) -> None:
        """Wait for the tone, whose last frame is a short one."""
        size = 320
        while size == 320:
            kind, *length = await self.reader.readexactly(3)
            size = int.from_bytes(length)
            assert kind == 0x10
            await self.reader.readexactly(size)
        await asyncio.sleep(0.05)

    async def ended(self) -> None:
        """The assistant says goodbye and hangs up."""
        data = await asyncio.wait_for(self.reader.read(), 5)
        assert data.endswith(b"\x00\x00\x00")
        self.hang_up()

    def hang_up(self) -> None:
        self.writer.close()
        self.phone._on_event({"Event": "Hangup", "Uniqueid": self.uid})


def _logged(phone: PhoneManager) -> Any:
    log = phone._manager.call_log.add_phone
    assert log.call_count == 1
    call, _, status = log.call_args.args
    assert status == "missed", "nobody in the house answered"
    return call


async def _done(phone: PhoneManager) -> None:
    await asyncio.wait_for(asyncio.gather(phone.guard._task, return_exceptions=True), 5)


async def test_message_is_summed_up_and_nothing_else_kept(
    hass: HomeAssistant, phone: Any, speech: Any, caplog: pytest.LogCaptureFixture
) -> None:
    speech.agent.answers = [{"kind": "private", "sure": True, "name": "Frau\nBeispiel", "reason": "Rückruf"}]
    call = await _ring(phone)
    assert _values(phone, "CA_GUARD") == ["25"]
    _hand_over(phone)
    caller = await Caller().connect(phone)
    # Words over the announcement are dropped
    caller.writer.write(SPEECH)
    await caller.after_tone()
    speech.recognize.assert_not_awaited()
    caller.writer.write(SPEECH + tone(0) * 5)
    await caller.ended()
    await _done(phone)

    notice, bye = speech.spoken()
    for part in ("automatischer Assistent", "in Text umgewandelt", "kein Ton gespeichert", "Online-Dienst"):
        assert part in notice
    assert "Auf Wiederhören" in bye
    assert _logged(phone) is call and call.answered is None
    assert call.summary == "Frau Beispiel: Rückruf"
    phone._manager.push.phone_guard.assert_called_once_with(call)
    speech.recognize.assert_awaited_once()
    assert speech.agent.questions == [SECRET_WORDS]
    assert SECRET_WORDS not in caplog.text and not phone.calls


async def test_sales_call_ends_without_a_push(phone: Any, speech: Any) -> None:
    speech.agent.answers = [{"kind": "sales", "sure": True, "name": "", "reason": "Strom"}]
    await _ring(phone)
    _hand_over(phone)
    caller = await Caller().connect(phone)
    await caller.after_tone()
    caller.writer.write(SPEECH)
    await caller.ended()
    await _done(phone)
    assert "kein Interesse" in speech.spoken()[-1]
    assert _logged(phone).summary == "Advertising · Strom"
    assert all(
        not call.kwargs.get("missed")
        for call in phone._manager.push.phone_done.call_args_list
    )
    phone._manager.push.phone_guard.assert_not_called()


async def test_asks_once_more_and_survives_an_unusable_answer(phone: Any, speech: Any) -> None:
    speech.agent.answers = [{"kind": "sales", "sure": False, "reason": "Heizung"}, "no json"]
    await _ring(phone)
    _hand_over(phone)
    caller = await Caller().connect(phone)
    for _ in range(2):
        await caller.after_tone()
        caller.writer.write(SPEECH)
    await caller.ended()
    await _done(phone)
    assert [("noch einmal" in s, "Auf Wiederhören" in s) for s in speech.spoken()[1:]] == [
        (True, False), (False, True),
    ]
    assert _logged(phone).summary == "Heizung", "the first answer stays"


async def test_hanging_up_right_after_speaking_keeps_the_message(phone: Any, speech: Any) -> None:
    speech.agent.answers = [{"kind": "private", "name": "Kim", "reason": ""}]
    await _ring(phone)
    _hand_over(phone)
    caller = await Caller().connect(phone)
    await caller.after_tone()
    caller.writer.write(SPEECH)
    await caller.writer.drain()
    await asyncio.sleep(0.05)
    caller.hang_up()
    assert not phone.calls
    await _done(phone)
    assert _logged(phone).summary == "Kim"
    assert len(speech.spoken()) == 1


@pytest.mark.parametrize(
    ("stuck", "expected"),
    [
        ("recognize", "Left a message that could not be summed up. Please call back."),
        ("sum up", SECRET_WORDS),
        ("nothing said", "No message left"),
    ],
)
async def test_unload_during_the_message(
    phone: Any, speech: Any, monkeypatch: pytest.MonkeyPatch, stuck: str, expected: str
) -> None:
    """The house still hears about it, and a hanging provider blocks nothing."""
    monkeypatch.setattr(phone_guard, "STOP_S", 0.1)
    release, waiting = asyncio.Event(), asyncio.Event()

    async def hang(*_args: Any, **_kwargs: Any) -> Any:
        waiting.set()
        while not release.is_set():
            try:
                await release.wait()
            except asyncio.CancelledError:
                continue
        raise RuntimeError

    if stuck == "recognize":
        speech.recognize.side_effect = hang
    elif stuck == "sum up":
        monkeypatch.setattr(phone_guard, "async_analyze_transcript", hang)
    call = await _ring(phone)
    _hand_over(phone)
    caller = await Caller().connect(phone)
    await caller.after_tone()
    if stuck != "nothing said":
        caller.writer.write(SPEECH)
        await waiting.wait()
    task = phone.guard._task
    # What the real connection reports when it is closed
    phone._ami.stop = AsyncMock(side_effect=lambda: phone._on_ami_state(False))
    async with asyncio.timeout(2):
        await phone.async_stop()
    assert _logged(phone).summary == expected
    phone._manager.push.phone_guard.assert_called_once_with(call)
    release.set()
    await asyncio.gather(task, return_exceptions=True)
    phone._manager.push.phone_guard.assert_called_once()
    assert not phone.guard._said


async def test_silent_caller(phone: Any, speech: Any) -> None:
    await _ring(phone, number="")
    _hand_over(phone)
    caller = await Caller().connect(phone)
    await caller.ended()
    await _done(phone)
    assert len(speech.spoken()) == 3
    speech.recognize.assert_not_awaited()
    assert _logged(phone).summary == "No message left"


async def test_failing_recognition_still_reports_the_call(phone: Any, speech: Any) -> None:
    speech.recognize.side_effect = RuntimeError(SECRET_WORDS)
    await _ring(phone)
    _hand_over(phone)
    caller = await Caller().connect(phone)
    await caller.after_tone()
    caller.writer.write(SPEECH)
    await caller.ended()
    await _done(phone)
    assert "could not be summed up" in _logged(phone).summary
    assert "Auf Wiederhören" in speech.spoken()[-1]


async def test_known_numbers_and_the_daily_limit_only_ring(phone: Any, speech: Any) -> None:
    phone.phonebook.lookup = lambda number: "Oma" if number == "0305555" else ""
    await _ring(phone, "1", "0305555")
    await _ring(phone, "2", "0306666", Name="Contact of the FRITZ!Box")
    # A provider passes on whatever name the caller chose
    await _ring(phone, "3", "0307777", Name="Oma", Line="siptrunk")
    # A withheld number is not a contact
    await _ring(phone, "5", "anonymous", Name="Anonymous")
    assert _values(phone, "CA_GUARD") == ["0", "0", "25", "25"]
    _hand_over(phone, "1")
    await _until(lambda: _values(phone, "CA_MEDIA"))
    assert _values(phone, "CA_MEDIA") == ["-"]
    phone.guard._taken = [time.time()] * phone_guard.MAX_PER_DAY
    await _ring(phone, "4")
    assert _values(phone, "CA_GUARD")[-1] == "0"


async def test_without_a_voice_it_rings_on(phone: Any, speech: Any) -> None:
    speech.speak.side_effect = RuntimeError
    call = await _ring(phone)
    _hand_over(phone)
    await _done(phone)
    assert _values(phone, "CA_MEDIA") == ["-"]
    assert not call.guarded and phone.calls
    phone._manager.push.phone_guard.assert_not_called()


@pytest.mark.parametrize("reason", ["answered", "context", "channel", "busy", "off"])
async def test_refuses_what_it_must_not_take(phone: Any, speech: Any, reason: str) -> None:
    call = await _ring(phone)
    event = {}
    if reason == "answered":
        phone._on_event({"Event": "Newstate", "ChannelState": "6", "Uniqueid": "1"})
        assert call.answered
    elif reason == "context":
        event = {"Context": "from-ca"}
    elif reason == "channel":
        event = {"Channel": "PJSIP/ca-1"}
    elif reason == "busy":
        phone.guard._task = asyncio.create_task(asyncio.sleep(30))
    else:
        phone.guard.configure({})
    _hand_over(phone, **event)
    await _until(lambda: _values(phone, "CA_MEDIA"))
    assert _values(phone, "CA_MEDIA") == ["-"] and not call.guarded


async def test_lost_app_logs_the_call_once(phone: Any, speech: Any) -> None:
    await _ring(phone)
    _hand_over(phone)
    caller = await Caller().connect(phone)
    phone._on_ami_state(False)
    await _done(phone)
    _logged(phone)
    caller.writer.close()


async def test_off_by_default_and_only_on_this_computer(phone: Any) -> None:
    async def announced() -> list[str]:
        phone._ami.action.reset_mock()
        await phone.guard.async_announce()
        return [c.args[0]["Val"] for c in phone._ami.action.await_args_list]

    assert await announced() == ["1"]
    phone.host = "192.0.2.1"
    assert await announced() == []
    await _ring(phone, "8")
    phone.host = "127.0.0.1"
    phone.guard.configure({})
    assert await announced() == ["0"]
    await _ring(phone, "9")
    assert _values(phone, "CA_GUARD") == []


@pytest.mark.parametrize("answer", ["", "[1]", "{", '"sales"', "kind: sales"])
def test_unusable_answers(answer: str) -> None:
    with pytest.raises(ValueError):
        parse_summary(answer)


def test_only_a_clear_answer_is_advertising() -> None:
    for data in ({"kind": "sales"}, {"kind": "sales", "sure": "true"}, {"kind": "unclear", "sure": True}):
        assert not parse_summary(json.dumps(data)).sales
    result = parse_summary('Sure!\n```json\n{"kind":"sales","sure":true,"name":null,"reason":"' + "x" * 900 + '"}```')
    assert result.sales and result.name == "" and len(result.reason) == 200


async def test_settings_need_confirmation_and_a_fitting_assistant(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    entry = await _setup(hass)
    menu = await hass.config_entries.options.async_init(entry.entry_id)
    assert "phone_guard" not in menu["menu_options"], "only with the landline"
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "phone_enabled": True, "phone_host": "192.0.2.1"}
    )
    await hass.async_block_till_done()

    async def submit(**data: Any) -> Any:
        flow = await hass.config_entries.options.async_init(entry.entry_id)
        flow = await hass.config_entries.options.async_configure(
            flow["flow_id"], {"next_step_id": "phone_guard"}
        )
        assert flow["data_schema"]({})["confirmed"] is False
        values = {"enabled": True, "delay": 30, "confirmed": True, "back": False}
        return await hass.config_entries.options.async_configure(flow["flow_id"], values | data)

    assert (await submit(confirmed=False))["errors"] == {"confirmed": "phone_guard_confirm"}
    assert (await submit())["errors"] == {"base": "phone_guard_host"}
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "phone_host": "127.0.0.1"}
    )
    await hass.async_block_till_done()
    assert (await submit())["errors"] == {"pipeline": "phone_guard_pipeline"}
    monkeypatch.setattr(
        "custom_components.chatassistant.config_flow_steps.phone.get_pipeline",
        lambda *_: object(),
    )
    assert (await submit())["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["phone_guard"] == {"enabled": True, "pipeline": "", "delay": 30}
    await hass.async_block_till_done()
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_push_names_the_caller_unless_notifications_are_anonymous(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    from custom_components.chatassistant import push as push_module
    from custom_components.chatassistant.telephony import PhoneCall

    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    push = manager.push
    push.targets, push.events = ["mobile_app_a"], ["missed"]
    monkeypatch.setattr(
        push_module,
        "phone_targets",
        lambda _: [SimpleNamespace(service="mobile_app_a", user_id=None)],
    )
    sent: list[dict[str, Any]] = []
    monkeypatch.setattr(push, "_send", lambda _, **data: sent.append(data))
    call = PhoneCall("1", "in", "+49301234", "", 1.0, summary="Kim: Rückruf")
    push.phone_guard(call)
    manager.anonymize_notifications = True
    push.phone_guard(call)
    push.events = []
    push.phone_guard(call)
    named, private = sent
    assert "+49301234" in named["title"] and "Kim: Rückruf" in named["message"]
    assert "ca_dial=%2B49301234" in named["actions"][0]["uri"]
    assert "1234" not in str(private) and "Kim" not in str(private)
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_unused_failed_announcement_stays_out_of_the_log(
    phone: Any, speech: Any, caplog: pytest.LogCaptureFixture
) -> None:
    speech.speak.side_effect = RuntimeError(SECRET_WORDS)
    await _ring(phone)
    assert phone.guard._ready["1"].done()
    phone._on_event({"Event": "Hangup", "Uniqueid": "1"})
    gc.collect()
    assert not phone.guard._ready and SECRET_WORDS not in caplog.text
