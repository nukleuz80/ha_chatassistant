"""Config flow for ChatAssistant."""

from __future__ import annotations

import logging
import re
from typing import Any
from urllib.parse import urlsplit
import uuid

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.components import conversation
from homeassistant.core import HomeAssistant, callback, valid_entity_id
from homeassistant.data_entry_flow import FlowResult, section
from homeassistant.exceptions import HomeAssistantError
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

from . import brainstorm_bridge
from .const import (
    AWAY_BEHAVIOR_RING,
    AWAY_BEHAVIORS,
    CALL_LOG_VISIBILITIES,
    CALL_TRANSCRIPTION_HA,
    CALL_TRANSCRIPTION_MODES,
    CAMERA_STREAM_NAME_PATTERN,
    CONF_AI_PROMPT,
    CONF_AI_SUMMARY_ENABLED,
    CONF_ANNOUNCE_CONFERENCE_TEXT,
    CONF_ANNOUNCE_ECHOS,
    CONF_ANNOUNCE_QUIET_FROM,
    CONF_ANNOUNCE_QUIET_TO,
    CONF_ANNOUNCE_TEXT,
    CONF_ANONYMIZE_NOTIFICATIONS,
    CONF_ARCHIVE_ENABLED,
    CONF_ARCHIVE_RETENTION_DAYS,
    CONF_ASYMMETRIC_REVERSE,
    CONF_AUTO_SNAPSHOT_ON_CALL,
    CONF_AWAY_BEHAVIOR,
    CONF_CALL_LOG_CLEAR,
    CONF_CALL_LOG_DAYS,
    CONF_CALL_LOG_ENABLED,
    CONF_CALL_LOG_VISIBILITY,
    CONF_CALL_TRANSCRIPTION,
    CONF_CAMERAS,
    CONF_CARDDAV_PASSWORD,
    CONF_CARDDAV_URL,
    CONF_CARDDAV_USER,
    CONF_CF_CLIENT_ID,
    CONF_CF_CLIENT_SECRET,
    CONF_CONVERSATION_AGENT,
    CONF_DIRECT_CHAT_E2EE_DEFAULT,
    CONF_DIRECT_CHAT_HISTORY,
    CONF_DOORBELL_CAMERA_ENTITY,
    CONF_DOORBELL_PROFILES,
    CONF_GLOBAL_REACHABILITY,
    CONF_ICE_PRIVACY_MODE,
    CONF_LINK_PREVIEW,
    CONF_MATRIX_HOMESERVER,
    CONF_MATRIX_USER,
    CONF_MESSAGE_STATS_ENABLED,
    CONF_MESSENGER_READ_RECEIPTS,
    CONF_MESSENGER_SEND_TYPING,
    CONF_MSG_DISCORD_ENABLED,
    CONF_MSG_MATRIX_ENABLED,
    CONF_MSG_SIGNAL_ENABLED,
    CONF_MSG_TELEGRAM_ENABLED,
    CONF_MSG_WHATSAPP_ENABLED,
    CONF_MY_EXTRA_URLS,
    CONF_MY_NABU_URL,
    CONF_NOTIFY_SERVICE,
    CONF_PHONE_AMI_PORT,
    CONF_PHONE_ENABLED,
    CONF_PHONE_HOST,
    CONF_PHONE_SECRET,
    CONF_PHONE_WS_PORT,
    CONF_PHONEBOOK_ENTRY,
    CONF_PHONEBOOK_HOST,
    CONF_PHONEBOOK_PASSWORD,
    CONF_PHONEBOOK_USER,
    CONF_PUSH_EVENTS,
    CONF_PUSH_OWN_USER_ONLY,
    CONF_PUSH_REPLIES,
    CONF_PUSH_TARGETS,
    CONF_READ_ENGINE,
    CONF_READ_LONG,
    CONF_READ_SENDER,
    CONF_READ_SKIP_MUTED,
    CONF_READ_TARGETS,
    CONF_REMOTE_ENABLED,
    CONF_REMOTE_NAME,
    CONF_REMOTE_PROVIDER,
    CONF_REMOTE_URL,
    CONF_ROOM_ID,
    CONF_ROOM_NAME,
    CONF_SAVE_TRANSCRIPTS,
    CONF_SHARED_SECRET,
    CONF_SHOW_USER_NAME,
    CONF_SIDEBAR_PANEL,
    CONF_SIGNAL_ENABLED,
    CONF_SIGNAL_NOTIFY_SERVICE,
    CONF_SIGNAL_NUMBER,
    CONF_SIGNAL_RECIPIENT,
    CONF_SIGNAL_SEND_SNAPSHOT,
    CONF_SIGNAL_URL,
    CONF_SNAPSHOT_RETENTION_DAYS,
    CONF_STATS_SENSORS,
    CONF_STT_ENGINE,
    CONF_STT_LANGUAGE,
    CONF_SUMMARY_SENSOR_PRIVACY,
    CONF_TELEGRAM_CHAT_ID,
    CONF_TELEGRAM_ENABLED,
    CONF_TELEGRAM_SEND_SNAPSHOT,
    CONF_TG_API_HASH,
    CONF_TG_API_ID,
    CONF_TG_PHONE,
    CONF_TRANSCRIPT_RETENTION_DAYS,
    CONF_TURN_PASSWORD,
    CONF_TURN_SECRET,
    CONF_TURN_SERVER,
    CONF_TURN_USERNAME,
    CONF_VOICE_AUTO_TRANSCRIBE,
    CONF_WAHA_API_KEY,
    CONF_WAHA_SUBSCRIBE_PRESENCE,
    CONF_WAHA_URL,
    CONF_WHATSAPP_ENABLED,
    CONF_WHATSAPP_NOTIFY_SERVICE,
    CONF_WHATSAPP_RECIPIENT,
    CONF_WHATSAPP_SEND_SNAPSHOT,
    CONF_XPLORA_ACCESS,
    DEFAULT_AI_PROMPT,
    DEFAULT_ANNOUNCE_CONFERENCE_TEXT,
    DEFAULT_ANNOUNCE_TEXT,
    DEFAULT_ARCHIVE_RETENTION_DAYS,
    DEFAULT_CALL_LOG_DAYS,
    DEFAULT_DOORBELL_TIMEOUT,
    DEFAULT_PHONE_AMI_PORT,
    DEFAULT_PHONE_HOST,
    DEFAULT_PHONE_WS_PORT,
    DEFAULT_PUSH_REPLIES,
    DEFAULT_READ_LONG,
    DEFAULT_REMOTE_NAME,
    DEFAULT_SIGNAL_URL,
    DEFAULT_SNAPSHOT_RETENTION_DAYS,
    DEFAULT_TRANSCRIPT_RETENTION_DAYS,
    DEFAULT_WAHA_SESSION,
    DEFAULT_WAHA_URL,
    DOMAIN,
    ICE_PRIVACY_MODES,
    ICE_PRIVACY_NO_GOOGLE,
    PUSH_EVENT_INCOMING,
    PUSH_EVENT_MISSED,
    REMOTE_PROVIDER_CLOUDFLARE,
    REMOTE_PROVIDER_CUSTOM,
    REMOTE_PROVIDER_NABU,
    REMOTE_PROVIDER_TAILSCALE,
)
from .dashboard_setup import async_add_card, async_list_dashboards, async_list_views
from .doorbell import (
    ADAPTER_GENERIC,
    ADAPTERS,
    DoorbellProfile,
    discovery_candidates,
    migrate_legacy_doorbell,
)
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
    async_load_session as async_load_matrix_session,
    async_login as async_matrix_login,
    async_remove_session as async_remove_matrix_session,
    async_save_session as async_save_matrix_session,
)
from .messenger.signal_cli import (
    SignalClient,
    async_test_connection as async_test_signal,
    valid_phone,
)
from .messenger.telegram_user import (
    TelegramLogin,
    async_load_session,
    async_remove_session,
    async_save_session,
)
from .messenger.whatsapp_waha import WahaClient, async_test_connection
from .phonebook import (
    async_test_carddav,
    async_test_login,
    carddav_from_options,
    login_from_options,
)
from .push import phone_targets
from .telephony import async_test_app
from .transcripts import get_transcript_agent, transcript_agent_supported
from .websocket_xplora import async_xplora_message_entries, async_xplora_thread_name
from .weekly_review import (
    CONF_WEEKLY_REVIEW_AGENT,
    CONF_WEEKLY_REVIEW_DAY,
    CONF_WEEKLY_REVIEW_ENABLED,
    CONF_WEEKLY_REVIEW_TIME,
    DEFAULT_REVIEW_DAY,
    DEFAULT_REVIEW_TIME,
    WEEKDAYS,
)

_LOGGER = logging.getLogger(__name__)

_PASSWORD_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
PHONEBOOK_OFF = "off"
PHONEBOOK_MANUAL = "manual"


@callback
def _transcript_agent_choices(hass: HomeAssistant) -> dict[str, str]:
    """List the installed conversation entities eligible for transcript analysis."""
    choices: dict[str, str] = {}
    for entity_id in hass.states.async_entity_ids(conversation.DOMAIN):
        agent = get_transcript_agent(hass, entity_id)
        if transcript_agent_supported(agent):
            choices[entity_id] = agent.name or entity_id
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
    if "verif" in text or "code" in text:
        return "signal_invalid_code"
    if "pin" in text or "lock" in text:
        return "signal_pin_required"
    return "signal_failed"


class _CardPlacementMixin:
    """Steps "card" and "card_view": where the card should appear (v2.54.0)."""

    hass: Any
    _card_dashboard: str | None = None

    def _card_panel_on(self) -> bool:
        return False

    def _card_finish(self, panel: bool | None, added: bool) -> FlowResult:
        raise NotImplementedError

    async def async_step_card(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Offer an own sidebar page, a dashboard or nothing."""
        if user_input is not None:
            place = user_input["place"]
            if place.startswith("dash:"):
                self._card_dashboard = place.removeprefix("dash:")
                return await self.async_step_card_view()
            panel = {"panel": True, "panel_off": False}.get(place)
            return self._card_finish(panel, False)
        dashboards = await async_list_dashboards(self.hass)
        panel_on = self._card_panel_on()
        options = [
            SelectOptionDict(value="panel_off" if panel_on else "panel", label="panel")
        ]
        options += [
            SelectOptionDict(value=f"dash:{key}", label=f"📋 {title}")
            for key, title in dashboards.items()
        ]
        options.append(SelectOptionDict(value="none", label="none"))
        schema = vol.Schema(
            {
                vol.Required("place", default=options[0]["value"]): SelectSelector(
                    SelectSelectorConfig(
                        options=options,
                        mode=SelectSelectorMode.LIST,
                        translation_key="card_place",
                    )
                )
            }
        )
        return self.async_show_form(  # type: ignore[attr-defined]
            step_id="card",
            data_schema=schema,
            description_placeholders={"count": str(len(dashboards))},
        )

    async def async_step_card_view(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Choose the view of the chosen dashboard."""
        errors: dict[str, str] = {}
        key = self._card_dashboard or ""
        if user_input is not None:
            try:
                await async_add_card(self.hass, key, int(user_input["view"]))
            except HomeAssistantError as err:
                reason = str(err)
                errors["base"] = (
                    reason
                    if reason in ("card_exists", "panel_full", "view_gone")
                    else "dashboard_gone"
                )
            else:
                return self._card_finish(None, True)
        try:
            views = await async_list_views(self.hass, key)
        except HomeAssistantError:
            views = {}
        if not views:
            return self.async_abort(reason="dashboard_gone")  # type: ignore[attr-defined]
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
        return self.async_show_form(  # type: ignore[attr-defined]
            step_id="card_view", data_schema=schema, errors=errors
        )


class ChatAssistantConfigFlow(
    _CardPlacementMixin, config_entries.ConfigFlow, domain=DOMAIN
):
    """Handle a config flow for ChatAssistant."""

    _user_data: dict[str, Any] | None = None

    def _card_finish(self, panel: bool | None, added: bool) -> FlowResult:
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
    ) -> FlowResult:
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
    ) -> FlowResult:
        """Handle import from YAML configuration."""
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title="ChatAssistant", data={})


class ChatAssistantOptionsFlow(_CardPlacementMixin, config_entries.OptionsFlow):
    """Handle options for ChatAssistant."""

    def _card_panel_on(self) -> bool:
        return bool(self.config_entry.options.get(CONF_SIDEBAR_PANEL))

    def _card_finish(self, panel: bool | None, added: bool) -> FlowResult:
        if panel is not None:
            return self._save({CONF_SIDEBAR_PANEL: panel})
        return self.async_abort(reason="card_added" if added else "card_unchanged")

    def __init__(self) -> None:
        """Initialize the flow state."""
        self._tg_login: TelegramLogin | None = None
        self._tg_input: dict[str, Any] = {}
        self._signal_input: dict[str, Any] = {}
        self._doorbell_profile: dict[str, Any] | None = None
        self._doorbell_suggestions: dict[str, dict[str, Any]] = {}
        self._camera_id: str | None = None
        self._xplora_entry_id: str | None = None

    def _runtime_data(self) -> Any:
        return getattr(self.config_entry, "runtime_data", None)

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

    def _save(self, changes: dict[str, Any]) -> FlowResult:
        """Store changed options without dropping the other sections."""
        return self.async_create_entry(
            title="", data={**self.config_entry.options, **changes}
        )

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Choose what to configure."""
        return self.async_show_menu(
            step_id="init",
            menu_options=[
                "card",
                "reachability",
                "push",
                "announce",
                "read_aloud",
                "doorbell",
                "cameras",
                "transcription",
                "ai",
                "weekly_review",
                "statistics",
                "telegram",
                "whatsapp",
                "signal",
                "matrix",
                "discord",
                "xplora_access",
                "phone",
                "remote",
                "privacy",
            ],
        )

    async def async_step_reachability(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Allow the global browser runtime on pages without the card."""
        if user_input is not None:
            return self._save(user_input)
        return self.async_show_form(
            step_id="reachability",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_GLOBAL_REACHABILITY,
                        default=self.config_entry.options.get(
                            CONF_GLOBAL_REACHABILITY, True
                        ),
                    ): bool,
                }
            ),
        )

    async def async_step_xplora_access(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Choose the Xplora conversation to share."""
        entries = async_xplora_message_entries(self.hass)
        if not entries:
            return self.async_abort(reason="xplora_no_watches")
        if user_input is not None:
            self._xplora_entry_id = user_input["watch"]
            return await self.async_step_xplora_users()
        choices = [
            {"value": entry.id, "label": async_xplora_thread_name(self.hass, entry)}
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
    ) -> FlowResult:
        """Set the permitted Home Assistant users for the selected watch."""
        entry = next(
            (
                entry
                for entry in async_xplora_message_entries(self.hass)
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
        if user_input is not None:
            permitted = [user_id for user_id in user_input["users"] if user_id in users]
            if permitted:
                grants[entry.id] = permitted
            else:
                grants.pop(entry.id, None)
            return self._save({CONF_XPLORA_ACCESS: grants})

        selected = [user_id for user_id in grants.get(entry.id, []) if user_id in users]
        choices = [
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
                }
            ),
            description_placeholders={
                "watch": async_xplora_thread_name(self.hass, entry)
            },
        )

    async def async_step_cameras(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Choose whether to add or edit a camera tab."""
        choices = ["camera_add"]
        if self.config_entry.options.get(CONF_CAMERAS):
            choices.append("camera_choose")
        return self.async_show_menu(step_id="cameras", menu_options=choices)

    async def async_step_camera_choose(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Select an existing camera tab to edit or delete."""
        cameras = self.config_entry.options.get(CONF_CAMERAS, [])
        if not cameras:
            return await self.async_step_cameras()
        if user_input is not None:
            self._camera_id = user_input["camera_id"]
            return await self._async_camera_form("camera_choose_edit", None)
        return self.async_show_form(
            step_id="camera_choose",
            data_schema=vol.Schema(
                {
                    vol.Required("camera_id"): SelectSelector(
                        SelectSelectorConfig(
                            options=[
                                {
                                    "value": camera["id"],
                                    "label": camera.get("name")
                                    or camera["camera_entity"],
                                }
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
    ) -> FlowResult:
        """Add a camera tab."""
        self._camera_id = None
        return await self._async_camera_form("camera_add", user_input)

    async def async_step_camera_choose_edit(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Save or delete the selected camera tab."""
        return await self._async_camera_form("camera_choose_edit", user_input)

    async def _async_camera_form(
        self, step_id: str, user_input: dict[str, Any] | None
    ) -> FlowResult:
        cameras = list(self.config_entry.options.get(CONF_CAMERAS, []))
        selected = next((c for c in cameras if c["id"] == self._camera_id), None)
        if self._camera_id is not None and selected is None:
            return await self.async_step_cameras()
        errors: dict[str, str] = {}
        if user_input is not None:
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
    ) -> FlowResult:
        """List profiles and choose which doorbell to add or edit."""
        current = {**self.config_entry.data, **self.config_entry.options}
        profiles = [
            DoorbellProfile.from_dict(item)
            for item in current.get(CONF_DOORBELL_PROFILES)
            or migrate_legacy_doorbell(current)
        ]
        if user_input is not None:
            choice = str(user_input["profile_action"])
            if choice == "add":
                self._doorbell_profile = None
                self._doorbell_suggestions = {
                    item["camera_entity"]: item
                    for item in discovery_candidates(self.hass)
                }
                return await self.async_step_doorbell_camera()
            profile = next((item for item in profiles if item.id == choice), None)
            if profile is not None:
                self._doorbell_profile = profile.as_dict()
                self._doorbell_suggestions = {}
                return await self.async_step_doorbell_edit()

        options = [{"value": "add", "label": "➕ Türklingel hinzufügen"}]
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
    ) -> FlowResult:
        """Pick a camera; HA registry suggestions prefill the next step."""
        candidates = list(self._doorbell_suggestions.values())
        options = [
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
    ) -> FlowResult:
        """Edit one normalized profile and save the complete list."""
        current = {**self.config_entry.data, **self.config_entry.options}
        raw_profiles = list(
            current.get(CONF_DOORBELL_PROFILES) or migrate_legacy_doorbell(current)
        )
        profile = self._doorbell_profile
        if profile is None:
            return await self.async_step_doorbell()
        model = DoorbellProfile.from_dict(profile)
        errors: dict[str, str] = {}
        if user_input is not None:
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
        station_options = (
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

    async def async_step_phone(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Landline through the app "Telefon (ChatAssistant)" (v2.32.0)."""
        current = {**self.config_entry.data, **self.config_entry.options}
        errors: dict[str, str] = {}
        if user_input is not None:
            host = str(user_input.get(CONF_PHONE_HOST) or "").strip()
            secret = str(user_input.get(CONF_PHONE_SECRET) or "").strip() or str(
                current.get(CONF_PHONE_SECRET) or ""
            )
            changes = {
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
                elif error := await async_test_app(
                    changes[CONF_PHONE_HOST], changes[CONF_PHONE_AMI_PORT], secret
                ):
                    errors["base"] = f"phone_{error}"
                elif choice == PHONEBOOK_MANUAL and not changes[CONF_PHONEBOOK_HOST]:
                    errors[CONF_PHONEBOOK_HOST] = "phonebook_host_missing"
                elif (login := login_from_options(self.hass, changes)) is not None and (
                    book_error := await async_test_login(self.hass, login)
                ):
                    errors["base"] = book_error
            if (
                not errors
                and (cd_login := carddav_from_options(changes)) is not None
                and (cd_error := await async_test_carddav(self.hass, cd_login))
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
                            {"value": PHONEBOOK_OFF, "label": "—"},
                            *(
                                {
                                    "value": e.entry_id,
                                    "label": f"{e.title} ({e.data.get('host', '')})",
                                }
                                for e in self.hass.config_entries.async_entries("fritz")
                                if e.data.get("password")
                            ),
                            {"value": PHONEBOOK_MANUAL, "label": "✏️ …"},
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
                }
            )
        phones = phone_targets(self.hass)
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
                        options=[{"value": p.service, "label": p.name} for p in phones],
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
            }
        )
        return self.async_show_form(step_id="push", data_schema=schema)

    async def async_step_transcription(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Speech-to-text for live captions and voice messages."""
        current = {**self.config_entry.data, **self.config_entry.options}
        if user_input is not None:
            return self._save(
                {
                    CONF_CALL_TRANSCRIPTION: user_input[CONF_CALL_TRANSCRIPTION],
                    CONF_STT_ENGINE: user_input.get(CONF_STT_ENGINE) or "",
                    CONF_STT_LANGUAGE: str(
                        user_input.get(CONF_STT_LANGUAGE) or ""
                    ).strip(),
                    CONF_VOICE_AUTO_TRANSCRIBE: user_input[CONF_VOICE_AUTO_TRANSCRIBE],
                    CONF_SAVE_TRANSCRIPTS: user_input[CONF_SAVE_TRANSCRIPTS],
                }
            )
        from .transcription import Transcriber

        probe = Transcriber(self.hass)
        probe.update_options(current)
        info = probe.info()
        engine = current.get(CONF_STT_ENGINE) or None
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_CALL_TRANSCRIPTION,
                    default=current.get(
                        CONF_CALL_TRANSCRIPTION, CALL_TRANSCRIPTION_HA
                    ),
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=CALL_TRANSCRIPTION_MODES,
                        translation_key="call_transcription",
                        mode=SelectSelectorMode.LIST,
                    )
                ),
                vol.Optional(
                    CONF_STT_ENGINE,
                    description={"suggested_value": engine},
                ): EntitySelector(EntitySelectorConfig(domain="stt")),
                vol.Optional(
                    CONF_STT_LANGUAGE,
                    default=current.get(CONF_STT_LANGUAGE, ""),
                ): str,
                vol.Required(
                    CONF_VOICE_AUTO_TRANSCRIBE,
                    default=current.get(CONF_VOICE_AUTO_TRANSCRIBE, True),
                ): bool,
                vol.Required(
                    CONF_SAVE_TRANSCRIPTS,
                    default=current.get(CONF_SAVE_TRANSCRIPTS, True),
                ): bool,
            }
        )
        return self.async_show_form(
            step_id="transcription",
            data_schema=schema,
            description_placeholders={
                "engine": info.get("engine_name") or info.get("engine") or "–",
                "language": info.get("language") or "–",
                "status": "✅" if info["available"] else "⚠️",
            },
        )

    async def async_step_ai(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """AI assistant for summaries and protocol actions (D6b, v2.61.7)."""
        current = {**self.config_entry.data, **self.config_entry.options}
        choices = _transcript_agent_choices(self.hass)
        brainstorm_available = brainstorm_bridge.available(self.hass)
        auto_key = brainstorm_bridge.CONF_BRAINSTORM_AUTO
        errors: dict[str, str] = {}
        if user_input is not None:
            agent = user_input.get(CONF_CONVERSATION_AGENT) or ""
            auto = bool(user_input.get(auto_key))
            if (agent or user_input[CONF_AI_SUMMARY_ENABLED] or auto) and (
                agent not in choices
            ):
                errors[CONF_CONVERSATION_AGENT] = "ai_analysis_agent_required"
            if auto and not brainstorm_available:
                errors["base"] = "brainstorm_required"
            elif auto and not brainstorm_bridge.privacy_enabled(self.hass):
                errors[auto_key] = "brainstorm_privacy_required"
            if errors:
                current = {**current, **user_input}
            else:
                return self._save(
                    {
                        **user_input,
                        auto_key: auto,
                        CONF_CONVERSATION_AGENT: agent,
                        CONF_AI_PROMPT: (
                            user_input.get(CONF_AI_PROMPT) or DEFAULT_AI_PROMPT
                        ),
                    }
                )
        schema = vol.Schema(
            {
                **_transcript_agent_field(
                    CONF_CONVERSATION_AGENT,
                    current.get(CONF_CONVERSATION_AGENT) or "",
                    choices,
                ),
                vol.Required(
                    CONF_AI_SUMMARY_ENABLED,
                    default=current.get(CONF_AI_SUMMARY_ENABLED, False),
                ): bool,
                **(
                    {vol.Required(auto_key, default=current.get(auto_key, False)): bool}
                    if brainstorm_available and choices
                    else {}
                ),
                vol.Optional(
                    CONF_AI_PROMPT,
                    default=current.get(CONF_AI_PROMPT, DEFAULT_AI_PROMPT),
                ): TextSelector(TextSelectorConfig(multiline=True)),
            }
        )
        return self.async_show_form(step_id="ai", data_schema=schema, errors=errors)

    async def async_step_weekly_review(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Configure the opt-in review of saved call transcripts."""
        current = {**self.config_entry.data, **self.config_entry.options}
        choices = _transcript_agent_choices(self.hass)
        errors: dict[str, str] = {}
        if user_input is not None:
            agent = user_input.get(CONF_WEEKLY_REVIEW_AGENT) or ""
            if (agent or user_input[CONF_WEEKLY_REVIEW_ENABLED]) and agent not in choices:
                errors[CONF_WEEKLY_REVIEW_AGENT] = "weekly_review_agent_required"
                current = user_input
            else:
                return self._save({**user_input, CONF_WEEKLY_REVIEW_AGENT: agent})

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_WEEKLY_REVIEW_ENABLED,
                    default=current.get(CONF_WEEKLY_REVIEW_ENABLED, False),
                ): bool,
                vol.Required(
                    CONF_WEEKLY_REVIEW_DAY,
                    default=current.get(CONF_WEEKLY_REVIEW_DAY, DEFAULT_REVIEW_DAY),
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=list(WEEKDAYS), translation_key="weekly_review_day"
                    )
                ),
                vol.Required(
                    CONF_WEEKLY_REVIEW_TIME,
                    default=current.get(CONF_WEEKLY_REVIEW_TIME, DEFAULT_REVIEW_TIME),
                ): TimeSelector(),
                **_transcript_agent_field(
                    CONF_WEEKLY_REVIEW_AGENT,
                    current.get(CONF_WEEKLY_REVIEW_AGENT) or "",
                    choices,
                ),
            }
        )
        return self.async_show_form(
            step_id="weekly_review", data_schema=schema, errors=errors
        )

    async def async_step_statistics(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Call log in Home Assistant and the statistics tab (v2.22.0)."""
        current = {**self.config_entry.data, **self.config_entry.options}
        if user_input is not None:
            if user_input.get(CONF_CALL_LOG_CLEAR):
                runtime_data = self._runtime_data()
                manager = (
                    runtime_data.session_manager
                    if runtime_data is not None
                    else self.hass.data.get(DOMAIN, {}).get("session_manager")
                )
                if manager is not None:
                    await manager.call_log.async_clear()
                hub = (
                    runtime_data.messenger_hub
                    if runtime_data is not None
                    else self.hass.data.get(DOMAIN, {}).get("messenger_hub")
                )
                if hub is not None:
                    await hub.stats.async_clear()
            return self._save(
                {
                    CONF_CALL_LOG_ENABLED: user_input[CONF_CALL_LOG_ENABLED],
                    CONF_CALL_LOG_DAYS: int(user_input[CONF_CALL_LOG_DAYS]),
                    CONF_CALL_LOG_VISIBILITY: user_input[CONF_CALL_LOG_VISIBILITY],
                    CONF_MESSAGE_STATS_ENABLED: user_input.get(
                        CONF_MESSAGE_STATS_ENABLED, False
                    ),
                    CONF_STATS_SENSORS: user_input.get(CONF_STATS_SENSORS, False),
                }
            )
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_CALL_LOG_ENABLED,
                    default=current.get(CONF_CALL_LOG_ENABLED, True),
                ): bool,
                vol.Required(
                    CONF_CALL_LOG_DAYS,
                    default=int(current.get(CONF_CALL_LOG_DAYS, DEFAULT_CALL_LOG_DAYS)),
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=0,
                        max=3650,
                        step=1,
                        mode=NumberSelectorMode.BOX,
                        unit_of_measurement="d",
                    )
                ),
                vol.Required(
                    CONF_CALL_LOG_VISIBILITY,
                    default=current.get(CONF_CALL_LOG_VISIBILITY, "own"),
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=CALL_LOG_VISIBILITIES,
                        translation_key="call_log_visibility",
                        mode=SelectSelectorMode.LIST,
                    )
                ),
                vol.Required(
                    CONF_MESSAGE_STATS_ENABLED,
                    default=current.get(CONF_MESSAGE_STATS_ENABLED, False),
                ): bool,
                vol.Required(
                    CONF_STATS_SENSORS,
                    default=current.get(CONF_STATS_SENSORS, False),
                ): bool,
                vol.Optional(CONF_CALL_LOG_CLEAR, default=False): bool,
            }
        )
        return self.async_show_form(step_id="statistics", data_schema=schema)

    async def async_step_privacy(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """GDPR privacy & retention controls (v2.35.3)."""
        current = {**self.config_entry.data, **self.config_entry.options}
        if user_input is not None:
            runtime_data = self._runtime_data()
            manager = (
                runtime_data.session_manager
                if runtime_data is not None
                else self.hass.data.get(DOMAIN, {}).get("session_manager")
            )
            if manager is not None:
                if user_input.get("clear_snapshots_now"):
                    await manager.async_clear_snapshots()
                if user_input.get("clear_transcripts_now"):
                    await manager.async_clear_transcripts()
                if user_input.get("clear_archive_now"):
                    await manager.async_clear_archive()
                if user_input.get("clear_direct_chats_now"):
                    await manager.async_clear_direct_chats()
            return self._save(
                {
                    CONF_ICE_PRIVACY_MODE: user_input[CONF_ICE_PRIVACY_MODE],
                    CONF_AWAY_BEHAVIOR: user_input[CONF_AWAY_BEHAVIOR],
                    CONF_AUTO_SNAPSHOT_ON_CALL: bool(
                        user_input[CONF_AUTO_SNAPSHOT_ON_CALL]
                    ),
                    CONF_SNAPSHOT_RETENTION_DAYS: int(
                        user_input[CONF_SNAPSHOT_RETENTION_DAYS]
                    ),
                    CONF_TRANSCRIPT_RETENTION_DAYS: int(
                        user_input[CONF_TRANSCRIPT_RETENTION_DAYS]
                    ),
                    CONF_SUMMARY_SENSOR_PRIVACY: bool(
                        user_input[CONF_SUMMARY_SENSOR_PRIVACY]
                    ),
                    CONF_ANONYMIZE_NOTIFICATIONS: bool(
                        user_input[CONF_ANONYMIZE_NOTIFICATIONS]
                    ),
                    CONF_MESSENGER_READ_RECEIPTS: bool(
                        user_input[CONF_MESSENGER_READ_RECEIPTS]
                    ),
                    CONF_MESSENGER_SEND_TYPING: bool(
                        user_input[CONF_MESSENGER_SEND_TYPING]
                    ),
                    CONF_ARCHIVE_ENABLED: bool(user_input[CONF_ARCHIVE_ENABLED]),
                    CONF_ARCHIVE_RETENTION_DAYS: int(
                        user_input[CONF_ARCHIVE_RETENTION_DAYS]
                    ),
                    CONF_DIRECT_CHAT_HISTORY: bool(
                        user_input[CONF_DIRECT_CHAT_HISTORY]
                    ),
                    CONF_DIRECT_CHAT_E2EE_DEFAULT: bool(
                        user_input[CONF_DIRECT_CHAT_E2EE_DEFAULT]
                    ),
                    CONF_LINK_PREVIEW: bool(user_input[CONF_LINK_PREVIEW]),
                }
            )
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_ICE_PRIVACY_MODE,
                    default=current.get(CONF_ICE_PRIVACY_MODE, ICE_PRIVACY_NO_GOOGLE),
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=ICE_PRIVACY_MODES,
                        translation_key="ice_privacy_mode",
                        mode=SelectSelectorMode.LIST,
                    )
                ),
                vol.Required(
                    CONF_AWAY_BEHAVIOR,
                    default=current.get(CONF_AWAY_BEHAVIOR, AWAY_BEHAVIOR_RING),
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=AWAY_BEHAVIORS,
                        translation_key="away_behavior",
                        mode=SelectSelectorMode.LIST,
                    )
                ),
                vol.Required(
                    CONF_AUTO_SNAPSHOT_ON_CALL,
                    default=bool(current.get(CONF_AUTO_SNAPSHOT_ON_CALL, False)),
                ): bool,
                vol.Required(
                    CONF_SNAPSHOT_RETENTION_DAYS,
                    default=int(
                        current.get(
                            CONF_SNAPSHOT_RETENTION_DAYS,
                            DEFAULT_SNAPSHOT_RETENTION_DAYS,
                        )
                    ),
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=0,
                        max=3650,
                        step=1,
                        mode=NumberSelectorMode.BOX,
                        unit_of_measurement="d",
                    )
                ),
                vol.Required(
                    CONF_TRANSCRIPT_RETENTION_DAYS,
                    default=int(
                        current.get(
                            CONF_TRANSCRIPT_RETENTION_DAYS,
                            DEFAULT_TRANSCRIPT_RETENTION_DAYS,
                        )
                    ),
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=0,
                        max=3650,
                        step=1,
                        mode=NumberSelectorMode.BOX,
                        unit_of_measurement="d",
                    )
                ),
                vol.Required(
                    CONF_SUMMARY_SENSOR_PRIVACY,
                    default=bool(current.get(CONF_SUMMARY_SENSOR_PRIVACY, False)),
                ): bool,
                vol.Required(
                    CONF_ANONYMIZE_NOTIFICATIONS,
                    default=bool(current.get(CONF_ANONYMIZE_NOTIFICATIONS, False)),
                ): bool,
                vol.Required(
                    CONF_MESSENGER_READ_RECEIPTS,
                    default=bool(current.get(CONF_MESSENGER_READ_RECEIPTS, False)),
                ): bool,
                vol.Required(
                    CONF_MESSENGER_SEND_TYPING,
                    default=bool(current.get(CONF_MESSENGER_SEND_TYPING, False)),
                ): bool,
                vol.Required(
                    CONF_ARCHIVE_ENABLED,
                    default=bool(current.get(CONF_ARCHIVE_ENABLED, False)),
                ): bool,
                vol.Required(
                    CONF_ARCHIVE_RETENTION_DAYS,
                    default=int(
                        current.get(
                            CONF_ARCHIVE_RETENTION_DAYS,
                            DEFAULT_ARCHIVE_RETENTION_DAYS,
                        )
                    ),
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=0,
                        max=3650,
                        step=1,
                        mode=NumberSelectorMode.BOX,
                        unit_of_measurement="d",
                    )
                ),
                vol.Required(
                    CONF_DIRECT_CHAT_HISTORY,
                    default=bool(current.get(CONF_DIRECT_CHAT_HISTORY, True)),
                ): bool,
                vol.Required(
                    CONF_DIRECT_CHAT_E2EE_DEFAULT,
                    default=bool(current.get(CONF_DIRECT_CHAT_E2EE_DEFAULT, False)),
                ): bool,
                vol.Required(
                    CONF_LINK_PREVIEW,
                    default=bool(current.get(CONF_LINK_PREVIEW, True)),
                ): bool,
                vol.Optional("clear_snapshots_now", default=False): bool,
                vol.Optional("clear_transcripts_now", default=False): bool,
                vol.Optional("clear_archive_now", default=False): bool,
                vol.Optional("clear_direct_chats_now", default=False): bool,
            }
        )
        return self.async_show_form(step_id="privacy", data_schema=schema)

    async def async_step_telegram(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Telegram module: switch on/off and log in with the user's account."""
        errors: dict[str, str] = {}
        current = {**self.config_entry.data, **self.config_entry.options}

        if user_input is not None:
            if user_input.get("tg_logout"):
                await async_remove_session(self.hass)
                return self._save({CONF_MSG_TELEGRAM_ENABLED: False})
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
                self._tg_login = TelegramLogin(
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
    ) -> FlowResult:
        """WhatsApp module: linked device through the local WAHA gateway."""
        errors: dict[str, str] = {}
        current = {**self.config_entry.data, **self.config_entry.options}

        if user_input is not None:
            url = (
                str(user_input.get(CONF_WAHA_URL) or DEFAULT_WAHA_URL)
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
            if user_input.get("wa_logout"):
                try:
                    await WahaClient(self.hass, url, key).request(
                        "POST", f"/api/sessions/{DEFAULT_WAHA_SESSION}/logout"
                    )
                except MessengerError:
                    errors["base"] = "waha_cannot_connect"
                else:
                    return self._save({**changes, CONF_MSG_WHATSAPP_ENABLED: False})
            elif not changes[CONF_MSG_WHATSAPP_ENABLED]:
                return self._save(changes)
            elif not url.startswith(("http://", "https://")):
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
                    return self._save(changes)

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_MSG_WHATSAPP_ENABLED,
                    default=current.get(CONF_MSG_WHATSAPP_ENABLED, False),
                ): bool,
                vol.Optional(
                    CONF_WAHA_URL, default=current.get(CONF_WAHA_URL, DEFAULT_WAHA_URL)
                ): str,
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
            step_id="whatsapp", data_schema=schema, errors=errors
        )

    async def async_step_matrix(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Matrix module: log in with password or access token."""
        errors: dict[str, str] = {}
        current = {**self.config_entry.data, **self.config_entry.options}

        if user_input is not None:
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
                await async_remove_matrix_session(self.hass)
                return self._save({**changes, CONF_MSG_MATRIX_ENABLED: False})
            if not changes[CONF_MSG_MATRIX_ENABLED]:
                return self._save(changes)
            session = await async_load_matrix_session(self.hass)
            if session and not password and not token:
                # Already logged in: keep the stored token
                return self._save(changes)
            if not (homeserver or user.startswith("@")):
                errors[CONF_MATRIX_HOMESERVER] = "matrix_no_server"
            elif not token and not (user and password):
                errors["base"] = "matrix_missing_login"
            else:
                try:
                    new_session = await async_matrix_login(
                        self.hass, homeserver, user, password, token
                    )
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
                        # The new login replaces the old device on the server
                        await async_remove_matrix_session(self.hass)
                    await async_save_matrix_session(self.hass, new_session)
                    changes[CONF_MATRIX_USER] = new_session["user_id"] or user
                    return self._save(changes)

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

    async def async_step_discord(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Discord module: a bot of your own (v2.19.0)."""
        errors: dict[str, str] = {}
        current = {**self.config_entry.data, **self.config_entry.options}
        session = await async_load_discord_session(self.hass)

        if user_input is not None:
            enabled = bool(user_input[CONF_MSG_DISCORD_ENABLED])
            token = str(user_input.get("discord_token") or "").strip()
            if user_input.get("discord_forget"):
                await async_remove_discord_session(self.hass)
                return self._save({CONF_MSG_DISCORD_ENABLED: False})
            if not enabled:
                return self._save({CONF_MSG_DISCORD_ENABLED: False})
            if session and not token:
                return self._save({CONF_MSG_DISCORD_ENABLED: True})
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
                    return self._save({CONF_MSG_DISCORD_ENABLED: True})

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
    ) -> FlowResult:
        """Signal module: register a new number or link to a phone."""
        errors: dict[str, str] = {}
        current = {**self.config_entry.data, **self.config_entry.options}

        if user_input is not None:
            url = (
                str(user_input.get(CONF_SIGNAL_URL) or DEFAULT_SIGNAL_URL)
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
            if not changes[CONF_MSG_SIGNAL_ENABLED]:
                return self._save(changes)
            if not url.startswith(("http://", "https://")):
                errors[CONF_SIGNAL_URL] = "waha_invalid_url"
            elif number and not valid_phone(number):
                errors[CONF_SIGNAL_NUMBER] = "telegram_invalid_phone"
            elif action in ("register", "register_voice") and not number:
                errors[CONF_SIGNAL_NUMBER] = "signal_number_required"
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
                    if action == "link":
                        # The module shows the QR code in the Chats tab
                        return self._save({**changes, CONF_SIGNAL_NUMBER: ""})
                    if action in ("register", "register_voice"):
                        self._signal_input = {
                            **changes,
                            "use_voice": action == "register_voice",
                        }
                        return await self.async_step_signal_captcha()
                    if number and number not in accounts:
                        errors[CONF_SIGNAL_NUMBER] = "signal_not_registered"
                    else:
                        return self._save(changes)

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_MSG_SIGNAL_ENABLED,
                    default=current.get(CONF_MSG_SIGNAL_ENABLED, False),
                ): bool,
                vol.Optional(
                    CONF_SIGNAL_URL,
                    default=current.get(CONF_SIGNAL_URL, DEFAULT_SIGNAL_URL),
                ): str,
                vol.Optional(
                    CONF_SIGNAL_NUMBER, default=current.get(CONF_SIGNAL_NUMBER, "")
                ): str,
                vol.Required("signal_action", default="keep"): SelectSelector(
                    SelectSelectorConfig(
                        options=SIGNAL_ACTIONS,
                        mode=SelectSelectorMode.LIST,
                        translation_key="signal_action",
                    )
                ),
            }
        )
        return self.async_show_form(step_id="signal", data_schema=schema, errors=errors)

    async def async_step_signal_captcha(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Paste the captcha link and request the verification code."""
        errors: dict[str, str] = {}
        if user_input is not None:
            captcha = str(user_input.get("captcha") or "").strip()
            if not captcha.startswith("signalcaptcha://"):
                errors["captcha"] = "signal_captcha"
            else:
                client = SignalClient(self.hass, self._signal_input[CONF_SIGNAL_URL])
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
    ) -> FlowResult:
        """Enter the code from the SMS or call and set name and PIN."""
        errors: dict[str, str] = {}
        if user_input is not None:
            number = self._signal_input[CONF_SIGNAL_NUMBER]
            code = str(user_input.get("code") or "").replace("-", "").replace(" ", "")
            pin = str(user_input.get("pin") or "").strip()
            client = SignalClient(self.hass, self._signal_input[CONF_SIGNAL_URL])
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
                    try:
                        await client.set_profile_name(
                            number,
                            str(user_input.get("profile_name") or "Home Assistant"),
                        )
                        if pin:
                            await client.set_pin(number, pin)
                    except MessengerError as err:  # registered anyway; not fatal
                        _LOGGER.warning("Signal profile/PIN could not be set: %s", err)
                    changes = {
                        k: v for k, v in self._signal_input.items() if k != "use_voice"
                    }
                    return self._save(changes)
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

    async def async_step_telegram_code(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Enter the login code Telegram sent to the app."""
        errors: dict[str, str] = {}
        if user_input is not None and self._tg_login is not None:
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
    ) -> FlowResult:
        """Enter the two-step verification password."""
        errors: dict[str, str] = {}
        if user_input is not None and self._tg_login is not None:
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

    async def _async_finish_telegram(self) -> FlowResult:
        assert self._tg_login is not None
        await async_save_session(self.hass, self._tg_login.session_string())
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

    async def async_step_remote(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Calls, remote pairing and notification bridges."""
        errors: dict[str, str] = {}

        if user_input is not None:
            # Sections nest their fields; options stay flat (v2.61.10)
            flat: dict[str, Any] = {}
            for key, value in user_input.items():
                if isinstance(value, dict):
                    flat.update(value)
                else:
                    flat[key] = value
            remote_url = str(flat.get(CONF_REMOTE_URL) or "").strip()
            if remote_url:
                parsed = urlsplit(remote_url)
                if parsed.scheme not in ("http", "https") or not parsed.netloc:
                    errors[CONF_REMOTE_URL] = "remote_invalid_url"
            turn_server = str(flat.get(CONF_TURN_SERVER) or "").strip()
            if not errors and turn_server and not turn_server.startswith(
                ("turn:", "turns:")
            ):
                errors["base"] = "turn_invalid_server"
            if not errors:
                return self._save(flat)

        current_options = {**self.config_entry.data, **self.config_entry.options}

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
                    default=current_options.get(CONF_REMOTE_NAME, DEFAULT_REMOTE_NAME),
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
                                default=current_options.get(
                                    CONF_ROOM_NAME, "Kumpel (Raum)"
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
