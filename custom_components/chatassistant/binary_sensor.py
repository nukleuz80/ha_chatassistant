"""Binary sensor platform for ChatAssistant."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

# HA 2026.2 defines the class here, newer versions re-export it.
from homeassistant.components.binary_sensor import (  # type: ignore[attr-defined]
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .babyphone import PROFILES, SIGNAL_MONITOR, SIGNAL_PROFILES
from .const import (
    DOMAIN,
    SIGNAL_FRIENDS_UPDATED,
    SIGNAL_PHONE_UPDATED,
    SIGNAL_STATION_UPDATED,
    STATUS_IDLE,
    STATUS_RINGING,
)
from .entity import ChatAssistantEntity
from .friends import Friend
from .runtime_data import ChatAssistantConfigEntry
from .session_manager import SessionManager
from .versioning import compat_level

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ChatAssistantConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up ChatAssistant binary sensors from a config entry."""
    manager: SessionManager = entry.runtime_data.session_manager
    async_add_entities(
        [
            ChatAssistantRingingBinarySensor(manager, entry.entry_id),
            PhoneConnectedBinarySensor(manager, entry.entry_id),
            BabyphoneSensor(manager, entry.entry_id, "babyphone_active"),
            BabyphoneSensor(manager, entry.entry_id, "babyphone_noise"),
            *(SoundSensor(manager, entry.entry_id, profile) for profile in PROFILES),
        ]
    )

    @callback
    def enable_profiles(profiles: list[str]) -> None:
        """Enable only integration defaults. Preserve user and device settings."""
        registry = er.async_get(hass)
        enabled: list[SoundSensor] = []
        for profile in profiles:
            entity_id = registry.async_get_entity_id(
                "binary_sensor", DOMAIN, f"{entry.entry_id}_sound_{profile}"
            )
            reg = registry.async_get(entity_id) if entity_id else None
            if reg and reg.disabled_by is er.RegistryEntryDisabler.INTEGRATION:
                registry.async_update_entity(reg.entity_id, disabled_by=None)
                # Publish immediately, before Core's delayed config entry reload.
                enabled.append(SoundSensor(manager, entry.entry_id, profile))
        if enabled:
            async_add_entities(enabled)

    entry.async_on_unload(
        async_dispatcher_connect(hass, SIGNAL_PROFILES, enable_profiles)
    )

    # One "online" sensor per friend with its own Home Assistant (v2.20.0)
    prefix = f"{entry.entry_id}_friend_"
    known: dict[str, FriendOnlineBinarySensor] = {}

    async def _rename(old: FriendOnlineBinarySensor, friend: Friend) -> None:
        # The translated name is fixed once added: add it again, the
        # registry keeps its entity id and settings
        await old.async_remove()
        new = FriendOnlineBinarySensor(manager, entry.entry_id, friend)
        known[friend.friend_id] = new
        async_add_entities([new])

    @callback
    def _sync_friends() -> None:
        friends = {
            f.friend_id: f for f in manager.friends.friends.values() if f.kind == "ha"
        }
        new: list[FriendOnlineBinarySensor] = []
        for friend_id, friend in friends.items():
            current = known.get(friend_id)
            if current is None:
                current = FriendOnlineBinarySensor(manager, entry.entry_id, friend)
                known[friend_id] = current
                new.append(current)
            elif current.friend_name != friend.name and current.hass is not None:
                current.friend_name = friend.name
                entry.async_create_background_task(
                    hass, _rename(current, friend), "chatassistant_friend_sensor_rename"
                )
        if new:
            async_add_entities(new)
        registry = er.async_get(hass)
        for reg_entry in er.async_entries_for_config_entry(registry, entry.entry_id):
            if not reg_entry.unique_id.startswith(prefix):
                continue
            friend_id = reg_entry.unique_id.removeprefix(prefix)
            if friend_id not in friends:
                # Friend removed (also while Home Assistant was off)
                known.pop(friend_id, None)
                registry.async_remove(reg_entry.entity_id)

    _sync_friends()
    entry.async_on_unload(
        async_dispatcher_connect(hass, SIGNAL_FRIENDS_UPDATED, _sync_friends)
    )


class BabyphoneSensor(ChatAssistantEntity, BinarySensorEntity):
    """Optional aggregate state without station names or audio data."""

    _attr_entity_registry_enabled_default = False
    _attr_should_poll = False

    def __init__(self, manager: SessionManager, entry_id: str, key: str) -> None:
        super().__init__(manager, entry_id, key)
        self._attr_translation_key = key
        self._attr_device_class = (
            BinarySensorDeviceClass.SOUND
            if key == "babyphone_noise"
            else BinarySensorDeviceClass.RUNNING
        )

    @property
    def is_on(self) -> bool:
        monitors = self._manager.babyphones
        if self._attr_device_class == BinarySensorDeviceClass.SOUND:
            return monitors.noise is not None
        return any(s.ready for s in monitors.sessions.values())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose the current trigger without station IDs or audio."""
        if self._attr_device_class == BinarySensorDeviceClass.SOUND:
            return {"source": self._manager.babyphones.noise_source}
        return {}

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            async_dispatcher_connect(self.hass, SIGNAL_MONITOR, self.async_write_ha_state)
        )


class SoundSensor(BabyphoneSensor):
    """Combine active stations without exposing their identities."""

    def __init__(self, manager: SessionManager, entry_id: str, profile: str) -> None:
        super().__init__(manager, entry_id, f"sound_{profile}")
        self._attr_device_class = BinarySensorDeviceClass.SOUND
        self._attr_entity_registry_enabled_default = profile == "baby"
        self.profile = profile

    @property
    def is_on(self) -> bool:
        return bool(self.extra_state_attributes)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        for session in self._manager.babyphones.sessions.values():
            if self.profile in session.hits:
                return session.hits[self.profile]
        return {}


class ChatAssistantRingingBinarySensor(ChatAssistantEntity, BinarySensorEntity):
    """Binary sensor indicating if an intercom call is ringing anywhere in the house."""

    _attr_translation_key = "ringing"
    _attr_icon = "mdi:phone-ring"
    _unrecorded_attributes = frozenset({"ringing_stations"})

    def __init__(self, manager: SessionManager, entry_id: str) -> None:
        super().__init__(manager, entry_id, "ringing")

    @property
    def is_on(self) -> bool:
        """Return true if any station is currently in ringing state."""
        return any(
            s.get("status") == STATUS_RINGING for s in self._manager.list_stations()
        )

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return ringing details."""
        ringing_stations = [
            s for s in self._manager.list_stations() if s.get("status") == STATUS_RINGING
        ]
        return {
            "ringing_stations": ringing_stations,
        }

    async def async_added_to_hass(self) -> None:
        """Register dispatcher callback when added to hass."""
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                SIGNAL_STATION_UPDATED,
                self._handle_update,
            )
        )

    @callback
    def _handle_update(self) -> None:
        """Handle state update from SessionManager."""
        self.async_write_ha_state()


def _iso(stamp: float | None) -> str | None:
    if not stamp:
        return None
    return datetime.fromtimestamp(stamp, UTC).isoformat()


class FriendOnlineBinarySensor(ChatAssistantEntity, BinarySensorEntity):
    """Whether a friend's Home Assistant is reachable (checked every 5 minutes).

    Personal friends start disabled: entities are visible to every user,
    their owner can switch the sensor on.
    """

    _attr_translation_key = "friend_online"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_should_poll = False

    def __init__(self, manager: SessionManager, entry_id: str, friend: Friend) -> None:
        super().__init__(manager, entry_id, f"friend_{friend.friend_id}")
        self.friend_id = friend.friend_id
        self._station_id = friend.station_id
        self.friend_name = friend.name
        self._attr_translation_placeholders = {"name": friend.name}
        self._attr_entity_registry_enabled_default = friend.owner is None

    @property
    def available(self) -> bool:
        """Return whether the friend's reachability is known."""
        station = self._manager.get_station(self._station_id)
        # A new station has online=False but still has its default availability.
        return station is not None and (
            station.online or station.availability == "offline"
        )

    @property
    def is_on(self) -> bool:
        """Return whether the friend was last seen online."""
        station = self._manager.get_station(self._station_id)
        return bool(station and station.online)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """When it was last reachable, availability and whether a call with it is running."""
        station = self._manager.get_station(self._station_id)
        friend = self._manager.friends.friends.get(self.friend_id)
        avail = station.availability if station else "offline"
        hide_seen = avail == "hidden" or (
            friend is not None and friend.visibility == "hide"
        )
        return {
            "last_seen": None if hide_seen else _iso(station.last_seen if station else None),
            "last_talked": _iso(friend.last_talked if friend else None),
            "in_call": bool(station and station.status != STATUS_IDLE),
            "shared": bool(friend and friend.owner is None),
            # Version of the friend's ChatAssistant and how well it fits (v2.49.0)
            "version": station.version if station else None,
            "version_status": compat_level(
                {
                    "version": station.version,
                    "protocol": station.protocol,
                    "min_protocol": station.min_protocol,
                    "features": station.features,
                },
                self._manager.version,
            )
            if station
            else "unknown",
            "availability": avail,
        }

    async def async_added_to_hass(self) -> None:
        """Follow station and friend changes."""
        self.async_on_remove(
            async_dispatcher_connect(self.hass, SIGNAL_STATION_UPDATED, self._handle_update)
        )

    @callback
    def _handle_update(self) -> None:
        if self.friend_id in self._manager.friends.friends:
            self.async_write_ha_state()  # removed friends: the platform removes it


class PhoneConnectedBinarySensor(ChatAssistantEntity, BinarySensorEntity):
    """Landline ready: the app answers and is registered at the FRITZ!Box (v2.32.0)."""

    _attr_translation_key = "phone_connected"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(self, manager: SessionManager, entry_id: str) -> None:
        """Attach to the hub device."""
        super().__init__(manager, entry_id, "phone_connected")

    @property
    def available(self) -> bool:
        """Return whether the enabled app has a known reachability result."""
        phone = self._manager.phone
        return phone.enabled and (phone.connected or phone.error == "ami_unreachable")

    @property
    def is_on(self) -> bool | None:
        """Return the registration state when the app is reachable."""
        phone = self._manager.phone
        return phone.registered if phone.connected else False

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Connection details and the number of running calls."""
        status = self._manager.phone.status()
        return {
            "app_connected": status["connected"],
            "registered": status["registered"],
            "fritz_reachable": status["fritz_reachable"],
            "fritz_error": status["fritz_error"],
            "lines": status["lines"],
            "error": status["error"],
            "calls": status["calls"],
            "phonebook_contacts": status["phonebook"]["count"],
            "phonebook_error": status["phonebook"]["error"],
        }

    async def async_added_to_hass(self) -> None:
        """Follow the phone state."""
        self.async_on_remove(
            async_dispatcher_connect(self.hass, SIGNAL_PHONE_UPDATED, self.async_write_ha_state)
        )
