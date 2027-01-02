"""ChatAssistant WebSocket handlers: calls."""

from __future__ import annotations

import asyncio
import base64
import binascii
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from hashlib import sha256
import json
import logging
import re
import time
from typing import TYPE_CHECKING, Any
import uuid

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.auth.models import TOKEN_TYPE_NORMAL
from homeassistant.auth.permissions.const import POLICY_CONTROL, POLICY_READ
from homeassistant.components.websocket_api import decorators as ws_decorators
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.components.websocket_api.const import WebSocketCommandHandler
from homeassistant.components.websocket_api.messages import event_message
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, Unauthorized
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.recorder import DATA_INSTANCE, session_scope
from homeassistant.util import dt as dt_util

from .. import camera_talk, door_audio, door_dialog, door_translate
from ..access import CALLS, get_access
from ..addresses import async_my_addresses
from ..call_media import CALL_MEDIA_KINDS, MEDIA_ID_RE, find_media
from ..const import (
    CAM_KEEP_MAX,
    CAMERA_STREAM_NAME_PATTERN,
    CONF_CAMERAS,
    CONF_DOORBELL_PROFILES,
    CONF_SNAPSHOT_RETENTION_DAYS,
    DEFAULT_SNAPSHOT_RETENTION_DAYS,
    DOMAIN,
    MODE_AUDIO,
    MODE_VIDEO,
    REMOTE_STATION_PREFIX,
    SNAPSHOT_MAX_BYTES,
    STATUS_CONNECTED,
)
from ..door_flow import vocabulary
from ..doorbell import (
    ADAPTER_EUFY,
    EVENT_DOORBELL,
    DoorbellManager,
    DoorbellProfile,
    DoorVisit,
    migrate_legacy_doorbell,
)
from ..friend_conference import GUEST_CONF_PREFIX, is_virtual
from ..notify_channels import xplora_phone_registrations
from ..privacy import redact_sensitive_text
from ..runtime_data import get_runtime_data
from ..session_manager import SessionManager
from ..snapshots import (
    delete_snapshot,
    door_snapshot_url,
    list_cam_and_door_files,
    read_snapshot_bytes,
    save_cam_snapshot,
    save_snapshot,
    snapshot_path,
    snapshot_url,
)
from ..speech import voice_options
from ..texts import home_text
from ..versioning import clean_chat_meta, clean_version, own_version_info
from .common import _get_manager, _require_station

_LOGGER = logging.getLogger(__name__)


def _screen_share_settings(
    hass: HomeAssistant, connection: ActiveConnection
) -> dict[str, Any]:
    """Resolve permissions for this connection without exposing the user list."""
    entry = next(iter(hass.config_entries.async_entries(DOMAIN)), None)
    settings = entry.options.get("screen_share", {}) if entry else {}
    access = settings.get("access", "all")
    user = connection.user
    allowed = (
        user is not None
        and get_access(hass).allows(user.id, CALLS)
        and (
            access == "all"
            or (access == "admins" and user.is_admin)
            or (access == "selected" and user.id in settings.get("users", []))
        )
    )
    local = settings.get("local", True)
    external = settings.get("external", True)
    return {
        "enabled": local or external,
        "local": allowed and local,
        "external": allowed and external,
        "quality": settings.get("quality", "sharp"),
        "audio": allowed and settings.get("audio", False),
    }


def _send_screen_share_settings(
    hass: HomeAssistant, manager: SessionManager, station_id: str
) -> None:
    station = manager.get_station(station_id)
    if station and station.connection and station.subscription_id is not None:
        manager.send_to_station(
            station_id,
            {
                "event_type": "screen_share_updated",
                "screen_share": _screen_share_settings(hass, station.connection),
            },
        )


def refresh_screen_share_settings(hass: HomeAssistant, manager: SessionManager) -> None:
    """Refresh each connected card's own permissions before reloading."""
    for station_id in manager._local_ids():
        _send_screen_share_settings(hass, manager, station_id)


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/screen_share",
        vol.Required("station_id"): str,
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_screen_share(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Authorize a share against the active call before replacing media tracks."""
    station = _get_manager(hass).get_station(msg["station_id"])
    assert station is not None  # Checked by _require_station.
    settings = _screen_share_settings(hass, connection)
    if station.conference_id:
        # A local mesh may include guests. Keep separate grants for each peer.
        if station.conference_id.startswith(GUEST_CONF_PREFIX):
            settings["local"] = False
    elif station.status == STATUS_CONNECTED and station.current_peer_id:
        peer = station.current_peer_id
        external = is_virtual(peer) or peer.startswith(
            (REMOTE_STATION_PREFIX, "friend_", "guest_")
        )
        settings["local" if external else "external"] = False
    else:
        settings["local"] = settings["external"] = False
    if not (settings["local"] or settings["external"]):
        connection.send_error(msg["id"], "unauthorized", "Unauthorized")
        return
    connection.send_result(msg["id"], settings)


def _device_login(hass: HomeAssistant, connection: ActiveConnection) -> str | None:
    """Identify one app or browser login. Long-lived tokens may be shared."""
    token_id = connection.refresh_token_id
    token = hass.auth.async_get_refresh_token(token_id) if token_id else None
    if token is None or token.token_type != TOKEN_TYPE_NORMAL:
        return None
    return sha256(token.id.encode()).hexdigest()[:32]


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/register",
        vol.Required("station_id"): vol.All(str, vol.Length(min=1, max=64)),
        vol.Required("name"): vol.All(str, vol.Length(max=200)),
        vol.Optional("passive", default=False): bool,
        vol.Optional("dnd", default=False): cv.boolean,
        vol.Optional("resume", default=False): cv.boolean,
        vol.Optional("public_key"): dict,
        vol.Optional("version"): vol.All(str, vol.Length(max=40)),
        vol.Optional("protocol"): vol.All(int, vol.Range(min=1, max=9999)),
        # The card can switch to the id this device already had
        vol.Optional("adopt", default=False): bool,
    }
)
@ws_decorators.async_response
async def ws_register_station(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Register a client station with ChatAssistant."""
    manager = _get_manager(hass)
    station_id = msg["station_id"]
    name = msg["name"].strip()[:64] or station_id
    existing = manager.get_station(station_id)
    if (
        station_id == "all"
        or station_id.startswith(REMOTE_STATION_PREFIX)
        or (existing is not None and existing.is_remote)
    ):
        # Reserved for ring-all and the paired remote Home Assistant
        connection.send_error(msg["id"], "invalid_station", "Reserved station id")
        return

    if msg["passive"]:
        if manager.stations.auto_register:
            manager.stations.register_passive(station_id, name, connection, msg["id"])
        connection.send_result(msg["id"], {"success": manager.stations.auto_register})
        return

    user = connection.user
    public_key = msg.get("public_key")
    if public_key is not None and (
        public_key.get("kty") != "EC"
        or public_key.get("crv") != "P-256"
        or not isinstance(public_key.get("x"), str)
        or not isinstance(public_key.get("y"), str)
        or len(public_key.get("x", "")) != 43
        or len(public_key.get("y", "")) != 43
        or not public_key["x"].replace("-", "").replace("_", "").isalnum()
        or not public_key["y"].replace("-", "").replace("_", "").isalnum()
    ):
        connection.send_error(
            msg["id"], "invalid_public_key", "Invalid station encryption key"
        )
        return
    login = _device_login(hass, connection)
    if (
        msg["adopt"]
        and login
        and not msg["resume"]
        and (twin := manager.stations.adopt_station(station_id, login))
    ):
        connection.send_result(msg["id"], {"success": True, "adopt": twin})
        return
    registered = manager.register_station(
        station_id,
        name,
        connection,
        dnd=msg["dnd"],
        user_name=user.name if user is not None else None,
        user_id=user.id if user is not None else None,
        public_key={
            "kty": "EC",
            "crv": "P-256",
            "x": public_key["x"],
            "y": public_key["y"],
        }
        if public_key is not None
        else None,
        resume=bool(msg.get("resume", False)),
        version=clean_version(msg.get("version")),
        protocol=msg.get("protocol"),
        login=login,
    )

    @callback
    def on_disconnect() -> None:
        manager.unregister_station(station_id, connection)

    # Callbacks in connection.subscriptions run when the connection closes
    connection.subscriptions[msg["id"]] = on_disconnect
    connection.send_result(
        msg["id"],
        {
            "success": True,
            "station_id": station_id,
            "my_label": registered.label,
            "in_call": bool(registered.current_peer_id or registered.conference_id),
            "manual_name": manager.quiet.manual_name(station_id),
            "stations": manager.list_stations(user.id if user is not None else None),
            "my_nabu_url": manager.get_my_nabu_url()
            if (user is not None and user.is_admin)
            else "",
            "remote_enabled": manager.remote_enabled,
            "remote_name": manager.remote_name,
            "remote_provider": manager.remote_provider,
            **manager.access.card_state(user.id if user is not None else None),
            "screen_share": _screen_share_settings(hass, connection),
            # The card compares itself with the integration (v2.49.0)
            "integration": own_version_info(manager.version),
            "hub_presence": manager.presence.hub(),
            "hub_presence_until": manager.presence.hub_until_ts(),
            "auto_snapshot_on_call": manager.auto_snapshot_on_call,
            "ice_privacy_mode": manager.ice_privacy_mode,
            "anonymize_notifications": manager.anonymize_notifications,
            "messenger_send_read_receipts": manager.messenger_send_read_receipts,
            "mutes": manager.user_mutes.list_for(user.id if user is not None else None),
        },
    )


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/rename",
        vol.Optional("manual", default=True): bool,
        vol.Required("station_id"): cv.string,
        vol.Required("name"): vol.All(str, vol.Length(max=200)),
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_rename_station(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Rename a station without registering it again (keeps its events)."""
    name = msg["name"].strip()[:64]
    if not name:
        connection.send_error(msg["id"], "invalid_name", "Name must not be empty")
        return
    manager = _get_manager(hass)
    success = manager.rename_station(msg["station_id"], name, manual=msg["manual"])
    if success:
        await manager.quiet.async_flush()
    connection.send_result(msg["id"], {"success": success, "name": name})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/subscribe_events",
        vol.Required("station_id"): str,
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_subscribe_events(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Subscribe a station to real-time events (calls, chat, signaling)."""
    manager = _get_manager(hass)
    station_id = msg["station_id"]
    sub_id = msg["id"]
    manager.set_station_subscription(station_id, sub_id)

    @callback
    def on_unsubscribe() -> None:
        """The card went away (view left, dashboard closed): station offline."""
        station = manager.get_station(station_id)
        if station is not None and station.subscription_id == sub_id:
            manager.unregister_station(station_id, connection)

    connection.subscriptions[sub_id] = on_unsubscribe
    connection.send_result(sub_id)
    # Options may have changed between registration and subscription.
    manager.access.send_state(station_id)
    _send_screen_share_settings(hass, manager, station_id)
    for doorbell in manager.doorbell_payloads(station_id):
        manager.send_to_station(station_id, doorbell)
    manager.door_signs.replay(station_id)


def _camera_profiles(
    manager: SessionManager, connection: ActiveConnection, station_id: str
) -> list[DoorbellProfile]:
    can_read = connection.user.permissions.check_entity
    return [
        profile
        for profile in manager.doorbells.profiles
        if profile.enabled
        and (not profile.target_stations or station_id in profile.target_stations)
        and can_read(profile.camera_entity, POLICY_READ)
    ]


def _camera_stream_name(stream: str) -> str:
    # Older doorbell profiles can contain URLs. Only local stream names belong
    # in the camera inventory, which is also available to non-admin users.
    return stream if re.fullmatch(CAMERA_STREAM_NAME_PATTERN, stream) else ""


def _talkback(profile: DoorbellProfile) -> bool:
    settings = profile.assistant
    return profile.adapter == ADAPTER_EUFY and bool(
        settings.get("url") and settings.get("serial")
    )


async def _replies(hass: HomeAssistant, profile: DoorbellProfile) -> list[str]:
    """Use the profile's translated phone replies, except conditional delivery."""
    settings = profile.assistant
    if not settings.get("pipeline"):
        return []
    try:
        pipeline = door_dialog.get_pipeline(hass, settings["pipeline"])
        if not pipeline.tts_engine or not pipeline.tts_language:
            return []
        language = "en" if pipeline.language.startswith("en") else "de"
        configured = settings.get("replies", {}).get(language, [])
        words = await vocabulary(hass, language)
        return [
            configured[i] if i < len(configured) else words[f"reply_{key}"]
            for i, key in enumerate(door_dialog.REPLIES)
            if key != "leave"
        ]
    except (HomeAssistantError, KeyError, ValueError) as err:
        _LOGGER.debug(
            "Door replies unavailable (%s)", redact_sensitive_text(type(err).__name__)
        )
        return []


class _EufyVisit(DoorVisit):
    """One local admin sends microphone packets or a fixed profile reply."""

    packets: asyncio.Queue[bytes]

    def relay(self, key: object, pcm: str) -> bool:
        if key != self.speaker or len(pcm) > 8192:
            return False
        try:
            packet = base64.b64decode(pcm, validate=True)
        except ValueError:
            return False
        if len(packet) != 4096 or self.packets.full():
            return False
        self.packets.put_nowait(packet)
        return True

    def on_air(self) -> None:
        self.phase = "intercom"
        self.speaker = self.peer
        self.publish()

    async def stream(self, reply: str, previous: asyncio.Task[None] | None) -> None:
        settings = self.profile.assistant
        try:
            if previous:
                # The autonomous dialog owns the device until its cleanup finishes.
                await asyncio.shield(asyncio.gather(previous, return_exceptions=True))
            data = None
            if reply:
                pipeline = door_dialog.get_pipeline(self.hass, settings["pipeline"])
                if pipeline.tts_engine is None or pipeline.tts_language is None:
                    raise ValueError
                speaker = door_dialog.get_speaker(self.hass, pipeline.tts_engine)
                options = voice_options(speaker, pipeline.tts_voice)
                async with asyncio.timeout(10):
                    _, data = await speaker.async_get_tts_audio(
                        reply, pipeline.tts_language, options
                    )
                if not data:
                    raise ValueError
            if self.manager.visit is not self:
                return
            async with door_audio.open_audio(self.hass, settings) as audio:
                if self.manager.visit is not self:
                    return
                if data is not None:
                    await audio.play(data, lambda: None)
                else:
                    await audio.live(self.packets, self.on_air)
        except Exception as err:  # noqa: BLE001 - contain provider errors
            _LOGGER.warning(
                "Door talkback failed (%s)", redact_sensitive_text(type(err).__name__)
            )
            self.stop("failed")
        finally:
            self.stop()


def _take_over(
    doors: DoorbellManager, profile: DoorbellProfile
) -> tuple[bool, asyncio.Task[None] | None]:
    """End the assistant at this door. Its task still has to release the device."""
    active = doors.visit
    if active is None:
        return True, None
    if active.profile is not profile or active.phase not in ("autonomous", "ready"):
        return False, None
    previous = active.task
    active.stop("accepted")
    return True, previous


async def _prepare_talkback(
    manager: SessionManager,
    connection: ActiveConnection,
    msg: dict[str, Any],
    profile: DoorbellProfile,
) -> None:
    if not connection.user.is_admin or not _talkback(profile):
        raise Unauthorized
    reply = ""
    if msg["talkback"] == "quick":
        replies = await _replies(manager.hass, profile)
        index = msg.get("index", -1)
        station = manager.get_station(msg["station_id"])
        if (
            not 0 <= index < len(replies)
            or not station
            or station.connection is not connection
            or not any(p is profile for p in manager.doorbells.profiles)
        ):
            connection.send_error(msg["id"], "invalid_visit", "Invalid visit")
            return
        reply = replies[index]

    doors = manager.doorbells
    free, previous = _take_over(doors, profile)
    if not free:
        connection.send_error(msg["id"], "invalid_visit", "Invalid visit")
        return

    visit = doors.visit = _EufyVisit(doors, profile, uuid.uuid4().hex)
    visit.auto.cancel()
    visit.packets = asyncio.Queue(maxsize=8)
    visit.phase = "connecting"
    # Restrict the existing door_visit relay to this subscription. The Eufy
    # transport replaces the receiving station and consumes the PCM directly.
    visit.live_station = msg["station_id"]
    visit.targets = [msg["station_id"]]
    visit.peer = (connection, msg["station_id"])
    visit.watchers[visit.peer] = lambda data: connection.send_message(
        event_message(msg["id"], data)
    )
    connection.subscriptions[msg["id"]] = visit.stop
    connection.send_result(msg["id"])
    visit.publish()
    visit.task = doors.hass.async_create_background_task(
        visit.stream(reply, previous), "Eufy talkback", eager_start=False
    )
    doors.dialog_tasks.add(visit.task)
    visit.task.add_done_callback(doors.dialog_tasks.discard)


async def live_door_station(
    manager: SessionManager, connection: ActiveConnection, station_id: str
) -> str:
    """Only the opted-in, connected door station can play live speech."""
    doors = manager.doorbells
    if not connection.user.is_admin or not doors.pipeline:
        return ""
    settings = await doors.settings.async_load() or {}
    target = str(settings.get("auto_station") or "")
    station = manager.get_station(target)
    if (
        settings.get("enabled")
        and target != station_id
        and station
        and not station.is_remote
        and station.connection
        and station.connection.user.is_admin
        and station.subscription_id is not None
    ):
        return target
    return ""


def _camera_speaker(
    hass: HomeAssistant, connection: ActiveConnection, camera: dict[str, str]
) -> camera_talk.Speaker | None:
    """Speaking needs control of the camera, not only its picture."""
    speaker = camera_talk.find_speaker(hass, camera)
    allowed = connection.user.permissions.check_entity
    if (
        speaker
        and allowed(speaker.entity_id, POLICY_CONTROL)
        and allowed(camera["camera_entity"], POLICY_CONTROL)
    ):
        return speaker
    return None


@ws_decorators.websocket_command(
    {vol.Required("type"): "chatassistant/cameras", vol.Required("station_id"): str}
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_cameras(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """List cameras available to the authenticated station."""
    manager = _get_manager(hass)
    can_access = connection.user.permissions.check_entity
    target = await live_door_station(manager, connection, msg["station_id"])
    profiles = _camera_profiles(manager, connection, msg["station_id"])
    visible = {p.id for p in profiles}
    active = {p.id for p in manager.doorbells.profiles if p.enabled}
    links = {
        c["camera_entity"]: c for c in manager.cameras if c.get("doorbell_id") in active
    }
    # Keep unrelated legacy profiles intact. When several profiles use one
    # camera, the explicitly selected one owns its tab wherever it is visible.
    chosen = {
        entity: camera["doorbell_id"]
        for entity, camera in links.items()
        if camera["doorbell_id"] in visible
    }
    cameras = [
        {
            "id": profile.id,
            "kind": "doorbell",
            **(
                {
                    "can_talk": True,
                    "talkback": True,
                    "listen": True,
                    "quick": await _replies(hass, profile),
                    **(
                        {"translate": translate}
                        if (translate := door_translate.offer(hass, profile))
                        else {}
                    ),
                }
                if connection.user.is_admin and _talkback(profile)
                else {"can_talk": True}
                if target
                and (not profile.target_stations or target in profile.target_stations)
                else {}
            ),
            "name": profile.name,
            "camera_entity": profile.camera_entity,
            "image_entity": profile.image_entity
            if profile.image_entity and can_access(profile.image_entity, POLICY_READ)
            else "",
            "stream": _camera_stream_name(profile.stream),
            # A device that shows the ring button may hang outside.
            "has_unlock": bool(profile.opener)
            and not profile.card_button
            and can_access(profile.opener, POLICY_CONTROL),
            **({"unlock_lock": True} if profile.unlock_lock else {}),
            **({"unlock_device": True} if profile.unlock_device else {}),
            **({"card_button": True} if profile.card_button else {}),
            "can_picture": True,
            "take_pictures": profile.take_pictures,
            "ring_picture": profile.ring_picture,
        }
        for profile in profiles
        if chosen.get(profile.camera_entity, profile.id) == profile.id
    ]
    for tab in cameras:
        if tab["camera_entity"] in chosen:
            camera = links[tab["camera_entity"]]
            tab["linked_camera"] = True
            if _camera_speaker(hass, connection, camera):
                tab.update(can_talk=True, speech_camera_id=camera["id"])
    for camera in manager.cameras:
        entity_id = camera["camera_entity"]
        if entity_id in links or not can_access(entity_id, POLICY_READ):
            continue
        state = hass.states.get(entity_id)
        speaker = _camera_speaker(hass, connection, camera)
        cameras.append(
            {
                **({"can_talk": True} if speaker else {}),
                "id": camera["id"],
                "kind": "camera",
                "name": camera.get("name") or (state.name if state else entity_id),
                "camera_entity": entity_id,
                "image_entity": "",
                "stream": _camera_stream_name(camera.get("stream", "")),
                "has_unlock": False,
                "can_picture": True,
                "take_pictures": camera.get("take_pictures") is not False,
            }
        )
    connection.send_result(msg["id"], {"cameras": cameras, "can_picture": True})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/camera_talk",
        vol.Required("station_id"): str,
        vol.Required("camera_id"): str,
        vol.Optional("text"): vol.All(
            str, vol.Strip, vol.Length(min=1, max=camera_talk.MAX_TEXT)
        ),
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_camera_talk(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Speak through a camera while the subscription lasts."""
    manager = _get_manager(hass)
    camera = next((c for c in manager.cameras if c["id"] == msg["camera_id"]), None)
    if (
        camera
        and (link := camera.get("doorbell_id"))
        and any(p.id == link and p.enabled for p in manager.doorbells.profiles)
        and not any(
            p.id == link
            for p in _camera_profiles(manager, connection, msg["station_id"])
        )
    ):
        raise Unauthorized
    speaker = camera and _camera_speaker(hass, connection, camera)
    if not camera or not speaker:
        raise Unauthorized
    voice = camera.get("talk_pipeline") or manager.doorbells.pipeline
    # Different stream entities can share one physical speaker.
    key = (speaker.entry.entry_id, speaker.channel)
    if key in manager.camera_talks:
        connection.send_error(msg["id"], "busy", "Somebody already talks here")
        return

    def send(data: dict[str, Any]) -> None:
        if msg["id"] in connection.subscriptions:
            connection.send_message(event_message(msg["id"], data))

    owner = None if "text" in msg else (connection, msg["station_id"], msg["camera_id"])
    talk = camera_talk.CameraTalk(hass, speaker, send, owner)

    async def speak() -> None:
        try:
            audio = None
            if text := msg.get("text"):
                audio = await camera_talk.synthesize(hass, text, voice)
        except Exception as err:  # noqa: BLE001 - contain provider errors
            _LOGGER.warning("Camera speech unavailable (%s)", type(err).__name__)
            send({"phase": "failed"})
            return
        await talk.run(audio)

    task = hass.async_create_background_task(speak(), "Camera talk", eager_start=False)
    manager.camera_talks[key] = (talk, task)

    @callback
    def cancel() -> None:
        if not task.cancelling():
            task.cancel()

    # The client belongs to this loaded Reolink entry, including while TTS runs.
    unsubscribe = speaker.entry.async_on_state_change(cancel)

    @callback
    def finished(done: asyncio.Task[None]) -> None:
        unsubscribe()
        manager.camera_talks.pop(key)
        if done.cancelled():
            send({"phase": "failed"})

    task.add_done_callback(finished)
    connection.subscriptions[msg["id"]] = cancel
    connection.send_result(msg["id"])


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/camera_talk_audio",
        vol.Required("station_id"): str,
        vol.Required("camera_id"): str,
        vol.Required("pcm"): vol.All(str, vol.Length(max=8192)),
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_camera_talk_audio(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Take one microphone packet from the station that opened the talk."""
    owner = (connection, msg["station_id"], msg["camera_id"])
    for talk, task in _get_manager(hass).camera_talks.values():
        if talk.owner == owner and not task.cancelling() and not task.done():
            try:
                pcm = base64.b64decode(msg["pcm"], validate=True)
            except ValueError:
                break
            if len(pcm) != camera_talk.PACKET:
                break
            talk.feed(pcm)
            connection.send_result(msg["id"])
            return
    connection.send_error(msg["id"], "rejected", "No open talk")


def _camera_profile_command(
    command: str,
) -> Callable[[WebSocketCommandHandler], WebSocketCommandHandler]:
    return ws_decorators.websocket_command(
        {
            vol.Required("type"): command,
            vol.Required("station_id"): str,
            vol.Required("profile_id"): str,
        }
    )


def _get_camera_profile(
    manager: SessionManager,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> DoorbellProfile | None:
    for profile in _camera_profiles(manager, connection, msg["station_id"]):
        if profile.id == msg["profile_id"]:
            return profile
    connection.send_error(msg["id"], "not_found", "Camera profile not available")
    return None


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/camera_prepare",
        vol.Required("station_id"): str,
        vol.Required("profile_id"): str,
        vol.Exclusive("talkback", "audio"): vol.In(("live", "quick")),
        vol.Exclusive("listen", "audio"): True,
        vol.Optional("index"): vol.All(int, vol.Range(min=0, max=11)),
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_camera_prepare(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Prepare a doorbell live stream without simulating a ring."""
    manager = _get_manager(hass)
    if (profile := _get_camera_profile(manager, connection, msg)) is None:
        return
    if "listen" in msg:
        if not connection.user.is_admin or not _talkback(profile):
            raise Unauthorized
        door_audio.subscribe_audio(
            hass, connection, msg["id"], profile.assistant, manager.doorbells.listeners
        )
        return
    if "talkback" in msg:
        await _prepare_talkback(manager, connection, msg, profile)
        return
    prepare_entity = profile.prepare_script or profile.camera_entity
    if not connection.user.permissions.check_entity(prepare_entity, POLICY_CONTROL):
        raise Unauthorized
    prepared = await manager.doorbells.async_prepare_camera(
        profile, context=connection.context(msg)
    )
    connection.send_result(msg["id"], {"prepared": prepared})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/door_translate",
        vol.Required("station_id"): str,
        vol.Required("action"): vol.In(
            ("start", "phrase", "text", "audio", "language", "listen")
        ),
        vol.Optional("profile_id"): str,
        vol.Optional("event_id"): str,
        vol.Optional("value", default=""): vol.All(
            str, vol.Length(max=door_translate.MAX_PCM * 4 // 3 + 4)
        ),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_require_station("station_id")
async def ws_door_translate(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Interpret at the door. Ending the subscription ends the conversation."""
    manager = _get_manager(hass)
    doors = manager.doorbells
    action, value = msg["action"], msg["value"]
    if action == "start":
        profile = next(
            (
                p
                for p in _camera_profiles(manager, connection, msg["station_id"])
                if p.id == msg.get("profile_id")
            ),
            None,
        )
        if profile is None or value not in {
            item["code"] for item in door_translate.languages(hass, profile)
        }:
            connection.send_error(msg["id"], "unavailable", "Translation unavailable")
            return
        free, previous = _take_over(doors, profile)
        if not free:
            connection.send_error(msg["id"], "busy", "Somebody already talks here")
            return
        visit = door_translate.Interpreter(doors, profile, uuid.uuid4().hex, value)
        doors.visit = visit
        visit.watchers[(connection, msg["station_id"])] = lambda data: (
            connection.send_message(event_message(msg["id"], data))
        )
        connection.subscriptions[msg["id"]] = visit.stop
        connection.send_result(msg["id"])
        visit.publish()
        visit.task = hass.async_create_background_task(
            visit.converse(previous), "Door translation", eager_start=False
        )
        doors.dialog_tasks.add(visit.task)
        visit.task.add_done_callback(doors.dialog_tasks.discard)
        return
    active = doors.visit
    accepted = False
    if (
        isinstance(active, door_translate.Interpreter)
        and active.event_id == msg.get("event_id")
        and (connection, msg["station_id"]) in active.watchers
    ):
        content: str | bytes = value.strip()
        if action == "audio":
            try:
                content = base64.b64decode(value, validate=True)
            except ValueError:
                content = b""
            accepted = 0 < len(content) <= door_translate.MAX_PCM and (
                len(content) % 2 == 0
            )
        elif action == "text":
            accepted = 0 < len(content) <= door_translate.MAX_TEXT
        else:
            accepted = True
        accepted = accepted and active.order(action, content)
    if accepted:
        connection.send_result(msg["id"])
    else:
        connection.send_error(msg["id"], "rejected", "Not possible right now")


@_camera_profile_command("chatassistant/camera_unlock")
@ws_decorators.async_response
@_require_station("station_id")
async def ws_camera_unlock(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Run only the configured opener as the authenticated user."""
    manager = _get_manager(hass)
    if (profile := _get_camera_profile(manager, connection, msg)) is None:
        return
    if not profile.opener or not connection.user.permissions.check_entity(
        profile.opener, POLICY_CONTROL
    ):
        connection.send_error(msg["id"], "unauthorized", "Unlock unavailable")
        return
    if not manager.doorbells.may_open(profile, msg["station_id"]):
        connection.send_error(msg["id"], "not_ringing", "Only shortly after a ring")
        return
    context = connection.context(msg)
    domain = profile.opener.partition(".")[0]
    try:
        if domain == "switch":
            await manager.doorbells.async_pulse(
                profile, context, connection.subscriptions
            )
        else:
            service = {
                "lock": profile.lock_action,
                "script": "turn_on",
                "button": "press",
                "input_button": "press",
            }[domain]
            await hass.services.async_call(
                domain,
                service,
                {"entity_id": profile.opener},
                blocking=True,
                context=context,
            )
    except Exception as err:  # Provider exceptions may contain private details.
        if (
            isinstance(err, HomeAssistantError)
            and err.translation_key == "opener_off_failed"
        ):
            raise
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="camera_unlock_failed"
        ) from None
    connection.send_result(msg["id"])


@_camera_profile_command("chatassistant/camera_ring")
@ws_decorators.async_response
@_require_station("station_id")
async def ws_camera_ring(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Ring from the button in the card, for every user who may see the camera."""
    manager = _get_manager(hass)
    if (profile := _get_camera_profile(manager, connection, msg)) is None:
        return
    if not profile.card_button:
        connection.send_error(msg["id"], "unauthorized", "Ring button disabled")
        return
    if not manager.doorbells.async_card_ring(profile, msg["station_id"]):
        connection.send_error(msg["id"], "too_soon", "Just rung")
        return
    connection.send_result(msg["id"])


def _camera_history(
    hass: HomeAssistant, profile_id: str, admin: bool = False
) -> list[dict[str, Any]]:
    """Read the most recent logbook events for the profile from Recorder."""
    # Recorder is optional and its SQL dependencies are loaded on demand.
    from sqlalchemy import JSON, cast, select, type_coerce

    from homeassistant.components.recorder.db_schema import (
        EventData,
        Events,
        EventTypes,
    )

    with session_scope(hass=hass, read_only=True) as session:
        # PostgreSQL requires an explicit cast from the Recorder's text column.
        data = (
            cast(EventData.shared_data, JSON)
            if session.get_bind().dialect.name == "postgresql"
            else type_coerce(EventData.shared_data, JSON)
        )
        # Limit the number of rings, not the number of delivery results.
        # Equal timestamps are ordered by event ID, just like the final rows.
        query = (
            select(Events.time_fired_ts, Events.event_id, EventData.shared_data)
            .join(EventData, Events.data_id == EventData.data_id)
            .join(EventTypes, Events.event_type_id == EventTypes.event_type_id)
            .where(
                EventTypes.event_type == EVENT_DOORBELL,
                data["profile_id"].as_string() == profile_id,
                data["action"]
                .as_string()
                .in_(("ring", "test_ring", "push", "messenger")),
            )
            .order_by(Events.time_fired_ts.desc(), Events.event_id.desc())
        )
        rings = session.execute(
            query.where(data["action"].as_string().in_(("ring", "test_ring"))).limit(10)
        ).all()
        if not rings:
            return []
        oldest, first_id, _ = rings[-1]
        query = query.where(
            (Events.time_fired_ts > oldest)
            | ((Events.time_fired_ts == oldest) & (Events.event_id >= first_id))
        )
        events = []
        for timestamp, _, raw in session.execute(query):
            event = json.loads(raw)
            row = {"timestamp": timestamp, "action": event["action"]}
            if isinstance(event.get("ring_id"), str):
                row["ring_id"] = event["ring_id"]
            if event["action"] == "messenger":
                row["results"] = [
                    result if result in ("sent", "duplicate") else "failed"
                    for result in event.get("results", [])
                ]
            elif event["action"] == "push":
                result = event.get("result")
                row["result"] = (
                    result if result in ("sent", "failed", "missing") else None
                )
                row["test"] = bool(event.get("test"))
            else:
                stations = event.get("stations")
                row["stations"] = stations if isinstance(stations, int) else 0
                if (
                    admin
                    and "ring_id" in row
                    and (url := door_snapshot_url(hass, row["ring_id"]))
                ):
                    row["snapshot"] = url
            events.append(row)
        return events


@_camera_profile_command("chatassistant/camera_history")
@ws_decorators.async_response
@_require_station("station_id")
async def ws_camera_history(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Read ring, push and chat outcomes without notification details."""
    if (profile := _get_camera_profile(_get_manager(hass), connection, msg)) is None:
        return
    recorder = hass.data.get(DATA_INSTANCE)
    events = []
    if recorder and await recorder.async_db_ready:
        events = await recorder.async_add_executor_job(
            _camera_history, hass, profile.id, connection.user.is_admin
        )
    connection.send_result(msg["id"], {"events": events})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/call_offer",
        vol.Required("caller_id"): str,
        vol.Required("target_id"): str,
        vol.Required("sdp"): dict,
        vol.Optional("call_mode", default=MODE_VIDEO): vol.In([MODE_VIDEO, MODE_AUDIO]),
    }
)
@ws_decorators.async_response
@_require_station("caller_id")
async def ws_call_offer(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Dispatch a call offer to a target station (local or remote)."""
    manager = _get_manager(hass)
    success, result = manager.initiate_call_offer(
        caller_id=msg["caller_id"],
        callee_id=msg["target_id"],
        call_mode=msg["call_mode"],
        sdp=msg["sdp"],
    )

    if not success:
        connection.send_error(msg["id"], "call_failed", result)
        return

    connection.send_result(msg["id"], {"status": "ringing", "session_id": result})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/call_answer",
        vol.Required("callee_id"): str,
        vol.Required("target_id"): str,
        vol.Required("sdp"): dict,
        vol.Optional("accepted_mode", default=MODE_VIDEO): vol.In(
            [MODE_VIDEO, MODE_AUDIO]
        ),
    }
)
@ws_decorators.async_response
@_require_station("callee_id")
async def ws_call_answer(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Accept an incoming call with SDP answer."""
    manager = _get_manager(hass)
    success = manager.accept_call(
        callee_id=msg["callee_id"],
        caller_id=msg["target_id"],
        accepted_mode=msg["accepted_mode"],
        sdp=msg["sdp"],
    )

    if not success:
        connection.send_error(
            msg["id"], "caller_disconnected", "Caller is no longer available"
        )
        return

    connection.send_result(msg["id"], {"status": "connected"})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/call_reject",
        vol.Required("callee_id"): str,
        vol.Required("target_id"): str,
        vol.Optional("reason", default="declined"): str,
    }
)
@ws_decorators.async_response
@_require_station("callee_id")
async def ws_call_reject(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Reject an incoming call offer."""
    manager = _get_manager(hass)
    manager.reject_call(
        callee_id=msg["callee_id"],
        caller_id=msg["target_id"],
        reason=msg["reason"],
    )
    connection.send_result(msg["id"], {"status": "rejected"})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/ice_candidate",
        vol.Required("sender_id"): str,
        vol.Required("target_id"): str,
        vol.Required("candidate"): dict,
    }
)
@ws_decorators.async_response
@_require_station("sender_id")
async def ws_ice_candidate(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Forward an ICE candidate between peers (local or remote)."""
    manager = _get_manager(hass)
    manager.forward_ice_candidate(
        sender_id=msg["sender_id"],
        target_id=msg["target_id"],
        candidate=msg["candidate"],
    )
    connection.send_result(msg["id"], {"success": True})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/renegotiate",
        vol.Required("sender_id"): str,
        vol.Required("target_id"): str,
        vol.Required("sdp"): dict,
    }
)
@ws_decorators.async_response
@_require_station("sender_id")
async def ws_renegotiate(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Pass an ICE-restart offer/answer to the call partner (v2.59.0)."""
    manager = _get_manager(hass)
    ok = manager.forward_renegotiate(
        sender_id=msg["sender_id"],
        target_id=msg["target_id"],
        sdp=msg["sdp"],
    )
    connection.send_result(msg["id"], {"success": ok})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/call_end",
        vol.Required("sender_id"): str,
        vol.Required("target_id"): str,
    }
)
@ws_decorators.async_response
@_require_station("sender_id")
async def ws_call_end(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Terminate an active call session."""
    manager = _get_manager(hass)
    manager.end_call(msg["sender_id"], reason="hangup")
    connection.send_result(msg["id"], {"status": "ended"})


@ws_decorators.websocket_command({vol.Required("type"): "chatassistant/ice_servers"})
@callback
def ws_ice_servers(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Fresh STUN/TURN list; relay credentials expire (v2.34.1)."""
    user_id = connection.user.id if connection.user else None
    connection.send_result(
        msg["id"], {"ice_servers": _get_manager(hass).get_ice_servers(user_id)}
    )


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/chat_keys",
        vol.Required("sender_id"): str,
        vol.Required("target_id"): str,
    }
)
@ws_decorators.async_response
@_require_station("sender_id")
async def ws_chat_keys(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return public recipient keys for an authorized direct chat."""
    keys = await _get_manager(hass).async_direct_chat_keys(
        msg["sender_id"], msg["target_id"]
    )
    if not keys:
        connection.send_error(
            msg["id"],
            "chat_target_unavailable",
            "The chat partner has no available encryption key",
        )
        return
    own_keys = _get_manager(hass).own_chat_keys(msg["sender_id"])
    connection.send_result(msg["id"], {"keys": keys, "own_keys": own_keys})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/direct_chat_history",
        vol.Required("station_id"): str,
        vol.Required("thread_id"): vol.All(str, vol.Length(min=1, max=128)),
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_direct_chat_history(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return HA-stored direct chat history and E2EE status for one thread."""
    manager = _get_manager(hass)
    owner_key = manager.owner_key_for_station(msg["station_id"])
    thread = await manager.direct_chats.async_get_thread(owner_key, msg["thread_id"])
    connection.send_result(
        msg["id"],
        {
            "enabled": manager.direct_chat_history,
            "e2ee_enabled": thread["e2ee_enabled"],
            "e2ee_default": manager.direct_chat_e2ee_default,
            "pin": thread["pin"] if manager.direct_chat_history else None,
            "messages": thread["messages"] if manager.direct_chat_history else [],
        },
    )


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/direct_chat_save",
        vol.Required("station_id"): str,
        vol.Required("thread_id"): vol.All(str, vol.Length(min=1, max=128)),
        vol.Required("entry"): dict,
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_direct_chat_save(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Persist one direct-chat message on Home Assistant."""
    manager = _get_manager(hass)
    if not manager.direct_chat_history:
        connection.send_result(msg["id"], {"saved": False})
        return
    owner_key = manager.owner_key_for_station(msg["station_id"])
    entry = dict(msg["entry"])
    if not await manager.direct_chats.async_append(owner_key, msg["thread_id"], entry):
        connection.send_error(
            msg["id"],
            "e2ee_required",
            "Strict E2EE is active for this thread; plaintext cannot be stored",
        )
        return
    connection.send_result(msg["id"], {"saved": True})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/direct_chat_meta",
        vol.Required("station_id"): str,
        vol.Required("thread_id"): vol.All(str, vol.Length(min=1, max=128)),
        vol.Required("meta"): dict,
        vol.Optional("who", default="me"): vol.All(str, vol.Length(min=1, max=64)),
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_direct_chat_meta(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Persist reaction, edit, delete, or pin updates for a direct-chat thread."""
    manager = _get_manager(hass)
    if not manager.direct_chat_history:
        connection.send_result(msg["id"], {"saved": False})
        return
    owner_key = manager.owner_key_for_station(msg["station_id"])
    await manager.direct_chats.async_apply_meta(
        owner_key, msg["thread_id"], msg["meta"], who=msg["who"]
    )
    connection.send_result(msg["id"], {"saved": True})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/direct_chat_consent",
        vol.Required("sender_id"): str,
        vol.Required("target_id"): str,
        vol.Required("action"): vol.In(["request", "accept", "decline", "disable"]),
    }
)
@ws_decorators.async_response
@_require_station("sender_id")
async def ws_direct_chat_consent(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Send or answer a mutual-consent request for strict chat E2EE."""
    delivered = await _get_manager(hass).async_forward_chat_e2ee_consent(
        msg["sender_id"], msg["target_id"], msg["action"]
    )
    connection.send_result(msg["id"], {"delivered": delivered})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/direct_chat_clear",
        vol.Required("station_id"): str,
        vol.Required("thread_id"): vol.All(str, vol.Length(min=1, max=128)),
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_direct_chat_clear(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Delete one direct-chat thread from Home Assistant."""
    manager = _get_manager(hass)
    owner_key = manager.owner_key_for_station(msg["station_id"])
    await manager.direct_chats.async_clear_thread(owner_key, msg["thread_id"])
    connection.send_result(msg["id"], {"cleared": True})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/chat_message",
        vol.Required("sender_id"): str,
        vol.Required("target_id"): str,
        # The card sends the unused field as null (text only or photo only);
        # same limits as for the remote partner
        vol.Optional("text"): vol.Any(None, vol.All(str, vol.Length(max=4000))),
        vol.Optional("image"): vol.Any(
            None,
            vol.All(
                str,
                vol.Match(r"^data:image/(jpeg|png|webp);base64,"),
                vol.Length(max=SNAPSHOT_MAX_BYTES * 4 // 3 + 64),
            ),
        ),
        # Video or voice message uploaded before (v2.12.0)
        vol.Optional("media"): vol.Any(
            None,
            {
                vol.Required("id"): vol.All(str, vol.Match(MEDIA_ID_RE)),
                vol.Required("kind"): vol.In(CALL_MEDIA_KINDS),
                vol.Optional("name"): vol.All(str, vol.Length(max=100)),
                vol.Optional("duration"): vol.All(
                    vol.Coerce(float), vol.Range(min=0, max=36000)
                ),
            },
        ),
        vol.Required("timestamp"): vol.Coerce(float),
        vol.Optional("direct", default=False): cv.boolean,
        vol.Optional("encrypted"): dict,
        # Reactions, typed/spoken and live status in the conference (v2.50.0)
        vol.Optional("meta"): dict,
    }
)
@ws_decorators.async_response
@_require_station("sender_id")
async def ws_chat_message(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Forward chat messages, pictures, videos and voice messages."""
    manager = _get_manager(hass)
    if msg["direct"] and not msg.get("encrypted"):
        connection.send_error(
            msg["id"],
            "encryption_required",
            "Standalone chat messages must be end-to-end encrypted",
        )
        return
    media = msg.get("media")
    if media:
        found = await hass.async_add_executor_job(find_media, hass, media["id"])
        if found is None:
            connection.send_error(msg["id"], "media_not_found", "Upload the file first")
            return
        stored = found[1]
        media = {
            "id": stored.media_id,
            "kind": media["kind"] if media["kind"] == "voice" else stored.kind,
            "mime": stored.mime,
            "size": stored.size,
            "name": media.get("name") or "",
            "duration": media.get("duration"),
        }
    delivered = manager.forward_chat_message(
        sender_id=msg["sender_id"],
        target_id=msg["target_id"],
        text=msg.get("text"),
        image=msg.get("image"),
        timestamp=msg["timestamp"],
        media=media,
        direct=msg["direct"],
        encrypted=msg.get("encrypted"),
        meta=clean_chat_meta(msg.get("meta")),
    )
    if not delivered:
        connection.send_error(
            msg["id"],
            "chat_target_unavailable",
            "Chat target is not connected or not available to this station",
        )
        return
    connection.send_result(msg["id"], {"success": True})
    runtime = get_runtime_data(hass)
    # Encrypted chat activity and legacy cards cannot receive a reply.
    if (
        msg["direct"]
        and msg.get("meta") == {"away_reply": True}
        and runtime is not None
        and runtime.away_reply is not None
    ):
        runtime.away_reply.on_chat_message(
            msg["sender_id"], msg["target_id"], msg["timestamp"] / 1000
        )


@ws_decorators.websocket_command({vol.Required("type"): "chatassistant/my_addresses"})
@ws_decorators.require_admin
@ws_decorators.async_response
async def ws_my_addresses(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Addresses of this Home Assistant, for its own users only (v2.28.0)."""
    manager = _get_manager(hass)
    items = await async_my_addresses(hass, manager.my_nabu_url, manager.my_extra_urls)
    connection.send_result(msg["id"], {"addresses": items})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/mute_state",
        vol.Required("sender_id"): str,
        vol.Required("target_id"): str,
        vol.Required("muted"): bool,
    }
)
@ws_decorators.async_response
@_require_station("sender_id")
async def ws_mute_state(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Show the call partner(s) that this microphone is muted (v2.27.0)."""
    _get_manager(hass).forward_mute_state(
        msg["sender_id"], msg["target_id"], msg["muted"]
    )
    connection.send_result(msg["id"], {"success": True})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/ping_remote",
    }
)
@ws_decorators.async_response
async def ws_ping_remote(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Ping the configured remote partner instance."""
    manager = _get_manager(hass)
    is_online = await manager.async_ping_remote()
    connection.send_result(
        msg["id"],
        {
            "success": is_online,
            "remote_enabled": manager.remote_enabled,
            "remote_name": manager.remote_name,
            "remote_provider": manager.remote_provider,
            "stations": manager.list_stations(connection.user.id),
        },
    )


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/save_snapshot",
        vol.Required("station_id"): cv.string,
        vol.Required("image"): cv.string,
        vol.Optional("timestamp"): vol.Any(int, float),
        vol.Optional("peer_name"): cv.string,
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_save_snapshot(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Store a visitor snapshot in the private snapshot folder."""
    image_str = msg["image"]
    if "," in image_str:
        image_str = image_str.split(",", 1)[1]
    if len(image_str) > SNAPSHOT_MAX_BYTES * 4 // 3 + 4:
        connection.send_error(msg["id"], "invalid_image", "Image too large")
        return
    try:
        image_data = base64.b64decode(image_str, validate=True)
    except (binascii.Error, ValueError):
        connection.send_error(msg["id"], "invalid_image", "Invalid base64 image")
        return
    if not image_data.startswith(b"\xff\xd8\xff"):
        # Stored and served as .jpg: only accept what really is a JPEG
        connection.send_error(msg["id"], "invalid_image", "Not a JPEG image")
        return

    manager = _get_manager(hass)
    if not manager.stations.allow_snapshot(connection.user.id):
        connection.send_error(msg["id"], "rate_limited", "Too many requests")
        return
    filename, filepath = await hass.async_add_executor_job(
        save_snapshot, hass, image_data
    )
    connection.send_result(
        msg["id"],
        {"success": True, "url": snapshot_url(filename), "filename": filename},
    )

    peer_name = (msg.get("peer_name") or home_text(hass, "call_visitor"))[:64]
    path = str(filepath)
    if manager.telegram_enabled and manager.telegram_send_snapshot:
        hass.async_create_task(manager.async_send_telegram_snapshot(path, peer_name))
    if manager.whatsapp_enabled and manager.whatsapp_send_snapshot:
        hass.async_create_task(manager.async_send_whatsapp_snapshot(path, peer_name))
    if manager.signal_enabled and manager.signal_send_snapshot:
        hass.async_create_task(manager.async_send_signal_snapshot(path, peer_name))


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/delete_snapshot",
        vol.Required("station_id"): cv.string,
        vol.Required("filename"): cv.string,
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_require_station("station_id")
async def ws_delete_snapshot(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Delete a visitor snapshot."""
    filename = msg["filename"]
    if snapshot_path(hass, filename) is None:
        connection.send_error(msg["id"], "invalid_filename", "Invalid file name")
        return
    manager = _get_manager(hass)
    meta = await manager.snapshot_index.async_get(filename)
    if meta is not None and meta["profile_id"]:
        pid = meta["profile_id"]
        visible_ids = {
            p.id for p in _camera_profiles(manager, connection, msg["station_id"])
        }
        active_doorbells = {p.id for p in manager.doorbells.profiles if p.enabled}
        linked_entities = {
            c["camera_entity"]
            for c in manager.cameras
            if c.get("doorbell_id") in active_doorbells
        }
        can_read = connection.user.permissions.check_entity
        for cam in manager.cameras:
            eid = cam["camera_entity"]
            if eid not in linked_entities and can_read(eid, POLICY_READ):
                visible_ids.add(cam["id"])
        known_ids = {p.id for p in manager.doorbells.profiles} | {
            c["id"] for c in manager.cameras
        }
        if pid in known_ids and pid not in visible_ids:
            connection.send_error(
                msg["id"], "not_found", "Camera profile not available"
            )
            return
    success = await hass.async_add_executor_job(delete_snapshot, hass, filename)
    if success:
        await manager.snapshot_index.async_remove_many([filename])
    connection.send_result(msg["id"], {"success": success})


_CAMERA_PICTURE_TIMEOUT = 8.0
_CAMERA_PICTURE_SECOND_RESERVE = 3.0
_CAMERA_PICTURE_FRAME_INTERVAL = 0.5
_CAMERA_PICTURE_COOLDOWN = 2.0
_STALE_IMAGE_AGE_S = 15.0


@dataclass(slots=True)
class _PictureTarget:
    """Resolved doorbell or standalone camera for picture actions."""

    id: str
    name: str
    camera_entity: str
    image_entity: str
    take_pictures: bool


def _get_picture_target(
    manager: SessionManager,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> _PictureTarget | None:
    """Resolve a visible doorbell profile or standalone camera tab."""
    profile_id = msg["profile_id"]
    for profile in _camera_profiles(manager, connection, msg["station_id"]):
        if profile.id == profile_id:
            return _PictureTarget(
                id=profile.id,
                name=profile.name,
                camera_entity=profile.camera_entity,
                image_entity=profile.image_entity,
                take_pictures=profile.take_pictures,
            )
    active = {p.id for p in manager.doorbells.profiles if p.enabled}
    linked_entities = {
        c["camera_entity"] for c in manager.cameras if c.get("doorbell_id") in active
    }
    for camera in manager.cameras:
        if camera["id"] != profile_id:
            continue
        entity_id = camera["camera_entity"]
        if entity_id in linked_entities or not connection.user.permissions.check_entity(
            entity_id, POLICY_READ
        ):
            break
        return _PictureTarget(
            id=camera["id"],
            name=camera.get("name") or entity_id,
            camera_entity=entity_id,
            image_entity="",
            take_pictures=camera.get("take_pictures") is not False,
        )
    connection.send_error(msg["id"], "not_found", "Camera profile not available")
    return None


async def _capture_camera_picture(
    hass: HomeAssistant,
    profile: _PictureTarget | DoorbellProfile,
    last_hash: bytes | None = None,
) -> tuple[bytes | None, bool]:
    """Read a fresh validated JPEG/PNG from camera (or fallback image entity)."""
    from homeassistant.components.camera import async_get_image
    from homeassistant.components.image import async_get_image as event_image

    from ..messenger_action import async_validate_picture

    sources: list[tuple[str, bool]] = []
    if profile.camera_entity:
        sources.append((profile.camera_entity, False))
    if profile.image_entity:
        sources.append((profile.image_entity, True))

    saw_stale = False
    deadline = time.monotonic() + _CAMERA_PICTURE_TIMEOUT
    for idx, (entity_id, is_image) in enumerate(sources):
        remaining = deadline - time.monotonic()
        if idx == 0 and len(sources) > 1:
            remaining = min(
                remaining, _CAMERA_PICTURE_TIMEOUT - _CAMERA_PICTURE_SECOND_RESERVE
            )
        if remaining <= 0:
            break
        st = hass.states.get(entity_id)
        if is_image:
            now_utc = dt_util.utcnow()
            parsed = dt_util.parse_datetime(st.state) if st is not None else None
            if (
                st is None
                or parsed is None
                or (now_utc - dt_util.as_utc(parsed)).total_seconds()
                > _STALE_IMAGE_AGE_S
                or (now_utc - dt_util.as_utc(st.last_updated)).total_seconds()
                > _STALE_IMAGE_AGE_S
            ):
                saw_stale = True
                continue
        elif st is not None and st.state in ("unavailable", "unknown"):
            saw_stale = True
            continue
        try:
            async with asyncio.timeout(remaining):
                if is_image:
                    img_pic = await event_image(
                        hass, entity_id, timeout=max(1, int(remaining))
                    )
                    content, content_type = img_pic.content, img_pic.content_type
                    media = await async_validate_picture(hass, content, content_type)
                    if (
                        last_hash is not None
                        and sha256(media.data).digest() == last_hash
                    ):
                        saw_stale = True
                        continue
                    return media.data, False
                baseline_pic = await async_get_image(
                    hass, entity_id, timeout=max(1, int(remaining))
                )
                baseline_media = await async_validate_picture(
                    hass, baseline_pic.content, baseline_pic.content_type
                )
                baseline_hash = sha256(baseline_media.data).digest()
                while True:
                    await asyncio.sleep(_CAMERA_PICTURE_FRAME_INTERVAL)
                    step_remaining = deadline - time.monotonic()
                    if step_remaining <= 0:
                        break
                    st = hass.states.get(entity_id)
                    if st is not None and st.state in ("unavailable", "unknown"):
                        saw_stale = True
                        break
                    cam_pic = await async_get_image(
                        hass,
                        entity_id,
                        timeout=max(1, int(max(1.0, step_remaining))),
                    )
                    st = hass.states.get(entity_id)
                    if st is not None and st.state in ("unavailable", "unknown"):
                        saw_stale = True
                        break
                    media = await async_validate_picture(
                        hass, cam_pic.content, cam_pic.content_type
                    )
                    digest = sha256(media.data).digest()
                    if digest != baseline_hash and (
                        last_hash is None or digest != last_hash
                    ):
                        return media.data, False
                    saw_stale = True
        except Exception as err:  # noqa: BLE001 - third-party camera/image providers
            _LOGGER.debug("Manual picture unavailable (%s)", type(err).__name__)
            continue
    return None, saw_stale


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/camera_picture",
        vol.Required("station_id"): cv.string,
        vol.Required("profile_id"): cv.string,
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_require_station("station_id")
async def ws_camera_picture(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Take a manual picture from a camera or doorbell profile."""
    manager = _get_manager(hass)
    gen = manager._camera_picture_gen
    if manager._camera_picture_closing:
        connection.send_error(msg["id"], "unloaded", "Integration is unloading")
        return
    if (profile := _get_picture_target(manager, connection, msg)) is None:
        return
    if not profile.take_pictures:
        connection.send_error(
            msg["id"], "disabled", "Taking pictures is disabled for this camera"
        )
        return
    lock_key = profile.camera_entity or profile.id
    now_mono = time.monotonic()
    last = manager._camera_picture_locks.get(lock_key)
    if lock_key in manager._camera_picture_active or (
        last is not None and now_mono - last < _CAMERA_PICTURE_COOLDOWN
    ):
        connection.send_error(
            msg["id"], "too_soon", "Please wait before taking another picture"
        )
        return
    manager._camera_picture_active.add(lock_key)
    task = asyncio.current_task()
    if task is not None:
        manager._camera_picture_tasks.add(task)
    try:
        image_bytes, is_stale = await _capture_camera_picture(
            hass, profile, manager._camera_picture_hashes.get(lock_key)
        )
        if manager._camera_picture_closing or manager._camera_picture_gen != gen:
            connection.send_error(msg["id"], "unloaded", "Integration is unloading")
            return
        if is_stale:
            connection.send_error(
                msg["id"], "stale_picture", "Camera returned no current picture"
            )
            return
        if image_bytes is None:
            connection.send_error(
                msg["id"], "picture_failed", "Could not take a picture"
            )
            return
        digest = sha256(image_bytes).digest()
        kept = await manager.snapshot_index.async_kept()
        if manager._camera_picture_closing or manager._camera_picture_gen != gen:
            connection.send_error(msg["id"], "unloaded", "Integration is unloading")
            return
        picture_id = uuid.uuid4().hex
        filename: str | None = None
        removed: list[str] = []
        write = hass.async_add_executor_job(
            lambda: save_cam_snapshot(hass, picture_id, image_bytes, keep_names=kept)
        )
        try:
            filename, url, removed = await asyncio.shield(write)
            if manager._camera_picture_closing or manager._camera_picture_gen != gen:
                await hass.async_add_executor_job(delete_snapshot, hass, filename)
                if removed:
                    await manager.snapshot_index.async_remove_many(removed)
                connection.send_error(msg["id"], "unloaded", "Integration is unloading")
                return
            timestamp = time.time()
            await manager.snapshot_index.async_add(
                filename, profile.id, "manual", timestamp
            )
            if removed:
                await manager.snapshot_index.async_remove_many(removed)
        except asyncio.CancelledError:
            done = await asyncio.gather(write, return_exceptions=True)
            if done and isinstance(done[0], tuple):
                saved_name, _saved_url, saved_removed = done[0]
                filename = saved_name
                removed = list(saved_removed)
            if filename is not None:
                await asyncio.shield(
                    hass.async_add_executor_job(delete_snapshot, hass, filename)
                )
                await asyncio.shield(
                    manager.snapshot_index.async_remove_many([filename, *removed])
                )
            connection.send_error(msg["id"], "unloaded", "Integration is unloading")
            raise
        manager._camera_picture_hashes[lock_key] = digest
        connection.send_result(
            msg["id"],
            {"filename": filename, "url": url, "timestamp": timestamp},
        )
    except OSError:
        _LOGGER.warning("Could not store manual camera picture")
        connection.send_error(msg["id"], "store_failed", "Could not store picture")
    finally:
        if task is not None:
            manager._camera_picture_tasks.discard(task)
        manager._camera_picture_locks[lock_key] = time.monotonic()
        manager._camera_picture_active.discard(lock_key)


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/camera_picture_targets",
        vol.Required("station_id"): cv.string,
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_require_station("station_id")
async def ws_camera_picture_targets(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """List HA phones and released messenger contacts for sending a picture."""
    from ..const import DOMAIN
    from ..messenger_action import _SEPARATE_PICTURE, chosen_contacts

    phones = [
        {
            "id": f"notify.{service}",
            "name": service.removeprefix("mobile_app_").replace("_", " ").strip()
            or service,
        }
        for service in sorted(hass.services.async_services_for_domain("notify"))
        if service.startswith("mobile_app_")
    ]
    chats: list[dict[str, object]] = []
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    if entries:
        entry = entries[0]
        hub = entry.runtime_data.messenger_hub
        for key, chat in chosen_contacts(entry.options):
            if not chat.account:
                continue
            opt = chat.ring_option(key)
            mod_key = opt["value"].partition(":")[2].partition(":")[0]
            module = hub.modules.get(mod_key) if hub is not None else None
            supported = bool(
                module is not None
                and "media_send" in module.capabilities
                and mod_key not in _SEPARATE_PICTURE
            )
            chats.append(
                {"id": opt["value"], "name": opt["label"], "supported": supported}
            )
    connection.send_result(msg["id"], {"phones": phones, "chats": chats})


async def _picture_still_available(
    hass: HomeAssistant, manager: SessionManager, filename: str
) -> bool:
    """Return True if the picture is still indexed and present on disk."""
    if await manager.snapshot_index.async_get(filename) is None:
        return False

    def _exists() -> bool:
        path = snapshot_path(hass, filename)
        return path is not None and path.is_file()

    return await hass.async_add_executor_job(_exists)


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/camera_picture_send",
        vol.Required("station_id"): cv.string,
        vol.Required("profile_id"): cv.string,
        vol.Required("filename"): cv.string,
        vol.Required("targets"): vol.All([cv.string], vol.Length(min=1, max=30)),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_require_station("station_id")
async def ws_camera_picture_send(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Send a stored manual or ring picture to selected phones or chats."""
    from ..const import DOMAIN
    from ..messenger_action import (
        _SEPARATE_PICTURE,
        async_send_ring,
        async_validate_picture,
        chosen_contacts,
    )

    manager = _get_manager(hass)
    gen = manager._camera_picture_gen
    if manager._camera_picture_closing:
        connection.send_error(msg["id"], "unloaded", "Integration is unloading")
        return
    if (profile := _get_picture_target(manager, connection, msg)) is None:
        return
    filename = msg["filename"]
    if (
        not filename.startswith(("cam_", "door_"))
        or snapshot_path(hass, filename) is None
    ):
        connection.send_error(msg["id"], "invalid_filename", "Invalid file name")
        return
    task = asyncio.current_task()
    if task is not None:
        manager._camera_picture_tasks.add(task)
    results: list[dict[str, str]] = []
    aborted_deleted = False
    try:
        entry_meta = await manager.snapshot_index.async_get(filename)
        if manager._camera_picture_closing or manager._camera_picture_gen != gen:
            connection.send_error(msg["id"], "unloaded", "Integration is unloading")
            return
        if entry_meta is None or entry_meta["profile_id"] != profile.id:
            connection.send_error(msg["id"], "not_found", "Picture not available")
            return
        raw = await hass.async_add_executor_job(read_snapshot_bytes, hass, filename)
        if manager._camera_picture_closing or manager._camera_picture_gen != gen:
            connection.send_error(msg["id"], "unloaded", "Integration is unloading")
            return
        if raw is None:
            connection.send_error(msg["id"], "not_found", "Picture not available")
            return
        mime = "image/png" if raw.startswith(b"\x89PNG\r\n\x1a\n") else "image/jpeg"
        try:
            picture = await async_validate_picture(hass, raw, mime)
        except Exception:  # noqa: BLE001 - invalid stored bytes
            connection.send_error(msg["id"], "picture_invalid", "Picture is not valid")
            return
        if manager._camera_picture_closing or manager._camera_picture_gen != gen:
            connection.send_error(msg["id"], "unloaded", "Integration is unloading")
            return

        camera_name = profile.name or (
            "Camera" if (hass.config.language or "").startswith("en") else "Kamera"
        )
        entries = hass.config_entries.async_loaded_entries(DOMAIN)
        allowed_chats: set[str] = set()
        hub = entries[0].runtime_data.messenger_hub if entries else None
        if entries:
            allowed_chats = {
                chat.ring_option(key)["value"]
                for key, chat in chosen_contacts(entries[0].options)
                if chat.account
            }

        pic_dt = dt_util.as_local(dt_util.utc_from_timestamp(entry_meta["timestamp"]))
        today = dt_util.now().date()
        stamp = (
            pic_dt.strftime("%H:%M")
            if pic_dt.date() == today
            else pic_dt.strftime("%d.%m.%Y %H:%M")
        )
        caption = f"{camera_name} · {stamp}"
        url = snapshot_url(filename)
        targets = msg["targets"]
        for idx, target in enumerate(targets):
            if manager._camera_picture_closing or manager._camera_picture_gen != gen:
                if results:
                    results.extend(
                        {"target": rest, "status": "failed"} for rest in targets[idx:]
                    )
                break
            if not await _picture_still_available(hass, manager, filename):
                aborted_deleted = True
                if results:
                    results.extend(
                        {"target": rest, "status": "failed"} for rest in targets[idx:]
                    )
                break
            if manager._camera_picture_closing or manager._camera_picture_gen != gen:
                if results:
                    results.extend(
                        {"target": rest, "status": "failed"} for rest in targets[idx:]
                    )
                break
            if target.startswith("notify.mobile_app_"):
                phones = xplora_phone_registrations(
                    hass, [target.removeprefix("notify.")]
                )
                notifier = hass.data.get("mobile_app", {}).get("notify")
                if not phones or notifier is None:
                    results.append({"target": target, "status": "failed"})
                    continue
                try:
                    sent = await notifier.async_send_message(
                        target=list(phones),
                        title=camera_name,
                        message=stamp,
                        data={"image": url},
                    )
                except Exception as err:  # noqa: BLE001 - mobile_app notifier errors
                    _LOGGER.warning("Picture push failed (%s)", type(err).__name__)
                    results.append({"target": target, "status": "failed"})
                else:
                    results.append(
                        {
                            "target": target,
                            "status": (
                                "failed"
                                if sent is False
                                else "sent"
                                if sent is True
                                else "submitted"
                            ),
                        }
                    )
            elif target in allowed_chats:
                mod_key = target.partition(":")[2].partition(":")[0]
                module = hub.modules.get(mod_key) if hub is not None else None
                if (
                    module is None
                    or "media_send" not in module.capabilities
                    or mod_key in _SEPARATE_PICTURE
                ):
                    results.append({"target": target, "status": "unsupported"})
                    continue
                try:
                    outcomes = await async_send_ring(hass, [target], caption, picture)
                except Exception as err:  # noqa: BLE001 - isolate per-target send failure
                    _LOGGER.warning("Picture chat send failed (%s)", type(err).__name__)
                    results.append({"target": target, "status": "failed"})
                else:
                    status = (
                        "sent"
                        if outcomes and outcomes[0] in ("sent", "duplicate")
                        else "failed"
                    )
                    results.append({"target": target, "status": status})
            else:
                results.append({"target": target, "status": "unsupported"})
    finally:
        if task is not None:
            manager._camera_picture_tasks.discard(task)
    if (
        manager._camera_picture_closing or manager._camera_picture_gen != gen
    ) and not results:
        connection.send_error(msg["id"], "unloaded", "Integration is unloading")
        return
    if aborted_deleted and not results:
        connection.send_error(msg["id"], "not_found", "Picture not available")
        return
    connection.send_result(msg["id"], {"results": results})


def _set_take_pictures(target: dict[str, Any], value: bool) -> None:
    """Store explicit False when disabled and omit the key when enabled."""
    if value:
        target.pop("take_pictures", None)
    else:
        target["take_pictures"] = False


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/camera_picture_settings",
        vol.Required("station_id"): cv.string,
        vol.Required("profile_id"): cv.string,
        vol.Optional("take_pictures"): bool,
        vol.Optional("ring_picture"): bool,
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_require_station("station_id")
async def ws_camera_picture_settings(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Update picture switches for a doorbell or camera tab without full reload."""
    manager = _get_manager(hass)
    profile_id = msg["profile_id"]
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries:
        connection.send_error(msg["id"], "not_found", "Integration entry not available")
        return
    entry = entries[0]
    current = {**entry.data, **entry.options}
    active = {p.id for p in manager.doorbells.profiles if p.enabled}
    linked_entities = {
        c["camera_entity"] for c in manager.cameras if c.get("doorbell_id") in active
    }
    doorbell_profile = next(
        (
            p
            for p in _camera_profiles(manager, connection, msg["station_id"])
            if p.id == profile_id
        ),
        None,
    )
    if doorbell_profile is not None:
        raw_profiles = [
            dict(item)
            for item in (
                current.get(CONF_DOORBELL_PROFILES)
                or migrate_legacy_doorbell(current)
            )
        ]
        target_raw = next(
            (item for item in raw_profiles if item.get("id") == profile_id), None
        )
        if target_raw is None:
            connection.send_error(msg["id"], "not_found", "Camera profile not available")
            return
        cameras = [dict(c) for c in current.get(CONF_CAMERAS, [])]
        linked_changed = False
        take_val = doorbell_profile.take_pictures
        ring_val = doorbell_profile.ring_picture
        if "take_pictures" in msg:
            take_val = bool(msg["take_pictures"])
            _set_take_pictures(target_raw, take_val)
            for cam_raw in cameras:
                if cam_raw.get("doorbell_id") == profile_id:
                    _set_take_pictures(cam_raw, take_val)
                    linked_changed = True
        if "ring_picture" in msg:
            ring_val = bool(msg["ring_picture"])
            if ring_val:
                target_raw["ring_picture"] = True
            else:
                target_raw.pop("ring_picture", None)
        new_options = {**entry.options, CONF_DOORBELL_PROFILES: raw_profiles}
        if linked_changed:
            new_options[CONF_CAMERAS] = cameras
        if new_options != entry.options:
            if entry.update_listeners:
                manager.skip_next_reload()
            hass.config_entries.async_update_entry(entry, options=new_options)
        doorbell_profile.take_pictures = take_val
        doorbell_profile.ring_picture = ring_val
        if linked_changed:
            for cam_mem in manager.cameras:
                if cam_mem.get("doorbell_id") == profile_id:
                    _set_take_pictures(cam_mem, take_val)
        for station_id in manager._local_ids():
            manager.send_to_station(station_id, {"event_type": "cameras_updated"})
        connection.send_result(
            msg["id"],
            {
                "take_pictures": doorbell_profile.take_pictures,
                "ring_picture": doorbell_profile.ring_picture,
            },
        )
        return

    if "ring_picture" in msg:
        connection.send_error(
            msg["id"], "invalid_format", "Only doorbells support ring pictures"
        )
        return
    cameras = [dict(c) for c in current.get(CONF_CAMERAS, [])]
    standalone_raw: dict[str, Any] | None = next(
        (c for c in cameras if c.get("id") == profile_id), None
    )
    standalone_mem: dict[str, Any] | None = next(
        (c for c in manager.cameras if c.get("id") == profile_id), None
    )
    if (
        standalone_raw is None
        or standalone_mem is None
        or standalone_mem["camera_entity"] in linked_entities
        or not connection.user.permissions.check_entity(
            standalone_mem["camera_entity"], POLICY_READ
        )
    ):
        connection.send_error(msg["id"], "not_found", "Camera profile not available")
        return
    take_val = standalone_mem.get("take_pictures") is not False
    if "take_pictures" in msg:
        take_val = bool(msg["take_pictures"])
        _set_take_pictures(standalone_raw, take_val)
    new_options = {**entry.options, CONF_CAMERAS: cameras}
    if new_options != entry.options:
        if entry.update_listeners:
            manager.skip_next_reload()
        hass.config_entries.async_update_entry(entry, options=new_options)
    _set_take_pictures(standalone_mem, take_val)
    for station_id in manager._local_ids():
        manager.send_to_station(station_id, {"event_type": "cameras_updated"})
    connection.send_result(
        msg["id"],
        {"take_pictures": standalone_mem.get("take_pictures") is not False},
    )


def _visible_camera_ids_and_names(
    hass: HomeAssistant,
    manager: SessionManager,
    connection: ActiveConnection,
    station_id: str,
) -> tuple[dict[str, str], set[str]]:
    """Return (visible_names_by_id, hidden_known_ids) for one station."""
    visible_names: dict[str, str] = {}
    for profile in _camera_profiles(manager, connection, station_id):
        visible_names[profile.id] = profile.name
    active = {p.id for p in manager.doorbells.profiles if p.enabled}
    linked_entities = {
        c["camera_entity"] for c in manager.cameras if c.get("doorbell_id") in active
    }
    can_read = connection.user.permissions.check_entity
    for cam in manager.cameras:
        cid = str(cam.get("id") or "")
        entity_id = str(cam.get("camera_entity") or "")
        if (
            cid
            and entity_id
            and entity_id not in linked_entities
            and can_read(entity_id, POLICY_READ)
            and cid not in visible_names
        ):
            state = hass.states.get(entity_id)
            visible_names[cid] = str(
                cam.get("name") or (state.name if state else entity_id) or cid
            )
    known_ids = {p.id for p in manager.doorbells.profiles} | {
        str(c.get("id") or "") for c in manager.cameras if c.get("id")
    }
    hidden_ids = known_ids - set(visible_names)
    return visible_names, hidden_ids


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/camera_pictures",
        vol.Required("station_id"): cv.string,
        vol.Optional("profile_id"): cv.string,
        vol.Optional("kind"): vol.In(("ring", "manual")),
        vol.Optional("offset", default=0): vol.All(int, vol.Range(min=0, max=10000)),
        vol.Optional("limit", default=24): vol.All(int, vol.Range(min=1, max=60)),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_require_station("station_id")
async def ws_camera_pictures(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """List stored camera and doorbell pictures visible to this station."""
    manager = _get_manager(hass)
    disk_files = await hass.async_add_executor_job(list_cam_and_door_files, hass)
    disk_map = {name: (size, mtime) for name, size, mtime in disk_files}
    indexed = await manager.snapshot_index.async_list()
    index_map = {entry["filename"]: entry for entry in indexed}

    names, hidden_ids = _visible_camera_ids_and_names(
        hass, manager, connection, msg["station_id"]
    )
    is_en = (hass.config.language or "").startswith("en")
    deleted_label = "Deleted camera" if is_en else "Gelöschte Kamera"

    all_items: list[dict[str, Any]] = []
    kept_count = 0
    total_bytes = 0
    seen_cameras: dict[str, str] = dict(names)

    for filename, (size_bytes, mtime) in disk_map.items():
        meta = index_map.get(filename)
        pid = meta["profile_id"] if meta else ""
        if pid in hidden_ids:
            continue
        kind = (
            meta["kind"] if meta else ("ring" if filename.startswith("door_") else "manual")
        )
        ts = meta["timestamp"] if meta else mtime
        kept = meta["kept"] if meta else False
        if kept:
            kept_count += 1
        total_bytes += size_bytes
        cam_name = names.get(pid) or deleted_label
        if pid and pid not in seen_cameras:
            seen_cameras[pid] = deleted_label
        url = snapshot_url(filename)
        all_items.append(
            {
                "filename": filename,
                "url": url,
                "thumb_url": f"{url}?thumb=1",
                "profile_id": pid,
                "camera_name": cam_name,
                "kind": kind,
                "timestamp": ts,
                "kept": kept,
                "size_bytes": size_bytes,
            }
        )

    all_items.sort(key=lambda item: float(item["timestamp"]), reverse=True)
    filter_pid = msg.get("profile_id")
    filter_kind = msg.get("kind")
    filtered = [
        item
        for item in all_items
        if (not filter_pid or item["profile_id"] == filter_pid)
        and (not filter_kind or item["kind"] == filter_kind)
    ]
    offset = int(msg["offset"])
    limit = int(msg["limit"])
    page = filtered[offset : offset + limit]

    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    retention_days = DEFAULT_SNAPSHOT_RETENTION_DAYS
    if entries:
        raw_ret = entries[0].options.get(
            CONF_SNAPSHOT_RETENTION_DAYS, DEFAULT_SNAPSHOT_RETENTION_DAYS
        )
        if isinstance(raw_ret, int) and not isinstance(raw_ret, bool):
            retention_days = raw_ret

    connection.send_result(
        msg["id"],
        {
            "items": page,
            "total": len(all_items),
            "filtered_total": len(filtered),
            "has_more": offset + limit < len(filtered),
            "stats": {
                "total_count": len(all_items),
                "total_bytes": total_bytes,
                "kept_count": kept_count,
                "keep_max": CAM_KEEP_MAX,
                "retention_days": retention_days,
            },
            "cameras": [
                {"id": cid, "name": cname} for cid, cname in seen_cameras.items()
            ],
        },
    )


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/camera_picture_keep",
        vol.Required("station_id"): cv.string,
        vol.Required("filename"): cv.string,
        vol.Required("kept"): bool,
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_require_station("station_id")
async def ws_camera_picture_keep(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Protect or unprotect a stored picture from automatic cleanup."""
    manager = _get_manager(hass)
    filename = msg["filename"]
    path = snapshot_path(hass, filename)
    if not filename.startswith(("cam_", "door_")) or path is None:
        connection.send_error(msg["id"], "invalid_filename", "Invalid file name")
        return
    _, hidden_ids = _visible_camera_ids_and_names(
        hass, manager, connection, msg["station_id"]
    )
    meta = await manager.snapshot_index.async_get(filename)
    if meta is not None and meta["profile_id"] in hidden_ids:
        connection.send_error(msg["id"], "not_found", "Picture not available")
        return
    exists = await hass.async_add_executor_job(path.is_file)
    if not exists:
        connection.send_error(msg["id"], "not_found", "Picture not available")
        return
    if meta is None:
        stat_mtime = await hass.async_add_executor_job(lambda: path.stat().st_mtime)
        await manager.snapshot_index.async_add(
            filename,
            "",
            "ring" if filename.startswith("door_") else "manual",
            stat_mtime,
        )

    async def _check_live(names: Iterable[str]) -> set[str]:
        def _live() -> set[str]:
            return {
                name
                for name in names
                if (cand := snapshot_path(hass, name)) is not None and cand.is_file()
            }

        return await hass.async_add_executor_job(_live)

    try:
        updated = await manager.snapshot_index.async_set_kept(
            filename, bool(msg["kept"]), exists_check=_check_live
        )
    except ValueError:
        connection.send_error(
            msg["id"], "keep_limit", "Maximum number of kept pictures reached"
        )
        return
    if not updated:
        connection.send_error(msg["id"], "not_found", "Picture not available")
        return
    connection.send_result(
        msg["id"], {"filename": filename, "kept": bool(msg["kept"])}
    )


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/camera_pictures_delete",
        vol.Required("station_id"): cv.string,
        vol.Required("filenames"): vol.All([cv.string], vol.Length(min=1, max=200)),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
@_require_station("station_id")
async def ws_camera_pictures_delete(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Delete one or more visible stored camera/doorbell pictures."""
    manager = _get_manager(hass)
    _, hidden_ids = _visible_camera_ids_and_names(
        hass, manager, connection, msg["station_id"]
    )
    gen = manager._camera_picture_gen
    task = asyncio.current_task()
    if task is not None:
        manager._camera_picture_tasks.add(task)
    deleted: list[str] = []
    pending: asyncio.Future[bool] | None = None
    pending_name: str | None = None
    cancelled = False
    try:
        for filename in msg["filenames"]:
            if manager._camera_picture_closing or manager._camera_picture_gen != gen:
                break
            if (
                not filename.startswith(("cam_", "door_"))
                or snapshot_path(hass, filename) is None
            ):
                continue
            meta = await manager.snapshot_index.async_get(filename)
            if meta is not None and meta["profile_id"] in hidden_ids:
                continue
            pending_name = filename
            pending = hass.async_add_executor_job(delete_snapshot, hass, filename)
            ok = await asyncio.shield(pending)
            pending = None
            pending_name = None
            if ok:
                deleted.append(filename)
    except asyncio.CancelledError:
        cancelled = True
        if pending is not None and pending_name is not None:
            done = await asyncio.gather(pending, return_exceptions=True)
            if done and done[0] is True:
                deleted.append(pending_name)
    finally:
        if task is not None:
            manager._camera_picture_tasks.discard(task)
    if deleted:
        await asyncio.shield(manager.snapshot_index.async_remove_many(deleted))
    connection.send_result(
        msg["id"], {"deleted": deleted, "count": len(deleted)}
    )
    if cancelled:
        raise asyncio.CancelledError


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/conference_join",
        vol.Required("station_id"): cv.string,
        vol.Optional("conference_id", default="hauskonferenz"): vol.All(
            cv.string, vol.Length(min=1, max=64)
        ),
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_conference_join(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Join a multi-party conference mesh."""
    manager = _get_manager(hass)
    station_id = msg["station_id"]
    conference_id = msg.get("conference_id", "hauskonferenz")
    success, peers = manager.join_conference(station_id, conference_id)
    connection.send_result(
        msg["id"],
        {
            "success": success,
            "conference_id": conference_id,
            "peers": peers,
            "is_host": manager.is_conference_host(station_id, conference_id),
        },
    )


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/conference_leave",
        vol.Required("station_id"): cv.string,
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_conference_leave(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Leave an active conference."""
    manager = _get_manager(hass)
    manager.leave_conference(msg["station_id"])
    connection.send_result(msg["id"], {"success": True})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/get_conferences",
    }
)
@ws_decorators.async_response
async def ws_get_conferences(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Retrieve active conferences and their participant counts."""
    manager = _get_manager(hass)
    confs = [
        {"conference_id": conf_id, "participants": len(members)}
        for conf_id, members in manager._conferences.items()
    ]
    connection.send_result(msg["id"], {"conferences": confs})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/conference/mute_all",
        vol.Required("station_id"): cv.string,
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_conference_mute_all(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Ask all other participants in the active house conference to mute (host only)."""
    ok, err, count = _get_manager(hass).conference_mute_all_others(msg["station_id"])
    if not ok:
        connection.send_error(
            msg["id"],
            err or "mute_all_failed",
            home_text(hass, "conference_error_host"),
        )
        return
    connection.send_result(msg["id"], {"muted_count": count})
