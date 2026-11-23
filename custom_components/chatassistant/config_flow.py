"""Config flow for ChatAssistant."""
from __future__ import annotations

from typing import Any
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult

from .const import (
    CONF_AI_PROMPT,
    CONF_AI_SUMMARY_ENABLED,
    CONF_CONVERSATION_AGENT,
    CONF_MY_NABU_URL,
    CONF_NOTIFY_SERVICE,
    CONF_REMOTE_ENABLED,
    CONF_REMOTE_NAME,
    CONF_REMOTE_URL,
    CONF_ROOM_ID,
    CONF_ROOM_NAME,
    CONF_SHARED_SECRET,
    CONF_SIGNAL_ENABLED,
    CONF_SIGNAL_NOTIFY_SERVICE,
    CONF_SIGNAL_RECIPIENT,
    CONF_SIGNAL_SEND_SNAPSHOT,
    CONF_TELEGRAM_CHAT_ID,
    CONF_TELEGRAM_ENABLED,
    CONF_TELEGRAM_SEND_SNAPSHOT,
    CONF_WHATSAPP_ENABLED,
    CONF_WHATSAPP_NOTIFY_SERVICE,
    CONF_WHATSAPP_RECIPIENT,
    CONF_WHATSAPP_SEND_SNAPSHOT,
    DEFAULT_AI_PROMPT,
    DEFAULT_REMOTE_NAME,
    DOMAIN,
)


class ChatAssistantConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for ChatAssistant."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Get the options flow for this handler."""
        return ChatAssistantOptionsFlow(config_entry)

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the initial step."""
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()

        if user_input is not None:
            return self.async_create_entry(title="ChatAssistant", data=user_input)

        return self.async_show_form(step_id="user")

    async def async_step_import(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle import from YAML configuration."""
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title="ChatAssistant", data={})


class ChatAssistantOptionsFlow(config_entries.OptionsFlow):
    """Handle options for ChatAssistant."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        """Initialize options flow."""
        self.config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Manage the options."""
        errors: dict[str, str] = {}

        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        current_options = {**self.config_entry.data, **self.config_entry.options}

        detected_nabu_url = ""
        try:
            from homeassistant.components import cloud

            if cloud.async_is_logged_in(self.hass):
                detected_nabu_url = cloud.async_remote_ui_url(self.hass) or ""
        except Exception:
            pass

        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_REMOTE_ENABLED,
                    default=current_options.get(CONF_REMOTE_ENABLED, False),
                ): bool,
                vol.Optional(
                    CONF_REMOTE_NAME,
                    default=current_options.get(CONF_REMOTE_NAME, DEFAULT_REMOTE_NAME),
                ): str,
                vol.Optional(
                    CONF_REMOTE_URL,
                    default=current_options.get(CONF_REMOTE_URL, ""),
                ): str,
                vol.Optional(
                    CONF_SHARED_SECRET,
                    default=current_options.get(CONF_SHARED_SECRET, ""),
                ): str,
                vol.Optional(
                    CONF_MY_NABU_URL,
                    default=current_options.get(CONF_MY_NABU_URL, detected_nabu_url),
                ): str,
                vol.Optional(
                    CONF_ROOM_ID,
                    default=current_options.get(CONF_ROOM_ID, ""),
                ): str,
                vol.Optional(
                    CONF_ROOM_NAME,
                    default=current_options.get(CONF_ROOM_NAME, "Kumpel (Raum)"),
                ): str,
                vol.Optional(
                    CONF_NOTIFY_SERVICE,
                    default=current_options.get(CONF_NOTIFY_SERVICE, ""),
                ): str,
                vol.Optional(
                    CONF_TELEGRAM_ENABLED,
                    default=current_options.get(CONF_TELEGRAM_ENABLED, False),
                ): bool,
                vol.Optional(
                    CONF_TELEGRAM_CHAT_ID,
                    default=current_options.get(CONF_TELEGRAM_CHAT_ID, ""),
                ): str,
                vol.Optional(
                    CONF_TELEGRAM_SEND_SNAPSHOT,
                    default=current_options.get(CONF_TELEGRAM_SEND_SNAPSHOT, True),
                ): bool,
                vol.Optional(
                    CONF_WHATSAPP_ENABLED,
                    default=current_options.get(CONF_WHATSAPP_ENABLED, False),
                ): bool,
                vol.Optional(
                    CONF_WHATSAPP_NOTIFY_SERVICE,
                    default=current_options.get(CONF_WHATSAPP_NOTIFY_SERVICE, "notify.whatsapp"),
                ): str,
                vol.Optional(
                    CONF_WHATSAPP_RECIPIENT,
                    default=current_options.get(CONF_WHATSAPP_RECIPIENT, ""),
                ): str,
                vol.Optional(
                    CONF_WHATSAPP_SEND_SNAPSHOT,
                    default=current_options.get(CONF_WHATSAPP_SEND_SNAPSHOT, True),
                ): bool,
                vol.Optional(
                    CONF_SIGNAL_ENABLED,
                    default=current_options.get(CONF_SIGNAL_ENABLED, False),
                ): bool,
                vol.Optional(
                    CONF_SIGNAL_NOTIFY_SERVICE,
                    default=current_options.get(CONF_SIGNAL_NOTIFY_SERVICE, "notify.signal"),
                ): str,
                vol.Optional(
                    CONF_SIGNAL_RECIPIENT,
                    default=current_options.get(CONF_SIGNAL_RECIPIENT, ""),
                ): str,
                vol.Optional(
                    CONF_SIGNAL_SEND_SNAPSHOT,
                    default=current_options.get(CONF_SIGNAL_SEND_SNAPSHOT, True),
                ): bool,
                vol.Optional(
                    CONF_AI_SUMMARY_ENABLED,
                    default=current_options.get(CONF_AI_SUMMARY_ENABLED, True),
                ): bool,
                vol.Optional(
                    CONF_CONVERSATION_AGENT,
                    default=current_options.get(CONF_CONVERSATION_AGENT, "conversation.home_assistant"),
                ): str,
                vol.Optional(
                    CONF_AI_PROMPT,
                    default=current_options.get(CONF_AI_PROMPT, DEFAULT_AI_PROMPT),
                ): str,
            }
        )

        return self.async_show_form(
            step_id="init",
            data_schema=schema,
            errors=errors,
            description_placeholders={
                "detected_nabu_url": detected_nabu_url
                or "Nicht erkannt (Bitte manuell eingeben)"
            },
        )
