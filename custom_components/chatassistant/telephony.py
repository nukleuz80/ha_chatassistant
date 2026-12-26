"""Landline calls through the Asterisk app "Telefon (ChatAssistant)" (v2.32.0).

The app registers as IP phone on the FRITZ!Box. The cards register at the
app over a websocket that Home Assistant tunnels (PhoneSocketView), so it
works through Nabu Casa as well. This module listens on the Asterisk manager
interface (AMI): an incoming call rings the cards (Asterisk does that), and
here it becomes a push, an Echo announcement, a bus event and an entry in
the call log. A push button "Ablehnen" hangs the call up through AMI.
"""
from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
import hashlib
import logging
import re
import time
from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_call_later

from .assist_media import Keypad, PinLimit, echo_call, internal_request
from .const import DOMAIN, MODE_AUDIO, SIGNAL_PHONE_UPDATED
from .messenger.base import AvailabilityLogger
from .phone_call import PhoneCaller
from .phone_guard import PhoneGuard
from .phonebook import Phonebook
from .privacy import mask_host
from .texts import home_text

if TYPE_CHECKING:
    from .session_manager import SessionManager

_LOGGER = logging.getLogger(__name__)

AMI_USER = "chatassistant"
AMI_LOGIN_TIMEOUT = 10
AMI_PROBE_TIMEOUT = 5
SIP_USER = "ca"
SIP_DOMAIN = "chatassistant"
REPAIR_AMI_UNREACHABLE = "telefon_ami_unreachable"
AMI_OUTAGE_GRACE_SECONDS = 120.0
ECHO_TEST = "*43"
RECONNECT_MAX = 60
STATE_UP = "6"
# Who dialled from which card: the card says so just before Asterisk does
DIAL_MATCH_S = 15
NUMBER_RE = re.compile(r"^[0-9+*#]{1,32}$")


def clean_number(value: Any) -> str:
    """Caller numbers as Asterisk reports them; unknown or hidden -> ""."""
    text = str(value or "").strip()
    return "" if text in ("", "<unknown>", "anonymous", "unknown") else text[:40]


def _normalize_line_id(trunk: str) -> str:
    """Map an Asterisk PJSIP trunk/AOR name to canonical line ID ('line1' or 'line2')."""
    t = (trunk or "").strip().lower()
    if t in ("siptrunk2", "line2", "trunk2"):
        return "line2"
    return "line1"


def _infer_line_label(trunk: str, server_uri: str = "") -> str:
    """Return a concise human-readable line label derived from trunk name and server URI."""
    t = (trunk or "").strip().lower()
    s = (server_uri or "").strip().lower()
    if t == "fritzbox":
        return "FRITZ!Box"
    if "sipgate" in s:
        return "sipgate"
    if "t-online" in s:
        return "Telekom"
    if "easybell" in s:
        return "easybell"
    if "1und1" in s:
        return "1&1"
    host = re.sub(r"^sips?:", "", s).split("@")[-1].split(":")[0].strip()
    if host and "." in host and not host.startswith("192.168."):
        return host
    if host.startswith("192.168."):
        return "FRITZ!Box"
    if t in ("siptrunk2", "line2"):
        return "SIP 2"
    return "SIP"


@dataclass
class PhoneCall:
    """One landline call while it lasts."""

    key: str  # Asterisk Uniqueid of the call's first channel
    direction: str  # "in" or "out"
    number: str
    name: str
    started: float
    answered: float | None = None
    station_id: str | None = None
    declined: bool = False
    channel: str = ""
    held: bool = False
    external_channel: str = ""
    external_uid: str = ""
    transferring_to: str | None = None
    line: str = ""
    transcript_filename: str = ""
    transcript_lines: int = 0
    ended_at: float | None = None
    unknown: str = "Unbekannt"
    # The phone doorman took the call: the household never answered it.
    guarded: bool = False
    summary: str = ""
    sales: bool = False
    gone: asyncio.Event = field(default_factory=asyncio.Event)

    @property
    def label(self) -> str:
        """Name, else number, else the word for an unknown caller."""
        if self.number == ECHO_TEST:
            return "Echo-Test"
        return self.name or self.number or self.unknown


@dataclass
class PendingTransfer:
    """One landline call currently being transferred to another local station."""

    external_uid: str
    external_channel: str
    from_station_id: str
    from_name: str
    target_station_id: str
    target_name: str
    direction: str
    number: str
    name: str
    started: float
    expires: float
    original_answered: float | None = None


class AmiClient:
    """Minimal Asterisk manager interface client: login, events, actions."""

    def __init__(
        self,
        host: str,
        port: int,
        secret: str,
        on_event: Callable[[dict[str, str]], None],
        on_state: Callable[[bool], None],
    ) -> None:
        """Nothing happens until start()."""
        self.host = host
        self.port = port
        self._secret = secret
        self._on_event = on_event
        self._on_state = on_state
        self._task: asyncio.Task[None] | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._pending: dict[str, asyncio.Future[dict[str, str]]] = {}
        self._action_id = 0
        self.connected = False
        self.error: str | None = None

    def start(self, hass: HomeAssistant) -> None:
        """Connect in the background and stay connected."""
        if self._task is None or self._task.done():
            self._task = hass.async_create_background_task(
                self._run(), name="chatassistant_phone_ami"
            )

    async def stop(self) -> None:
        """Close the connection for good."""
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        self._close()

    def _close(self) -> None:
        if self._writer is not None:
            self._writer.close()
            self._writer = None
        for future in self._pending.values():
            if not future.done():
                future.set_exception(ConnectionError("AMI closed"))
        self._pending.clear()
        if self.connected:
            self.connected = False
            self._on_state(False)

    async def _run(self) -> None:
        delay = 2
        while True:
            was_connected = False
            prev_err = self.error
            try:
                await self._session()
                delay = 2
            except asyncio.CancelledError:
                raise
            except PermissionError:
                self.error = "auth"
                delay = RECONNECT_MAX
            except (OSError, asyncio.IncompleteReadError, asyncio.LimitOverrunError):
                self.error = "ami_unreachable"
            finally:
                was_connected = self.connected
                self._close()
                if (
                    not was_connected
                    and self.error in ("ami_unreachable", "auth")
                    and prev_err != self.error
                ):
                    self._on_state(False)
            await asyncio.sleep(delay)
            delay = min(delay * 2, RECONNECT_MAX)

    @staticmethod
    async def _login(
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        secret: str,
        events: str,
    ) -> None:
        """Authenticate within the caller's connection deadline."""
        banner = await reader.readline()
        if b"Asterisk Call Manager" not in banner:
            raise ConnectionError("Invalid AMI banner")
        fields = {
            "Action": "Login",
            "Username": AMI_USER,
            "Secret": secret,
            "Events": events,
        }
        if events != "off":
            fields["ActionID"] = "login"
        writer.write(AmiClient._encode(fields))
        await writer.drain()
        while True:
            message = await AmiClient._read(reader)
            if "Response" not in message:
                continue
            if events != "off" and message.get("ActionID") != "login":
                continue
            if message["Response"] != "Success":
                raise PermissionError("AMI login failed")
            return

    async def _session(self) -> None:
        async with asyncio.timeout(AMI_LOGIN_TIMEOUT):
            reader, writer = await asyncio.open_connection(self.host, self.port)
            self._writer = writer
            events = "call,user,system"
            if self.host == "127.0.0.1":
                events += ",dtmf"
            await self._login(reader, writer, self._secret, events)
        self.connected = True
        self.error = None
        self._on_state(True)
        while True:
            message = await self._read(reader)
            if "Event" in message:
                try:
                    self._on_event(message)
                except Exception:
                    _LOGGER.exception("Telefon-Ereignis %s nicht verarbeitet", message.get("Event"))
            elif (
                future := self._pending.pop(message.get("ActionID", ""), None)
            ) is not None and not future.done():
                future.set_result(message)

    @staticmethod
    async def _read(reader: asyncio.StreamReader) -> dict[str, str]:
        message: dict[str, str] = {}
        while True:
            line = await reader.readuntil(b"\r\n")
            text = line.decode("utf-8", "replace").rstrip("\r\n")
            if not text:
                if message:
                    return message
                continue
            key, sep, value = text.partition(":")
            if sep:
                message[key.strip()] = value.strip()

    @staticmethod
    def _encode(fields: dict[str, str]) -> bytes:
        lines = [f"{k}: {str(v).replace(chr(13), '').replace(chr(10), '')}" for k, v in fields.items()]
        return ("\r\n".join(lines) + "\r\n\r\n").encode()

    async def action(self, fields: dict[str, str], timeout: float = 10) -> dict[str, str]:
        """Send an action and wait for its response."""
        if self._writer is None or not self.connected:
            raise ConnectionError("not connected")
        self._action_id += 1
        # An own ID lets the caller match the action's later events
        action_id = fields.get("ActionID") or f"ca{self._action_id}"
        future: asyncio.Future[dict[str, str]] = asyncio.get_running_loop().create_future()
        self._pending[action_id] = future
        try:
            self._writer.write(self._encode({**fields, "ActionID": action_id}))
            await self._writer.drain()
            return await asyncio.wait_for(future, timeout)
        finally:
            self._pending.pop(action_id, None)


class PhoneManager:
    """State of the landline: connection, registration, running calls."""

    def __init__(self, hass: HomeAssistant, manager: SessionManager) -> None:
        """Disabled until configure() gets a host and a secret."""
        self._hass = hass
        self._manager = manager
        self.enabled = False
        self.host = ""
        self.ami_port = 5038
        self.ws_port = 8188
        self.secret = ""
        self._pin_limit = PinLimit()
        self._keypads: dict[str, Keypad] = {}
        self._media: dict[str, asyncio.Task[None]] = {}
        self._tunnels: set[asyncio.Task[object]] = set()
        self._ami: AmiClient | None = None
        self.registered: bool | None = None
        self.fritz_reachable: bool | None = None
        self.fritz_error: str | None = None
        self._last_fritz_warn: float = 0.0
        self._availability = AvailabilityLogger(_LOGGER, "Telephony/FRITZ!Box")
        self._ami_issue_active: bool = False
        self._ami_down_since: float | None = None
        self._ami_issue_timer: Callable[[], None] | None = None
        self._lines: dict[str, dict[str, Any]] = {}
        self.calls: dict[str, PhoneCall] = {}
        self._recent_calls: dict[str, PhoneCall] = {}
        # station_id, number, when, line: the card that is about to dial
        self._dialing: list[tuple[str, str, float, str]] = []
        self._pending_transfer: PendingTransfer | None = None
        self.guard = PhoneGuard(hass, manager, self)
        self.caller = PhoneCaller(hass, manager, self)
        # Names for numbers (v2.33.0)
        self.phonebook = Phonebook(hass)
        self.phonebook.on_change = self._changed

    # --------------------------------------------------------------- setup
    def configure(self, enabled: bool, host: str, ami_port: int, ws_port: int, secret: str) -> None:
        """Apply the options; reconnects when something changed."""
        enabled = bool(enabled and host and len(secret) >= 16)
        changed = (enabled, host, ami_port, ws_port, secret) != (
            self.enabled, self.host, self.ami_port, self.ws_port, self.secret
        )
        self.enabled, self.host, self.ami_port, self.ws_port, self.secret = (
            enabled, host, ami_port, ws_port, secret
        )
        if not changed:
            return
        self._cancel_media()
        old, self._ami = self._ami, None
        if old is not None:
            self._hass.async_create_task(old.stop())
        self.registered = None
        if enabled:
            self._ami = AmiClient(host, ami_port, secret, self._on_event, self._on_ami_state)
            self._ami.start(self._hass)
        else:
            self._clear_ami_issue()
        self._changed()

    async def async_action(self, fields: dict[str, str]) -> dict[str, str]:
        """Send one manager action over the current connection."""
        if self._ami is None:
            raise ConnectionError("not connected")
        return await self._ami.action(fields)

    def _cancel_media(self) -> None:
        self.guard.cancel()
        for task in self._media.values():
            task.cancel()

    @contextmanager
    def track_tunnel(self) -> Iterator[None]:
        """Track the request from the first connection attempt through cleanup."""
        if (task := asyncio.current_task()) is not None:
            self._tunnels.add(task)
        try:
            yield
        finally:
            if task is not None:
                self._tunnels.discard(task)

    async def async_stop(self) -> None:
        """Block new tunnels, end an automated call, then stop connections."""
        self.enabled = False
        # Hangs up an automated call while the connection is still there
        await self.caller.async_stop()
        tunnels = tuple(self._tunnels)
        for task in tunnels:
            task.cancel()
        await asyncio.gather(*tunnels, return_exceptions=True)
        if self._ami is not None:
            await self._ami.stop()
            self._ami = None
        self._cancel_media()
        await asyncio.gather(*self._media.values(), return_exceptions=True)
        await self.guard.async_stop()
        self._clear_ami_issue()
        self._availability.reset()
        self.phonebook.async_stop()
        # The next configure() after a reload must connect again
        self.secret = ""
        self.registered = None
        self.fritz_reachable = None
        self.fritz_error = None
        self._lines.clear()
        self.calls.clear()
        self._recent_calls.clear()
        self._pending_transfer = None

    @property
    def connected(self) -> bool:
        """True while the app answers on the manager interface."""
        return self._ami is not None and self._ami.connected

    @property
    def error(self) -> str | None:
        """Why the app is not connected: "auth", "ami_unreachable" or None."""
        return self._ami.error if self._ami is not None else None

    @property
    def ws_target(self) -> str:
        """Asterisk's SIP websocket, as Home Assistant reaches it."""
        return f"ws://{self.host}:{self.ws_port}/ws"

    def lines_list(self) -> list[dict[str, Any]]:
        """Return configured SIP/FRITZ!Box lines ordered by line ID."""
        return [
            dict(self._lines[k])
            for k in sorted(self._lines)
        ]

    def line_label(self, line: str) -> str:
        """Resolve a trunk/line identifier to its human-readable label."""
        if not line or line == "echo":
            return ""
        lid = _normalize_line_id(line) if line in ("fritzbox", "siptrunk", "siptrunk2", "line1", "line2") else line
        entry = self._lines.get(lid)
        if entry and entry.get("label"):
            return str(entry["label"])
        return _infer_line_label(line)

    def status(self) -> dict[str, Any]:
        """For the card and the connectivity sensor."""
        return {
            "enabled": self.enabled,
            "connected": self.connected,
            "registered": self.registered,
            "fritz_reachable": self.fritz_reachable,
            "fritz_error": self.fritz_error,
            "lines": self.lines_list(),
            "error": self.error,
            "calls": len(self.calls),
            "phonebook": self.phonebook.status(),
        }

    @callback
    def _changed(self) -> None:
        async_dispatcher_send(self._hass, SIGNAL_PHONE_UPDATED)

    def _cancel_ami_issue_timer(self) -> None:
        if self._ami_issue_timer is not None:
            self._ami_issue_timer()
            self._ami_issue_timer = None

    def _clear_ami_issue(self) -> None:
        self._cancel_ami_issue_timer()
        self._ami_down_since = None
        self._ami_issue_active = False
        ir.async_delete_issue(self._hass, DOMAIN, REPAIR_AMI_UNREACHABLE)

    @callback
    def _trigger_ami_outage(self, *_args: Any) -> None:
        self._ami_issue_timer = None
        if not self.enabled or self.connected or self.error != "ami_unreachable" or self._ami_issue_active:
            return
        self._ami_issue_active = True
        ir.async_create_issue(
            self._hass,
            DOMAIN,
            REPAIR_AMI_UNREACHABLE,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="telefon_ami_unreachable",
            translation_placeholders={
                "host": mask_host(self.host),
                "port": str(self.ami_port),
            },
        )
        self._fire_line_health("ami_unreachable", "ami", "ami_unreachable")

    @callback
    def _on_ami_state(self, connected: bool) -> None:
        if connected:
            self._availability.set_available()
            was_ami_bad = self._ami_issue_active
            self._clear_ami_issue()
            if was_ami_bad:
                self._fire_line_health("ami_recovered", "ami")
            self._hass.async_create_task(self._async_check_registration())
            self._hass.async_create_task(self.guard.async_announce())
        else:
            self._cancel_media()
            self.registered = None
            self.fritz_reachable = None
            self.fritz_error = None
            self._lines.clear()
            for call in list(self.calls.values()):
                self._finish(call)
            if self.enabled:
                self._availability.set_unavailable(self.error or "ami_unreachable")
            if self.enabled and self.error == "auth":
                # Only the AMI secret lives in this entry; a FRITZ!Box SIP
                # rejection (fritz_auth) is fixed in the phone app instead.
                hub = self._hass.data.get(DOMAIN, {}).get("messenger_hub")
                if hub is not None:
                    hub.trigger_reauth("phone")
            if self.enabled and self.error == "ami_unreachable" and not self._ami_issue_active:
                now = time.monotonic()
                if self._ami_down_since is None:
                    self._ami_down_since = now
                elapsed = now - self._ami_down_since
                if AMI_OUTAGE_GRACE_SECONDS <= 0 or elapsed >= AMI_OUTAGE_GRACE_SECONDS:
                    self._trigger_ami_outage()
                elif self._ami_issue_timer is None:
                    self._ami_issue_timer = async_call_later(
                        self._hass,
                        AMI_OUTAGE_GRACE_SECONDS - elapsed,
                        self._trigger_ami_outage,
                    )
        self._changed()

    async def _async_check_registration(self) -> None:
        """Ask once after connecting; Registry and ContactStatus events follow changes."""
        if self._ami is None:
            return
        try:
            res = await self._ami.action({"Action": "PJSIPShowRegistrationsOutbound"})
            await self._ami.action({"Action": "PJSIPShowContacts"})
        except (ConnectionError, TimeoutError):
            return
        if res.get("Response") != "Success":
            self.registered = None
        elif res.get("EventList") == "start" and self.registered is None:
            # Details arrive as OutboundRegistrationDetail events
            self.registered = False
        self._changed()

    # -------------------------------------------------------------- events
    @callback
    def _on_event(self, event: dict[str, str]) -> None:
        if self.caller.handle(event):
            return
        name = event.get("Event")
        if name == "DTMFEnd":
            uid = event.get("Uniqueid", "")
            if (keypad := self._keypads.get(uid)) and not self._media[uid].cancelling():
                keypad.receive(event)
            return
        if name == "UserEvent":
            kind = event.get("UserEvent")
            if kind == "CAAssist":
                if (
                    self.host == "127.0.0.1"
                    and self._ami is not None
                    and self._ami.connected
                    and internal_request(event)
                    and (uid := event["Uniqueid"]) not in self._media
                    and len(self._media) < 2
                ):
                    keypad = Keypad(event["Channel"], self._pin_limit)
                    self._keypads[uid] = keypad
                    task = self._hass.async_create_background_task(
                        echo_call(keypad, self._ami.action),
                        name="chatassistant_assist_media",
                    )
                    self._media[uid] = task

                    def cleanup(_: asyncio.Task[None]) -> None:
                        self._keypads.pop(uid, None)
                        self._media.pop(uid, None)

                    task.add_done_callback(cleanup)
            elif kind == "CAIncoming":
                self._incoming(event)
            elif kind == "CAGuard":
                call = self.calls.get(event.get("Uniqueid", ""))
                if call is not None:
                    self.guard.take(call, event)
            elif kind == "CAOutgoing":
                self._outgoing(event)
        elif name == "DialBegin":
            call = self._call_of(event)
            dest = event.get("DestChannel", "")
            if call is not None and dest and not call.external_channel and not dest.startswith("PJSIP/ca-"):
                call.external_channel = dest
                call.external_uid = event.get("DestUniqueid", "")
        elif name == "BridgeEnter":
            call = self._call_of(event)
            chan = event.get("Channel", "")
            if (
                call is not None
                and chan
                and chan != call.channel
                and not chan.startswith("PJSIP/ca-")
                and not call.external_channel
            ):
                call.external_channel = chan
                call.external_uid = event.get("Uniqueid", "")
        elif name in ("Hold", "Unhold"):
            call = self._call_of(event)
            if call is not None:
                held = name == "Hold"
                if call.held != held:
                    call.held = held
                    self._fire("hold" if held else "unhold", call)
                    self._changed()
        elif name == "Newstate" and event.get("ChannelState") == STATE_UP:
            call = self._call_of(event)
            if call is not None and call.answered is None and not call.guarded:
                call.answered = time.time()
                self._answered(call)
        elif name == "Hangup":
            uid = event.get("Uniqueid", "")
            if media_task := self._media.get(uid):
                media_task.cancel()
                return
            call = self.calls.get(uid)
            pt = self._pending_transfer
            if call is not None and call.guarded:
                # The doorman still sums up what the caller said
                call.ended_at = time.time()
                call.gone.set()
                self.calls.pop(uid, None)
                self._changed()
                return
            if call is not None:
                if (
                    call.transferring_to
                    and pt is not None
                    and time.time() < pt.expires
                    and uid != pt.external_uid
                ):
                    # Outgoing transfer: transferring station's PJSIP/ca leg hung up before CAIncoming
                    pt.original_answered = call.answered
                    self.calls.pop(uid, None)
                    return
                if pt is not None and uid == pt.external_uid:
                    self._pending_transfer = None
                self._finish(call)
            elif pt is not None and uid == pt.external_uid:
                self._pending_transfer = None
                synthetic = PhoneCall(
                    key=uid,
                    direction=pt.direction,
                    number=pt.number,
                    name=pt.name,
                    started=pt.started,
                    answered=pt.original_answered,
                    station_id=pt.target_station_id or pt.from_station_id,
                    channel=pt.external_channel,
                    unknown=home_text(self._hass, "call_unknown"),
                )
                self._finish(synthetic)
        elif name in ("OutboundRegistrationDetail", "Registry"):
            self._handle_registration_event(event)
        elif name in ("ContactStatus", "ContactStatusDetail"):
            aor = event.get("AOR", "")
            uri = event.get("URI", "").lower()
            trunk = aor
            if not trunk:
                if "siptrunk2" in uri:
                    trunk = "siptrunk2"
                elif "siptrunk" in uri:
                    trunk = "siptrunk"
                elif "fritzbox" in uri:
                    trunk = "fritzbox"
            if trunk in ("fritzbox", "siptrunk", "siptrunk2"):
                self._handle_contact_status(event.get("Status", ""), trunk=trunk, server_uri=uri)

    def _ensure_line(self, trunk: str, server_uri: str = "") -> dict[str, Any]:
        lid = _normalize_line_id(trunk)
        line = self._lines.get(lid)
        if line is None:
            line = {
                "id": lid,
                "trunk": trunk or ("siptrunk2" if lid == "line2" else "fritzbox"),
                "label": _infer_line_label(trunk, server_uri),
                "registered": None,
                "reachable": None,
                "error": None,
                "server": "",
            }
            self._lines[lid] = line
        elif server_uri:
            line["label"] = _infer_line_label(line["trunk"], server_uri)
        if server_uri:
            clean_srv = re.sub(r"^sips?:", "", server_uri).split("@")[-1].split(";")[0].strip()
            if clean_srv:
                line["server"] = clean_srv
        return line

    def _resolve_trunk_for_registry(self, event: dict[str, str]) -> tuple[str, str]:
        obj = event.get("ObjectName", "").strip()
        srv = event.get("ServerUri", "").strip() or event.get("Domain", "").strip()
        if obj in ("fritzbox", "siptrunk", "siptrunk2"):
            return obj, srv
        low_srv = srv.lower()
        for existing in self._lines.values():
            if low_srv and existing.get("server") and existing["server"].lower() in low_srv:
                return str(existing["trunk"]), srv
        if len(self._lines) == 1:
            sole = next(iter(self._lines.values()))
            return str(sole["trunk"]), srv
        return "fritzbox", srv

    def _sync_aggregates(self) -> None:
        lines = self.lines_list()
        if not lines:
            return
        if any(line["registered"] is True for line in lines):
            self.registered = True
        elif any(line["registered"] is False for line in lines):
            self.registered = False
        primary = self._lines.get("line1") or lines[0]
        self.fritz_reachable = primary["reachable"]
        self.fritz_error = primary["error"]

    def _fire_line_health(self, action: str, line_id: str, reason: str | None = None) -> None:
        payload: dict[str, Any] = {"action": action}
        if reason is not None:
            payload["reason"] = reason
        if len(self._lines) > 1:
            payload["line"] = line_id
        self._hass.bus.async_fire(f"{DOMAIN}_phone_event", payload)

    def _handle_registration_event(self, event_or_status: dict[str, str] | str, cause: str = "") -> None:
        if isinstance(event_or_status, dict):
            status = event_or_status.get("Status", "")
            cause = event_or_status.get("Cause", "")
            trunk, srv = self._resolve_trunk_for_registry(event_or_status)
        else:
            status = event_or_status
            trunk, srv = "fritzbox", ""
        line = self._ensure_line(trunk, srv)
        is_ok = status == "Registered"
        was_bad = self.fritz_error is not None
        if is_ok:
            line["error"] = None
            line["reachable"] = True
            line["registered"] = True
            self._sync_aggregates()
            self._changed()
            if was_bad and self.fritz_error is None:
                self._fire_line_health("fritz_recovered", line["id"])
            return
        low = f"{status} {cause}".lower()
        err = "fritz_auth" if ("401" in low or "403" in low or "rejected" in low or "auth" in low) else "fritz_unreachable"
        changed = line["error"] != err or line["reachable"] is not False or line["registered"] is not False
        line["error"] = err
        line["reachable"] = False
        line["registered"] = False
        self._sync_aggregates()
        if changed:
            now = time.monotonic()
            if now - self._last_fritz_warn > 300:
                self._last_fritz_warn = now
                _LOGGER.warning(
                    "%s antwortet nicht oder lehnt Anmeldung ab (%s). Tipp: Zugangsdaten bzw. Host-IP prüfen.",
                    line["label"],
                    err,
                )
            self._fire_line_health("fritz_unreachable", line["id"], err)
            self._changed()

    def _handle_contact_status(self, status: str, trunk: str = "fritzbox", server_uri: str = "") -> None:
        line = self._ensure_line(trunk, server_uri)
        if status == "Reachable":
            was_bad = self.fritz_error is not None
            line["reachable"] = True
            if line["registered"]:
                line["error"] = None
            self._sync_aggregates()
            if was_bad and self.fritz_error is None:
                self._fire_line_health("fritz_recovered", line["id"])
            self._changed()
        elif status in ("Unreachable", "Removed"):
            changed = line["reachable"] is not False or line["error"] is None
            line["reachable"] = False
            line["error"] = line["error"] or "fritz_unreachable"
            self._sync_aggregates()
            if changed:
                self._fire_line_health("fritz_unreachable", line["id"], line["error"])
            self._changed()

    def _set_registered(self, registered: bool) -> None:
        if registered != self.registered:
            self.registered = registered
            self._changed()

    def _call_of(self, event: dict[str, str]) -> PhoneCall | None:
        uid = event.get("Uniqueid", "")
        if uid in self.calls:
            return self.calls[uid]
        linked = event.get("Linkedid", "")
        return self.calls.get(linked)

    def _ringing_stations(self) -> set[str]:
        return {
            s.station_id
            for s in self._manager._stations.values()
            if not s.is_remote and not s.dnd
        }

    def _incoming(self, event: dict[str, str]) -> None:
        uid = event.get("Uniqueid", "")
        if not uid:
            return
        chan = event.get("Channel", "")
        pt = self._pending_transfer
        if (
            pt is not None
            and time.time() < pt.expires
            and (uid == pt.external_uid or (pt.external_channel and chan == pt.external_channel))
        ):
            self._pending_transfer = None
            self.calls.pop(uid, None)
            call = PhoneCall(
                key=uid,
                direction=pt.direction,
                number=pt.number,
                name=pt.name,
                started=pt.started,
                station_id=pt.target_station_id,
                channel=chan,
                external_channel=chan,
                external_uid=uid,
                unknown=home_text(self._hass, "call_unknown"),
            )
            self.calls[uid] = call
            self.guard.incoming(call, known=True)
            target = self._manager.get_station(pt.target_station_id)
            stations = (
                {pt.target_station_id}
                if target and not target.is_remote and not target.dnd
                else set()
            )
            self._fire(
                "transferred_in",
                call,
                from_station_id=pt.from_station_id,
                from_name=pt.from_name,
                target_station_id=pt.target_station_id,
            )
            if stations:
                self._manager.push.phone_incoming(call, stations)
            self._changed()
            return
        if uid in self.calls:
            return
        number = clean_number(event.get("Number"))
        name = clean_number(event.get("Name"))
        if name == number:
            name = ""
        line = str(event.get("Line") or "").strip()
        # A name from the FRITZ!Box is a contact, from a provider it is any text
        listed = self.phonebook.lookup(number)
        # and withheld numbers arrive with a name like "Anonymous"
        known = bool(
            listed
            or (name and any(map(str.isdigit, number)) and line in ("", "fritzbox"))
        )
        # The FRITZ!Box sends a name only for some callers: ask the phone book
        name = name or listed
        call = PhoneCall(
            uid,
            "in",
            number,
            name[:80],
            time.time(),
            channel=chan,
            external_channel=chan,
            external_uid=uid,
            line=line,
            unknown=home_text(self._hass, "call_unknown"),
        )
        self.calls[uid] = call
        self.guard.incoming(call, known)
        stations = self._ringing_stations()
        self._fire("incoming", call)
        self._manager.push.phone_incoming(call, stations)
        # Echo reads digits one by one, not as a large number
        spoken = call.name or " ".join(call.number)
        self._manager.announce_call(
            spoken or home_text(self._hass, "call_number_unknown"),
            home_text(self._hass, "call_landline"),
            MODE_AUDIO,
            stations=stations,
        )
        self._changed()

    def _outgoing(self, event: dict[str, str]) -> None:
        uid = event.get("Uniqueid", "")
        if not uid or uid in self.calls:
            return
        number = clean_number(event.get("Number"))
        now = time.time()
        self._dialing = [d for d in self._dialing if now - d[2] < DIAL_MATCH_S]
        station = next((d for d in self._dialing if d[1] == number), None)
        if station is not None:
            self._dialing.remove(station)
        line = str(event.get("Line") or (station[3] if station else "") or "").strip()
        name = self.phonebook.lookup(number) if number != ECHO_TEST else ""
        call = PhoneCall(
            uid,
            "out",
            number,
            name,
            now,
            station_id=station[0] if station else None,
            channel=event.get("Channel", ""),
            line=line,
            unknown=home_text(self._hass, "call_unknown"),
        )
        self.calls[uid] = call
        self._fire("outgoing", call)
        self._changed()

    def _answered(self, call: PhoneCall) -> None:
        self._fire("answered", call)
        if call.direction == "in":
            self._manager.push.phone_done(call)
        self._changed()

    def _finish(self, call: PhoneCall) -> None:
        self.calls.pop(call.key, None)
        self.guard.forget(call)
        now = call.ended_at or time.time()
        if call.direction == "in" and call.answered is None:
            status = "declined" if call.declined else "missed"
        elif call.answered is None:
            status = "no_answer"
        else:
            status = "answered"
        self._fire("ended", call, status=status)
        if call.direction == "in":
            self._manager.push.phone_done(call, missed=status == "missed" and not call.guarded)
        if call.number != ECHO_TEST:
            self._manager.call_log.add_phone(call, now, status)
        self._remember_recent(call, now)
        self._changed()

    def fire_assistant(self, call: PhoneCall) -> None:
        """The doorman talks to the caller now."""
        self._fire("assistant", call)
        self._changed()

    def finish_guarded(self, call: PhoneCall) -> None:
        """The doorman is done: log the call once."""
        self._finish(call)

    def _remember_recent(self, call: PhoneCall, now: float) -> None:
        """Keep finished calls briefly so browser transcription can beat AMI races."""
        self._recent_calls = {
            key: recent
            for key, recent in self._recent_calls.items()
            if now - (recent.ended_at or recent.started) < 90
        }
        call.ended_at = now
        self._recent_calls[call.key] = call

    def find_call_for_transcript(
        self,
        station_id: str,
        number: str,
        direction: str,
        started: float,
    ) -> PhoneCall | None:
        """Resolve the card's call to an active or just-finished Asterisk leg."""
        candidates = [*self.calls.values(), *self._recent_calls.values()]
        matching = [
            call
            for call in candidates
            if call.station_id == station_id
            and call.direction == direction
            and clean_number(call.number) == clean_number(number)
            and abs(call.started - started / 1000) < 30
            and call.answered is not None
            and call.number != ECHO_TEST
        ]
        if not matching:
            return None
        return max(matching, key=lambda call: call.started)

    def attach_transcript(
        self, call: PhoneCall, filename: str, lines: int
    ) -> None:
        """Attach a saved transcript to live and completed call state."""
        call.transcript_filename = filename
        call.transcript_lines = max(0, int(lines))
        self._manager.call_log.add_phone_transcript(
            call.key, filename, call.transcript_lines
        )
        self._changed()

    def _fire(self, action: str, call: PhoneCall, **extra: Any) -> None:
        payload: dict[str, Any] = {
            "action": action,
            "direction": call.direction,
            "number": call.number,
            "name": call.name,
            "station_id": call.station_id,
            **extra,
        }
        if call.line:
            payload["line"] = call.line
            payload["line_label"] = self.line_label(call.line)
        self._hass.bus.async_fire(f"{DOMAIN}_phone_event", payload)

    # ------------------------------------------------------------ commands
    @callback
    def note_dialing(self, station_id: str, number: str, line: str = "") -> None:
        """A card is about to dial this number (for the call log)."""
        self._dialing.append((station_id, number, time.time(), line))

    @callback
    def note_answered(self, station_id: str) -> bool:
        """A card took the ringing incoming call."""
        ringing = [c for c in self.calls.values() if c.direction == "in" and c.station_id is None]
        if not ringing:
            return False
        max(ringing, key=lambda c: c.started).station_id = station_id
        return True

    @callback
    def note_hold(self, station_id: str, held: bool) -> bool:
        """Record hold/unhold state for the active landline call (v2.37.0)."""
        call = self._active_call_for_station(station_id)
        if call is None:
            return False
        if call.held != held:
            call.held = held
            self._fire("hold" if held else "unhold", call)
            self._changed()
        return True

    def _active_call_for_station(self, station_id: str) -> PhoneCall | None:
        """Find the live landline call belonging to a station (or the single active call)."""
        matches = [c for c in self.calls.values() if c.station_id == station_id]
        if matches:
            return max(matches, key=lambda c: c.started)
        if len(self.calls) == 1:
            return next(iter(self.calls.values()))
        return None

    async def async_transfer(
        self,
        station_id: str,
        from_name: str,
        target_station_id: str,
        target_name: str,
    ) -> tuple[bool, str | None]:
        """Transfer an active landline call to another local station via AMI Redirect."""
        if self._ami is None or not self._ami.connected:
            return False, "phone_offline"
        call = self._active_call_for_station(station_id)
        if call is None:
            return False, "no_active_call"
        if call.number == ECHO_TEST:
            return False, "echo_no_transfer"
        ext_chan = call.external_channel or (call.channel if call.direction == "in" else "")
        if not ext_chan:
            return False, "no_external_channel"
        if self._pending_transfer is not None and time.time() < self._pending_transfer.expires:
            return False, "transfer_in_progress"

        pt = PendingTransfer(
            external_uid=call.external_uid or call.key,
            external_channel=ext_chan,
            from_station_id=station_id,
            from_name=from_name,
            target_station_id=target_station_id,
            target_name=target_name,
            direction=call.direction,
            number=call.number,
            name=call.name,
            started=call.started,
            expires=time.time() + 45.0,
            original_answered=call.answered,
        )
        self._pending_transfer = pt
        call.transferring_to = target_station_id
        self._manager.broadcast_phone_transfer(
            from_station_id=station_id,
            from_name=from_name,
            target_station_id=target_station_id,
            target_name=target_name,
            number=call.number,
            label=call.label,
        )
        try:
            res = await self._ami.action(
                {
                    "Action": "Redirect",
                    "Channel": ext_chan,
                    "Context": "from-fritz",
                    "Exten": "ring",
                    "Priority": "1",
                }
            )
        except (ConnectionError, TimeoutError):
            self._pending_transfer = None
            call.transferring_to = None
            return False, "transfer_failed"
        if res.get("Response") != "Success":
            self._pending_transfer = None
            call.transferring_to = None
            return False, "transfer_failed"
        self._fire(
            "transferred",
            call,
            from_station_id=station_id,
            target_station_id=target_station_id,
            target_name=target_name,
        )
        self._changed()
        return True, None

    async def async_hand_over(
        self,
        *,
        channel: str,
        uid: str,
        number: str,
        name: str,
        station_id: str,
        station_name: str,
        answered: float | None,
    ) -> bool:
        """Ring one station with an automated call that somebody answered."""
        if self._ami is None or not self._ami.connected or not channel:
            return False
        if self._pending_transfer is not None and time.time() < self._pending_transfer.expires:
            return False
        sender = home_text(self._hass, "phone_call_sender")
        self._pending_transfer = PendingTransfer(
            external_uid=uid,
            external_channel=channel,
            from_station_id="",
            from_name=sender,
            target_station_id=station_id,
            target_name=station_name,
            direction="out",
            number=number,
            name=name,
            started=time.time(),
            expires=time.time() + 45.0,
            original_answered=answered,
        )
        self._manager.broadcast_phone_transfer(
            from_station_id="",
            from_name=sender,
            target_station_id=station_id,
            target_name=station_name,
            number=number,
            label=name or number,
        )
        try:
            res = await self._ami.action(
                {
                    "Action": "Redirect",
                    "Channel": channel,
                    "Context": "from-fritz",
                    "Exten": "ring",
                    "Priority": "1",
                }
            )
        except (ConnectionError, TimeoutError):
            res = {}
        if res.get("Response") != "Success":
            self._pending_transfer = None
            return False
        return True

    def transfer_pending(self, uid: str) -> bool:
        """True while a station rings for the call and nobody took it yet."""
        pending = self._pending_transfer
        return (
            pending is not None
            and pending.external_uid == uid
            and time.time() < pending.expires
        )

    async def async_hangup(self, key: str) -> bool:
        """Decline a ringing incoming call (push button)."""
        call = self.calls.get(key)
        if (
            call is None
            or self._ami is None
            or call.answered is not None
            or call.guarded
        ):
            return False
        call.declined = True
        try:
            res = await self._ami.action(
                {"Action": "Hangup", "Channel": call.channel, "Cause": "21"}
            )
        except (ConnectionError, TimeoutError):
            return False
        return res.get("Response") == "Success"


def sip_password(secret: str) -> str:
    """Password of the cards' SIP account, derived like the app's run.sh."""
    return hashlib.sha256(f"sip:{secret}".encode()).hexdigest()[:32]


async def async_test_app(host: str, port: int, secret: str) -> str | None:
    """Log in once: None when it works, else "cannot_connect" or "invalid_auth"."""
    writer = None
    try:
        async with asyncio.timeout(AMI_PROBE_TIMEOUT):
            reader, writer = await asyncio.open_connection(host, port)
            await AmiClient._login(reader, writer, secret, "off")
    except PermissionError:
        return "invalid_auth"
    except (OSError, asyncio.IncompleteReadError, asyncio.LimitOverrunError):
        return "cannot_connect"
    finally:
        if writer is not None:
            writer.close()
    return None
