"""Push notifications to the Home Assistant companion app (v2.25.0).

An incoming call (local, ring-all, remote partner, friend) sends a push to the
chosen phones, by default only to the phones of the user whose station rings.
The push opens ChatAssistant and carries buttons: quick replies such as "Bin
einkaufen", a free text answer and "Ablehnen". A reply goes to the caller as
chat message and declines the call, like the quick reply on the card. When
the call ends unanswered, the push turns into "Verpasster Anruf" with a
"Zurückrufen" button that opens ChatAssistant and calls back.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import hmac
import logging
import secrets
import time
from typing import TYPE_CHECKING, Any
from urllib.parse import quote

from homeassistant.const import ATTR_DEVICE_ID
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util import slugify

from .access import CALLS, CAMERAS, PHONE
from .const import (
    CARD_DASHBOARD_PATH,
    DOMAIN,
    PUSH_EVENT_INCOMING,
    PUSH_EVENT_MISSED,
    STATUS_RINGING,
)
from .dashboard_setup import async_card_path
from .texts import home_text
from .transcript_index import transcript_link_id

if TYPE_CHECKING:
    from .session_manager import SessionManager
    from .telephony import PhoneCall

_LOGGER = logging.getLogger(__name__)

ACTION_EVENT = "mobile_app_notification_action"
PREFIX = "CA_"
# The card recognizes this prefix and translates it for each user
QUICK_REPLY = "⚡ Schnellantwort: "
MAX_REPLIES_IOS = 6
MAX_TEXT = 300
# Quiet mode (v2.31.0): no sound on iOS, a low-importance channel on Android
def silent_push(hass: HomeAssistant) -> dict[str, Any]:
    """Return the notification data for a push without sound."""
    return {
        "push": {"sound": "none", "interruption-level": "passive"},
        "channel": home_text(hass, "push_channel_silent"),
        "importance": "low",
    }


@dataclass
class PhoneTarget:
    """One companion app that can receive pushes."""

    service: str  # e.g. mobile_app_iphonejb
    name: str
    user_id: str | None
    android: bool


@dataclass
class _Active:
    caller_id: str
    token: str
    targets: list[PhoneTarget]
    stations: set[str] = field(default_factory=set)


def phone_targets(hass: HomeAssistant) -> list[PhoneTarget]:
    """Every companion app with a notify service."""
    out: list[PhoneTarget] = []
    for entry in hass.config_entries.async_entries("mobile_app"):
        name = str(entry.data.get("device_name") or entry.title or "")
        service = f"mobile_app_{slugify(name)}"
        if not name or not hass.services.has_service("notify", service):
            continue
        out.append(
            PhoneTarget(
                service=service,
                name=name,
                user_id=entry.data.get("user_id"),
                android=str(entry.data.get("os_name") or "").lower() == "android",
            )
        )
    return out


class PushNotifier:
    """Sends, updates and answers the call pushes."""

    def __init__(self, hass: HomeAssistant, manager: SessionManager) -> None:
        """Nothing is sent until configure() names targets."""
        self._hass = hass
        self._manager = manager
        self.targets: list[str] = []
        self.own_user_only = True
        self.events: list[str] = [PUSH_EVENT_INCOMING, PUSH_EVENT_MISSED]
        self.replies: list[str] = []
        self._active: dict[str, _Active] = {}
        self._phone_active: dict[str, _Active] = {}
        self._unsub: Any = None

    def configure(
        self,
        targets: list[str],
        own_user_only: bool,
        events: list[str],
        replies: list[str],
    ) -> None:
        """Apply the options and listen for button presses."""
        self.targets = [t.removeprefix("notify.") for t in targets if t]
        self.own_user_only = own_user_only
        self.events = list(events)
        self.replies = [r.strip()[:60] for r in replies if r and r.strip()][:10]
        if self.targets and self._unsub is None:
            self._unsub = self._hass.bus.async_listen(ACTION_EVENT, self._async_on_action)
        elif not self.targets and self._unsub is not None:
            self._unsub()
            self._unsub = None

    @callback
    def async_stop(self) -> None:
        """Stop listening (entry unload)."""
        self._phone_active.clear()
        if self._unsub is not None:
            self._unsub()
            self._unsub = None

    @property
    def enabled(self) -> bool:
        """True when at least one phone is chosen."""
        return bool(self.targets)

    # -------------------------------------------------------------- targets
    def _targets(self, area: str) -> list[PhoneTarget]:
        """Chosen phones, without those of users who may not use the area."""
        access = self._manager.access
        return [
            phone
            for phone in phone_targets(self._hass)
            if phone.service in self.targets and access.allows(phone.user_id, area)
        ]

    def _phones_for(
        self, users: set[str], *, broadcast: bool = False
    ) -> list[PhoneTarget]:
        """Never widen a personal call to other accounts if no phone matches."""
        chosen = self._targets(CALLS)
        if not self.own_user_only or not users:
            return chosen
        own = [t for t in chosen if t.user_id in users]
        return chosen if broadcast and not own else own

    async def async_transcript_suggestions(
        self, filename: str, count: int, participant_users: set[str]
    ) -> None:
        """Tell configured phones how many suggestions are ready."""
        if not self.targets or not participant_users:
            return
        mobile_app = self._hass.data.get("mobile_app", {})
        notifier = mobile_app.get("notify")
        if not getattr(notifier, "registered_targets", None):
            return
        texts = await async_get_translations(
            self._hass, self._hass.config.language, "common", [DOMAIN]
        )
        suffix = "one" if count == 1 else "many"
        message = texts[f"component.{DOMAIN}.common.brainstorm_push_{suffix}"].format(
            count=count
        )
        card_path = await async_card_path(self._hass) or CARD_DASHBOARD_PATH
        link_id = transcript_link_id(filename)
        path = f"{card_path}?ca_tab=transcripts&ca_transcript={link_id}"
        for service in self.targets:
            # Use HA's registered device ID (its webhook), never the service
            # name for dispatch. A configured name must still be unambiguous.
            if self._hass.data.get("mobile_app", {}).get("notify") is not notifier:
                return
            webhook_id = notifier.registered_targets.get(service)
            registrations = mobile_app.get("config_entries", {})
            entry = registrations.get(webhook_id)
            device_id = entry.data.get(ATTR_DEVICE_ID) if entry else None
            if not device_id or entry.data.get("user_id") not in participant_users:
                continue
            name = entry.data.get("device_name")
            if not name or slugify(f"mobile_app_{name}") != service:
                continue
            matches = [
                target
                for target, registration in registrations.items()
                if registration.data.get(ATTR_DEVICE_ID) == device_id
                or (
                    (name := registration.data.get("device_name"))
                    and slugify(f"mobile_app_{name}") == service
                )
            ]
            if matches != [webhook_id]:
                continue
            try:
                await notifier.async_send_message(
                    message,
                    target=[webhook_id],
                    data={"url": path, "clickAction": path},
                )
            except Exception:  # noqa: BLE001 - do not log notification details
                _LOGGER.debug("Could not send a Brainstorm suggestion count")

    # ------------------------------------------------------------- incoming
    def _ringing(self, caller_id: str) -> list[str]:
        return [
            s.station_id
            for s in self._manager._stations.values()
            if not s.is_remote and s.current_peer_id == caller_id and s.status == STATUS_RINGING
        ]

    @callback
    def incoming_call(
        self,
        caller_id: str,
        caller_name: str,
        where: str,
        call_mode: str,
        stations: set[str] | None = None,
    ) -> None:
        """A call starts ringing: push to the phones of the called user(s)."""
        if not self.enabled or PUSH_EVENT_INCOMING not in self.events:
            return
        broadcast = stations is None
        stations = stations or set(self._ringing(caller_id))
        users = {
            station.user_id
            for sid in stations
            if (station := self._manager.get_station(sid)) and station.user_id
        }
        phones = self._phones_for(users, broadcast=broadcast)
        if not phones:
            return
        token = str(int(time.time()))
        self._active[caller_id] = _Active(caller_id, token, phones, stations)
        # Every called station in quiet mode: the push arrives without sound
        silent = self._manager.quiet.all_quiet(stations)
        icon = "📹" if call_mode == "video" else "📞"
        anonymize = self._manager.anonymize_notifications
        from .mute_store import MUTE_KIND_CONTACTS

        for phone in phones:
            contact_muted = self._manager.user_mutes.is_muted(
                phone.user_id, MUTE_KIND_CONTACTS, caller_id
            )
            phone_silent = silent or contact_muted
            self._send(
                phone,
                title=(
                    f"{icon} {home_text(self._hass, 'push_private_incoming')}"
                    if anonymize
                    else f"{icon} {home_text(self._hass, 'push_calling', name=caller_name)}"
                ),
                message=(
                    home_text(self._hass, "push_tap")
                    if anonymize
                    else home_text(self._hass, "push_where_tap", where=where)
                ),
                tag=f"call_{caller_id}",
                actions=(
                    [{"action": "URI", "title": home_text(self._hass, "push_open"), "uri": CARD_DASHBOARD_PATH}]
                    if anonymize
                    else self._call_actions(caller_id, token, caller_name, phone.android)
                ),
                urgent=not phone_silent,
                silent=phone_silent,
            )

    def _call_actions(
        self, caller_id: str, token: str, caller_name: str, android: bool
    ) -> list[dict[str, Any]]:
        key = f"{caller_id}|{token}"
        replies = [
            {"action": f"{PREFIX}R|{key}|{i}", "title": reply}
            for i, reply in enumerate(self.replies)
        ]
        text_input = {
            "action": f"{PREFIX}T|{key}",
            "title": home_text(self._hass, "push_reply"),
            "behavior": "textInput",
            "textInputButtonTitle": home_text(self._hass, "push_send"),
            "textInputPlaceholder": home_text(self._hass, "push_message_to", name=caller_name),
        }
        reject = {"action": f"{PREFIX}X|{key}", "title": home_text(self._hass, "push_decline"), "destructive": True}
        if android:
            # Android shows three buttons: the first quick reply, own text, decline
            return [*replies[:1], text_input, reject]
        return [*replies[:MAX_REPLIES_IOS], text_input, reject]

    # --------------------------------------------------------------- follow
    @callback
    def observe(self) -> None:
        """Called with every station list broadcast: clear answered pushes."""
        for caller_id in list(self._active):
            if self._ringing(caller_id):
                continue
            active = self._active.pop(caller_id)
            for phone in active.targets:
                self._clear(phone, f"call_{caller_id}")

    @callback
    def call_finished(self, record: dict[str, Any]) -> None:
        """From the call log: an unanswered call becomes "Verpasster Anruf"."""
        if (
            not self.enabled
            or PUSH_EVENT_MISSED not in self.events
            or record.get("status") != "missed"
            or record.get("kind") == "conference"
        ):
            return
        caller_id = record.get("caller")
        parts = record.get("participants") or []
        callees = [
            p for p in parts if p.get("id") != caller_id and not p.get("remote")
        ]
        if not caller_id or not callees:
            return
        self._active.pop(caller_id, None)
        caller = next((p for p in parts if p.get("id") == caller_id), None)
        station = self._manager.get_station(caller_id)
        name = (caller or {}).get("name") or (station.label if station else caller_id)
        when = time.strftime("%H:%M", time.localtime(record.get("started") or time.time()))
        back = f"{CARD_DASHBOARD_PATH}?ca_call={quote(caller_id)}"
        anonymize = self._manager.anonymize_notifications
        # A station may have disconnected or changed users since it rang.
        users = {p["user_id"] for p in callees if p.get("user_id")}
        broadcast = record.get("kind") == "broadcast"
        for phone in self._phones_for(users, broadcast=broadcast):
            self._send(
                phone,
                title=(
                    home_text(self._hass, "push_private_missed")
                    if anonymize
                    else home_text(self._hass, "push_missed", name=name)
                ),
                message=(
                    home_text(self._hass, "push_missed_tap", time=when)
                    if not anonymize
                    else home_text(self._hass, "push_private_missed_tap")
                ),
                tag=f"call_{caller_id}",
                actions=(
                    [{"action": "URI", "title": home_text(self._hass, "push_open"), "uri": CARD_DASHBOARD_PATH}]
                    if anonymize
                    else [{"action": "URI", "title": f"📞 {home_text(self._hass, 'push_call_back')}", "uri": back}]
                ),
                urgent=False,
            )

    # ------------------------------------------------------------ landline
    @callback
    def phone_incoming(self, call: PhoneCall, stations: set[str]) -> None:
        """A landline call rings (v2.32.0): open the card or decline."""
        if not self.enabled or PUSH_EVENT_INCOMING not in self.events:
            return
        # The landline belongs to the household: every chosen phone
        phones = self._targets(PHONE)
        if not phones:
            return
        token = secrets.token_urlsafe(24)
        self._phone_active[call.key] = _Active(call.key, token, phones)
        silent = self._manager.quiet.all_quiet(stations)
        anonymize = self._manager.anonymize_notifications
        number = (
            f" · {call.number}" if not anonymize and call.name and call.number else ""
        )
        for phone in phones:
            self._send(
                phone,
                title=(
                    f"☎️ {home_text(self._hass, 'push_private_incoming')}"
                    if anonymize
                    else f"☎️ {home_text(self._hass, 'push_calling', name=call.label)}"
                ),
                message=home_text(
                    self._hass,
                    "push_where_tap",
                    where=f"{home_text(self._hass, 'push_landline')}{number}",
                ),
                tag=f"phone_{call.key}",
                actions=[
                    {"action": "URI", "title": f"☎️ {home_text(self._hass, 'push_open')}", "uri": CARD_DASHBOARD_PATH},
                    {
                        "action": f"{PREFIX}P|{call.key}|{token}",
                        "title": home_text(self._hass, "push_decline"),
                        "destructive": True,
                    },
                ],
                urgent=not silent,
                silent=silent,
            )

    @callback
    def phone_done(self, call: PhoneCall, missed: bool = False) -> None:
        """Answered or over: clear the push; a missed call gets its own."""
        active = self._phone_active.pop(call.key, None)
        if active is None:
            return
        phones = active.targets
        for phone in phones:
            self._clear(phone, f"phone_{call.key}")
        if not missed or PUSH_EVENT_MISSED not in self.events:
            return
        when = time.strftime("%H:%M", time.localtime(call.started))
        actions: list[dict[str, Any]] = []
        anonymize = self._manager.anonymize_notifications
        if call.number and not anonymize:
            back = f"{CARD_DASHBOARD_PATH}?ca_dial={quote(call.number)}"
            actions.append({"action": "URI", "title": f"☎️ {home_text(self._hass, 'push_call_back')}", "uri": back})
        for phone in phones:
            self._send(
                phone,
                title=(
                    home_text(self._hass, "push_private_missed")
                    if anonymize
                    else home_text(self._hass, "push_missed", name=call.label)
                ),
                message=home_text(self._hass, "push_landline_missed", time=when),
                tag=f"phone_missed_{call.key}",
                actions=actions,
                urgent=False,
            )

    @callback
    def phone_guard(self, call: PhoneCall) -> None:
        """The doorman took a call: who it was and what about."""
        if not self.enabled or PUSH_EVENT_MISSED not in self.events:
            return
        when = time.strftime("%H:%M", time.localtime(call.started))
        actions: list[dict[str, Any]] = []
        if self._manager.anonymize_notifications:
            title = home_text(self._hass, "push_private_missed")
            message = home_text(self._hass, "push_landline_missed", time=when)
        else:
            title = f"☎️ {home_text(self._hass, 'phone_guard_call', name=call.label)}"
            # The quotes also keep words like "clear_notification" from being
            # read as a command by the Android app.
            message = f"„{call.summary}“"
            if call.number:
                back = f"{CARD_DASHBOARD_PATH}?ca_dial={quote(call.number)}"
                actions.append(
                    {
                        "action": "URI",
                        "title": f"☎️ {home_text(self._hass, 'push_call_back')}",
                        "uri": back,
                    }
                )
        # Any other action only closes the message
        actions.append(
            {
                "action": "CHATASSISTANT_IGNORE",
                "title": home_text(self._hass, "phone_guard_ignore"),
            }
        )
        for phone in self._targets(PHONE):
            self._send(
                phone, title=title, message=message,
                tag=f"phone_missed_{call.key}", actions=actions, urgent=False,
            )

    # ------------------------------------------------------------ door sign
    @callback
    def door_sign_ringing(self, key: str, name: str, stations: set[str]) -> None:
        """A visitor rings by QR code. The push only opens the card."""
        if not self.enabled or PUSH_EVENT_INCOMING not in self.events:
            return
        phones = self._targets(CAMERAS)
        self._phone_active[key] = _Active(key, "", phones)
        silent = self._manager.quiet.all_quiet(stations)
        if self._manager.anonymize_notifications:
            name = home_text(self._hass, "door_sign_visitor")
        for phone in phones:
            self._send(
                phone,
                title=f"🔔 {name}",
                message=home_text(self._hass, "door_sign_ring"),
                tag=f"door_sign_{key}",
                actions=[],
                urgent=not silent,
                silent=silent,
            )

    @callback
    def door_sign_done(self, key: str) -> None:
        """Answered or over: clear the push."""
        if active := self._phone_active.pop(key, None):
            for phone in active.targets:
                self._clear(phone, f"door_sign_{key}")

    @callback
    def door_sign_message(self, name: str, text: str) -> None:
        """A visitor left a message."""
        if not self.enabled:
            return
        hidden = self._manager.anonymize_notifications
        title = home_text(self._hass, "door_sign_visitor") if hidden else name
        message = home_text(self._hass, "door_sign_message", name=title)
        if text and not hidden:
            # The quotes also keep words like "clear_notification" from being
            # read as a command by the Android app.
            message = f"„{text}“"
        for phone in self._targets(CAMERAS):
            self._send(
                phone, title=f"✉️ {title}", message=message,
                tag=f"door_sign_message_{secrets.token_hex(4)}", actions=[], urgent=False,
            )

    # --------------------------------------------------------------- replies
    async def _async_on_action(self, event: Event) -> None:
        action = str(event.data.get("action") or "")
        if not action.startswith(PREFIX):
            return
        kind, caller_id, token, *rest = (action[len(PREFIX):].split("|") + ["", "", ""])[:4]
        if kind == "P":
            # Landline: caller_id holds the call key
            call = self._phone_active.get(caller_id)
            if not call or not call.token or not token.isascii():
                return
            if not hmac.compare_digest(call.token, token):
                return
            call.token = ""  # Keep the targets for phone_done.
            await self._manager.phone.async_hangup(caller_id)
            return
        active = self._active.get(caller_id)
        if active is None or active.token != token:
            # Old push of a call that is over: nothing to answer any more
            return
        reply: str | None
        if kind == "R":
            try:
                reply = self.replies[int(rest[0])]
            except (ValueError, IndexError):
                return
        elif kind == "T":
            reply = str(event.data.get("reply_text") or "").strip()[:MAX_TEXT] or None
            if reply is None:
                return
        elif kind == "X":
            reply = None
        else:
            return
        self.answer(caller_id, reply)

    @callback
    def answer(self, caller_id: str, reply: str | None) -> bool:
        """Decline a ringing call from the phone, with a reply or without."""
        manager = self._manager
        ringing = self._ringing(caller_id)
        if not ringing:
            return False
        reason = f"Schnellantwort: {reply}" if reply else "declined"
        if reply:
            manager.forward_chat_message(
                sender_id=ringing[0],
                target_id=caller_id,
                text=f"{QUICK_REPLY}{reply}",
                image=None,
                timestamp=time.time() * 1000,
            )
        for station_id in ringing:
            # The card there stops ringing without hanging up
            manager.send_to_station(
                station_id,
                {
                    "event_type": "call_claimed_by_peer",
                    "claimed_by": "push",
                    "claimed_by_name": home_text(self._hass, "push_the_phone"),
                    "reason": "push_reply",
                    "text": reply or "",
                },
            )
            manager.reject_call(station_id, caller_id, reason)
        return True

    # ----------------------------------------------------------------- send
    def _send(
        self,
        phone: PhoneTarget,
        *,
        title: str,
        message: str,
        tag: str,
        actions: list[dict[str, Any]],
        urgent: bool,
        silent: bool = False,
    ) -> None:
        data: dict[str, Any] = {
            "tag": f"chatassistant_{tag}",
            "group": "chatassistant",
            "url": CARD_DASHBOARD_PATH,
            "clickAction": CARD_DASHBOARD_PATH,
            "actions": actions,
        }
        if urgent:
            data["push"] = {"interruption-level": "time-sensitive"}
            data["ttl"] = 0
            data["priority"] = "high"
            data["channel"] = home_text(self._hass, "push_channel_calls")
        if silent:
            data.update(silent_push(self._hass))
        self._call_notify(phone.service, {"title": title, "message": message, "data": data})

    def _clear(self, phone: PhoneTarget, tag: str) -> None:
        self._call_notify(
            phone.service,
            {"message": "clear_notification", "data": {"tag": f"chatassistant_{tag}"}},
        )

    def _call_notify(self, service: str, data: dict[str, Any]) -> None:
        async def _run() -> None:
            try:
                await self._hass.services.async_call("notify", service, data, blocking=True)
            except Exception as err:  # noqa: BLE001 - any notify service may fail
                _LOGGER.warning("Push notification failed (%s)", type(err).__name__)

        self._hass.async_create_task(_run(), eager_start=True)
