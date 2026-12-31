"""Options flow steps for messenger accounts."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

import aiohttp

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.config_entries import ConfigFlowResult
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from ..app_address import APP_SIGNAL, APP_WAHA, async_app_url
from ..const import (
    CONF_MATRIX_HOMESERVER,
    CONF_MATRIX_USER,
    CONF_MSG_DISCORD_ENABLED,
    CONF_MSG_FACEBOOK_ENABLED,
    CONF_MSG_MATRIX_ENABLED,
    CONF_MSG_PLAYSTATION_ENABLED,
    CONF_MSG_SIGNAL_ENABLED,
    CONF_MSG_TELEGRAM_ENABLED,
    CONF_MSG_WHATSAPP_ENABLED,
    CONF_SIGNAL_LINK_KNOWN,
    CONF_SIGNAL_NUMBER,
    CONF_SIGNAL_URL,
    CONF_TG_API_HASH,
    CONF_TG_API_ID,
    CONF_TG_PHONE,
    CONF_WAHA_API_KEY,
    CONF_WAHA_SUBSCRIBE_PRESENCE,
    CONF_WAHA_URL,
    DEFAULT_WAHA_SESSION,
)
from ..messenger import facebook, playstation
from ..messenger.base import MessengerError
from ..messenger.discord import DiscordApiError
from ..messenger.matrix import MatrixApiError, MatrixDiscoveryError
from ..messenger.signal_cli import valid_account, valid_phone
from ..messenger.telegram_user import (
    TelegramUserModule,
    async_load_session,
    async_revoke_session,
)
from .common import SIGNAL_ACTIONS, _signal_error, _telegram_error, signal_number_field

_LOGGER = logging.getLogger(__name__)

_PASSWORD_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
PHONEBOOK_OFF = "off"
PHONEBOOK_MANUAL = "manual"



from .. import config_flow as _cf
from .common import _OptionsBase


class MessengerOptionsMixin(_OptionsBase):
    """Options flow steps for messenger accounts."""

    async def async_step_telegram(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Telegram module: switch on/off and log in with the user's account."""
        errors: dict[str, str] = {}
        current = {**self.config_entry.data, **self.config_entry.options}

        if user_input is not None:
            self._read_form(user_input)
            if user_input.get("tg_logout"):
                runtime = self._runtime_data()
                module = (
                    runtime.messenger_hub.modules.get("telegram") if runtime else None
                )
                try:
                    if isinstance(module, TelegramUserModule):
                        await module.async_logout()
                    elif session := await async_load_session(self.hass):
                        await async_revoke_session(
                            self.hass,
                            session,
                            int(current[CONF_TG_API_ID]),
                            current[CONF_TG_API_HASH],
                        )
                except Exception as err:  # noqa: BLE001 - Telethon RPC errors vary
                    _LOGGER.debug("Telegram logout failed (%s)", type(err).__name__)
                    errors["base"] = "telegram_logout_failed"
                else:
                    await _cf.async_remove_session(self.hass)
                    return self._save({CONF_MSG_TELEGRAM_ENABLED: False})

        if user_input is not None and not errors:
            enabled = user_input[CONF_MSG_TELEGRAM_ENABLED]
            changes = {
                CONF_MSG_TELEGRAM_ENABLED: enabled,
                CONF_TG_API_ID: str(user_input.get(CONF_TG_API_ID, "")).strip(),
                CONF_TG_API_HASH: str(user_input.get(CONF_TG_API_HASH, "")).strip(),
                CONF_TG_PHONE: str(user_input.get(CONF_TG_PHONE, "")).replace(" ", ""),
            }
            if not enabled:
                return self._save(changes)
            if not changes[CONF_TG_API_ID].isdigit() or not changes[CONF_TG_API_HASH]:
                errors["base"] = "telegram_invalid_api"
            elif not changes[CONF_TG_PHONE].startswith("+"):
                errors[CONF_TG_PHONE] = "telegram_invalid_phone"
            else:
                same_account = all(
                    current.get(k) == changes[k]
                    for k in (CONF_TG_API_ID, CONF_TG_API_HASH, CONF_TG_PHONE)
                )
                if same_account and await async_load_session(self.hass):
                    return self._save(changes)
                self._tg_input = changes
                await self._async_close_login()
                self._tg_login = _cf.TelegramLogin(
                    self.hass, int(changes[CONF_TG_API_ID]), changes[CONF_TG_API_HASH]
                )
                try:
                    await self._tg_login.async_send_code(changes[CONF_TG_PHONE])
                except Exception as err:  # noqa: BLE001 - mapped to a form error
                    errors["base"] = _telegram_error(err)
                    await self._async_close_login()
                else:
                    return await self.async_step_telegram_code()

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_MSG_TELEGRAM_ENABLED,
                    default=current.get(CONF_MSG_TELEGRAM_ENABLED, False),
                ): bool,
                vol.Optional(
                    CONF_TG_API_ID, default=current.get(CONF_TG_API_ID, "")
                ): str,
                vol.Optional(
                    CONF_TG_API_HASH, default=current.get(CONF_TG_API_HASH, "")
                ): _PASSWORD_SELECTOR,
                vol.Optional(
                    CONF_TG_PHONE, default=current.get(CONF_TG_PHONE, "")
                ): str,
                vol.Optional("tg_logout", default=False): bool,
            }
        )
        return self.async_show_form(
            step_id="telegram",
            data_schema=schema,
            errors=errors,
            description_placeholders={"telegram_portal": "https://my.telegram.org"},
        )

    async def async_step_whatsapp(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """WhatsApp module: linked device through the local WAHA gateway."""
        errors: dict[str, str] = {}
        current = {**self.config_entry.data, **self.config_entry.options}
        app_url = await async_app_url(self.hass, APP_WAHA, current.get(CONF_WAHA_URL))
        shown_url = app_url

        if user_input is not None:
            self._read_form(user_input)
            url = (
                str(user_input.get(CONF_WAHA_URL) or app_url)
                .strip()
                .rstrip("/")
            )
            key = str(user_input.get(CONF_WAHA_API_KEY) or "").strip()
            changes = {
                CONF_MSG_WHATSAPP_ENABLED: user_input[CONF_MSG_WHATSAPP_ENABLED],
                CONF_WAHA_URL: url,
                CONF_WAHA_API_KEY: key,
                CONF_WAHA_SUBSCRIBE_PRESENCE: user_input.get(
                    CONF_WAHA_SUBSCRIBE_PRESENCE, False
                ),
            }
            current.update(changes)
            shown_url = url
            if user_input.get("wa_logout"):
                try:
                    await _cf.WahaClient(self.hass, url, key).request(
                        "POST", f"/api/sessions/{DEFAULT_WAHA_SESSION}/logout"
                    )
                except (MessengerError, TimeoutError):
                    errors["base"] = "waha_cannot_connect"
                else:
                    return self._save({**changes, CONF_MSG_WHATSAPP_ENABLED: False})
            elif not changes[CONF_MSG_WHATSAPP_ENABLED]:
                return self._save(changes)
            elif not url.startswith(("http://", "https://")):
                errors[CONF_WAHA_URL] = "waha_invalid_url"
            else:
                try:
                    await _cf.async_test_connection(self.hass, url, key)
                except MessengerError as err:
                    errors["base"] = (
                        "waha_invalid_key"
                        if "API key" in str(err)
                        else "waha_cannot_connect"
                    )
                else:
                    return self._save(changes)

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_MSG_WHATSAPP_ENABLED,
                    default=current.get(CONF_MSG_WHATSAPP_ENABLED, False),
                ): bool,
                vol.Optional(CONF_WAHA_URL, default=shown_url): str,
                vol.Optional(
                    CONF_WAHA_API_KEY, default=current.get(CONF_WAHA_API_KEY, "")
                ): _PASSWORD_SELECTOR,
                vol.Optional(
                    CONF_WAHA_SUBSCRIBE_PRESENCE,
                    default=current.get(CONF_WAHA_SUBSCRIBE_PRESENCE, False),
                ): bool,
                vol.Optional("wa_logout", default=False): bool,
            }
        )
        return self.async_show_form(
            step_id="whatsapp",
            data_schema=schema,
            errors=errors,
            description_placeholders={"app_url": app_url},
        )

    def _save_login(self, changes: dict[str, Any]) -> ConfigFlowResult:
        """A private session write alone does not trigger the update listener."""
        entry = self.config_entry
        options = {**_cf._flat_options(entry.options), **changes}
        if options == entry.options or not entry.update_listeners:
            self.hass.config_entries.async_schedule_reload(entry.entry_id)
        return self._save(changes)

    async def async_step_matrix(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Matrix module: log in with password or access token."""
        errors: dict[str, str] = {}
        current = {**self.config_entry.data, **self.config_entry.options}

        if user_input is not None:
            self._read_form(user_input)
            homeserver = str(user_input.get(CONF_MATRIX_HOMESERVER) or "").strip()
            user = str(user_input.get(CONF_MATRIX_USER) or "").strip()
            password = str(user_input.get("matrix_password") or "")
            token = str(user_input.get("matrix_token") or "").strip()
            changes = {
                CONF_MSG_MATRIX_ENABLED: user_input[CONF_MSG_MATRIX_ENABLED],
                CONF_MATRIX_HOMESERVER: homeserver,
                CONF_MATRIX_USER: user,
            }
            if user_input.get("mx_logout"):
                await _cf.async_remove_matrix_session(self.hass)
                return self._save({**changes, CONF_MSG_MATRIX_ENABLED: False})
            session = await _cf.async_load_matrix_session(self.hass)
            changed = any(
                changes[key] != current.get(key, "")
                for key in (CONF_MATRIX_HOMESERVER, CONF_MATRIX_USER)
            )
            if session and changed and not (password or token):
                errors["base"] = "matrix_identity_changed"
            elif not changes[CONF_MSG_MATRIX_ENABLED]:
                if session:
                    return self._save({CONF_MSG_MATRIX_ENABLED: False})
                return self._save(changes)
            elif session and not password and not token:
                return self._save(changes)
            elif not (homeserver or user.startswith("@")):
                errors[CONF_MATRIX_HOMESERVER] = "matrix_no_server"
            elif not token and not (user and password):
                errors["base"] = "matrix_missing_login"
            else:
                try:
                    new_session = await _cf.async_matrix_login(
                        self.hass, homeserver, user, password, token
                    )
                except MatrixDiscoveryError:
                    errors["base"] = "matrix_discovery_failed"
                except MatrixApiError as err:
                    errors["base"] = (
                        "matrix_invalid_login"
                        if err.status in (401, 403)
                        else "matrix_cannot_connect"
                    )
                except MessengerError:
                    errors["base"] = "matrix_cannot_connect"
                else:
                    if (
                        session
                        and session.get("access_token") != new_session["access_token"]
                    ):
                        await _cf.async_remove_matrix_session(self.hass)
                    await _cf.async_save_matrix_session(self.hass, new_session)
                    changes[CONF_MATRIX_USER] = new_session["user_id"] or user
                    return self._save_login(changes)

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_MSG_MATRIX_ENABLED,
                    default=current.get(CONF_MSG_MATRIX_ENABLED, False),
                ): bool,
                vol.Optional(
                    CONF_MATRIX_HOMESERVER,
                    default=current.get(CONF_MATRIX_HOMESERVER, ""),
                ): str,
                vol.Optional(
                    CONF_MATRIX_USER, default=current.get(CONF_MATRIX_USER, "")
                ): str,
                vol.Optional("matrix_password", default=""): _PASSWORD_SELECTOR,
                vol.Optional("matrix_token", default=""): _PASSWORD_SELECTOR,
                vol.Optional("mx_logout", default=False): bool,
            }
        )
        return self.async_show_form(step_id="matrix", data_schema=schema, errors=errors)

    async def async_step_facebook(
        self, user_input: dict[str, object] | None = None
    ) -> ConfigFlowResult:
        """Keep all cookie fields out of options, including failed attempts."""
        flag = CONF_MSG_FACEBOOK_ENABLED
        errors: dict[str, str] = {}
        if user_input is not None:
            self._read_form(user_input)
            forget = bool(user_input.get("facebook_forget"))
            if not forget and not user_input[flag]:
                return self._save({flag: False})
            if error := await facebook.async_configure(self.hass, user_input):
                errors["base"] = error
            else:
                return self._save_login({flag: not forget})
        schema = vol.Schema(
            {
                vol.Required(flag, default=self.config_entry.options.get(flag, False)): bool,
                **{vol.Optional(key): _PASSWORD_SELECTOR for key in facebook.FIELDS},
                vol.Optional("facebook_forget", default=False): bool,
            }
        )
        return self.async_show_form(step_id="facebook", data_schema=schema, errors=errors)

    async def async_step_playstation(
        self, user_input: dict[str, object] | None = None
    ) -> ConfigFlowResult:
        """Only enable PSN after explicit opt-in and a successful login."""
        errors: dict[str, str] = {}
        flag = CONF_MSG_PLAYSTATION_ENABLED
        if user_input is not None:
            self._read_form(user_input)
            if user_input.get("playstation_forget"):
                await playstation.async_remove_session(self.hass)
                return self._save({flag: False})
            if not user_input[flag]:
                return self._save({flag: False})
            token = str(user_input.pop("playstation_npsso", "")).strip()
            if not token and await playstation.async_load_session(self.hass):
                return self._save({flag: True})
            if error := await playstation.async_login(self.hass, token):
                errors["base"] = error
            else:
                return self._save_login({flag: True})
        enabled = self.config_entry.options.get(flag, False)
        schema = vol.Schema(
            {
                vol.Required(flag, default=enabled): bool,
                vol.Optional("playstation_npsso", default=""): _PASSWORD_SELECTOR,
                vol.Optional("playstation_forget", default=False): bool,
            }
        )
        return self.async_show_form(
            step_id="playstation", data_schema=schema, errors=errors
        )

    async def async_step_discord(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Discord module: a bot of your own (v2.19.0)."""
        errors: dict[str, str] = {}
        current = {**self.config_entry.data, **self.config_entry.options}
        session = await _cf.async_load_discord_session(self.hass)

        if user_input is not None:
            self._read_form(user_input)
            enabled = bool(user_input[CONF_MSG_DISCORD_ENABLED])
            token = str(user_input.get("discord_token") or "").strip()
            if user_input.get("discord_forget"):
                await _cf.async_remove_discord_session(self.hass)
                return self._save({CONF_MSG_DISCORD_ENABLED: False})
            if not enabled:
                return self._save({CONF_MSG_DISCORD_ENABLED: False})
            if session and not token:
                return self._save({CONF_MSG_DISCORD_ENABLED: True})
            if not token:
                errors["base"] = "discord_missing_token"
            else:
                try:
                    new_session = await _cf.async_discord_check(self.hass, token)
                except DiscordApiError as err:
                    errors["base"] = (
                        "discord_invalid_token"
                        if err.status in (401, 403)
                        else "discord_cannot_connect"
                    )
                except MessengerError:
                    errors["base"] = "discord_cannot_connect"
                else:
                    await _cf.async_save_discord_session(self.hass, new_session)
                    return self._save_login({CONF_MSG_DISCORD_ENABLED: True})

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_MSG_DISCORD_ENABLED,
                    default=current.get(CONF_MSG_DISCORD_ENABLED, False),
                ): bool,
                vol.Optional("discord_token", default=""): _PASSWORD_SELECTOR,
                vol.Optional("discord_forget", default=False): bool,
            }
        )
        return self.async_show_form(
            step_id="discord",
            data_schema=schema,
            errors=errors,
            description_placeholders={
                "bot": (session or {}).get("bot_name") or "–",
            },
        )

    async def async_step_signal(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Signal module: register a new number or link to a phone."""
        errors: dict[str, str] = {}
        current = {**self.config_entry.data, **self.config_entry.options}
        accounts: list[str] = []
        app_url = await async_app_url(
            self.hass, APP_SIGNAL, current.get(CONF_SIGNAL_URL)
        )
        shown_url = app_url

        if user_input is not None:
            self._read_form(user_input)
            url = (
                str(user_input.get(CONF_SIGNAL_URL) or app_url)
                .strip()
                .rstrip("/")
            )
            number = str(user_input.get(CONF_SIGNAL_NUMBER) or "").replace(" ", "")
            action = user_input.get("signal_action", "keep")
            changes = {
                CONF_MSG_SIGNAL_ENABLED: user_input[CONF_MSG_SIGNAL_ENABLED],
                CONF_SIGNAL_URL: url,
                CONF_SIGNAL_NUMBER: number,
            }
            current.update(changes)
            shown_url = url
            # Accounts of another app are not new because of an old link:
            # a changed address ends it, also when Signal is turned off
            moved = url != str(
                self.config_entry.options.get(CONF_SIGNAL_URL) or ""
            ).rstrip("/")
            if not changes[CONF_MSG_SIGNAL_ENABLED]:
                if moved:
                    changes[CONF_SIGNAL_LINK_KNOWN] = None
                return self._save(changes)
            if not url.startswith(("http://", "https://")):
                errors[CONF_SIGNAL_URL] = "waha_invalid_url"
            elif number and not valid_account(number):
                errors[CONF_SIGNAL_NUMBER] = "telegram_invalid_phone"
            elif action in ("register", "register_voice") and not number:
                errors[CONF_SIGNAL_NUMBER] = "signal_number_required"
            elif action in ("register", "register_voice") and not valid_phone(number):
                # An account without a phone number cannot be registered again
                errors[CONF_SIGNAL_NUMBER] = "telegram_invalid_phone"
            else:
                try:
                    accounts = await _cf.async_test_signal(self.hass, url)
                except MessengerError as err:
                    errors["base"] = (
                        "signal_wrong_mode"
                        if str(err) == "wrong_mode"
                        else "signal_cannot_connect"
                    )
                else:
                    if action == "link":
                        # The module shows the QR code in the Chats tab and
                        # waits for an account that is not there yet
                        return self._save(
                            {
                                **changes,
                                CONF_SIGNAL_NUMBER: "",
                                CONF_SIGNAL_LINK_KNOWN: sorted(accounts),
                            }
                        )
                    if action in ("register", "register_voice"):
                        self._signal_input = {
                            **changes,
                            CONF_SIGNAL_LINK_KNOWN: None,
                            "use_voice": action == "register_voice",
                        }
                        return await self.async_step_signal_captcha()
                    if number and number not in accounts:
                        errors[CONF_SIGNAL_NUMBER] = "signal_not_registered"
                    elif number:
                        # A chosen account ends a link that was not finished
                        return self._save({**changes, CONF_SIGNAL_LINK_KNOWN: None})
                    elif isinstance(
                        current.get(CONF_SIGNAL_LINK_KNOWN), list
                    ) and url == str(
                        self.config_entry.options.get(CONF_SIGNAL_URL) or ""
                    ).rstrip("/"):
                        # Still waiting for the phone at the same app
                        return self._save(changes)
                    elif len(accounts) > 1 or not all(map(valid_phone, accounts)):
                        errors[CONF_SIGNAL_NUMBER] = "signal_choose_account"
                    else:
                        return self._save(
                            {
                                **changes,
                                CONF_SIGNAL_NUMBER: "".join(accounts),
                                CONF_SIGNAL_LINK_KNOWN: None,
                            }
                        )

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_MSG_SIGNAL_ENABLED,
                    default=current.get(CONF_MSG_SIGNAL_ENABLED, False),
                ): bool,
                vol.Optional(CONF_SIGNAL_URL, default=shown_url): str,
                vol.Optional(
                    CONF_SIGNAL_NUMBER, default=current.get(CONF_SIGNAL_NUMBER, "")
                ): signal_number_field(accounts),
                vol.Required("signal_action", default="keep"): SelectSelector(
                    SelectSelectorConfig(
                        options=SIGNAL_ACTIONS,
                        mode=SelectSelectorMode.LIST,
                        translation_key="signal_action",
                    )
                ),
            }
        )
        return self.async_show_form(
            step_id="signal",
            data_schema=schema,
            errors=errors,
            description_placeholders={"app_url": app_url},
        )

    async def async_step_signal_captcha(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Paste the captcha link and request the verification code."""
        errors: dict[str, str] = {}
        if user_input is not None:
            self._read_form(user_input)
            captcha = str(user_input.get("captcha") or "").strip()
            if not captcha.startswith("signalcaptcha://"):
                errors["captcha"] = "signal_captcha"
            else:
                client = _cf.SignalClient(self.hass, self._signal_input[CONF_SIGNAL_URL])
                try:
                    await client.register(
                        self._signal_input[CONF_SIGNAL_NUMBER],
                        captcha,
                        bool(self._signal_input.get("use_voice")),
                    )
                except MessengerError as err:
                    errors["base"] = _signal_error(err)
                else:
                    return await self.async_step_signal_verify()
        return self.async_show_form(
            step_id="signal_captcha",
            data_schema=vol.Schema({vol.Required("captcha"): str}),
            errors=errors,
            description_placeholders={
                "number": self._signal_input.get(CONF_SIGNAL_NUMBER, ""),
                "captcha_url": "https://signalcaptchas.org/registration/generate.html",
            },
        )

    async def async_step_signal_verify(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Enter the code from the SMS or call and set name and PIN."""
        errors: dict[str, str] = {}
        if user_input is not None:
            self._read_form(user_input)
            number = self._signal_input[CONF_SIGNAL_NUMBER]
            code = str(user_input.get("code") or "").replace("-", "").replace(" ", "")
            pin = str(user_input.get("pin") or "").strip()
            client = _cf.SignalClient(self.hass, self._signal_input[CONF_SIGNAL_URL])
            if not code.isdigit():
                errors["code"] = "signal_invalid_code"
            elif pin and (len(pin) < 4 or len(pin) > 20):
                errors["pin"] = "signal_pin_length"
            else:
                try:
                    await client.verify(number, code, pin or None)
                except MessengerError as err:
                    errors["base"] = _signal_error(err)
                else:
                    # Registered: name and PIN are set on their own from here on
                    return await self.async_step_signal_finish(
                        {
                            "profile_name": user_input.get("profile_name")
                            or "Home Assistant",
                            "pin": pin,
                        }
                    )
        return self.async_show_form(
            step_id="signal_verify",
            data_schema=vol.Schema(
                {
                    vol.Required("code"): str,
                    vol.Required("profile_name", default="Home Assistant"): str,
                    vol.Optional("pin", default=""): _PASSWORD_SELECTOR,
                }
            ),
            errors=errors,
            description_placeholders={
                "number": self._signal_input.get(CONF_SIGNAL_NUMBER, "")
            },
        )

    async def async_step_signal_finish(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Set profile name and PIN of a registered number; retry what failed."""
        errors: dict[str, str] = {}
        name = ""
        if user_input is not None:
            self._read_form(user_input)
            number = self._signal_input[CONF_SIGNAL_NUMBER]
            name = str(user_input.get("profile_name") or "").strip()
            pin = str(user_input.get("pin") or "").strip()
            client = _cf.SignalClient(self.hass, self._signal_input[CONF_SIGNAL_URL])
            if pin and (len(pin) < 4 or len(pin) > 20):
                errors["pin"] = "signal_pin_length"
            else:
                if name:
                    try:
                        await client.set_profile_name(number, name)
                    except MessengerError:
                        # Never log the gateway text: it may repeat the input
                        _LOGGER.warning("Signal profile name not set")
                        errors["profile_name"] = "signal_profile_failed"
                    else:
                        name = ""
                if pin:
                    try:
                        await client.set_pin(number, pin)
                    except MessengerError as err:
                        # Without an answer the PIN may be set already
                        unclear = err.__cause__ is not None and not isinstance(
                            err.__cause__, aiohttp.ClientConnectorError
                        )
                        _LOGGER.warning(
                            "Signal PIN %s",
                            "result unknown" if unclear else "not set",
                        )
                        errors["pin"] = (
                            "signal_pin_unclear" if unclear else "signal_pin_not_set"
                        )
                changes = {
                    k: v for k, v in self._signal_input.items() if k != "use_voice"
                }
                if not errors:
                    return self._save(changes)
                # The number is registered: keep it even if the form is closed
                self.hass.config_entries.async_update_entry(
                    self.config_entry, options={**self.config_entry.options, **changes}
                )
        return self.async_show_form(
            step_id="signal_finish",
            data_schema=vol.Schema(
                {
                    # A suggestion, not a default: an emptied field skips the name
                    vol.Optional(
                        "profile_name", description={"suggested_value": name}
                    ): str,
                    vol.Optional("pin", default=""): _PASSWORD_SELECTOR,
                }
            ),
            errors=errors,
            description_placeholders={
                "number": self._signal_input.get(CONF_SIGNAL_NUMBER, "")
            },
        )

    async def async_step_telegram_code(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Enter the login code Telegram sent to the app."""
        errors: dict[str, str] = {}
        if user_input is not None and self._tg_login is not None:
            self._read_form(user_input)
            try:
                done = await self._tg_login.async_sign_in_code(user_input["code"])
            except Exception as err:  # noqa: BLE001 - mapped to a form error
                errors["base"] = _telegram_error(err)
            else:
                if not done:
                    return await self.async_step_telegram_password()
                return await self._async_finish_telegram()
        return self.async_show_form(
            step_id="telegram_code",
            data_schema=vol.Schema({vol.Required("code"): str}),
            errors=errors,
        )

    async def async_step_telegram_password(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Enter the two-step verification password."""
        errors: dict[str, str] = {}
        if user_input is not None and self._tg_login is not None:
            self._read_form(user_input)
            try:
                await self._tg_login.async_sign_in_password(user_input["password"])
            except Exception as err:  # noqa: BLE001 - mapped to a form error
                errors["base"] = _telegram_error(err)
            else:
                return await self._async_finish_telegram()
        return self.async_show_form(
            step_id="telegram_password",
            data_schema=vol.Schema({vol.Required("password"): _PASSWORD_SELECTOR}),
            errors=errors,
        )

    async def _async_finish_telegram(self) -> ConfigFlowResult:
        assert self._tg_login is not None
        await _cf.async_save_session(self.hass, self._tg_login.session_string())
        await self._async_close_login()
        return self._save(self._tg_input)

    async def _async_close_login(self) -> None:
        if self._tg_login is not None:
            login, self._tg_login = self._tg_login, None
            await login.async_close()

    @callback
    def async_remove(self) -> None:
        """Disconnect a pending login when the dialog is closed."""
        if self._tg_login is not None:
            self.hass.async_create_task(self._async_close_login())

