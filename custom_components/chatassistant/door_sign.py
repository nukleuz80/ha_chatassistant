"""QR door sign: a visitor without an account rings from a public page.

This is the only place where complete strangers reach ChatAssistant, so it is
kept apart on purpose. A visit is neither a station nor a doorbell profile: it
has no unlock script, no chat and no way to call a Home Assistant service.
What the page may do is the fixed list in ``door_view.py``.

The visitor must not learn whether anybody is home. Until a station accepts,
every ring looks the same and takes the same time: nobody there, quiet mode,
do not disturb, declined and a second visitor during another call.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass, field, fields
from functools import partial
import ipaddress
import logging
from pathlib import Path
import re
import secrets
import time
from typing import TYPE_CHECKING, Any
import uuid

from homeassistant.components import persistent_notification
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_call_later

from .access import CAMERAS
from .const import DOMAIN, STATUS_CONNECTED, STATUS_IDLE
from .flush_store import FlushableStore
from .texts import home_text

if TYPE_CHECKING:
    from .session_manager import SessionManager

_LOGGER = logging.getLogger(__name__)

STORE_VERSION = 1
MAX_SIGNS = 5
MAX_NAME = 60

RING_S = 60
TALK_S = 600
# The page asks every two seconds; a closed page stops the ringing.
GONE_S = 15
# Phones slow a page down during a call
GONE_TALKING_S = 90
# A station that accepted must send its half within this time
PREPARE_S = 20
# A station that lost its connection may come back within this time
STATION_GONE_S = 30
# Time to leave a message after nobody answered
MESSAGE_S = 600

IP_RINGS, IP_WINDOW_S = 3, 600
SIGN_RINGS, SIGN_WINDOW_S = 10, 3600
SIGN_MESSAGES = 5
MAX_MESSAGES = 50
MAX_TEXT = 500
MAX_VOICE_BYTES = 1_000_000
MAX_VISITS = 40
MAX_SDP = 30_000
# "No address" in connection data, nothing listens there
NO_ADDRESS = "0.0.0.0"  # nosec B104

EVENT_DOOR_SIGN = f"{DOMAIN}_door_sign_event"

RINGING, ACCEPTED, OFFERED, TALKING = "ringing", "accepted", "offered", "talking"
UNAVAILABLE, ENDED = "unavailable", "ended"
LIVE = (RINGING, ACCEPTED, OFFERED, TALKING)
MEDIA = ("video", "audio", "none")

CODE_RE = re.compile(r"^[A-Za-z0-9_-]{22}$")
_VOICE_EXT = {"audio/webm": "weba", "audio/ogg": "ogg", "audio/mp4": "m4a"}
VOICE_MIME = {ext: mime for mime, ext in _VOICE_EXT.items()}


class LimitReached(Exception):
    """Too many rings or messages."""


def _global_ip(address: str | None) -> str | None:
    """Only a public address tells visitors apart, a proxy's own one does not."""
    try:
        ip = ipaddress.ip_address(address or "")
    except ValueError:
        return None
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        elif ip.is_global:
            # One household or phone gets a whole /64
            return str(ipaddress.ip_network((ip, 64), strict=False))
    return str(ip) if ip.is_global else None


def clean_text(value: Any) -> str:
    """Plain text without markup or control characters (phones render HTML)."""
    text = "".join(c if c.isprintable() else " " for c in str(value or ""))
    return " ".join(text.replace("<", "‹").replace(">", "›").split())[:MAX_TEXT]


def voice_extension(data: bytes, mime: str) -> str | None:
    """File extension when the content really is one of the allowed formats."""
    plain = mime.partition(";")[0].strip().lower()
    matches = {
        "audio/webm": data[:4] == b"\x1aE\xdf\xa3",
        "audio/ogg": data[:4] == b"OggS",
        "audio/mp4": data[4:8] == b"ftyp",
    }
    return _VOICE_EXT[plain] if matches.get(plain) else None


def private_sdp(sdp: str, relay_only: bool) -> str | None:
    """Remove the station's home network addresses before a stranger sees them.

    With a TURN server only its relay addresses remain. The public address can
    not be hidden without one. None means that no usable address is left.
    """
    out: list[str] = []
    found = False
    for line in sdp.replace("\r\n", "\n").split("\n"):
        if line.startswith("a=candidate:"):
            parts = line.split()
            if len(parts) < 8:
                continue
            kind = parts[7]
            if relay_only:
                if kind != "relay":
                    continue
            elif kind == "host" and not parts[4].endswith(".local") and _global_ip(parts[4]) is None:
                continue
            found = True
            for index in range(8, len(parts) - 1):
                if parts[index] == "raddr":
                    parts[index + 1] = NO_ADDRESS
                elif parts[index] == "rport":
                    parts[index + 1] = "0"
            line = " ".join(parts)
        elif line.startswith("c=IN "):
            line = f"c=IN IP4 {NO_ADDRESS}"
        elif line.startswith("a=rtcp:"):
            line = f"a=rtcp:9 IN IP4 {NO_ADDRESS}"
        elif line.startswith("o="):
            parts = line.split()
            if len(parts) == 6:
                line = " ".join([*parts[:3], "IN", "IP4", NO_ADDRESS])
        elif line.startswith("m="):
            parts = line.split()
            if len(parts) > 2 and parts[1] != "0":
                parts[1] = "9"
                line = " ".join(parts)
        out.append(line)
    return "\r\n".join(out) if found or not relay_only else None


@dataclass(slots=True)
class DoorSign:
    """One printed sign."""

    id: str
    name: str
    code: str = field(repr=False)
    paused: bool = False
    stations: list[str] = field(default_factory=list)
    created: float = 0


@dataclass(slots=True)
class Visit:
    """One ring of one visitor, only in memory."""

    id: str
    token: str = field(repr=False)
    sign: DoorSign
    media: str
    started: float
    # Another visitor was first: the house does not notice this one.
    silent: bool
    state: str = RINGING
    seen: float = 0
    station: str | None = None
    rung: list[str] = field(default_factory=list)
    declined: set[str] = field(default_factory=set)
    answered: float | None = None
    offer: str | None = field(default=None, repr=False)
    stun: list[str] = field(default_factory=list)
    messaged: bool = False
    # Since when the station that accepted is offline
    station_lost: float | None = None
    timer: CALLBACK_TYPE | None = None


@dataclass(slots=True)
class DoorMessage:
    """What a visitor left when nobody answered."""

    id: str
    sign_id: str
    sign_name: str
    created: float
    text: str = ""
    voice: str = ""


_FIELD_TYPES: dict[str, Callable[[Any], bool]] = {
    "str": lambda value: isinstance(value, str),
    "bool": lambda value: isinstance(value, bool),
    "float": lambda value: type(value) in (int, float),
    "list[str]": lambda value: isinstance(value, list)
    and all(isinstance(item, str) for item in value),
}


def _stored[T: (DoorSign, DoorMessage)](kind: type[T], items: Any) -> list[T]:
    """Read stored entries. A damaged one must not stop the integration.

    Fields of a later version are ignored, entries that do not fit are skipped.
    """
    known = {item.name: item for item in fields(kind)}
    out: list[T] = []
    for item in items if isinstance(items, list) else []:
        try:
            entry = kind(**{key: value for key, value in item.items() if key in known})
            valid = all(
                _FIELD_TYPES[str(known[name].type)](getattr(entry, name)) for name in known
            )
        except (AttributeError, TypeError):
            valid = False
        if valid:
            out.append(entry)
        else:
            _LOGGER.warning("Skipping a damaged entry of the QR doorbell")
    return out


class DoorSigns:
    """Signs, running visits and messages."""

    def __init__(self, hass: HomeAssistant, manager: SessionManager) -> None:
        self._hass = hass
        self._manager = manager
        self._store = FlushableStore(hass, STORE_VERSION, f"{DOMAIN}.door_signs", private=True)
        self.signs: dict[str, DoorSign] = {}
        self.messages: list[DoorMessage] = []
        self.visits: dict[str, Visit] = {}
        self._ip_rings: dict[str, deque[float]] = {}
        self._sign_rings: dict[str, deque[float]] = {}
        self._sign_messages: dict[str, deque[float]] = {}
        self._warned: dict[str, float] = {}
        self.active = False

    # ---------------------------------------------------------------- setup
    async def async_start(self) -> None:
        """Load signs and messages; without a sign nothing answers."""
        data = await self._store.async_load() or {}
        self.signs = {sign.id: sign for sign in _stored(DoorSign, data.get("signs"))}
        self.messages = _stored(DoorMessage, data.get("messages"))
        self.active = True
        await self.async_prune()

    async def async_stop(self) -> None:
        """End every visit when the entry unloads."""
        self.active = False
        for visit in list(self.visits.values()):
            self._end(visit)
        self._drop_visits(lambda _visit: True)
        await self._store.async_flush()

    def _data(self) -> dict[str, Any]:
        return {
            "signs": [asdict(sign) for sign in self.signs.values()],
            "messages": [asdict(message) for message in self.messages],
        }

    # ---------------------------------------------------------------- signs
    async def async_save_sign(
        self, sign_id: str | None, name: str, stations: Iterable[str], paused: bool
    ) -> DoorSign:
        """Create or change a sign; the code of an existing one stays."""
        name = clean_text(name)[:MAX_NAME]
        if not name:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="door_sign_name"
            )
        if sign_id is None:
            if len(self.signs) >= MAX_SIGNS:
                raise HomeAssistantError(
                    translation_domain=DOMAIN, translation_key="door_sign_too_many"
                )
            sign = DoorSign(uuid.uuid4().hex[:12], name, secrets.token_urlsafe(16), created=time.time())
            self.signs[sign.id] = sign
        else:
            sign = self.signs[sign_id]
        sign.name, sign.stations, sign.paused = name, list(stations), paused
        if paused:
            self._close_sign(sign)
        await self._store.async_save(self._data())
        return sign

    async def async_rotate(self, sign_id: str) -> DoorSign:
        """New code: printed signs and running visits end at once."""
        sign = self.signs[sign_id]
        sign.code = secrets.token_urlsafe(16)
        self._close_sign(sign)
        self._sign_rings.pop(sign_id, None)
        self._warned.pop(sign_id, None)
        persistent_notification.async_dismiss(self._hass, f"{DOMAIN}_door_sign_{sign_id}")
        await self._store.async_save(self._data())
        return sign

    async def async_delete_sign(self, sign_id: str) -> None:
        """Remove a sign; its messages stay until they are deleted."""
        self._close_sign(self.signs.pop(sign_id))
        await self._store.async_save(self._data())

    @callback
    def _close_sign(self, sign: DoorSign) -> None:
        for visit in list(self.visits.values()):
            if visit.sign is sign:
                self._end(visit)
        self._drop_visits(lambda visit: visit.sign is sign)

    def by_code(self, code: str) -> DoorSign | None:
        """The active sign of a code, compared in constant time."""
        found = None
        if self.active and CODE_RE.fullmatch(code):
            for sign in self.signs.values():
                if secrets.compare_digest(sign.code, code) and not sign.paused:
                    found = sign
        return found

    # --------------------------------------------------------------- limits
    @staticmethod
    def _recent(log: dict[str, deque[float]], key: str, window: float) -> deque[float]:
        now = time.time()
        for old in [k for k, times in log.items() if not times or times[-1] < now - window]:
            del log[old]
        times = log.setdefault(key, deque())
        while times and times[0] < now - window:
            times.popleft()
        return times

    def _allow_ring(self, sign: DoorSign, address: str | None) -> bool:
        ip = _global_ip(address)
        if ip is not None:
            mine = self._recent(self._ip_rings, ip, IP_WINDOW_S)
            if len(mine) >= IP_RINGS:
                return False
        rings = self._recent(self._sign_rings, sign.id, SIGN_WINDOW_S)
        if len(rings) >= SIGN_RINGS:
            self._warn_limit(sign)
            return False
        if ip is not None:
            mine.append(time.time())
        rings.append(time.time())
        return True

    @callback
    def _warn_limit(self, sign: DoorSign) -> None:
        """Real visitors are locked out now: tell the house once per window."""
        if self._warned.get(sign.id, 0) > time.time() - SIGN_WINDOW_S:
            return
        self._warned[sign.id] = time.time()
        persistent_notification.async_create(
            self._hass,
            home_text(self._hass, "door_sign_limit", name=sign.name, count=SIGN_RINGS),
            home_text(self._hass, "door_sign_limit_title"),
            f"{DOMAIN}_door_sign_{sign.id}",
        )

    # -------------------------------------------------------------- visitor
    @callback
    def ring(self, sign: DoorSign, media: str, address: str | None) -> Visit:
        """A visitor presses the button."""
        now = time.time()
        self._drop_visits(
            lambda visit: visit.state not in LIVE and visit.started < now - RING_S - MESSAGE_S
        )
        if len(self.visits) >= MAX_VISITS or not self._allow_ring(sign, address):
            raise LimitReached
        silent = any(v.sign is sign and not v.silent and v.state in LIVE for v in self.visits.values())
        visit = Visit(uuid.uuid4().hex, secrets.token_urlsafe(24), sign, media, now, silent, seen=now)
        self.visits[visit.id] = visit
        visit.timer = async_call_later(self._hass, GONE_S, partial(self._watch, visit))
        if not silent:
            # The answer must not take longer when somebody is there.
            self._hass.loop.call_soon(self._announce, visit)
        return visit

    def by_token(self, sign: DoorSign, token: str) -> Visit | None:
        """The visit of this visitor, compared in constant time."""
        found = None
        for visit in self.visits.values():
            if token.isascii() and secrets.compare_digest(visit.token, token) and visit.sign is sign:
                found = visit
        return found

    @callback
    def poll(self, visit: Visit) -> dict[str, Any]:
        """All a visitor ever learns about the state."""
        visit.seen = time.time()
        self._advance(visit)
        if visit.state == OFFERED:
            return {"state": OFFERED, "sdp": visit.offer, "stun": visit.stun}
        # "accepted" only means that the station is still preparing
        return {"state": RINGING if visit.state == ACCEPTED else visit.state}

    @callback
    def answer(self, visit: Visit, sdp: str) -> bool:
        """The visitor's half of the connection goes to the one station."""
        if visit.state != OFFERED or visit.station is None:
            return False
        visit.state = TALKING
        self._send(visit, [visit.station], "answer", sdp=sdp)
        return True

    @callback
    def leave(self, visit: Visit) -> None:
        """The visitor hangs up or closes the page."""
        self._end(visit)

    # ------------------------------------------------------------- stations
    @callback
    def _announce(self, visit: Visit) -> None:
        if visit.state != RINGING:
            return
        visit.rung = [
            station_id
            for station_id in self._manager._stations
            if self._rings_at(visit.sign, station_id)
        ]
        self._ringing(visit, visit.rung)
        self._fire(visit, "ring")
        self._manager.push.door_sign_ringing(visit.id, visit.sign.name, set(visit.rung))
        self._manager.tablets.door_sign(visit.sign.stations, RING_S)

    def _rings_at(self, sign: DoorSign, station_id: str) -> bool:
        station = self._manager.get_station(station_id)
        return (
            station is not None
            and self._manager._station_accepts_incoming(station, CAMERAS)
            and (not sign.stations or station_id in sign.stations)
        )

    @callback
    def replay(self, station_id: str) -> None:
        """A card opened after the ring, or lost the connection meanwhile."""
        for visit in self.visits.values():
            self._advance(visit)
        # First what still rings here: the card may have missed an end
        self._manager.send_to_station(
            station_id,
            {
                "event_type": "door_sign",
                "action": "sync",
                "visits": [
                    visit.id
                    for visit in self.visits.values()
                    if visit.state == RINGING
                    and station_id in visit.rung
                    and station_id not in visit.declined
                ],
            },
        )
        for visit in self.visits.values():
            if visit.state == RINGING and not visit.silent and (
                station_id in visit.rung or self._rings_at(visit.sign, station_id)
            ) and station_id not in visit.declined:
                if station_id not in visit.rung:
                    visit.rung.append(station_id)
                self._ringing(visit, [station_id])

    def _ringing(self, visit: Visit, stations: Iterable[str]) -> None:
        left = max(0.0, visit.started + RING_S - time.time())
        self._send(visit, stations, "ringing", media=visit.media, seconds=round(left, 1))

    def _send(self, visit: Visit, stations: Iterable[str], action: str, **data: Any) -> None:
        for station_id in stations:
            self._manager.send_to_station(
                station_id,
                {
                    "event_type": "door_sign",
                    "action": action,
                    "visit_id": visit.id,
                    "name": visit.sign.name,
                    **data,
                },
            )

    def _fire(self, visit: Visit, action: str) -> None:
        self._hass.bus.async_fire(
            EVENT_DOOR_SIGN,
            {"action": action, "sign_id": visit.sign.id, "sign_name": visit.sign.name},
        )

    def _ice_urls(self) -> list[str]:
        out: list[str] = []
        for server in self._manager.get_ice_servers():
            urls = server.get("urls", "")
            out += [urls] if isinstance(urls, str) else [str(url) for url in urls]
        return out

    @property
    def relay_only(self) -> bool:
        """With a TURN server the station never shows its own address."""
        return any(url.startswith(("turn:", "turns:")) for url in self._ice_urls())

    @callback
    def accept(self, station_id: str, visit_id: str) -> dict[str, Any] | None:
        """First station wins. It then prepares the connection."""
        visit = self.visits.get(visit_id)
        if visit is None:
            return None
        self._advance(visit)
        if visit.state != RINGING or station_id not in visit.rung:
            return None
        visit.state, visit.station, visit.answered = ACCEPTED, station_id, time.time()
        self._occupy(station_id, True)
        self._send(visit, (s for s in visit.rung if s != station_id), "claimed")
        self._manager.push.door_sign_done(visit.id)
        self._fire(visit, "answered")
        return {
            "media": visit.media,
            "relay_only": self.relay_only,
            "ice_servers": self._manager.get_ice_servers(),
        }

    def _occupy(self, station_id: str, busy: bool) -> None:
        """Other callers find the station busy while it talks to the visitor."""
        station = self._manager.get_station(station_id)
        if station is None:
            return
        if busy:
            station.status = STATUS_CONNECTED
        elif (
            station.status == STATUS_CONNECTED
            and station.current_peer_id is None
            and station.conference_id is None
        ):
            station.status = STATUS_IDLE
        self._manager.broadcast_station_list()

    @callback
    def offer(self, station_id: str, visit_id: str, sdp: str) -> str | None:
        """Pass the station's half on, without its home addresses."""
        visit = self.visits.get(visit_id)
        if visit is None or visit.state != ACCEPTED or visit.station != station_id:
            return "gone"
        relay_only = self.relay_only
        clean = private_sdp(sdp, relay_only)
        if clean is None:
            # Never fall back to the own addresses when a relay is set up.
            self._end(visit)
            return "relay_unreachable"
        visit.offer, visit.state = clean, OFFERED
        visit.stun = self._stun()
        return None

    def _stun(self) -> list[str]:
        """Servers for the visitor, never TURN access.

        The visitor needs its own public address in the answer: a relay only
        lets addresses through that the station has named to it. The own TURN
        server answers this question too and comes first.
        """
        urls = self._ice_urls()
        own = [
            "stun:" + url[5:].partition("?")[0] for url in urls if url.startswith("turn:")
        ]
        return list(dict.fromkeys(own + [url for url in urls if url.startswith("stun:")]))[:2]

    @callback
    def decline(self, station_id: str, visit_id: str) -> None:
        """Hang up, or stop the ringing. The visitor only notices a hang-up."""
        visit = self.visits.get(visit_id)
        if visit is None:
            return
        if visit.station == station_id:
            self._end(visit)
        elif visit.state == RINGING and station_id in visit.rung:
            visit.declined.add(station_id)
            self._send(visit, [station_id], "stopped")
            if visit.declined >= set(visit.rung):
                self._manager.push.door_sign_done(visit.id)

    @callback
    def release(self, station_id: str) -> None:
        """Hang up and stop ringing at a station that may no longer answer."""
        for visit in list(self.visits.values()):
            self.decline(station_id, visit.id)

    def _held_by(self, station_id: str) -> list[Visit]:
        return [
            visit
            for visit in self.visits.values()
            if visit.station == station_id and visit.state in LIVE
        ]

    @callback
    def station_lost(self, station_id: str) -> None:
        """Hold the call for a moment, the connection may only be interrupted."""
        for visit in self._held_by(station_id):
            visit.station_lost = visit.station_lost or time.time()

    @callback
    def station_back(self, station_id: str, resume: bool) -> None:
        """Go on after an interruption. A page that was reloaded lost the call."""
        for visit in self._held_by(station_id):
            if resume:
                visit.station_lost = None
                self._occupy(station_id, True)
            else:
                self._end(visit)

    # --------------------------------------------------------------- states
    @callback
    def _advance(self, visit: Visit) -> None:
        now = time.time()
        gone = GONE_TALKING_S if visit.state == TALKING else GONE_S
        if visit.state in LIVE and (
            visit.seen < now - gone
            or (visit.station_lost and visit.station_lost < now - STATION_GONE_S)
        ):
            self._end(visit)
        elif visit.state == RINGING and visit.started <= now - RING_S or (
            visit.state == ACCEPTED
            and visit.answered
            and now >= max(visit.started + RING_S, visit.answered + PREPARE_S)
        ):
            visit.state = UNAVAILABLE
            self._finish(visit)
        elif visit.answered and visit.state in LIVE and visit.answered <= now - TALK_S:
            self._end(visit)

    @callback
    def _watch(self, visit: Visit, _now: Any) -> None:
        """Clock of a visit whose page no longer asks."""
        visit.timer = None
        self._advance(visit)
        if visit.state in LIVE:
            visit.timer = async_call_later(self._hass, 5, partial(self._watch, visit))

    @callback
    def _end(self, visit: Visit) -> None:
        if visit.state not in LIVE:
            return
        visit.state = ENDED
        self._finish(visit)

    @callback
    def _finish(self, visit: Visit) -> None:
        """Tell the house and write the call log, once per visit."""
        if visit.timer:
            visit.timer()
            visit.timer = None
        visit.offer = None
        if visit.silent:
            return
        if visit.station:
            self._occupy(visit.station, False)
        self._send(visit, [visit.station] if visit.station else visit.rung, "ended")
        self._manager.push.door_sign_done(visit.id)
        if visit.answered is None:
            self._fire(visit, "missed")
        self._manager.call_log.add_door_sign(
            visit.sign.name, visit.started, visit.answered, visit.station,
            bool(visit.rung) and visit.declined >= set(visit.rung), "video" if visit.media == "video" else "audio",
        )

    @callback
    def _drop_visits(self, gone: Callable[[Visit], bool]) -> None:
        for visit in [v for v in self.visits.values() if gone(v)]:
            if visit.timer:
                visit.timer()
                visit.timer = None
            del self.visits[visit.id]

    # ------------------------------------------------------------- messages
    @property
    def _folder(self) -> Path:
        return Path(self._hass.config.path(DOMAIN, "door_messages"))

    def _claim_message(self, visit: Visit) -> None:
        if (
            visit.state != UNAVAILABLE
            or visit.messaged
            or visit.started < time.time() - RING_S - MESSAGE_S
        ):
            raise LimitReached
        sent = self._recent(self._sign_messages, visit.sign.id, SIGN_WINDOW_S)
        if len(sent) >= SIGN_MESSAGES:
            raise LimitReached
        visit.messaged = True
        sent.append(time.time())

    async def async_text(self, visit: Visit, text: str) -> bool:
        """Keep a written message; False when nothing readable is left."""
        clean = clean_text(text)
        if not clean:
            return False
        self._claim_message(visit)
        await self._async_add(visit, text=clean)
        return True

    async def async_voice(self, visit: Visit, data: bytes, mime: str) -> bool:
        """Keep a voice message; False for anything but the allowed formats."""
        extension = voice_extension(data, mime)
        if extension is None or len(data) > MAX_VOICE_BYTES:
            return False
        self._claim_message(visit)
        name = f"{secrets.token_urlsafe(16)}.{extension}"

        def write() -> None:
            self._folder.mkdir(parents=True, exist_ok=True)
            (self._folder / name).write_bytes(data)

        await self._hass.async_add_executor_job(write)
        await self._async_add(visit, voice=name)
        return True

    async def _async_add(self, visit: Visit, *, text: str = "", voice: str = "") -> None:
        sign = visit.sign
        self.messages.insert(
            0, DoorMessage(uuid.uuid4().hex, sign.id, sign.name, time.time(), text, voice)
        )
        self._fire(visit, "message")
        self._manager.push.door_sign_message(sign.name, text)
        if not self._manager.push.enabled:
            # Markdown is rendered there, so the visitor's words stay out of it.
            persistent_notification.async_create(
                self._hass,
                home_text(self._hass, "door_sign_message", name=sign.name),
                home_text(self._hass, "door_sign_message_title"),
                f"{DOMAIN}_door_sign_message",
            )
        await self.async_prune()

    def voice_path(self, message_id: str) -> Path | None:
        """File of a stored voice message."""
        for message in self.messages:
            if message.id == message_id and message.voice:
                return self._folder / message.voice
        return None

    async def async_delete_messages(self, message_id: str | None = None) -> int:
        """Delete one message or all of them, including the recordings."""
        removed = [m for m in self.messages if message_id in (None, m.id)]
        self.messages = [m for m in self.messages if m not in removed]
        voices = [self._folder / m.voice for m in removed if m.voice]

        def unlink() -> None:
            for path in voices:
                path.unlink(missing_ok=True)

        await self._hass.async_add_executor_job(unlink)
        await self._store.async_save(self._data())
        return len(removed)

    async def async_prune(self, _now: Any = None) -> None:
        """Apply the call log retention and remove recordings nobody lists."""
        days = self._manager.call_log.retention_days
        limit = time.time() - days * 86400 if days else 0
        self.messages = [m for m in self.messages if m.created >= limit][:MAX_MESSAGES]
        keep = {m.voice for m in self.messages if m.voice}

        def clean() -> None:
            if self._folder.is_dir():
                # A recording being written right now is not listed yet.
                young = time.time() - 60
                for path in self._folder.iterdir():
                    if path.name not in keep and path.is_file() and path.stat().st_mtime < young:
                        path.unlink(missing_ok=True)

        try:
            await self._hass.async_add_executor_job(clean)
        except OSError as err:
            _LOGGER.warning("Door messages could not be cleaned up: %s", type(err).__name__)
        await self._store.async_save(self._data())
