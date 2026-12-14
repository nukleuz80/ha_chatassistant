"""Universal doorbell profiles, discovery and provider adapters."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field, replace
import logging
import time
from typing import Any
import uuid

from homeassistant.components import frontend
from homeassistant.core import CALLBACK_TYPE, Context, Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.event import async_track_state_change_event

from .const import (
    CONF_DOORBELL_CAMERA_ENTITY,
    CONF_DOORBELL_ENABLED,
    CONF_DOORBELL_IMAGE_ENTITY,
    CONF_DOORBELL_PROFILES,
    CONF_DOORBELL_RING_ENTITY,
    CONF_DOORBELL_STREAM,
    CONF_DOORBELL_TIMEOUT,
    CONF_DOORBELL_UNLOCK_SCRIPT,
    DEFAULT_DOORBELL_TIMEOUT,
    DOMAIN,
)
from .privacy import redact_sensitive_text

_LOGGER = logging.getLogger(__name__)

EVENT_DOORBELL = "chatassistant_doorbell_event"

TRIGGER_BINARY = "binary_sensor"
TRIGGER_EVENT = "event"
TRIGGER_KINDS = (TRIGGER_BINARY, TRIGGER_EVENT)
ADAPTER_GENERIC = "generic"
ADAPTER_EUFY = "eufy"
ADAPTERS = (ADAPTER_GENERIC, ADAPTER_EUFY)
MOBILE_ACTION_EVENT = "mobile_app_notification_action"
PUSH_UNLOCK_PREFIX = "CA_DOOR_UNLOCK_"
PUSH_UNLOCK_WINDOW_S = 180


def _clean_entity(value: Any) -> str:
    entity_id = str(value or "").strip()
    return entity_id if "." in entity_id else ""


def _optional_entity(value: Any) -> str:
    return _clean_entity(value)


def _confidence_name(value: str) -> bool:
    lower = value.casefold()
    return any(
        token in lower
        for token in (
            "doorbell",
            "ring",
            "türklingel",
            "turklingel",
            "haustür",
            "haustur",
            "front door",
            "eingang",
        )
    )


@dataclass(slots=True)
class DoorbellProfile:
    """One normalized doorbell, independent of the provider integration."""

    id: str
    name: str
    adapter: str
    trigger_entity: str
    trigger_kind: str
    trigger_state: str
    trigger_event_type: str
    camera_entity: str
    image_entity: str = ""
    stream: str = ""
    unlock_script: str = ""
    prepare_script: str = ""
    timeout_s: int = DEFAULT_DOORBELL_TIMEOUT
    enabled: bool = True
    target_stations: list[str] = field(default_factory=list)
    notify_targets: list[str] = field(default_factory=list)
    notify_unlock: bool = False

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DoorbellProfile:
        """Validate and normalize a stored profile."""
        trigger = data.get("trigger") or {}
        poster = data.get("poster") or {}
        live = data.get("live") or {}
        actions = data.get("actions") or {}
        presentation = data.get("presentation") or {}
        profile_id = str(data.get("id") or uuid.uuid4().hex[:12])
        name = str(data.get("name") or "Türklingel").strip()[:120]
        adapter = str(data.get("adapter") or ADAPTER_GENERIC).strip()
        if adapter not in ADAPTERS:
            adapter = ADAPTER_GENERIC
        trigger_entity = _clean_entity(trigger.get("entity_id"))
        trigger_kind = str(trigger.get("kind") or "").strip()
        if not trigger_kind and trigger_entity:
            trigger_kind = trigger_entity.partition(".")[0]
        if trigger_kind not in TRIGGER_KINDS:
            trigger_kind = TRIGGER_BINARY
        camera_entity = _clean_entity(live.get("camera_entity"))
        targets = presentation.get("target_stations") or []
        if not isinstance(targets, list):
            targets = []
        push = data.get("push") or {}
        push_targets = push.get("targets") or []
        if not isinstance(push_targets, list):
            push_targets = []
        return cls(
            id=profile_id,
            name=name,
            adapter=adapter,
            trigger_entity=trigger_entity,
            trigger_kind=trigger_kind,
            trigger_state=str(trigger.get("state") or "on"),
            trigger_event_type=str(trigger.get("event_type") or "").strip(),
            camera_entity=camera_entity,
            image_entity=_optional_entity(poster.get("image_entity")),
            stream=str(live.get("go2rtc_stream") or "").strip(),
            unlock_script=_optional_entity(actions.get("unlock_script")),
            prepare_script=_optional_entity(actions.get("prepare_script")),
            timeout_s=max(
                10,
                min(
                    180,
                    int(presentation.get("timeout_s") or DEFAULT_DOORBELL_TIMEOUT),
                ),
            ),
            enabled=bool(data.get("enabled", True)),
            target_stations=[
                str(item).strip() for item in targets if str(item).strip()
            ],
            notify_targets=[
                str(item).strip().removeprefix("notify.")
                for item in push_targets
                if str(item).strip().removeprefix("notify.").startswith("mobile_app_")
            ],
            notify_unlock=bool(push.get("unlock", False)),
        )

    def as_dict(self) -> dict[str, Any]:
        """Return the stored, HA-native shape."""
        return {
            "id": self.id,
            "enabled": self.enabled,
            "name": self.name,
            "adapter": self.adapter,
            "trigger": {
                "entity_id": self.trigger_entity,
                "kind": self.trigger_kind,
                "state": self.trigger_state,
                "event_type": self.trigger_event_type,
            },
            "poster": {
                "image_entity": self.image_entity,
                "fallback_camera": self.camera_entity,
            },
            "live": {
                "camera_entity": self.camera_entity,
                "go2rtc_stream": self.stream,
            },
            "actions": {
                "prepare_script": self.prepare_script,
                "unlock_script": self.unlock_script,
            },
            "presentation": {
                "timeout_s": self.timeout_s,
                "target_stations": self.target_stations,
            },
            "push": {
                "targets": self.notify_targets,
                "unlock": self.notify_unlock,
            },
        }

    @property
    def valid(self) -> bool:
        """Return whether the profile can show a ring and some media."""
        return bool(
            self.name
            and self.trigger_entity
            and self.camera_entity
            and self.trigger_kind in TRIGGER_KINDS
        )


class DoorbellAdapter:
    """Provider-specific matching and stream preparation."""

    adapter_id = ADAPTER_GENERIC

    def score(
        self,
        hass: HomeAssistant,
        camera_entity: str,
        camera_platform: str,
        related_entities: list[er.RegistryEntry],
    ) -> int:
        """Score how well this adapter fits the selected camera."""
        if not camera_entity or not camera_platform:
            return 0
        if self.adapter_id == ADAPTER_GENERIC:
            return 10
        return 0

    async def async_prepare(
        self,
        hass: HomeAssistant,
        profile: DoorbellProfile,
        *,
        context: Context | None = None,
    ) -> None:
        """Prepare a sleeping provider without opening any lock."""
        if profile.prepare_script:
            await hass.services.async_call(
                "script",
                "turn_on",
                {"entity_id": profile.prepare_script},
                blocking=True,
                context=context,
            )


EUFY_RELOAD_COOLDOWN_S = 600.0


def _find_eufy_stream_status_entity(
    hass: HomeAssistant, camera_entity: str
) -> str | None:
    """Find the eufy_security stream_status sensor on the same device as the camera."""
    ent_reg = er.async_get(hass)
    cam_entry = ent_reg.async_get(camera_entity)
    if cam_entry is None or not cam_entry.device_id:
        return None
    for entry in er.async_entries_for_device(
        ent_reg, cam_entry.device_id, include_disabled_entities=False
    ):
        if entry.platform != "eufy_security":
            continue
        uid = (entry.unique_id or "").lower()
        tkey = (entry.translation_key or "").lower()
        eid = entry.entity_id.lower()
        if (
            uid.endswith("stream_status")
            or tkey.endswith("stream_status")
            or eid.endswith("_stream_status")
        ):
            return entry.entity_id
    return None


def _is_eufy_streaming(hass: HomeAssistant, status_entity: str | None) -> bool:
    """Return True if the Eufy stream_status entity currently reports STREAMING."""
    if not status_entity:
        return False
    state = hass.states.get(status_entity)
    if state is None:
        return False
    val = str(state.state or "").strip().lower()
    return val == "streaming" or val.endswith(".streaming")


def _eufy_config_entry_id(hass: HomeAssistant, camera_entity: str) -> str | None:
    """Resolve the eufy_security config_entry_id for the camera."""
    cam_entry = er.async_get(hass).async_get(camera_entity)
    if cam_entry is not None and cam_entry.config_entry_id:
        return cam_entry.config_entry_id
    entries = hass.config_entries.async_entries("eufy_security")
    return entries[0].entry_id if entries else None


def _is_already_running_error(err: Exception) -> bool:
    low = str(err).lower()
    return "already_running" in low or "already running" in low


def _is_broken_connection_error(err: Exception) -> bool:
    return "connection to add-on was broken" in str(err).lower()


class EufyDoorbellAdapter(DoorbellAdapter):
    """Wake Eufy P2P streams; nothing Eufy-specific reaches the card."""

    adapter_id = ADAPTER_EUFY

    def __init__(self) -> None:
        """Track per-profile reload timestamps to prevent reload loops."""
        self._last_reload_at: dict[str, float] = {}

    def score(
        self,
        hass: HomeAssistant,
        camera_entity: str,
        camera_platform: str,
        related_entities: list[er.RegistryEntry],
    ) -> int:
        return 100 if camera_platform == "eufy_security" else 0

    async def async_prepare(
        self,
        hass: HomeAssistant,
        profile: DoorbellProfile,
        *,
        context: Context | None = None,
    ) -> None:
        if profile.prepare_script:
            await super().async_prepare(hass, profile, context=context)
            return
        service = ("eufy_security", "start_p2p_livestream")
        if not hass.services.has_service(*service):
            return
        camera = hass.states.get(profile.camera_entity)
        if camera is not None and camera.state == "streaming":
            return
        status_entity = _find_eufy_stream_status_entity(hass, profile.camera_entity)
        if _is_eufy_streaming(hass, status_entity):
            return

        async def _call_start() -> None:
            await hass.services.async_call(
                service[0],
                service[1],
                {},
                target={"entity_id": profile.camera_entity},
                blocking=True,
                context=context,
            )

        restarted = False
        reloaded = False
        while True:
            try:
                await _call_start()
                return
            except Exception as err:
                if (
                    not restarted
                    and _is_already_running_error(err)
                    and not _is_eufy_streaming(hass, status_entity)
                    and hass.services.has_service("eufy_security", "stop_p2p_livestream")
                ):
                    restarted = True
                    await hass.services.async_call(
                        "eufy_security",
                        "stop_p2p_livestream",
                        {},
                        target={"entity_id": profile.camera_entity},
                        blocking=True,
                        context=context,
                    )
                    continue
                if not reloaded and _is_broken_connection_error(err):
                    now = time.monotonic()
                    last = self._last_reload_at.get(profile.id, float("-inf"))
                    if now - last < EUFY_RELOAD_COOLDOWN_S:
                        _LOGGER.warning(
                            "Doorbell %s: eufy_security reload skipped (cooldown active)",
                            profile.name,
                        )
                        raise
                    entry_id = _eufy_config_entry_id(hass, profile.camera_entity)
                    if entry_id:
                        reloaded = True
                        self._last_reload_at[profile.id] = now
                        _LOGGER.warning(
                            "Doorbell %s: connection to eufy_security add-on broken, reloading integration",
                            profile.name,
                        )
                        await hass.config_entries.async_reload(entry_id)
                        continue
                raise


ADAPTER_REGISTRY = {
    ADAPTER_GENERIC: DoorbellAdapter(),
    ADAPTER_EUFY: EufyDoorbellAdapter(),
}


def migrate_legacy_doorbell(options: dict[str, Any]) -> list[dict[str, Any]]:
    """Turn v2.45.0's singleton settings into the first profile."""
    stored = options.get(CONF_DOORBELL_PROFILES)
    if isinstance(stored, list):
        return [item for item in stored if isinstance(item, dict)]
    if not options.get(CONF_DOORBELL_ENABLED):
        return []
    trigger = str(options.get(CONF_DOORBELL_RING_ENTITY) or "").strip()
    camera = str(options.get(CONF_DOORBELL_CAMERA_ENTITY) or "").strip()
    if not trigger or not camera:
        return []
    return [
        {
            "id": "doorbell_primary",
            "enabled": True,
            "name": "Türklingel",
            "adapter": ADAPTER_EUFY
            if "turklingel" in camera.casefold() or "eufy" in camera.casefold()
            else ADAPTER_GENERIC,
            "trigger": {
                "entity_id": trigger,
                "kind": trigger.partition(".")[0],
                "state": "on",
                "event_type": "",
            },
            "poster": {
                "image_entity": options.get(CONF_DOORBELL_IMAGE_ENTITY) or "",
                "fallback_camera": camera,
            },
            "live": {
                "camera_entity": camera,
                "go2rtc_stream": options.get(CONF_DOORBELL_STREAM) or "",
            },
            "actions": {
                "prepare_script": "",
                "unlock_script": options.get(CONF_DOORBELL_UNLOCK_SCRIPT) or "",
            },
            "presentation": {
                "timeout_s": options.get(CONF_DOORBELL_TIMEOUT)
                or DEFAULT_DOORBELL_TIMEOUT,
                "target_stations": [],
            },
        }
    ]


def normalize_profiles(options: dict[str, Any]) -> list[DoorbellProfile]:
    """Parse stored/migrated profiles, dropping only clearly invalid entries."""
    profiles = [
        DoorbellProfile.from_dict(item) for item in migrate_legacy_doorbell(options)
    ]
    return [profile for profile in profiles if profile.valid]


def push_data(hass: HomeAssistant, profile: DoorbellProfile) -> dict[str, Any]:
    """Companion-app notification: picture, live camera, buttons, time-sensitive."""
    image = (
        f"/api/image_proxy/{profile.image_entity}"
        if profile.image_entity
        else f"/api/camera_proxy/{profile.camera_entity}"
    )
    panels = hass.data.get(frontend.DATA_PANELS) or {}
    open_url = "/chatassistant-app" if "chatassistant-app" in panels else "/"
    actions: list[dict[str, Any]] = [
        {"action": "URI", "title": "Ansehen", "uri": open_url},
    ]
    if profile.notify_unlock and profile.unlock_script:
        actions.append(
            {
                "action": f"{PUSH_UNLOCK_PREFIX}{profile.id}",
                "title": "Tür öffnen",
                "destructive": True,
                "authenticationRequired": True,
            }
        )
    return {
        "title": profile.name,
        "message": "Es hat geklingelt.",
        "data": {
            "tag": f"chatassistant_doorbell_{profile.id}",
            "group": "chatassistant_doorbell",
            "entity_id": profile.camera_entity,
            "image": image,
            "url": open_url,
            "clickAction": open_url,
            "actions": actions,
            "push": {"interruption-level": "time-sensitive"},
            "ttl": 0,
            "priority": "high",
            "channel": "ChatAssistant Türklingel",
        },
    }


def profile_payload(
    profile: DoorbellProfile, state: Any, adapter_action: str
) -> dict[str, Any]:
    """Normalized event sent to every selected ChatAssistant station."""
    changed = state.last_changed.timestamp()
    return _payload(profile, changed, str(state.context.id or changed), adapter_action)


def _payload(
    profile: DoorbellProfile, changed: float, key: str, adapter_action: str
) -> dict[str, Any]:
    return {
        "event_type": "doorbell_incoming",
        "profile_id": profile.id,
        "event_id": f"{profile.id}:{key}",
        "title": profile.name,
        "ring_entity": profile.trigger_entity,
        "camera_entity": profile.camera_entity,
        "image_entity": profile.image_entity,
        "stream": profile.stream,
        "unlock_script": profile.unlock_script,
        "timeout_seconds": profile.timeout_s,
        "ringing": True,
        "ring_changed_at": changed,
        "adapter": profile.adapter,
        "prepare": adapter_action,
    }


class DoorbellManager:
    """Listeners, provider adapters and active-ring replay per profile."""

    def __init__(
        self,
        hass: HomeAssistant,
        deliver: Callable[[DoorbellProfile, dict[str, Any]], int | None],
    ) -> None:
        self.hass = hass
        self._deliver = deliver
        self.profiles: list[DoorbellProfile] = []
        self._unsubs: dict[str, CALLBACK_TYPE] = {}
        self._active: dict[str, dict[str, Any]] = {}
        self._last_events: dict[str, str] = {}
        self._camera_prepared_at: dict[str, float] = {}
        self._camera_preparing: set[str] = set()
        self._action_unsub: CALLBACK_TYPE | None = None

    def configure(self, options: dict[str, Any]) -> list[DoorbellProfile]:
        """Replace all profiles and listeners after a config-entry reload."""
        self.async_stop()
        self.profiles = normalize_profiles(options)
        self._camera_prepared_at = {
            profile.id: self._camera_prepared_at[profile.id]
            for profile in self.profiles
            if profile.id in self._camera_prepared_at
        }
        for profile in self.profiles:
            if not profile.enabled:
                continue
            self._unsubs[profile.id] = async_track_state_change_event(
                self.hass, [profile.trigger_entity], self._on_state
            )
        if any(
            profile.enabled and profile.notify_unlock and profile.unlock_script
            for profile in self.profiles
        ):
            self._action_unsub = self.hass.bus.async_listen(
                MOBILE_ACTION_EVENT, self._on_push_action
            )
        return self.profiles

    @callback
    def _on_state(self, event: Event) -> None:
        entity_id = event.data.get("entity_id")
        new_state = event.data.get("new_state")
        old_state = event.data.get("old_state")
        if new_state is None or not entity_id:
            return
        for profile in self.profiles:
            if not profile.enabled or profile.trigger_entity != entity_id:
                continue
            if profile.trigger_kind == TRIGGER_BINARY:
                if new_state.state != profile.trigger_state:
                    continue
                if old_state is not None and old_state.state == profile.trigger_state:
                    continue
            else:
                if old_state is None and not profile.trigger_event_type:
                    continue
                event_type = str(new_state.attributes.get("event_type") or "")
                if (
                    profile.trigger_event_type
                    and event_type != profile.trigger_event_type
                ):
                    continue
            payload = profile_payload(
                profile,
                new_state,
                "wake" if profile.adapter == ADAPTER_EUFY else "none",
            )
            if self._last_events.get(profile.id) == payload["event_id"]:
                continue
            self._last_events[profile.id] = payload["event_id"]
            self._active[profile.id] = payload
            self._ring(profile, payload, test=False)

    def _ring(
        self, profile: DoorbellProfile, payload: dict[str, Any], *, test: bool
    ) -> tuple[int, asyncio.Task[list[dict[str, str]]] | None]:
        """Deliver one ring to stations and phones and log what happened.

        The bus event lands in the logbook (v2.64.1, C9), so a ring that
        showed nothing can be traced afterwards: how many ChatAssistant
        pages were open and which phones the push went to. A test ring
        fires action ``test_ring``, so automations on ``ring`` stay quiet.
        """
        stations = int(self._deliver(profile, payload) or 0)
        self.hass.bus.async_fire(
            EVENT_DOORBELL,
            {
                "action": "test_ring" if test else "ring",
                "profile_id": profile.id,
                "profile_name": profile.name,
                "adapter": profile.adapter,
                "ring_entity": profile.trigger_entity,
                "camera_entity": profile.camera_entity,
                "stations": stations,
                "push_targets": list(profile.notify_targets),
            },
        )
        _LOGGER.info(
            "Doorbell %s%s: shown on %d open station(s), push to %s",
            profile.name,
            " (test)" if test else "",
            stations,
            ", ".join(profile.notify_targets) or "nobody",
        )
        self.hass.async_create_task(
            self._async_prepare(profile),
            name=f"chatassistant_doorbell_prepare_{profile.id}",
        )
        if not profile.notify_targets:
            return stations, None
        return stations, self.hass.async_create_task(
            self._async_push(profile, test=test),
            name=f"chatassistant_doorbell_push_{profile.id}",
        )

    async def async_test_ring(
        self, profile_id: str | None = None, *, push: bool = True
    ) -> dict[str, Any]:
        """Ring once without the real button (service test_doorbell)."""
        enabled = [p for p in self.profiles if p.enabled]
        profile = next(
            (p for p in enabled if not profile_id or p.id == profile_id), None
        )
        if profile is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="doorbell_profile_missing",
                translation_placeholders={"profile": profile_id or "-"},
            )
        if not push:
            profile = replace(profile, notify_targets=[])
        payload = _payload(
            profile,
            time.time(),
            f"test-{uuid.uuid4().hex[:8]}",
            "wake" if profile.adapter == ADAPTER_EUFY else "none",
        )
        payload["test"] = True
        try:
            stations, task = self._ring(profile, payload, test=True)
        except Exception:  # noqa: BLE001 - station delivery may fail
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="doorbell_test_failed"
            ) from None
        results = await task if task is not None else []
        return {"profile": profile.id, "stations": stations, "push": results}

    async def _async_push(
        self, profile: DoorbellProfile, *, test: bool = False
    ) -> list[dict[str, str]]:
        """Phone push for when no HA page is open (v2.56.0).

        Each result is fired as action ``push`` so the logbook shows whether
        Home Assistant accepted the notification (v2.64.1).
        """
        data = push_data(self.hass, profile)
        if test:
            data["title"] = f"{data['title']} (Test)"
        results: list[dict[str, str]] = []
        for target in profile.notify_targets:
            result, detail = "sent", ""
            if not self.hass.services.has_service("notify", target):
                _LOGGER.warning(
                    "Doorbell %s: notify.%s does not exist", profile.name, target
                )
                result = "missing"
            else:
                try:
                    await self.hass.services.async_call(
                        "notify", target, data, blocking=True
                    )
                except Exception as err:  # noqa: BLE001 - notify providers vary
                    # Provider messages can contain notification text or credentials.
                    result, detail = "failed", type(err).__name__
                    _LOGGER.warning(
                        "Doorbell %s: push to %s failed: %s",
                        profile.name,
                        target,
                        detail,
                    )
            results.append({"target": target, "result": result, "error": detail})
            self.hass.bus.async_fire(
                EVENT_DOORBELL,
                {
                    "action": "push",
                    "profile_id": profile.id,
                    "profile_name": profile.name,
                    "target": target,
                    "result": result,
                    "error": detail,
                    "test": test,
                },
            )
        return results

    @callback
    def _on_push_action(self, event: Event) -> None:
        """Open the door from the push, only during a ring that is still on."""
        action = str(event.data.get("action") or "")
        if not action.startswith(PUSH_UNLOCK_PREFIX):
            return
        profile_id = action.removeprefix(PUSH_UNLOCK_PREFIX)
        profile = next((p for p in self.profiles if p.id == profile_id), None)
        if (
            profile is None
            or not profile.enabled
            or not profile.notify_unlock
            or not profile.unlock_script
        ):
            return
        payload = self._active.get(profile.id)
        age = time.time() - float((payload or {}).get("ring_changed_at") or 0)
        if payload is None or age > PUSH_UNLOCK_WINDOW_S:
            _LOGGER.warning(
                "Doorbell %s: push unlock ignored, ring is %.0f s old",
                profile.name,
                age,
            )
            return
        _LOGGER.info("Doorbell %s: door opened from phone push", profile.name)
        self.hass.async_create_task(
            self.hass.services.async_call(
                "script",
                "turn_on",
                {"entity_id": profile.unlock_script},
                blocking=False,
            ),
            name=f"chatassistant_doorbell_unlock_{profile.id}",
        )

    async def async_prepare_camera(
        self, profile: DoorbellProfile, *, context: Context
    ) -> bool:
        """Wake a camera for live viewing without producing a ring."""
        now = time.monotonic()
        previous = self._camera_prepared_at.get(profile.id, float("-inf"))
        if now - previous < 30:
            return False
        return await self._async_prepare(profile, context=context)

    async def _async_prepare(
        self, profile: DoorbellProfile, *, context: Context | None = None
    ) -> bool:
        if profile.id in self._camera_preparing:
            return False
        self._camera_prepared_at[profile.id] = time.monotonic()
        self._camera_preparing.add(profile.id)
        adapter = ADAPTER_REGISTRY.get(
            profile.adapter, ADAPTER_REGISTRY[ADAPTER_GENERIC]
        )
        try:
            await adapter.async_prepare(self.hass, profile, context=context)
        except (HomeAssistantError, ValueError, TypeError) as err:
            _LOGGER.warning(
                "Doorbell %s could not prepare: %s",
                profile.name,
                redact_sensitive_text(err),
            )
        except Exception as err:  # noqa: BLE001 - provider services raise own types
            # Eufy raises FailedCommandException (not a HomeAssistantError) when
            # another automation already started the stream; the ring must go on
            # and the background task must not end with an unretrieved error.
            if "already_running" in str(err):
                _LOGGER.debug("Doorbell %s: stream already running", profile.name)
            else:
                _LOGGER.warning(
                    "Doorbell %s could not prepare: %s",
                    profile.name,
                    redact_sensitive_text(err),
                )
        finally:
            self._camera_preparing.discard(profile.id)
        return True

    def active_payloads(self, station_id: str | None = None) -> list[dict[str, Any]]:
        """Replay rings that are still active to a station reconnecting now."""
        out: list[dict[str, Any]] = []
        now = time.time()
        for profile in self.profiles:
            if (
                station_id
                and profile.target_stations
                and station_id not in profile.target_stations
            ):
                continue
            payload = self._active.get(profile.id)
            if payload is None:
                continue
            state = self.hass.states.get(profile.trigger_entity)
            age = now - float(payload.get("ring_changed_at") or 0)
            if age > profile.timeout_s:
                self._active.pop(profile.id, None)
                continue
            if profile.trigger_kind == TRIGGER_BINARY and (
                state is None or state.state != profile.trigger_state
            ):
                self._active.pop(profile.id, None)
                continue
            out.append(payload)
        return out

    @callback
    def async_stop(self) -> None:
        for unsub in self._unsubs.values():
            unsub()
        self._unsubs.clear()
        if self._action_unsub is not None:
            self._action_unsub()
            self._action_unsub = None
        self._active.clear()
        self._last_events.clear()


def discovery_candidates(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Suggest cameras, triggers and images without changing configuration."""
    entity_registry = er.async_get(hass)
    device_registry = dr.async_get(hass)
    entries = list(entity_registry.entities.values())
    by_device: dict[str, list[er.RegistryEntry]] = {}
    for entry in entries:
        if entry.device_id:
            by_device.setdefault(entry.device_id, []).append(entry)
    triggers: list[er.RegistryEntry] = []
    images: list[er.RegistryEntry] = []
    for entry in entries:
        if entry.domain in ("binary_sensor", "event"):
            triggers.append(entry)
        elif entry.domain == "image":
            images.append(entry)
    candidates: list[dict[str, Any]] = []
    for camera in (entry for entry in entries if entry.domain == "camera"):
        related = by_device.get(camera.device_id or "", [])
        device = (
            device_registry.async_get(camera.device_id) if camera.device_id else None
        )
        area_id = camera.area_id or (device.area_id if device else None)
        labels = " ".join(
            filter(
                None,
                [
                    camera.original_name,
                    camera.name,
                    camera.entity_id,
                    device.manufacturer if device else "",
                    device.model if device else "",
                ],
            )
        )

        camera_device_id = camera.device_id
        camera_area_id = area_id

        def trigger_score(
            item: er.RegistryEntry,
            device_id: str | None = camera_device_id,
            item_area_id: str | None = camera_area_id,
        ) -> tuple[int, str]:
            score = 0
            reasons: list[str] = []
            if device_id and item.device_id == device_id:
                score += 100
                reasons.append("same device")
            if item_area_id and item.area_id == item_area_id:
                score += 25
                reasons.append("same area")
            name = " ".join(
                str(value or "")
                for value in (item.original_name, item.name, item.entity_id)
            )
            if _confidence_name(name):
                score += 30
                reasons.append("doorbell name")
            if item.domain == "event":
                score += 10
                reasons.append("event entity")
            return score, ", ".join(reasons)

        trigger_rows = sorted(
            (
                (trigger_score(item)[0], trigger_score(item)[1], item)
                for item in triggers
            ),
            key=lambda row: row[0],
            reverse=True,
        )
        trigger_entry = (
            trigger_rows[0][2] if trigger_rows and trigger_rows[0][0] >= 50 else None
        )
        trigger_reason = trigger_rows[0][1] if trigger_entry is not None else ""
        trigger_event_types: list[str] = []
        trigger_event_type = ""
        if trigger_entry is not None and trigger_entry.domain == "event":
            state = hass.states.get(trigger_entry.entity_id)
            raw_types = state.attributes.get("event_types") if state is not None else []
            if isinstance(raw_types, list):
                trigger_event_types = [str(value) for value in raw_types]
            if len(trigger_event_types) == 1:
                trigger_event_type = trigger_event_types[0]
        image_entry = next(
            (
                item
                for item in images
                if camera.device_id and item.device_id == camera.device_id
            ),
            None,
        )
        if image_entry is None and area_id:
            image_entry = next(
                (item for item in images if item.area_id == area_id), None
            )
        adapter = max(
            ADAPTER_REGISTRY.values(),
            key=lambda candidate: candidate.score(
                hass, camera.entity_id, camera.platform, related
            ),
        )
        score = adapter.score(hass, camera.entity_id, camera.platform, related)
        if trigger_entry is not None:
            score += trigger_rows[0][0]
        candidates.append(
            {
                "camera_entity": camera.entity_id,
                "name": camera.name or camera.original_name or camera.entity_id,
                "manufacturer": device.manufacturer if device else "",
                "model": device.model if device else "",
                "area_id": area_id or "",
                "adapter": adapter.adapter_id,
                "trigger_entity": trigger_entry.entity_id if trigger_entry else "",
                "trigger_kind": trigger_entry.domain if trigger_entry else "",
                "trigger_event_type": trigger_event_type,
                "trigger_event_types": trigger_event_types,
                "trigger_reason": trigger_reason,
                "image_entity": image_entry.entity_id if image_entry else "",
                "confidence": min(100, score),
                "source_description": labels,
            }
        )
    candidates.sort(key=lambda item: item["confidence"], reverse=True)
    return candidates
