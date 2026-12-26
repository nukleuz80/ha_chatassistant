"""Automated landline calls: an action rings a number and reports the answer.

A call costs money and rings a real person, so the checks come first. Only
German landline, mobile and freephone numbers are dialled; everything else, and
anything that is not clear, is refused instead of guessed. Only a registered
line is used. One call runs at a time, and the same number is not rung over and
over. The message is turned into speech before anybody is rung, so nobody picks
up to silence. Only this module sends Originate to the phone app.

Every answer and event is matched by the call's own ID. When it is not known
whether the app took the order, the call is ended actively before the next one
may start.
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
import contextlib
from dataclasses import dataclass, field
import logging
import re
import time
from typing import TYPE_CHECKING
from uuid import uuid4

from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.util.json import JsonObjectType

from . import phone_guard
from .access import PHONE
from .assist_media import open_media
from .const import DOMAIN
from .phone_guard import BYTES_PER_S, LOOPBACK, Line
from .phonebook import compact

if TYPE_CHECKING:
    from .session_manager import SessionManager
    from .telephony import PhoneManager

_LOGGER = logging.getLogger(__name__)

EVENT_PHONE_CALL = f"{DOMAIN}_phone_call"
CONTEXT = "ca-call"
CALL_PREFIX = "ca-call-"
RING_S = 45
# Unknown outcome: how long a channel of the call may still show up
UNKNOWN_S = RING_S + 10
MESSAGE_MAX = 300
REPEAT_MAX = 5
PAUSE_S = 1.0
PER_NUMBER = 3
NUMBER_WINDOW_S = 600
PER_DAY = 20
DAY_S = 86400
STOP_S = 5
NUMBER_RE = re.compile(r"^\+?[0-9]{3,20}$")
# The German numbering plan; other countries are not dialled yet
HOME_COUNTRY = "DE"
COUNTRY_CODE = "49"
# National numbers without the 0 that may be called: mobile and freephone ...
MOBILE = ("15", "16", "17")
FREEPHONE = "800"
# ... and area codes 02 to 09, without these services among them
NOT_LANDLINE = ("31", "32", "700", "80", "900")
STATUS_FAILED = "failed"
# OriginateResponse Reason: Asterisk control frame of the failed attempt
REASONS = {"1": "no_answer", "3": "no_answer", "5": "busy", "8": "busy"}


def _invalid(key: str, **placeholders: str) -> ServiceValidationError:
    return ServiceValidationError(
        translation_domain=DOMAIN,
        translation_key=key,
        translation_placeholders=placeholders or None,
    )


def _failed(key: str) -> HomeAssistantError:
    return HomeAssistantError(translation_domain=DOMAIN, translation_key=key)


def _allowed(national: str) -> bool:
    """German mobile, freephone and landline numbers, nothing else.

    Emergency and service numbers (110, 112, 116xxx, 118xx), premium and
    shared-cost numbers (0137, 018x, 0900), personal numbers (0700) and all
    other 01 services fall outside this list.
    """
    if national.startswith(MOBILE):
        return 10 <= len(national) <= 11
    if national.startswith(FREEPHONE):
        return len(national) == 10
    return (
        national[:1] in "23456789"
        and not national.startswith(NOT_LANDLINE)
        and 6 <= len(national) <= 11
    )


def dial_number(number: str, *, foreign: bool = False) -> str:
    """The number as the line dials it, or a translated error.

    One conversion for the action and the phone book: separators go, "(0)"
    after the country code goes, and the result is unambiguous or refused.
    Keys such as * and #, a number without area code and a 0 after the
    country code are refused instead of guessed. Abroad only with foreign.
    """
    text = compact(number.strip())
    if text.startswith("(") and ")" in text:
        # An area code in brackets: (030) 123
        area, _, rest = text[1:].partition(")")
        text = area + rest
    if not NUMBER_RE.fullmatch(text):
        raise _invalid("phone_call_number")
    if text.startswith("+"):
        full = text[1:]
    elif text.startswith("00"):
        full = text[2:]
    elif text.startswith("0"):
        full = COUNTRY_CODE + text[1:]
    else:
        # Without an area code it could be a local or a service number
        raise _invalid("phone_call_number")
    if full.startswith("0") or not 7 <= len(full) <= 15:
        raise _invalid("phone_call_number")
    if full.startswith(COUNTRY_CODE):
        national = full[len(COUNTRY_CODE) :]
        if national.startswith("0"):
            raise _invalid("phone_call_number")
        if not _allowed(national):
            raise _invalid("phone_call_blocked")
        return "0" + national
    if not foreign:
        raise _invalid("phone_call_blocked")
    return "00" + full


@dataclass(frozen=True, slots=True)
class CallRequest:
    """A checked request: everything is known before anybody is rung."""

    number: str
    name: str
    line: str
    trunk: str
    line_label: str
    station_id: str
    station_name: str
    message: str
    repeat: int
    pipeline: str


@dataclass(slots=True)
class _Call:
    request: CallRequest
    channel_id: str
    started: float
    result: asyncio.Future[str]
    speech: bytes = b""
    channel: str = ""
    answered: float | None = None
    media: asyncio.Task[None] | None = None
    # The channel is gone (or never came)
    ended: bool = False
    # Set once the channel is known or gone
    seen: asyncio.Event = field(default_factory=asyncio.Event)


class PhoneCaller:
    """Places one automated call at a time through the phone app."""

    def __init__(
        self, hass: HomeAssistant, manager: SessionManager, phone: PhoneManager
    ) -> None:
        """Idle until a call is asked for."""
        self._hass = hass
        self._manager = manager
        self._phone = phone
        self._call: _Call | None = None
        self._task: asyncio.Task[JsonObjectType] | None = None
        self._history: list[tuple[float, str]] = []
        self._speaking: set[asyncio.Task[bytes]] = set()
        self._handed: _Call | None = None
        self._stopped = False

    # ------------------------------------------------------------ checks
    def prepare(self, data: Mapping[str, object]) -> CallRequest:
        """Check a request completely, without side effects."""
        number = str(data.get("number") or "").strip()
        name = str(data.get("name") or "").strip()
        if bool(number) == bool(name):
            raise _invalid("phone_call_target")
        if self._hass.config.country != HOME_COUNTRY:
            raise _invalid("phone_call_country")
        if name:
            number, name = self._number_of(name)
        else:
            number = dial_number(number)
        line = self._line(str(data.get("line") or "").strip())
        station_id = str(data.get("station_id") or "").strip()
        station_name = ""
        if station_id:
            station = self._manager.get_station(station_id)
            if station is None or station.is_remote:
                raise _invalid("unknown_station", station_id=station_id)
            if not self._manager.access.station_allows(station, PHONE):
                raise _invalid("phone_call_station", station_id=station_id)
            station_name = station.name
        # The action's schema checks types, lengths and ranges
        message = str(data.get("message") or "").strip()
        if not message and not station_id:
            raise _invalid("phone_call_silent")
        if message and self._phone.host != LOOPBACK:
            raise _invalid("phone_call_message_local")
        repeat = int(str(data.get("repeat") or 1))
        return CallRequest(
            number=number,
            name=name or self._phone.phonebook.lookup(number),
            line=str(line["id"]),
            trunk=str(line["trunk"]),
            line_label=str(line.get("label") or ""),
            station_id=station_id,
            station_name=station_name,
            message=message,
            repeat=repeat,
            pipeline=str(data.get("pipeline") or ""),
        )

    def _number_of(self, name: str) -> tuple[str, str]:
        """The one number saved for a name, and the name as saved."""
        wanted = name.casefold()
        found = [
            contact
            for contact in self._phone.phonebook.contacts
            if contact.name.strip().casefold() == wanted
        ]
        if not found:
            raise _invalid("phone_call_name_unknown", name=name)
        numbers = {dial_number(contact.number) for contact in found}
        if len(numbers) > 1:
            raise _invalid("phone_call_name_ambiguous", name=name)
        return numbers.pop(), found[0].name.strip()

    def _line(self, wanted: str) -> dict[str, object]:
        lines = [
            line for line in self._phone.lines_list() if line.get("registered") is True
        ]
        if wanted:
            key = wanted.casefold()
            lines = [
                line
                for line in lines
                if key
                in {str(line.get(f) or "").casefold() for f in ("id", "trunk", "label")}
            ]
        if not lines:
            raise _invalid("phone_call_line", line=wanted or "-")
        return lines[0]

    def _count(self, number: str, now: float) -> None:
        self._history = [item for item in self._history if now - item[0] < DAY_S]
        recent = sum(
            1
            for when, called in self._history
            if called == number and now - when < NUMBER_WINDOW_S
        )
        if recent >= PER_NUMBER or len(self._history) >= PER_DAY:
            raise _failed("phone_call_limit")
        self._history.append((now, number))

    # -------------------------------------------------------------- call
    async def async_call(
        self, request: CallRequest, *, wait: bool
    ) -> JsonObjectType | None:
        """Ring the number; with wait, return the result when the call ends."""
        self._may_dial()
        speech = await self._speak_first(request) if request.message else b""
        # The voice took a while: reloaded, disconnected or busy meanwhile?
        self._may_dial()
        self._line(request.line)
        self._count(request.number, time.time())
        call = _Call(
            request,
            f"{CALL_PREFIX}{uuid4().hex}",
            time.time(),
            asyncio.get_running_loop().create_future(),
            speech=speech,
        )
        self._call = call
        try:
            result = await self._phone.async_action(
                {
                    "Action": "Originate",
                    "Channel": f"PJSIP/{request.number}@{request.trunk}",
                    "Context": CONTEXT,
                    "Exten": "up",
                    "Priority": "1",
                    "Timeout": str(RING_S * 1000),
                    "ChannelId": call.channel_id,
                    "ActionID": call.channel_id,
                    "Async": "true",
                }
            )
        except BaseException as err:
            # The app may have taken the order: end it before the next call
            self._follow_up(call, unknown=True)
            if isinstance(err, (ConnectionError, TimeoutError)):
                raise _failed("phone_call_failed") from err
            raise
        if result.get("Response") != "Success":
            self._call = None
            if "permission" in result.get("Message", "").lower():
                raise _failed("phone_call_app_too_old")
            raise _failed("phone_call_failed")
        task = self._follow_up(call)
        if not wait:
            return None
        try:
            return await asyncio.shield(task)
        except asyncio.CancelledError:
            current = asyncio.current_task()
            if task.cancelled() and current is not None and not current.cancelling():
                # The entry unloaded, the caller is still waiting
                raise _failed("phone_call_stopped") from None
            task.cancel()
            raise

    def _may_dial(self) -> None:
        if self._stopped:
            raise _failed("phone_call_stopped")
        if not self._phone.connected:
            raise _failed("phone_call_offline")
        if self._call is not None:
            raise _failed("phone_call_busy")

    async def _speak_first(self, request: CallRequest) -> bytes:
        """The voice, in a task an unload can cancel."""
        speaking = asyncio.get_running_loop().create_task(self._speech(request))
        self._speaking.add(speaking)
        try:
            return await speaking
        except asyncio.CancelledError:
            current = asyncio.current_task()
            if self._stopped and current is not None and not current.cancelling():
                raise _failed("phone_call_stopped") from None
            raise
        finally:
            self._speaking.discard(speaking)

    def _follow_up(
        self, call: _Call, *, unknown: bool = False
    ) -> asyncio.Task[JsonObjectType]:
        task = self._task = self._hass.async_create_background_task(
            self._follow(call, unknown=unknown), name="chatassistant_phone_call"
        )
        return task

    async def _speech(self, request: CallRequest) -> bytes:
        """The message in telephone sound, or a translated error."""
        try:
            if "assist_pipeline" not in self._hass.config.components:
                raise LookupError
            from homeassistant.components.assist_pipeline.pipeline import (
                async_get_pipeline,
            )
            from homeassistant.components.tts.const import DATA_COMPONENT

            pipeline = async_get_pipeline(self._hass, request.pipeline or None)
            speaker = self._hass.data[DATA_COMPONENT].get_entity(
                pipeline.tts_engine or ""
            )
            if speaker is None:
                raise LookupError
            options = {"voice": pipeline.tts_voice} if pipeline.tts_voice else {}
            async with asyncio.timeout(20):
                _, data = await speaker.async_get_tts_audio(
                    request.message, pipeline.tts_language or "", options
                )
            if not data:
                raise ValueError
            return await phone_guard.telephone_audio(self._hass, data)
        except (
            HomeAssistantError,
            LookupError,
            ValueError,
            OSError,
            TimeoutError,
        ) as err:
            raise _failed("phone_call_voice") from err

    def _budget(self, call: _Call) -> float:
        request = call.request
        speaking = len(call.speech) / BYTES_PER_S * request.repeat
        return RING_S + 20 + speaking + PAUSE_S * request.repeat

    async def _follow(self, call: _Call, *, unknown: bool = False) -> JsonObjectType:
        status = STATUS_FAILED
        try:
            if not unknown:
                async with asyncio.timeout(self._budget(call)):
                    status = await asyncio.shield(call.result)
        except TimeoutError:
            _LOGGER.warning("Automatischer Anruf ohne Ende: wird aufgelegt")
        finally:
            try:
                if call.media is not None and not call.media.done():
                    call.media.cancel()
                self._settle(call, status)
                if status == STATUS_FAILED:
                    await asyncio.shield(self._end(call))
            finally:
                # Only now the next call may start
                if self._call is call:
                    self._call = None
        if status == "transferred":
            self._handed = call
        request = call.request
        payload: JsonObjectType = {
            "call_id": call.channel_id,
            "status": status,
            "line": request.line,
            "station_id": request.station_id or None,
            "duration": round(time.time() - call.answered) if call.answered else 0,
        }
        # Number and name stay off the event bus
        self._hass.bus.async_fire(EVENT_PHONE_CALL, payload)
        return {
            **payload,
            "number": request.number,
            "name": request.name,
            "line_label": request.line_label,
        }

    async def _end(self, call: _Call) -> None:
        """Hang up; a channel not known yet is waited for while it could ring."""
        if not call.ended and not call.channel:
            with contextlib.suppress(TimeoutError):
                async with asyncio.timeout(UNKNOWN_S):
                    await call.seen.wait()
        if not call.ended and call.channel:
            await self._hang_up(call.channel)

    async def _hang_up(self, channel: str) -> None:
        with contextlib.suppress(ConnectionError, TimeoutError):
            await self._phone.async_action(
                {"Action": "Hangup", "Channel": channel, "Cause": "16"}
            )

    @callback
    def _settle(self, call: _Call, status: str) -> None:
        if not call.result.done():
            call.result.set_result(status)

    # ------------------------------------------------------------ events
    @callback
    def handle(self, event: Mapping[str, str]) -> bool:
        """Take the app's events of the running call; True when consumed."""
        name = event.get("Event", "")
        if name == "OriginateResponse":
            action = event.get("ActionID", "")
            call = self._call
            if call is None or action != call.channel_id:
                # A late answer to an earlier call of this module
                return action.startswith(CALL_PREFIX)
            if event.get("Response") != "Success":
                call.ended = True
                call.seen.set()
                self._settle(call, REASONS.get(event.get("Reason", ""), STATUS_FAILED))
            return True
        uid = event.get("Uniqueid")
        if name == "Hangup" and self._handed and uid == self._handed.channel_id:
            self._handed = None
            return False
        call = self._call
        if call is None or uid != call.channel_id:
            return False
        if channel := event.get("Channel", ""):
            call.channel = channel
            call.seen.set()
        if name == "UserEvent":
            if event.get("UserEvent") != "CACall":
                return False
            if call.answered is None and not call.result.done():
                call.answered = time.time()
                call.media = self._hass.async_create_background_task(
                    self._answer(call), name="chatassistant_phone_call_media"
                )
            return True
        if name == "Hangup":
            call.ended = True
            call.seen.set()
            self._settle(call, "answered" if call.answered else "no_answer")
        return True

    async def _answer(self, call: _Call) -> None:
        request = call.request
        try:
            if call.speech:
                await self._speak(call)
            elif request.station_id:
                await self._hand_over(call)
        except (ConnectionError, TimeoutError, OSError, EOFError):
            _LOGGER.warning("Automatischer Anruf: Ton nicht verbunden")
            self._settle(call, STATUS_FAILED)

    async def _speak(self, call: _Call) -> None:
        request = call.request
        peer = await open_media(call.channel, self._phone.async_action)
        if peer is None:
            raise ConnectionError
        line = Line(peer)
        pump = asyncio.get_running_loop().create_task(line.pump())
        try:
            for turn in range(request.repeat):
                if turn:
                    await asyncio.sleep(PAUSE_S)
                await line.play(call.speech)
            if line.gone.is_set():
                return
            if request.station_id:
                await self._hand_over(call)
            else:
                # The dialplan ends the call
                await line.hang_up()
        finally:
            pump.cancel()
            peer.close()

    async def _hand_over(self, call: _Call) -> None:
        request = call.request
        moved = await self._phone.async_hand_over(
            channel=call.channel,
            uid=call.channel_id,
            number=request.number,
            name=request.name,
            station_id=request.station_id,
            station_name=request.station_name,
            answered=call.answered,
        )
        self._settle(call, "transferred" if moved else STATUS_FAILED)

    # ------------------------------------------------------------ unload
    async def async_stop(self) -> None:
        """Entry unload: never dial again, end the running call, never wait long."""
        self._stopped = True
        if self._call is not None:
            # Don't wait for a channel that may still show up: hang up now
            self._call.seen.set()
        for speaking in tuple(self._speaking):
            speaking.cancel()
        handed, self._handed = self._handed, None
        if handed is not None and self._phone.transfer_pending(handed.channel_id):
            # Put through, but nobody at the station has taken it yet
            await self._hang_up(handed.channel)
        task, self._task = self._task, None
        if task is not None and not task.done():
            task.cancel()
            await asyncio.wait([task], timeout=STOP_S)
