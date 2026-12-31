"""Media player platform for ChatAssistant: sleep music of the baby monitor."""
from __future__ import annotations

from homeassistant.components.media_player import MediaPlayerEntity
from homeassistant.components.media_player.const import (
    MediaPlayerDeviceClass,
    MediaPlayerEntityFeature,
    MediaPlayerState,
    MediaType,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .babyphone_entity import BabyphoneMusicEntity
from .runtime_data import ChatAssistantConfigEntry
from .session_manager import SessionManager

# Commands reach the device in the nursery in the order they were given.
PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ChatAssistantConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the player for the sleep music."""
    manager: SessionManager = entry.runtime_data.session_manager
    async_add_entities([BabyphoneMusicPlayer(manager, entry.entry_id)])


class BabyphoneMusicPlayer(BabyphoneMusicEntity, MediaPlayerEntity):
    """The music that the device in the nursery plays."""

    _attr_translation_key = "babyphone_music"
    _attr_device_class = MediaPlayerDeviceClass.SPEAKER
    _attr_media_content_type = MediaType.MUSIC
    # Sleep music is quiet, the usual 10 % would be a jump.
    _attr_volume_step = 0.05
    # Titles of own music stay out of the database.
    _unrecorded_attributes = frozenset({"media_title"})

    def __init__(self, manager: SessionManager, entry_id: str) -> None:
        """Attach to the hub device."""
        super().__init__(manager, entry_id, "babyphone_music")

    @property
    def state(self) -> MediaPlayerState | None:
        """Return whether music is playing in the nursery."""
        if (music := self._music) is None:
            return None
        return MediaPlayerState.PLAYING if music["playing"] else MediaPlayerState.IDLE

    @property
    def supported_features(self) -> MediaPlayerEntityFeature:
        """Offer skipping only if there is more than one title."""
        features = (
            MediaPlayerEntityFeature.PLAY
            | MediaPlayerEntityFeature.STOP
            | MediaPlayerEntityFeature.VOLUME_SET
            | MediaPlayerEntityFeature.VOLUME_STEP
        )
        if (music := self._music) and music.get("skip"):
            features |= (
                MediaPlayerEntityFeature.NEXT_TRACK
                | MediaPlayerEntityFeature.PREVIOUS_TRACK
            )
        return features

    @property
    def media_title(self) -> str | None:
        """Return the title as the device in the nursery shows it."""
        return (self._music or {}).get("title") or None

    @property
    def volume_level(self) -> float | None:
        """Return the volume set on the device in the nursery."""
        music = self._music
        return music["volume"] / 100 if music else None

    async def async_media_play(self) -> None:
        """Start the music."""
        self._command("play")

    async def async_media_stop(self) -> None:
        """Stop the music."""
        self._command("stop")

    async def async_media_next_track(self) -> None:
        """Play the next title."""
        self._command("next")

    async def async_media_previous_track(self) -> None:
        """Play the previous title."""
        self._command("previous")

    async def async_set_volume_level(self, volume: float) -> None:
        """Set the volume within the limits chosen in the nursery."""
        self._command("volume", volume=round(volume * 100))
