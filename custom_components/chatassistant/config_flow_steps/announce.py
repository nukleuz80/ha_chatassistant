"""Options flow steps for announcements, read-aloud, and push notifications."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
    TimeSelector,
)

from ..announce import CONF_XPLORA_ANNOUNCE
from ..const import (
    CONF_ANNOUNCE_CONFERENCE_TEXT,
    CONF_ANNOUNCE_ECHOS,
    CONF_ANNOUNCE_QUIET_FROM,
    CONF_ANNOUNCE_QUIET_TO,
    CONF_ANNOUNCE_TEXT,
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
    DEFAULT_ANNOUNCE_CONFERENCE_TEXT,
    DEFAULT_ANNOUNCE_TEXT,
    DEFAULT_PUSH_REPLIES,
    DEFAULT_READ_LONG,
    PUSH_EVENT_INCOMING,
    PUSH_EVENT_MISSED,
)
from ..notify_channels import CONF_XPLORA_NOTIFY, CONF_XPLORA_NOTIFY_TARGETS
from ..push import phone_targets

_LOGGER = logging.getLogger(__name__)

_PASSWORD_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
PHONEBOOK_OFF = "off"
PHONEBOOK_MANUAL = "manual"





class AnnounceOptionsMixin:
    """Options flow steps for announcements, read-aloud, and push notifications."""

    async def async_step_announce(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """User names next to device names and Echo announcements (v2.13.0)."""
        current = {**self.config_entry.data, **self.config_entry.options}
        if user_input is not None:
            return self._save(
                {
                    CONF_SHOW_USER_NAME: user_input[CONF_SHOW_USER_NAME],
                    CONF_ANNOUNCE_ECHOS: list(
                        user_input.get(CONF_ANNOUNCE_ECHOS) or []
                    ),
                    CONF_ANNOUNCE_TEXT: str(
                        user_input.get(CONF_ANNOUNCE_TEXT) or ""
                    ).strip()
                    or DEFAULT_ANNOUNCE_TEXT,
                    CONF_ANNOUNCE_CONFERENCE_TEXT: str(
                        user_input.get(CONF_ANNOUNCE_CONFERENCE_TEXT) or ""
                    ).strip()
                    or DEFAULT_ANNOUNCE_CONFERENCE_TEXT,
                    CONF_ANNOUNCE_QUIET_FROM: user_input.get(CONF_ANNOUNCE_QUIET_FROM)
                    or "",
                    CONF_ANNOUNCE_QUIET_TO: user_input.get(CONF_ANNOUNCE_QUIET_TO)
                    or "",
                    CONF_XPLORA_ANNOUNCE: bool(user_input.get(CONF_XPLORA_ANNOUNCE)),
                }
            )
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
                    default=current.get(CONF_ANNOUNCE_TEXT) or DEFAULT_ANNOUNCE_TEXT,
                ): str,
                vol.Optional(
                    CONF_ANNOUNCE_CONFERENCE_TEXT,
                    default=current.get(CONF_ANNOUNCE_CONFERENCE_TEXT)
                    or DEFAULT_ANNOUNCE_CONFERENCE_TEXT,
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
                    CONF_XPLORA_ANNOUNCE,
                    default=current.get(CONF_XPLORA_ANNOUNCE, False),
                ): bool,
            }
        )
        return self.async_show_form(step_id="announce", data_schema=schema)

    async def async_step_read_aloud(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Voice and speakers for reading messenger chats aloud (v2.58.0)."""
        current = {**self.config_entry.data, **self.config_entry.options}
        if user_input is not None:
            return self._save(
                {
                    CONF_READ_ENGINE: str(user_input.get(CONF_READ_ENGINE) or ""),
                    CONF_READ_TARGETS: list(user_input.get(CONF_READ_TARGETS) or []),
                    CONF_READ_LONG: int(user_input[CONF_READ_LONG]),
                    CONF_READ_SENDER: bool(user_input[CONF_READ_SENDER]),
                    CONF_READ_SKIP_MUTED: bool(user_input[CONF_READ_SKIP_MUTED]),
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
            }
        )
        return self.async_show_form(step_id="read_aloud", data_schema=schema)

    async def async_step_push(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Pushes to the companion app with reply buttons (v2.25.0)."""
        current = {**self.config_entry.data, **self.config_entry.options}
        if user_input is not None:
            replies = [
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
                    CONF_PUSH_REPLIES: "\n".join(replies),
                    CONF_XPLORA_NOTIFY: bool(user_input.get(CONF_XPLORA_NOTIFY)),
                    CONF_XPLORA_NOTIFY_TARGETS: list(
                        user_input.get(CONF_XPLORA_NOTIFY_TARGETS) or []
                    ),
                }
            )
        phones = phone_targets(self.hass)
        phone_options = [
            {"value": phone.service, "label": phone.name} for phone in phones
        ]
        targets = current.get(CONF_PUSH_TARGETS)
        if targets is None:
            legacy = str(current.get(CONF_NOTIFY_SERVICE) or "").removeprefix("notify.")
            targets = [legacy] if legacy.startswith("mobile_app_") else []
        replies = current.get(CONF_PUSH_REPLIES)
        if replies is None:
            replies = "\n".join(DEFAULT_PUSH_REPLIES)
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
                    default=list(current.get(CONF_XPLORA_NOTIFY_TARGETS) or []),
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=phone_options,
                        multiple=True,
                        mode=SelectSelectorMode.LIST,
                    )
                ),
            }
        )
        return self.async_show_form(step_id="push", data_schema=schema)

