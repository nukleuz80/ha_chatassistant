"""Discover and prepare native automations related to ChatAssistant."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any
import uuid

from homeassistant.components.automation import (
    DATA_COMPONENT,
    automations_with_device,
    automations_with_entity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    category_registry as cr,
    device_registry as dr,
    entity_registry as er,
    label_registry as lr,
)

from .const import CONF_DOORBELL_PROFILES, DOMAIN
from .texts import home_text
from .websocket_xplora import EVENT_XPLORA_MESSAGE

AUTOMATION_LABEL = "ChatAssistant"
AUTOMATION_ICON = "mdi:account-voice"
AUTOMATION_CATEGORY_SCOPE = "automation"

CHATASSISTANT_EVENTS = frozenset(
    {
        EVENT_XPLORA_MESSAGE,
        "chatassistant_ai_summary_ready",
        "chatassistant_call_event",
        "chatassistant_door_unlock_requested",
        "chatassistant_doorbell_event",
        "chatassistant_phone_event",
        "xplora_watch_sos",
        "xplora_watch_call",
        "xplora_watch_low_power",
        "xplora_watch_power",
    }
)
CHATASSISTANT_SERVICES = frozenset(
    {
        "chatassistant.call",
        "chatassistant.generate_summary",
        "chatassistant.send_broadcast_message",
        "chatassistant.set_dnd",
        "chatassistant.set_presence",
        "chatassistant.set_quiet",
        "chatassistant.transcribe",
    }
)


_XPLORA_STARTER_EVENTS: dict[str, tuple[str, dict[str, Any]]] = {
    "xplora_sos": ("xplora_watch_sos", {}),
    "xplora_missed_call": ("xplora_watch_call", {"missed": True}),
    "xplora_call": ("xplora_watch_call", {}),
    "xplora_low_power": ("xplora_watch_low_power", {}),
    "xplora_power_off": ("xplora_watch_power", {"state": "off"}),
    "xplora_power_on": ("xplora_watch_power", {"state": "on"}),
    "xplora_message": (EVENT_XPLORA_MESSAGE, {}),
}

_XPLORA_CHARGING_STATES = {
    "xplora_charging_started": ("off", "on"),
    "xplora_charging_ended": ("on", "off"),
}

# The card translates these names for each user
STARTERS: tuple[dict[str, Any], ...] = (
    {
        "id": "call_incoming",
        "name": "Eingehender ChatAssistant-Anruf",
        "description": "Reagiert auf Einzel- und Rundrufe in deinem Zuhause.",
        "icon": "mdi:phone-incoming-outline",
        "group": "calls",
    },
    {
        "id": "call_ended",
        "name": "ChatAssistant-Anruf beendet",
        "description": "Startet nach dem Ende eines angenommenen oder abgelehnten Anrufs.",
        "icon": "mdi:phone-hangup-outline",
        "group": "calls",
    },
    {
        "id": "phone_incoming",
        "name": "Festnetz klingelt",
        "description": "Reagiert auf eingehende FRITZ!Box- oder SIP-Telefonate.",
        "icon": "mdi:phone-classic",
        "group": "phone",
    },
    {
        "id": "phone_missed",
        "name": "Festnetz-Anruf verpasst",
        "description": "Reagiert nur auf tatsächlich verpasste Festnetz-Anrufe.",
        "icon": "mdi:phone-missed-outline",
        "group": "phone",
    },
    {
        "id": "phone_connection",
        "name": "Festnetz-Verbindung gestört",
        "description": "Reagiert beim Verlust und Wiederherstellen der Telefonleitung.",
        "icon": "mdi:phone-alert-outline",
        "group": "phone",
    },
    {
        "id": "ai_summary",
        "name": "KI-Zusammenfassung bereit",
        "description": "Nutzt eine neue, fertige ChatAssistant-Zusammenfassung.",
        "icon": "mdi:text-box-search-outline",
        "group": "ai",
    },
    {
        "id": "transcript_saved",
        "name": "Gesprächsprotokoll gespeichert",
        "description": "Startet nach dem sicheren Speichern eines Protokolls.",
        "icon": "mdi:file-document-check-outline",
        "group": "ai",
    },
    {
        "id": "doorbell_ring",
        "name": "ChatAssistant-Türklingel klingelt",
        "description": "Reagiert auf jedes konfigurierte Türklingelprofil oder ein Profil.",
        "icon": "mdi:doorbell-video",
        "group": "doorbell",
    },
    {
        "id": "door_unlock",
        "name": "Telegram-Türöffnung angefordert",
        "description": "Reagiert auf den bereits absendergeprüften /ca_door-Impuls.",
        "icon": "mdi:door-open",
        "group": "doorbell",
    },
    {
        "id": "xplora_sos",
        "name": "Xplora-SOS",
        "description": "Reagiert auf einen SOS-Alarm der Uhr.",
        "icon": "mdi:alarm-light-outline",
        "group": "xplora",
    },
    {
        "id": "xplora_missed_call",
        "name": "Xplora-Anruf verpasst",
        "description": "Reagiert auf einen verpassten Anruf der Uhr.",
        "icon": "mdi:phone-missed-outline",
        "group": "xplora",
    },
    {
        "id": "xplora_low_power",
        "name": "Xplora-Akku schwach",
        "description": "Reagiert auf die Akkuwarnung von Xplora.",
        "icon": "mdi:battery-alert-variant-outline",
        "group": "xplora",
    },
    {
        "id": "xplora_power_off",
        "name": "Xplora-Uhr ausgeschaltet",
        "description": "Reagiert, wenn die Uhr das Ausschalten meldet.",
        "icon": "mdi:power",
        "group": "xplora",
    },
    {
        "id": "xplora_power_on",
        "name": "Xplora-Uhr eingeschaltet",
        "description": "Reagiert, wenn die Uhr das Einschalten meldet.",
        "icon": "mdi:power-on",
        "group": "xplora",
    },
    {
        "id": "xplora_call",
        "name": "Xplora-Anruf",
        "description": "Reagiert auf alle Anrufereignisse der Uhr (eingehend/ausgehend).",
        "icon": "mdi:phone-outline",
        "group": "xplora",
    },
    {
        "id": "xplora_message",
        "name": "Neue Xplora-Chat-Nachricht",
        "description": "Reagiert auf neue Nachrichten der Uhr beim Abruf des Verlaufs.",
        "icon": "mdi:message-outline",
        "group": "xplora",
    },
    {
        "id": "xplora_battery_below",
        "name": "Xplora-Akkustand unter einer Schwelle",
        "description": "Wähle im Editor den Akkusensor und passe die Schwelle an.",
        "icon": "mdi:battery-low",
        "group": "xplora",
    },
    {
        "id": "xplora_charging_started",
        "name": "Xplora-Laden beginnt",
        "description": "Wähle den Lade-Binärsensor für den Wechsel auf Ein.",
        "icon": "mdi:battery-charging",
        "group": "xplora",
    },
    {
        "id": "xplora_charging_ended",
        "name": "Xplora-Laden endet",
        "description": "Wähle den Lade-Binärsensor für den Wechsel auf Aus.",
        "icon": "mdi:battery-off-outline",
        "group": "xplora",
    },
    {
        "id": "blank",
        "name": "Leere ChatAssistant-Automation",
        "description": "Öffnet eine leere native Automation im ChatAssistant-Kontext.",
        "icon": "mdi:robot-outline",
        "group": "other",
    },
)


def _scalar_strings(value: Any) -> list[str]:
    """Normalize one value or a list of values to strings."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, (list, tuple, set)):
        return [item for child in value for item in _scalar_strings(child)]
    return []


def detect_signatures(
    config: Mapping[str, Any] | None,
    chatassistant_entities: set[str],
) -> tuple[set[str], set[str]]:
    """Return exact service/event/entity signatures in an automation config."""
    matched_by: set[str] = set()
    matches: set[str] = set()

    def inspect(value: Any) -> None:
        if not isinstance(value, Mapping):
            if isinstance(value, (list, tuple)):
                for item in value:
                    inspect(item)
            return
        for key, item in value.items():
            key_name = str(key)
            scalars = _scalar_strings(item)
            if key_name == "event_type":
                for scalar in scalars:
                    if scalar in CHATASSISTANT_EVENTS:
                        matched_by.add("event")
                        matches.add(scalar)
            elif key_name in {"action", "service"}:
                for scalar in scalars:
                    if scalar in CHATASSISTANT_SERVICES:
                        matched_by.add("service")
                        matches.add(scalar)
            elif key_name in {"entity_id", "entity_ids"}:
                for scalar in scalars:
                    if scalar in chatassistant_entities:
                        matched_by.add("entity")
                        matches.add(scalar)
            inspect(item)

    inspect(config or {})
    return matched_by, matches


def _group_for_matches(matches: set[str], xplora_entity_ids: set[str]) -> str:
    """Choose the UI group for exact ChatAssistant references."""
    if matches & xplora_entity_ids or any(
        item == EVENT_XPLORA_MESSAGE or item.startswith("xplora_watch_")
        for item in matches
    ):
        return "xplora"
    if any("phone" in item for item in matches):
        return "phone"
    if any(
        item
        in {
            "chatassistant_ai_summary_ready",
            "chatassistant.generate_summary",
            "chatassistant.transcribe",
        }
        or "transcript" in item
        for item in matches
    ):
        return "ai"
    if any("door" in item or "bell" in item for item in matches):
        return "doorbell"
    if any("broadcast" in item or "call" in item for item in matches):
        return "calls"
    return "other"


def _related_entity_ids(hass: HomeAssistant, entry_id: str) -> set[str]:
    """Find automations HA considers related to ChatAssistant's entities/devices."""
    entity_registry = er.async_get(hass)
    device_registry = dr.async_get(hass)
    our_entities = er.async_entries_for_config_entry(entity_registry, entry_id)
    entity_ids = {entry.entity_id for entry in our_entities}
    related: set[str] = set()
    for entity_id in entity_ids:
        related.update(automations_with_entity(hass, entity_id))
    for device in dr.async_entries_for_config_entry(device_registry, entry_id):
        related.update(automations_with_device(hass, device.id))
    return related


def automation_context(hass: HomeAssistant) -> dict[str, Any]:
    """Build a privacy-safe list of automations in the ChatAssistant context."""
    entry = next(iter(hass.config_entries.async_entries(DOMAIN)), None)
    entry_id = entry.entry_id if entry else ""
    entity_registry = er.async_get(hass)
    label_registry = lr.async_get(hass)
    category_registry = cr.async_get(hass)

    label = label_registry.async_get_label_by_name(AUTOMATION_LABEL)
    category = next(
        (
            item
            for item in category_registry.async_list_categories(
                scope=AUTOMATION_CATEGORY_SCOPE
            )
            if item.name.casefold() == AUTOMATION_LABEL.casefold()
        ),
        None,
    )
    label_id = label.label_id if label else None
    category_id = category.category_id if category else None
    our_entities = (
        er.async_entries_for_config_entry(entity_registry, entry_id)
        if entry_id
        else []
    )
    xplora_entity_ids = {
        item.entity_id
        for account in hass.config_entries.async_entries("xplora_watch")
        for item in er.async_entries_for_config_entry(entity_registry, account.entry_id)
        if (item.domain, item.original_device_class) in {
            ("sensor", "battery"),
            ("binary_sensor", "battery_charging"),
        }
    }
    relevant_entity_ids = {item.entity_id for item in our_entities} | xplora_entity_ids
    related = _related_entity_ids(hass, entry_id) if entry_id else set()

    component = hass.data.get(DATA_COMPONENT)
    automations = list(component.entities) if component else []
    result: list[dict[str, Any]] = []
    for automation in automations:
        entity_id = automation.entity_id
        state = hass.states.get(entity_id)
        registry_entry = entity_registry.async_get(entity_id)
        automation_id = str(
            state.attributes.get("id")
            if state and state.attributes.get("id") is not None
            else automation.unique_id or ""
        )
        matched_by, matched_items = detect_signatures(
            automation.raw_config, relevant_entity_ids
        )
        if entity_id in related:
            matched_by.add("related")
        if (
            registry_entry
            and label_id
            and label_id in registry_entry.labels
        ):
            matched_by.add("label")
        if (
            registry_entry
            and category_id
            and registry_entry.categories.get(AUTOMATION_CATEGORY_SCOPE) == category_id
        ):
            matched_by.add("category")
        if not matched_by:
            continue
        result.append(
            {
                "id": automation_id,
                "entity_id": entity_id,
                "name": str(
                    state.attributes.get("friendly_name")
                    if state
                    else automation.name
                ),
                "enabled": bool(state and state.state == "on"),
                "last_triggered": (
                    state.attributes.get("last_triggered") if state else None
                ),
                "matched_by": sorted(matched_by),
                "matched_items": sorted(matched_items),
                "group": _group_for_matches(matched_items, xplora_entity_ids),
                "marked": bool("label" in matched_by or "category" in matched_by),
                "editable": bool(automation_id),
            }
        )
    result.sort(key=lambda item: (item["group"], item["name"].casefold()))

    profiles = []
    if entry:
        raw_profiles = (
            {**entry.data, **entry.options}.get(CONF_DOORBELL_PROFILES) or []
        )
        profiles = [
            {
                "id": str(profile.get("id") or ""),
                "name": str(profile.get("name") or home_text(hass, "doorbell_name")),
            }
            for profile in raw_profiles
            if isinstance(profile, Mapping) and profile.get("id")
        ]
    return {
        "automations": result,
        "starters": [
            dict(item)
            for item in STARTERS
            if item["group"] != "xplora"
            or hass.services.has_service("xplora_watch", "refresh_notifications")
        ],
        "doorbell_profiles": profiles,
        "label_id": label_id,
        "category_id": category_id,
    }


def _event_trigger(event_type: str, **event_data: str | bool) -> dict[str, Any]:
    """Build one native Home Assistant event trigger."""
    trigger: dict[str, Any] = {"trigger": "event", "event_type": event_type}
    if event_data:
        trigger["event_data"] = event_data
    return trigger


def starter_config(
    hass: HomeAssistant,
    starter_id: str, profile_id: str | None = None
) -> tuple[str, dict[str, Any]]:
    """Return one bounded, HA-native starter automation."""
    starter = next((item for item in STARTERS if item["id"] == starter_id), None)
    if starter is None:
        raise ValueError(f"Unknown ChatAssistant automation starter: {starter_id}")

    triggers: list[dict[str, Any]]
    if starter_id == "call_incoming":
        triggers = [
            _event_trigger("chatassistant_call_event", action="incoming_call"),
            _event_trigger(
                "chatassistant_call_event", action="broadcast_incoming_call"
            ),
        ]
    elif starter_id == "call_ended":
        triggers = [_event_trigger("chatassistant_call_event", action="call_ended")]
    elif starter_id == "phone_incoming":
        triggers = [_event_trigger("chatassistant_phone_event", action="incoming")]
    elif starter_id == "phone_missed":
        triggers = [
            _event_trigger(
                "chatassistant_phone_event", action="ended", status="missed"
            )
        ]
    elif starter_id == "phone_connection":
        triggers = [
            _event_trigger(
                "chatassistant_phone_event", action="fritz_unreachable"
            ),
            _event_trigger("chatassistant_phone_event", action="fritz_recovered"),
            _event_trigger("chatassistant_phone_event", action="ami_unreachable"),
            _event_trigger("chatassistant_phone_event", action="ami_recovered"),
        ]
    elif starter_id == "ai_summary":
        triggers = [_event_trigger("chatassistant_ai_summary_ready")]
    elif starter_id == "transcript_saved":
        triggers = [
            _event_trigger("chatassistant_call_event", action="transcript_saved")
        ]
    elif starter_id == "doorbell_ring":
        event_data = {"action": "ring"}
        if profile_id:
            event_data["profile_id"] = profile_id
        triggers = [_event_trigger("chatassistant_doorbell_event", **event_data)]
    elif starter_id == "door_unlock":
        triggers = [_event_trigger("chatassistant_door_unlock_requested")]
    elif starter_id in _XPLORA_STARTER_EVENTS:
        event_type, event_data = _XPLORA_STARTER_EVENTS[starter_id]
        triggers = [_event_trigger(event_type, **event_data)]
    elif starter_id == "xplora_battery_below":
        triggers = [{"trigger": "numeric_state", "entity_id": [], "below": 20}]
    elif starter_id in _XPLORA_CHARGING_STATES:
        from_state, to_state = _XPLORA_CHARGING_STATES[starter_id]
        triggers = [
            {"trigger": "state", "entity_id": [], "from": from_state, "to": to_state}
        ]
    else:
        triggers = []

    automation_id = f"chatassistant_{uuid.uuid4().hex[:12]}"
    config: dict[str, Any] = {
        "id": automation_id,
        "alias": f"ChatAssistant: {home_text(hass, 'automation_' + starter_id)}",
        "description": home_text(hass, "automation_note"),
        "mode": "single",
        "triggers": triggers,
        "conditions": [],
        "actions": [],
    }
    return automation_id, config


def set_automation_mark(
    hass: HomeAssistant, entity_id: str, marked: bool
) -> dict[str, bool | str]:
    """Add or remove the ChatAssistant label and automation category."""
    entity_registry = er.async_get(hass)
    registry_entry = entity_registry.async_get(entity_id)
    if registry_entry is None or registry_entry.domain != AUTOMATION_CATEGORY_SCOPE:
        raise ValueError("ChatAssistant kann nur HA-Automationen markieren")

    label_registry = lr.async_get(hass)
    category_registry = cr.async_get(hass)
    label = label_registry.async_get_label_by_name(AUTOMATION_LABEL)
    if label is None and marked:
        label = label_registry.async_create(
            AUTOMATION_LABEL, icon=AUTOMATION_ICON, color="#16a34a"
        )
    category = next(
        (
            item
            for item in category_registry.async_list_categories(
                scope=AUTOMATION_CATEGORY_SCOPE
            )
            if item.name.casefold() == AUTOMATION_LABEL.casefold()
        ),
        None,
    )
    if category is None and marked:
        category = category_registry.async_create(
            name=AUTOMATION_LABEL,
            scope=AUTOMATION_CATEGORY_SCOPE,
            icon=AUTOMATION_ICON,
        )

    labels = set(registry_entry.labels)
    categories = dict(registry_entry.categories)
    if marked:
        if label:
            labels.add(label.label_id)
        if category:
            categories[AUTOMATION_CATEGORY_SCOPE] = category.category_id
    else:
        if label:
            labels.discard(label.label_id)
        if (
            category
            and categories.get(AUTOMATION_CATEGORY_SCOPE) == category.category_id
        ):
            categories.pop(AUTOMATION_CATEGORY_SCOPE, None)
    updated = entity_registry.async_update_entity(
        entity_id, labels=labels, categories=categories
    )
    return {
        "entity_id": updated.entity_id,
        "label_id": label.label_id if label else "",
        "category_id": category.category_id if category else "",
        "marked": marked,
    }
