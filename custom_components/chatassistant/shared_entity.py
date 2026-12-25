"""Entities that show the shared sensors of a friend's home (v1.2.0)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

# HA 2026.2 defines the class here, newer versions re-export it.
from homeassistant.components.binary_sensor import (  # type: ignore[attr-defined]
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.components.homeassistant.exposed_entities import async_expose_entity
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, SIGNAL_SHARED_ENTITIES
from .entity import ChatAssistantEntity
from .runtime_data import ChatAssistantConfigEntry
from .session_manager import SessionManager
from .shared_entities import SharedItem

ASSISTANTS = ("conversation", "cloud.alexa", "cloud.google_assistant")


class SharedEntity(ChatAssistantEntity):
    """A sensor of another home; it has its own device named after the friend."""

    _attr_should_poll = False

    def __init__(
        self, manager: SessionManager, entry_id: str, friend_id: str, item: SharedItem
    ) -> None:
        super().__init__(manager, entry_id, f"shared_{friend_id}_{item.id}")
        self.friend_id = friend_id
        self.shape = item.shape
        self._attr_name = item.name

    @property
    def item(self) -> SharedItem | None:
        """The last value, as long as it is recent enough."""
        sharing = self._manager.remote.sharing
        home = sharing.homes.get(self.friend_id) if sharing else None
        return home.items.get(self.shape.id) if home and home.fresh else None

    @property
    def available(self) -> bool:
        """Unavailable over there, or nothing heard for a while."""
        item = self.item
        return item is not None and item.state is not None

    @property
    def device_info(self) -> DeviceInfo:
        """One device per friend."""
        friend = self._manager.friends.friends.get(self.friend_id)
        return DeviceInfo(
            identifiers={(DOMAIN, device_key(self._entry_id, self.friend_id))},
            name=friend.name if friend else None,
            manufacturer="ChatAssistant",
        )

    async def async_added_to_hass(self) -> None:
        """Follow the lists of the friend and keep the name away from AI."""
        self.async_on_remove(
            async_dispatcher_connect(self.hass, SIGNAL_SHARED_ENTITIES, self._updated)
        )
        options = self.registry_entry.options if self.registry_entry else {}
        for assistant in ASSISTANTS:
            # Home Assistant would expose many sensors by itself. Names come
            # from another home, so an admin here has to choose them.
            if "should_expose" not in options.get(assistant, {}):
                async_expose_entity(self.hass, assistant, self.entity_id, False)

    @callback
    def rename(self, item: SharedItem) -> bool:
        """Take over a new name in place; False if more than that is new.

        A new entity would switch from unavailable to on and start automations.
        """
        if self.shape == item.shape:
            return True
        if (
            replace(self.shape, name=item.name) != item.shape
            or self.hass is None
            or self.registry_entry is None
        ):
            return False
        registry = er.async_get(self.hass)
        # A disabled entity does not notice when its entity ID changes
        entity_id = registry.async_get_entity_id(
            item.kind, DOMAIN, self.registry_entry.unique_id
        )
        if entity_id is None:
            return False
        self.shape = item.shape
        self._attr_name = item.name
        registry.async_update_entity(entity_id, original_name=item.name)
        return True

    @callback
    def _updated(self) -> None:
        self.async_write_ha_state()


class SharedBinarySensor(SharedEntity, BinarySensorEntity):
    """On or off in the other home."""

    def __init__(
        self, manager: SessionManager, entry_id: str, friend_id: str, item: SharedItem
    ) -> None:
        super().__init__(manager, entry_id, friend_id, item)
        if item.device_class:
            self._attr_device_class = BinarySensorDeviceClass(item.device_class)

    @property
    def is_on(self) -> bool | None:
        """Return the state in the other home."""
        item = self.item
        return bool(item.state) if item and item.state is not None else None


class SharedSensor(SharedEntity, SensorEntity):
    """A measurement from the other home."""

    def __init__(
        self, manager: SessionManager, entry_id: str, friend_id: str, item: SharedItem
    ) -> None:
        super().__init__(manager, entry_id, friend_id, item)
        self._attr_native_unit_of_measurement = item.unit
        if item.device_class:
            self._attr_device_class = SensorDeviceClass(item.device_class)
        if item.state_class:
            self._attr_state_class = SensorStateClass(item.state_class)

    @property
    def native_value(self) -> float | None:
        """Return the value in the other home."""
        item = self.item
        return item.state if item else None


def device_key(entry_id: str, friend_id: str) -> str:
    """Identifier of the device of one friend."""
    return f"{entry_id}_shared_{friend_id}"


@callback
def async_setup_shared(
    hass: HomeAssistant,
    entry: ChatAssistantConfigEntry,
    async_add_entities: AddEntitiesCallback,
    kind: str,
    entity_class: Callable[
        [SessionManager, str, str, SharedItem], SharedBinarySensor | SharedSensor
    ],
) -> None:
    """Add, replace and remove the entities of one platform as lists arrive."""
    manager = entry.runtime_data.session_manager
    prefix = f"{entry.entry_id}_shared_"
    known: dict[tuple[str, str], SharedBinarySensor | SharedSensor] = {}

    async def _replace(
        old: SharedBinarySensor | SharedSensor, new: SharedBinarySensor | SharedSensor
    ) -> None:
        # Unit and class are fixed once added; the registry keeps the
        # entity ID and the settings of the user
        await old.async_remove()
        async_add_entities([new])

    @callback
    def _sync() -> None:
        sharing = manager.remote.sharing
        wanted = {
            (friend_id, item.id): item
            for friend_id, home in (sharing.homes if sharing else {}).items()
            for item in home.items.values()
            if item.kind == kind
        }
        new: list[SharedBinarySensor | SharedSensor] = []
        for key, item in wanted.items():
            current = known.get(key)
            if current is not None and current.rename(item):
                continue
            entity = entity_class(manager, entry.entry_id, key[0], item)
            known[key] = entity
            if current is not None and current.hass is not None:
                entry.async_create_background_task(
                    hass, _replace(current, entity), "chatassistant_shared_replace"
                )
            else:
                new.append(entity)
        if new:
            async_add_entities(new)

        for key in known.keys() - wanted.keys():
            del known[key]
        unique_ids = {f"{prefix}{friend_id}_{item_id}" for friend_id, item_id in wanted}
        registry = er.async_get(hass)
        for reg_entry in er.async_entries_for_config_entry(registry, entry.entry_id):
            # Also what ended while Home Assistant was off
            if (
                reg_entry.domain == kind
                and reg_entry.unique_id.startswith(prefix)
                and reg_entry.unique_id not in unique_ids
            ):
                registry.async_remove(reg_entry.entity_id)
        _sync_devices(hass, entry, manager)

    _sync()
    entry.async_on_unload(async_dispatcher_connect(hass, SIGNAL_SHARED_ENTITIES, _sync))


@callback
def _sync_devices(
    hass: HomeAssistant, entry: ChatAssistantConfigEntry, manager: SessionManager
) -> None:
    """Rename the device with the friend, remove it with the last sharing."""
    sharing = manager.remote.sharing
    homes = sharing.homes if sharing else {}
    wanted = {device_key(entry.entry_id, friend_id): friend_id for friend_id in homes}
    devices = dr.async_get(hass)
    prefix = device_key(entry.entry_id, "")
    for device in dr.async_entries_for_config_entry(devices, entry.entry_id):
        for domain, key in device.identifiers:
            if domain != DOMAIN or not key.startswith(prefix):
                continue
            if key not in wanted:
                devices.async_remove_device(device.id)
            elif (
                friend := manager.friends.friends.get(wanted[key])
            ) and device.name != friend.name:
                devices.async_update_device(device.id, name=friend.name)
