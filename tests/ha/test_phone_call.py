"""chatassistant.phone_call: checks first, then one call through a mocked app.

No test places a real call: the app's manager interface is a mock, and the
only socket is the AudioSocket the test opens itself.
"""

from __future__ import annotations

import asyncio
import sys
import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, Mock
from uuid import UUID

import pytest
from test_assist_media import voice
from test_live_call_log import _setup
import voluptuous as vol

from custom_components.chatassistant import phone_call, phone_guard
from custom_components.chatassistant.assist_media import _telephone_audio
from custom_components.chatassistant.phone_call import dial_number
from custom_components.chatassistant.phonebook import Contact, normalize
from custom_components.chatassistant.telephony import PhoneManager
from custom_components.chatassistant.texts import async_load_texts
from homeassistant.core import Context, HomeAssistant, callback
from homeassistant.exceptions import (
    HomeAssistantError,
    ServiceValidationError,
    Unauthorized,
)

DOMAIN = "chatassistant"
NUMBER = "0301234567"
LINES = {
    "line1": {
        "id": "line1",
        "trunk": "fritzbox",
        "label": "FRITZ!Box",
        "registered": True,
        "reachable": True,
        "error": None,
        "server": "",
    },
    "line2": {
        "id": "line2",
        "trunk": "siptrunk",
        "label": "sipgate",
        "registered": True,
        "reachable": True,
        "error": None,
        "server": "",
    },
}


@pytest.fixture
def speech(hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch) -> Any:
    """An assistant whose voice can be made to fail."""
    pipeline = SimpleNamespace(
        id="p", tts_engine="tts.local", tts_language="de-DE", tts_voice="anna"
    )
    hass.config.components.add("assist_pipeline")
    monkeypatch.setitem(
        sys.modules,
        "homeassistant.components.assist_pipeline.pipeline",
        SimpleNamespace(async_get_pipeline=lambda _, __: pipeline),
    )
    monkeypatch.setitem(
        sys.modules,
        "homeassistant.components.tts.const",
        SimpleNamespace(DATA_COMPONENT="tts"),
    )
    speaker = MagicMock()
    speaker.async_get_tts_audio = AsyncMock(return_value=voice(1))
    hass.data["tts"] = SimpleNamespace(get_entity=lambda _: speaker)

    async def telephone(_: Any, data: bytes) -> bytes:
        return _telephone_audio(data)  # no ffmpeg on the test machine

    monkeypatch.setattr(phone_guard, "telephone_audio", telephone)
    monkeypatch.setattr(phone_call, "PAUSE_S", 0.01)
    return speaker


def _station(name: str, *, remote: bool = False, user: str | None = None) -> Any:
    return SimpleNamespace(name=name, is_remote=remote, user_id=user)


@pytest.fixture
async def phone(hass: HomeAssistant, socket_enabled: None, speech: Any) -> Any:
    """Phone manager on a mocked app with two registered lines."""
    manager = MagicMock()
    stations = {
        "kitchen": _station("Kitchen"),
        "kid": _station("Kid", user="kid"),
        "friend": _station("Friend", remote=True),
    }
    manager.get_station = stations.get
    manager.access.station_allows = lambda station, _: station.user_id != "kid"
    hass.config.country = "DE"
    await async_load_texts(hass)
    phone = PhoneManager(hass, manager)
    phone.host = "127.0.0.1"
    phone._ami = MagicMock(connected=True, stop=AsyncMock())
    phone._ami.action = AsyncMock(return_value={"Response": "Success"})
    phone._lines = {key: dict(value) for key, value in LINES.items()}
    phone.phonebook._set(
        [
            Contact("Grandma", "+49 30 1234567", "home"),
            Contact("Grandma", "030/1234567", "mobile"),
            Contact("Uncle", "0301111111", "home"),
            Contact("Uncle", "0302222222", "mobile"),
            Contact("Aunt", "+49 (0)30 7654321", "home"),
            Contact("Aunt", "030 7654321", "work"),
            Contact("Service", "**610", "home"),
            Contact("Hotline", "01806 123456", "home"),
        ]
    )
    yield phone
    await phone.async_stop()


def _actions(phone: PhoneManager, name: str) -> list[dict[str, str]]:
    calls = [call.args[0] for call in phone._ami.action.await_args_list]
    return [c for c in calls if c.get("Action") == name]


def _events(hass: HomeAssistant) -> list[dict[str, Any]]:
    seen: list[dict[str, Any]] = []

    @callback
    def listen(event: Any) -> None:
        seen.append(dict(event.data))

    hass.bus.async_listen(phone_call.EVENT_PHONE_CALL, listen)
    return seen


async def _until(check: Any) -> None:
    async with asyncio.timeout(5):
        while not check():
            await asyncio.sleep(0.01)


async def _start(phone: PhoneManager, **data: Any) -> tuple[asyncio.Task[Any], str]:
    """Ask for a call and wait until it is dialled."""
    request = phone.caller.prepare({"number": NUMBER, **data})
    dialled = len(_actions(phone, "Originate"))
    task = asyncio.ensure_future(phone.caller.async_call(request, wait=True))
    # Wait for this call's Originate, not one of an earlier call
    await _until(lambda: len(_actions(phone, "Originate")) > dialled or task.done())
    return task, _actions(phone, "Originate")[-1]["ChannelId"]


def _answer(phone: PhoneManager, uid: str) -> None:
    phone._on_event(
        {
            "Event": "UserEvent",
            "UserEvent": "CACall",
            "Uniqueid": uid,
            "Channel": "PJSIP/fritzbox-0001",
        }
    )


async def _media(phone: PhoneManager) -> tuple[Any, Any]:
    """The app's end of the AudioSocket."""
    await _until(lambda: _actions(phone, "Setvar"))
    token, address = _actions(phone, "Setvar")[-1]["Value"].split(",")
    reader, writer = await asyncio.open_connection(
        "127.0.0.1", int(address.split(":")[1])
    )
    writer.write(b"\x01\x00\x10" + UUID(token).bytes)
    return reader, writer


# ---------------------------------------------------------------- checks
@pytest.mark.parametrize(
    ("number", "dialled"),
    [
        ("0301234567", "0301234567"),
        ("030 123 45-67", "0301234567"),
        ("(030) 1234567", "0301234567"),
        ("(0)30 1234567", "0301234567"),
        ("030/1234567", "0301234567"),
        ("+49301234567", "0301234567"),
        ("+49 (0)30 1234567", "0301234567"),
        ("+49(0)30-1234567", "0301234567"),
        ("0049 30 1234567", "0301234567"),
        ("0049 (0) 30 1234567", "0301234567"),
        ("0171 1234567", "01711234567"),
        ("+49 151 12345678", "015112345678"),
        ("0800 1234567", "08001234567"),
        ("07021 123456", "07021123456"),
        ("0906 12345", "090612345"),
        ("089 123456", "089123456"),
    ],
)
def test_german_numbers_are_dialled_unambiguously(number: str, dialled: str) -> None:
    assert dial_number(number) == dialled
    # The phone book matches the same way
    assert normalize(number) == dialled


@pytest.mark.parametrize(
    ("number", "key"),
    [
        # Not clear: refused, never guessed
        ("**610", "phone_call_number"),
        ("*31#0301234567", "phone_call_number"),
        ("0301234567#", "phone_call_number"),
        ("1234567", "phone_call_number"),
        ("110", "phone_call_number"),
        ("112", "phone_call_number"),
        ("11833", "phone_call_number"),
        ("00049112", "phone_call_number"),
        ("00049 30 1234567", "phone_call_number"),
        ("+49 0 30 1234567", "phone_call_number"),
        ("0049112", "phone_call_number"),
        ("+1 911", "phone_call_number"),
        ("030 (0) 1234567", "phone_call_number"),
        ("0000", "phone_call_number"),
        ("12", "phone_call_number"),
        # Emergency, service and paid numbers, with every prefix: too short
        # with a country code, outside the list with an area code
        ("0112", "phone_call_number"),
        ("+49112", "phone_call_number"),
        ("+49 110", "phone_call_number"),
        ("0049110", "phone_call_number"),
        ("116117", "phone_call_number"),
        ("0116117", "phone_call_blocked"),
        ("019222", "phone_call_blocked"),
        ("0900123456", "phone_call_blocked"),
        ("+49900123456", "phone_call_blocked"),
        ("0137123456", "phone_call_blocked"),
        ("011833", "phone_call_blocked"),
        ("0190123456", "phone_call_blocked"),
        ("01806123456", "phone_call_blocked"),
        ("0180 5 123456", "phone_call_blocked"),
        ("0700 12345678", "phone_call_blocked"),
        ("0310 123456", "phone_call_blocked"),
        ("032 12345678", "phone_call_blocked"),
        ("0801 1234567", "phone_call_blocked"),
        ("012 3456789", "phone_call_blocked"),
        ("0800 123", "phone_call_blocked"),
        ("0171 123", "phone_call_blocked"),
        # Abroad only with an explicit release
        ("+449012345678", "phone_call_blocked"),
        ("+44 20 12345678", "phone_call_blocked"),
        ("0043 1 2345678", "phone_call_blocked"),
    ],
)
def test_unclear_and_unwanted_numbers_are_refused(number: str, key: str) -> None:
    with pytest.raises(ServiceValidationError) as err:
        dial_number(number)
    assert err.value.translation_key == key


def test_abroad_only_when_released() -> None:
    assert dial_number("+44 20 12345678", foreign=True) == "00442012345678"
    assert dial_number("0043 1 2345678", foreign=True) == "004312345678"
    # Still never guessed
    with pytest.raises(ServiceValidationError):
        dial_number("00049112", foreign=True)


@pytest.mark.parametrize(
    ("data", "key"),
    [
        ({}, "phone_call_target"),
        ({"number": NUMBER, "name": "Grandma"}, "phone_call_target"),
        ({"name": "Nobody"}, "phone_call_name_unknown"),
        ({"name": "Uncle"}, "phone_call_name_ambiguous"),
        ({"number": "12"}, "phone_call_number"),
        ({"number": "030-ABC"}, "phone_call_number"),
        ({"number": "112"}, "phone_call_number"),
        ({"number": "0900 123456"}, "phone_call_blocked"),
        ({"number": NUMBER, "line": "line3"}, "phone_call_line"),
        ({"number": NUMBER, "station_id": "nowhere"}, "unknown_station"),
        ({"number": NUMBER, "station_id": "friend"}, "unknown_station"),
        ({"number": NUMBER, "station_id": "kid"}, "phone_call_station"),
        ({"number": NUMBER}, "phone_call_silent"),
        ({"number": "**610", "message": "Hi"}, "phone_call_number"),
        ({"name": "Service"}, "phone_call_number"),
        ({"name": "Hotline"}, "phone_call_blocked"),
    ],
)
async def test_requests_are_checked_before_dialling(
    phone: PhoneManager, data: dict[str, Any], key: str
) -> None:
    with pytest.raises(ServiceValidationError) as err:
        phone.caller.prepare(data)
    assert err.value.translation_key == key
    phone._ami.action.assert_not_awaited()


async def test_lines_names_and_defaults(phone: PhoneManager) -> None:
    request = phone.caller.prepare({"name": "grandma", "station_id": "kitchen"})
    assert (request.number, request.name) == (NUMBER, "Grandma")
    assert (request.line, request.trunk, request.line_label) == (
        "line1",
        "fritzbox",
        "FRITZ!Box",
    )
    assert request.repeat == 1
    # "+49 (0)30" in the phone book is the same number as "030"
    aunt = phone.caller.prepare({"name": "Aunt", "message": "x"})
    assert (aunt.number, aunt.name) == ("0307654321", "Aunt")
    assert request.station_name == "Kitchen"
    assert (
        phone.caller.prepare(
            {"number": NUMBER, "line": "SIPGATE", "message": "x"}
        ).trunk
        == "siptrunk"
    )
    assert (
        phone.caller.prepare({"number": NUMBER, "line": "line2", "message": "x"}).line
        == "line2"
    )
    # An unregistered line is never used, neither by name nor as default
    phone._lines["line1"]["registered"] = False
    assert phone.caller.prepare({"number": NUMBER, "message": "x"}).line == "line2"
    with pytest.raises(ServiceValidationError) as err:
        phone.caller.prepare({"number": NUMBER, "line": "line1", "message": "x"})
    assert err.value.translation_placeholders == {"line": "line1"}
    phone._lines["line2"]["registered"] = None
    with pytest.raises(ServiceValidationError) as err:
        phone.caller.prepare({"number": NUMBER, "message": "x"})
    assert err.value.translation_placeholders == {"line": "-"}


async def test_only_with_germany_as_country(
    hass: HomeAssistant, phone: PhoneManager
) -> None:
    for country in ("AT", None):
        hass.config.country = country
        with pytest.raises(ServiceValidationError) as err:
            phone.caller.prepare({"number": NUMBER, "message": "Hi"})
        assert err.value.translation_key == "phone_call_country"


async def test_a_message_needs_the_app_on_this_home(phone: PhoneManager) -> None:
    phone.host = "192.0.2.10"
    with pytest.raises(ServiceValidationError) as err:
        phone.caller.prepare({"number": NUMBER, "message": "Hello"})
    assert err.value.translation_key == "phone_call_message_local"
    # Ringing a station needs no sound from Home Assistant
    assert phone.caller.prepare({"number": NUMBER, "station_id": "kitchen"})


# ------------------------------------------------------------------ call
async def test_message_is_spoken_and_the_call_ends(
    hass: HomeAssistant, phone: PhoneManager, speech: Any
) -> None:
    events = _events(hass)
    task, uid = await _start(phone, message="The alarm went off", repeat=2)
    originate = _actions(phone, "Originate")[0]
    assert originate == {
        "Action": "Originate",
        "Channel": f"PJSIP/{NUMBER}@fritzbox",
        "Context": "ca-call",
        "Exten": "up",
        "Priority": "1",
        "Timeout": "45000",
        "ChannelId": uid,
        "ActionID": uid,
        "Async": "true",
    }
    # The voice is ready before anybody is rung
    speech.async_get_tts_audio.assert_awaited_once_with(
        "The alarm went off", "de-DE", {"voice": "anna"}
    )
    # Ringing and other channels' events don't settle the call
    phone._on_event(
        {"Event": "Newstate", "Uniqueid": uid, "Channel": "PJSIP/fritzbox-0001"}
    )
    phone._on_event(
        {"Event": "OriginateResponse", "Response": "Success", "ActionID": uid}
    )
    assert not task.done()
    _answer(phone, uid)
    _answer(phone, uid)  # repeated: still one media task
    reader, writer = await _media(phone)
    sound = await asyncio.wait_for(reader.read(), 5)
    # Two times one frame, then the hangup frame ends the call in the app
    assert sound.count(b"\x10\x01\x40") == 2
    assert sound.endswith(b"\x00\x00\x00")
    writer.close()
    phone._on_event({"Event": "Hangup", "Uniqueid": uid})
    result = await asyncio.wait_for(task, 5)
    assert result == {
        "call_id": uid,
        "status": "answered",
        "number": NUMBER,
        "name": "Grandma",
        "line": "line1",
        "line_label": "FRITZ!Box",
        "station_id": None,
        "duration": 0,
    }
    # Number and name stay off the event bus
    assert events == [
        {
            "call_id": uid,
            "status": "answered",
            "line": "line1",
            "station_id": None,
            "duration": 0,
        }
    ]
    assert not _actions(phone, "Hangup"), "the app ends an answered call itself"
    # Free for the next call
    assert phone.caller._call is None


async def test_a_broken_media_handshake_ends_the_call(phone: PhoneManager) -> None:
    task, uid = await _start(phone, message="Hi")
    _answer(phone, uid)
    await _until(lambda: _actions(phone, "Setvar"))
    _, address = _actions(phone, "Setvar")[-1]["Value"].split(",")
    _, writer = await asyncio.open_connection("127.0.0.1", int(address.split(":")[1]))
    writer.write(b"\x01\x00")  # half a header, then gone
    writer.close()
    result = await asyncio.wait_for(task, 5)
    assert result["status"] == "failed"
    assert _actions(phone, "Hangup")[-1]["Channel"] == "PJSIP/fritzbox-0001"


async def test_the_callee_hangs_up_during_the_message(phone: PhoneManager) -> None:
    task, uid = await _start(phone, message="Hi", repeat=5)
    _answer(phone, uid)
    _, writer = await _media(phone)
    writer.close()
    phone._on_event({"Event": "Hangup", "Uniqueid": uid})
    result = await asyncio.wait_for(task, 5)
    assert result["status"] == "answered"
    assert not _actions(phone, "Hangup")


async def test_nobody_answers_or_busy(hass: HomeAssistant, phone: PhoneManager) -> None:
    for reason, status in (("3", "no_answer"), ("5", "busy"), ("0", "failed")):
        task, uid = await _start(phone, message="Hi", number=f"030123456{reason}")
        phone._on_event(
            {
                "Event": "OriginateResponse",
                "Response": "Failure",
                "Reason": reason,
                "ActionID": uid,
            }
        )
        assert (await asyncio.wait_for(task, 5))["status"] == status
    task, uid = await _start(phone, message="Hi", number="0309999999")
    phone._on_event({"Event": "Hangup", "Uniqueid": uid, "Channel": "PJSIP/x-1"})
    result = await asyncio.wait_for(task, 5)
    assert (result["status"], result["duration"]) == ("no_answer", 0)


async def test_station_rings_after_the_message(
    hass: HomeAssistant, phone: PhoneManager
) -> None:
    task, uid = await _start(phone, message="Hi", station_id="kitchen")
    _answer(phone, uid)
    reader, writer = await _media(phone)
    await _until(lambda: _actions(phone, "Redirect"))
    assert _actions(phone, "Redirect")[0] == {
        "Action": "Redirect",
        "Channel": "PJSIP/fritzbox-0001",
        "Context": "from-fritz",
        "Exten": "ring",
        "Priority": "1",
    }
    pending = phone._pending_transfer
    assert pending is not None
    assert (pending.target_station_id, pending.external_uid, pending.name) == (
        "kitchen",
        uid,
        "Grandma",
    )
    assert pending.from_name in ("an automation", "einer Automation")
    kwargs = phone._manager.broadcast_phone_transfer.call_args.kwargs
    assert kwargs["target_station_id"] == "kitchen"
    result = await asyncio.wait_for(task, 5)
    assert (result["status"], result["station_id"]) == ("transferred", "kitchen")
    writer.close()
    del reader


async def test_station_without_message_and_a_failed_redirect(
    phone: PhoneManager,
) -> None:
    task, uid = await _start(phone, station_id="kitchen")
    _answer(phone, uid)
    result = await asyncio.wait_for(task, 5)
    assert result["status"] == "transferred"
    assert not _actions(phone, "Setvar"), "no sound without a message"

    # Redirect refused: the call is ended instead of left hanging
    phone._pending_transfer = None
    phone._ami.action.side_effect = lambda fields: (
        {"Response": "Error"}
        if fields["Action"] == "Redirect"
        else {"Response": "Success"}
    )
    task, uid = await _start(phone, station_id="kitchen", number="0309999999")
    _answer(phone, uid)
    result = await asyncio.wait_for(task, 5)
    assert result["status"] == "failed"
    assert phone._pending_transfer is None
    assert _actions(phone, "Hangup")[-1] == {
        "Action": "Hangup",
        "Channel": "PJSIP/fritzbox-0001",
        "Cause": "16",
    }


async def test_hand_over_refuses_while_another_transfer_runs(
    phone: PhoneManager,
) -> None:
    phone._pending_transfer = SimpleNamespace(expires=float("inf"))
    assert not await phone.async_hand_over(
        channel="PJSIP/x",
        uid="u",
        number=NUMBER,
        name="",
        station_id="kitchen",
        station_name="Kitchen",
        answered=None,
    )
    phone._pending_transfer = None
    assert not await phone.async_hand_over(
        channel="",
        uid="u",
        number=NUMBER,
        name="",
        station_id="kitchen",
        station_name="Kitchen",
        answered=None,
    )
    phone._ami.action.side_effect = TimeoutError
    assert not await phone.async_hand_over(
        channel="PJSIP/x",
        uid="u",
        number=NUMBER,
        name="",
        station_id="kitchen",
        station_name="Kitchen",
        answered=None,
    )
    assert phone._pending_transfer is None


async def test_media_that_never_connects_ends_the_call(phone: PhoneManager) -> None:
    phone._ami.action.side_effect = lambda fields: (
        {"Response": "Error"}
        if fields["Action"] == "Setvar"
        else {"Response": "Success"}
    )
    task, uid = await _start(phone, message="Hi")
    _answer(phone, uid)
    result = await asyncio.wait_for(task, 5)
    assert result["status"] == "failed"
    assert _actions(phone, "Hangup")


async def test_a_call_that_never_ends_is_hung_up(
    phone: PhoneManager, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(phone_call, "RING_S", -19.5)
    task, uid = await _start(phone, station_id="kitchen")
    phone._on_event({"Event": "Newstate", "Uniqueid": uid, "Channel": "PJSIP/f-9"})
    result = await asyncio.wait_for(task, 5)
    assert result["status"] == "failed"
    assert _actions(phone, "Hangup")[-1]["Channel"] == "PJSIP/f-9"


async def test_without_waiting_the_event_reports(
    hass: HomeAssistant, phone: PhoneManager
) -> None:
    events = _events(hass)
    request = phone.caller.prepare({"number": NUMBER, "station_id": "kitchen"})
    assert await phone.caller.async_call(request, wait=False) is None
    uid = _actions(phone, "Originate")[0]["ChannelId"]
    phone._on_event({"Event": "Hangup", "Uniqueid": uid})
    await _until(lambda: events)
    assert events[0]["status"] == "no_answer"


async def test_one_call_at_a_time_and_limits(
    phone: PhoneManager, monkeypatch: pytest.MonkeyPatch
) -> None:
    task, uid = await _start(phone, station_id="kitchen")
    request = phone.caller.prepare({"number": "0309999999", "station_id": "kitchen"})
    with pytest.raises(HomeAssistantError) as err:
        await phone.caller.async_call(request, wait=True)
    assert err.value.translation_key == "phone_call_busy"
    phone._on_event({"Event": "Hangup", "Uniqueid": uid})
    await asyncio.wait_for(task, 5)

    # The same number at most three times in ten minutes
    now = [1000.0]
    monkeypatch.setattr(phone_call.time, "time", lambda: now[0])
    phone.caller._history.clear()
    for _ in range(3):
        task, uid = await _start(phone, station_id="kitchen")
        phone._on_event({"Event": "Hangup", "Uniqueid": uid})
        await asyncio.wait_for(task, 5)
    request = phone.caller.prepare({"number": "+49301234567", "station_id": "kitchen"})
    with pytest.raises(HomeAssistantError) as err:
        await phone.caller.async_call(request, wait=True)
    assert err.value.translation_key == "phone_call_limit"
    now[0] += phone_call.NUMBER_WINDOW_S
    phone.caller._count(NUMBER, now[0])
    # At most twenty a day
    for n in range(phone_call.PER_DAY - 4):
        phone.caller._count(f"03000000{n:02d}", now[0])
    with pytest.raises(HomeAssistantError):
        phone.caller._count("0308888888", now[0])
    now[0] += phone_call.DAY_S
    phone.caller._count("0308888888", now[0])


async def test_errors_before_dialling(phone: PhoneManager, speech: Any) -> None:
    request = phone.caller.prepare({"number": NUMBER, "message": "Hi"})

    async def fails(key: str) -> None:
        with pytest.raises(HomeAssistantError) as err:
            await phone.caller.async_call(request, wait=True)
        assert err.value.translation_key == key

    phone._ami.action.return_value = {
        "Response": "Error",
        "Message": "Permission denied",
    }
    await fails("phone_call_app_too_old")
    phone._ami.action.return_value = {"Response": "Error", "Message": "No such"}
    await fails("phone_call_failed")
    phone._ami.action.side_effect = ConnectionError
    await fails("phone_call_failed")
    # The outcome is unknown until the app says the call never started
    phone._on_event(
        {
            "Event": "OriginateResponse",
            "Response": "Failure",
            "Reason": "0",
            "ActionID": _actions(phone, "Originate")[-1]["ActionID"],
        }
    )
    await _until(lambda: phone.caller._call is None)
    phone._ami.action.side_effect = None
    phone._ami.action.return_value = {"Response": "Success"}
    assert phone.caller._call is None

    speech.async_get_tts_audio.return_value = ("wav", b"")
    await fails("phone_call_voice")
    speech.async_get_tts_audio.side_effect = HomeAssistantError
    await fails("phone_call_voice")
    phone.caller._hass.data["tts"] = SimpleNamespace(get_entity=lambda _: None)
    await fails("phone_call_voice")
    phone.caller._hass.config.components.remove("assist_pipeline")
    await fails("phone_call_voice")
    assert not _actions(phone, "Originate")[3:], "nobody rung without a voice"

    phone._ami.connected = False
    await fails("phone_call_offline")


async def test_unload_ends_the_call(phone: PhoneManager) -> None:
    task, uid = await _start(phone, station_id="kitchen")
    phone._on_event({"Event": "Newstate", "Uniqueid": uid, "Channel": "PJSIP/f-2"})
    await phone.caller.async_stop()
    with pytest.raises(HomeAssistantError) as err:
        await asyncio.wait_for(task, 5)
    assert err.value.translation_key == "phone_call_stopped"
    assert _actions(phone, "Hangup")[-1]["Channel"] == "PJSIP/f-2"
    await phone.caller.async_stop()  # nothing left to stop


async def test_a_cancelled_caller_ends_the_call(phone: PhoneManager) -> None:
    task, uid = await _start(phone, station_id="kitchen")
    phone._on_event({"Event": "Newstate", "Uniqueid": uid, "Channel": "PJSIP/f-3"})
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    await _until(lambda: _actions(phone, "Hangup"))
    await _until(lambda: phone.caller._call is None)


# ------------------------------------------------- one call, one identity
async def test_a_stale_originate_response_changes_nothing(phone: PhoneManager) -> None:
    task, uid = await _start(phone, station_id="kitchen")
    # The answer to an earlier call: neither busy nor failed for this one
    assert phone.caller.handle(
        {
            "Event": "OriginateResponse",
            "Response": "Failure",
            "Reason": "5",
            "ActionID": "ca-call-earlier",
        }
    )
    # Nor one without an ID, from another client of the app
    assert not phone.caller.handle(
        {"Event": "OriginateResponse", "Response": "Failure", "Reason": "5"}
    )
    await asyncio.sleep(0.05)
    assert not task.done()
    phone._on_event({"Event": "Hangup", "Uniqueid": uid})
    assert (await asyncio.wait_for(task, 5))["status"] == "no_answer"


@pytest.mark.parametrize("error", [TimeoutError, ConnectionError])
async def test_an_unknown_outcome_is_hung_up_before_the_next_call(
    phone: PhoneManager, error: type[Exception]
) -> None:
    """The app may have taken the order although the answer never came."""

    async def originate(fields: dict[str, str]) -> dict[str, str]:
        if fields["Action"] == "Originate":
            raise error
        return {"Response": "Success"}

    phone._ami.action.side_effect = originate
    request = phone.caller.prepare({"number": NUMBER, "station_id": "kitchen"})
    with pytest.raises(HomeAssistantError) as err:
        await phone.caller.async_call(request, wait=True)
    assert err.value.translation_key == "phone_call_failed"
    uid = _actions(phone, "Originate")[0]["ChannelId"]
    # Still held: no second call while the first might ring
    with pytest.raises(HomeAssistantError) as err:
        await phone.caller.async_call(request, wait=True)
    assert err.value.translation_key == "phone_call_busy"
    # The call shows up after all: it is ended, then the line is free
    phone._on_event({"Event": "Newstate", "Uniqueid": uid, "Channel": "PJSIP/f-7"})
    await _until(lambda: phone.caller._call is None)
    assert _actions(phone, "Hangup")[-1]["Channel"] == "PJSIP/f-7"


async def test_an_unknown_outcome_that_never_shows_up_frees_the_line(
    phone: PhoneManager, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(phone_call, "UNKNOWN_S", 0.05)
    phone._ami.action.side_effect = TimeoutError
    request = phone.caller.prepare({"number": NUMBER, "station_id": "kitchen"})
    with pytest.raises(HomeAssistantError):
        await phone.caller.async_call(request, wait=True)
    assert phone.caller._call is not None
    await _until(lambda: phone.caller._call is None)
    assert len(phone._ami.action.await_args_list) == 1, "no hangup without channel"


async def test_a_refused_unknown_call_needs_no_hangup(phone: PhoneManager) -> None:
    phone._ami.action.side_effect = TimeoutError
    request = phone.caller.prepare({"number": NUMBER, "station_id": "kitchen"})
    with pytest.raises(HomeAssistantError):
        await phone.caller.async_call(request, wait=True)
    uid = phone.caller._call.channel_id
    phone._on_event(
        {
            "Event": "OriginateResponse",
            "Response": "Failure",
            "Reason": "3",
            "ActionID": uid,
        }
    )
    await _until(lambda: phone.caller._call is None)
    assert len(phone._ami.action.await_args_list) == 1


async def test_cancelled_while_dialling_still_ends_the_call(
    phone: PhoneManager,
) -> None:
    dialling = asyncio.Event()

    async def originate(fields: dict[str, str]) -> dict[str, str]:
        if fields["Action"] == "Originate":
            dialling.set()
            await asyncio.sleep(10)
        return {"Response": "Success"}

    phone._ami.action.side_effect = originate
    request = phone.caller.prepare({"number": NUMBER, "station_id": "kitchen"})
    task = asyncio.ensure_future(phone.caller.async_call(request, wait=True))
    await dialling.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert phone.caller._call is not None
    uid = phone.caller._call.channel_id
    phone._on_event({"Event": "Newstate", "Uniqueid": uid, "Channel": "PJSIP/f-8"})
    await _until(lambda: phone.caller._call is None)
    assert _actions(phone, "Hangup")[-1]["Channel"] == "PJSIP/f-8"


async def test_an_action_keeps_the_id_it_brings(hass: HomeAssistant) -> None:
    from custom_components.chatassistant import telephony

    ami = telephony.AmiClient("ami.example.invalid", 5038, "x", Mock(), Mock())
    sent: list[bytes] = []
    ami._writer = Mock(drain=AsyncMock(), write=sent.append)
    ami.connected = True
    ids: list[str] = []

    async def reply() -> None:
        await _until(lambda: ami._pending)
        (action_id,) = ami._pending
        ids.append(action_id)
        ami._pending[action_id].set_result({"Response": "Success"})

    for fields in (
        {"Action": "Originate", "ActionID": "ca-call-x"},
        {"Action": "Ping"},
    ):
        replying = asyncio.ensure_future(reply())
        assert await ami.action(fields, timeout=2) == {"Response": "Success"}
        await replying
    assert ids[0] == "ca-call-x"
    assert ids[1].startswith("ca") and not ids[1].startswith("ca-call-")
    assert b"ActionID: ca-call-x" in sent[0]


async def test_transfer_pending_only_for_this_call(phone: PhoneManager) -> None:
    assert not phone.transfer_pending("ca-call-a")
    phone._pending_transfer = SimpleNamespace(
        external_uid="ca-call-a", expires=time.time() + 30
    )
    assert phone.transfer_pending("ca-call-a")
    assert not phone.transfer_pending("ca-call-b")
    phone._pending_transfer.expires = time.time() - 1
    assert not phone.transfer_pending("ca-call-a")
    phone._pending_transfer = None


# ------------------------------------------------------------ unload
async def test_unload_while_the_voice_is_made_never_dials(
    phone: PhoneManager, speech: Any
) -> None:
    started = asyncio.Event()

    async def slow(*_: Any) -> Any:
        started.set()
        await asyncio.sleep(10)

    speech.async_get_tts_audio.side_effect = slow
    request = phone.caller.prepare({"number": NUMBER, "message": "Hi"})
    task = asyncio.ensure_future(phone.caller.async_call(request, wait=True))
    await started.wait()
    await phone.caller.async_stop()
    with pytest.raises(HomeAssistantError) as err:
        await asyncio.wait_for(task, 5)
    assert err.value.translation_key == "phone_call_stopped"
    assert not _actions(phone, "Originate")
    # And never again after the unload
    with pytest.raises(HomeAssistantError) as err:
        await phone.caller.async_call(request, wait=True)
    assert err.value.translation_key == "phone_call_stopped"
    assert not _actions(phone, "Originate")


async def test_a_cancelled_voice_is_passed_on(
    phone: PhoneManager, speech: Any
) -> None:
    started = asyncio.Event()

    async def slow(*_: Any) -> Any:
        started.set()
        await asyncio.sleep(10)

    speech.async_get_tts_audio.side_effect = slow
    request = phone.caller.prepare({"number": NUMBER, "message": "Hi"})
    task = asyncio.ensure_future(phone.caller.async_call(request, wait=True))
    await started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert not phone.caller._speaking


async def test_unload_ends_a_call_put_through_but_not_taken(
    phone: PhoneManager,
) -> None:
    phone.async_hand_over = AsyncMock(return_value=True)
    task, uid = await _start(phone, station_id="kitchen")
    _answer(phone, uid)
    assert (await asyncio.wait_for(task, 5))["status"] == "transferred"
    pending = [True]
    phone.transfer_pending = lambda _: pending[0]
    await phone.caller.async_stop()
    assert _actions(phone, "Hangup")[-1]["Channel"] == "PJSIP/fritzbox-0001"


async def test_unload_leaves_a_taken_call_alone(phone: PhoneManager) -> None:
    phone.async_hand_over = AsyncMock(return_value=True)
    task, uid = await _start(phone, station_id="kitchen")
    _answer(phone, uid)
    await asyncio.wait_for(task, 5)
    phone.transfer_pending = lambda _: False
    await phone.caller.async_stop()
    assert not _actions(phone, "Hangup")


async def test_the_end_of_a_call_put_through_is_noted(phone: PhoneManager) -> None:
    phone.async_hand_over = AsyncMock(return_value=True)
    task, uid = await _start(phone, station_id="kitchen")
    _answer(phone, uid)
    await asyncio.wait_for(task, 5)
    assert phone.caller._handed is not None
    # Passed on: the transfer logic needs the same event
    assert not phone.caller.handle({"Event": "Hangup", "Uniqueid": uid})
    assert phone.caller._handed is None


async def test_other_events_pass_through(phone: PhoneManager) -> None:
    assert not phone.caller.handle({"Event": "OriginateResponse"})
    # A late answer to an earlier automated call is taken, but changes nothing
    assert phone.caller.handle({"Event": "OriginateResponse", "ActionID": "ca-call-0"})
    task, uid = await _start(phone, station_id="kitchen")
    assert not phone.caller.handle({"Event": "Hangup", "Uniqueid": "other"})
    assert (
        phone.caller.handle(
            {"Event": "UserEvent", "UserEvent": "Other", "Uniqueid": uid}
        )
        is False
    )
    phone._on_event({"Event": "Hangup", "Uniqueid": uid})
    await asyncio.wait_for(task, 5)


# --------------------------------------------------------------- service
async def test_action_for_admins_only(
    hass: HomeAssistant,
    socket_enabled: None,
    speech: Any,
    hass_admin_user: Any,
    hass_read_only_user: Any,
) -> None:
    hass.config.country = "DE"
    entry = await _setup(hass)
    phone = entry.runtime_data.session_manager.phone
    phone.host = "127.0.0.1"
    phone._ami = MagicMock(connected=True, stop=AsyncMock())
    phone._ami.action = AsyncMock(return_value={"Response": "Success"})
    phone._lines = {key: dict(value) for key, value in LINES.items()}

    async def call(context: Context, **data: Any) -> Any:
        return await hass.services.async_call(
            DOMAIN,
            "phone_call",
            {"number": NUMBER, "message": "Hi", **data},
            blocking=True,
            context=context,
            return_response=True,
        )

    with pytest.raises(Unauthorized):
        await call(Context(user_id=hass_read_only_user.id))
    with pytest.raises(ServiceValidationError) as err:
        await call(Context(user_id=hass_admin_user.id), number="0900123456")
    assert err.value.translation_key == "phone_call_blocked"
    # Schema: message length and repeats
    with pytest.raises(vol.Invalid):
        await call(Context(user_id=hass_admin_user.id), repeat=9)

    async def ring() -> None:
        await _until(lambda: _actions(phone, "Originate"))
        uid = _actions(phone, "Originate")[-1]["ChannelId"]
        phone._on_event({"Event": "Hangup", "Uniqueid": uid})

    ringing = asyncio.ensure_future(ring())
    result = await call(Context(user_id=hass_admin_user.id))
    await ringing
    assert result["status"] == "no_answer"

    # Without a response the action returns as soon as the call is dialled
    await hass.services.async_call(
        DOMAIN,
        "phone_call",
        {"number": NUMBER, "message": "Hi"},
        blocking=True,
        context=Context(user_id=hass_admin_user.id),
    )
    assert phone.caller._call is not None
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert phone.caller._call is None
