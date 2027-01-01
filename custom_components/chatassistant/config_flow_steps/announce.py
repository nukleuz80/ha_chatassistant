"""Options flow steps for announcements, read-aloud, and push notifications."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any, cast

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.config_entries import ConfigFlowResult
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
    TimeSelector,
)
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util import dt as dt_util

from ..announce import (
    ANNOUNCEMENT_KINDS,
    CONF_XPLORA_ANNOUNCE,
    VOLUME_DAY,
    VOLUME_DEFAULTS,
    VOLUME_ECHOS,
    VOLUME_ENABLED,
    VOLUME_EXCEPTIONS,
    VOLUME_MIN,
    VOLUME_START,
    VolumePlan,
    echo_levels,
    volume_exceptions,
)
from ..const import (
    CONF_ANNOUNCE_CONFERENCE_TEXT,
    CONF_ANNOUNCE_ECHOS,
    CONF_ANNOUNCE_QUIET_FROM,
    CONF_ANNOUNCE_QUIET_TO,
    CONF_ANNOUNCE_TEXT,
    CONF_MESSENGER_PUSH_GROUPS,
    CONF_MESSENGER_PUSH_MODULES,
    CONF_MESSENGER_PUSH_TARGETS,
    CONF_NOTIFY_SERVICE,
    CONF_PUSH_EVENTS,
    CONF_PUSH_OWN_USER_ONLY,
    CONF_PUSH_REPLIES,
    CONF_PUSH_TARGETS,
    CONF_READ_ENGINE,
    CONF_READ_LONG,
    CONF_READ_SENDER,
    CONF_READ_SKIP_MUTED,
    CONF_READ_TARGETS,
    CONF_SHOW_USER_NAME,
    CONF_VOICE_CONFIRM,
    CONF_VOICE_MESSAGES,
    DEFAULT_MESSENGER_PUSH_MODULES,
    DEFAULT_READ_LONG,
    DOMAIN,
    MESSENGER_PUSH_MODULES,
    PUSH_EVENT_INCOMING,
    PUSH_EVENT_MISSED,
)
from ..notify_channels import CONF_XPLORA_NOTIFY, CONF_XPLORA_NOTIFY_TARGETS
from ..push import phone_targets
from ..texts import preset

_LOGGER = logging.getLogger(__name__)

_PASSWORD_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
PHONEBOOK_OFF = "off"
PHONEBOOK_MANUAL = "manual"


def _validate_levels(values: dict[str, Any]) -> dict[str, str]:
    """Normalize whole numbers returned by HA's number selectors."""
    errors = {}
    for key in (VOLUME_DAY, VOLUME_MIN):
        if values[key] != int(values[key]):
            errors[key] = "announce_volume_integer"
        else:
            values[key] = int(values[key])
    if not errors and values[VOLUME_MIN] > values[VOLUME_DAY]:
        errors[VOLUME_MIN] = "announce_volume_invalid"
    return errors


from .common import _OptionsBase


class AnnounceOptionsMixin(_OptionsBase):
    """Options flow steps for announcements, read-aloud, and push notifications."""

    async def async_step_announce(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """User names next to device names and Echo announcements (v2.13.0)."""
        current = {
            **VOLUME_DEFAULTS,
            **self.config_entry.data,
            **self.config_entry.options,
            **getattr(self, "_announcement", {}),
        }
        errors = {}
        if user_input is not None:
            self._read_form(user_input)
            self._announcement = {
                **{key: current[key] for key in VOLUME_DEFAULTS},
                VOLUME_ENABLED: user_input.get(VOLUME_ENABLED, False),
                CONF_SHOW_USER_NAME: user_input[CONF_SHOW_USER_NAME],
                CONF_ANNOUNCE_ECHOS: list(user_input.get(CONF_ANNOUNCE_ECHOS) or []),
                CONF_ANNOUNCE_TEXT: preset(
                    self.hass,
                    "default_announce_text",
                    user_input.get(CONF_ANNOUNCE_TEXT),
                ),
                CONF_ANNOUNCE_CONFERENCE_TEXT: preset(
                    self.hass,
                    "default_announce_conference_text",
                    user_input.get(CONF_ANNOUNCE_CONFERENCE_TEXT),
                ),
                CONF_ANNOUNCE_QUIET_FROM: user_input.get(CONF_ANNOUNCE_QUIET_FROM)
                or "",
                CONF_ANNOUNCE_QUIET_TO: user_input.get(CONF_ANNOUNCE_QUIET_TO) or "",
                CONF_XPLORA_ANNOUNCE: bool(user_input.get(CONF_XPLORA_ANNOUNCE)),
            }
            self._announcement[VOLUME_EXCEPTIONS] = volume_exceptions(current)
            self._announcement[VOLUME_ECHOS] = {
                entity: pair
                for entity, pair in echo_levels(current).items()
                if entity in self._announcement[CONF_ANNOUNCE_ECHOS]
            }
            current.update(self._announcement)
            if bool(current[CONF_ANNOUNCE_QUIET_FROM]) != bool(
                current[CONF_ANNOUNCE_QUIET_TO]
            ):
                errors["base"] = "announce_quiet_pair"
            elif not current[VOLUME_ENABLED]:
                return self._save(self._announcement)
            elif not VolumePlan.from_options(current):
                return await self.async_step_announce_schedule()
            else:
                return await self.async_step_announce_review()
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_SHOW_USER_NAME,
                    default=current.get(CONF_SHOW_USER_NAME, True),
                ): bool,
                vol.Optional(
                    CONF_ANNOUNCE_ECHOS,
                    default=list(current.get(CONF_ANNOUNCE_ECHOS) or []),
                ): EntitySelector(
                    EntitySelectorConfig(
                        domain="media_player", integration="alexa_media", multiple=True
                    )
                ),
                vol.Optional(
                    CONF_ANNOUNCE_TEXT,
                    default=preset(
                        self.hass,
                        "default_announce_text",
                        current.get(CONF_ANNOUNCE_TEXT),
                    ),
                ): str,
                vol.Optional(
                    CONF_ANNOUNCE_CONFERENCE_TEXT,
                    default=preset(
                        self.hass,
                        "default_announce_conference_text",
                        current.get(CONF_ANNOUNCE_CONFERENCE_TEXT),
                    ),
                ): str,
                vol.Optional(
                    CONF_ANNOUNCE_QUIET_FROM,
                    description={
                        "suggested_value": current.get(CONF_ANNOUNCE_QUIET_FROM) or None
                    },
                ): TimeSelector(),
                vol.Optional(
                    CONF_ANNOUNCE_QUIET_TO,
                    description={
                        "suggested_value": current.get(CONF_ANNOUNCE_QUIET_TO) or None
                    },
                ): TimeSelector(),
                vol.Optional(
                    VOLUME_ENABLED,
                    default=current.get(VOLUME_ENABLED) is True,
                ): bool,
                vol.Optional(
                    CONF_XPLORA_ANNOUNCE,
                    default=current.get(CONF_XPLORA_ANNOUNCE, False),
                ): bool,
            }
        )
        return self.async_show_form(
            step_id="announce",
            data_schema=schema,
            errors=errors,
            description_placeholders=await self._volume_preview(current),
        )

    async def _volume_preview(self, options: dict[str, Any]) -> dict[str, str]:
        strings = await async_get_translations(
            self.hass,
            cast(str, self.context.get("language") or self.hass.config.language),
            "common",
            [DOMAIN],
        )

        def translated(key: str, **values: Any) -> str:
            return strings[f"component.{DOMAIN}.common.announce_volume_{key}"].format(
                **values
            )

        lines = []
        if not options.get(CONF_ANNOUNCE_ECHOS):
            lines.append(translated("empty"))
        if plan := VolumePlan.from_options(options):
            lines.append(
                translated(
                    "summary",
                    day=plan.day,
                    start=str(plan.start)[:5],
                    minimum=plan.minimum,
                )
            )
            if (
                plan.quiet_from is None
                or plan.quiet_to is None
                or plan.quiet_from == plan.quiet_to
            ):
                lines.append(translated("midnight"))
            if plan.exceptions or plan.echos:
                lines.append(
                    translated(
                        "exceptions", kinds=len(plan.exceptions), echos=len(plan.echos)
                    )
                )
            level = plan.level(dt_util.now())
            if level is None:
                lines.append(translated("quiet", end=str(plan.quiet_to)[:5]))
            else:
                lines.append(translated("now", level=level))
        else:
            lines.append(translated("off"))
        return {"volume": " ".join(lines)}

    async def async_step_announce_review(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Review pending changes before committing them together."""
        if self._back:
            return self._save(self._announcement)
        return self.async_show_menu(
            step_id="announce_review",
            menu_options=[
                "announce_save",
                "announce_schedule",
                "announce_exceptions",
                "announce",
                "announce_back",
            ],
            description_placeholders=await self._volume_preview(self._announcement),
        )

    async def async_step_announce_back(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Keep the reviewed draft when returning to notifications."""
        self._back = True
        return self._save(self._announcement)

    async def async_step_announce_save(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Save the complete announcement draft."""
        return self._save(self._announcement)

    async def async_step_announce_schedule(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Edit only the three configurable parameters of the hourly schedule."""
        current = self._announcement.copy()
        errors = {}
        if user_input is not None:
            self._read_form(user_input)
            current.update(user_input)
            errors = _validate_levels(current)
            if not errors:
                if not VolumePlan.from_options(current):
                    errors[VOLUME_START] = "announce_volume_time"
                else:
                    self._announcement = current
                    return await self.async_step_announce_review()

        number = NumberSelector(NumberSelectorConfig(min=1, max=10, step=1))
        schema = vol.Schema(
            {
                vol.Required(VOLUME_DAY, default=current[VOLUME_DAY]): number,
                vol.Required(VOLUME_MIN, default=current[VOLUME_MIN]): number,
                vol.Required(
                    VOLUME_START, default=current[VOLUME_START]
                ): TimeSelector(),
            }
        )
        return self.async_show_form(
            step_id="announce_schedule",
            data_schema=schema,
            errors=errors,
            description_placeholders=await self._volume_preview(current),
        )

    async def async_step_announce_exceptions(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose daytime announcements and optionally edit one selected Echo."""
        draft = self._announcement
        echos = draft[CONF_ANNOUNCE_ECHOS]
        if user_input is not None:
            self._read_form(user_input)
            draft[VOLUME_EXCEPTIONS] = volume_exceptions(user_input)
            if user_input.get("echo") in echos:
                self._volume_echo = user_input["echo"]
                return await self.async_step_announce_echo()
            return await self.async_step_announce_review()

        fields: dict[vol.Marker, SelectSelector | EntitySelector] = {
            vol.Required(
                VOLUME_EXCEPTIONS, default=draft[VOLUME_EXCEPTIONS]
            ): SelectSelector(
                SelectSelectorConfig(
                    options=list(ANNOUNCEMENT_KINDS),
                    multiple=True,
                    mode=SelectSelectorMode.LIST,
                    translation_key=VOLUME_EXCEPTIONS,
                )
            )
        }
        if echos:
            fields[vol.Optional("echo")] = EntitySelector(
                EntitySelectorConfig(include_entities=echos)
            )
        return self.async_show_form(
            step_id="announce_exceptions", data_schema=vol.Schema(fields)
        )

    async def async_step_announce_echo(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Set a pair of levels or restore inheritance for this Echo."""
        overrides = self._announcement[VOLUME_ECHOS]
        entity = self._volume_echo
        current = overrides.get(entity, self._announcement)
        errors = {}
        if user_input is not None:
            self._read_form(user_input)
            if not user_input["custom"]:
                overrides.pop(entity, None)
                return await self.async_step_announce_review()
            current = user_input
            errors = _validate_levels(current)
            if not errors:
                overrides[entity] = {
                    key: current[key] for key in (VOLUME_DAY, VOLUME_MIN)
                }
                return await self.async_step_announce_review()

        number = NumberSelector(NumberSelectorConfig(min=1, max=10, step=1))
        return self.async_show_form(
            step_id="announce_echo",
            description_placeholders={"echo": entity},
            data_schema=vol.Schema(
                {
                    vol.Required(
                        "custom", default=current.get("custom", entity in overrides)
                    ): bool,
                    vol.Required(VOLUME_DAY, default=current[VOLUME_DAY]): number,
                    vol.Required(VOLUME_MIN, default=current[VOLUME_MIN]): number,
                }
            ),
            errors=errors,
        )

    async def async_step_read_aloud(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Voice and speakers for reading messenger chats aloud (v2.58.0)."""
        current = {**self.config_entry.data, **self.config_entry.options}
        if user_input is not None:
            self._read_form(user_input)
            return self._save(
                {
                    CONF_READ_ENGINE: str(user_input.get(CONF_READ_ENGINE) or ""),
                    CONF_READ_TARGETS: list(user_input.get(CONF_READ_TARGETS) or []),
                    CONF_READ_LONG: int(user_input[CONF_READ_LONG]),
                    CONF_READ_SENDER: bool(user_input[CONF_READ_SENDER]),
                    CONF_READ_SKIP_MUTED: bool(user_input[CONF_READ_SKIP_MUTED]),
                    CONF_VOICE_MESSAGES: bool(user_input.get(CONF_VOICE_MESSAGES)),
                    CONF_VOICE_CONFIRM: bool(user_input.get(CONF_VOICE_CONFIRM, True)),
                }
            )
        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_READ_ENGINE,
                    description={
                        "suggested_value": current.get(CONF_READ_ENGINE) or None
                    },
                ): EntitySelector(EntitySelectorConfig(domain="tts")),
                vol.Optional(
                    CONF_READ_TARGETS,
                    default=list(current.get(CONF_READ_TARGETS) or []),
                ): EntitySelector(
                    EntitySelectorConfig(domain="media_player", multiple=True)
                ),
                vol.Required(
                    CONF_READ_LONG,
                    default=int(current.get(CONF_READ_LONG) or DEFAULT_READ_LONG),
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=80,
                        max=2000,
                        step=10,
                        mode=NumberSelectorMode.BOX,
                        unit_of_measurement="Zeichen",
                    )
                ),
                vol.Required(
                    CONF_READ_SENDER, default=current.get(CONF_READ_SENDER, True)
                ): bool,
                vol.Required(
                    CONF_READ_SKIP_MUTED,
                    default=current.get(CONF_READ_SKIP_MUTED, True),
                ): bool,
                vol.Required(
                    CONF_VOICE_MESSAGES,
                    default=current.get(CONF_VOICE_MESSAGES, False),
                ): bool,
                vol.Required(
                    CONF_VOICE_CONFIRM,
                    default=current.get(CONF_VOICE_CONFIRM, True),
                ): bool,
            }
        )
        return self.async_show_form(step_id="read_aloud", data_schema=schema)

    async def async_step_push(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pushes to the companion app with reply buttons (v2.25.0)."""
        current = {**self.config_entry.data, **self.config_entry.options}
        if user_input is not None:
            self._read_form(user_input)
            reply_lines = [
                line.strip()[:60]
                for line in str(user_input.get(CONF_PUSH_REPLIES) or "").splitlines()
                if line.strip()
            ][:10]
            return self._save(
                {
                    CONF_PUSH_TARGETS: list(user_input.get(CONF_PUSH_TARGETS) or []),
                    CONF_PUSH_OWN_USER_ONLY: bool(
                        user_input.get(CONF_PUSH_OWN_USER_ONLY)
                    ),
                    CONF_PUSH_EVENTS: list(user_input.get(CONF_PUSH_EVENTS) or []),
                    CONF_PUSH_REPLIES: "\n".join(reply_lines),
                    CONF_XPLORA_NOTIFY: bool(user_input.get(CONF_XPLORA_NOTIFY)),
                    CONF_XPLORA_NOTIFY_TARGETS: list(
                        user_input.get(CONF_XPLORA_NOTIFY_TARGETS) or []
                    ),
                    CONF_MESSENGER_PUSH_TARGETS: list(
                        user_input.get(CONF_MESSENGER_PUSH_TARGETS) or []
                    ),
                    CONF_MESSENGER_PUSH_MODULES: list(
                        user_input.get(CONF_MESSENGER_PUSH_MODULES) or []
                    ),
                    CONF_MESSENGER_PUSH_GROUPS: bool(
                        user_input.get(CONF_MESSENGER_PUSH_GROUPS)
                    ),
                }
            )
        phones = phone_targets(self.hass)
        phone_options: list[SelectOptionDict] = [
            {"value": phone.service, "label": phone.name} for phone in phones
        ]
        # Keep phones selectable while their notify service is missing.
        xplora_targets = list(current.get(CONF_XPLORA_NOTIFY_TARGETS) or [])
        xplora_options = phone_options + [
            SelectOptionDict(value=service, label=service)
            for service in xplora_targets
            if service not in {phone.service for phone in phones}
        ]
        message_targets = list(current.get(CONF_MESSENGER_PUSH_TARGETS) or [])
        message_options = phone_options + [
            SelectOptionDict(value=service, label=service)
            for service in message_targets
            if service not in {phone.service for phone in phones}
        ]
        targets = current.get(CONF_PUSH_TARGETS)
        if targets is None:
            legacy = str(current.get(CONF_NOTIFY_SERVICE) or "").removeprefix("notify.")
            targets = [legacy] if legacy.startswith("mobile_app_") else []
        replies = current.get(CONF_PUSH_REPLIES)
        if replies is None or str(replies).strip():
            replies = preset(self.hass, "default_push_replies", replies)
        schema = vol.Schema(
            {
                vol.Optional(CONF_PUSH_TARGETS, default=list(targets)): SelectSelector(
                    SelectSelectorConfig(
                        options=phone_options,
                        multiple=True,
                        mode=SelectSelectorMode.LIST,
                        custom_value=True,
                    )
                ),
                vol.Optional(
                    CONF_PUSH_OWN_USER_ONLY,
                    default=current.get(CONF_PUSH_OWN_USER_ONLY, True),
                ): bool,
                vol.Optional(
                    CONF_PUSH_EVENTS,
                    default=list(
                        current.get(CONF_PUSH_EVENTS)
                        or [PUSH_EVENT_INCOMING, PUSH_EVENT_MISSED]
                    ),
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=[PUSH_EVENT_INCOMING, PUSH_EVENT_MISSED],
                        multiple=True,
                        mode=SelectSelectorMode.LIST,
                        translation_key="push_events",
                    )
                ),
                vol.Optional(CONF_PUSH_REPLIES, default=replies): TextSelector(
                    TextSelectorConfig(multiline=True)
                ),
                vol.Optional(
                    CONF_XPLORA_NOTIFY, default=current.get(CONF_XPLORA_NOTIFY, False)
                ): bool,
                vol.Optional(
                    CONF_XPLORA_NOTIFY_TARGETS,
                    default=xplora_targets,
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=xplora_options,
                        multiple=True,
                        mode=SelectSelectorMode.LIST,
                    )
                ),
                vol.Optional(
                    CONF_MESSENGER_PUSH_TARGETS, default=message_targets
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=message_options,
                        multiple=True,
                        mode=SelectSelectorMode.LIST,
                    )
                ),
                vol.Optional(
                    CONF_MESSENGER_PUSH_MODULES,
                    default=list(
                        current.get(
                            CONF_MESSENGER_PUSH_MODULES, DEFAULT_MESSENGER_PUSH_MODULES
                        )
                    ),
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=[
                            SelectOptionDict(
                                value=key,
                                label=(
                                    "WhatsApp"
                                    if key == "whatsapp"
                                    else "PlayStation"
                                    if key == "playstation"
                                    else key.title()
                                ),
                            )
                            for key in MESSENGER_PUSH_MODULES
                        ],
                        multiple=True,
                        mode=SelectSelectorMode.LIST,
                    )
                ),
                vol.Optional(
                    CONF_MESSENGER_PUSH_GROUPS,
                    default=current.get(CONF_MESSENGER_PUSH_GROUPS, False),
                ): bool,
            }
        )
        return self.async_show_form(step_id="push", data_schema=schema)
