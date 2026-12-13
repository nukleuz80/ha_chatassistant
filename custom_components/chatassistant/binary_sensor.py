"""Binary sensor platform for ChatAssistant."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.loader import async_get_loaded_integration

from .const import (
    DOMAIN,
    SIGNAL_FRIENDS_UPDATED,
    SIGNAL_PHONE_UPDATED,
    SIGNAL_STATION_UPDATED,
    STATUS_IDLE,
    STATUS_RINGING,
)
from .friends import Friend
from .runtime_data import ChatAssistantConfigEntry
from .session_manager import SessionManager
from .versioning import compat_level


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
        ]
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


class ChatAssistantRingingBinarySensor(BinarySensorEntity):
    """Binary sensor indicating if an intercom call is ringing anywhere in the house."""

    _attr_has_entity_name = True
    _attr_translation_key = "ringing"
    _attr_icon = "mdi:phone-ring"
    _unrecorded_attributes = frozenset({"ringing_stations"})

    def __init__(self, manager: SessionManager, entry_id: str) -> None:
        self._manager = manager
        self._entry_id = entry_id
        self._attr_unique_id = f"{entry_id}_ringing"

    @property
    def device_info(self) -> DeviceInfo:
        """Return device registry info."""
        return DeviceInfo(
            identifiers={(DOMAIN, self._entry_id)},
            name="ChatAssistant Hub",
            manufacturer="Home Assistant Community",
            model="ChatAssistant E2EE Intercom",
            sw_version=str(async_get_loaded_integration(self.hass, DOMAIN).version),
        )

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


class FriendOnlineBinarySensor(BinarySensorEntity):
    """Whether a friend's Home Assistant is reachable (checked every 5 minutes).

    Personal friends start disabled: entities are visible to every user,
    their owner can switch the sensor on.
    """

    _attr_has_entity_name = True
    _attr_translation_key = "friend_online"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_should_poll = False

    def __init__(self, manager: SessionManager, entry_id: str, friend: Friend) -> None:
        self._manager = manager
        self._entry_id = entry_id
        self.friend_id = friend.friend_id
        self._station_id = friend.station_id
        self._attr_unique_id = f"{entry_id}_friend_{friend.friend_id}"
        self.friend_name = friend.name
        self._attr_translation_placeholders = {"name": friend.name}
        self._attr_entity_registry_enabled_default = friend.owner is None

    @property
    def device_info(self) -> DeviceInfo:
        """Belongs to the hub device."""
        return DeviceInfo(identifiers={(DOMAIN, self._entry_id)})

    @property
    def is_on(self) -> bool:
        """True while the friend answered the last check."""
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


class PhoneConnectedBinarySensor(BinarySensorEntity):
    """Landline ready: the app answers and is registered at the FRITZ!Box (v2.32.0)."""

    _attr_has_entity_name = True
    _attr_translation_key = "phone_connected"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(self, manager: SessionManager, entry_id: str) -> None:
        """Attach to the hub device."""
        self._manager = manager
        self._entry_id = entry_id
        self._attr_unique_id = f"{entry_id}_phone_connected"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry_id)})

    @property
    def available(self) -> bool:
        """Only while telephony is switched on in the options."""
        return self._manager.phone.enabled

    @property
    def is_on(self) -> bool:
        """App reachable and registered (or without a FRITZ!Box account yet)."""
        phone = self._manager.phone
        return phone.connected and phone.registered is True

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
