"""Tests for Bronze PR 7: shared ChatAssistantEntity base and stable IDs (#122)."""

from __future__ import annotations

from unittest.mock import MagicMock

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.chatassistant.binary_sensor import (
    BabyphoneSensor,
    ChatAssistantRingingBinarySensor,
    FriendOnlineBinarySensor,
    PhoneConnectedBinarySensor,
)
from custom_components.chatassistant.const import (
    CONF_MESSAGE_STATS_ENABLED,
    CONF_STATS_SENSORS,
    DOMAIN,
)
from custom_components.chatassistant.entity import ChatAssistantEntity
from custom_components.chatassistant.friends import Friend
from custom_components.chatassistant.media_player import BabyphoneMusicPlayer
from custom_components.chatassistant.select import ChatAssistantHubPresenceSelect
from custom_components.chatassistant.sensor import (
    ChatAssistantActiveCallsSensor,
    ChatAssistantBaseSensor,
    ChatAssistantLastCallSummarySensor,
    ChatAssistantOnlineStationsSensor,
    ChatAssistantStatsSensor,
)
from custom_components.chatassistant.switch import BabyphoneMusicSwitch, QuietSwitch
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.setup import async_setup_component


def test_all_platform_entities_inherit_shared_base() -> None:
    """All platform entity classes inherit from ChatAssistantEntity."""
    entity_classes = (
        ChatAssistantBaseSensor,
        ChatAssistantOnlineStationsSensor,
        ChatAssistantActiveCallsSensor,
        ChatAssistantLastCallSummarySensor,
        ChatAssistantStatsSensor,
        BabyphoneSensor,
        ChatAssistantRingingBinarySensor,
        FriendOnlineBinarySensor,
        PhoneConnectedBinarySensor,
        ChatAssistantHubPresenceSelect,
        BabyphoneMusicPlayer,
        BabyphoneMusicSwitch,
        QuietSwitch,
    )
    for cls in entity_classes:
        assert issubclass(cls, ChatAssistantEntity)

    mgr = MagicMock()
    mgr.version = "1.0.0"
    friend = Friend(
        friend_id="f1",
        name="Alice",
        url="https://alice.example",
        secret="sec",
        kind="ha",
    )
    samples: list[ChatAssistantEntity] = [
        ChatAssistantOnlineStationsSensor(mgr, "e1"),
        ChatAssistantRingingBinarySensor(mgr, "e1"),
        FriendOnlineBinarySensor(mgr, "e1", friend),
        PhoneConnectedBinarySensor(mgr, "e1"),
        ChatAssistantHubPresenceSelect(mgr, "e1"),
        BabyphoneMusicPlayer(mgr, "e1"),
        BabyphoneMusicSwitch(mgr, "e1"),
        QuietSwitch(mgr, "e1", "st_1", "Flur"),
    ]
    for ent in samples:
        assert ent.has_entity_name is True
        assert ent.device_info == dr.DeviceInfo(
            identifiers={(DOMAIN, "e1")},
            name="ChatAssistant Hub",
            manufacturer="Home Assistant Community",
            model="ChatAssistant E2EE Intercom",
            sw_version=None,
        )


async def test_entity_ids_and_unique_ids_unchanged_after_base_refactor(
    hass: HomeAssistant,
) -> None:
    """All platform entities keep their exact pre-refactor unique_ids and entity_ids."""
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={CONF_STATS_SENSORS: True, CONF_MESSAGE_STATS_ENABLED: True},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED

    manager = entry.runtime_data.session_manager
    manager.friends.friends["alice"] = Friend(
        friend_id="alice",
        name="Alice",
        url="https://alice.example",
        secret="sec",
        kind="ha",
    )
    manager.quiet.stations["tablet_flur"] = {"name": "Flur"}
    from custom_components.chatassistant.const import (
        SIGNAL_FRIENDS_UPDATED,
        SIGNAL_QUIET_STATIONS,
    )
    from homeassistant.helpers.dispatcher import async_dispatcher_send

    async_dispatcher_send(hass, SIGNAL_FRIENDS_UPDATED)
    async_dispatcher_send(hass, SIGNAL_QUIET_STATIONS)
    await hass.async_block_till_done()

    registry = er.async_get(hass)
    entries = er.async_entries_for_config_entry(registry, entry.entry_id)
    by_unique_id = {reg.unique_id: reg.entity_id for reg in entries}

    expected_unique_to_entity = {
        f"{entry.entry_id}_online_stations": "sensor.chatassistant_hub_online_stations",
        f"{entry.entry_id}_active_calls": "sensor.chatassistant_hub_active_calls",
        f"{entry.entry_id}_last_call_summary": "sensor.chatassistant_hub_last_ai_call_summary",
        f"{entry.entry_id}_night_light_off": "sensor.chatassistant_hub_night_light_off_at",
        f"{entry.entry_id}_talk_time_today": "sensor.chatassistant_hub_talk_time_today",
        f"{entry.entry_id}_talk_time_month": "sensor.chatassistant_hub_talk_time_this_month",
        f"{entry.entry_id}_calls_today": "sensor.chatassistant_hub_calls_today",
        f"{entry.entry_id}_missed_calls_today": "sensor.chatassistant_hub_missed_calls_today",
        f"{entry.entry_id}_messages_today": "sensor.chatassistant_hub_messages_today",
        f"{entry.entry_id}_babyphone_active": (
            "binary_sensor.chatassistant_hub_baby_monitor_active"
        ),
        f"{entry.entry_id}_babyphone_noise": (
            "binary_sensor.chatassistant_hub_baby_monitor_detected_noise"
        ),
        **{
            f"{entry.entry_id}_sound_{profile}": (
                f"binary_sensor.chatassistant_hub_{profile}_detected"
            )
            for profile in ("baby", "dog", "cat", "mouse", "alarm")
        },
        f"{entry.entry_id}_sound_custom": (
            "binary_sensor.chatassistant_hub_custom_sound_detected"
        ),
        f"{entry.entry_id}_ringing": "binary_sensor.chatassistant_hub_call_ringing",
        f"{entry.entry_id}_phone_connected": "binary_sensor.chatassistant_hub_landline_connected",
        f"{entry.entry_id}_friend_alice": "binary_sensor.chatassistant_hub_alice_online",
        f"{entry.entry_id}_hub_presence": "select.chatassistant_hub_presence_mode",
        f"{entry.entry_id}_babyphone_music": (
            "media_player.chatassistant_hub_baby_monitor_music"
        ),
        f"{entry.entry_id}_babyphone_music_switch": (
            "switch.chatassistant_hub_baby_monitor_music"
        ),
        f"{entry.entry_id}_quiet_tablet_flur": "switch.chatassistant_hub_flur_quiet",
    }
    assert by_unique_id == expected_unique_to_entity

    by_key = {reg.translation_key: reg for reg in entries}
    for key in ("online_stations", "phone_connected", "friend_online", "night_light_off"):
        assert by_key[key].entity_category is EntityCategory.DIAGNOSTIC
    for key in ("hub_presence", "quiet"):
        assert by_key[key].entity_category is EntityCategory.CONFIG
    for key in ("phone_connected", "friend_online"):
        assert by_key[key].original_device_class == "connectivity"
    for key in ("talk_time_today", "talk_time_month"):
        assert by_key[key].original_device_class == "duration"
    assert by_key["night_light_off"].original_device_class == "timestamp"
    assert {key for key, reg in by_key.items() if reg.disabled} == {
        "last_call_summary", "babyphone_active", "babyphone_noise", "night_light_off",
        "babyphone_music",
    }

    dev_reg = dr.async_get(hass)
    devices = dr.async_entries_for_config_entry(dev_reg, entry.entry_id)
    assert len(devices) == 1
    assert devices[0].identifiers == {(DOMAIN, entry.entry_id)}
    assert devices[0].name == "ChatAssistant Hub"
