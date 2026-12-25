"""Options flow steps for transcription, AI summary, weekly review, statistics, and privacy."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any, cast

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.config_entries import ConfigFlowResult
from homeassistant.helpers import entity_registry as er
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

from .. import brainstorm_bridge
from ..const import (
    AWAY_BEHAVIOR_RING,
    AWAY_BEHAVIORS,
    CALL_LOG_VISIBILITIES,
    CALL_TRANSCRIPTION_HA,
    CALL_TRANSCRIPTION_MODES,
    CONF_AI_PROMPT,
    CONF_AI_SUMMARY_ENABLED,
    CONF_AI_VOCABULARY,
    CONF_ANONYMIZE_NOTIFICATIONS,
    CONF_ARCHIVE_ENABLED,
    CONF_ARCHIVE_RETENTION_DAYS,
    CONF_AUTO_SNAPSHOT_ON_CALL,
    CONF_AWAY_BEHAVIOR,
    CONF_CALL_LOG_CLEAR,
    CONF_CALL_LOG_DAYS,
    CONF_CALL_LOG_ENABLED,
    CONF_CALL_LOG_VISIBILITY,
    CONF_CALL_TRANSCRIPTION,
    CONF_CONVERSATION_AGENT,
    CONF_DIRECT_CHAT_E2EE_DEFAULT,
    CONF_DIRECT_CHAT_HISTORY,
    CONF_ICE_PRIVACY_MODE,
    CONF_LINK_PREVIEW,
    CONF_MESSAGE_STATS_ENABLED,
    CONF_MESSENGER_READ_RECEIPTS,
    CONF_MESSENGER_SEND_TYPING,
    CONF_SAVE_TRANSCRIPTS,
    CONF_SNAPSHOT_RETENTION_DAYS,
    CONF_STATS_SENSORS,
    CONF_STT_ENGINE,
    CONF_STT_LANGUAGE,
    CONF_SUMMARY_SENSOR_PRIVACY,
    CONF_TRANSCRIPT_RETENTION_DAYS,
    CONF_TRANSLATION_AGENT,
    CONF_TRANSLATION_AUTO,
    CONF_TRANSLATION_LANGUAGE,
    CONF_VOICE_AUTO_TRANSCRIBE,
    DEFAULT_ARCHIVE_RETENTION_DAYS,
    DEFAULT_CALL_LOG_DAYS,
    DEFAULT_SNAPSHOT_RETENTION_DAYS,
    DEFAULT_TRANSCRIPT_RETENTION_DAYS,
    DOMAIN,
    ICE_PRIVACY_MODES,
    ICE_PRIVACY_NO_GOOGLE,
)
from ..texts import preset
from ..vocabulary import MAX_TERM_LENGTH, MAX_TERMS, clean_terms, terms_fit
from ..weekly_review import (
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



from .. import config_flow as _cf
from .common import _OptionsBase, _transcript_agent_field


def _stt_location(platform: str | None) -> str:
    """Classify the integration, never a user-editable name or entity ID."""
    if platform in {"wyoming", "vosk", "speech_to_phrase"}:
        return "local"
    if platform in {
        "cloud",
        "elevenlabs",
        "google",
        "google_cloud",
        "google_generative_ai_conversation",
        "openai",
        "openai_conversation",
    }:
        return "cloud"
    return "unknown"


class TranscriptionOptionsMixin(_OptionsBase):
    """Options flow steps for transcription, AI summary, weekly review, statistics, and privacy."""

    async def async_step_transcription(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Speech-to-text for live captions and voice messages."""
        current = {**self.config_entry.data, **self.config_entry.options}
        if user_input is not None:
            self._read_form(user_input)
            selected = user_input.get(CONF_STT_ENGINE) or ""
            return self._save(
                {
                    CONF_CALL_TRANSCRIPTION: user_input[CONF_CALL_TRANSCRIPTION],
                    CONF_STT_ENGINE: "" if selected == "auto" else selected,
                    CONF_STT_LANGUAGE: str(
                        user_input.get(CONF_STT_LANGUAGE) or ""
                    ).strip(),
                    CONF_VOICE_AUTO_TRANSCRIBE: user_input[CONF_VOICE_AUTO_TRANSCRIBE],
                    CONF_SAVE_TRANSCRIPTS: user_input[CONF_SAVE_TRANSCRIPTS],
                    CONF_TRANSLATION_AGENT: str(
                        user_input.get(CONF_TRANSLATION_AGENT) or ""
                    ),
                    CONF_TRANSLATION_LANGUAGE: str(
                        user_input.get(CONF_TRANSLATION_LANGUAGE) or ""
                    ).strip().lower(),
                    CONF_TRANSLATION_AUTO: user_input[CONF_TRANSLATION_AUTO],
                }
            )
        from ..transcription import Transcriber

        probe = Transcriber(self.hass)
        probe.update_options(current)
        info = probe.info()
        engine = current.get(CONF_STT_ENGINE) or "auto"
        strings = await async_get_translations(
            self.hass,
            cast(str, self.context.get("language") or self.hass.config.language),
            "common",
            [DOMAIN],
        )
        prefix = f"component.{DOMAIN}.common.stt_"
        registry = er.async_get(self.hass)

        def label(entity_id: str, name: str) -> str:
            entry = registry.async_get(entity_id)
            location = _stt_location(entry.platform if entry else entity_id)
            return f"{name} ({strings[prefix + location]})"

        choices = [SelectOptionDict(value="auto", label=strings[prefix + "auto"])]
        names = {
            state.entity_id: state.name for state in self.hass.states.async_all("stt")
        }
        # Never silently replace a missing local engine with a cloud default.
        if engine != "auto":
            names.setdefault(engine, engine)
        for entity_id, name in sorted(names.items()):
            choices.append(
                SelectOptionDict(value=entity_id, label=label(entity_id, name))
            )
        active = info.get("engine")
        active_label = (
            label(active, info.get("engine_name") or active) if active else "–"
        )
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_CALL_TRANSCRIPTION,
                    default=current.get(CONF_CALL_TRANSCRIPTION, CALL_TRANSCRIPTION_HA),
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=CALL_TRANSCRIPTION_MODES,
                        translation_key="call_transcription",
                        mode=SelectSelectorMode.LIST,
                    )
                ),
                vol.Optional(CONF_STT_ENGINE, default=engine): SelectSelector(
                    SelectSelectorConfig(
                        options=choices, mode=SelectSelectorMode.DROPDOWN
                    )
                ),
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
                vol.Optional(
                    CONF_TRANSLATION_AGENT,
                    description={
                        "suggested_value": current.get(CONF_TRANSLATION_AGENT) or None
                    },
                ): EntitySelector(EntitySelectorConfig(domain="ai_task")),
                vol.Optional(
                    CONF_TRANSLATION_LANGUAGE,
                    default=current.get(CONF_TRANSLATION_LANGUAGE, ""),
                ): vol.All(str, vol.Match(r"^([A-Za-z]{2,3})?$")),
                vol.Required(
                    CONF_TRANSLATION_AUTO,
                    default=current.get(CONF_TRANSLATION_AUTO, True),
                ): bool,
            }
        )
        return self.async_show_form(
            step_id="transcription",
            data_schema=schema,
            description_placeholders={
                "engine": active_label,
                "language": info.get("language") or "–",
                "status": "✅" if info["available"] else "⚠️",
            },
        )

    async def async_step_ai(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """AI assistant for summaries and protocol actions (D6b, v2.61.7)."""
        current = {**self.config_entry.data, **self.config_entry.options}
        choices = _cf._transcript_agent_choices(self.hass)
        brainstorm_available = brainstorm_bridge.available(self.hass)
        auto_key = brainstorm_bridge.CONF_BRAINSTORM_AUTO
        errors: dict[str, str] = {}
        if user_input is not None:
            self._read_form(user_input)
            agent = user_input.get(CONF_CONVERSATION_AGENT) or ""
            auto = bool(user_input.get(auto_key))
            # A cleared field is missing from the form, which means no terms
            terms = clean_terms(user_input.get(CONF_AI_VOCABULARY))
            user_input[CONF_AI_VOCABULARY] = terms
            if not terms_fit(terms):
                errors[CONF_AI_VOCABULARY] = "ai_vocabulary_too_long"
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
                        CONF_AI_PROMPT: preset(
                            self.hass,
                            "default_ai_prompt",
                            user_input.get(CONF_AI_PROMPT),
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
                    default=preset(
                        self.hass, "default_ai_prompt", current.get(CONF_AI_PROMPT)
                    ),
                ): TextSelector(TextSelectorConfig(multiline=True)),
                vol.Optional(
                    CONF_AI_VOCABULARY,
                    description={
                        "suggested_value": clean_terms(current.get(CONF_AI_VOCABULARY))
                    },
                ): TextSelector(TextSelectorConfig(multiple=True)),
            }
        )
        return self.async_show_form(
            step_id="ai",
            data_schema=schema,
            errors=errors,
            description_placeholders={
                "max_terms": str(MAX_TERMS),
                "max_length": str(MAX_TERM_LENGTH),
            },
        )

    async def async_step_weekly_review(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Configure the opt-in review of saved call transcripts."""
        current = {**self.config_entry.data, **self.config_entry.options}
        choices = _cf._transcript_agent_choices(self.hass)
        errors: dict[str, str] = {}
        if user_input is not None:
            self._read_form(user_input)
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
    ) -> ConfigFlowResult:
        """Call log in Home Assistant and the statistics tab (v2.22.0)."""
        current = {**self.config_entry.data, **self.config_entry.options}
        if user_input is not None:
            self._read_form(user_input)
            if user_input.get(CONF_CALL_LOG_CLEAR):
                runtime_data = self._runtime_data()
                manager = (
                    runtime_data.session_manager
                    if runtime_data is not None
                    else self.hass.data.get(DOMAIN, {}).get("session_manager")
                )
                if manager is not None:
                    await manager.call_log.async_clear()
                    await manager.babyphones.clear_statistics()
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
    ) -> ConfigFlowResult:
        """GDPR privacy & retention controls (v2.35.3)."""
        current = {**self.config_entry.data, **self.config_entry.options}
        if user_input is not None:
            self._read_form(user_input)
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

