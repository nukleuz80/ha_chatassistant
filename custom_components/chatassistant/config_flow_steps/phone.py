"""Options flow steps for landline telephony and Xplora watch access."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.config_entries import ConfigFlowResult
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from ..const import (
    CONF_CARDDAV_PASSWORD,
    CONF_CARDDAV_URL,
    CONF_CARDDAV_USER,
    CONF_PHONE_AMI_PORT,
    CONF_PHONE_ENABLED,
    CONF_PHONE_GUARD,
    CONF_PHONE_HOST,
    CONF_PHONE_SECRET,
    CONF_PHONE_WS_PORT,
    CONF_PHONEBOOK_ENTRY,
    CONF_PHONEBOOK_HOST,
    CONF_PHONEBOOK_PASSWORD,
    CONF_PHONEBOOK_USER,
    CONF_XPLORA_ACCESS,
    CONF_XPLORA_PHONES,
    DEFAULT_PHONE_AMI_PORT,
    DEFAULT_PHONE_GUARD_DELAY,
    DEFAULT_PHONE_HOST,
    DEFAULT_PHONE_WS_PORT,
)
from ..phone_guard import LOOPBACK, get_pipeline
from ..phonebook import carddav_from_options, login_from_options

_LOGGER = logging.getLogger(__name__)

_PASSWORD_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
PHONEBOOK_OFF = "off"
PHONEBOOK_MANUAL = "manual"



from .. import config_flow as _cf
from .common import _OptionsBase


class PhoneOptionsMixin(_OptionsBase):
    """Options flow steps for landline telephony and Xplora watch access."""

    async def async_step_phone(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Landline through the app "Telefon (ChatAssistant)" (v2.32.0)."""
        current = {**self.config_entry.data, **self.config_entry.options}
        errors: dict[str, str] = {}
        if user_input is not None:
            self._read_form(user_input)
            host = str(user_input.get(CONF_PHONE_HOST) or "").strip()
            secret = str(user_input.get(CONF_PHONE_SECRET) or "").strip() or str(
                current.get(CONF_PHONE_SECRET) or ""
            )
            changes: dict[str, Any] = {
                CONF_PHONE_ENABLED: bool(user_input[CONF_PHONE_ENABLED]),
                CONF_PHONE_HOST: host or DEFAULT_PHONE_HOST,
                CONF_PHONE_AMI_PORT: int(user_input[CONF_PHONE_AMI_PORT]),
                CONF_PHONE_WS_PORT: int(user_input[CONF_PHONE_WS_PORT]),
                CONF_PHONE_SECRET: secret,
                CONF_PHONEBOOK_ENTRY: str(user_input.get(CONF_PHONEBOOK_ENTRY) or ""),
                CONF_PHONEBOOK_HOST: str(
                    user_input.get(CONF_PHONEBOOK_HOST) or ""
                ).strip(),
                CONF_PHONEBOOK_USER: str(
                    user_input.get(CONF_PHONEBOOK_USER) or ""
                ).strip(),
                # Empty keeps the stored password
                CONF_PHONEBOOK_PASSWORD: str(
                    user_input.get(CONF_PHONEBOOK_PASSWORD) or ""
                )
                or str(current.get(CONF_PHONEBOOK_PASSWORD) or ""),
                CONF_CARDDAV_URL: str(user_input.get(CONF_CARDDAV_URL) or "").strip(),
                CONF_CARDDAV_USER: str(user_input.get(CONF_CARDDAV_USER) or "").strip(),
                CONF_CARDDAV_PASSWORD: str(user_input.get(CONF_CARDDAV_PASSWORD) or "")
                or str(current.get(CONF_CARDDAV_PASSWORD) or ""),
            }
            choice = changes[CONF_PHONEBOOK_ENTRY]
            if choice in (PHONEBOOK_OFF, PHONEBOOK_MANUAL):
                changes[CONF_PHONEBOOK_ENTRY] = ""
            if choice != PHONEBOOK_MANUAL:
                changes[CONF_PHONEBOOK_HOST] = ""
            if changes[CONF_PHONE_ENABLED]:
                if len(secret) < 16:
                    errors[CONF_PHONE_SECRET] = "phone_secret_short"
                elif error := await _cf.async_test_app(
                    changes[CONF_PHONE_HOST], changes[CONF_PHONE_AMI_PORT], secret
                ):
                    errors["base"] = f"phone_{error}"
                elif choice == PHONEBOOK_MANUAL and not changes[CONF_PHONEBOOK_HOST]:
                    errors[CONF_PHONEBOOK_HOST] = "phonebook_host_missing"
                elif (login := login_from_options(self.hass, changes)) is not None and (
                    book_error := await _cf.async_test_login(self.hass, login)
                ):
                    errors["base"] = book_error
            if (
                not errors
                and (cd_login := carddav_from_options(changes)) is not None
                and (cd_error := await _cf.async_test_carddav(self.hass, cd_login))
            ):
                errors["base"] = cd_error
            if not errors:
                return self._save(changes)
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_PHONE_ENABLED,
                    default=bool(current.get(CONF_PHONE_ENABLED, False)),
                ): bool,
                vol.Required(
                    CONF_PHONE_HOST,
                    default=current.get(CONF_PHONE_HOST) or DEFAULT_PHONE_HOST,
                ): str,
                # Empty keeps the stored secret
                vol.Optional(CONF_PHONE_SECRET): _PASSWORD_SELECTOR,
                vol.Required(
                    CONF_PHONE_AMI_PORT,
                    default=int(
                        current.get(CONF_PHONE_AMI_PORT) or DEFAULT_PHONE_AMI_PORT
                    ),
                ): vol.All(vol.Coerce(int), vol.Range(min=1, max=65535)),
                vol.Required(
                    CONF_PHONE_WS_PORT,
                    default=int(
                        current.get(CONF_PHONE_WS_PORT) or DEFAULT_PHONE_WS_PORT
                    ),
                ): vol.All(vol.Coerce(int), vol.Range(min=1, max=65535)),
                # Phone book (v2.33.0): a FRITZ!Box Tools entry or an own login
                vol.Required(
                    CONF_PHONEBOOK_ENTRY,
                    default=str(current.get(CONF_PHONEBOOK_ENTRY) or "")
                    or (
                        PHONEBOOK_MANUAL
                        if current.get(CONF_PHONEBOOK_HOST)
                        else PHONEBOOK_OFF
                    ),
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=[
                            SelectOptionDict(value=PHONEBOOK_OFF, label="—"),
                            *(
                                SelectOptionDict(
                                    value=e.entry_id,
                                    label=f"{e.title} ({e.data.get('host', '')})",
                                )
                                for e in self.hass.config_entries.async_entries("fritz")
                                if e.data.get("password")
                            ),
                            SelectOptionDict(value=PHONEBOOK_MANUAL, label="✏️ …"),
                        ],
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Optional(
                    CONF_PHONEBOOK_HOST,
                    description={
                        "suggested_value": current.get(CONF_PHONEBOOK_HOST) or ""
                    },
                ): str,
                vol.Optional(
                    CONF_PHONEBOOK_USER,
                    description={
                        "suggested_value": current.get(CONF_PHONEBOOK_USER) or ""
                    },
                ): str,
                vol.Optional(CONF_PHONEBOOK_PASSWORD): _PASSWORD_SELECTOR,
                vol.Optional(
                    CONF_CARDDAV_URL,
                    description={
                        "suggested_value": current.get(CONF_CARDDAV_URL) or ""
                    },
                ): str,
                vol.Optional(
                    CONF_CARDDAV_USER,
                    description={
                        "suggested_value": current.get(CONF_CARDDAV_USER) or ""
                    },
                ): str,
                vol.Optional(CONF_CARDDAV_PASSWORD): _PASSWORD_SELECTOR,
            }
        )
        return self.async_show_form(
            step_id="phone",
            data_schema=schema,
            errors=errors,
            description_placeholders={
                "secret_set": "✅" if current.get(CONF_PHONE_SECRET) else "—",
                "phonebook": self._phonebook_status(),
            },
        )

    async def async_step_phone_guard(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Phone doorman: only after its notes were confirmed."""
        current = {**self.config_entry.data, **self.config_entry.options}
        settings: dict[str, Any] = dict(current.get(CONF_PHONE_GUARD) or {})
        errors: dict[str, str] = {}
        if user_input is not None:
            self._read_form(user_input)
            chosen = {
                "enabled": user_input["enabled"],
                "pipeline": user_input.get("pipeline", ""),
                "delay": int(user_input["delay"]),
            }
            if chosen["enabled"]:
                if not (user_input["confirmed"] or settings.get("enabled")):
                    errors["confirmed"] = "phone_guard_confirm"
                elif (
                    not current.get(CONF_PHONE_ENABLED)
                    or current.get(CONF_PHONE_HOST, DEFAULT_PHONE_HOST) != LOOPBACK
                ):
                    errors["base"] = "phone_guard_host"
                elif get_pipeline(self.hass, chosen["pipeline"]) is None:
                    errors["pipeline"] = "phone_guard_pipeline"
            if not errors:
                return self._save({CONF_PHONE_GUARD: chosen})
            settings = chosen | {"enabled": settings.get("enabled", False)}
        pipelines: list[SelectOptionDict] = []
        if "assist_pipeline" in self.hass.config.components:
            from homeassistant.components import assist_pipeline

            pipelines = [
                {"value": p.id, "label": p.name}
                for p in assist_pipeline.async_get_pipelines(self.hass)
            ]
        enabled = bool(settings.get("enabled"))
        return self.async_show_form(
            step_id="phone_guard",
            data_schema=vol.Schema(
                {
                    vol.Required("enabled", default=enabled): bool,
                    vol.Optional(
                        "pipeline",
                        description={"suggested_value": settings.get("pipeline")},
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=pipelines, mode=SelectSelectorMode.DROPDOWN
                        )
                    ),
                    vol.Required(
                        "delay",
                        default=settings.get("delay", DEFAULT_PHONE_GUARD_DELAY),
                    ): vol.All(vol.Coerce(int), vol.Range(min=10, max=60)),
                    vol.Required("confirmed", default=enabled): bool,
                }
            ),
            errors=errors,
        )

    async def async_step_xplora_access(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose the Xplora conversation to share."""
        entries = _cf.async_xplora_message_entries(self.hass)
        if not entries:
            return self.async_abort(reason="xplora_no_watches")
        if user_input is not None:
            self._read_form(user_input)
            if self._back:
                return self._menu("messengers")
            self._xplora_entry_id = user_input["watch"]
            return await self.async_step_xplora_users()
        choices: list[SelectOptionDict] = [
            {"value": entry.id, "label": _cf.async_xplora_thread_name(self.hass, entry)}
            for entry in entries
        ]
        return self.async_show_form(
            step_id="xplora_access",
            data_schema=vol.Schema(
                {
                    vol.Required("watch"): SelectSelector(
                        SelectSelectorConfig(options=choices)
                    )
                }
            ),
        )

    async def async_step_xplora_users(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Set the permitted Home Assistant users for the selected watch."""
        entry = next(
            (
                entry
                for entry in _cf.async_xplora_message_entries(self.hass)
                if entry.id == self._xplora_entry_id
            ),
            None,
        )
        if entry is None:
            return self.async_abort(reason="xplora_no_watches")

        users = {
            user.id: user.name or user.id
            for user in await self.hass.auth.async_get_users()
            if user.is_active and not user.system_generated and not user.is_admin
        }
        grants = dict(self.config_entry.options.get(CONF_XPLORA_ACCESS) or {})
        phones = dict(self.config_entry.options.get(CONF_XPLORA_PHONES) or {})
        errors: dict[str, str] = {}
        phone = phones.get(entry.id, "")
        if user_input is not None:
            self._read_form(user_input)
            permitted = [user_id for user_id in user_input["users"] if user_id in users]
            if permitted:
                grants[entry.id] = permitted
            else:
                grants.pop(entry.id, None)
            phone = str(user_input.get("phone") or "").strip()
            number = _cf.clean_watch_number(phone)
            if number or not phone:
                phones.pop(entry.id, None)
                if number:
                    phones[entry.id] = number
                return self._save(
                    {CONF_XPLORA_ACCESS: grants, CONF_XPLORA_PHONES: phones}
                )
            errors["phone"] = "xplora_phone_invalid"

        selected = [user_id for user_id in grants.get(entry.id, []) if user_id in users]
        choices: list[SelectOptionDict] = [
            {"value": user_id, "label": name}
            for user_id, name in sorted(
                users.items(), key=lambda item: item[1].casefold()
            )
        ]
        return self.async_show_form(
            step_id="xplora_users",
            data_schema=vol.Schema(
                {
                    vol.Required("users", default=selected): SelectSelector(
                        SelectSelectorConfig(options=choices, multiple=True)
                    ),
                    vol.Optional(
                        "phone", description={"suggested_value": phone}
                    ): TextSelector(TextSelectorConfig(type=TextSelectorType.TEL)),
                }
            ),
            errors=errors,
            description_placeholders={
                "watch": _cf.async_xplora_thread_name(self.hass, entry)
            },
        )

