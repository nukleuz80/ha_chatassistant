from __future__ import annotations

import asyncio
import logging
from time import monotonic
from typing import TYPE_CHECKING, Any

from homeassistant.components import persistent_notification
from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util import dt as dt_util

from .announce import async_announce
from .const import DOMAIN
from .friends import Friend
from .notify_channels import xplora_phone_registrations

if TYPE_CHECKING:
    from .runtime_data import ChatAssistantConfigEntry

ALERTS = ("help", "smoke")
_COOLDOWN = 30
_PREFIX = f"component.{DOMAIN}.common.family_"
_LOGGER = logging.getLogger(__name__)


def critical_push_data() -> dict[str, Any]:
    """Companion critical sound on iOS and alarm channel on Android."""
    return {
        "push": {
            "sound": {"name": "default", "critical": 1, "volume": 1.0},
            "interruption-level": "critical",
        },
        "channel": "alarm_stream",
        "priority": "high",
        "ttl": 0,
    }


def shared_friend(friend: Friend | None) -> bool:
    """Only household HA connections can carry household alerts."""
    return bool(friend and friend.kind == "ha" and friend.owner is None)


class FamilyAlerts:
    """One explicitly selected household, with independent send/receive consent."""

    def __init__(self, hass: HomeAssistant, entry: ChatAssistantConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.manager = entry.runtime_data.session_manager
        self.settings = entry.options["family_alerts"]
        self.last: dict[tuple[str, str], float] = {}
        self.texts: dict[str, str] = {}

    async def async_start(self) -> None:
        """Attach only the configured sensors for the lifetime of this entry."""
        self.texts = await async_get_translations(
            self.hass, self.hass.config.language, "common", [DOMAIN]
        )
        self.manager.remote.family_alerts = self
        self.entry.async_on_unload(self._stop)
        if self.settings.get("send"):
            sensors = [self.settings[k] for k in ALERTS if self.settings.get(k)]
            if sensors:
                self.entry.async_on_unload(
                    async_track_state_change_event(self.hass, sensors, self._changed)
                )

    @callback
    def _stop(self) -> None:
        self.manager.remote.family_alerts = None

    def _allow(self, direction: str, kind: str) -> bool:
        """Bound repeated events independently for each alarm and direction."""
        key = (direction, kind)
        now = monotonic()
        if key in self.last and now - self.last[key] < _COOLDOWN:
            return False
        self.last[key] = now
        return True

    def _notify(self, kind: str) -> None:
        persistent_notification.async_create(
            self.hass,
            self.texts[_PREFIX + kind],
            title=self.texts[_PREFIX + "title"],
            notification_id=f"chatassistant_family_{kind}",
        )

    async def _push(self, service: str, message: str) -> None:
        """Address one verified Companion App directly, keeping names off the bus."""
        targets = xplora_phone_registrations(self.hass, [service])
        if not targets:
            _LOGGER.warning("Family alert phone unavailable or ambiguous")
            return
        try:
            async with asyncio.timeout(10):
                await self.hass.data["mobile_app"]["notify"].async_send_message(
                    message,
                    title=self.texts[_PREFIX + "title"],
                    target=list(targets),
                    data=critical_push_data(),
                )
        except Exception as err:  # noqa: BLE001 - providers may echo the message
            _LOGGER.warning("Family alert push failed (%s)", type(err).__name__)

    def _notify_loud(self, friend: Friend, kind: str) -> None:
        """Dispatch independently so one slow phone cannot delay other alarms."""
        phones = self.settings.get("phones", [])
        if phones:
            message = self.texts[_PREFIX + "push_" + kind].format(
                household=(
                    self.texts[_PREFIX + "anonymous"]
                    if self.manager.anonymize_notifications
                    else friend.name
                ),
                time=dt_util.now().strftime("%H:%M"),
            )
            for service in dict.fromkeys(phones):
                self.entry.async_create_task(
                    self.hass, self._push(service, message), "chatassistant_family_push"
                )
        if self.settings.get("announce") and self.manager.announce_echos:
            # Alarms bypass the call schedule. Only speak the local, generic text.
            self.entry.async_create_task(
                self.hass,
                async_announce(
                    self.hass,
                    self.manager.announce_echos,
                    self.texts[_PREFIX + kind],
                    private_message=True,
                ),
                "chatassistant_family_announce",
            )

    @callback
    def _changed(self, event: Event[EventStateChangedData]) -> None:
        old = event.data["old_state"]
        new = event.data["new_state"]
        if not old or not new or old.state != STATE_OFF or new.state != STATE_ON:
            return
        for kind in ALERTS:
            if self.settings.get(kind) == new.entity_id and self._allow("send", kind):
                self.entry.async_create_task(
                    self.hass, self._send(kind), "chatassistant_family_alert"
                )

    async def _send(self, kind: str) -> None:
        if self.manager.remote.family_alerts is not self:
            return
        friend = self.manager.friends.friends.get(self.settings["friend"])
        if friend is not None and shared_friend(friend):
            # Bind to this friendship even if another user saved the same URL.
            result = await self.manager.remote._async_post_remote(
                friend.url,
                friend.secret,
                "family_alert",
                {"kind": kind},
                timeout=12,
                queueable=False,
                quiet=True,
            )
            if isinstance(result, dict) and result.get("status") == "received":
                return
        self._notify("failed")

    @callback
    def receive(self, friend: Friend | None, kind: object) -> dict[str, str]:
        """Accept only a known event code from the selected authenticated friend."""
        if (
            not self.settings.get("receive")
            or friend is None
            or not shared_friend(friend)
            or self.manager.friends.friends.get(self.settings["friend"]) is not friend
            or not isinstance(kind, str)
            or kind not in ALERTS
        ):
            return {"error": "unsupported_action"}
        if self._allow("receive", kind):
            self._notify(kind)
            if self.settings.get("loud", True):
                self._notify_loud(friend, kind)
        return {"status": "received"}
