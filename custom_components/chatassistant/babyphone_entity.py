"""Shared base of the entities that control the sleep music in the nursery."""
from __future__ import annotations

from typing import Any

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .access import BABYPHONE
from .babyphone import SIGNAL_MONITOR
from .const import DOMAIN, SIGNAL_BABY_MUSIC
from .entity import ChatAssistantEntity


class BabyphoneMusicEntity(ChatAssistantEntity):
    """Follow the running baby monitor and pass commands on to its device.

    Off by default: whoever may use the entity can control the nursery, also
    without being one of the parents chosen there.
    """

    # Playback controls are primary actions on the hub.
    _attr_entity_category = None
    _attr_entity_registry_enabled_default = False
    _attr_should_poll = False

    @property
    def _music(self) -> dict[str, Any] | None:
        """What the device in the nursery reported last, only while it is there."""
        monitors = self._manager.babyphones
        source = monitors.music_source()
        return monitors.sessions[source].music_state if source is not None else None

    @property
    def available(self) -> bool:
        """Return whether a baby monitor with sleep music is running."""
        return self._music is not None

    def _command(self, command: str, volume: int | None = None) -> None:
        """Send a command for the user who called the action."""
        user_id = self._context.user_id if self._context else None
        self._manager.access.require(user_id, BABYPHONE)
        if not self._manager.babyphones.control_music(command, volume):
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="babyphone_music_unavailable"
            )

    async def async_added_to_hass(self) -> None:
        """Follow the music and the start and end of baby monitors."""
        for signal in (SIGNAL_BABY_MUSIC, SIGNAL_MONITOR):
            self.async_on_remove(
                async_dispatcher_connect(self.hass, signal, self.async_write_ha_state)
            )
