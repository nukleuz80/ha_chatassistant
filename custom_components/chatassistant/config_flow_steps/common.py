"""Shared helpers, selectors, and card placement mixin for ChatAssistant config flow."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any, cast

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.components import conversation
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from ..messenger.signal_cli import valid_phone
from ..transcripts import get_transcript_agent, transcript_agent_supported

_LOGGER = logging.getLogger(__name__)

_PASSWORD_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
PHONEBOOK_OFF = "off"
PHONEBOOK_MANUAL = "manual"



from .. import config_flow as _cf


def signal_number_field(accounts: list[str]) -> Any:
    """Offer the accounts of the Signal app if one has to be chosen."""
    if len(accounts) < 2 and all(map(valid_phone, accounts)):
        return str
    return SelectSelector(
        SelectSelectorConfig(
            options=accounts, custom_value=True, mode=SelectSelectorMode.DROPDOWN
        )
    )


@callback
def _transcript_agent_choices(hass: HomeAssistant) -> dict[str, str]:
    """List the installed conversation entities eligible for transcript analysis."""
    choices: dict[str, str] = {}
    for entity_id in hass.states.async_entity_ids(conversation.DOMAIN):
        agent = get_transcript_agent(hass, entity_id)
        if transcript_agent_supported(agent):
            choices[entity_id] = cast(str, agent.name or entity_id)
    return choices


def _transcript_agent_field(
    key: str, agent_id: str, choices: dict[str, str]
) -> dict[vol.Optional, SelectSelector]:
    """Build an optional dropdown that omits an obsolete selection."""
    return {
        vol.Optional(
            key,
            description={"suggested_value": agent_id if agent_id in choices else None},
        ): SelectSelector(
            SelectSelectorConfig(
                options=[
                    SelectOptionDict(value=entity_id, label=name)
                    for entity_id, name in choices.items()
                ],
                mode=SelectSelectorMode.DROPDOWN,
                sort=True,
            )
        )
    }


def _telegram_error(err: Exception) -> str:
    """Map Telethon errors to translated form errors."""
    name = type(err).__name__
    if name in ("PhoneCodeInvalidError", "PhoneCodeEmptyError"):
        return "telegram_invalid_code"
    if name == "PhoneCodeExpiredError":
        return "telegram_code_expired"
    if name == "PasswordHashInvalidError":
        return "telegram_wrong_password"
    if name in ("PhoneNumberInvalidError", "PhoneNumberBannedError"):
        return "telegram_invalid_phone"
    if name in ("ApiIdInvalidError", "ApiIdPublishedFloodError"):
        return "telegram_invalid_api"
    if name in ("FloodWaitError", "PhoneNumberFloodError"):
        return "telegram_flood"
    return "telegram_cannot_connect"


SIGNAL_ACTIONS = ["keep", "register", "register_voice", "link"]


def _signal_error(err: Exception) -> str:
    """Map a gateway message to a form error."""
    text = str(err).lower()
    if "captcha" in text:
        return "signal_captcha"
    if "rate" in text or "429" in text or "limit" in text:
        return "signal_rate_limit"
    # signal-cli 0.14 words PIN errors as "Verification failed! ... pin ..."
    # and mentions "PIN_CODE", so the PIN checks come before the code check.
    if "invalid pin" in text:
        return "signal_pin_wrong"
    if "pin data has been deleted" in text:
        return "signal_pin_reset"
    if "pin" in text or "lock" in text:
        return "signal_pin_required"
    # The gateway cannot send an SMS to this number; a call may still work.
    if "couldn't use sms" in text or "could not use sms" in text:
        return "signal_sms_unavailable"
    if "before requesting voice" in text or "invalid verification method" in text:
        return "signal_voice_needs_sms"
    if "verif" in text or "code" in text:
        return "signal_invalid_code"
    return "signal_failed"


class _FormNavigation:
    """Keep navigation state out of option values, including multi-step drafts."""

    _back = False

    def _read_form(self, user_input: dict[str, Any]) -> None:
        """Consume UI-only fields before validation and persistence."""
        self._back |= user_input.pop("back", False)
        user_input.update(user_input.pop("advanced", {}))


if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntryBaseFlow, OptionsFlow

    from ..messenger.telegram_user import TelegramLogin
    from ..runtime_data import ChatAssistantRuntimeData

    class _OptionsBase(_FormNavigation, OptionsFlow):
        """State and hooks supplied by ChatAssistantOptionsFlow."""

        _tg_login: TelegramLogin | None
        _tg_input: dict[str, Any]
        _signal_input: dict[str, Any]
        _doorbell_profile: dict[str, Any] | None
        _doorbell_suggestions: dict[str, dict[str, Any]]
        _camera_id: str | None
        _xplora_entry_id: str | None
        _access_user_id: str | None

        def _runtime_data(self) -> ChatAssistantRuntimeData | None: ...
        def _phonebook_status(self) -> str: ...
        def _menu(self, step_id: str) -> ConfigFlowResult: ...
        def _save(self, changes: dict[str, Any]) -> ConfigFlowResult: ...
else:
    ConfigEntryBaseFlow = object
    _OptionsBase = _FormNavigation


class _CardPlacementMixin(_FormNavigation, ConfigEntryBaseFlow):
    """Steps "card" and "card_view": where the card should appear (v2.54.0)."""

    hass: Any
    _card_dashboard: str | None = None

    def _card_panel_on(self) -> bool:
        return False

    def _card_finish(self, panel: bool | None, added: bool) -> ConfigFlowResult:
        raise NotImplementedError

    async def async_step_card(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Offer an own sidebar page, a dashboard or nothing."""
        if user_input is not None:
            self._read_form(user_input)
            place = user_input["place"]
            if place.startswith("dash:"):
                self._card_dashboard = place.removeprefix("dash:")
                return await self.async_step_card_view()
            panel = {"panel": True, "panel_off": False}.get(place)
            return self._card_finish(panel, False)
        dashboards = await _cf.async_list_dashboards(self.hass)
        panel_on = self._card_panel_on()
        default = "panel_keep" if panel_on else "panel"
        options = [SelectOptionDict(value=default, label=default)]
        options += [
            SelectOptionDict(value=f"dash:{key}", label=f"📋 {title}")
            for key, title in dashboards.items()
        ]
        last = "panel_off" if panel_on else "none"
        options.append(SelectOptionDict(value=last, label=last))
        schema = vol.Schema(
            {
                vol.Required("place", default=default): SelectSelector(
                    SelectSelectorConfig(
                        options=options,
                        mode=SelectSelectorMode.LIST,
                        translation_key="card_place",
                    )
                )
            }
        )
        return self.async_show_form(step_id="card", data_schema=schema)

    async def async_step_card_view(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose the view of the chosen dashboard."""
        errors: dict[str, str] = {}
        key = self._card_dashboard or ""
        if user_input is not None:
            self._read_form(user_input)
            try:
                await _cf.async_add_card(self.hass, key, int(user_input["view"]))
            except HomeAssistantError as err:
                reason = err.translation_key or str(err)
                errors["base"] = (
                    reason
                    if reason in ("card_exists", "panel_full", "view_gone")
                    else "dashboard_gone"
                )
            else:
                return self._card_finish(None, True)
        try:
            views = await _cf.async_list_views(self.hass, key)
        except HomeAssistantError:
            views = {}
        if not views:
            return self.async_abort(reason="dashboard_gone")
        schema = vol.Schema(
            {
                vol.Required("view", default=next(iter(views))): SelectSelector(
                    SelectSelectorConfig(
                        options=[
                            SelectOptionDict(value=index, label=title)
                            for index, title in views.items()
                        ],
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                )
            }
        )
        return self.async_show_form(
            step_id="card_view", data_schema=schema, errors=errors
        )
