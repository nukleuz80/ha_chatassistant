"""Options flow steps for reachability, cameras, and doorbells."""

from __future__ import annotations

import logging
import re
from typing import TYPE_CHECKING, Any
import uuid

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.config_entries import ConfigFlowResult
from homeassistant.core import valid_entity_id
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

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
from ..door_dialog import REPLIES
from ..door_flow import valid_assistant
from ..doorbell import (
    ADAPTER_GENERIC,
    ADAPTERS,
    DoorbellProfile,
    migrate_legacy_doorbell,
)

_LOGGER = logging.getLogger(__name__)

_PASSWORD_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
PHONEBOOK_OFF = "off"
PHONEBOOK_MANUAL = "manual"



from .. import config_flow as _cf
from .common import _OptionsBase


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
                        default=self.config_entry.options.get(CONF_AUTO_REGISTER, False),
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

    async def _async_camera_form(
        self, step_id: str, user_input: dict[str, Any] | None
    ) -> ConfigFlowResult:
        cameras = list(self.config_entry.options.get(CONF_CAMERAS, []))
        selected = next((c for c in cameras if c["id"] == self._camera_id), None)
        if self._camera_id is not None and selected is None:
            return await self.async_step_cameras()
        errors: dict[str, str] = {}
        if user_input is not None:
            self._read_form(user_input)
            if selected and user_input.get("delete"):
                cameras.remove(selected)
                return self._save({CONF_CAMERAS: cameras})
            stream = user_input.get("stream", "").strip()
            if stream and not re.fullmatch(CAMERA_STREAM_NAME_PATTERN, stream):
                errors["stream"] = "camera_stream_name"
            entity_id = user_input.get("camera_entity") or ""
            if not valid_entity_id(entity_id) or not entity_id.startswith("camera."):
                errors["camera_entity"] = "camera_entity_invalid"
            if not errors:
                camera = {
                    "id": self._camera_id or f"camera_{uuid.uuid4().hex}",
                    "camera_entity": entity_id,
                    "name": user_input.get("name", "").strip()[:120],
                    "stream": stream,
                }
                if selected:
                    cameras[cameras.index(selected)] = camera
                else:
                    cameras.append(camera)
                return self._save({CONF_CAMERAS: cameras})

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
        }
        if selected:
            fields[vol.Optional("delete", default=False)] = bool
        return self.async_show_form(
            step_id=step_id, data_schema=vol.Schema(fields), errors=errors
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

        options: list[SelectOptionDict] = [
            {"value": "add", "label": "➕ Türklingel hinzufügen"}
        ]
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
                    f"({item['confidence']} % erkannt"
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
        current = {**self.config_entry.data, **self.config_entry.options}
        raw_profiles = list(
            current.get(CONF_DOORBELL_PROFILES) or migrate_legacy_doorbell(current)
        )
        profile = self._doorbell_profile
        if profile is None:
            return await self.async_step_doorbell()
        model = DoorbellProfile.from_dict(profile)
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
        if user_input is not None:
            self._read_form(user_input)
            updated = {
                "id": model.id,
                "enabled": bool(user_input["enabled"]),
                "name": str(user_input["name"]).strip()[:120],
                "adapter": str(user_input["adapter"]),
                "trigger": {
                    "entity_id": str(user_input.get("trigger_entity") or "").strip(),
                    "kind": str(user_input["trigger_kind"]),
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
                    "unlock_script": str(user_input.get("unlock_script") or "").strip(),
                },
                "presentation": {
                    "timeout_s": int(user_input["timeout_s"]),
                    "target_stations": list(
                        user_input.get("target_stations") or model.target_stations
                    ),
                },
                "push": {
                    "targets": list(user_input.get("notify_targets") or []),
                    "unlock": bool(user_input.get("notify_unlock", False)),
                },
            }
            assistant: dict[str, Any] = {
                "mode": user_input.get("dialog_mode", mode),
                "url": user_input.get("dialog_url", "").strip(),
                "serial": user_input.get("dialog_serial", "").strip(),
                "pipeline": user_input.get("dialog_pipeline", ""),
                "targets": list(dict.fromkeys(user_input.get("dialog_targets", []))),
                "flow": user_input.get("dialog_flow", "standard"),
                "presence": list(dict.fromkeys(user_input.get("dialog_presence", []))),
                "delivery": user_input.get("dialog_delivery", ""),
                "transcript": user_input.get("dialog_transcript", False),
                "rings": user_input.get("dialog_rings", False),
                "confirm_phone": False,
            }
            if (
                assistant["mode"] == "autonomous"
                and updated["enabled"]
                and not user_input.get("delete")
                and not valid_assistant(assistant, [p["value"] for p in pipelines])
            ):
                errors["base"] = "dialog_invalid"
            replies = {}
            for language in ("de", "en"):
                field = f"dialog_replies_{language}"
                lines = [line.strip() for line in user_input.get(field, "").splitlines()]
                if len(lines) > len(REPLIES) or any(
                    not line or len(line) > 100 for line in lines
                ):
                    errors[field] = "dialog_replies_invalid"
                elif lines:
                    replies[language] = lines
            if replies:
                assistant["replies"] = replies
            updated["assistant"] = assistant
            candidate = DoorbellProfile.from_dict(updated)
            if candidate.enabled and not candidate.valid:
                errors["base"] = "doorbell_incomplete"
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
                return self._save({CONF_DOORBELL_PROFILES: profiles})

        runtime_data = self._runtime_data()
        manager = (
            runtime_data.session_manager
            if runtime_data is not None
            else self.hass.data.get(DOMAIN, {}).get("session_manager")
        )
        station_options: list[SelectOptionDict] = (
            [
                {
                    "value": station.station_id,
                    "label": station.label,
                }
                for station in manager._stations.values()
                if manager is not None and not station.is_remote
            ]
            if manager is not None
            else []
        )
        schema_fields: dict[Any, Any] = {
            vol.Required("enabled", default=model.enabled): bool,
            vol.Required("name", default=model.name): str,
            vol.Required("adapter", default=model.adapter): SelectSelector(
                SelectSelectorConfig(
                    options=list(ADAPTERS),
                    mode=SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Required(
                "trigger_entity", default=model.trigger_entity
            ): EntitySelector(EntitySelectorConfig(domain=["binary_sensor", "event"])),
            vol.Required("trigger_kind", default=model.trigger_kind): SelectSelector(
                SelectSelectorConfig(
                    options=["event", "binary_sensor"],
                    mode=SelectSelectorMode.LIST,
                )
            ),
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
            vol.Optional(
                "unlock_script",
                description={"suggested_value": model.unlock_script},
            ): EntitySelector(EntitySelectorConfig(domain="script")),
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
                vol.Optional(
                    "dialog_delivery",
                    description={"suggested_value": settings.get("delivery", "")},
                ): EntitySelector(EntitySelectorConfig(domain="sensor")),
                vol.Optional(
                    "dialog_transcript", default=settings.get("transcript", False)
                ): bool,
            }
        )
        for language in ("de", "en"):
            lines = settings.get("replies", {}).get(language, [])
            schema_fields[
                vol.Optional(
                    f"dialog_replies_{language}",
                    description={"suggested_value": "\n".join(lines)},
                )
            ] = TextSelector(TextSelectorConfig(multiline=True))
        if pipelines:
            schema_fields[
                vol.Optional(
                    "dialog_pipeline",
                    description={"suggested_value": settings.get("pipeline", "")},
                )
            ] = SelectSelector(SelectSelectorConfig(options=pipelines))
        if targets:
            schema_fields[
                vol.Optional("dialog_targets", default=settings.get("targets", []))
            ] = SelectSelector(SelectSelectorConfig(options=targets, multiple=True))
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
            schema_fields[
                vol.Optional("notify_unlock", default=model.notify_unlock)
            ] = bool
        if any(str(item.get("id")) == model.id for item in raw_profiles):
            schema_fields[vol.Optional("delete", default=False)] = bool
        return self.async_show_form(
            step_id="doorbell_edit",
            data_schema=vol.Schema(schema_fields),
            errors=errors,
        )
