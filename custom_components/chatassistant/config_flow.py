"""Config flow for ChatAssistant."""

from __future__ import annotations

import asyncio
from collections import Counter
from collections.abc import Mapping
from ipaddress import ip_address, ip_network
import logging
from typing import TYPE_CHECKING, Any
from urllib.parse import SplitResult, urlsplit

if TYPE_CHECKING:
    import probatio as vol

    from .runtime_data import ChatAssistantRuntimeData
else:
    import voluptuous as vol

from homeassistant import config_entries
from homeassistant.components.frontend.storage import async_user_store
from homeassistant.components.http.const import KEY_HASS_USER
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.core import callback
from homeassistant.data_entry_flow import section
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.http import current_request
from homeassistant.helpers.selector import (
    DateSelector,
    EntitySelector,
    EntitySelectorConfig,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util import dt as dt_util
from homeassistant.util.network import is_host_valid, is_local

from .app_address import APP_WAHA, async_app_url
from .const import (
    CHILD_SEND_LIMITS,
    CONF_AI_SUMMARY_ENABLED,
    CONF_ANNOUNCE_CONFERENCE_TEXT,
    CONF_ANNOUNCE_ECHOS,
    CONF_ASYMMETRIC_REVERSE,
    CONF_CALL_LOG_ENABLED,
    CONF_CAMERAS,
    CONF_CF_CLIENT_ID,
    CONF_CF_CLIENT_SECRET,
    CONF_CHILD_MESSENGER,
    CONF_DOORBELL_CAMERA_ENTITY,
    CONF_GLOBAL_REACHABILITY,
    CONF_MATRIX_HOMESERVER,
    CONF_MATRIX_USER,
    CONF_MSG_DISCORD_ENABLED,
    CONF_MSG_FACEBOOK_ENABLED,
    CONF_MSG_MATRIX_ENABLED,
    CONF_MSG_PLAYSTATION_ENABLED,
    CONF_MSG_SIGNAL_ENABLED,
    CONF_MSG_TELEGRAM_ENABLED,
    CONF_MSG_WHATSAPP_ENABLED,
    CONF_MY_EXTRA_URLS,
    CONF_MY_NABU_URL,
    CONF_NOTIFY_SERVICE,
    CONF_PHONE_AMI_PORT,
    CONF_PHONE_ENABLED,
    CONF_PHONE_GUARD,
    CONF_PHONE_HOST,
    CONF_PHONE_SECRET,
    CONF_PHONE_WS_PORT,
    CONF_PUSH_TARGETS,
    CONF_READ_TARGETS,
    CONF_REMOTE_ENABLED,
    CONF_REMOTE_NAME,
    CONF_REMOTE_PROVIDER,
    CONF_REMOTE_URL,
    CONF_ROOM_ID,
    CONF_ROOM_NAME,
    CONF_SAVE_TRANSCRIPTS,
    CONF_SHARED_SECRET,
    CONF_SIDEBAR_PANEL,
    CONF_SIGNAL_ENABLED,
    CONF_SIGNAL_LINK_KNOWN,
    CONF_SIGNAL_NOTIFY_SERVICE,
    CONF_SIGNAL_NUMBER,
    CONF_SIGNAL_RECIPIENT,
    CONF_SIGNAL_SEND_SNAPSHOT,
    CONF_SIGNAL_URL,
    CONF_TELEGRAM_CHAT_ID,
    CONF_TELEGRAM_ENABLED,
    CONF_TELEGRAM_SEND_SNAPSHOT,
    CONF_TG_API_HASH,
    CONF_TG_API_ID,
    CONF_TG_PHONE,
    CONF_TURN_PASSWORD,
    CONF_TURN_SECRET,
    CONF_TURN_SERVER,
    CONF_TURN_USERNAME,
    CONF_WAHA_API_KEY,
    CONF_WAHA_URL,
    CONF_WHATSAPP_ENABLED,
    CONF_WHATSAPP_NOTIFY_SERVICE,
    CONF_WHATSAPP_RECIPIENT,
    CONF_WHATSAPP_SEND_SNAPSHOT,
    DEFAULT_PHONE_AMI_PORT,
    DEFAULT_PHONE_HOST,
    DEFAULT_PHONE_WS_PORT,
    DOMAIN,
    REMOTE_PROVIDER_CLOUDFLARE,
    REMOTE_PROVIDER_CUSTOM,
    REMOTE_PROVIDER_NABU,
    REMOTE_PROVIDER_TAILSCALE,
)
from .dashboard_setup import async_add_card, async_list_dashboards, async_list_views
from .door_flow import valid_url
from .doorbell import (
    discovery_candidates,
    event_types,
    migrate_legacy_doorbell,
    ring_event_type,
)
from .family_alerts import ALERTS, shared_friend
from .friend_manager import CONF_FRIEND_ORIGINS, friend_origin
from .messenger import facebook
from .messenger.base import MessengerError
from .messenger.discord import (
    DiscordApiError,
    async_check_token as async_discord_check,
    async_load_session as async_load_discord_session,
    async_remove_session as async_remove_discord_session,
    async_save_session as async_save_discord_session,
)
from .messenger.matrix import (
    MatrixApiError,
    MatrixDiscoveryError,
    async_load_session as async_load_matrix_session,
    async_login as async_matrix_login,
    async_remove_session as async_remove_matrix_session,
    async_save_session as async_save_matrix_session,
)
from .messenger.playstation import async_login as async_playstation_login
from .messenger.signal_cli import (
    SignalClient,
    async_test_connection as async_test_signal,
)
from .messenger.telegram_user import (
    TelegramLogin,
    TelegramUserModule,
    async_remove_session,
    async_save_session,
)
from .messenger.whatsapp_waha import WahaClient, async_test_connection
from .phonebook import async_test_carddav, async_test_login
from .push import phone_targets
from .shared_entities import (
    CONTROL_DOMAINS,
    LIMIT,
    SHARING,
    ControlMirror,
    controllable,
    deadline,
    offline_source,
    selectable,
    source_id,
    source_key,
)
from .tablet_wake import browser_mod_loaded
from .telephony import async_test_app
from .translation import normalize_language
from .websocket_xplora import (
    async_xplora_message_entries,
    async_xplora_thread_name,
    clean_watch_number,
)

_LOGGER = logging.getLogger(__name__)

_PASSWORD_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
PHONEBOOK_OFF = "off"
PHONEBOOK_MANUAL = "manual"


from .config_flow_steps import (
    AccessOptionsMixin,
    ActionContactsOptionsMixin,
    AnnounceOptionsMixin,
    CallsOptionsMixin,
    MessengerOptionsMixin,
    PhoneOptionsMixin,
    TranscriptionOptionsMixin,
    _CardPlacementMixin,
    _signal_error,
    _telegram_error,
    _transcript_agent_choices,
    signal_number_field,
)
from .config_flow_steps.calls import _door_choices
from .texts import preset

__all__ = [
    "PHONEBOOK_MANUAL",
    "PHONEBOOK_OFF",
    "ChatAssistantConfigFlow",
    "ChatAssistantOptionsFlow",
    "DiscordApiError",
    "MatrixApiError",
    "MessengerError",
    "SignalClient",
    "TelegramLogin",
    "WahaClient",
    "_signal_error",
    "_telegram_error",
    "_transcript_agent_choices",
    "async_add_card",
    "async_discord_check",
    "async_list_dashboards",
    "async_list_views",
    "async_load_discord_session",
    "async_load_matrix_session",
    "async_matrix_login",
    "async_remove_discord_session",
    "async_remove_matrix_session",
    "async_remove_session",
    "async_save_discord_session",
    "async_save_matrix_session",
    "async_save_session",
    "async_test_app",
    "async_test_carddav",
    "async_test_connection",
    "async_test_login",
    "async_test_signal",
    "async_xplora_message_entries",
    "async_xplora_thread_name",
    "clean_watch_number",
    "discovery_candidates",
]


# Tailscale encrypts the way itself and gives every device such an address
_TAILSCALE_NETWORK = ip_network("100.64.0.0/10")


def _parse_endpoint(value: str) -> SplitResult | None:
    """Check the authority, including ports which urlsplit validates lazily."""
    if any(char.isspace() or ord(char) < 32 for char in value):
        return None
    try:
        parsed = urlsplit(value)
        if (
            parsed.username is not None
            or not parsed.hostname
            or not is_host_valid(parsed.hostname)
            or parsed.netloc.endswith(":")
            or parsed.port == 0
            or parsed.fragment
        ):
            return None
    except ValueError:
        return None
    return parsed


def _remote_url_error(value: str, previous: str) -> str | None:
    """Keep an existing HTTP partner, but require HTTPS outside the LAN."""
    parsed = _parse_endpoint(value)
    if not parsed or parsed.scheme not in ("http", "https") or parsed.query:
        return "remote_invalid_url"
    if parsed.scheme == "http" and value != previous:
        try:
            address = ip_address(parsed.hostname or "")
            if is_local(address) or address in _TAILSCALE_NETWORK:
                return None
        except ValueError:
            # DNS names do not guarantee that the partner stays local.
            pass
        return "remote_https_required"
    return None


def _valid_turn_server(value: str) -> bool:
    """Parse TURN URIs with a host, optional port and optional transport."""
    scheme, sep, server = value.partition(":")
    if not sep or scheme not in ("turn", "turns"):
        return False
    parsed = _parse_endpoint(f"//{server}")
    return (
        parsed is not None
        and not parsed.path
        and parsed.query in ("", "transport=udp", "transport=tcp")
    )


class ChatAssistantConfigFlow(
    _CardPlacementMixin, config_entries.ConfigFlow, domain=DOMAIN
):
    """Handle a config flow for ChatAssistant."""

    _user_data: dict[str, Any] | None = None
    _reauth_module: str = "telegram"
    _tg_login: TelegramLogin | None = None
    _tg_input: dict[str, Any] | None = None

    @callback
    def _reauth_done(
        self,
        entry: config_entries.ConfigEntry,
        options: Mapping[str, Any],
    ) -> ConfigFlowResult:
        """Save and reload once.

        The update listener reloads on changed options. Only without a change,
        or while the entry is not loaded, the flow has to do it.
        """
        changed = dict(entry.options) != dict(options)
        result = self.async_update_and_abort(
            entry, options=options, reason="reauth_successful"
        )
        if not changed or not entry.update_listeners:
            self.hass.config_entries.async_schedule_reload(entry.entry_id)
        return result

    def _card_finish(self, panel: bool | None, added: bool) -> ConfigFlowResult:
        return self.async_create_entry(
            title="ChatAssistant",
            data=self._user_data or {},
            options={CONF_SIDEBAR_PANEL: True} if panel else {},
        )

    VERSION = 1
    # 2: new installs keep data at home by default (D8, v2.61.11)
    MINOR_VERSION = 2

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Get the options flow for this handler."""
        return ChatAssistantOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()

        if user_input is not None:
            self._user_data = user_input
            # Offer the card on a dashboard or an own page (v2.54.0)
            return await self.async_step_card()

        return self.async_show_form(step_id="user")

    async def async_step_import(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle import from YAML configuration."""
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title="ChatAssistant", data={})

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Handle reauthentication when a module session or token expired."""
        self._reauth_module = str(self.context.get("module") or "telegram")
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm and dispatch module-specific reauthentication."""
        if self._reauth_module == "telegram":
            return await self._async_step_reauth_telegram(user_input)
        if self._reauth_module == "matrix":
            return await self.async_step_reauth_matrix(user_input)
        if self._reauth_module == "facebook":
            return await self.async_step_reauth_facebook(user_input)
        if self._reauth_module == "playstation":
            return await self.async_step_reauth_playstation(user_input)
        if self._reauth_module == "discord":
            return await self.async_step_reauth_discord(user_input)
        if self._reauth_module == "whatsapp":
            return await self.async_step_reauth_whatsapp(user_input)
        if self._reauth_module == "signal":
            return await self.async_step_reauth_signal(user_input)
        if self._reauth_module == "phone":
            return await self.async_step_reauth_phone(user_input)
        return self.async_abort(reason="reauth_unsupported")

    async def async_step_reauth_whatsapp(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Reauthenticate WAHA with gateway URL and API key."""
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        current = {**entry.data, **entry.options}
        app_url = await async_app_url(self.hass, APP_WAHA, current.get(CONF_WAHA_URL))
        if user_input is not None:
            url = (
                str(user_input.get(CONF_WAHA_URL) or app_url)
                .strip()
                .rstrip("/")
            )
            key = str(user_input.get(CONF_WAHA_API_KEY) or "").strip()
            if not url.startswith(("http://", "https://")):
                errors[CONF_WAHA_URL] = "waha_invalid_url"
            else:
                try:
                    await async_test_connection(self.hass, url, key)
                except MessengerError as err:
                    errors["base"] = (
                        "waha_invalid_key"
                        if "API key" in str(err)
                        else "waha_cannot_connect"
                    )
                else:
                    return self._reauth_done(
                        entry,
                        {
                            **entry.options,
                            CONF_WAHA_URL: url,
                            CONF_WAHA_API_KEY: key,
                        },
                    )

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_WAHA_URL,
                    default=app_url,
                ): str,
                vol.Optional(
                    CONF_WAHA_API_KEY,
                    default=str(current.get(CONF_WAHA_API_KEY, "")),
                ): _PASSWORD_SELECTOR,
            }
        )
        return self.async_show_form(
            step_id="reauth_whatsapp", data_schema=schema, errors=errors
        )

    async def async_step_reauth_signal(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Reauthenticate Signal by verifying gateway URL and registered number."""
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        current = {**entry.data, **entry.options}
        accounts: list[str] = []
        if user_input is None:
            try:
                accounts = await async_test_signal(
                    self.hass, str(current.get(CONF_SIGNAL_URL, ""))
                )
            except MessengerError:
                _LOGGER.debug("Signal accounts not available for the form")
        else:
            url = str(user_input.get(CONF_SIGNAL_URL) or "").strip().rstrip("/")
            number = str(user_input.get(CONF_SIGNAL_NUMBER) or "").replace(" ", "")
            if not url.startswith(("http://", "https://")):
                errors[CONF_SIGNAL_URL] = "waha_invalid_url"
            else:
                try:
                    accounts = await async_test_signal(self.hass, url)
                except MessengerError as err:
                    errors["base"] = (
                        "signal_wrong_mode"
                        if str(err) == "wrong_mode"
                        else "signal_cannot_connect"
                    )
                else:
                    if user_input.get("signal_relink"):
                        # The card shows a new QR code; the account the phone
                        # links is stored once it appears in the gateway.
                        return self._reauth_done(
                            entry,
                            {
                                **entry.options,
                                CONF_SIGNAL_URL: url,
                                CONF_SIGNAL_NUMBER: "",
                                CONF_SIGNAL_LINK_KNOWN: sorted(accounts),
                            },
                        )
                    if not number and len(accounts) > 1:
                        errors[CONF_SIGNAL_NUMBER] = "signal_choose_account"
                    elif number not in accounts:
                        errors[CONF_SIGNAL_NUMBER] = "signal_not_registered"
                    else:
                        return self._reauth_done(
                            entry,
                            {
                                **entry.options,
                                CONF_SIGNAL_URL: url,
                                CONF_SIGNAL_NUMBER: number,
                                CONF_SIGNAL_LINK_KNOWN: None,
                            },
                        )

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_SIGNAL_URL, default=str(current.get(CONF_SIGNAL_URL, ""))
                ): str,
                vol.Optional(
                    CONF_SIGNAL_NUMBER,
                    default=str(current.get(CONF_SIGNAL_NUMBER, "")),
                ): signal_number_field(accounts),
                vol.Optional("signal_relink", default=False): bool,
            }
        )
        return self.async_show_form(
            step_id="reauth_signal", data_schema=schema, errors=errors
        )

    async def async_step_reauth_phone(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Reauthenticate landline/FRITZ!Box Telefon app credentials."""
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        current = {**entry.data, **entry.options}
        if user_input is not None:
            host = str(user_input.get(CONF_PHONE_HOST) or DEFAULT_PHONE_HOST).strip()
            ami_port = int(
                user_input.get(CONF_PHONE_AMI_PORT, DEFAULT_PHONE_AMI_PORT)
            )
            ws_port = int(user_input.get(CONF_PHONE_WS_PORT, DEFAULT_PHONE_WS_PORT))
            secret = str(user_input.get(CONF_PHONE_SECRET) or "").strip()
            if len(secret) < 16:
                errors[CONF_PHONE_SECRET] = "phone_secret_short"
            elif error := await async_test_app(host, ami_port, secret):
                errors["base"] = f"phone_{error}"
            else:
                return self._reauth_done(
                    entry,
                    {
                        **entry.options,
                        CONF_PHONE_HOST: host,
                        CONF_PHONE_AMI_PORT: ami_port,
                        CONF_PHONE_WS_PORT: ws_port,
                        CONF_PHONE_SECRET: secret,
                    },
                )

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_PHONE_HOST,
                    default=str(current.get(CONF_PHONE_HOST, DEFAULT_PHONE_HOST)),
                ): str,
                vol.Required(
                    CONF_PHONE_AMI_PORT,
                    default=int(current.get(CONF_PHONE_AMI_PORT, DEFAULT_PHONE_AMI_PORT)),
                ): int,
                vol.Required(
                    CONF_PHONE_WS_PORT,
                    default=int(current.get(CONF_PHONE_WS_PORT, DEFAULT_PHONE_WS_PORT)),
                ): int,
                vol.Required(CONF_PHONE_SECRET): _PASSWORD_SELECTOR,
            }
        )
        return self.async_show_form(
            step_id="reauth_phone", data_schema=schema, errors=errors
        )

    async def async_step_reauth_matrix(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Reauthenticate Matrix with password or access token."""
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        current = {**entry.data, **entry.options}
        if user_input is not None:
            homeserver = str(user_input.get(CONF_MATRIX_HOMESERVER) or "").strip()
            user = str(user_input.get(CONF_MATRIX_USER) or "").strip()
            password = str(user_input.get("matrix_password") or "")
            token = str(user_input.get("matrix_token") or "").strip()
            if not (homeserver or user.startswith("@")):
                errors[CONF_MATRIX_HOMESERVER] = "matrix_no_server"
            elif not token and not (user and password):
                errors["base"] = "matrix_missing_login"
            else:
                try:
                    new_session = await async_matrix_login(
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
                    old = await async_load_matrix_session(self.hass)
                    if old and old.get("access_token") != new_session["access_token"]:
                        await async_remove_matrix_session(self.hass)
                    await async_save_matrix_session(self.hass, new_session)
                    return self._reauth_done(
                        entry,
                        {
                            **entry.options,
                            CONF_MATRIX_HOMESERVER: homeserver,
                            CONF_MATRIX_USER: new_session["user_id"] or user,
                        },
                    )

        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_MATRIX_HOMESERVER,
                    default=str(current.get(CONF_MATRIX_HOMESERVER, "")),
                ): str,
                vol.Optional(
                    CONF_MATRIX_USER, default=str(current.get(CONF_MATRIX_USER, ""))
                ): str,
                vol.Optional("matrix_password", default=""): _PASSWORD_SELECTOR,
                vol.Optional("matrix_token", default=""): _PASSWORD_SELECTOR,
            }
        )
        return self.async_show_form(
            step_id="reauth_matrix", data_schema=schema, errors=errors
        )

    async def async_step_reauth_facebook(
        self, user_input: dict[str, object] | None = None
    ) -> ConfigFlowResult:
        """Renew the private bridge session."""
        entry = self._get_reauth_entry()
        if not entry.options.get(CONF_MSG_FACEBOOK_ENABLED):
            return self.async_abort(reason="facebook_disabled")
        errors: dict[str, str] = {}
        if user_input is not None:
            if not all(str(user_input.get(key, "")).strip() for key in facebook.FIELDS):
                errors["base"] = "facebook_fields"
            else:
                error = await facebook.async_configure(
                    self.hass, user_input, reauth=entry
                )
                if error == "facebook_disabled" or not entry.options.get(
                    CONF_MSG_FACEBOOK_ENABLED
                ):
                    return self.async_abort(reason="facebook_disabled")
                if not error:
                    return self._reauth_done(entry, entry.options)
                errors["base"] = error
        return self.async_show_form(
            step_id="reauth_facebook",
            data_schema=vol.Schema(
                {vol.Required(key): _PASSWORD_SELECTOR for key in facebook.FIELDS}
            ),
            errors=errors,
        )

    async def async_step_reauth_playstation(
        self, user_input: dict[str, object] | None = None
    ) -> ConfigFlowResult:
        """Restore the same PlayStation account and reload once."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            token = str(user_input.pop("playstation_npsso", "")).strip()
            if error := await async_playstation_login(self.hass, token, reauth=True):
                errors["base"] = error
            else:
                return self._reauth_done(entry, entry.options)
        schema = vol.Schema({vol.Required("playstation_npsso"): _PASSWORD_SELECTOR})
        return self.async_show_form(
            step_id="reauth_playstation", data_schema=schema, errors=errors
        )

    async def async_step_reauth_discord(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Reauthenticate Discord with a valid bot token."""
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        if user_input is not None:
            token = str(user_input.get("discord_token") or "").strip()
            if not token:
                errors["base"] = "discord_missing_token"
            else:
                try:
                    new_session = await async_discord_check(self.hass, token)
                except DiscordApiError as err:
                    errors["base"] = (
                        "discord_invalid_token"
                        if err.status in (401, 403)
                        else "discord_cannot_connect"
                    )
                except MessengerError:
                    errors["base"] = "discord_cannot_connect"
                else:
                    await async_save_discord_session(self.hass, new_session)
                    return self._reauth_done(entry, entry.options)

        schema = vol.Schema({vol.Required("discord_token"): _PASSWORD_SELECTOR})
        return self.async_show_form(
            step_id="reauth_discord", data_schema=schema, errors=errors
        )

    async def _async_step_reauth_telegram(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        current = {**entry.data, **entry.options}
        if user_input is not None:
            changes = {
                CONF_TG_API_ID: str(user_input.get(CONF_TG_API_ID, "")).strip(),
                CONF_TG_API_HASH: str(user_input.get(CONF_TG_API_HASH, "")).strip(),
                CONF_TG_PHONE: str(user_input.get(CONF_TG_PHONE, "")).replace(" ", ""),
            }
            if not changes[CONF_TG_API_ID].isdigit() or not changes[CONF_TG_API_HASH]:
                errors["base"] = "telegram_invalid_api"
            elif not changes[CONF_TG_PHONE].startswith("+"):
                errors[CONF_TG_PHONE] = "telegram_invalid_phone"
            else:
                self._tg_input = changes
                await self._async_close_tg_login()
                self._tg_login = TelegramLogin(
                    self.hass, int(changes[CONF_TG_API_ID]), changes[CONF_TG_API_HASH]
                )
                try:
                    await self._tg_login.async_send_code(changes[CONF_TG_PHONE])
                except Exception as err:  # noqa: BLE001 - mapped to a form error
                    errors["base"] = _telegram_error(err)
                    await self._async_close_tg_login()
                else:
                    return await self.async_step_reauth_telegram_code()

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_TG_API_ID, default=str(current.get(CONF_TG_API_ID, ""))
                ): str,
                vol.Required(
                    CONF_TG_API_HASH, default=str(current.get(CONF_TG_API_HASH, ""))
                ): _PASSWORD_SELECTOR,
                vol.Required(
                    CONF_TG_PHONE, default=str(current.get(CONF_TG_PHONE, ""))
                ): str,
            }
        )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=schema,
            errors=errors,
            description_placeholders={"module": "Telegram"},
        )

    async def async_step_reauth_telegram_code(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Enter the Telegram login code during reauthentication."""
        errors: dict[str, str] = {}
        if user_input is not None and self._tg_login is not None:
            try:
                done = await self._tg_login.async_sign_in_code(user_input["code"])
            except Exception as err:  # noqa: BLE001 - mapped to a form error
                errors["base"] = _telegram_error(err)
            else:
                if not done:
                    return await self.async_step_reauth_telegram_password()
                return await self._async_finish_reauth_telegram()
        return self.async_show_form(
            step_id="reauth_telegram_code",
            data_schema=vol.Schema({vol.Required("code"): str}),
            errors=errors,
        )

    async def async_step_reauth_telegram_password(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Enter the Telegram 2FA password during reauthentication."""
        errors: dict[str, str] = {}
        if user_input is not None and self._tg_login is not None:
            try:
                await self._tg_login.async_sign_in_password(user_input["password"])
            except Exception as err:  # noqa: BLE001 - mapped to a form error
                errors["base"] = _telegram_error(err)
            else:
                return await self._async_finish_reauth_telegram()
        return self.async_show_form(
            step_id="reauth_telegram_password",
            data_schema=vol.Schema({vol.Required("password"): _PASSWORD_SELECTOR}),
            errors=errors,
        )

    async def _async_finish_reauth_telegram(self) -> ConfigFlowResult:
        assert self._tg_login is not None
        await async_save_session(self.hass, self._tg_login.session_string())
        await self._async_close_tg_login()
        entry = self._get_reauth_entry()
        return self._reauth_done(
            entry,
            {**entry.options, **(self._tg_input or {})},
        )

    async def _async_close_tg_login(self) -> None:
        if self._tg_login is not None:
            login, self._tg_login = self._tg_login, None
            await login.async_close()

    @callback
    def async_remove(self) -> None:
        """Close pending Telegram login client if the reauth dialog is closed."""
        if self._tg_login is not None:
            self.hass.async_create_task(self._async_close_tg_login())


_MENUS = {
    "init": [
        "house",
        "notifications",
        "doors",
        "messengers",
        "phone",
        "phone_guard",
        "remote",
        "intelligence",
        "data_privacy",
        "finish",
    ],
    "house": [
        "card", "reachability", "screen_share", "babyphone", "family_alerts", SHARING,
        "cameras",
    ],
    "notifications": ["push", "announce", "read_aloud"],
    "doors": ["doorbell", "door_dialog", "door_assistant"],
    "messengers": [
        "telegram",
        "whatsapp",
        "signal",
        "matrix",
        "discord",
        "facebook",
        "playstation",
        "child_messenger",
        "xplora_access",
        "action_contacts",
    ],
    "intelligence": ["transcription", "ai", "weekly_review"],
    "data_privacy": ["user_access", "privacy", "statistics"],
}

_ADVANCED_FIELDS = {
    "door_assistant": {"door_keep"},
    "announce": {CONF_ANNOUNCE_CONFERENCE_TEXT},
    "phone": {CONF_PHONE_AMI_PORT, CONF_PHONE_WS_PORT},
    "telegram": {"tg_logout"},
}

# Logout deletes a session and must never be restored as a preference.
_ADVANCED_OPTIONS = set().union(*_ADVANCED_FIELDS.values()) - {"tg_logout"}


def _legacy_advanced(options: Mapping[str, Any]) -> dict[str, Any]:
    """Recover only missing preferences, keeping canonical flat values."""
    nested = options.get("advanced")
    if not isinstance(nested, Mapping):
        return {}
    missing = _ADVANCED_OPTIONS - options.keys()
    return {key: nested[key] for key in missing if key in nested}


def _flat_options(options: Mapping[str, Any]) -> dict[str, Any]:
    """Keep the UI section and one-shot actions out of stored options."""
    flat = {**options, **_legacy_advanced(options)}
    flat.pop("advanced", None)
    flat.pop("tg_logout", None)
    return flat


def _doorbell_form(
    schema: vol.Schema,
    *,
    collapsed: bool,
    show_trigger: bool,
    voices: dict[str, str],
    saved: str,
    none: str,
) -> vol.Schema:
    """Keep the editor's flat field names and values inside a UI-only section."""
    basic = ("trigger_entity", "dialog_mode", "dialog_pipeline", "dialog_targets")
    fields = dict(schema.schema)
    fields.pop("dialog_pipeline", None)
    if len(voices) > 1 or (saved and saved not in voices):
        fields[vol.Optional("dialog_pipeline", default=saved)] = _door_choices(
            {"": none, **voices}, saved
        )
    visible = {}
    advanced = {}
    for key, validator in fields.items():
        name = str(key)
        if name in basic and (name != "trigger_entity" or show_trigger):
            visible[key] = validator
        else:
            advanced[key] = validator

    # First-time setup needs the connection before the optional tuning fields.
    connection = {"dialog_url": 0, "dialog_serial": 1}
    child = vol.Schema(
        dict(sorted(advanced.items(), key=lambda item: connection.get(str(item[0]), 2)))
    )
    # A closed section also needs the editor's suggested image and scripts.
    defaults = child(
        {
            str(key): key.description["suggested_value"]
            for key in advanced
            if key.description and key.description.get("suggested_value")
        }
    )
    ordered = dict(sorted(visible.items(), key=lambda item: basic.index(str(item[0]))))
    ordered[vol.Required("advanced", default=defaults.copy)] = section(
        child, {"collapsed": collapsed}
    )
    return vol.Schema(ordered)


def _with_back(
    step_id: str, schema: vol.Schema, options: Mapping[str, Any]
) -> vol.Schema:
    """Group advanced fields without changing the saved option layout."""
    fields = dict(schema.schema)
    if keys := _ADVANCED_FIELDS.get(step_id):
        legacy = _legacy_advanced(options)
        advanced = {}
        for key in list(fields):
            name = str(key)
            if name not in keys:
                continue
            validator = fields.pop(key)
            if name in legacy:
                key = type(key)(name, default=legacy[name])
            advanced[key] = validator
        child = vol.Schema(advanced)
        # The frontend initializes the whole section from its outer default.
        defaults = child({})
        fields[vol.Required("advanced", default=defaults.copy)] = section(
            child, {"collapsed": True}
        )
    fields[vol.Optional("back", default=False)] = bool
    return vol.Schema(fields)


def is_admin_request() -> bool:
    """Check the requesting user before displaying or changing private grants."""
    request = current_request.get()
    return request is None or bool(
        (user := request.get(KEY_HASS_USER)) and user.is_admin
    )


class ChatAssistantOptionsFlow(
    CallsOptionsMixin,
    AccessOptionsMixin,
    ActionContactsOptionsMixin,
    PhoneOptionsMixin,
    AnnounceOptionsMixin,
    TranscriptionOptionsMixin,
    MessengerOptionsMixin,
    _CardPlacementMixin,
    config_entries.OptionsFlow,
):
    """Handle options for ChatAssistant."""

    def _card_panel_on(self) -> bool:
        return bool(self.config_entry.options.get(CONF_SIDEBAR_PANEL))

    def _card_finish(self, panel: bool | None, added: bool) -> ConfigFlowResult:
        if panel is not None:
            return self._save({CONF_SIDEBAR_PANEL: panel})
        if self._back:
            return self._menu("house")
        return self.async_abort(reason="card_added" if added else "card_unchanged")

    def __init__(self) -> None:
        """Initialize the flow state."""
        self._sharing_friend = ""
        self._share_sources: dict[str, str] = {}
        self._exposure_keys: dict[str, str] = {}
        self._original_grant: Mapping[str, object] = {}
        self._parent = "init"
        self._menu_texts: dict[str, str] = {}
        self._tg_login: TelegramLogin | None = None
        self._tg_input: dict[str, Any] = {}
        self._signal_input: dict[str, Any] = {}
        self._doorbell_profile: dict[str, Any] | None = None
        self._doorbell_suggestions: dict[str, dict[str, Any]] = {}
        self._camera_id: str | None = None
        self._camera_take_initial: bool | None = None
        self._doorbell_take_initial: bool | None = None
        self._doorbell_ring_initial: bool | None = None
        self._xplora_entry_id: str | None = None
        self._access_user_id: str | None = None
        self._child_account: int | None = None
        self._child_contacts: dict[str, str] = {}

    def _runtime_data(self) -> ChatAssistantRuntimeData | None:
        data: ChatAssistantRuntimeData | None = getattr(
            self.config_entry, "runtime_data", None
        )
        return data

    def _phonebook_status(self) -> str:
        """Phone book line for the landline form (v2.33.0)."""
        runtime_data = self._runtime_data()
        manager = (
            runtime_data.session_manager
            if runtime_data is not None
            else self.hass.data.get(DOMAIN, {}).get("session_manager")
        )
        if manager is None or not manager.phone.phonebook.enabled:
            return "—"
        status = manager.phone.phonebook.status()
        if status["error"]:
            return f"⚠️ {status['error']} ({status['count']})"
        return f"✅ {status['count']}"

    def _save(self, changes: dict[str, Any]) -> ConfigFlowResult:
        """Store changed options without dropping the other sections."""
        options = {**_flat_options(self.config_entry.options), **_flat_options(changes)}
        if self._back:
            self.hass.config_entries.async_update_entry(
                self.config_entry, options=options
            )
            return self._menu(self._parent)
        return self.async_create_entry(title="", data=options)

    @callback
    def async_show_form(
        self,
        *,
        step_id: str | None = None,
        data_schema: vol.Schema | None = None,
        **kwargs: Any,
    ) -> ConfigFlowResult:
        """Add navigation only to options, leaving setup and reauth untouched."""
        if kwargs.get("errors"):
            # A corrected submission may choose a different navigation action.
            self._back = False
        if step_id and step_id != "doorbell_edit" and data_schema is not None:
            data_schema = _with_back(step_id, data_schema, self.config_entry.options)
        return super().async_show_form(
            step_id=step_id, data_schema=data_schema, **kwargs
        )

    async def async_step_shared_entities(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose the household before displaying any existing grant."""
        if not is_admin_request():
            return self.async_abort(reason="friend_admin_only")
        runtime = self._runtime_data()
        friends = runtime.session_manager.friends.friends if runtime else {}
        choices = [
            SelectOptionDict(value=f.friend_id, label=f.name)
            for f in friends.values()
            if shared_friend(f)
        ]
        errors: dict[str, str] = {}
        if user_input is not None:
            self._read_form(user_input)
            if self._back:
                return self._menu("house")
            self._sharing_friend = user_input.get("friend", "")
            if shared_friend(friends.get(self._sharing_friend)):
                return await self.async_step_share_selection()
            errors["friend"] = "family_friend_required"
        if not choices:
            return self.async_show_form(
                step_id=SHARING,
                data_schema=vol.Schema({}),
                errors={"base": "share_no_friend"},
            )
        return self.async_show_form(
            step_id=SHARING,
            data_schema=vol.Schema(
                {
                    vol.Optional("friend"): SelectSelector(
                        SelectSelectorConfig(options=choices)
                    )
                }
            ),
            errors=errors,
        )

    async def async_step_share_selection(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Save one grant, or revoke it even if the peer is unreachable."""
        if not is_admin_request():
            return self.async_abort(reason="friend_admin_only")
        runtime = self._runtime_data()
        manager = runtime.session_manager if runtime else None
        fid = self._sharing_friend
        friend = manager.friends.friends.get(fid) if manager else None
        if not manager or not friend or not shared_friend(friend):
            return await self.async_step_shared_entities()
        grants = dict(self.config_entry.options.get(SHARING, {}))
        previous = grants.get(fid, {})
        # A stale form must not undo another administrator's revocation.
        if user_input is not None and previous != self._original_grant:
            return await self.async_step_shared_entities()
        self._original_grant = previous
        sharing = manager.remote.sharing
        retired = sharing.retired.get(fid, []) if sharing else []
        selected = [
            eid
            for source in previous.get("sources", [])
            if source not in retired and (eid := source_id(self.hass, source))
        ]
        day = previous.get("until")
        available = {
            state.entity_id: source_key(self.hass, state.entity_id)
            for state in self.hass.states.async_all(list(CONTROL_DOMAINS))
            if controllable(self.hass, state.entity_id)
        }
        controls = []
        if not day or (deadline(day) or 0) > dt_util.utcnow().timestamp():
            for eid in selected:
                source = source_key(self.hass, eid)
                if source not in previous.get("controls", []):
                    continue
                if eid in available or offline_source(self.hass, eid):
                    available[eid] = source
                    controls.append(eid)
        incoming = {
            key: mirror
            for key, mirror in (sharing.mirrors.get(fid, {}) if sharing else {}).items()
            if isinstance(mirror, ControlMirror)
        }
        expose = [
            key
            for key, mirror in incoming.items()
            if mirror.exposure_key in previous.get("expose", [])
        ]
        errors: dict[str, str] = {}
        if user_input is not None:
            self._read_form(user_input)
            ids = user_input.get("entities", [])
            controls = user_input.get("controls", []) if ids else []
            expose = user_input.get("expose", [])
            day = user_input.get("until") if ids else None
            if len(ids) > LIMIT or len(set(ids)) != len(ids):
                errors["entities"] = "share_limit"
            elif any(
                self._share_sources.get(eid) != source_key(self.hass, eid)
                or (eid not in selected and not selectable(self.hass, eid))
                for eid in ids
            ):
                errors["entities"] = "share_invalid"
            if len(set(controls)) != len(controls) or any(
                eid not in ids
                or eid not in available
                or self._share_sources.get(eid) != available[eid]
                for eid in controls
            ):
                errors["controls"] = "share_control_invalid"
                controls = []
            if any(
                key not in incoming
                or self._exposure_keys.get(key) != incoming[key].exposure_key
                for key in expose
            ):
                errors["expose"] = "share_control_invalid"
                expose = []
            try:
                end = deadline(day)
                if end is not None and end <= dt_util.utcnow().timestamp():
                    errors["until"] = "share_past"
            except (ValueError, OverflowError):
                errors["until"] = "share_past"
            if not errors:
                sources = [self._share_sources[eid] for eid in ids]
                result = None
                # Revoking access never depends on a working network connection.
                if set(sources) - set(previous.get("sources", [])):
                    result = await manager._async_post_remote(
                        friend.url,
                        friend.secret,
                        SHARING,
                        {"probe": True},
                        8,
                        queueable=False,
                        quiet=True,
                    )
                if (
                    manager.friends.friends.get(fid) is not friend
                    or not shared_friend(friend)
                    or self.config_entry.options.get(SHARING, {}) != grants
                ):
                    return await self.async_step_shared_entities()
                if (
                    isinstance(result, dict)
                    and result.get("error") == "unsupported_action"
                ):
                    errors["base"] = "share_update"
                elif isinstance(result, dict) and (
                    result.get("error") == "forbidden"
                    or result.get("status") == "unauthorized"
                ):
                    errors["base"] = "family_friend_required"
                else:
                    if sources or expose:
                        grant: dict[str, object] = {"sources": sources, "until": day}
                        if controls:
                            grant["controls"] = [available[eid] for eid in controls]
                        if expose:
                            grant["expose"] = [
                                self._exposure_keys[key] for key in expose
                            ]
                        if retired and grant == previous:
                            grant["renewed"] = True
                        grants[fid] = grant
                    else:
                        grants.pop(fid, None)
                    if sharing and (grants.get(fid) != previous or retired):
                        sharing.changing_grant(fid)
                    return self._save({SHARING: grants})
            selected = [
                eid
                for eid in ids
                if self._share_sources.get(eid) == source_key(self.hass, eid)
            ]
        self._exposure_keys = {
            key: mirror.exposure_key for key, mirror in incoming.items()
        }
        allowed = [
            state.entity_id
            for state in self.hass.states.async_all(["sensor", "binary_sensor"])
            if selectable(self.hass, state.entity_id)
        ]
        self._share_sources = {
            eid: source_key(self.hass, eid)
            for eid in set(allowed) | set(selected) | available.keys()
        }
        return self.async_show_form(
            step_id="share_selection",
            description_placeholders={"friend": friend.name},
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        "entities", description={"suggested_value": selected}
                    ): EntitySelector(
                        EntitySelectorConfig(
                            domain=["sensor", "binary_sensor", *CONTROL_DOMAINS],
                            multiple=True,
                            include_entities=sorted(self._share_sources),
                        )
                    ),
                    vol.Optional(
                        "controls", description={"suggested_value": controls}
                    ): EntitySelector(
                        EntitySelectorConfig(
                            domain=list(CONTROL_DOMAINS),
                            multiple=True,
                            include_entities=sorted(available),
                        )
                    ),
                    vol.Optional(
                        "expose", description={"suggested_value": expose}
                    ): SelectSelector(
                        SelectSelectorConfig(
                            multiple=True,
                            options=[
                                SelectOptionDict(value=key, label=mirror.reading.name)
                                for key, mirror in incoming.items()
                            ],
                        )
                    ),
                    vol.Optional(
                        "until", description={"suggested_value": day}
                    ): DateSelector(),
                }
            ),
            errors=errors,
        )

    async def async_step_family_alerts(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Configure one shared friend and opt in separately for each direction."""
        runtime = self._runtime_data()
        friends = runtime.session_manager.friends.friends if runtime else {}
        choices = [
            SelectOptionDict(value=f.friend_id, label=f.name)
            for f in friends.values()
            if shared_friend(f)
        ]
        settings = self.config_entry.options.get("family_alerts", {})
        errors: dict[str, str] = {}
        if user_input is not None:
            self._read_form(user_input)
            settings = user_input
            if not settings["send"] and not settings["receive"]:
                return self._save({"family_alerts": {}})
            if not shared_friend(friends.get(settings.get("friend", ""))):
                errors["friend"] = "family_friend_required"
            if settings["send"]:
                if not any(settings.get(k) for k in ALERTS):
                    errors["base"] = "family_sensor_required"
                elif settings.get("help") == settings.get("smoke"):
                    errors["smoke"] = "family_duplicate"
            if not errors:
                return self._save({"family_alerts": settings})
        selected = settings.get("friend", "")
        if not shared_friend(friends.get(selected)):
            selected = None
        phones = {phone.service: phone.name for phone in phone_targets(self.hass)}
        for service in settings.get("phones", []):
            phones.setdefault(service, service)
        schema: dict[Any, Any] = {
            vol.Optional("friend", description={"suggested_value": selected}):
                SelectSelector(SelectSelectorConfig(options=choices)),
            vol.Required("receive", default=settings.get("receive", False)): bool,
            vol.Required("loud", default=settings.get("loud", True)): bool,
            vol.Optional(
                "phones", description={"suggested_value": settings.get("phones", [])}
            ): SelectSelector(
                SelectSelectorConfig(
                    options=[
                        SelectOptionDict(value=service, label=name)
                        for service, name in phones.items()
                    ],
                    multiple=True,
                    mode=SelectSelectorMode.LIST,
                )
            ),
            vol.Required("announce", default=settings.get("announce", False)): bool,
            vol.Required("send", default=settings.get("send", False)): bool,
        }
        for kind in ALERTS:
            field = vol.Optional(
                kind, description={"suggested_value": settings.get(kind)}
            )
            schema[field] = EntitySelector(EntitySelectorConfig(domain="binary_sensor"))
        return self.async_show_form(
            step_id="family_alerts", data_schema=vol.Schema(schema), errors=errors
        )

    async def async_step_babyphone(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Optionally confirm browser detections or trigger alerts via Frigate."""
        settings = self.config_entry.options.get("babyphone", {})
        errors: dict[str, str] = {}
        if user_input is not None:
            self._read_form(user_input)
            if user_input["mode"] == "off" or user_input.get("sensor"):
                return self._save({"babyphone": user_input})
            errors["sensor"] = "babyphone_sensor_required"
            settings = user_input
        return self.async_show_form(
            step_id="babyphone",
            errors=errors,
            data_schema=vol.Schema(
                {
                    vol.Required("mode", default=settings.get("mode", "off")):
                        SelectSelector(SelectSelectorConfig(
                            options=["off", "confirm", "trigger"],
                            translation_key="babyphone_mode",
                        )),
                    vol.Optional(
                        "sensor", description={"suggested_value": settings.get("sensor")}
                    ): EntitySelector(EntitySelectorConfig(domain="binary_sensor")),
                }
            ),
        )

    async def async_step_screen_share(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Configure display capture for local and external calls."""
        if user_input is not None:
            self._read_form(user_input)
            return self._save({"screen_share": user_input})

        settings = self.config_entry.options.get("screen_share", {})
        users: list[SelectOptionDict] = [
            {"value": user.id, "label": user.name or user.id}
            for user in await self.hass.auth.async_get_users()
            if user.is_active and not user.system_generated
        ]
        active = {user["value"] for user in users}
        selected = [uid for uid in settings.get("users", []) if uid in active]
        return self.async_show_form(
            step_id="screen_share",
            data_schema=vol.Schema(
                {
                    vol.Required("local", default=settings.get("local", True)): bool,
                    vol.Required(
                        "external", default=settings.get("external", True)
                    ): bool,
                    vol.Required(
                        "access", default=settings.get("access", "all")
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=["all", "admins", "selected"],
                            translation_key="screen_access",
                        )
                    ),
                    vol.Optional("users", default=selected): SelectSelector(
                        SelectSelectorConfig(options=users, multiple=True)
                    ),
                    vol.Required(
                        "quality", default=settings.get("quality", "sharp")
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=["sharp", "smooth"],
                            translation_key="screen_quality",
                        )
                    ),
                    vol.Required("audio", default=settings.get("audio", False)): bool,
                }
            ),
        )

    def _menu(self, step_id: str) -> ConfigFlowResult:
        """Remember the immediate parent for saves from multi-step forms."""
        self._parent = step_id
        self._back = False
        if step_id == "cameras":
            return self._camera_menu()
        if step_id != "init":
            return self.async_show_menu(
                step_id=step_id,
                menu_options=[
                    *_MENUS[step_id],
                    *(
                        ["tablet_wake"]
                        if step_id == "house" and browser_mod_loaded(self.hass)
                        else []
                    ),
                    "init",
                ],
            )
        return self.async_show_menu(
            step_id="init",
            menu_options=[
                option
                for option in _MENUS["init"]
                if option != "phone_guard"
                or self.config_entry.options.get(CONF_PHONE_ENABLED)
            ],
            description_placeholders=self._menu_status(),
        )

    def _menu_status(self) -> dict[str, str]:
        """Only expose state indicators, never the underlying values."""
        current = {**self.config_entry.data, **self.config_entry.options}
        profiles = migrate_legacy_doorbell(current)
        sections = {
            "house": {
                "reachability": current.get(CONF_GLOBAL_REACHABILITY, True),
                "cameras": current.get(CONF_CAMERAS),
            },
            "notifications": {
                "push": current.get(CONF_PUSH_TARGETS),
                "announce": current.get(CONF_ANNOUNCE_ECHOS),
                "read_aloud": current.get(CONF_READ_TARGETS),
            },
            "doors": {
                "doorbell": any(profile.get("enabled", True) for profile in profiles),
                "door_assistant": current.get("door_ai"),
                "door_dialog": any(
                    p.get("enabled", True)
                    and (p.get("assistant") or {}).get("mode") == "autonomous"
                    for p in profiles
                ),
            },
            "messengers": {
                "telegram": current.get(CONF_MSG_TELEGRAM_ENABLED),
                "signal": current.get(CONF_MSG_SIGNAL_ENABLED),
                "whatsapp": current.get(CONF_MSG_WHATSAPP_ENABLED),
                "matrix": current.get(CONF_MSG_MATRIX_ENABLED),
                "discord": current.get(CONF_MSG_DISCORD_ENABLED),
                "facebook": current.get(CONF_MSG_FACEBOOK_ENABLED),
                "playstation": current.get(CONF_MSG_PLAYSTATION_ENABLED),
            },
            "phone": {
                "phone": current.get(CONF_PHONE_ENABLED),
            },
            "phone_guard": {
                "phone_guard": (current.get(CONF_PHONE_GUARD) or {}).get("enabled"),
            },
            "remote": {
                "remote": current.get(CONF_REMOTE_ENABLED),
            },
            "intelligence": {
                "ai": current.get(CONF_AI_SUMMARY_ENABLED),
                "transcription": current.get(CONF_SAVE_TRANSCRIPTS, True),
            },
            "data_privacy": {
                "statistics": current.get(CONF_CALL_LOG_ENABLED, True),
            },
        }
        return {
            section: ", ".join(
                self._menu_texts[key] for key, active in states.items() if active
            )
            or self._menu_texts["empty"]
            for section, states in sections.items()
        }

    async def _async_menu_language(self) -> str:
        """Prefer the flow language, then the signed-in user's frontend locale."""
        if language := normalize_language(self.context.get("language")):
            return language
        # HA's options HTTP endpoint can start the flow with an empty context.
        request = current_request.get()
        if request is not None and (user := request.get(KEY_HASS_USER)):
            store = await async_user_store(self.hass, user.id)
            locale = store.data.get("language")
            if isinstance(locale, Mapping):
                locale = locale.get("language")
            if language := normalize_language(locale):
                return language
        return str(self.hass.config.language)

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the init menu."""
        language = await self._async_menu_language()
        translations = await async_get_translations(
            self.hass, language, "common", [DOMAIN]
        )
        prefix = f"component.{DOMAIN}.common.menu_"
        self._menu_texts = {
            key.removeprefix(prefix): value
            for key, value in translations.items()
            if key.startswith(prefix)
        }
        return self._menu("init")

    async def async_step_house(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the house menu."""
        return self._menu("house")

    async def async_step_notifications(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the notifications menu."""
        return self._menu("notifications")

    async def async_step_doorbell(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Skip the add-or-edit question for the first doorbell."""
        current = {**self.config_entry.data, **self.config_entry.options}
        if user_input is None and not migrate_legacy_doorbell(current):
            user_input = {"profile_action": "add"}
        return await super().async_step_doorbell(user_input)

    async def async_step_doorbell_camera(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Use the only camera directly, retaining discovery and manual overrides."""
        if user_input is not None:
            if CONF_DOORBELL_CAMERA_ENTITY not in user_input:
                return self._menu("doors")
            return await super().async_step_doorbell_camera(user_input)

        known = sorted(self.hass.states.async_entity_ids("camera"))
        cameras = dict.fromkeys([*self._doorbell_suggestions, *known])
        if len(cameras) == 1:
            return await super().async_step_doorbell_camera(
                {CONF_DOORBELL_CAMERA_ENTITY: next(iter(cameras))}
            )
        # An empty required selector would prevent even going back.
        fields: dict[vol.Marker, SelectSelector] = {}
        if cameras:
            names: dict[str, str] = {}
            for entity in cameras:
                state = self.hass.states.get(entity)
                suggestion = self._doorbell_suggestions.get(entity, {})
                name = state.name if state else suggestion.get("name")
                fallback = entity.partition(".")[2].replace("_", " ")
                names[entity] = name if name and name != entity else fallback
            counts = Counter(names.values())
            for entity, name in names.items():
                if counts[name] > 1:
                    names[entity] = f"{name} · {entity}"
            fields[vol.Required(CONF_DOORBELL_CAMERA_ENTITY)] = _door_choices(names, "")
        return self.async_show_form(
            step_id="doorbell_camera", data_schema=vol.Schema(fields)
        )

    def _door_alert_names(self, selector: SelectSelector, labels: dict[str, str]) -> None:
        """Show device names but keep the exact saved values, including offline ones."""
        phones = {f"notify.{p.service}": p.name for p in phone_targets(self.hass)}
        options: list[SelectOptionDict] = []
        for target in selector.config["options"]:
            if not isinstance(target, str):
                options.append(target)
                continue
            if target.startswith("notify.mobile_app_"):
                name = phones.get(target) or target.removeprefix(
                    "notify.mobile_app_"
                ).replace("_", " ")
                channel = labels["phone"]
            else:
                entity = target.removeprefix("echo:")
                state = self.hass.states.get(entity)
                name = state.name if state else entity.partition(".")[2].replace("_", " ")
                channel = labels["echo" if target.startswith("echo:") else "speaker"]
            options.append({"value": target, "label": f"{name} · {channel}"})
        selector.config["options"] = options

    _door_voice: str = ""

    async def async_step_doorbell_edit(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Offer one voice choice and reuse the existing profile editor and checks."""
        profile = self._doorbell_profile or {}
        camera_id = profile.get("live", {}).get("camera_entity", "")
        suggestion = self._doorbell_suggestions.get(camera_id)
        if user_input is None and suggestion:
            camera = er.async_get(self.hass).async_get(camera_id)
            if camera and camera.platform == "eufy_security" and camera.device_id:
                device = dr.async_get(self.hass).async_get(camera.device_id)
                if isinstance(device, dr.DeviceEntry) and device.serial_number:
                    profile.setdefault("assistant", {}).setdefault(
                        "serial", device.serial_number
                    )
        trigger = profile.get("trigger", {})
        show_trigger = (
            not suggestion.get("trigger_certain")
            if suggestion
            else not trigger.get("entity_id") and trigger.get("kind") != "card"
        )
        saved = profile.get("assistant", {}).get("pipeline", "")
        voices = {}
        if "assist_pipeline" in self.hass.config.components:
            from homeassistant.components.assist_pipeline import async_get_pipelines

            voices = {
                p.id: p.name
                for p in async_get_pipelines(self.hass)
                if p.stt_engine and p.tts_engine and p.stt_language and p.tts_language
            }
        if user_input is not None:
            user_input.update(user_input.pop("advanced", {}))
            if user_input["dialog_mode"] == "autonomous" and user_input["enabled"]:
                # Bind to the choice shown, even if discovery changed meanwhile.
                selected = self._door_voice or user_input.get("dialog_pipeline")
                user_input["dialog_pipeline"] = selected if selected in voices else ""
            button = user_input.get("trigger_entity")
            if (
                button
                and button != trigger.get("entity_id")
                and user_input["trigger_kind"] != "card"
            ):
                user_input["trigger_kind"] = button.partition(".")[0]
                # A suggested event filter belongs to the original button only.
                if (
                    suggestion
                    and user_input["trigger_kind"] == "event"
                    and user_input["trigger_event_type"] == trigger.get("event_type")
                ):
                    kinds = event_types(self.hass.states.get(button))
                    user_input["trigger_event_type"] = (
                        kinds[0] if len(kinds) == 1 else ring_event_type(kinds)
                    )
        result = await super().async_step_doorbell_edit(user_input)
        schema = result.get("data_schema")
        if result.get("step_id") != "doorbell_edit" or schema is None:
            return result

        labels = await self._door_labels()
        if targets := schema.schema.get("dialog_targets"):
            self._door_alert_names(targets, labels)
        errors = result.get("errors") or {}
        self._door_voice = ""
        voice = ""
        if len(voices) == 1 and (not saved or saved in voices):
            self._door_voice, name = next(iter(voices.items()))
            voice = f"{labels['voice']} {name}"
        elif not voices:
            voice = labels["no_voice"]
        if errors.get("base") == "dialog_invalid" and user_input:
            if not valid_url({"url": user_input["dialog_url"].strip()}):
                errors["base"] = "door_address"
            elif not user_input["dialog_serial"].strip():
                errors["base"] = "door_serial"
            else:
                errors["base"] = "door_voice" if voices else "door_no_voice"
                if self._door_voice:
                    errors["base"] = "door_voice_changed"
        result["description_placeholders"] = {
            "name": str(profile.get("name", "")),
            "voice": voice,
            "alerts": "" if "dialog_targets" in schema.schema else labels["no_alerts"],
        }
        schema = _doorbell_form(
            schema,
            collapsed=not errors,
            show_trigger=show_trigger,
            voices=voices,
            saved=saved,
            none=labels["select_voice"],
        )
        result["data_schema"] = _with_back(
            "doorbell_edit", schema, self.config_entry.options
        )
        return result

    async def async_step_doors(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the doors menu."""
        return self._menu("doors")

    async def async_step_messengers(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the messengers menu."""
        return self._menu("messengers")

    async def async_step_child_messenger(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Share personal Telegram chats with one non-admin user."""
        runtime = self._runtime_data()
        module = runtime.messenger_hub.modules.get("telegram") if runtime else None
        account = module.account_id if isinstance(module, TelegramUserModule) else None
        users = {
            user.id: user.name or user.id
            for user in await self.hass.auth.async_get_users()
            if user.is_active and not user.system_generated and not user.is_admin
        }
        if user_input is not None:
            self._read_form(user_input)
            if "revoke" in user_input:
                return self._save(
                    {CONF_CHILD_MESSENGER: {}} if user_input["revoke"] else {}
                )
            uid = user_input.get("user")
            selected = user_input.get("contacts", [])
            profile = {}
            if uid in users and selected and account and account == self._child_account:
                profile = {
                    "user": uid,
                    "account": account,
                    "parent_phones": user_input.get("parent_phones", []),
                    **{key: user_input[key] for key, _, _ in CHILD_SEND_LIMITS},
                    "contacts": {
                        key: self._child_contacts[key]
                        for key in selected
                        if key in self._child_contacts
                    },
                }
            return self._save({CONF_CHILD_MESSENGER: profile})

        self._child_account = account
        self._child_contacts = {}
        if users and account and isinstance(module, TelegramUserModule):
            try:
                async with asyncio.timeout(15):
                    self._child_contacts = await module.async_child_contacts()
            except Exception as err:  # noqa: BLE001 - allow revocation offline
                _LOGGER.warning(
                    "Telegram contact lookup failed (%s)", type(err).__name__
                )
        saved = self.config_entry.options.get(CONF_CHILD_MESSENGER, {})
        if saved.get("account") != account:
            saved = {}
        selected = [k for k in saved.get("contacts", {}) if k in self._child_contacts]
        fields: dict[Any, Any] = {}
        if self._child_contacts:
            default = saved.get("user")
            user_key = vol.Optional(
                "user", default=default if default in users else vol.UNDEFINED
            )
            fields[user_key] = SelectSelector(
                SelectSelectorConfig(
                    options=[
                        SelectOptionDict(value=key, label=name)
                        for key, name in users.items()
                    ]
                )
            )
            fields[vol.Required("contacts", default=selected)] = SelectSelector(
                SelectSelectorConfig(
                    multiple=True,
                    options=[
                        SelectOptionDict(value=key, label=f"{name} ({key})")
                        for key, name in self._child_contacts.items()
                    ],
                )
            )
            for key, _, limit in CHILD_SEND_LIMITS:
                fields[vol.Required(key, default=saved.get(key, limit))] = vol.All(
                    int, vol.Range(min=0)
                )
            parents = saved.get("parent_phones", [])
            phones = {phone.service: phone.name for phone in phone_targets(self.hass)}
            # Keep offline targets selected so saving cannot make alerts public.
            for service in parents:
                phones.setdefault(service, service)
            fields[vol.Optional("parent_phones", default=parents)] = SelectSelector(
                SelectSelectorConfig(
                    options=[
                        SelectOptionDict(value=service, label=name)
                        for service, name in phones.items()
                    ],
                    multiple=True,
                    mode=SelectSelectorMode.LIST,
                )
            )
        else:
            fields[vol.Required("revoke", default=False)] = bool
        return self.async_show_form(
            step_id="child_messenger", data_schema=vol.Schema(fields)
        )

    async def async_step_intelligence(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the intelligence menu."""
        return self._menu("intelligence")

    async def async_step_data_privacy(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the data_privacy menu."""
        return self._menu("data_privacy")

    async def async_step_finish(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Close the flow with the latest saved values."""
        return self.async_create_entry(
            title="", data=_flat_options(self.config_entry.options)
        )

    async def async_step_remote(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Calls, remote pairing and notification bridges."""
        request = current_request.get()
        if (
            request is not None
            and (user := request.get(KEY_HASS_USER))
            and not user.is_admin
        ):
            return self.async_abort(reason="friend_admin_only")
        current_options = {**self.config_entry.data, **self.config_entry.options}
        errors: dict[str, str] = {}

        if user_input is not None:
            self._read_form(user_input)
            # Sections nest their fields; options stay flat (v2.61.10)
            flat: dict[str, Any] = {}
            for key, value in user_input.items():
                if isinstance(value, dict):
                    flat.update(value)
                else:
                    flat[key] = value
            origins = flat.get(CONF_FRIEND_ORIGINS, [])
            normalized = (
                list(map(friend_origin, origins)) if isinstance(origins, list) else [None]
            )
            if None in normalized:
                errors[CONF_FRIEND_ORIGINS] = "invalid_friend_origin"
            else:
                flat[CONF_FRIEND_ORIGINS] = list(dict.fromkeys(normalized))
            remote_url = str(flat.get(CONF_REMOTE_URL) or "").strip()
            previous = str(current_options.get(CONF_REMOTE_URL) or "").strip()
            if remote_url and (error := _remote_url_error(remote_url, previous)):
                errors[CONF_REMOTE_URL] = error
            turn_server = str(flat.get(CONF_TURN_SERVER) or "").strip()
            if turn_server and not _valid_turn_server(turn_server):
                errors["base"] = "turn_invalid_server"
            if not errors:
                return self._save(flat)

        detected_nabu_url = ""
        detected_provider = REMOTE_PROVIDER_NABU
        try:
            from homeassistant.components import cloud

            if cloud.async_is_logged_in(self.hass):
                detected_nabu_url = cloud.async_remote_ui_url(self.hass) or ""
        except Exception as err:  # noqa: BLE001 - cloud is optional
            _LOGGER.debug("Nabu Casa remote URL not available: %s", err)

        ext_url = str(getattr(self.hass.config, "external_url", "") or "")
        if ext_url:
            if "trycloudflare.com" in ext_url or "cloudflare" in ext_url:
                detected_provider = REMOTE_PROVIDER_CLOUDFLARE
            elif (
                "ts.net" in ext_url
                or ext_url.startswith(("http://100.", "https://100."))
            ):
                detected_provider = REMOTE_PROVIDER_TAILSCALE
            elif not detected_nabu_url and ("nabu.casa" not in ext_url):
                detected_provider = REMOTE_PROVIDER_CUSTOM

        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_FRIEND_ORIGINS,
                    default=current_options.get(CONF_FRIEND_ORIGINS, []),
                ): TextSelector(TextSelectorConfig(multiple=True)),
                vol.Optional(
                    CONF_REMOTE_ENABLED,
                    default=current_options.get(CONF_REMOTE_ENABLED, False),
                ): bool,
                vol.Optional(
                    CONF_REMOTE_PROVIDER,
                    default=current_options.get(
                        CONF_REMOTE_PROVIDER, detected_provider
                    ),
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=[
                            REMOTE_PROVIDER_NABU,
                            REMOTE_PROVIDER_CLOUDFLARE,
                            REMOTE_PROVIDER_TAILSCALE,
                            REMOTE_PROVIDER_CUSTOM,
                        ],
                        mode=SelectSelectorMode.DROPDOWN,
                        translation_key="remote_provider",
                    )
                ),
                vol.Optional(
                    CONF_REMOTE_NAME,
                    default=preset(
                        self.hass,
                        "default_remote_name",
                        current_options.get(CONF_REMOTE_NAME),
                    ),
                ): str,
                vol.Optional(
                    CONF_REMOTE_URL,
                    default=current_options.get(CONF_REMOTE_URL, ""),
                ): str,
                vol.Optional(
                    CONF_SHARED_SECRET,
                    default=current_options.get(CONF_SHARED_SECRET, ""),
                ): _PASSWORD_SELECTOR,
                vol.Required("own_addresses"): section(
                    vol.Schema(
                        {
                            vol.Optional(
                                CONF_MY_NABU_URL,
                                default=current_options.get(
                                    CONF_MY_NABU_URL, detected_nabu_url
                                ),
                            ): str,
                            vol.Optional(
                                CONF_MY_EXTRA_URLS,
                                default=current_options.get(CONF_MY_EXTRA_URLS, ""),
                            ): TextSelector(TextSelectorConfig(multiline=True)),
                        }
                    ),
                    {"collapsed": True},
                ),
                vol.Required("room"): section(
                    vol.Schema(
                        {
                            vol.Optional(
                                CONF_ROOM_ID,
                                default=current_options.get(CONF_ROOM_ID, ""),
                            ): str,
                            vol.Optional(
                                CONF_ROOM_NAME,
                                default=preset(
                                    self.hass,
                                    "default_room_name",
                                    current_options.get(CONF_ROOM_NAME),
                                ),
                            ): str,
                        }
                    ),
                    {"collapsed": True},
                ),
                vol.Required("cloudflare"): section(
                    vol.Schema(
                        {
                            vol.Optional(
                                CONF_CF_CLIENT_ID,
                                default=current_options.get(CONF_CF_CLIENT_ID, ""),
                            ): str,
                            vol.Optional(
                                CONF_CF_CLIENT_SECRET,
                                default=current_options.get(CONF_CF_CLIENT_SECRET, ""),
                            ): _PASSWORD_SELECTOR,
                        }
                    ),
                    {"collapsed": True},
                ),
                vol.Required("turn"): section(
                    vol.Schema(
                        {
                            vol.Optional(
                                CONF_TURN_SERVER,
                                default=current_options.get(CONF_TURN_SERVER, ""),
                            ): str,
                            vol.Optional(
                                CONF_TURN_USERNAME,
                                default=current_options.get(CONF_TURN_USERNAME, ""),
                            ): str,
                            vol.Optional(
                                CONF_TURN_PASSWORD,
                                default=current_options.get(CONF_TURN_PASSWORD, ""),
                            ): _PASSWORD_SELECTOR,
                            vol.Optional(
                                CONF_TURN_SECRET,
                                default=current_options.get(CONF_TURN_SECRET, ""),
                            ): _PASSWORD_SELECTOR,
                            vol.Optional(
                                CONF_ASYMMETRIC_REVERSE,
                                default=current_options.get(
                                    CONF_ASYMMETRIC_REVERSE, False
                                ),
                            ): bool,
                        }
                    ),
                    {"collapsed": True},
                ),
                vol.Required("notify_bridges"): section(
                    vol.Schema(
                        {
                            vol.Optional(
                                CONF_NOTIFY_SERVICE,
                                default=current_options.get(CONF_NOTIFY_SERVICE, ""),
                            ): str,
                            vol.Optional(
                                CONF_TELEGRAM_ENABLED,
                                default=current_options.get(
                                    CONF_TELEGRAM_ENABLED, False
                                ),
                            ): bool,
                            vol.Optional(
                                CONF_TELEGRAM_CHAT_ID,
                                default=current_options.get(CONF_TELEGRAM_CHAT_ID, ""),
                            ): str,
                            vol.Optional(
                                CONF_TELEGRAM_SEND_SNAPSHOT,
                                default=current_options.get(
                                    CONF_TELEGRAM_SEND_SNAPSHOT, True
                                ),
                            ): bool,
                            vol.Optional(
                                CONF_WHATSAPP_ENABLED,
                                default=current_options.get(
                                    CONF_WHATSAPP_ENABLED, False
                                ),
                            ): bool,
                            vol.Optional(
                                CONF_WHATSAPP_NOTIFY_SERVICE,
                                default=current_options.get(
                                    CONF_WHATSAPP_NOTIFY_SERVICE, "notify.whatsapp"
                                ),
                            ): str,
                            vol.Optional(
                                CONF_WHATSAPP_RECIPIENT,
                                default=current_options.get(
                                    CONF_WHATSAPP_RECIPIENT, ""
                                ),
                            ): str,
                            vol.Optional(
                                CONF_WHATSAPP_SEND_SNAPSHOT,
                                default=current_options.get(
                                    CONF_WHATSAPP_SEND_SNAPSHOT, True
                                ),
                            ): bool,
                            vol.Optional(
                                CONF_SIGNAL_ENABLED,
                                default=current_options.get(CONF_SIGNAL_ENABLED, False),
                            ): bool,
                            vol.Optional(
                                CONF_SIGNAL_NOTIFY_SERVICE,
                                default=current_options.get(
                                    CONF_SIGNAL_NOTIFY_SERVICE, "notify.signal"
                                ),
                            ): str,
                            vol.Optional(
                                CONF_SIGNAL_RECIPIENT,
                                default=current_options.get(CONF_SIGNAL_RECIPIENT, ""),
                            ): str,
                            vol.Optional(
                                CONF_SIGNAL_SEND_SNAPSHOT,
                                default=current_options.get(
                                    CONF_SIGNAL_SEND_SNAPSHOT, True
                                ),
                            ): bool,
                        }
                    ),
                    {"collapsed": True},
                ),
            }
        )

        return self.async_show_form(
            step_id="remote",
            data_schema=schema,
            errors=errors,
            description_placeholders={"detected_nabu_url": detected_nabu_url or "—"},
        )
