"""Options flow steps for reachability, cameras, and doorbells."""

from __future__ import annotations

import asyncio
import logging
import re
from typing import TYPE_CHECKING, Any
import uuid

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.config_entries import ConfigFlowResult
from homeassistant.core import HomeAssistant, valid_entity_id
from homeassistant.data_entry_flow import section
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.selector import (
    AssistPipelineSelector,
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    ObjectSelector,
    ObjectSelectorConfig,
    ObjectSelectorField,
    SelectOptionDict,
    Selector,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
    TimeSelector,
)
from homeassistant.helpers.storage import Store
from homeassistant.helpers.translation import async_get_translations

from ..const import (
    CAMERA_STREAM_NAME_PATTERN,
    CONF_AUTO_REGISTER,
    CONF_CAMERAS,
    CONF_DOORBELL_CAMERA_ENTITY,
    CONF_DOORBELL_PROFILES,
    CONF_GLOBAL_REACHABILITY,
    DEFAULT_DOORBELL_TIMEOUT,
    DOMAIN,
)
from ..door.audio.registry import check_door_audio
from ..door_dialog import REPLIES
from ..door_faces import FACE_SECONDS, face_sources, parse_names
from ..door_flow import (
    DoorFlows,
    FlowError,
    default_flow,
    simulate,
    valid_assistant,
    validate,
    vocabulary,
)
from ..doorbell import (
    ADAPTER_EUFY,
    ADAPTER_GENERIC,
    ADAPTERS,
    LOCK_OPEN,
    LOCK_UNLOCK,
    OPENER_DEVICES,
    TRIGGER_CARD,
    TRIGGER_KINDS,
    VISIT_TYPES,
    DoorbellProfile,
    door_bots,
    door_telegram,
    event_types,
    migrate_legacy_doorbell,
    ring_event_type,
)
from ..messenger_action import chosen_contacts
from ..tablet_wake import CONF_TABLET_WAKE, browser_mod_loaded, browser_options
from ..texts import preset
from ..transcripts import _private_analysis_logs
from ..websocket import DOOR_SETTINGS, validate_door_settings

_LOGGER = logging.getLogger(__name__)

_PASSWORD_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
PHONEBOOK_OFF = "off"
PHONEBOOK_MANUAL = "manual"


from .. import config_flow as _cf
from .common import _OptionsBase

_VISIT_FIELDS = {
    "unknown": (),
    "appointment": ("calendar", "keywords"),
    "parcel": ("keywords", "dropoff", "label_sensor", "labels", "shipment"),
    "shopping": ("keywords", "start", "end"),
    "private": ("faces", "face_sensor", "trained"),
}


def _door_choices(options: dict[str, str], saved: str) -> SelectSelector:
    """Keep disconnected stations, devices and chats selectable."""
    if saved:
        options.setdefault(saved, saved)
    return SelectSelector(
        SelectSelectorConfig(
            options=[
                SelectOptionDict(value=value, label=label)
                for value, label in options.items()
            ]
        )
    )


def _visit_fields(
    hass: HomeAssistant, kind: str, values: dict[str, Any], labels: dict[str, str]
) -> dict[Any, Any]:
    """Build one collapsible visit type, including currently unavailable targets."""
    fields: dict[Any, Any] = {}
    if kind != "unknown":
        fields[vol.Required("enabled", default=values.get("enabled", False))] = bool
    for key in _VISIT_FIELDS[kind]:
        if key == "faces":
            fields[vol.Required(key, default=values.get(key, False))] = bool
            continue
        default = ""
        if key == "keywords" and not values.get("enabled"):
            default = labels[kind + "_keywords"]
        elif key == "labels" and not values.get("enabled"):
            default = "package, dhl, hermes, dpd, gls, ups, amazon"
        value = values.get(key, default)
        if key in ("calendar", "label_sensor", "shipment", "face_sensor"):
            domain = ["calendar"] if key == "calendar" else ["binary_sensor", "sensor"]
            choices = {"": labels["none"]}
            for item in domain:
                choices.update({eid: eid for eid in hass.states.async_entity_ids(item)})
            fields[vol.Optional(key, default=value)] = _door_choices(choices, value)
        else:
            fields[vol.Optional(key, default=value)] = str
    for key in ("knowledge", "quick"):
        fields[vol.Optional(key, default=values.get(key, ""))] = TextSelector(
            TextSelectorConfig(multiline=True)
        )
    fields[vol.Required("route", default=values.get("route", "") or "none")] = (
        SelectSelector(
            SelectSelectorConfig(
                options=["none", "ring", "chat", "push", "echo"],
                translation_key="door_route",
            )
        )
    )
    targets = [
        service
        for service in hass.services.async_services_for_domain("notify")
        if service.startswith("mobile_app_")
    ] + list(hass.states.async_entity_ids("media_player"))
    target = values.get("target", "")
    fields[vol.Optional("target", default=target)] = _door_choices(
        {"": labels["none"], **{key: key for key in sorted(targets)}}, target
    )
    return fields


def _visit_defaults(saved: dict[str, Any], kind: str) -> dict[str, Any]:
    values = dict(saved.get("visits", {}).get(kind, {}))
    if kind == "unknown":
        values.update(
            knowledge=saved.get("knowledge", ""), quick=saved.get("quick", "")
        )
        if not saved.get("visits") and saved.get("chat_id"):
            values["route"] = "chat"
    elif kind == "private":
        values.setdefault("route", "ring")
    return values


def _door_input(
    data: dict[str, Any], saved: dict[str, Any], defaults: dict[str, Any]
) -> dict[str, Any]:
    """Map the single form back to the private store used by existing visits."""
    bot, _, chat = data["telegram"].rpartition("/")
    settings = {
        "enabled": data["door_ai"],
        "auto_station": data["auto_station"],
        "snapshot": data["snapshot"],
        "bot": bot,
        "chat_id": chat,
        "senders": re.findall(r"[^,\s]+", data["senders"])
        if chat.startswith("-")
        else [],
    }
    current = saved.get("visits", {})
    visits = {}
    for kind in VISIT_TYPES:
        profile = dict(data[kind])
        if kind == "unknown":
            for key in ("knowledge", "quick"):
                settings[key] = profile.pop(key)
        elif kind not in current and profile == defaults[kind]:
            continue
        if profile["route"] == "none":
            profile["route"] = ""
        if profile["route"] not in ("push", "echo"):
            profile.pop("target", None)
        visits[kind] = profile
    # Keep the original route of legacy chats with no classification profiles.
    legacy_route = "chat" if chat else ""
    if current or len(visits) > 1 or visits["unknown"]["route"] != legacy_route:
        settings["visits"] = visits
    return settings


async def _preview_dialog(
    hass: HomeAssistant, flow: dict[str, Any], data: dict[str, Any]
) -> str:
    """Follow a sequence of typed answers without touching live devices."""
    current = data["current"]
    answers = data["answer"].split("\n")
    if len(answers) > 81 or any(len(answer) > 500 for answer in answers):
        raise ValueError
    english = await vocabulary(hass, "en")
    steps = {step["id"]: step for step in flow["steps"]}
    if not current:
        answers = ["", *answers] if data["answer"] else [""]
    path = []
    result: dict[str, Any] = {}
    for answer in answers:
        result = simulate(
            flow,
            current,
            answer,
            result.get("repeated", result.get("reason") == "retry"),
            count=result.get("count", 0),
            english=result.get("english", False),
            presence=data["presence"],
            translations=english,
        )
        current = result.get("target")
        path.append(current or "—")
        if not current or steps[current]["expect"] in ("end", "message"):
            break
    return " → ".join(path)


def _dialog_steps(labels: dict[str, str]) -> ObjectSelector:
    """Use native HA lists for the ordered steps and keyword rules."""
    fields: dict[str, ObjectSelectorField] = {
        key: {"selector": TextSelector(), "label": labels[key]}
        for key in (
            "id",
            "text",
            "text_en",
            "next",
            "yes",
            "no",
            "retry",
            "retry_en",
            "timeout",
            "ambiguous",
            "blocked",
        )
    }
    fields["expect"] = {
        "label": labels["expect"],
        "selector": SelectSelector(
            SelectSelectorConfig(
                options=["text", "choice", "yes_no", "end", "presence", "message"],
                translation_key="door_expect",
            )
        ),
    }
    fields["seconds"] = {
        "label": labels["seconds"],
        "selector": NumberSelector(NumberSelectorConfig(min=1, max=30, step=1)),
    }
    for key in ("decision", "requires_delivery"):
        fields[key] = {"selector": {"boolean": {}}, "label": labels[key]}
    fields["rules"] = {
        "label": labels["rules"],
        "selector": ObjectSelector(
            ObjectSelectorConfig(
                multiple=True,
                label_field="next",
                fields={
                    "keywords": {
                        "label": labels["keywords"],
                        "selector": TextSelector(TextSelectorConfig(multiple=True)),
                    },
                    "next": {"label": labels["next"], "selector": TextSelector()},
                },
            )
        ),
    }
    # HA 2026.2 reconstructs each field selector from a dict during validation.
    # ObjectSelector.serialize() also converts the nested keyword rule fields.
    for field in fields.values():
        selector = field["selector"]
        if isinstance(selector, Selector):
            field["selector"] = selector.serialize()["selector"]
    return ObjectSelector(
        ObjectSelectorConfig(
            multiple=True,
            fields=fields,
            label_field="id",
            description_field="text",
        )
    )


def _opener_fields(model: DoorbellProfile) -> dict[Any, Any]:
    return {
        vol.Optional(
            "unlock_script", description={"suggested_value": model.opener}
        ): EntitySelector(
            EntitySelectorConfig(domain=["script", "lock", *OPENER_DEVICES])
        ),
        vol.Optional("pulse_s", default=model.pulse_s): NumberSelector(
            NumberSelectorConfig(
                min=1,
                max=10,
                step=1,
                mode=NumberSelectorMode.BOX,
                unit_of_measurement="s",
            )
        ),
        vol.Optional("lock_open", default=model.lock_action == LOCK_OPEN): bool,
    }


def _opener_actions(values: dict[str, Any]) -> dict[str, str | int]:
    opener = str(values.get("unlock_script") or "").strip()
    domain = opener.partition(".")[0]
    actions: dict[str, str | int] = {
        "unlock_script": opener if domain == "script" else ""
    }
    if domain == "lock":
        actions.update(
            unlock_lock=opener,
            lock_action=LOCK_OPEN if values.get("lock_open") else LOCK_UNLOCK,
        )
    elif domain in OPENER_DEVICES:
        actions["unlock_device"] = opener
        if domain == "switch":
            actions["pulse_s"] = int(values["pulse_s"])
    return actions


class CallsOptionsMixin(_OptionsBase):
    """Options flow steps for reachability, cameras, and doorbells."""

    async def async_step_reachability(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Allow the global browser runtime on pages without the card."""
        if user_input is not None:
            self._read_form(user_input)
            return self._save(user_input)
        return self.async_show_form(
            step_id="reachability",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_AUTO_REGISTER,
                        default=self.config_entry.options.get(
                            CONF_AUTO_REGISTER, False
                        ),
                    ): bool,
                    vol.Required(
                        CONF_GLOBAL_REACHABILITY,
                        default=self.config_entry.options.get(
                            CONF_GLOBAL_REACHABILITY, True
                        ),
                    ): bool,
                }
            ),
        )

    async def async_step_tablet_wake(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Assign a Browser Mod browser to one station at a time."""
        if not browser_mod_loaded(self.hass):
            return self.async_abort(reason="browser_mod_missing")
        settings = self.config_entry.options.get(CONF_TABLET_WAKE) or {}
        assigned: dict[str, str] = dict(settings.get("stations") or {})
        browsers = browser_options(self.hass)
        runtime_data = self._runtime_data()
        known = runtime_data.session_manager.quiet.stations if runtime_data else {}
        stations = {sid: str(info["label"]) for sid, info in known.items()}
        stations.update({sid: sid for sid in assigned if sid not in stations})
        if user_input is not None:
            self._read_form(user_input)
            if station := user_input.get("station"):
                if browser := user_input.get("browser"):
                    assigned[station] = browser
                else:
                    assigned.pop(station, None)
            return self._save(
                {
                    CONF_TABLET_WAKE: {
                        "stations": assigned,
                        "back": user_input["return_page"],
                    }
                }
            )

        def choices(items: dict[str, str]) -> SelectSelector:
            options: list[SelectOptionDict] = [
                {"value": key, "label": label}
                for key, label in sorted(
                    items.items(), key=lambda item: item[1].casefold()
                )
            ]
            return SelectSelector(
                SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN)
            )

        return self.async_show_form(
            step_id="tablet_wake",
            data_schema=vol.Schema(
                {
                    vol.Optional("station"): choices(stations),
                    vol.Optional("browser"): choices(browsers),
                    vol.Required(
                        "return_page", default=settings.get("back", True)
                    ): bool,
                }
            ),
            description_placeholders={
                "assigned": "\n".join(
                    f"- {stations[sid]} → {browsers.get(browser, browser)}"
                    for sid, browser in assigned.items()
                )
                or "–"
            },
        )

    async def async_step_cameras(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose whether to add or edit a camera tab."""
        return self._menu("cameras")

    def _camera_menu(self) -> ConfigFlowResult:
        """Refresh edit availability after adding or removing a camera."""
        choices = ["camera_add"]
        if self.config_entry.options.get(CONF_CAMERAS):
            choices.append("camera_choose")
        return self.async_show_menu(step_id="cameras", menu_options=[*choices, "house"])

    async def async_step_camera_choose(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Select an existing camera tab to edit or delete."""
        cameras = self.config_entry.options.get(CONF_CAMERAS, [])
        if not cameras:
            return await self.async_step_cameras()
        if user_input is not None:
            self._read_form(user_input)
            if self._back:
                return await self.async_step_cameras()
            self._camera_id = user_input["camera_id"]
            return await self._async_camera_form("camera_choose_edit", None)
        return self.async_show_form(
            step_id="camera_choose",
            data_schema=vol.Schema(
                {
                    vol.Required("camera_id"): SelectSelector(
                        SelectSelectorConfig(
                            options=[
                                SelectOptionDict(
                                    value=camera["id"],
                                    label=camera.get("name") or camera["camera_entity"],
                                )
                                for camera in cameras
                            ],
                            mode=SelectSelectorMode.LIST,
                        )
                    ),
                }
            ),
        )

    async def async_step_camera_add(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Add a camera tab."""
        self._camera_id = None
        return await self._async_camera_form("camera_add", user_input)

    async def async_step_camera_choose_edit(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Save or delete the selected camera tab."""
        return await self._async_camera_form("camera_choose_edit", user_input)

    def _door_destinations(self, model: DoorbellProfile) -> dict[Any, Any]:
        """Offer the same local stations and phones in both editors."""
        schema_fields: dict[Any, Any] = {}
        runtime_data = self._runtime_data()
        manager = (
            runtime_data.session_manager
            if runtime_data is not None
            else self.hass.data.get(DOMAIN, {}).get("session_manager")
        )
        stations: dict[str, str] = {}
        if manager is not None:
            stations = {
                station.station_id: station.label
                for station in manager._stations.values()
                if not station.is_remote
            }
        # A selected device may be offline. Without its option the form could
        # neither be saved nor could the device be removed.
        for station_id in model.target_stations:
            known = manager.quiet.stations.get(station_id, {}) if manager else {}
            stations.setdefault(station_id, known.get("label") or station_id)
        station_options = [
            SelectOptionDict(value=station_id, label=label)
            for station_id, label in stations.items()
        ]
        if station_options:
            schema_fields[
                vol.Optional("target_stations", default=list(model.target_stations))
            ] = SelectSelector(
                SelectSelectorConfig(
                    options=station_options,
                    multiple=True,
                    mode=SelectSelectorMode.LIST,
                )
            )
        push_options = sorted(
            {
                *(
                    service
                    for service in self.hass.services.async_services_for_domain(
                        "notify"
                    )
                    if service.startswith("mobile_app_")
                ),
                *model.notify_targets,
            }
        )
        if push_options:
            schema_fields[
                vol.Optional("notify_targets", default=list(model.notify_targets))
            ] = SelectSelector(
                SelectSelectorConfig(
                    options=push_options,
                    multiple=True,
                    mode=SelectSelectorMode.DROPDOWN,
                )
            )
        return schema_fields

    _camera_draft: dict[str, str | bool]
    _camera_profile: str | None
    _camera_original: dict[str, Any] | None
    _camera_take_initial: bool | None
    _doorbell_take_initial: bool | None
    _doorbell_ring_initial: bool | None

    def _camera_profiles(self) -> list[dict[str, Any]]:
        return migrate_legacy_doorbell(
            {**self.config_entry.data, **self.config_entry.options}
        )

    async def _async_camera_form(
        self, step_id: str, user_input: dict[str, Any] | None
    ) -> ConfigFlowResult:
        current_opts = {**self.config_entry.data, **self.config_entry.options}
        cameras = [dict(c) for c in current_opts.get(CONF_CAMERAS, [])]
        selected = next((c for c in cameras if c["id"] == self._camera_id), None)
        if self._camera_id is not None and selected is None:
            return await self.async_step_cameras()
        link = selected and selected.get("doorbell_id")
        profiles = [dict(p) for p in self._camera_profiles()] if link else []
        linked = next((p for p in profiles if p.get("id") == link), None)
        enabled = bool(linked and linked.get("enabled", True))
        active_linked = linked if enabled else None
        errors: dict[str, str] = {}
        if user_input is None:
            if selected and active_linked:
                self._camera_take_initial = active_linked.get("take_pictures") is not False
            elif selected:
                self._camera_take_initial = selected.get("take_pictures") is not False
            else:
                self._camera_take_initial = None
        if user_input is not None:
            self._read_form(user_input)
            if (
                linked or user_input.get("use_doorbell")
            ) and not _cf.is_admin_request():
                return self.async_abort(reason="action_contacts_admin_only")
            if selected and user_input.get("delete"):
                cameras.remove(selected)
                changes = {CONF_CAMERAS: cameras}
                if linked and selected.get("doorbell_created"):
                    profiles.remove(linked)
                    changes[CONF_DOORBELL_PROFILES] = profiles
                return self._save(changes)
            stream = user_input.get("stream", "").strip()
            if stream and not re.fullmatch(CAMERA_STREAM_NAME_PATTERN, stream):
                errors["stream"] = "camera_stream_name"
            entity_id = user_input.get("camera_entity") or ""
            if not valid_entity_id(entity_id) or not entity_id.startswith("camera."):
                errors["camera_entity"] = "camera_entity_invalid"
            if linked and selected and selected["camera_entity"] != entity_id:
                errors["camera_entity"] = "camera_linked"
            if user_input.get("use_doorbell") and any(
                c.get("doorbell_id")
                and c["camera_entity"] == entity_id
                and c != selected
                for c in cameras
            ):
                errors["camera_entity"] = "camera_already_linked"
            talk_entity = user_input.get("talk_entity") or ""
            talk_pipeline = user_input.get("talk_pipeline") or ""
            if not errors:
                current_take = (
                    (active_linked.get("take_pictures") is not False)
                    if active_linked
                    else (selected.get("take_pictures") is not False)
                    if selected
                    else True
                )
                if (
                    selected
                    and self._camera_take_initial is not None
                    and current_take != self._camera_take_initial
                ):
                    take_pictures = current_take
                else:
                    take_pictures = (
                        user_input.get("take_pictures", current_take) is not False
                    )
                camera = {
                    "id": self._camera_id or f"camera_{uuid.uuid4().hex}",
                    "camera_entity": entity_id,
                    "name": user_input.get("name", "").strip()[:120],
                    "stream": stream,
                    **({"take_pictures": False} if not take_pictures else {}),
                    **({"talk_entity": talk_entity} if talk_entity else {}),
                    **({"talk_pipeline": talk_pipeline} if talk_pipeline else {}),
                }
                if linked and selected:
                    camera["doorbell_id"] = linked["id"]
                    if selected.get("doorbell_created"):
                        camera["doorbell_created"] = True
                if user_input.get("use_doorbell"):
                    self._camera_draft = camera
                    self._camera_profile = camera.get("doorbell_id")
                    return await self.async_step_camera_doorbell()
                if selected:
                    cameras[cameras.index(selected)] = camera
                else:
                    cameras.append(camera)
                changes = {CONF_CAMERAS: cameras}
                if linked:
                    updated_linked = {**linked}
                    if take_pictures:
                        updated_linked.pop("take_pictures", None)
                    else:
                        updated_linked["take_pictures"] = False
                    if enabled:
                        updated_linked["enabled"] = False
                    if updated_linked != linked:
                        profiles[profiles.index(linked)] = updated_linked
                        changes[CONF_DOORBELL_PROFILES] = profiles
                return self._save(changes)

        suggested = user_input or selected or {}
        camera_field = (
            vol.Optional("camera_entity", default=selected["camera_entity"])
            if selected
            else vol.Required(
                "camera_entity",
                description={"suggested_value": suggested.get("camera_entity")},
            )
        )
        fields: dict[Any, Any] = {
            camera_field: EntitySelector(EntitySelectorConfig(domain="camera")),
            vol.Optional(
                "name", description={"suggested_value": suggested.get("name", "")}
            ): str,
            vol.Optional(
                "stream", description={"suggested_value": suggested.get("stream", "")}
            ): str,
            vol.Optional(
                "talk_entity",
                description={"suggested_value": suggested.get("talk_entity")},
            ): EntitySelector(
                EntitySelectorConfig(domain="camera", integration="reolink")
            ),
            vol.Optional(
                "talk_pipeline",
                description={"suggested_value": suggested.get("talk_pipeline")},
            ): AssistPipelineSelector(),
            vol.Optional(
                "take_pictures",
                default=suggested.get("take_pictures") is not False,
            ): bool,
            vol.Optional("use_doorbell", default=enabled): bool,
        }
        if selected:
            fields[vol.Optional("delete", default=False)] = bool
        return self.async_show_form(
            step_id=step_id, data_schema=vol.Schema(fields), errors=errors
        )

    async def async_step_camera_doorbell(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Commit the camera and its single profile together."""
        if not _cf.is_admin_request():
            return self.async_abort(reason="action_contacts_admin_only")
        camera = self._camera_draft
        entity = str(camera["camera_entity"])
        cameras = list(self.config_entry.options.get(CONF_CAMERAS, []))
        # Another editor may have linked the same camera since page one.
        if any(
            c.get("doorbell_id")
            and c["camera_entity"] == entity
            and c["id"] != self._camera_id
            for c in cameras
        ):
            return await self.async_step_cameras()
        profiles = self._camera_profiles()
        matches = {
            p["id"]: p
            for p in profiles
            if p.get("live", {}).get("camera_entity") == entity
        }
        fields: dict[Any, Any] = {}
        if matches and not camera.get("doorbell_id"):
            # Changing the selection must first reload that profile's values.
            choice = (user_input or {}).get("link_profile") or next(iter(matches))
            if choice != self._camera_profile:
                self._camera_profile = choice
                user_input = None
            fields[vol.Required("link_profile", default=choice)] = SelectSelector(
                SelectSelectorConfig(
                    options=[
                        SelectOptionDict(value=key, label=item.get("name") or entity)
                        for key, item in matches.items()
                    ]
                )
            )
        existing = matches.get(self._camera_profile or "")
        if self._camera_profile and not existing:
            return await self.async_step_cameras()
        state = self.hass.states.get(entity)
        raw = existing or {
            "id": f"doorbell_{uuid.uuid4().hex[:10]}",
            "name": camera.get("name") or (state.name if state else entity),
            "live": {"camera_entity": entity},
            "assistant": {"mode": "off"},
        }
        model = DoorbellProfile.from_dict(raw)
        errors: dict[str, str] = {}
        if user_input is not None and existing != self._camera_original:
            # Another editor saved this profile while this form was open.
            user_input = None
            errors["base"] = "camera_profile_changed"
        self._camera_original = existing
        if user_input is not None:
            self._read_form(user_input)
            trigger = user_input.get("trigger_entity") or ""
            if not trigger and not model.card_button:
                errors["trigger_entity"] = "doorbell_incomplete"
            elif model.prepare_script and model.prepare_script == user_input.get(
                "unlock_script"
            ):
                errors["unlock_script"] = "opener_prepare"
            else:
                actions = dict(raw.get("actions", {}))
                for key in ("unlock_lock", "lock_action", "unlock_device", "pulse_s"):
                    actions.pop(key, None)
                actions.update(_opener_actions(user_input))
                updated = {
                    **raw,
                    "enabled": True,
                    "actions": actions,
                    "presentation": {
                        **raw.get("presentation", {}),
                        "target_stations": user_input.get(
                            "target_stations", model.target_stations
                        ),
                    },
                    "push": {
                        **raw.get("push", {}),
                        "targets": user_input.get(
                            "notify_targets", model.notify_targets
                        ),
                    },
                }
                current_cam = next(
                    (c for c in cameras if c.get("id") == self._camera_id), None
                )
                current_source = existing if existing is not None else current_cam
                if (
                    current_source is not None
                    and self._camera_take_initial is not None
                    and (current_source.get("take_pictures") is not False)
                    != self._camera_take_initial
                ):
                    take_val = current_source.get("take_pictures") is not False
                else:
                    take_val = camera.get("take_pictures") is not False
                if take_val:
                    camera.pop("take_pictures", None)
                    updated.pop("take_pictures", None)
                else:
                    camera["take_pictures"] = False
                    updated["take_pictures"] = False
                if trigger != model.trigger_entity:
                    updated["trigger"] = {
                        "entity_id": trigger,
                        "kind": trigger.partition(".")[0] or TRIGGER_CARD,
                        "card_button": model.card_button,
                    }
                    if trigger.startswith("event."):
                        kinds = event_types(self.hass.states.get(trigger))
                        updated["trigger"]["event_type"] = ring_event_type(kinds)
                camera["doorbell_id"] = model.id
                if existing:
                    profiles[profiles.index(existing)] = updated
                else:
                    profiles.append(updated)
                    camera["doorbell_created"] = True
                if self._camera_id:
                    for index, saved in enumerate(cameras):
                        if saved["id"] == self._camera_id:
                            cameras[index] = camera
                            break
                    else:
                        return await self.async_step_cameras()
                else:
                    cameras.append(camera)
                return self._save(
                    {CONF_CAMERAS: cameras, CONF_DOORBELL_PROFILES: profiles}
                )
        fields[
            vol.Optional(
                "trigger_entity",
                description={"suggested_value": model.trigger_entity or None},
            )
        ] = EntitySelector(
            EntitySelectorConfig(
                domain=[kind for kind in TRIGGER_KINDS if kind != TRIGGER_CARD]
            )
        )
        fields.update(_opener_fields(model))
        fields.update(self._door_destinations(model))
        return self.async_show_form(
            step_id="camera_doorbell",
            data_schema=vol.Schema(fields),
            errors=errors,
        )

    async def _door_labels(self) -> dict[str, str]:
        language = str(self.context.get("language") or self.hass.config.language)
        texts = await async_get_translations(self.hass, language, "common", [DOMAIN])
        prefix = f"component.{DOMAIN}.common.door_option_"
        return {
            k.removeprefix(prefix): v for k, v in texts.items() if k.startswith(prefix)
        }

    _door_chats: dict[str, str] | None = None
    _door_confirm_chat: str | None = None

    async def async_step_door_assistant(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Edit the station-based assistant without copying private data to options."""
        options = {**self.config_entry.data, **self.config_entry.options}
        runtime = self._runtime_data()
        manager = runtime.session_manager if runtime else None
        store = (
            manager.doorbells.settings
            if manager
            else Store[dict[str, Any]](self.hass, 1, f"{DOMAIN}.door", private=True)
        )
        saved = await store.async_load() or {}
        labels = await self._door_labels()
        pipelines = {}
        if "assist_pipeline" in self.hass.config.components:
            from homeassistant.components import assist_pipeline

            pipelines = {
                p.id: p.name for p in assist_pipeline.async_get_pipelines(self.hass)
            }
        selected = options.get("door_pipeline", "")
        active = bool(options.get("door_ai") and saved.get("enabled"))
        stations = {"": labels["manual"]}
        if manager:
            stations.update(
                {
                    s.station_id: s.label
                    for s in manager._stations.values()
                    if not s.is_remote
                }
            )
        station = saved.get("auto_station", "")
        if user_input is None:
            self._door_chats = None
            self._door_confirm_chat = None
        chats = {"": labels["none"]}
        chats.update(
            {
                key: f"{name} · {key.split('/')[1]}"
                for key, name in door_bots(self.hass).items()
            }
        )
        chat = saved.get("chat_id", "")
        if saved.get("bot"):
            chat = f"{saved['bot']}/{chat}"
        fields: dict[Any, Any] = {
            vol.Required("door_ai", default=active): bool,
            vol.Required("door_keep", default=options.get("door_keep", False)): bool,
            vol.Optional("auto_station", default=station): _door_choices(
                stations, station
            ),
            vol.Optional("snapshot", default=saved.get("snapshot", False)): bool,
        }
        if pipelines or selected:
            fields[vol.Optional("door_pipeline", default=selected or vol.UNDEFINED)] = (
                _door_choices(dict(pipelines), selected)
            )
        errors: dict[str, str] = {}
        defaults = {}
        for kind in VISIT_TYPES:
            values = _visit_defaults(saved, kind)
            schema = vol.Schema(_visit_fields(self.hass, kind, values, labels))
            defaults[kind] = schema({})
            fields[vol.Required(kind, default=defaults[kind].copy)] = section(
                schema, {"collapsed": True}
            )
        if user_input is not None:
            self._read_form(user_input)
            loading = user_input["load_chats"]
            if loading:
                try:
                    with _private_analysis_logs():
                        async with asyncio.timeout(15):
                            items = await door_telegram(self.hass).async_list_chats(100)
                    self._door_chats = {
                        c["id"]: f"{c['name']} · {c['id']}"
                        for c in items
                        if c["kind"] in ("user", "group")
                        and re.fullmatch(r"-?[1-9]\d*", c["id"])
                    }
                except Exception:  # noqa: BLE001 - never include Telegram details
                    errors["base"] = "door_chat_unavailable"
                user_input["load_chats"] = False
                self._back = False
            elif (
                user_input["door_ai"]
                and user_input.get("door_pipeline") not in pipelines
            ):
                errors["base"] = "door_pipeline_missing"
            elif (
                chat != user_input["telegram"]
                and self._door_confirm_chat != user_input["telegram"]
                and saved.get("senders")
                and user_input["senders"] == ", ".join(saved["senders"])
                and user_input["telegram"].split("/")[-1].startswith("-")
            ):
                # A switch of group must not carry over the previous allowlist.
                self._door_confirm_chat = user_input["telegram"]
                user_input["senders"] = ""
                errors["base"] = "door_invalid_chat"
            else:
                try:
                    settings = vol.Schema(DOOR_SETTINGS)(
                        _door_input(user_input, saved, defaults)
                    )
                except vol.Invalid:
                    errors["base"] = "door_settings_invalid"
                else:
                    if error := await validate_door_settings(
                        self.hass, settings, previous=saved
                    ):
                        errors["base"] = f"door_{error}"
            if not errors and not loading:
                # Preserve dormant legacy switches until explicit opt-in.
                if not active and not user_input["door_ai"]:
                    settings["enabled"] = bool(saved.get("enabled"))
                    user_input["door_ai"] = bool(options.get("door_ai"))
                if settings != saved:
                    await store.async_save(settings)
                    if manager and manager.doorbells.visit:
                        manager.doorbells.visit.stop()
                return self._save(
                    {
                        key: user_input[key]
                        for key in ("door_ai", "door_pipeline", "door_keep")
                        if key in user_input
                    }
                )
        chats.update(self._door_chats or {})
        fields[vol.Optional("telegram", default=chat)] = _door_choices(chats, chat)
        fields[vol.Optional("load_chats", default=False)] = bool
        senders = "" if self._door_confirm_chat else ", ".join(saved.get("senders", []))
        fields[vol.Optional("senders", default=senders)] = str
        return self.async_show_form(
            step_id="door_assistant",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(fields), user_input
            ),
            errors=errors,
        )

    _dialog_profile: DoorbellProfile
    _dialog_record: dict[str, Any]
    _dialog_flows: DoorFlows

    async def async_step_door_dialog(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose the door whose autonomous flow should be edited."""
        current = {**self.config_entry.data, **self.config_entry.options}
        profiles = [
            DoorbellProfile.from_dict(p) for p in migrate_legacy_doorbell(current)
        ]
        if user_input is not None:
            self._read_form(user_input)
            if self._back or not profiles:
                return self._menu("doors")
            for profile in profiles:
                if profile.id == user_input["profile"]:
                    runtime = self._runtime_data()
                    self._dialog_flows = (
                        runtime.session_manager.doorbells.flows
                        if runtime
                        else DoorFlows(self.hass)
                    )
                    self._dialog_profile = profile
                    self._dialog_record = await self._dialog_flows.access(
                        profile.id, await default_flow(self.hass, profile.assistant)
                    )
                    return await self.async_step_door_dialog_edit()
        fields: dict[Any, Any] = {}
        if profiles:
            fields[vol.Required("profile", default=profiles[0].id)] = _door_choices(
                {p.id: p.name for p in profiles}, ""
            )
        return self.async_show_form(
            step_id="door_dialog", data_schema=vol.Schema(fields)
        )

    async def async_step_door_dialog_edit(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Edit and validate a private draft with optimistic concurrency control."""
        profile = self._dialog_profile
        record = self._dialog_record
        flow = record["flow"]
        errors: dict[str, str] = {}
        detail = ""
        if user_input is not None:
            self._read_form(user_input)
            action = user_input["action"]
            flow = {
                "schema": 1,
                **{k: user_input[k] for k in ("start", "steps", "auto_repeat")},
            }
            saving = False
            try:
                if action != "reset":
                    validate(flow)
                if action == "preview":
                    self._back = False
                    detail = await _preview_dialog(self.hass, flow, user_input)
                else:
                    saving = True
                    await self._dialog_flows.access(
                        profile.id,
                        await default_flow(self.hass, profile.assistant),
                        action,
                        flow,
                        record["revision"],
                    )
                    return (
                        self._menu("doors")
                        if self._back
                        else self.async_create_entry(
                            title="", data=dict(self.config_entry.options)
                        )
                    )
            except FlowError as err:
                errors["base"] = f"door_flow_{err.reason}"
                detail = f"#{err.index + 1}"
            except ValueError:
                errors["base"] = "door_flow_conflict" if saving else "door_flow_invalid"

        labels = await self._door_labels()
        schema = vol.Schema(
            {
                vol.Required("start", default=flow["start"]): str,
                vol.Required(
                    "auto_repeat", default=flow.get("auto_repeat", True)
                ): bool,
                vol.Required("steps", default=flow["steps"]): _dialog_steps(labels),
                vol.Required("action", default="set"): SelectSelector(
                    SelectSelectorConfig(
                        options=["set", "preview", "reset"],
                        translation_key="door_action",
                    )
                ),
                vol.Optional("current", default=""): str,
                vol.Optional("answer", default=""): TextSelector(
                    TextSelectorConfig(multiline=True)
                ),
                vol.Optional("presence", default=True): bool,
            }
        )
        return self.async_show_form(
            step_id="door_dialog_edit",
            description_placeholders={"detail": detail, "name": profile.name},
            data_schema=self.add_suggested_values_to_schema(schema, user_input),
            errors=errors,
        )

    async def async_step_doorbell(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """List profiles and choose which doorbell to add or edit."""
        current = {**self.config_entry.data, **self.config_entry.options}
        profiles = [
            DoorbellProfile.from_dict(item)
            for item in current.get(CONF_DOORBELL_PROFILES)
            or migrate_legacy_doorbell(current)
        ]
        if user_input is not None:
            self._read_form(user_input)
            if self._back:
                return self._menu("doors")
            choice = str(user_input["profile_action"])
            if choice == "add":
                self._doorbell_profile = None
                self._doorbell_suggestions = {
                    item["camera_entity"]: item
                    for item in _cf.discovery_candidates(self.hass)
                }
                return await self.async_step_doorbell_camera()
            profile = next((item for item in profiles if item.id == choice), None)
            if profile is not None:
                self._doorbell_profile = profile.as_dict()
                self._doorbell_suggestions = {}
                return await self.async_step_doorbell_edit()

        labels = await self._door_labels()
        options: list[SelectOptionDict] = [{"value": "add", "label": labels["add"]}]
        options.extend(
            {
                "value": profile.id,
                "label": (
                    f"{'🟢' if profile.enabled else '⚪'} {profile.name} · "
                    f"{profile.camera_entity}"
                ),
            }
            for profile in profiles
        )
        schema = vol.Schema(
            {
                vol.Required("profile_action", default="add"): SelectSelector(
                    SelectSelectorConfig(
                        options=options,
                        mode=SelectSelectorMode.LIST,
                    )
                )
            }
        )
        return self.async_show_form(step_id="doorbell", data_schema=schema)

    async def async_step_doorbell_camera(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick a camera; HA registry suggestions prefill the next step."""
        candidates = list(self._doorbell_suggestions.values())
        options: list[SelectOptionDict] = [
            {
                "value": item["camera_entity"],
                "label": (
                    f"{item['name']} · {item['camera_entity']} "
                    f"({item['confidence']} %"
                    f"{' · ' + item['adapter'] if item['adapter'] != 'generic' else ''})"
                ),
            }
            for item in candidates
        ]
        known = list(self.hass.states.async_entity_ids("camera"))
        existing = {item["value"] for item in options}
        options.extend(
            {"value": entity_id, "label": entity_id}
            for entity_id in sorted(known)
            if entity_id not in existing
        )
        if user_input is not None:
            self._read_form(user_input)
            if self._back:
                return self._menu("doors")
            camera_entity = str(user_input[CONF_DOORBELL_CAMERA_ENTITY])
            suggestion = self._doorbell_suggestions.get(camera_entity, {})
            camera_state = self.hass.states.get(camera_entity)
            name = (
                (
                    camera_state.attributes.get("friendly_name")
                    if camera_state is not None
                    else None
                )
                or suggestion.get("name")
                or camera_entity
            )
            trigger_entity = str(suggestion.get("trigger_entity") or "")
            trigger_kind = str(suggestion.get("trigger_kind") or "")
            if trigger_kind not in ("event", "binary_sensor") and trigger_entity:
                trigger_kind = trigger_entity.partition(".")[0]
            self._doorbell_profile = {
                "id": f"doorbell_{uuid.uuid4().hex[:10]}",
                "enabled": True,
                "name": str(name),
                "adapter": suggestion.get("adapter") or ADAPTER_GENERIC,
                "trigger": {
                    "entity_id": trigger_entity,
                    "kind": trigger_kind or "binary_sensor",
                    "state": "on",
                    "event_type": suggestion.get("trigger_event_type") or "",
                },
                "poster": {
                    "image_entity": suggestion.get("image_entity") or "",
                    "fallback_camera": camera_entity,
                },
                "live": {
                    "camera_entity": camera_entity,
                    "go2rtc_stream": "",
                },
                "actions": {"prepare_script": "", "unlock_script": ""},
                "presentation": {
                    "timeout_s": DEFAULT_DOORBELL_TIMEOUT,
                    "target_stations": [],
                },
            }
            return await self.async_step_doorbell_edit()
        return self.async_show_form(
            step_id="doorbell_camera",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_DOORBELL_CAMERA_ENTITY): SelectSelector(
                        SelectSelectorConfig(
                            options=options,
                            mode=SelectSelectorMode.DROPDOWN,
                        )
                    )
                }
            ),
        )

    async def async_step_doorbell_edit(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Edit one normalized profile and save the complete list."""
        if not _cf.is_admin_request():
            return self.async_abort(reason="action_contacts_admin_only")
        current = {**self.config_entry.data, **self.config_entry.options}
        raw_profiles = list(
            current.get(CONF_DOORBELL_PROFILES) or migrate_legacy_doorbell(current)
        )
        profile = self._doorbell_profile
        if profile is None:
            return await self.async_step_doorbell()
        model = DoorbellProfile.from_dict(profile)
        ring = model.ring_message
        contacts: list[SelectOptionDict] = [
            chat.ring_option(key)
            for key, chat in chosen_contacts(self.config_entry.options)
            if chat.account
        ]
        allowed = {contact["value"] for contact in contacts}
        settings = model.assistant
        pipelines: list[SelectOptionDict] = []
        if "assist_pipeline" in self.hass.config.components:
            from homeassistant.components.assist_pipeline import async_get_pipelines

            pipelines = [
                {"value": p.id, "label": p.name}
                for p in async_get_pipelines(self.hass)
                if p.tts_engine and p.stt_engine
            ]
        legacy = current.get("door_ai") and any(
            item.get("id") == model.id for item in raw_profiles
        )
        mode = settings.get("mode", "assisted" if legacy else "off")
        players = self.hass.states.async_entity_ids("media_player")
        targets = sorted(
            {
                *players,
                *(f"echo:{player}" for player in players),
                *(
                    f"notify.{service}"
                    for service in self.hass.services.async_services_for_domain(
                        "notify"
                    )
                    if service.startswith("mobile_app_")
                ),
                *settings.get("targets", []),
            }
        )
        errors: dict[str, str] = {}
        if user_input is None:
            self._doorbell_take_initial = model.take_pictures
            self._doorbell_ring_initial = model.ring_picture
        if user_input is not None:
            self._read_form(user_input)
            current_raw = next(
                (item for item in raw_profiles if str(item.get("id")) == model.id),
                None,
            )
            current_model = (
                DoorbellProfile.from_dict(current_raw) if current_raw else model
            )
            take_pictures = (
                current_model.take_pictures
                if (
                    self._doorbell_take_initial is not None
                    and current_model.take_pictures != self._doorbell_take_initial
                )
                else bool(user_input.get("take_pictures", current_model.take_pictures))
            )
            ring_picture = (
                current_model.ring_picture
                if (
                    self._doorbell_ring_initial is not None
                    and current_model.ring_picture != self._doorbell_ring_initial
                )
                else bool(user_input.get("ring_picture", current_model.ring_picture))
            )
            opener = str(user_input.get("unlock_script") or "").strip()
            trigger_kind = str(user_input["trigger_kind"])
            template = str(user_input.get("ring_text") or "").strip()
            literal = re.sub(r"{(doorbell|time|person|visitor)}", "", template)
            if "{" in literal or "}" in literal:
                errors["ring_text"] = "ring_placeholder"
            updated = {
                "ring_message": {
                    "targets": [
                        target
                        for target in user_input.get("ring_targets", [])
                        if target in allowed
                    ],
                    "text": template,
                    "link": bool(opener and user_input.get("ring_link")),
                    "cooldown": int(user_input.get("ring_cooldown", 60)),
                    "away": user_input.get("ring_away", []),
                    "start": cv.time(user_input.get("ring_start", "00:00")).isoformat(),
                    "end": cv.time(user_input.get("ring_end", "00:00")).isoformat(),
                },
                "id": model.id,
                "enabled": bool(user_input["enabled"]),
                "name": str(user_input["name"]).strip()[:120],
                "adapter": str(user_input["adapter"]),
                "trigger": {
                    "entity_id": ""
                    if trigger_kind == TRIGGER_CARD
                    else str(user_input.get("trigger_entity") or "").strip(),
                    "kind": trigger_kind,
                    **(
                        {"card_button": True}
                        if user_input.get("card_button") or trigger_kind == TRIGGER_CARD
                        else {}
                    ),
                    "state": str(user_input.get("trigger_state") or "on").strip(),
                    "event_type": str(
                        user_input.get("trigger_event_type") or ""
                    ).strip(),
                },
                "poster": {
                    "image_entity": str(user_input.get("image_entity") or "").strip(),
                    "fallback_camera": str(
                        user_input.get("camera_entity") or ""
                    ).strip(),
                },
                "live": {
                    "camera_entity": str(user_input.get("camera_entity") or "").strip(),
                    "go2rtc_stream": str(user_input.get("stream") or "").strip(),
                },
                "actions": {
                    "prepare_script": str(
                        user_input.get("prepare_script") or ""
                    ).strip(),
                    **_opener_actions(user_input),
                },
                "presentation": {
                    "timeout_s": int(user_input["timeout_s"]),
                    "target_stations": list(
                        user_input.get("target_stations", model.target_stations)
                    ),
                },
                "ring_picture": ring_picture,
                **({"take_pictures": False} if not take_pictures else {}),
                "push": {
                    "targets": list(user_input.get("notify_targets") or []),
                    "unlock": bool(user_input.get("notify_unlock", False)),
                },
            }
            assistant: dict[str, Any] = {
                **settings,
                "mode": user_input.get("dialog_mode", mode),
                "url": user_input.get("dialog_url", "").strip(),
                "serial": user_input.get("dialog_serial", "").strip(),
                "pipeline": user_input.get(
                    "dialog_pipeline", settings.get("pipeline", "")
                ),
                "targets": list(dict.fromkeys(user_input.get("dialog_targets", []))),
                "flow": user_input.get("dialog_flow", "standard"),
                "presence": list(dict.fromkeys(user_input.get("dialog_presence", []))),
                "delivery": user_input.get("dialog_delivery", ""),
                "transcript": user_input.get("dialog_transcript", False),
                "rings": user_input.get("dialog_rings", False),
                "confirm_phone": False,
            }
            speaker_entity = str(user_input.get("dialog_speaker_entity") or "").strip()
            if speaker_entity:
                assistant["speaker_entity"] = speaker_entity
            else:
                assistant.pop("speaker_entity", None)
            new_camera = str(user_input.get("camera_entity") or "").strip()
            talk_entity = str(
                next(
                    (
                        c.get("talk_entity") or ""
                        for c in current.get(CONF_CAMERAS, [])
                        if c.get("camera_entity") == new_camera
                    ),
                    "",
                )
            ).strip()
            if talk_entity:
                assistant["talk_entity"] = talk_entity
            else:
                assistant.pop("talk_entity", None)
            if (
                new_camera != model.camera_entity
                or speaker_entity != str(settings.get("speaker_entity") or "")
                or talk_entity != str(settings.get("talk_entity") or "")
                or str(assistant.get("pipeline") or "")
                != str(settings.get("pipeline") or "")
            ) and not user_input.get("dialog_audio_check"):
                assistant.pop("audio_check_passed", None)
            if user_input.get("dialog_audio_check") and not user_input.get("delete"):
                check = await check_door_audio(
                    self.hass,
                    {**assistant, "camera_entity": new_camera},
                    pipeline=str(assistant.get("pipeline") or ""),
                )
                if not check.ok:
                    errors["base"] = check.error_key or "dialog_audio_check_failed"
                    assistant["audio_check_passed"] = False
                else:
                    assistant["audio_check_passed"] = True
                    assistant["stream_delay_s"] = check.stream_delay_s
                    assistant["echo_tail_s"] = check.echo_tail_s
            if (
                assistant["mode"] == "autonomous"
                and updated["enabled"]
                and not user_input.get("delete")
                and "base" not in errors
                and not valid_assistant(
                    {**assistant, "camera_entity": new_camera},
                    [p["value"] for p in pipelines],
                    hass=self.hass,
                )
            ):
                errors["base"] = "dialog_invalid"
            assistant.pop("translate", None)
            if user_input.get("dialog_translate"):
                assistant["translate"] = True
                if (
                    updated["enabled"]
                    and not user_input.get("delete")
                    and not (
                        updated["adapter"] == ADAPTER_EUFY
                        and valid_assistant(assistant, [p["value"] for p in pipelines])
                    )
                ):
                    errors["dialog_translate"] = "dialog_translate_invalid"
            replies = {}
            for language in ("de", "en"):
                field = f"dialog_replies_{language}"
                lines = [
                    line.strip() for line in user_input.get(field, "").splitlines()
                ]
                if len(lines) > len(REPLIES) or any(
                    not line or len(line) > 100 for line in lines
                ):
                    errors[field] = "dialog_replies_invalid"
                elif lines:
                    replies[language] = lines
            if "dialog_faces" in user_input:
                assistant["faces"] = list(dict.fromkeys(user_input["dialog_faces"]))
                assistant["face_seconds"] = int(
                    user_input.get("dialog_face_seconds", FACE_SECONDS)
                )
                try:
                    assistant["face_names"] = parse_names(
                        user_input.get("dialog_face_names", "")
                    )
                except ValueError:
                    errors["dialog_face_names"] = "dialog_face_names_invalid"
            assistant.pop("replies", None)
            if replies:
                assistant["replies"] = replies
            updated["assistant"] = assistant
            if (
                opener
                and opener == user_input.get("prepare_script")
                and not user_input.get("delete")
            ):
                errors["unlock_script"] = "opener_prepare"
            candidate = DoorbellProfile.from_dict(updated)
            if candidate.enabled and not candidate.valid:
                errors["base"] = "doorbell_incomplete"
            if (
                not user_input.get("delete")
                and candidate.camera_entity != model.camera_entity
                and any(
                    c.get("doorbell_id") not in (None, candidate.id)
                    and c["camera_entity"] == candidate.camera_entity
                    for c in current.get(CONF_CAMERAS, [])
                )
            ):
                errors["camera_entity"] = "camera_already_linked"
            if not errors:
                if bool(user_input.get("delete")):
                    profiles = [
                        item
                        for item in raw_profiles
                        if str(item.get("id")) != candidate.id
                    ]
                else:
                    profiles = [
                        item
                        for item in raw_profiles
                        if str(item.get("id")) != candidate.id
                    ]
                    profiles.append(updated)
                profiles.sort(key=lambda item: str(item.get("name", "")).casefold())
                self._doorbell_profile = None
                changes = {CONF_DOORBELL_PROFILES: profiles}
                cameras = [dict(c) for c in current.get(CONF_CAMERAS, [])]
                for camera in cameras:
                    if camera.get("doorbell_id") == candidate.id:
                        if user_input.get("delete"):
                            camera.pop("doorbell_id")
                            camera.pop("doorbell_created", None)
                        else:
                            camera["camera_entity"] = candidate.camera_entity
                            if candidate.take_pictures:
                                camera.pop("take_pictures", None)
                            else:
                                camera["take_pictures"] = False
                        changes[CONF_CAMERAS] = cameras
                return self._save(changes)

        schema_fields: dict[Any, Any] = {
            vol.Required("enabled", default=model.enabled): bool,
            vol.Required("name", default=model.name): str,
            vol.Required("adapter", default=model.adapter): SelectSelector(
                SelectSelectorConfig(
                    options=list(ADAPTERS),
                    mode=SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Optional(
                "trigger_entity", default=model.trigger_entity or vol.UNDEFINED
            ): EntitySelector(
                EntitySelectorConfig(
                    domain=[kind for kind in TRIGGER_KINDS if kind != TRIGGER_CARD]
                )
            ),
            vol.Required("trigger_kind", default=model.trigger_kind): SelectSelector(
                SelectSelectorConfig(
                    options=list(TRIGGER_KINDS),
                    mode=SelectSelectorMode.DROPDOWN,
                    translation_key="doorbell_trigger",
                )
            ),
            vol.Optional("card_button", default=model.card_button): bool,
            vol.Optional("trigger_state", default=model.trigger_state): str,
            vol.Optional("trigger_event_type", default=model.trigger_event_type): str,
            vol.Required("camera_entity", default=model.camera_entity): EntitySelector(
                EntitySelectorConfig(domain="camera")
            ),
            vol.Optional(
                "image_entity",
                description={"suggested_value": model.image_entity},
            ): EntitySelector(EntitySelectorConfig(domain="image")),
            vol.Optional("stream", default=model.stream): str,
            vol.Optional(
                "prepare_script",
                description={"suggested_value": model.prepare_script},
            ): EntitySelector(EntitySelectorConfig(domain="script")),
            **_opener_fields(model),
            vol.Required("timeout_s", default=model.timeout_s): NumberSelector(
                NumberSelectorConfig(
                    min=10,
                    max=180,
                    step=1,
                    mode=NumberSelectorMode.BOX,
                    unit_of_measurement="s",
                )
            ),
        }
        delivery = settings.get("delivery", "")
        labels = await self._door_labels()
        sensors = {key: key for key in self.hass.states.async_entity_ids("sensor")}
        schema_fields.update(
            {
                vol.Required("dialog_mode", default=mode): SelectSelector(
                    SelectSelectorConfig(
                        options=["off", "assisted", "autonomous"],
                        translation_key="dialog_mode",
                    )
                ),
                vol.Optional(
                    "dialog_rings", default=settings.get("rings", False)
                ): bool,
                vol.Optional("dialog_url", default=settings.get("url", "")): str,
                vol.Optional("dialog_serial", default=settings.get("serial", "")): str,
                vol.Optional(
                    "dialog_speaker_entity",
                    description={
                        "suggested_value": settings.get("speaker_entity") or None
                    },
                ): EntitySelector(EntitySelectorConfig(domain="media_player")),
                vol.Optional("dialog_audio_check", default=False): bool,
                vol.Required(
                    "dialog_flow", default=settings.get("flow", "standard")
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=["standard", "custom"], translation_key="dialog_flow"
                    )
                ),
                vol.Optional(
                    "dialog_presence", default=settings.get("presence", [])
                ): EntitySelector(
                    EntitySelectorConfig(
                        domain=["person", "zone", "group", "binary_sensor"],
                        multiple=True,
                    )
                ),
                vol.Optional("dialog_delivery", default=delivery): _door_choices(
                    {"": labels["none"], **sensors}, delivery
                ),
                vol.Optional(
                    "dialog_translate", default=settings.get("translate", False)
                ): bool,
                vol.Optional(
                    "dialog_transcript", default=settings.get("transcript", False)
                ): bool,
            }
        )
        faces = settings.get("faces", [])
        sources = face_sources(self.hass, faces)
        if sources:
            schema_fields.update(
                {
                    vol.Optional(
                        "dialog_faces", default=[f for f in faces if f in sources]
                    ): EntitySelector(
                        EntitySelectorConfig(include_entities=sources, multiple=True)
                    ),
                    vol.Optional(
                        "dialog_face_names",
                        default="\n".join(
                            f"{name} = {address}"
                            for name, address in settings.get("face_names", {}).items()
                        ),
                    ): TextSelector(TextSelectorConfig(multiline=True)),
                    vol.Optional(
                        "dialog_face_seconds",
                        default=settings.get("face_seconds", FACE_SECONDS),
                    ): NumberSelector(
                        NumberSelectorConfig(
                            min=5,
                            max=60,
                            step=1,
                            mode=NumberSelectorMode.BOX,
                            unit_of_measurement="s",
                        )
                    ),
                }
            )
        for language in ("de", "en"):
            lines = settings.get("replies", {}).get(language, [])
            schema_fields[
                vol.Optional(
                    f"dialog_replies_{language}",
                    default="\n".join(lines),
                )
            ] = TextSelector(TextSelectorConfig(multiline=True))
        selected = settings.get("pipeline", "")
        if pipelines or selected:
            schema_fields[vol.Optional("dialog_pipeline", default=selected)] = (
                _door_choices(
                    {"": labels["none"], **{p["value"]: p["label"] for p in pipelines}},
                    selected,
                )
            )
        if targets:
            schema_fields[
                vol.Optional("dialog_targets", default=settings.get("targets", []))
            ] = SelectSelector(SelectSelectorConfig(options=targets, multiple=True))
        schema_fields[vol.Optional("take_pictures", default=model.take_pictures)] = bool
        schema_fields[vol.Optional("ring_picture", default=model.ring_picture)] = bool
        if contacts:
            schema_fields.update(
                {
                    vol.Optional(
                        "ring_targets",
                        default=[
                            target
                            for target in ring.get("targets", [])
                            if target in allowed
                        ],
                    ): SelectSelector(
                        SelectSelectorConfig(options=contacts, multiple=True)
                    ),
                    vol.Optional(
                        "ring_text",
                        default=preset(self.hass, "ring_default", ring.get("text")),
                    ): vol.All(str, vol.Length(max=500)),
                    vol.Optional(
                        "ring_cooldown", default=ring.get("cooldown", 60)
                    ): vol.All(vol.Coerce(int), vol.Range(min=0, max=86400)),
                    vol.Optional(
                        "ring_away", default=ring.get("away", [])
                    ): EntitySelector(
                        EntitySelectorConfig(domain=["person", "group"], multiple=True)
                    ),
                    vol.Optional(
                        "ring_start", default=ring.get("start", "00:00:00")
                    ): TimeSelector(),
                    vol.Optional(
                        "ring_end", default=ring.get("end", "00:00:00")
                    ): TimeSelector(),
                }
            )
            if model.opener:
                schema_fields[
                    vol.Optional("ring_link", default=ring.get("link", False))
                ] = bool
        destinations = self._door_destinations(model)
        schema_fields.update(destinations)
        if "notify_targets" in destinations:
            schema_fields[
                vol.Optional("notify_unlock", default=model.notify_unlock)
            ] = bool
        if any(str(item.get("id")) == model.id for item in raw_profiles):
            schema_fields[vol.Optional("delete", default=False)] = bool
        return self.async_show_form(
            step_id="doorbell_edit",
            description_placeholders={
                "ring_fields": "{doorbell}, {time}, {person}, {visitor}",
                "faces": "" if sources else labels["faces_missing"],
            },
            data_schema=vol.Schema(schema_fields),
            errors=errors,
        )
