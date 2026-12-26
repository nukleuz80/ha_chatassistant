"""Automated landline calls: an action rings a number and reports the answer.

A call costs money and rings a real person, so the checks come first.
Emergency, premium and feature numbers are refused, and only a registered line
is used. One call runs at a time, and the same number is not rung over and
over. The message is turned into speech before anybody is rung, so nobody picks
up to silence. Only this module sends Originate to the phone app.
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
import contextlib
from dataclasses import dataclass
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
from .phonebook import normalize

if TYPE_CHECKING:
    from .session_manager import SessionManager
    from .telephony import PhoneManager

_LOGGER = logging.getLogger(__name__)

EVENT_PHONE_CALL = f"{DOMAIN}_phone_call"
CONTEXT = "ca-call"
RING_S = 45
MESSAGE_MAX = 300
REPEAT_MAX = 5
KEY_S_MIN = 3
KEY_S_MAX = 30
KEY_S_DEFAULT = 10
PAUSE_S = 1.0
PER_NUMBER = 3
NUMBER_WINDOW_S = 600
PER_DAY = 20
DAY_S = 86400
STOP_S = 5
NUMBER_RE = re.compile(r"^\+?[0-9]{3,20}$")
KEY_RE = re.compile(r"^[0-9*#]$")
# Never dialled by an automation, also behind the 0 for an outside line
EMERGENCY = frozenset(
    {"110", "112", "911", "999", "000", "116117", "116000", "116111", "19222"}
)
# Paid services and directory enquiries, national format without the 0
PAID_PREFIXES = ("900", "137", "118", "190")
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


def blocked_number(number: str) -> bool:
    """True for numbers an automation must never call."""
    national = normalize(number)
    if not national.isdigit():
        return True
    digits = number.lstrip("+")
    stripped = national.lstrip("0")
    return (
        digits in EMERGENCY
        or national in EMERGENCY
        or stripped in EMERGENCY
        or not stripped
        or stripped.startswith(PAID_PREFIXES)
    )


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
    wait_for_key: bool
    key_timeout: int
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
    key: str | None = None
    media: asyncio.Task[None] | None = None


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

    # ------------------------------------------------------------ checks
    def prepare(self, data: Mapping[str, object]) -> CallRequest:
        """Check a request completely, without side effects."""
        number = str(data.get("number") or "").strip()
        name = str(data.get("name") or "").strip()
        if bool(number) == bool(name):
            raise _invalid("phone_call_target")
        if name:
            number, name = self._number_of(name)
        number = re.sub(r"[\s\-/().]", "", number)
        if not NUMBER_RE.fullmatch(number):
            raise _invalid("phone_call_number")
        if blocked_number(number):
            raise _invalid("phone_call_blocked")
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
        wait_for_key = bool(data.get("wait_for_key"))
        if not message and not station_id:
            raise _invalid("phone_call_silent")
        if wait_for_key and (not message or station_id):
            raise _invalid("phone_call_key_needs_message")
        if message and self._phone.host != LOOPBACK:
            raise _invalid("phone_call_message_local")
        repeat = int(str(data.get("repeat") or 1))
        key_timeout = int(str(data.get("key_timeout") or KEY_S_DEFAULT))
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
            wait_for_key=wait_for_key,
            key_timeout=key_timeout,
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
        if len({normalize(contact.number) for contact in found}) > 1:
            raise _invalid("phone_call_name_ambiguous", name=name)
        return normalize(found[0].number), found[0].name.strip()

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
        if not self._phone.connected:
            raise _failed("phone_call_offline")
        if self._call is not None:
            raise _failed("phone_call_busy")
        speech = await self._speech(request) if request.message else b""
        if self._call is not None:
            raise _failed("phone_call_busy")
        self._count(normalize(request.number), time.time())
        call = _Call(
            request,
            f"ca-call-{uuid4().hex}",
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
                    "Variable": (
                        f"CA_KEYS={int(request.wait_for_key)},"
                        f"CA_KEY_S={request.key_timeout}"
                    ),
                    "Async": "true",
                }
            )
        except (ConnectionError, TimeoutError) as err:
            self._call = None
            raise _failed("phone_call_failed") from err
        if result.get("Response") != "Success":
            self._call = None
            if "permission" in result.get("Message", "").lower():
                raise _failed("phone_call_app_too_old")
            raise _failed("phone_call_failed")
        task = self._task = self._hass.async_create_background_task(
            self._follow(call), name="chatassistant_phone_call"
        )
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
        return RING_S + 20 + speaking + PAUSE_S * request.repeat + request.key_timeout

    async def _follow(self, call: _Call) -> JsonObjectType:
        status = STATUS_FAILED
        try:
            async with asyncio.timeout(self._budget(call)):
                status = await asyncio.shield(call.result)
        except TimeoutError:
            _LOGGER.warning("Automatischer Anruf ohne Ende: wird aufgelegt")
        finally:
            if self._call is call:
                self._call = None
            if call.media is not None and not call.media.done():
                call.media.cancel()
            if status == STATUS_FAILED or not call.result.done():
                await asyncio.shield(self._hang_up(call))
        request = call.request
        payload: JsonObjectType = {
            "call_id": call.channel_id,
            "status": status,
            "key": call.key,
            "number": request.number,
            "name": request.name,
            "line": request.line,
            "line_label": request.line_label,
            "station_id": request.station_id or None,
            "duration": round(time.time() - call.answered) if call.answered else 0,
        }
        self._hass.bus.async_fire(EVENT_PHONE_CALL, payload)
        return payload

    async def _hang_up(self, call: _Call) -> None:
        if not call.channel:
            return
        with contextlib.suppress(ConnectionError, TimeoutError):
            await self._phone.async_action(
                {"Action": "Hangup", "Channel": call.channel, "Cause": "16"}
            )

    @callback
    def _settle(self, call: _Call, status: str) -> None:
        if not call.result.done():
            call.result.set_result(status)

    # ------------------------------------------------------------ events
    @callback
    def handle(self, event: Mapping[str, str]) -> bool:
        """Take the app's events of the running call; True when consumed."""
        call = self._call
        if call is None or call.result.done():
            return False
        name = event.get("Event", "")
        if name == "OriginateResponse":
            # Only this module originates, and only one call at a time
            if event.get("Response") != "Success":
                self._settle(call, REASONS.get(event.get("Reason", ""), STATUS_FAILED))
            return True
        if event.get("Uniqueid") != call.channel_id:
            return False
        if channel := event.get("Channel", ""):
            call.channel = channel
        if name == "UserEvent":
            kind = event.get("UserEvent")
            if kind == "CACall" and call.answered is None:
                call.answered = time.time()
                call.media = self._hass.async_create_background_task(
                    self._answer(call), name="chatassistant_phone_call_media"
                )
                return True
            if kind == "CACallKey":
                key = event.get("Key", "")
                call.key = key if KEY_RE.fullmatch(key) else None
                self._settle(call, "answered")
                return True
            return kind == "CACall"
        if name == "Hangup":
            self._settle(call, "answered" if call.answered else "no_answer")
            return True
        return True

    async def _answer(self, call: _Call) -> None:
        request = call.request
        try:
            if call.speech:
                await self._speak(call)
            elif request.station_id:
                await self._hand_over(call)
        except (ConnectionError, TimeoutError, OSError):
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
                # The dialplan reads the key, or ends the call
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
        """Entry unload: end the running call, never wait long."""
        task, self._task = self._task, None
        if task is not None and not task.done():
            task.cancel()
            await asyncio.wait([task], timeout=STOP_S)
