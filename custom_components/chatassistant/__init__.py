"""ChatAssistant Custom Component."""

from __future__ import annotations

from datetime import datetime, timedelta
import logging
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url

# HA 2026.2 defines the class here, newer versions re-export it.
from homeassistant.components.http import StaticPathConfig  # type: ignore[attr-defined]
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryNotReady, HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from . import (
    websocket,
    websocket_away,
    websocket_bridge,
    websocket_messenger,
    websocket_stt,
    websocket_translation,
    websocket_xplora,
)
from .archived_chats import async_setup_archived_chats
from .away_reply import AwayReply, async_remove_away_reply
from .chat_background import ChatBackgroundView, background_store
from .const import (
    CALL_TRANSCRIPTION_AUTO,
    CARD_URL_BASE,
    CONF_AI_SUMMARY_ENABLED,
    CONF_ANONYMIZE_NOTIFICATIONS,
    CONF_ARCHIVE_ENABLED,
    CONF_ARCHIVE_RETENTION_DAYS,
    CONF_CALL_LOG_DAYS,
    CONF_CALL_TRANSCRIPTION,
    CONF_DOORBELL_PROFILES,
    CONF_MESSAGE_STATS_ENABLED,
    CONF_SIDEBAR_PANEL,
    CONF_USER_AREAS,
    DEFAULT_ARCHIVE_RETENTION_DAYS,
    DEFAULT_CALL_LOG_DAYS,
    DOMAIN,
    PUSH_ICONS_URL_BASE,
    PUSH_ICONS_VERSION,
)
from .dashboard_setup import async_sync_panel
from .door_view import DoorActionView, DoorPageView, DoorVoiceView
from .doorbell import migrate_legacy_doorbell
from .dream_post import async_setup_dream_post
from .dream_post_view import DreamPostUploadView, DreamPostView
from .family_alerts import FamilyAlerts
from .messenger import MessengerHub
from .messenger.bridge import FamilyBridge
from .messenger_action import async_update_contact_selector
from .once_text import OnceTexts
from .runtime_data import ChatAssistantConfigEntry, ChatAssistantRuntimeData
from .scheduled import ScheduledMessages
from .services import async_setup_services
from .session_manager import SessionManager
from .shared_entities import SharedEntities, sharing_store
from .snapshots import migrate_legacy_snapshots
from .starred import async_setup_starred_lifecycle
from .stt_bridge import STTBridge
from .texts import async_load_texts, home_text
from .transcription import Transcriber
from .translation import Translator
from .views import (
    ChatAssistantCallMediaUploadView,
    ChatAssistantCallMediaView,
    ChatAssistantMessengerMediaView,
    ChatAssistantMessengerUploadView,
    ChatAssistantPhoneSocketView,
    ChatAssistantRemoteSignalView,
    ChatAssistantRingtoneUploadView,
    ChatAssistantRingtoneView,
    ChatAssistantSnapshotView,
)
from .voice_messenger import async_setup_voice
from .weekly_review import WeeklyReview
from .ws.calls import refresh_screen_share_settings

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.empty_config_schema(DOMAIN)
PLATFORMS: list[Platform] = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.SWITCH,
    Platform.COVER,
    Platform.SELECT,
]


def _ensure_data(hass: HomeAssistant) -> None:
    """Create the shared manager, websocket commands and views once."""
    if DOMAIN in hass.data:
        return
    manager = SessionManager(hass)
    hub = MessengerHub(hass)
    OnceTexts(hass, hub)
    hass.data[DOMAIN] = {
        "session_manager": manager,
        "stt_bridge": STTBridge(hass),
        "messenger_hub": hub,
        "scheduled": ScheduledMessages(hass, hub),
        "transcriber": Transcriber(hass),
    }
    websocket.async_setup_websocket(hass)
    websocket_messenger.async_setup_messenger_websocket(hass)
    websocket_bridge.async_setup_bridge_websocket(hass)
    websocket_stt.async_setup_stt_websocket(hass)
    websocket_translation.async_setup_translation_websocket(hass)
    websocket_away.async_setup_away_websocket(hass)
    websocket_xplora.async_setup_xplora_websocket(hass)
    hass.http.register_view(ChatAssistantRemoteSignalView(hass, manager))
    hass.http.register_view(DoorPageView(hass, manager))
    hass.http.register_view(DoorActionView(manager))
    hass.http.register_view(DoorVoiceView(hass, manager))
    hass.http.register_view(ChatAssistantSnapshotView(hass))
    hass.http.register_view(ChatAssistantMessengerMediaView(hass))
    hass.http.register_view(ChatBackgroundView(hass))
    hass.http.register_view(ChatAssistantMessengerUploadView(hass))
    hass.http.register_view(ChatAssistantCallMediaUploadView(hass))
    hass.http.register_view(ChatAssistantCallMediaView(hass))
    hass.http.register_view(DreamPostUploadView(hass))
    hass.http.register_view(DreamPostView(hass))
    hass.http.register_view(ChatAssistantPhoneSocketView(hass, manager))
    hass.http.register_view(ChatAssistantRingtoneUploadView(hass))
    hass.http.register_view(ChatAssistantRingtoneView(hass))
    # Fire and forget: move snapshots from the public www folder once
    hass.async_add_executor_job(migrate_legacy_snapshots, hass)


async def _async_register_card(hass: HomeAssistant) -> None:
    """Serve the card from the integration folder and load it on every page.

    Marketplace installs and updates then ship the matching card without a
    manual dashboard resource; the version query busts the browser cache.
    """
    integration = await async_get_integration(hass, DOMAIN)
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(
                CARD_URL_BASE, str(Path(__file__).parent / "cards"), False
            ),
            StaticPathConfig(
                f"{PUSH_ICONS_URL_BASE}/{PUSH_ICONS_VERSION}",
                str(Path(__file__).parent / "push_icons"),
                False,
            ),
        ]
    )
    card_url = f"{CARD_URL_BASE}/chatassistant-card.js?v={integration.version}"
    add_extra_js_url(hass, card_url)
    hass.data[DOMAIN]["card_url"] = card_url
    # Partners and cards compare themselves with this version (v2.49.0)
    hass.data[DOMAIN]["session_manager"].version = str(integration.version or "")


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the ChatAssistant integration."""
    await async_load_texts(hass)
    _ensure_data(hass)
    async_setup_services(hass)
    await _async_register_card(hass)
    return True


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Keep the old defaults for entries created before v2.61.11 (D8)."""
    if entry.version > 1:
        return False
    if entry.minor_version < 2:
        options = dict(entry.options)
        # Before D8 an unset option meant: AI summary on, subtitles fall back
        # to the browser. New installs keep both at home; existing ones stay.
        options.setdefault(CONF_AI_SUMMARY_ENABLED, True)
        options.setdefault(CONF_CALL_TRANSCRIPTION, CALL_TRANSCRIPTION_AUTO)
        hass.config_entries.async_update_entry(entry, options=options, minor_version=2)
    return True


async def async_setup_entry(
    hass: HomeAssistant, entry: ChatAssistantConfigEntry
) -> bool:
    """Set up ChatAssistant from a config entry."""
    await async_load_texts(hass)
    _ensure_data(hass)

    manager: SessionManager = hass.data[DOMAIN]["session_manager"]
    hub: MessengerHub = hass.data[DOMAIN]["messenger_hub"]
    transcriber: Transcriber = hass.data[DOMAIN]["transcriber"]
    # Before any command can use the runtime data
    manager.babyphones.hold()
    manager.anonymize_notifications = bool(
        {**entry.data, **entry.options}.get(CONF_ANONYMIZE_NOTIFICATIONS, False)
    )
    await manager.access.async_update(
        {**entry.data, **entry.options}.get(CONF_USER_AREAS)
    )
    try:
        archived_chats = await async_setup_archived_chats(hass, entry)
    except (HomeAssistantError, OSError, ValueError) as err:
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN, translation_key="storage_not_ready"
        ) from err
    entry.runtime_data = ChatAssistantRuntimeData(
        session_manager=manager,
        stt_bridge=hass.data[DOMAIN]["stt_bridge"],
        messenger_hub=hub,
        scheduled=hass.data[DOMAIN]["scheduled"],
        transcriber=transcriber,
        card_url=hass.data[DOMAIN].get("card_url", ""),
        archived_chats=archived_chats,
    )

    @callback
    def release_archived_chats() -> None:
        # A failed setup keeps its runtime data until the next attempt has loaded
        entry.runtime_data.archived_chats = None

    # Runs before the store is flushed: the last one registered comes first
    entry.async_on_unload(release_archived_chats)
    options = {**entry.data, **entry.options}
    if CONF_DOORBELL_PROFILES not in options:
        migrated = migrate_legacy_doorbell(options, home_text(hass, "doorbell_name"))
        if migrated:
            options = {**options, CONF_DOORBELL_PROFILES: migrated}
            hass.config_entries.async_update_entry(
                entry, options={**entry.options, CONF_DOORBELL_PROFILES: migrated}
            )
    try:
        if not manager.phone.phonebook.loaded:
            await manager.phone.phonebook.async_load()
        manager.update_config(options)
        manager.resume_deadlines()
        await manager.call_log.async_load()
        await manager.door_signs.async_start()
        hub.stats.configure(
            bool(options.get(CONF_MESSAGE_STATS_ENABLED, False)),
            int(options.get(CONF_CALL_LOG_DAYS, DEFAULT_CALL_LOG_DAYS)),
        )
        hub.archive.configure(
            bool(options.get(CONF_ARCHIVE_ENABLED, False)),
            int(
                options.get(CONF_ARCHIVE_RETENTION_DAYS, DEFAULT_ARCHIVE_RETENTION_DAYS)
                or 0
            ),
        )
        await hub.stats.async_load()
        await async_setup_starred_lifecycle(
            hass,
            entry,
            int(
                options.get(CONF_ARCHIVE_RETENTION_DAYS, DEFAULT_ARCHIVE_RETENTION_DAYS)
                or 0
            ),
        )
        await async_setup_dream_post(hass, entry)
        await manager.async_setup_friends()
        sharing = SharedEntities(hass, entry)
        await sharing.async_load()
        alerts = entry.options.get("family_alerts", {})
        if alerts.get("send") or alerts.get("receive"):
            await FamilyAlerts(hass, entry).async_start()
        await manager.async_setup_quiet()
        await manager.async_setup_presence()
        await manager.async_setup_user_mutes()
        await hass.data[DOMAIN]["scheduled"].async_start()
        if hub.once_texts is not None:
            await hub.once_texts.async_start()
    except (HomeAssistantError, OSError, ValueError) as err:
        await _async_cleanup_entry_runtime(hass, entry)
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN, translation_key="storage_not_ready"
        ) from err

    try:
        entry.async_create_background_task(
            hass, manager.async_prune_privacy_files(), "chatassistant_privacy_prune"
        )
        transcriber.update_options(options)
        transcriber.async_start()
        translator = Translator(hass)
        translator.update_options(options)
        translator.async_start()
        entry.runtime_data.translator = translator
        try:
            await hass.data[DOMAIN]["messenger_hub"].async_start(options, entry=entry)
        except (HomeAssistantError, OSError, TimeoutError) as err:
            _LOGGER.warning("Messenger startup degraded; integration stays loaded: %s", err)
        away = AwayReply(hass, manager, hub)
        await away.async_start()
        entry.runtime_data.away_reply = away
        bridge = FamilyBridge(hass, hub)
        await bridge.async_load()
        bridge.async_start()
        entry.runtime_data.family_bridge = bridge

        # Forward entry setups to platforms
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
        await sharing.async_start()
        # Own sidebar page with the card, if chosen (v2.54.0)
        await async_sync_panel(
            hass, bool(options.get(CONF_SIDEBAR_PANEL)), hass.data[DOMAIN]["card_url"]
        )

        # Listen for options updates
        entry.async_on_unload(entry.add_update_listener(async_reload_entry))
        entry.async_on_unload(manager.access.async_listen())
        entry.async_on_unload(
            async_track_time_interval(
                hass, manager.call_log.prune_now, timedelta(hours=6)
            )
        )

        async def prune_privacy_files(now: datetime) -> None:
            await manager.async_prune_privacy_files(now)

        entry.async_on_unload(
            async_track_time_interval(hass, prune_privacy_files, timedelta(hours=6))
        )
        entry.async_on_unload(
            async_track_time_interval(
                hass, manager.door_signs.async_prune, timedelta(hours=6)
            )
        )
        entry.async_on_unload(
            async_track_time_interval(hass, hub.stats.prune_now, timedelta(hours=6))
        )

        review = WeeklyReview(hass, entry, manager.transcript_index)
        review.async_start()
        entry.runtime_data.weekly_review = review
        websocket_xplora.async_track_xplora_messages(hass, entry)
        if (voice := async_setup_voice(hass, options)) is not None:
            entry.async_on_unload(voice.async_stop)

        # Restore grants only once setup can no longer fail on storage reads.
        monitors = manager.babyphones
        monitors.configure(options.get("babyphone", {}))
        entry.async_on_unload(
            hass.bus.async_listen(
                "mobile_app_notification_action", monitors.push_action
            )
        )
        if monitors.frigate_mode == "trigger":
            entry.async_on_unload(
                async_track_state_change_event(
                    hass, [monitors.frigate_sensor], monitors.frigate_changed
                )
            )
    except Exception:
        await _async_cleanup_entry_runtime(hass, entry)
        raise
    async_update_contact_selector(hass, entry.options)
    return True


async def _async_stop_sharing(runtime: ChatAssistantRuntimeData) -> None:
    """Close both command paths even if a platform subsequently fails to unload."""
    if sharing := runtime.session_manager.remote.sharing:
        sharing.stop()
        await sharing.store.async_flush()


async def _async_cleanup_entry_runtime(
    hass: HomeAssistant, entry: ChatAssistantConfigEntry
) -> None:
    """Stop all background tasks, timers, and listeners of an entry."""
    runtime = getattr(entry, "runtime_data", None)
    if runtime is None:
        return
    async_update_contact_selector(hass, {})
    await _async_stop_sharing(runtime)
    if runtime.weekly_review is not None:
        runtime.weekly_review.async_stop()
        runtime.weekly_review = None
    if runtime.away_reply is not None:
        await runtime.away_reply.async_stop()
        runtime.away_reply = None
    if runtime.family_bridge is not None:
        runtime.family_bridge.async_stop()
        runtime.family_bridge = None
    runtime.transcriber.async_stop()
    if runtime.translator is not None:
        runtime.translator.async_stop()
        runtime.translator = None
    runtime.scheduled.async_stop()
    if runtime.messenger_hub.once_texts is not None:
        runtime.messenger_hub.once_texts.async_stop()
    await runtime.messenger_hub.async_stop()
    await runtime.session_manager.async_unload()
    await async_sync_panel(hass, False, "")


async def async_reload_entry(
    hass: HomeAssistant, entry: ChatAssistantConfigEntry
) -> None:
    """Reload ChatAssistant entry when options change."""
    if entry.runtime_data.messenger_hub.take_skip_reload():
        return
    manager = entry.runtime_data.session_manager
    manager.anonymize_notifications = bool(
        {**entry.data, **entry.options}.get(CONF_ANONYMIZE_NOTIFICATIONS, False)
    )
    # First, while running calls can still be ended properly
    await manager.access.async_update(entry.options.get(CONF_USER_AREAS))
    refresh_screen_share_settings(hass, manager)
    await hass.config_entries.async_reload(entry.entry_id)


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Delete sharing metadata, histories, automatic replies and chat backgrounds."""
    from .messenger.signal_cli import async_remove_history

    await sharing_store(hass, entry.entry_id).async_remove()
    await async_remove_history(hass)
    await async_remove_away_reply(hass)
    await background_store(hass).async_remove()


async def async_unload_entry(
    hass: HomeAssistant, entry: ChatAssistantConfigEntry
) -> bool:
    """Unload ChatAssistant config entry."""
    # Platform unload can block. Stop sends before yielding to it.
    once_texts = entry.runtime_data.messenger_hub.once_texts
    if once_texts is not None:
        once_texts.async_stop()
    await entry.runtime_data.messenger_hub.push.async_stop()
    for task in tuple(entry.runtime_data.messenger_hub.action_tasks):
        task.cancel()
    away = entry.runtime_data.away_reply
    if away is not None:
        entry.runtime_data.away_reply = None
        away.stop()
    await _async_stop_sharing(entry.runtime_data)
    if away is not None:
        await away.async_stop()
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        await _async_cleanup_entry_runtime(hass, entry)
    else:
        if once_texts is not None:
            await once_texts.async_start()
        if away is not None:
            await away.async_start()
            entry.runtime_data.away_reply = away
    return unload_ok
