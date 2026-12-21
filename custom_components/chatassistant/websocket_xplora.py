"""WebSocket commands and automation events for the optional Xplora Watch chat."""

from __future__ import annotations

import asyncio
from asyncio import Lock
from base64 import b64decode
from datetime import date, datetime, timedelta
from hashlib import sha256
import logging
import re
import struct
from time import monotonic
from typing import TYPE_CHECKING, Any, TypedDict, cast
from urllib.parse import urlencode
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from aiohttp import web

if TYPE_CHECKING:
    import probatio as vol

    # Xplora is optional. Only its exception classes are used in typed code.
    AuthError: type[Exception]
    XploraConnectionError: type[Exception]
    RateLimitError: type[Exception]
else:
    import voluptuous as vol

from homeassistant.auth.models import User
from homeassistant.auth.permissions.const import POLICY_CONTROL, POLICY_READ
from homeassistant.components import websocket_api
from homeassistant.components.frontend.storage import async_user_store
from homeassistant.components.websocket_api import decorators as ws_decorators
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_LATITUDE,
    ATTR_LONGITUDE,
    EVENT_STATE_CHANGED,
    STATE_UNAVAILABLE,
)
from homeassistant.core import (
    CALLBACK_TYPE,
    Context,
    Event,
    EventStateChangedData,
    HomeAssistant,
    State,
    callback,
)
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import (
    config_validation as cv,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.helpers.dispatcher import (
    async_dispatcher_connect,
    async_dispatcher_send,
)
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.http import HomeAssistantView
from homeassistant.helpers.network import get_url
from homeassistant.helpers.storage import Store
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util import dt as dt_util

from .announce import (
    CONF_XPLORA_ANNOUNCE,
    ScheduledAnnouncements,
    async_announce,
    in_quiet_time,
    render_text,
)
from .const import (
    CARD_DASHBOARD_PATH,
    CONF_ANNOUNCE_ECHOS,
    CONF_ANNOUNCE_QUIET_FROM,
    CONF_ANNOUNCE_QUIET_TO,
    CONF_ANONYMIZE_NOTIFICATIONS,
    CONF_XPLORA_ACCESS,
    DOMAIN,
)
from .dashboard_setup import async_card_path
from .notify_channels import (
    CONF_XPLORA_NOTIFY,
    CONF_XPLORA_NOTIFY_TARGETS,
    async_send_xplora_push,
    xplora_phone_registrations,
)
from .push import ACTION_EVENT

_LOGGER = logging.getLogger(__name__)
_XPLORA = "xplora_watch"
EVENT_XPLORA_MESSAGE = "chatassistant_xplora_message"
_MESSAGE_CURSOR_KEY = f"{DOMAIN}.xplora_message_cursors"
_READ_KEY = "chatassistant_xplora_read"
_READ_LOCK_KEY = f"{DOMAIN}.xplora_read_lock"
_SIGNAL_HISTORY = f"{DOMAIN}_xplora_history_changed"
_OPEN_WATCHES_KEY = f"{DOMAIN}.xplora_open_watches"
_REPLY_TTL = 24 * 60 * 60
_MAX_REPLIES = 512
_MAX_PUSH_TEXT = 512
_PUSH_IMAGE_PATH = "/api/chatassistant/xplora/notification_image"
_PUSH_IMAGE_TYPES = {"image/jpeg", "image/png", "image/gif"}
_MAX_MESSAGES = 100
_MAX_TEXT_LENGTH = 4096
_CHAT_ACTIONS_KEY = "xplora_watch_chat_actions"
_MAX_MEDIA_BASE64 = 2_000_000
_MESSAGE_KINDS = {
    "TEXT": "text",
    "IMAGE": "image",
    "VOICE": "voice",
    "MP3": "voice",
    "EMOTICON": "emoticon",
    "SHORT_VIDEO": "video",
}
_OVERVIEW_METRICS = {
    ("sensor", "battery"),
    ("binary_sensor", "charging"),
    ("binary_sensor", "state"),
    ("binary_sensor", "safezone"),
    ("sensor", "current_safezone"),
    ("sensor", "step_day"),
    ("sensor", "distance"),
    ("sensor", "xcoin"),
    ("sensor", "last_call"),
    ("sensor", "last_update"),
}
_HEADER_METRICS = (
    ("sensor", "battery"),
    ("binary_sensor", "charging"),
    ("binary_sensor", "state"),
    ("sensor", "last_update"),
    ("device_tracker", "tracker"),
)
_WEEKDAYS = ("sun", "mon", "tue", "wed", "thu", "fri", "sat")
_SCHEDULE_TIME = vol.Match(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]\Z")
_SCHEDULE_DAYS = vol.All([vol.In(_WEEKDAYS)], vol.Length(max=7))
_ALARM_FIELDS = {
    vol.Required("start"): _SCHEDULE_TIME,
    vol.Required("name"): vol.All(str, vol.Length(max=120)),
    vol.Required("weekdays"): _SCHEDULE_DAYS,
}
_SCHOOL_FIELDS = {
    vol.Required("start"): _SCHEDULE_TIME,
    vol.Required("end"): _SCHEDULE_TIME,
    vol.Required("weekdays"): _SCHEDULE_DAYS,
}
_SCHEDULE_ID = vol.All(str, vol.Length(min=1, max=160))


@callback
def async_setup_xplora_websocket(hass: HomeAssistant) -> None:
    """Register watch chat endpoints regardless of whether Xplora is installed."""
    websocket_api.async_register_command(hass, ws_threads)
    websocket_api.async_register_command(hass, ws_subscribe_threads)
    websocket_api.async_register_command(hass, ws_mark_read)
    websocket_api.async_register_command(hass, ws_watch_open)
    websocket_api.async_register_command(hass, ws_overview)
    websocket_api.async_register_command(hass, ws_movement)
    websocket_api.async_register_command(hass, ws_school_times)
    websocket_api.async_register_command(hass, ws_reminders)
    websocket_api.async_register_command(hass, ws_call_target)
    websocket_api.async_register_command(hass, ws_enable)
    websocket_api.async_register_command(hass, ws_messages)
    websocket_api.async_register_command(hass, ws_send)
    websocket_api.async_register_command(hass, ws_phrases)
    websocket_api.async_register_command(hass, ws_get_media)
    websocket_api.async_register_command(hass, ws_send_media)
    websocket_api.async_register_command(hass, ws_action)
    websocket_api.async_register_command(hass, ws_delete_message)
    websocket_api.async_register_command(hass, ws_arrivals)
    hass.http.register_view(_ArrivalAudioView(hass))
    hass.http.register_view(_XploraPushImageView(hass))


@callback
def _message_sensor(
    hass: HomeAssistant, entry: er.RegistryEntry | None, *, state: State | None = None
) -> State | None:
    """Resolve an enabled Xplora message sensor by the attributes published by Xplora."""
    if (
        entry is None
        or entry.disabled
        or entry.domain != "sensor"
        or entry.platform != _XPLORA
    ):
        return None
    if state is None:
        state = hass.states.get(entry.entity_id)
    if state is None or state.state == STATE_UNAVAILABLE:
        return None
    attributes = state.attributes
    if (
        entry.config_entry_id
        and attributes.get("entry_id") == entry.config_entry_id
        and attributes.get("wuid")
        and attributes.get("account_user_id")
    ):
        return state
    return None


def _message_timestamp_ms(row: dict[str, Any], data: dict[str, Any]) -> int | None:
    """Normalize timestamps from the watch and the account API."""
    timestamp = row.get("create") or data.get("tm")
    if type(timestamp) is int and timestamp > 0:
        return timestamp * 1000 if timestamp < 10**12 else timestamp
    return None


def _message_sender_id(row: dict[str, Any]) -> str | None:
    """Return the sender ID from either upstream field."""
    sender = row.get("sender")
    if not isinstance(sender, dict):
        return None
    return sender.get("id") or sender.get("userId")


def _chat_messages(
    state: State, *, media_types: dict[str, str] | None = None
) -> list[dict[str, Any]]:
    """Return text and attachment indicators from the Xplora history."""
    rows = state.attributes.get("list")
    if not isinstance(rows, (list, tuple)):
        return []

    account_id = state.attributes["account_user_id"]
    messages: dict[str, dict[str, Any]] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        kind = row.get("type")
        if not isinstance(kind, str) or kind not in _MESSAGE_KINDS:
            continue
        data = row.get("data")
        message_id = row.get("msgId") or row.get("id")
        if not isinstance(message_id, str) or not message_id:
            continue
        if not isinstance(data, dict):
            if kind == "TEXT":
                continue
            data = {}
        text = (data.get("text") or data.get("Text")) if kind == "TEXT" else ""
        if not isinstance(text, str) or (kind == "TEXT" and not text):
            continue
        messages[message_id] = {
            "id": message_id,
            "text": text[:_MAX_TEXT_LENGTH],
            "timestamp_ms": _message_timestamp_ms(row, data),
            "outgoing": _message_sender_id(row) == account_id,
        }
        if kind == "EMOTICON":
            messages[message_id]["kind"] = "emoticon"
            emo = data.get("emoticon_id") or data.get("emoji_id") or data.get("id")
            if isinstance(emo, str) and emo:
                messages[message_id]["emoticon_id"] = emo[:32]
        elif kind != "TEXT":
            messages[message_id]["kind"] = _MESSAGE_KINDS[kind]
            if media_types is not None:
                media_types[message_id] = kind
    return sorted(messages.values(), key=lambda message: message["timestamp_ms"] or 0)[
        -_MAX_MESSAGES:
    ]


@callback
def _is_message_entry(entry: er.RegistryEntry) -> bool:
    """Identify the Xplora v1.6 message sensor even before it has a state."""
    role, separator, _ = entry.unique_id.rpartition("_watch_message_")
    return bool(
        entry.platform == _XPLORA
        and entry.domain == "sensor"
        and entry.config_entry_id
        and entry.original_name == "Message"
        and role
        and separator
    )


@callback
def _thread_status(hass: HomeAssistant, entry: er.RegistryEntry) -> str:
    if entry.disabled_by == er.RegistryEntryDisabler.INTEGRATION:
        return "disabled"
    return "ready" if _message_sensor(hass, entry) is not None else "unavailable"


@callback
def async_xplora_message_entries(hass: HomeAssistant) -> list[er.RegistryEntry]:
    """Find Xplora message sensors, including entries without a live state."""
    registry = er.async_get(hass)
    return [
        entry
        for account in hass.config_entries.async_entries(_XPLORA)
        for entry in er.async_entries_for_config_entry(registry, account.entry_id)
        if _is_message_entry(entry) or _message_sensor(hass, entry) is not None
    ]


class _MessageCursor(TypedDict):
    """Latest incoming timestamp and IDs already handled at that timestamp."""

    timestamp_ms: int
    message_ids: list[str]


def _incoming_message_metadata(
    state: State, rows: list[Any] | tuple[Any, ...]
) -> dict[str, tuple[int, str]]:
    """Read the fields needed for deduplication and the content-free event."""
    watch_id = state.attributes["wuid"]
    messages: dict[str, tuple[int, str]] = {}
    for row in rows:
        if not isinstance(row, dict) or _message_sender_id(row) != watch_id:
            continue
        kind = row.get("type")
        message_id = row.get("msgId") or row.get("id")
        if (
            not isinstance(kind, str)
            or kind not in _MESSAGE_KINDS
            or not isinstance(message_id, str)
            or not message_id
        ):
            continue
        data = row.get("data")
        timestamp_ms = _message_timestamp_ms(row, data if isinstance(data, dict) else {})
        if timestamp_ms is not None:
            messages[message_id] = (timestamp_ms, _MESSAGE_KINDS[kind])
    return messages


@callback
def async_track_xplora_messages(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Observe histories populated by Xplora and persist the last processed snapshot."""
    store = Store[dict[str, _MessageCursor]](
        hass, 1, _MESSAGE_CURSOR_KEY, private=True, atomic_writes=True
    )
    cursors: dict[str, _MessageCursor] | None = None
    lock = Lock()
    registry = er.async_get(hass)
    options = {**entry.data, **entry.options}
    push = (
        _XploraPush(hass, options)
        if options.get(CONF_XPLORA_NOTIFY) and options.get(CONF_XPLORA_NOTIFY_TARGETS)
        else None
    )
    scheduled = entry.runtime_data.session_manager.scheduled_announcements
    arrivals = _Arrivals(hass, entry, options, scheduled)
    hass.data[_ARRIVALS] = arrivals
    entry.async_on_unload(arrivals.stop)
    entry.async_create_task(hass, arrivals.restore())
    echos = list(options.get(CONF_ANNOUNCE_ECHOS) or [])
    if not options.get(CONF_XPLORA_ANNOUNCE):
        echos.clear()
    if push is not None:
        entry.async_on_unload(hass.bus.async_listen(ACTION_EVENT, push.async_reply))

    async def process_history(
        sensor: er.RegistryEntry, state: State, messages: dict[str, tuple[int, str]]
    ) -> None:
        nonlocal cursors
        async with lock:
            if cursors is None:
                cursors = await store.async_load() or {}
            previous = cursors.get(sensor.id)
            cutoff = previous["timestamp_ms"] if previous is not None else 0
            seen = set(previous["message_ids"]) if previous is not None else set()
            new = [
                (message_id, timestamp_ms, kind)
                for message_id, (timestamp_ms, kind) in messages.items()
                if timestamp_ms > cutoff
                or (timestamp_ms == cutoff and message_id not in seen)
            ]
            if previous is not None and not new:
                return
            latest = max((timestamp_ms for _, timestamp_ms, _ in new), default=cutoff)
            ids_at_latest = {
                message_id
                for message_id, timestamp_ms, _ in new
                if timestamp_ms == latest
            }
            if latest == cutoff:
                ids_at_latest.update(seen)
            cursors[sensor.id] = {
                "timestamp_ms": latest,
                "message_ids": sorted(ids_at_latest),
            }
            # Persist the cursor before publishing events that automations can act on.
            await store.async_save(cursors)
            if previous is None:
                return
            new.sort(key=lambda row: row[1])
            for _, timestamp_ms, kind in new:
                hass.bus.async_fire(
                    EVENT_XPLORA_MESSAGE,
                    {
                        "device_id": sensor.device_id,
                        "direction": "incoming",
                        "media_type": kind,
                        "timestamp_ms": timestamp_ms,
                    },
                )
        history = {message["id"]: message for message in _chat_messages(state)}
        for message_id, timestamp_ms, kind in new:
            message = history.get(message_id)
            if message is None:
                continue
            handled = notified = False
            if kind == "text":
                if _ARRIVED.fullmatch(message["text"].strip()):
                    handled, notified = await arrivals.trigger(sensor, pressed=True)
                elif await arrivals.depart(sensor, message["text"], timestamp_ms):
                    continue
            if arrivals.quiet():
                continue
            if push is not None and not notified:
                await push.async_notify(sensor, kind, message)
            if handled:
                continue
            if echos and kind == "text":
                await _async_announce_xplora(
                    hass,
                    sensor,
                    echos,
                    message["text"],
                    scheduled=scheduled,
                    anonymized=bool(options.get(CONF_ANONYMIZE_NOTIFICATIONS)),
                )

    @callback
    def queue_history(sensor: er.RegistryEntry | None, state: State | None) -> None:
        if (
            sensor is None
            or not sensor.device_id
            or state is None
            or _message_sensor(hass, sensor, state=state) is None
        ):
            return
        rows = state.attributes.get("list")
        if isinstance(rows, (list, tuple)):
            entry.async_create_task(
                hass,
                process_history(sensor, state, _incoming_message_metadata(state, rows)),
                "chatassistant_xplora_message_history",
            )

    @callback
    def history_changed(data: EventStateChangedData) -> bool:
        new_state = data["new_state"]
        if new_state is None or new_state.state == STATE_UNAVAILABLE:
            return False
        if new_state.domain == "device_tracker":
            old = data["old_state"]
            return (
                new_state.state == "home" and old is not None
                and old.state not in ("home", "unknown", STATE_UNAVAILABLE)
            )
        rows = new_state.attributes.get("list")
        if not isinstance(rows, (list, tuple)) or not new_state.attributes.get("wuid"):
            return False
        old_state = data["old_state"]
        return (
            old_state is None
            or old_state.state == STATE_UNAVAILABLE
            or old_state.attributes.get("list") != rows
        )

    @callback
    def state_changed(event: Event[EventStateChangedData]) -> None:
        sensor = registry.async_get(event.data["entity_id"])
        if sensor and sensor.domain == "device_tracker":
            if sensor.platform == _XPLORA:
                for watch in async_xplora_message_entries(hass):
                    tracker = _watch_peer(registry, watch, "device_tracker", "tracker")
                    if tracker == sensor:
                        entry.async_create_task(hass, arrivals.trigger(watch))
                        break
            return
        state = event.data["new_state"]
        if sensor is not None and _message_sensor(hass, sensor, state=state):
            async_dispatcher_send(hass, _SIGNAL_HISTORY, sensor)
            queue_history(sensor, state)

    entry.async_on_unload(
        hass.bus.async_listen(EVENT_STATE_CHANGED, state_changed, history_changed)
    )
    for sensor in async_xplora_message_entries(hass):
        queue_history(sensor, hass.states.get(sensor.entity_id))


@callback
def async_xplora_thread_name(hass: HomeAssistant, entry: er.RegistryEntry) -> str:
    """Return the watch display name, including an Xplora account alias."""
    device = dr.async_get(hass).async_get(entry.device_id) if entry.device_id else None
    label = (device.name_by_user or device.name) if device else None
    state = hass.states.get(entry.entity_id)
    return label or (state.name if state else entry.entity_id)


@callback
def _can_access(
    hass: HomeAssistant,
    user: User | None,
    entry: er.RegistryEntry | None,
    permission: str,
) -> bool:
    """Check the watch grant and the authenticated user's HA entity permission."""
    if user is None:
        return False
    if user.is_admin:
        return True
    if entry is None or not user.permissions.check_entity(entry.entity_id, permission):
        return False
    hub = next(iter(hass.config_entries.async_entries(DOMAIN)), None)
    if hub is None:
        return False
    grants = hub.options.get(CONF_XPLORA_ACCESS) or {}
    return user.id in grants.get(entry.id, [])


class _XploraPush:
    """Deliver incoming messages to permitted phones and handle their replies."""

    def __init__(self, hass: HomeAssistant, options: dict[str, Any]) -> None:
        self.hass = hass
        self.options = options
        self.targets: list[str] = options.get(CONF_XPLORA_NOTIFY_TARGETS) or []
        self.replies: dict[str, tuple[str, str, float]] = {}

    async def async_notify(
        self, sensor: er.RegistryEntry, kind: str, incoming: dict[str, Any]
    ) -> None:
        targets = xplora_phone_registrations(self.hass, self.targets)
        if not targets:
            return
        strings = await async_get_translations(
            self.hass, self.hass.config.language, "common", [DOMAIN]
        )
        prefix = f"component.{DOMAIN}.common.xplora_"
        generic = strings[f"{prefix}notify_generic"]
        anonymized = self.options.get(CONF_ANONYMIZE_NOTIFICATIONS)
        if anonymized:
            message = generic
        else:
            preview = (
                incoming["text"] if kind == "text"
                else strings.get(f"{prefix}notify_{kind}")
            )
            if preview and len(preview) > _MAX_PUSH_TEXT:
                preview = preview[:_MAX_PUSH_TEXT - 1] + "…"
            message = strings[f"{prefix}notify_message"].format(
                watch=async_xplora_thread_name(self.hass, sensor),
                message=preview or generic,
            )
        path = await async_card_path(self.hass) or CARD_DASHBOARD_PATH
        query = urlencode({"ca_tab": "xplora", "ca_xplora_watch": sensor.id})
        link = f"{path}?{query}"
        for webhook, registration in targets.items():
            user_id = registration.data.get("user_id")
            user = await self.hass.auth.async_get_user(user_id) if user_id else None
            if (
                user is None
                or not user.is_active
                or not _can_access(self.hass, user, sensor, POLICY_READ)
                or self.hass.data.get(_OPEN_WATCHES_KEY, {}).get((user.id, sensor.id))
            ):
                continue
            data: dict[str, Any] = {"url": link, "clickAction": link}
            if (
                kind == "image"
                and not anonymized
                and self.hass.data.get(_CHAT_ACTIONS_KEY, {}).get("get_media")
            ):
                digest = _image_digest(incoming["id"])
                data["image"] = f"{_PUSH_IMAGE_PATH}/{sensor.id}/{digest}"
            action = None
            if _can_access(self.hass, user, sensor, POLICY_CONTROL):
                action = f"CA_XPLORA_REPLY_{uuid4().hex}"
                data["actions"] = [
                    {
                        "action": action,
                        "title": strings[f"{prefix}notify_reply"],
                        "behavior": "textInput",
                    }
                ]
                if len(self.replies) >= _MAX_REPLIES:
                    del self.replies[next(iter(self.replies))]
                self.replies[action] = (user.id, sensor.id, monotonic() + _REPLY_TTL)
            sent = await async_send_xplora_push(
                self.hass, webhook, registration, message, data
            )
            if not sent and action:
                self.replies.pop(action, None)

    async def async_reply(self, event: Event) -> None:
        action = event.data.get("action")
        text = event.data.get("reply_text")
        if not isinstance(action, str) or not isinstance(text, str):
            return
        text = text.strip()
        reply = self.replies.get(action)
        if not reply or not 0 < len(text) <= _MAX_TEXT_LENGTH:
            return
        user_id, sensor_id, expires = reply
        if event.context.user_id != user_id or monotonic() >= expires:
            return
        del self.replies[action]
        user = await self.hass.auth.async_get_user(user_id)
        sensor = er.async_get(self.hass).async_get(sensor_id)
        if (
            user is None
            or not user.is_active
            or not _can_access(self.hass, user, sensor, POLICY_READ)
            or not _can_access(self.hass, user, sensor, POLICY_CONTROL)
            or sensor is None
            or _message_sensor(self.hass, sensor) is None
        ):
            return
        try:
            await _async_send_text(self.hass, sensor.entity_id, text, event.context)
        except Exception:  # noqa: BLE001 - provider errors can include the reply
            _LOGGER.warning("Could not send an Xplora reply from the Companion App")


async def _async_announce_xplora(
    hass: HomeAssistant,
    sensor: er.RegistryEntry,
    echos: list[str],
    text: str,
    *,
    anonymized: bool,
    scheduled: ScheduledAnnouncements | None = None,
) -> None:
    summary = None
    if anonymized or scheduled:
        strings = await async_get_translations(
            hass, hass.config.language, "common", [DOMAIN]
        )
        summary = strings[f"component.{DOMAIN}.common.xplora_notify_generic"]
    if anonymized:
        message = cast(str, summary)
    else:
        message = render_text(
            "{watch}: {message}",
            {"watch": async_xplora_thread_name(hass, sensor), "message": text},
        )
    if scheduled:
        scheduled.submit(
            echos, message, lambda: _message_sensor(hass, sensor) is not None,
            kind="xplora",
            summary=summary,
        )
    else:
        await async_announce(hass, echos, message, private_message=True)


def _image_digest(message_id: str) -> str:
    return sha256(message_id.encode()).hexdigest()


class _XploraPushImageView(HomeAssistantView):
    """Serve notification images through the same watch grant as the chat."""

    url = f"{_PUSH_IMAGE_PATH}/{{sensor_id}}/{{digest}}"
    name = "api:chatassistant:xplora_notification_image"
    requires_auth = True

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    async def get(
        self, request: web.Request, sensor_id: str, digest: str
    ) -> web.Response:
        """Fetch the current image on demand without publishing or storing it."""
        registry = er.async_get(self.hass)
        sensor = registry.async_get(sensor_id)
        user = request["hass_user"]
        if not _can_access(self.hass, user, sensor, POLICY_READ):
            raise web.HTTPNotFound
        state = _message_sensor(self.hass, sensor)
        action = self.hass.data.get(_CHAT_ACTIONS_KEY, {}).get("get_media")
        if (
            sensor is None
            or state is None
            or action is None
            or not re.fullmatch(r"[a-f0-9]{64}", digest)
        ):
            raise web.HTTPNotFound
        message_id = next(
            (
                message["id"] for message in _chat_messages(state)
                if message.get("kind") == "image"
                and not message["outgoing"]
                and _image_digest(message["id"]) == digest
            ),
            None,
        )
        if message_id is None:
            raise web.HTTPNotFound

        try:
            result = await action(sensor.entity_id, user.id, message_id, "IMAGE")
            content_type = result.get("mime_type")
            content = result.get("content_base64")
            if (
                content_type not in _PUSH_IMAGE_TYPES
                or not isinstance(content, str)
                or not 0 < len(content) <= _MAX_MEDIA_BASE64
            ):
                raise ValueError("Invalid image")
            image = await self.hass.async_add_executor_job(
                b64decode, content, None, True
            )
        except Exception:  # noqa: BLE001 - prevent provider errors leaking content
            raise web.HTTPNotFound from None
        current = registry.async_get(sensor_id)
        if current is None or not _can_access(self.hass, user, current, POLICY_READ):
            raise web.HTTPNotFound
        return web.Response(
            body=image,
            content_type=content_type,
            headers={
                "Cache-Control": "private, no-store",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "default-src 'none'; sandbox",
            },
        )


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/xplora/watch_open",
        vol.Required("entity_id"): cv.entity_id,
    }
)
@callback
def ws_watch_open(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Track a visible conversation until its WebSocket subscription ends."""
    sensor = er.async_get(hass).async_get(msg["entity_id"])
    user = connection.user
    if not _can_access(hass, user, sensor, POLICY_READ):
        connection.send_error(msg["id"], "unauthorized", "xplora_access_denied")
        return
    if sensor is None or _message_sensor(hass, sensor) is None:
        connection.send_error(msg["id"], "not_found", "xplora_thread_unavailable")
        return

    opened = hass.data.setdefault(_OPEN_WATCHES_KEY, {})
    key = (user.id, sensor.id)
    clients = opened.setdefault(key, set())
    token = object()
    clients.add(token)

    @callback
    def unsubscribe() -> None:
        clients.discard(token)
        if not clients:
            opened.pop(key, None)

    connection.subscriptions[msg["id"]] = unsubscribe
    connection.send_result(msg["id"])


@ws_decorators.websocket_command({vol.Required("type"): "chatassistant/xplora/threads"})
@ws_decorators.async_response
async def ws_threads(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """List the watch conversations visible to the authenticated user."""
    threads: list[dict[str, Any]] = []
    user = connection.user
    if (
        user
        and hass.services.has_service(_XPLORA, "read_message")
        and hass.services.has_service(_XPLORA, "send_message")
    ):
        store = await async_user_store(hass, user.id)
        read = store.data.get(_READ_KEY)
        registry = er.async_get(hass)
        for entry in async_xplora_message_entries(hass):
            if not _can_access(hass, user, entry, POLICY_READ):
                continue
            status = _thread_status(hass, entry)
            if status != "ready" and not user.is_admin:
                continue
            thread: dict[str, Any] = {
                "entity_id": entry.entity_id,
                "thread_id": entry.id,
                "name": async_xplora_thread_name(hass, entry),
                "status": status,
            }
            if (state := _message_sensor(hass, entry)) is not None:
                incoming = _incoming_chat_messages(state)
                cursor = _read_cursor(read, entry.id)
                thread["last_incoming_ms"] = max(incoming.values(), default=0)
                thread["unread"] = sum(
                    timestamp > cursor["timestamp_ms"]
                    or (
                        timestamp == cursor["timestamp_ms"]
                        and message_id not in cursor["message_ids"]
                    )
                    for message_id, timestamp in incoming.items()
                )
            if entry.device_id:
                device = cast(
                    dr.DeviceEntry | None, dr.async_get(hass).async_get(entry.device_id)
                )
                if device and device.model:
                    thread["model"] = device.model
                status_entities = {
                    key: peer.entity_id
                    for domain, key in _HEADER_METRICS
                    if (peer := _watch_peer(registry, entry, domain, key)) is not None
                    and not peer.disabled
                    and user.permissions.check_entity(peer.entity_id, POLICY_READ)
                }
                if status_entities:
                    thread["status_entities"] = status_entities
            if not _can_access(hass, user, entry, POLICY_CONTROL):
                thread["read_only"] = True
            elif status == "ready" and hass.data.get(_CHAT_ACTIONS_KEY):
                thread["chat_actions"] = True
            threads.append(thread)
    connection.send_result(msg["id"], {"threads": threads})


def _incoming_chat_messages(state: State) -> dict[str, int]:
    """Return IDs and timestamps for incoming messages the card can display."""
    return {
        message["id"]: message["timestamp_ms"]
        for message in _chat_messages(state)
        if not message["outgoing"] and message["timestamp_ms"]
    }


def _read_cursor(data: Any, sensor_id: str) -> _MessageCursor:
    value = data.get(sensor_id) if isinstance(data, dict) else None
    if isinstance(value, dict):
        timestamp = value.get("timestamp_ms")
        ids = value.get("message_ids")
        if type(timestamp) is int and isinstance(ids, list):
            return {
                "timestamp_ms": timestamp,
                "message_ids": [item for item in ids if isinstance(item, str)],
            }
    return {"timestamp_ms": 0, "message_ids": []}


@ws_decorators.websocket_command(
    {vol.Required("type"): "chatassistant/xplora/subscribe_threads"}
)
@ws_decorators.async_response
async def ws_subscribe_threads(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Signal visible history and the authenticated user's read changes."""
    user = connection.user
    store = await async_user_store(hass, user.id)
    subscription = msg["id"]

    @callback
    def history_changed(sensor: er.RegistryEntry) -> None:
        if _can_access(hass, user, sensor, POLICY_READ):
            connection.send_event(subscription, {"entity_id": sensor.entity_id})

    @callback
    def read_changed() -> None:
        connection.send_event(subscription, {})

    unsub_history = async_dispatcher_connect(hass, _SIGNAL_HISTORY, history_changed)
    unsub_read = store.async_subscribe(_READ_KEY, read_changed)

    @callback
    def unsubscribe() -> None:
        unsub_history()
        unsub_read()

    connection.subscriptions[subscription] = unsubscribe
    connection.send_result(subscription)
    connection.send_event(subscription, {"refresh": True})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/xplora/mark_read",
        vol.Required("entity_id"): cv.entity_id,
        vol.Required("timestamp_ms"): vol.All(int, vol.Range(min=1)),
        vol.Required("message_ids"): vol.All(
            [str], vol.Length(min=1, max=_MAX_MESSAGES)
        ),
    }
)
@ws_decorators.async_response
async def ws_mark_read(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Advance the user's cursor without overwriting reads from another client."""
    sensor = er.async_get(hass).async_get(msg["entity_id"])
    user = connection.user
    if not _can_access(hass, user, sensor, POLICY_READ):
        connection.send_error(msg["id"], "unauthorized", "xplora_access_denied")
        return
    state = _message_sensor(hass, sensor)
    if sensor is None or state is None:
        connection.send_error(msg["id"], "not_found", "xplora_thread_unavailable")
        return
    timestamp = msg["timestamp_ms"]
    incoming = _incoming_chat_messages(state)
    ids = {item for item in msg["message_ids"] if incoming.get(item) == timestamp}
    if ids:
        store = await async_user_store(hass, user.id)
        async with hass.data.setdefault(_READ_LOCK_KEY, Lock()):
            read = store.data.get(_READ_KEY)
            cursor = _read_cursor(read, sensor.id)
            if timestamp == cursor["timestamp_ms"]:
                ids.update(cursor["message_ids"])
            next_cursor = {"timestamp_ms": timestamp, "message_ids": sorted(ids)}
            if timestamp >= cursor["timestamp_ms"] and next_cursor != cursor:
                await store.async_set_item(
                    _READ_KEY, {**(read if isinstance(read, dict) else {}),
                                sensor.id: next_cursor}
                )
    connection.send_result(msg["id"])


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/xplora/overview",
        vol.Required("entity_id"): cv.entity_id,
    }
)
@callback
def ws_overview(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Return a restricted snapshot of the selected watch's existing HA sensors."""
    registry = er.async_get(hass)
    entry = registry.async_get(msg["entity_id"])
    user = connection.user
    if user is None or not _can_access(hass, user, entry, POLICY_READ):
        connection.send_error(msg["id"], "unauthorized", "xplora_access_denied")
        return
    if entry is None or not _is_message_entry(entry) or _message_sensor(hass, entry) is None:
        connection.send_error(msg["id"], "not_found", "xplora_thread_unavailable")
        return

    fields: dict[str, Any] = {"entities": []}
    if entry.device_id:
        device = cast(
            dr.DeviceEntry | None, dr.async_get(hass).async_get(entry.device_id)
        )
        if device and device.sw_version:
            fields["firmware"] = device.sw_version
        prefix, _, suffix = entry.unique_id.rpartition("_watch_message_")
        metric_ids = {
            (domain, f"{prefix}_watch_{key}_{suffix}"): key
            for domain, key in _OVERVIEW_METRICS
        }
        tracker = _watch_peer(registry, entry, "device_tracker", "tracker")
        for peer in er.async_entries_for_device(registry, entry.device_id):
            if (
                peer.disabled or peer.platform != _XPLORA
                or peer.config_entry_id != entry.config_entry_id
                or not user.permissions.check_entity(peer.entity_id, POLICY_READ)
            ):
                continue
            state = hass.states.get(peer.entity_id)
            key = metric_ids.get((peer.domain, peer.unique_id))
            entity = {
                "entity_id": peer.entity_id,
                "name": peer.name or peer.original_name or (state.name if state else peer.entity_id),
                "state": state.state if state else STATE_UNAVAILABLE,
                "unit": state.attributes.get("unit_of_measurement") if state else None,
                "icon": peer.icon or (state.attributes.get("icon") if state else None),
                "metric": key,
            }
            if key == "last_update" and state:
                timestamp = state.attributes.get("last_update_time")
                if isinstance(timestamp, str):
                    entity["last_update_time"] = timestamp
            if key == "battery" and state:
                timestamp = state.attributes.get("battery_time")
                if isinstance(timestamp, str):
                    entity["battery_time"] = timestamp
            if peer == tracker and state:
                timestamp = state.attributes.get("last tracking")
                if isinstance(timestamp, str):
                    fields["last_tracking"] = timestamp
            fields["entities"].append(entity)
    connection.send_result(msg["id"], fields)


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/xplora/movement",
        vol.Required("entity_id"): cv.entity_id,
        vol.Optional("day"): vol.Match(r"^\d{4}-\d{2}-\d{2}$"),
    }
)
@ws_decorators.async_response
async def ws_movement(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Read one day's track from the selected account's Xplora history."""
    registry = er.async_get(hass)
    user = connection.user
    entry = registry.async_get(msg["entity_id"])
    if user is None or not _can_access(hass, user, entry, POLICY_READ):
        connection.send_error(msg["id"], "unauthorized", "xplora_access_denied")
        return
    state = _message_sensor(hass, entry)
    if entry is None or not _is_message_entry(entry) or state is None:
        connection.send_error(msg["id"], "not_found", "xplora_thread_unavailable")
        return
    tracker = _watch_peer(registry, entry, "device_tracker", "tracker")
    history = _watch_peer(registry, entry, "sensor", "location_history")
    if tracker is None or tracker.disabled:
        connection.send_error(msg["id"], "not_found", "xplora_movement_unavailable")
        return
    if not user.permissions.check_entity(tracker.entity_id, POLICY_READ):
        connection.send_error(msg["id"], "unauthorized", "xplora_access_denied")
        return
    history_usable = (
        # Xplora ships the history sensor disabled; it only gates read access.
        history is not None
        and user.permissions.check_entity(history.entity_id, POLICY_READ)
    )
    account = hass.config_entries.async_get_entry(cast(str, entry.config_entry_id))
    coordinator = hass.data.get(_XPLORA, {}).get(entry.config_entry_id)
    fetch_day = getattr(coordinator, "async_fetch_history_day", None)
    if account is None:
        connection.send_error(msg["id"], "not_found", "xplora_movement_unavailable")
        return

    try:
        tz = ZoneInfo(account.data.get("timezone") or hass.config.time_zone)
    except (ValueError, ZoneInfoNotFoundError):
        tz = ZoneInfo(hass.config.time_zone)
    today = datetime.now(tz).date()
    watch_id = state.attributes["wuid"]
    today_key = today.isoformat()
    day = msg.get("day", today_key)
    points: list[dict[str, float]] = []
    days: set[str] = {today_key}
    if history_usable and history is not None and fetch_day is not None:
        days = {
            *(coordinator.cached_history_days(watch_id)),
            *((today - timedelta(days=offset)).isoformat() for offset in range(3)),
        }
        if day not in days or day > today_key:
            connection.send_error(msg["id"], "not_found", "xplora_movement_day_unavailable")
            return

        # Xplora is optional. Its provider errors apply only once its coordinator is loaded.
        if not TYPE_CHECKING:
            from custom_components.xplora_watch.pyxplora_api.exception_classes import (
                AuthError,
                ConnectionError as XploraConnectionError,
                RateLimitError,
            )

        try:
            rows = await fetch_day(watch_id, day)
        except (AuthError, RateLimitError, XploraConnectionError, TimeoutError, ValueError):
            connection.send_error(msg["id"], "xplora_movement_failed", "xplora_movement_failed")
            return
        if (
            not _can_access(hass, user, registry.async_get(entry.entity_id), POLICY_READ)
            or registry.async_get(tracker.entity_id) != tracker
            or registry.async_get(history.entity_id) != history
            or not all(user.permissions.check_entity(peer.entity_id, POLICY_READ) for peer in (tracker, history))
        ):
            connection.send_error(msg["id"], "unauthorized", "xplora_access_denied")
            return
        for row in rows:
            point = _map_point(row.get("lat"), row.get("lng"), row.get("tm"))
            if point and "tm" in point:
                points.append(point)
    fix = None
    address = None
    poi = None
    if day == today_key:
        position = hass.states.get(tracker.entity_id)
        if position and position.state != STATE_UNAVAILABLE:
            attrs = position.attributes
            reported = attrs.get("last tracking")
            if isinstance(reported, str):
                timestamp = dt_util.parse_datetime(reported)
                reported = timestamp.timestamp() * 1000 if timestamp else None
            fix = _map_point(attrs.get(ATTR_LATITUDE), attrs.get(ATTR_LONGITUDE), reported)
            if isinstance(attrs.get("address"), str) and attrs["address"]:
                address = attrs["address"]
            if isinstance(attrs.get("poi"), str) and attrs["poi"]:
                poi = attrs["poi"]
        if points and (fix is None or points[-1]["tm"] > fix.get("tm", 0)):
            fix = points[-1]
    distance_m = None
    dist_peer = _watch_peer(registry, entry, "sensor", "distance")
    if dist_peer and not dist_peer.disabled and user.permissions.check_entity(dist_peer.entity_id, POLICY_READ):
        dist_state = hass.states.get(dist_peer.entity_id)
        if dist_state and dist_state.state not in (STATE_UNAVAILABLE, "unknown"):
            distance_m = dist_state.state
    connection.send_result(msg["id"], {
        "day": day, "today": today_key, "timezone": tz.key,
        "days": sorted((key for key in days if key <= today_key), reverse=True),
        "points": points, "fix": fix, "history_available": history_usable,
        "address": address, "poi": poi, "distance": distance_m,
    })


@callback
def _watch_peer(
    registry: er.EntityRegistry, entry: er.RegistryEntry, domain: str, role: str
) -> er.RegistryEntry | None:
    prefix, _, suffix = entry.unique_id.rpartition("_watch_message_")
    entity_id = registry.async_get_entity_id(domain, _XPLORA, f"{prefix}_watch_{role}_{suffix}")
    peer = registry.async_get(entity_id) if entity_id else None
    if peer and entry.device_id and peer.device_id == entry.device_id and peer.config_entry_id == entry.config_entry_id:
        return peer
    return None


def _schedule_rows(rows: list[dict[str, Any]], *, reminder: bool) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for row in rows:
        if (
            not isinstance(row, dict)
            or not all(isinstance(row.get(key), str) for key in ("id", "start", "weekRepeat"))
            or row.get("status") not in ("ENABLE", "DISABLE")
            or (not reminder and not isinstance(row.get("end"), str))
        ):
            continue
        schedule = {
            "id": row["id"], "start": row["start"], "week": row["weekRepeat"],
            "enabled": row["status"] == "ENABLE",
        }
        if reminder:
            schedule["name"] = row["name"] if isinstance(row.get("name"), str) else ""
        else:
            schedule["end"] = row["end"]
        result.append(schedule)
    return result


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/xplora/school_times",
        vol.Required("entity_id"): cv.entity_id,
        vol.Optional("silent_id"): _SCHEDULE_ID,
        vol.Optional("enabled"): bool,
        vol.Optional("edit"): _SCHOOL_FIELDS,
        vol.Optional("create"): _SCHOOL_FIELDS,
        vol.Optional("delete"): bool,
        vol.Optional("bulk"): vol.In(["on", "off"]),
    }
)
@ws_decorators.async_response
async def ws_school_times(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Read, create, toggle, edit, delete or bulk-toggle a school time."""
    await _async_watch_schedules(hass, connection, msg, reminder=False)


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/xplora/reminders",
        vol.Required("entity_id"): cv.entity_id,
        vol.Optional("alarm_id"): _SCHEDULE_ID,
        vol.Optional("enabled"): bool,
        vol.Optional("edit"): _ALARM_FIELDS,
        vol.Optional("create"): _ALARM_FIELDS,
        vol.Optional("delete"): bool,
        vol.Optional("bulk"): vol.In(["on", "off"]),
    }
)
@ws_decorators.async_response
async def ws_reminders(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Read, create, toggle, edit, delete or bulk-toggle a reminder alarm."""
    await _async_watch_schedules(hass, connection, msg, reminder=True)


async def _async_watch_schedules(
    hass: HomeAssistant, connection: ActiveConnection,
    msg: dict[str, Any], *, reminder: bool,
) -> None:
    """Use Xplora's watch-scoped alarm and school time actions."""
    kind, sensor_role = ("alarm", "alarms") if reminder else ("silent", "silents")
    id_key = f"{kind}_id"
    schedule_id = msg.get(id_key)
    edit = msg.get("edit")
    create = msg.get("create")
    delete = bool(msg.get("delete"))
    bulk = msg.get("bulk")
    toggle = "enabled" in msg
    op_count = sum(bool(x) for x in (edit is not None, create is not None, delete, toggle, bulk is not None))
    if (
        op_count > 1
        or (bool(schedule_id) != (edit is not None or toggle or delete))
    ):
        connection.send_error(msg["id"], "invalid_format", "xplora_schedule_invalid")
        return
    registry = er.async_get(hass)
    entry = registry.async_get(msg["entity_id"])
    user = connection.user
    if user is None or not _can_access(hass, user, entry, POLICY_READ):
        connection.send_error(msg["id"], "unauthorized", "xplora_access_denied")
        return
    state = _message_sensor(hass, entry)
    if entry is None or not _is_message_entry(entry) or state is None:
        connection.send_error(msg["id"], "not_found", "xplora_thread_unavailable")
        return
    sensor = _watch_peer(registry, entry, "sensor", sensor_role)
    coordinator = hass.data.get(_XPLORA, {}).get(entry.config_entry_id)
    if sensor is None or coordinator is None:
        connection.send_error(msg["id"], "not_found", "xplora_schedules_unavailable")
        return
    if not user.permissions.check_entity(sensor.entity_id, POLICY_READ):
        connection.send_error(msg["id"], "unauthorized", "xplora_access_denied")
        return
    wuid = state.attributes["wuid"]
    if coordinator.is_confirmed_contact(wuid):
        connection.send_error(msg["id"], "not_found", "xplora_schedules_unavailable")
        return
    may_write = (
        _can_access(hass, user, entry, POLICY_CONTROL)
        and user.permissions.check_entity(sensor.entity_id, POLICY_CONTROL)
    )
    toggle_service = f"set_{kind}_enabled"
    edit_service = f"update_{kind}"
    create_service = f"create_{kind}"
    delete_service = f"delete_{kind}"
    bulk_service = f"turn_all_{sensor_role}_{bulk}" if bulk else ""
    can_control = may_write and hass.services.has_service(_XPLORA, toggle_service)
    can_edit = may_write and hass.services.has_service(_XPLORA, edit_service)
    can_create = may_write and hass.services.has_service(_XPLORA, create_service)
    can_delete = may_write and hass.services.has_service(_XPLORA, delete_service)
    can_bulk = may_write and hass.services.has_service(_XPLORA, f"turn_all_{sensor_role}_on")
    if (
        (toggle and not can_control)
        or (edit is not None and not can_edit)
        or (create is not None and not can_create)
        or (delete and not can_delete)
        or (bulk is not None and not hass.services.has_service(_XPLORA, bulk_service))
        or (bulk is not None and not may_write)
    ):
        connection.send_error(msg["id"], "unauthorized", "xplora_access_denied")
        return

    if not TYPE_CHECKING:
        from custom_components.xplora_watch.pyxplora_api.exception_classes import (
            AuthError,
            ConnectionError as XploraConnectionError,
            RateLimitError,
        )

    try:
        fetch = coordinator.controller.getWatchAlarm if reminder else coordinator.controller.getSilentTime
        rows = await coordinator._with_recovery(lambda: fetch(wuid))
        if not isinstance(rows, list):
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="xplora_schedule_unavailable",
            )
        schedules = _schedule_rows(rows, reminder=reminder)
        if not _can_access(hass, user, registry.async_get(entry.entity_id), POLICY_READ):
            connection.send_error(msg["id"], "unauthorized", "xplora_access_denied")
            return
        if schedule_id or create is not None or bulk is not None:
            if (
                not _can_access(hass, user, registry.async_get(entry.entity_id), POLICY_CONTROL)
                or not user.permissions.check_entity(sensor.entity_id, POLICY_CONTROL)
            ):
                connection.send_error(msg["id"], "unauthorized", "xplora_access_denied")
                return
            if bulk is not None:
                await hass.services.async_call(
                    _XPLORA, bulk_service, {"entity_id": [entry.entity_id]},
                    blocking=True, context=connection.context(msg),
                )
                updated = (coordinator.data or {}).get(wuid, {}).get(kind)
                if isinstance(updated, list):
                    schedules = _schedule_rows(updated, reminder=reminder)
            elif delete:
                current = next((row for row in schedules if row["id"] == schedule_id), None)
                if current is None:
                    connection.send_error(msg["id"], "not_found", "xplora_schedule_missing")
                    return
                await hass.services.async_call(
                    _XPLORA, delete_service, {"entity_id": [entry.entity_id], id_key: schedule_id},
                    blocking=True, context=connection.context(msg),
                )
                updated = (coordinator.data or {}).get(wuid, {}).get(kind)
                if isinstance(updated, list):
                    schedules = _schedule_rows(updated, reminder=reminder)
                else:
                    schedules = [row for row in schedules if row["id"] != schedule_id]
            else:
                current = next((row for row in schedules if row["id"] == schedule_id), None)
                if create is None and current is None:
                    connection.send_error(msg["id"], "not_found", "xplora_schedule_missing")
                    return

                expected = dict(create if create is not None else edit or {"enabled": msg["enabled"]})
                changes = dict(expected)
                if "weekdays" in expected:
                    days = expected.pop("weekdays")
                    expected["week"] = "".join(
                        "1" if weekday in days else "0" for weekday in _WEEKDAYS
                    )
                if current is None or any(current[key] != value for key, value in expected.items()):
                    targets: dict[str, Any] = {"entity_id": [entry.entity_id]}
                    if create is not None:
                        service = create_service
                    else:
                        service = toggle_service if toggle else edit_service
                        targets[id_key] = schedule_id
                    await hass.services.async_call(
                        _XPLORA, service, {**targets, **changes},
                        blocking=True, context=connection.context(msg),
                    )
                    updated = (coordinator.data or {}).get(wuid, {}).get(kind)
                    if not isinstance(updated, list):
                        raise HomeAssistantError(
                            translation_domain=DOMAIN,
                            translation_key="xplora_schedule_unverified",
                        )
                    previous_ids = {row["id"] for row in schedules}
                    schedules = _schedule_rows(updated, reminder=reminder)
                    confirmed = [
                        row for row in schedules
                        if all(row[key] == value for key, value in expected.items())
                    ]
                    matching_ids = {row["id"] for row in confirmed}
                    verified = (
                        bool(matching_ids - previous_ids) if create is not None
                        else schedule_id in matching_ids
                    )
                    if not verified:
                        raise HomeAssistantError(
                            translation_domain=DOMAIN,
                            translation_key="xplora_schedule_unverified",
                        )
    except (HomeAssistantError, AuthError, RateLimitError, XploraConnectionError, TimeoutError, ValueError):
        connection.send_error(msg["id"], "xplora_schedules_failed", "xplora_schedules_failed")
        return
    if (
        not _can_access(hass, user, registry.async_get(entry.entity_id), POLICY_READ)
        or not user.permissions.check_entity(sensor.entity_id, POLICY_READ)
    ):
        connection.send_error(msg["id"], "unauthorized", "xplora_access_denied")
        return
    connection.send_result(msg["id"], {
        "schedules": schedules, "can_control": can_control, "can_edit": can_edit,
        "can_create": can_create, "can_delete": can_delete, "can_bulk": can_bulk,
    })


def _map_point(lat: Any, lng: Any, tm: Any) -> dict[str, float] | None:
    if (
        type(lat) not in (int, float) or not -90 <= lat <= 90
        or type(lng) not in (int, float) or not -180 <= lng <= 180
    ):
        return None
    point = {"lat": lat, "lng": lng}
    if type(tm) in (int, float) and 0 < tm < 4102444800000:
        point["tm"] = tm * 1000 if tm < 10**12 else tm
    return point


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/xplora/call_target",
        vol.Required("entity_id"): cv.entity_id,
    }
)
@callback
def ws_call_target(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Resolve the selected watch's SIM on demand for a user allowed to contact it."""
    entry = er.async_get(hass).async_get(msg["entity_id"])
    if not all(_can_access(hass, connection.user, entry, policy) for policy in (POLICY_READ, POLICY_CONTROL)):
        connection.send_error(msg["id"], "unauthorized", "xplora_access_denied")
        return
    state = _message_sensor(hass, entry)
    if entry is None or not _is_message_entry(entry) or state is None:
        connection.send_error(msg["id"], "not_found", "xplora_thread_unavailable")
        return
    number = _watch_number(hass, entry, state)
    if not number:
        connection.send_error(msg["id"], "not_found", "xplora_call_number_missing")
        return
    connection.send_result(msg["id"], {"number": number})


def _watch_number(hass: HomeAssistant, entry: er.RegistryEntry, state: State) -> str:
    """Check the cached contact without putting the number in a notice."""
    coordinator = hass.data.get(_XPLORA, {}).get(entry.config_entry_id)
    lookup = getattr(getattr(coordinator, "controller", None), "getWatchUserPhoneNumbers", None)
    raw = lookup(state.attributes["wuid"], ignoreError=True) if lookup else None
    number = re.sub(r"[\s().-]", "", raw) if isinstance(raw, str) else ""
    if number.startswith("00"):
        number = "+" + number[2:]
    return number if re.fullmatch(r"\+?[0-9]{5,15}", number) else ""


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/xplora/enable",
        vol.Required("entity_id"): cv.entity_id,
    }
)
@ws_decorators.require_admin
@callback
def ws_enable(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Enable a default-disabled sensor after the admin explicitly adds the watch."""
    registry = er.async_get(hass)
    entry = registry.async_get(msg["entity_id"])
    if (
        entry is None
        or not _is_message_entry(entry)
        or not hass.services.has_service(_XPLORA, "read_message")
    ):
        connection.send_error(msg["id"], "not_found", "xplora_thread_unavailable")
        return
    if entry.disabled_by == er.RegistryEntryDisabler.INTEGRATION:
        registry.async_update_entity(entry.entity_id, disabled_by=None)
    elif entry.disabled:
        connection.send_error(msg["id"], "xplora_enable_failed", "xplora_enable_failed")
        return

    # Core reloads the config entry after an entity is enabled. Until the sensor
    # publishes a state, the view can retry discovery without calling Xplora.
    connection.send_result(msg["id"], {"enabled": True})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/xplora/messages",
        vol.Required("entity_id"): cv.entity_id,
        vol.Optional("refresh", default=False): bool,
    }
)
@ws_decorators.async_response
async def ws_messages(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Return the cached text history or request one targeted refresh."""
    entity_id = msg["entity_id"]
    registry = er.async_get(hass)
    entry = registry.async_get(entity_id)
    user = connection.user
    if not _can_access(hass, user, entry, POLICY_READ) or (
        msg["refresh"] and not _can_access(hass, user, entry, POLICY_CONTROL)
    ):
        connection.send_error(msg["id"], "unauthorized", "xplora_access_denied")
        return
    state = _message_sensor(hass, entry)
    if state is None:
        connection.send_error(msg["id"], "not_found", "xplora_thread_unavailable")
        return

    if msg["refresh"]:
        try:
            await hass.services.async_call(
                _XPLORA,
                "read_message",
                {"entity_id": [entity_id]},
                blocking=True,
                context=connection.context(msg),
            )
        except HomeAssistantError:
            connection.send_error(
                msg["id"], "xplora_refresh_failed", "xplora_refresh_failed"
            )
            return
        entry = registry.async_get(entity_id)
        if not _can_access(hass, user, entry, POLICY_READ):
            connection.send_error(msg["id"], "unauthorized", "xplora_access_denied")
            return
        state = _message_sensor(hass, entry)
        if state is None:
            connection.send_error(msg["id"], "not_found", "xplora_thread_unavailable")
            return

    messages = _chat_messages(state)
    manager: _Arrivals | None = hass.data.get(_ARRIVALS)
    if manager and entry and user:
        async with manager.lock:
            rule = await manager.load(entry)
            notes = [
                {k: v for k, v in note.items() if k != "uid"}
                for note in rule.get("notes", [])
                if note["uid"] == user.id
            ]
        if any(note["call"] for note in notes) and (
            not _can_access(hass, user, entry, POLICY_CONTROL)
            or not _watch_number(hass, entry, state)
        ):
            for note in notes:
                note["call"] = False
        messages.extend(notes)
        messages.sort(key=lambda row: row["timestamp_ms"] or 0)
    connection.send_result(msg["id"], {"messages": messages})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/xplora/send",
        vol.Required("entity_id"): cv.entity_id,
        vol.Required("text"): vol.All(
            str, str.strip, vol.Length(min=1, max=_MAX_TEXT_LENGTH)
        ),
    }
)
@ws_decorators.async_response
async def ws_send(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Submit text to the watch. The Xplora action does not confirm delivery."""
    entity_id = msg["entity_id"]
    entry = er.async_get(hass).async_get(entity_id)
    user = connection.user
    if not _can_access(hass, user, entry, POLICY_READ) or not _can_access(
        hass, user, entry, POLICY_CONTROL
    ):
        connection.send_error(msg["id"], "unauthorized", "xplora_access_denied")
        return
    if _message_sensor(hass, entry) is None:
        connection.send_error(msg["id"], "not_found", "xplora_thread_unavailable")
        return

    try:
        await _async_send_text(hass, entity_id, msg["text"], connection.context(msg))
    except HomeAssistantError:
        connection.send_error(msg["id"], "xplora_send_failed", "xplora_send_failed")
        return
    connection.send_result(msg["id"], {"submitted": True})


async def _async_send_text(
    hass: HomeAssistant, entity_id: str, text: str, context: Context
) -> None:
    """Use the same Xplora service for the card and Companion App replies."""
    await hass.services.async_call(
        _XPLORA,
        "send_message",
        {"entity_id": [entity_id], "message": text},
        blocking=True,
        context=context,
    )


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/xplora/phrases",
        vol.Required("entity_id"): cv.entity_id,
    }
)
@ws_decorators.async_response
async def ws_phrases(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Fetch the cloud templates only for a watch that the user can read."""
    entity_id = msg["entity_id"]
    entry = er.async_get(hass).async_get(entity_id)
    user = connection.user
    if user is None or not _can_access(hass, user, entry, POLICY_READ):
        connection.send_error(msg["id"], "unauthorized", "xplora_access_denied")
        return
    action = hass.data.get(_CHAT_ACTIONS_KEY, {}).get("get_phrases")
    if _message_sensor(hass, entry) is None or action is None:
        connection.send_error(msg["id"], "not_found", "xplora_thread_unavailable")
        return
    try:
        phrases = await action(entity_id, user.id)
    except HomeAssistantError:
        connection.send_error(msg["id"], "xplora_phrases_failed", "xplora_phrases_failed")
        return
    connection.send_result(msg["id"], {"phrases": phrases})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/xplora/get_media",
        vol.Required("entity_id"): cv.entity_id,
        vol.Required("message_id"): vol.All(str, vol.Length(min=1, max=160)),
    }
)
@ws_decorators.async_response
async def ws_get_media(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Return one attachment from the permitted watch's current history."""
    entity_id = msg["entity_id"]
    entry = er.async_get(hass).async_get(entity_id)
    user = connection.user
    if user is None or not _can_access(hass, user, entry, POLICY_READ):
        connection.send_error(msg["id"], "unauthorized", "xplora_access_denied")
        return
    state = _message_sensor(hass, entry)
    action = hass.data.get(_CHAT_ACTIONS_KEY, {}).get("get_media")
    if state is None or action is None:
        connection.send_error(msg["id"], "not_found", "xplora_thread_unavailable")
        return
    media_types: dict[str, str] = {}
    messages = _chat_messages(state, media_types=media_types)
    message_id = msg["message_id"]
    if message_id not in media_types or not any(
        row["id"] == message_id and "kind" in row for row in messages
    ):
        connection.send_error(msg["id"], "not_found", "xplora_media_unavailable")
        return
    try:
        result = await action(entity_id, user.id, message_id, media_types[message_id])
    except HomeAssistantError:
        connection.send_error(msg["id"], "xplora_media_failed", "xplora_media_unavailable")
        return
    if not _can_access(hass, user, er.async_get(hass).async_get(entity_id), POLICY_READ):
        connection.send_error(msg["id"], "unauthorized", "xplora_access_denied")
        return
    connection.send_result(msg["id"], result)


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/xplora/send_media",
        vol.Required("entity_id"): cv.entity_id,
        vol.Required("mime_type"): vol.In(
            ("image/jpeg", "audio/amr", "audio/webm", "audio/ogg", "audio/mp4")
        ),
        vol.Required("content_base64"): vol.All(
            str, vol.Length(min=1, max=_MAX_MEDIA_BASE64)
        ),
    }
)
@ws_decorators.async_response
async def ws_send_media(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Send an attachment through the existing Xplora account and watch grant."""
    entity_id = msg["entity_id"]
    entry = er.async_get(hass).async_get(entity_id)
    user = connection.user
    if (
        user is None
        or not _can_access(hass, user, entry, POLICY_READ)
        or not _can_access(hass, user, entry, POLICY_CONTROL)
    ):
        connection.send_error(msg["id"], "unauthorized", "xplora_access_denied")
        return
    action = hass.data.get(_CHAT_ACTIONS_KEY, {}).get("send_media")
    if _message_sensor(hass, entry) is None or action is None:
        connection.send_error(msg["id"], "not_found", "xplora_thread_unavailable")
        return
    try:
        await action(entity_id, user.id, msg["mime_type"], msg["content_base64"])
    except HomeAssistantError as error:
        code = getattr(error, "translation_key", None)
        if code == "chat_audio_encoder":
            connection.send_error(msg["id"], "xplora_audio_encoder", "xplora_audio_encoder")
            return
        connection.send_error(msg["id"], "xplora_send_failed", "xplora_send_failed")
        return
    connection.send_result(msg["id"], {"submitted": True})



_WATCH_ACTIONS = ("see", "refresh_functions", "refresh_notifications", "reboot", "shutdown")
_ADMIN_ONLY_ACTIONS = frozenset({"reboot", "shutdown"})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/xplora/action",
        vol.Required("entity_id"): cv.entity_id,
        vol.Required("action"): vol.In(_WATCH_ACTIONS),
    }
)
@ws_decorators.async_response
async def ws_action(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Trigger one of Xplora's existing watch actions (see, refresh, reboot, shutdown)."""
    entity_id = msg["entity_id"]
    action = msg["action"]
    entry = er.async_get(hass).async_get(entity_id)
    user = connection.user
    if (
        user is None
        or not _can_access(hass, user, entry, POLICY_READ)
        or not _can_access(hass, user, entry, POLICY_CONTROL)
        or (action in _ADMIN_ONLY_ACTIONS and not user.is_admin)
    ):
        connection.send_error(msg["id"], "unauthorized", "xplora_access_denied")
        return
    if _message_sensor(hass, entry) is None or not hass.services.has_service(_XPLORA, action):
        connection.send_error(msg["id"], "not_found", "xplora_thread_unavailable")
        return
    try:
        await hass.services.async_call(
            _XPLORA,
            action,
            {"entity_id": [entity_id]},
            blocking=True,
            context=connection.context(msg),
        )
    except HomeAssistantError:
        connection.send_error(msg["id"], "xplora_action_failed", "xplora_action_failed")
        return
    connection.send_result(msg["id"], {"ok": True, "action": action})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/xplora/delete_message",
        vol.Required("entity_id"): cv.entity_id,
        vol.Required("message_id"): vol.All(str, vol.Length(min=1, max=160)),
    }
)
@ws_decorators.async_response
async def ws_delete_message(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Delete one message in the Xplora app via Xplora's delete_message_from_app service."""
    entity_id = msg["entity_id"]
    entry = er.async_get(hass).async_get(entity_id)
    user = connection.user
    if (
        user is None
        or not _can_access(hass, user, entry, POLICY_READ)
        or not _can_access(hass, user, entry, POLICY_CONTROL)
    ):
        connection.send_error(msg["id"], "unauthorized", "xplora_access_denied")
        return
    if _message_sensor(hass, entry) is None or not hass.services.has_service(
        _XPLORA, "delete_message_from_app"
    ):
        connection.send_error(msg["id"], "not_found", "xplora_thread_unavailable")
        return
    try:
        await hass.services.async_call(
            _XPLORA,
            "delete_message_from_app",
            {"entity_id": [entity_id], "message_id": msg["message_id"]},
            blocking=True,
            context=connection.context(msg),
        )
    except HomeAssistantError:
        connection.send_error(msg["id"], "xplora_delete_failed", "xplora_delete_failed")
        return
    connection.send_result(msg["id"], {"deleted": True})


_ARRIVALS = f"{DOMAIN}.xplora_arrivals"
_ARRIVED = re.compile(r"bin\s+da[.!]?", re.IGNORECASE)
_AUDIO_PATH = "/api/chatassistant/xplora/arrival"
_CLOCK = vol.Any("", vol.Match(r"^(?:[01]\d|2[0-3]):[0-5]\d$"))
_MINUTES = vol.All(int, vol.Range(min=1, max=1440))
_STATES = {
    "BW": "Baden-Württemberg", "BY": "Bayern", "BE": "Berlin", "BB": "Brandenburg",
    "HB": "Bremen", "HH": "Hamburg", "HE": "Hessen", "MV": "Mecklenburg-Vorpommern",
    "NI": "Niedersachsen", "NW": "Nordrhein-Westfalen", "RP": "Rheinland-Pfalz",
    "SL": "Saarland", "SN": "Sachsen", "ST": "Sachsen-Anhalt",
    "SH": "Schleswig-Holstein", "TH": "Thüringen",
}
_CALENDAR = vol.Any("", vol.All(cv.entity_id, vol.Match(r"^calendar\.")))
_CHECK = {
    vol.Required("enabled"): bool,
    vol.Optional("parents", default=list): vol.All([str], vol.Length(max=2)),
    vol.Optional("plan", default=lambda: [""] * 7): vol.All(
        [_CLOCK], vol.Length(min=7, max=7)
    ),
    vol.Optional("buffer", default=15): vol.All(int, vol.Range(min=0, max=1440)),
    vol.Optional("travel", default=0): vol.All(int, vol.Range(min=0, max=1440)),
    vol.Optional("delay", default=10): _MINUTES,
    vol.Optional("limit", default=60): _MINUTES,
    vol.Optional("calendar", default=""): _CALENDAR,  # Existing any-event filter
    vol.Optional("holidays", default=False): bool,
    vol.Optional("region", default=""): vol.Any("", vol.In(_STATES)),
    vol.Optional("school_calendar", default=""): _CALENDAR,
    vol.Optional("echo", default=""): vol.Any(
        "", vol.All(cv.entity_id, vol.Match(r"^media_player\."))
    ),
    vol.Optional("phrase", default=""): vol.All(str, str.strip, vol.Length(max=280)),
    vol.Optional("question", default=""): vol.All(str, str.strip, vol.Length(max=280)),
}


async def _check_strings(hass: HomeAssistant, language: str) -> dict[str, str]:
    strings = await async_get_translations(hass, language, "common", [DOMAIN])
    prefix = f"component.{DOMAIN}.common.xplora_check_"
    return {k[len(prefix) :]: v for k, v in strings.items() if k.startswith(prefix)}


def _public_holiday(day: date, region: str) -> bool:
    """Check German holidays observed throughout the selected federal state."""
    fixed = (day.month, day.day)
    if fixed in {(1, 1), (5, 1), (10, 3), (12, 25), (12, 26)}:
        return True
    regional = {
        (1, 6): {"BW", "BY", "ST"},
        (3, 8): {"BE", "MV"},
        (8, 15): {"SL"},
        (9, 20): {"TH"},
        (10, 31): {"BB", "HB", "HH", "MV", "NI", "SN", "ST", "SH", "TH"},
        (11, 1): {"BW", "BY", "NW", "RP", "SL"},
    }
    if region in regional.get(fixed, ()):
        return True
    # Buß- und Bettag is the Wednesday before 23 November.
    if region == "SN" and day.month == 11 and 16 <= day.day <= 22:
        return day.weekday() == 2

    # Gregorian Easter (Meeus/Jones/Butcher).
    year = day.year
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    offset = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * offset) // 451
    month, index = divmod(h + offset - 7 * m + 114, 31)
    delta = (day - date(year, month, index + 1)).days
    return (
        delta in (-2, 1, 39, 50)
        or (region == "BB" and delta in (0, 49))
        or (delta == 60 and region in {"BW", "BY", "HE", "NW", "RP", "SL"})
    )


def _school_break(hass: HomeAssistant, check: dict[str, Any], day: date) -> bool:
    """Use only the current HA calendar state, without network I/O."""
    if not check.get("holidays"):
        return False
    if _public_holiday(day, check["region"]):
        return True
    if not (calendar := check.get("school_calendar")):
        return False
    state = hass.states.get(calendar)
    if state is None or state.state not in ("on", "off"):
        _LOGGER.debug("School calendar unavailable, keeping arrival schedule")
        return False
    return state.state == "on" and state.attributes.get("all_day") is True


def _deadline(
    hass: HomeAssistant, check: dict[str, Any], now: datetime
) -> float | None:
    clock = check["plan"][now.weekday()]
    if (
        not clock
        or (check["calendar"] and hass.states.is_state(check["calendar"], "on"))
        or _school_break(hass, check, now.date())
    ):
        return None
    hour, minute = map(int, clock.split(":"))
    arrival = now.replace(hour=hour, minute=minute, second=0, microsecond=0, fold=0)
    return arrival.timestamp() + int(check["buffer"]) * 60


_ITEM = {
    vol.Required("player"): vol.All(cv.entity_id, vol.Match(r"^media_player\.")),
    vol.Optional("text", default=""): vol.All(str, vol.Length(max=280)),
    vol.Optional("audio", default=""): vol.All(str, vol.Length(max=640000)),
    vol.Optional("presence", default=""): vol.Any(
        "", "empty", vol.All(cv.entity_id, vol.Match(r"^person\."))
    ),
    vol.Optional("start", default=""): _CLOCK,
    vol.Optional("end", default=""): _CLOCK,
    vol.Optional("days", default=list): vol.All(
        [vol.All(int, vol.Range(min=0, max=6))], vol.Length(max=7)
    ),
    vol.Optional("expires", default=""): vol.Any("", vol.All(str, vol.Length(max=10))),
    vol.Optional("repeat", default=False): bool,
}


def _matches(hass: HomeAssistant, item: dict[str, Any], now: datetime) -> bool:
    """Evaluate local calendar days, including overnight windows."""
    if item["expires"] and now.date().isoformat() > item["expires"]:
        return False
    if item["days"] and now.weekday() not in item["days"]:
        return False
    start, end = item["start"], item["end"]
    clock = now.strftime("%H:%M")
    if start and end and start > end:
        if end <= clock < start:
            return False
    elif (start and clock < start) or (end and clock >= end):
        return False
    presence = item["presence"]
    if presence == "empty":
        people = hass.states.async_all("person")
        return bool(people) and all(
            person.state not in ("home", "unknown", STATE_UNAVAILABLE)
            for person in people
        )
    return not presence or hass.states.is_state(presence, "home")


class _ArrivalAudioView(HomeAssistantView):
    """Expose only the active clip using a random, short-lived playback URL."""

    url = f"{_AUDIO_PATH}/{{key}}.wav"
    name = "api:chatassistant:xplora_arrival"
    requires_auth = False

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    async def get(self, request: web.Request, key: str) -> web.Response:
        manager: _Arrivals | None = self.hass.data.get(_ARRIVALS)
        if not manager or key not in manager.clips:
            raise web.HTTPNotFound
        data, fetched = manager.clips[key]
        if request.method == "GET":
            fetched.set()
        return web.Response(
            body=data, content_type="audio/wav", headers={"Cache-Control": "no-store"}
        )


class _Arrivals:
    """Private per-watch rules. Serialize playback and persist each success."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        options: dict[str, Any],
        scheduled: ScheduledAnnouncements | None,
    ) -> None:
        self.hass = hass
        self.entry = entry
        self.options = options
        self.scheduled = scheduled
        self.store = Store[dict[str, Any]](
            hass, 1, _ARRIVALS, private=True, atomic_writes=True
        )
        self.rules: dict[str, Any] | None = None
        self.lock = Lock()
        self.playing = Lock()
        self.last: dict[str, float] = {}
        self.clips: dict[str, tuple[bytes, asyncio.Event]] = {}
        self.stopped = asyncio.Event()
        self.cancel: CALLBACK_TYPE | None = None

    @callback
    def stop(self) -> None:
        self.stopped.set()
        if self.cancel:
            self.cancel()
            self.cancel = None
        for _, fetched in self.clips.values():
            fetched.set()
        self.clips.clear()
        self.hass.data.pop(_ARRIVALS, None)

    async def load(self, sensor: er.RegistryEntry) -> dict[str, Any]:
        if self.rules is None:
            self.rules = await self.store.async_load() or {}
        rule: dict[str, Any] = self.rules.setdefault(
            sensor.id, {"enabled": False, "items": []}
        )
        return rule

    def quiet(self) -> bool:
        return self.stopped.is_set() or in_quiet_time(
            self.options.get(CONF_ANNOUNCE_QUIET_FROM),
            self.options.get(CONF_ANNOUNCE_QUIET_TO),
        )

    async def restore(self) -> None:
        async with self.lock:
            if self.rules is None:
                self.rules = await self.store.async_load() or {}
            self.schedule()

    def schedule(self) -> None:
        active = any(
            rule.get("check", {}).get("enabled") for rule in (self.rules or {}).values()
        )
        if active and not self.cancel and not self.stopped.is_set():
            self.cancel = async_track_time_interval(
                self.hass, self.tick, timedelta(seconds=30)
            )
        elif not active and self.cancel:
            self.cancel()
            self.cancel = None

    async def save(self) -> None:
        assert self.rules is not None
        await self.store.async_save(self.rules)

    def peer(self, sensor: er.RegistryEntry, role: str) -> State | None:
        domain = "device_tracker" if role == "tracker" else "sensor"
        peer = _watch_peer(er.async_get(self.hass), sensor, domain, role)
        return (
            self.hass.states.get(peer.entity_id) if peer and not peer.disabled else None
        )

    async def tick(self, utc_now: datetime) -> None:
        """Advance at most one stage per watch, including after a restart."""
        now = dt_util.as_local(utc_now)
        for sensor in async_xplora_message_entries(self.hass):
            async with self.lock:
                rule = (self.rules or {}).get(sensor.id, {})
                check = rule.get("check", {})
                if self.stopped.is_set() or not check.get("enabled") or sensor.disabled:
                    continue
                await self.advance(sensor, rule, check, now)

    async def advance(
        self,
        sensor: er.RegistryEntry,
        rule: dict[str, Any],
        check: dict[str, Any],
        now: datetime,
    ) -> None:
        trip = rule.get("trip", {})
        today = now.date().isoformat()
        stage = trip.get("stage")
        tracker = self.peer(sensor, "tracker")
        home = tracker is not None and tracker.state == "home"
        # A tracker restored directly to home emits no away-to-home transition.
        if stage in ("asked", "late") and home:
            await self.finish(sensor, rule, now, pressed=False)
            return
        if stage in ("done", "late"):
            if trip["day"] == today:
                return
            trip = {}
            stage = None
        due = trip.get("due") if stage else _deadline(self.hass, check, now)
        if due is None:
            return
        if now.timestamp() < due:
            # Keep today's scheduled check if the buffer runs past local midnight.
            if (
                not stage
                and now.timestamp() >= due - check["buffer"] * 60
                and datetime.fromtimestamp(due, now.tzinfo).date() > now.date()
            ):
                rule["trip"] = {"day": today, "stage": "buffer", "due": due}
                await self.save()
            return
        if home:
            await self.finish(sensor, rule, now, pressed=False)
            return
        strings = await _check_strings(self.hass, self.hass.config.language)
        if stage in ("asked", "outside"):
            rule["trip"] = {"day": trip["day"], "stage": "late"}
            await self.notice(sensor, rule, strings, "late", now)
            return
        rule["trip"] = {
            "day": trip.get("day", today),
            "stage": "asked",
            "due": now.timestamp() + check["delay"] * 60,
        }
        await self.save()
        try:
            await _async_send_text(
                self.hass,
                sensor.entity_id,
                check["question"] or strings["default_question"],
                Context(),
            )
        except (HomeAssistantError, TimeoutError):
            _LOGGER.warning("Could not deliver the Xplora arrival question")

    async def depart(
        self, sensor: er.RegistryEntry, text: str, timestamp_ms: int
    ) -> bool:
        async with self.lock:
            rule = await self.load(sensor)
            check = rule.get("check", {})
            if not check.get("enabled") or self.stopped.is_set():
                return False
            strings = await _check_strings(self.hass, self.hass.config.language)
            phrase = check["phrase"] or strings["default_phrase"]
            if text.strip().rstrip(".!").casefold() != phrase.rstrip(".!").casefold():
                return False
            now = dt_util.as_local(dt_util.utc_from_timestamp(timestamp_ms / 1000))
            due = _deadline(self.hass, check, now)
            outside = due is None or due < now.timestamp()
            travel = check["travel"]
            if outside:
                due = now.timestamp() + check["limit"] * 60
            elif travel:
                due = now.timestamp() + (travel + check["buffer"]) * 60
            rule["trip"] = {
                "day": now.date().isoformat(),
                "due": due,
                "stage": "outside" if outside else "away",
            }
            await self.notice(sensor, rule, strings, "away", now)
            if check["echo"] and not outside and not self.quiet():
                self.entry.async_create_task(
                    self.hass, self.announce_trip(sensor, rule, strings["spoken"])
                )
            return True

    async def announce_trip(
        self, sensor: er.RegistryEntry, rule: dict[str, Any], template: str
    ) -> None:
        async with self.playing:
            if rule.get("trip", {}).get("stage") == "away" and any(
                p.state == "home" for p in self.hass.states.async_all("person")
            ):
                text = template.format(
                    watch=async_xplora_thread_name(self.hass, sensor)
                )
                await self.play({"player": rule["check"]["echo"], "text": text})

    async def finish(
        self,
        sensor: er.RegistryEntry,
        rule: dict[str, Any],
        now: datetime,
        *,
        pressed: bool,
    ) -> bool:
        check = rule.get("check", {})
        if not check.get("enabled"):
            return False
        trip = rule.get("trip", {})
        today = now.date().isoformat()
        stage = trip.get("stage")
        if stage == "done" and trip["day"] == today:
            return False
        if stage == "done":
            stage = None
        if not stage and _deadline(self.hass, check, now) is None:
            return False
        day = trip["day"] if stage else today
        rule["trip"] = {"day": day, "stage": "done"}
        if stage == "late" or not pressed:
            strings = await _check_strings(self.hass, self.hass.config.language)
            await self.notice(
                sensor, rule, strings, "clear" if stage == "late" else "home", now
            )
            return True
        await self.save()
        return False

    def details(
        self, sensor: er.RegistryEntry, user: User, unknown: str
    ) -> dict[str, str]:
        def readable(role: str) -> State | None:
            state = self.peer(sensor, role)
            if state and user.permissions.check_entity(state.entity_id, POLICY_READ):
                return state
            return None

        tracker = readable("tracker")
        battery = readable("battery")
        update = readable("last_update")
        zone = unknown
        if tracker and tracker.state not in ("unknown", STATE_UNAVAILABLE):
            zone = tracker.state
            if zone == "not_home":
                zone = tracker.attributes.get("address") or unknown
        stamp = update or tracker or self.hass.states.get(sensor.entity_id)
        reported = update and update.attributes.get("last_update_time")
        parsed = dt_util.parse_datetime(reported) if isinstance(reported, str) else None
        when = (
            parsed
            if parsed and parsed.tzinfo
            else stamp.last_updated
            if stamp
            else None
        )
        return {
            "zone": zone,
            "battery": f"{battery.state} %"
            if battery and battery.state.isnumeric()
            else unknown,
            "time": dt_util.as_local(when).strftime("%d.%m. %H:%M")
            if when
            else unknown,
        }

    async def notice(
        self,
        sensor: er.RegistryEntry,
        rule: dict[str, Any],
        strings: dict[str, str],
        kind: str,
        now: datetime,
    ) -> None:
        check = rule["check"]
        watch = async_xplora_thread_name(self.hass, sensor)
        phones = (
            xplora_phone_registrations(
                self.hass, self.options.get(CONF_XPLORA_NOTIFY_TARGETS) or []
            )
            if self.options.get(CONF_XPLORA_NOTIFY)
            else {}
        )
        notes = rule.setdefault("notes", [])
        recipients: dict[str, str] = {}
        for uid in check["parents"]:
            user = await self.hass.auth.async_get_user(uid)
            if (
                not user
                or not user.is_active
                or not _can_access(self.hass, user, sensor, POLICY_READ)
            ):
                continue
            fields = {"time": now.strftime("%H:%M")}
            if kind == "late":
                fields = self.details(sensor, user, strings["unknown"])
            message = strings[kind].format(watch=watch, **fields)
            if kind == "away" and check["travel"]:
                eta = dt_util.utc_from_timestamp(now.timestamp() + check["travel"] * 60)
                message += " " + strings["eta"].format(
                    time=dt_util.as_local(eta).strftime("%H:%M")
                )
            notes.append(
                {
                    "uid": uid,
                    "text": message,
                    "timestamp_ms": int(now.timestamp() * 1000),
                    "notice": True,
                    "call": kind == "late",
                    "outgoing": False,
                }
            )
            recipients[uid] = message
        del notes[:-20]
        # Commit stage and local chat together before any external delivery.
        await self.save()
        async_dispatcher_send(self.hass, _SIGNAL_HISTORY, sensor)
        if not phones:
            return
        if self.options.get(CONF_ANONYMIZE_NOTIFICATIONS):
            translations = await async_get_translations(
                self.hass, self.hass.config.language, "common", [DOMAIN]
            )
            generic = translations[f"component.{DOMAIN}.common.xplora_notify_generic"]
            recipients = dict.fromkeys(recipients, generic)
        path = await async_card_path(self.hass) or CARD_DASHBOARD_PATH
        query = urlencode({"ca_tab": "xplora", "ca_xplora_watch": sensor.id})
        link = f"{path}?{query}"
        for webhook, phone in phones.items():
            if content := recipients.get(phone.data.get("user_id", "")):
                await async_send_xplora_push(
                    self.hass,
                    webhook,
                    phone,
                    content,
                    {"url": link, "clickAction": link},
                )

    async def trigger(
        self, sensor: er.RegistryEntry, *, pressed: bool = False
    ) -> tuple[bool, bool]:
        """Return whether playback and a separate parent notice handled the signal."""
        async with self.lock:
            rule = await self.load(sensor)
            notified = await self.finish(sensor, rule, dt_util.now(), pressed=pressed)
            if not rule["enabled"] or self.quiet():
                return notified, notified
            if monotonic() - self.last.get(sensor.id, -300) < 120:
                return True, notified
            self.last[sensor.id] = monotonic()
            self.entry.async_create_task(
                self.hass, self.deliver(sensor, rule), "xplora_arrival"
            )
            return True, notified

    async def deliver(self, sensor: er.RegistryEntry, rule: dict[str, Any]) -> None:
        async with self.playing:
            if self.quiet() or not rule["enabled"]:
                return
            strings = await async_get_translations(
                self.hass, self.hass.config.language, "common", [DOMAIN]
            )
            prefix = f"component.{DOMAIN}.common.xplora_arrival_"
            watch = async_xplora_thread_name(self.hass, sensor)
            hello = strings[prefix + "hello"].format(watch=watch)
            greeted = False
            success = True
            attempted = False
            for item in list(rule["items"]):
                if self.quiet() or not rule["enabled"]:
                    return
                if item not in rule["items"] or not _matches(
                    self.hass, item, dt_util.now()
                ):
                    continue
                attempted = True
                if not greeted:
                    echo = item["player"]
                    if not item["text"] and (
                        echos := self.options.get(CONF_ANNOUNCE_ECHOS)
                    ):
                        echo = echo if echo in echos else echos[0]
                    greeted = await self.play({"player": echo, "text": hello})
                if self.quiet() or not rule["enabled"]:
                    return
                if item not in rule["items"] or not _matches(
                    self.hass, item, dt_util.now()
                ):
                    success = False
                    continue
                if not await self.play(item):
                    success = False
                elif not item["repeat"]:
                    async with self.lock:
                        if item in rule["items"]:
                            rule["items"].remove(item)
                            assert self.rules is not None
                            await self.store.async_save(self.rules)
            if attempted and not self.quiet() and self.options.get(CONF_XPLORA_NOTIFY):
                status = "played" if success and greeted else "failed"
                message = strings[prefix + status].format(watch=watch)
                if self.options.get(CONF_ANONYMIZE_NOTIFICATIONS):
                    message = strings[
                        f"component.{DOMAIN}.common.xplora_notify_generic"
                    ]
                targets = xplora_phone_registrations(
                    self.hass, self.options.get(CONF_XPLORA_NOTIFY_TARGETS) or []
                )
                for webhook, phone in targets.items():
                    uid = phone.data.get("user_id")
                    user = await self.hass.auth.async_get_user(uid) if uid else None
                    if (
                        user
                        and user.is_active
                        and _can_access(self.hass, user, sensor, POLICY_READ)
                    ):
                        await async_send_xplora_push(
                            self.hass, webhook, phone, message, {}
                        )

    async def play(self, item: dict[str, Any]) -> bool:
        player = item["player"]
        sent = False

        async def playback() -> None:
            nonlocal sent
            state = self.hass.states.get(player)
            if (
                self.quiet()
                or not state
                or state.state in ("unknown", STATE_UNAVAILABLE)
                or state.attributes.get("is_volume_muted")
                or state.attributes.get("do_not_disturb")
                or state.attributes.get("dnd_state")
            ):
                return
            if item["text"]:
                async with asyncio.timeout(8):
                    sent = bool(
                        await async_announce(
                            self.hass, [player], item["text"], private_message=True
                        )
                    )
                duration = 2 + len(item["text"]) / 12
            else:
                pcm = b64decode(item["audio"], validate=True)
                header = struct.pack(
                    "<4sI4s4sIHHIIHH4sI",
                    b"RIFF",
                    len(pcm) + 36,
                    b"WAVE",
                    b"fmt ",
                    16,
                    1,
                    1,
                    16000,
                    32000,
                    2,
                    16,
                    b"data",
                    len(pcm),
                )
                key = uuid4().hex
                url = f"{get_url(self.hass)}{_AUDIO_PATH}/{key}.wav"
                fetched = asyncio.Event()
                self.clips[key] = (header + pcm, fetched)
                try:
                    async with asyncio.timeout(15):
                        await self.hass.services.async_call(
                            "media_player",
                            "play_media",
                            {
                                "entity_id": player,
                                "media_content_type": "music",
                                "media_content_id": url,
                            },
                            blocking=True,
                        )
                        await fetched.wait()
                    sent = not self.stopped.is_set()
                finally:
                    self.clips.pop(key, None)
                duration = 1 + len(pcm) / 32000
            if sent:
                try:
                    async with asyncio.timeout(duration):
                        await self.stopped.wait()
                except TimeoutError:
                    pass  # Allow the speaker to finish before the next item.

        try:
            if self.scheduled:
                await self.scheduled.async_play_arrival(player, playback)
            else:
                await playback()
        except Exception as err:  # noqa: BLE001 - never expose service data
            _LOGGER.warning("Arrival playback failed (%s)", type(err).__name__)
        return sent


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/xplora/arrivals",
        vol.Required("entity_id"): cv.entity_id,
        vol.Optional("action", default="list"): vol.In(
            ("list", "enable", "disable", "add", "delete", "up", "down",
             "test", "check")
        ),
        vol.Optional("check"): _CHECK,
        vol.Optional("language"): vol.In(["de", "en"]),
        vol.Optional("item"): _ITEM,
        vol.Optional("key"): str,
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
async def ws_arrivals(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Manage a watch by registry ID without returning stored audio."""
    manager: _Arrivals | None = hass.data.get(_ARRIVALS)
    sensor = er.async_get(hass).async_get(msg["entity_id"])
    if (
        not manager
        or not sensor
        or not _is_message_entry(sensor)
        or not sensor.device_id
    ):
        connection.send_error(msg["id"], "not_found", "xplora_thread_unavailable")
        return
    action = msg["action"]
    parents = {
        user.id: user.name or user.id
        for user in await hass.auth.async_get_users()
        if user.is_active and not user.system_generated
        and _can_access(hass, user, sensor, POLICY_READ)
    }
    language = msg.get("language", hass.config.language)
    labels = await _check_strings(hass, language)
    async with manager.lock:
        rule = await manager.load(sensor)
        items = rule["items"]
        item = next((i for i in items if i["key"] == msg.get("key")), None)
        try:
            if action == "check":
                check = msg["check"]
                if check["holidays"] and not check["region"]:
                    raise ValueError
                if check["enabled"] and (
                    len(set(check["parents"]) & parents.keys()) != 2
                    or _ARRIVED.fullmatch(check["phrase"])
                ):
                    raise ValueError
                if check["parents"] != rule.get("check", {}).get("parents"):
                    rule.pop("notes", None)
                if not check["enabled"]:
                    rule.pop("notes", None)
                buffered = rule.get("trip", {}).get("stage") == "buffer"
                if not check["enabled"] or buffered:
                    rule.pop("trip", None)
                rule["check"] = check
                manager.schedule()
            elif action == "add":
                item = msg["item"]
                item["text"] = item["text"].strip()
                if len(items) >= 20 or bool(item["text"]) == bool(item["audio"]):
                    raise ValueError
                if item["audio"]:
                    pcm = b64decode(item["audio"], validate=True)
                    if not pcm or len(pcm) % 2:
                        raise ValueError
                if item["expires"]:
                    item["expires"] = date.fromisoformat(item["expires"]).isoformat()
                items.append(dict(item, key=uuid4().hex))
            elif action in ("enable", "disable"):
                rule["enabled"] = action == "enable"
            elif action != "list":
                if not item:
                    raise ValueError
                index = items.index(item)
                if action == "delete":
                    items.pop(index)
                elif action in ("up", "down"):
                    target = max(0, index + (-1 if action == "up" else 1))
                    items.insert(target, items.pop(index))
        except (ValueError, KeyError):
            connection.send_error(msg["id"], "invalid_format", "invalid_arrival")
            return
        if action not in ("list", "test"):
            assert manager.rules is not None
            await manager.store.async_save(manager.rules)
    if action == "check":
        async_dispatcher_send(hass, _SIGNAL_HISTORY, sensor)
    if action == "test":
        async with manager.playing:
            if item is None or item not in items or not await manager.play(item):
                connection.send_error(msg["id"], "unavailable", "arrival_failed")
                return
    connection.send_result(
        msg["id"],
        {
            "enabled": rule["enabled"],
            "check": rule.get("check"),
            "parents": parents,
            "regions": _STATES,
            "labels": labels,
            "items": [{k: v for k, v in i.items() if k != "audio"} for i in items],
        },
    )
