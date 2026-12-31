"""Telegram, WhatsApp and Signal notifications of the session manager."""
from __future__ import annotations

import logging
import time
from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.util import slugify

from .const import DOOR_BUTTON
from .texts import home_text

_LOGGER = logging.getLogger(__name__)

CONF_XPLORA_NOTIFY = "xplora_notify"
CONF_XPLORA_NOTIFY_TARGETS = "xplora_notify_targets"


@callback
def xplora_phone_registrations(
    hass: HomeAssistant, services: list[str]
) -> dict[str, ConfigEntry]:
    """Resolve unambiguous Companion App service names to their registrations."""
    mobile_app = hass.data.get("mobile_app", {})
    registrations = mobile_app.get("config_entries", {})
    targets = getattr(mobile_app.get("notify"), "registered_targets", {})
    selected = {}
    for service in services:
        webhook = targets.get(service)
        matches = [
            key
            for key, entry in registrations.items()
            if (name := entry.data.get("device_name"))
            and f"mobile_app_{slugify(name)}" == service
        ]
        if webhook and matches == [webhook]:
            selected[webhook] = registrations[webhook]
    return selected


async def async_send_xplora_push(
    hass: HomeAssistant,
    webhook: str,
    registration: ConfigEntry,
    message: str,
    data: dict[str, Any],
) -> bool:
    """Send directly to the verified phone, avoiding a changing service alias."""
    mobile_app = hass.data.get("mobile_app", {})
    if mobile_app.get("config_entries", {}).get(webhook) is not registration:
        return False
    notifier = mobile_app.get("notify")
    if notifier is None:
        return False
    try:
        await notifier.async_send_message(message, target=[webhook], data=data)
    except Exception:  # noqa: BLE001 - provider errors can include message content
        _LOGGER.warning("Could not send an Xplora notification to the Companion App")
        return False
    return True


if TYPE_CHECKING:
    from homeassistant.core import CALLBACK_TYPE

    from .doorbell import DoorbellManager
    from .models import CallSession, StationInfo

    class _NotifyBase:
        """SessionManager state and operations needed by NotifyChannelsMixin."""

        hass: HomeAssistant
        _stations: dict[str, StationInfo]
        _sessions: dict[str, CallSession]
        doorbells: DoorbellManager
        _telegram_unsub: list[CALLBACK_TYPE]
        _whatsapp_unsub: list[CALLBACK_TYPE]
        _signal_unsub: list[CALLBACK_TYPE]
        _generic_msg_unsub: CALLBACK_TYPE | None
        telegram_enabled: bool
        telegram_chat_id: str
        telegram_send_snapshot: bool
        whatsapp_enabled: bool
        whatsapp_notify_service: str
        whatsapp_recipient: str
        whatsapp_send_snapshot: bool
        signal_enabled: bool
        signal_notify_service: str
        signal_recipient: str
        signal_send_snapshot: bool

        def send_to_station(
            self, station_id: str, event_data: dict[str, Any]
        ) -> bool: ...
        def end_call(self, client_id: str, reason: str = "hangup") -> None: ...
else:
    _NotifyBase = object


class NotifyChannelsMixin(_NotifyBase):
    """Incoming replies and outgoing notifications over notify services; part of SessionManager."""

    def _setup_telegram_listeners(self) -> None:
        """Manage Home Assistant event subscriptions for incoming Telegram events."""
        for unsub in self._telegram_unsub:
            try:
                unsub()
            except ValueError:
                # Listener was already removed
                pass
        self._telegram_unsub.clear()

        if self.telegram_enabled:
            self._telegram_unsub.append(
                self.hass.bus.async_listen("telegram_text", self._async_handle_telegram_text)
            )
            self._telegram_unsub.append(
                self.hass.bus.async_listen("telegram_callback", self._async_handle_telegram_callback)
            )
            _LOGGER.info(
                "ChatAssistant Telegram bridge activated (chat_id: %s)",
                self.telegram_chat_id or "all",
            )

    async def _async_handle_telegram_text(self, event: Event) -> None:
        """Relay incoming text from Telegram to active ChatAssistant stations."""
        if not self.telegram_enabled:
            return
        chat_id = str(event.data.get("chat_id", ""))
        if self.telegram_chat_id and chat_id != self.telegram_chat_id:
            return

        if self.doorbells.owns_reply(event.data):
            return

        text = event.data.get("text", "")
        from_name = event.data.get("from_first") or "Telegram"
        if not text:
            return

        _LOGGER.debug("Telegram text received from %s", from_name)
        payload = {
            "event_type": "chat_message",
            "sender_id": "telegram",
            "sender_name": f"✈️ {from_name}",
            "text": text,
            "image": None,
            "timestamp": time.time(),
            "is_telegram": True,
            "platform": "telegram",
        }
        for station in self._stations.values():
            if not station.is_remote:
                self.send_to_station(station.station_id, payload)

    async def _async_handle_telegram_callback(self, event: Event) -> None:
        """Handle interactive inline keyboard button press from Telegram."""
        if not self.telegram_enabled:
            return
        chat_id = str(event.data.get("chat_id", ""))
        if self.telegram_chat_id and chat_id != self.telegram_chat_id:
            return

        data = event.data.get("data", "")
        if str(data).startswith(DOOR_BUTTON):
            return  # answered by the door assistant
        query_id = event.data.get("id")

        if query_id:
            try:
                await self.hass.services.async_call(
                    "telegram_bot",
                    "answer_callback_query",
                    {"callback_query_id": query_id, "message": home_text(self.hass, "telegram_done")},
                )
            except Exception as err:  # noqa: BLE001 - best-effort notify service dispatch
                _LOGGER.debug("Callback query answer error: %s", err)

        if data == "/ca_package":
            reply_msg = home_text(self.hass, "telegram_parcel_reply")
            for station in self._stations.values():
                if not station.is_remote:
                    self.send_to_station(
                        station.station_id,
                        {
                            "event_type": "chat_message",
                            "sender_id": "telegram",
                            "sender_name": f"✈️ {home_text(self.hass, 'telegram_sender')}",
                            "text": reply_msg,
                            "timestamp": time.time(),
                        },
                    )
        elif data == "/ca_moment":
            reply_msg = home_text(self.hass, "telegram_moment_reply")
            for station in self._stations.values():
                if not station.is_remote:
                    self.send_to_station(
                        station.station_id,
                        {
                            "event_type": "chat_message",
                            "sender_id": "telegram",
                            "sender_name": f"✈️ {home_text(self.hass, 'telegram_sender')}",
                            "text": reply_msg,
                            "timestamp": time.time(),
                        },
                    )
        elif data == "/ca_door":
            if not self.telegram_chat_id:
                _LOGGER.warning(
                    "Ignoring Telegram door unlock request: no telegram_chat_id "
                    "configured, so the sender cannot be verified"
                )
                return
            self.hass.bus.async_fire(
                "chatassistant_door_unlock_requested",
                {
                    "source": "telegram",
                    "chat_id": chat_id,
                    "user_id": event.data.get("user_id"),
                },
            )
        elif data == "/ca_end":
            for session in list(self._sessions.values()):
                self.end_call(session.caller_id, reason="telegram")

    async def async_send_telegram_message(self, text: str, sender_name: str = "") -> None:
        """Send an outgoing chat message from ChatAssistant to Telegram."""
        if not self.telegram_enabled:
            return
        try:
            target = (
                [int(self.telegram_chat_id)]
                if self.telegram_chat_id.lstrip("-").isdigit()
                else (self.telegram_chat_id or None)
            )
            msg_text = f"💬 *{sender_name}*: {text}" if sender_name else text
            service_data: dict[str, Any] = {
                "message": msg_text,
                "parse_mode": "markdown",
            }
            if target:
                # 'target' is gone from telegram_bot in HA 2026.12, 'chat_id' works
                # since 2025 (v2.6.1)
                service_data["chat_id"] = target
            await self.hass.services.async_call("telegram_bot", "send_message", service_data)
        except Exception as err:  # noqa: BLE001 - best-effort notify service dispatch
            _LOGGER.warning("Could not send Telegram message: %s", err)

    def _snapshot_caption(self, peer_name: str, time_str: str, bold: str = "") -> str:
        name = peer_name or home_text(self.hass, "call_visitor")
        where = home_text(self.hass, "snapshot_at", name=name)
        when = home_text(self.hass, "snapshot_time", time=time_str)
        return f"🔔 {bold}{where}{bold} ({when})"

    async def async_send_telegram_snapshot(
        self, filepath: str, peer_name: str = ""
    ) -> None:
        """Send visitor photo to Telegram with interactive action buttons."""
        if not self.telegram_enabled or not self.telegram_send_snapshot:
            return
        try:
            target = (
                [int(self.telegram_chat_id)]
                if self.telegram_chat_id.lstrip("-").isdigit()
                else (self.telegram_chat_id or None)
            )
            time_str = time.strftime("%H:%M:%S")
            caption = self._snapshot_caption(peer_name, time_str, "*")
            service_data: dict[str, Any] = {
                "file": filepath,
                "caption": caption,
                "parse_mode": "markdown",
                # One string per row, buttons "Text:/data" separated by commas;
                # a list of strings per row is read as (text, data) pairs and
                # failed with "too many values to unpack" (v2.11.49)
                "inline_keyboard": [
                    (
                        f"{home_text(self.hass, 'telegram_parcel')}:/ca_package, "
                        f"{home_text(self.hass, 'telegram_moment')}:/ca_moment"
                    ),
                    (
                        f"{home_text(self.hass, 'telegram_door')}:/ca_door, "
                        f"{home_text(self.hass, 'telegram_end')}:/ca_end"
                    ),
                ],
            }
            if target:
                service_data["chat_id"] = target
            # blocking: an error lands in the except below instead of the core log
            await self.hass.services.async_call(
                "telegram_bot", "send_photo", service_data, blocking=True
            )
            _LOGGER.info("Visitor snapshot sent to Telegram (%s)", filepath)
        except Exception as err:  # noqa: BLE001 - best-effort notify service dispatch
            _LOGGER.warning("Could not send Telegram snapshot: %s", err)

    def _setup_whatsapp_listeners(self) -> None:
        """Manage Home Assistant event subscriptions for incoming WhatsApp events."""
        for unsub in self._whatsapp_unsub:
            try:
                unsub()
            except ValueError:
                # Listener was already removed
                pass
        self._whatsapp_unsub.clear()

        if self.whatsapp_enabled:
            self._whatsapp_unsub.append(
                self.hass.bus.async_listen("whatsapp_text", self._async_handle_whatsapp_text)
            )
            _LOGGER.info(
                "ChatAssistant WhatsApp bridge activated (service: %s, target: %s)",
                self.whatsapp_notify_service,
                self.whatsapp_recipient or "all",
            )

    async def _async_handle_whatsapp_text(self, event: Event) -> None:
        """Relay incoming text from WhatsApp to active ChatAssistant stations."""
        if not self.whatsapp_enabled:
            return
        sender = event.data.get("sender") or event.data.get("from") or event.data.get("phone") or "WhatsApp"
        if self.whatsapp_recipient and str(sender).replace("+", "").replace(" ", "") != self.whatsapp_recipient.replace("+", "").replace(" ", ""):
            _LOGGER.debug("WhatsApp message from non-configured sender ignored: %s", sender)
            return

        text = event.data.get("text") or event.data.get("message") or event.data.get("body", "")
        if not text:
            return

        self.broadcast_chat_message(text=text, sender_name=str(sender), platform="whatsapp")

    def _setup_signal_listeners(self) -> None:
        """Manage Home Assistant event subscriptions for incoming Signal events."""
        for unsub in self._signal_unsub:
            try:
                unsub()
            except ValueError:
                # Listener was already removed
                pass
        self._signal_unsub.clear()

        if self.signal_enabled:
            self._signal_unsub.append(
                self.hass.bus.async_listen("signal_text", self._async_handle_signal_text)
            )
            _LOGGER.info(
                "ChatAssistant Signal bridge activated (service: %s, target: %s)",
                self.signal_notify_service,
                self.signal_recipient or "all",
            )

    async def _async_handle_signal_text(self, event: Event) -> None:
        """Relay incoming text from Signal to active ChatAssistant stations."""
        if not self.signal_enabled:
            return
        sender = event.data.get("sender") or event.data.get("sender_number") or "Signal"
        if self.signal_recipient and str(sender).replace("+", "").replace(" ", "") != self.signal_recipient.replace("+", "").replace(" ", ""):
            _LOGGER.debug("Signal message from non-configured sender ignored: %s", sender)
            return

        text = event.data.get("text") or event.data.get("message", "")
        if not text:
            return

        self.broadcast_chat_message(text=text, sender_name=str(sender), platform="signal")

    def _setup_generic_listener(self) -> None:
        """Listen for generic chatassistant_incoming_message events."""
        if self._generic_msg_unsub:
            try:
                self._generic_msg_unsub()
            except ValueError:
                # Listener was already removed
                pass
            self._generic_msg_unsub = None

        self._generic_msg_unsub = self.hass.bus.async_listen(
            "chatassistant_incoming_message", self._async_handle_generic_incoming
        )

    async def _async_handle_generic_incoming(self, event: Event) -> None:
        """Handle incoming broadcast message event from automation or webhook."""
        text = event.data.get("text") or event.data.get("message")
        if not text:
            return
        # Fired by automations or webhooks: keep it to plain, bounded strings
        text = str(text)[:4000]
        platform = str(event.data.get("platform", "system")).lower()[:32]
        sender = str(event.data.get("sender") or platform.capitalize())[:64]
        self.broadcast_chat_message(text=text, sender_name=sender, platform=platform)

    def broadcast_chat_message(
        self, text: str, sender_name: str = "System", platform: str = "system"
    ) -> None:
        """Broadcast a chat message with platform badge to all active local stations."""
        icon = (
            "🟢 " if platform == "whatsapp"
            else ("🔵 " if platform == "signal"
            else ("✈️ " if platform == "telegram"
            else "⚡ "))
        )
        payload = {
            "event_type": "chat_message",
            "sender_id": platform,
            "sender_name": f"{icon}{sender_name}",
            "text": text,
            "image": None,
            "timestamp": time.time(),
            "platform": platform,
            "is_telegram": platform == "telegram",
            "is_whatsapp": platform == "whatsapp",
            "is_signal": platform == "signal",
        }
        for station in self._stations.values():
            if not station.is_remote:
                self.send_to_station(station.station_id, payload)

    async def async_send_whatsapp_message(self, text: str, sender_name: str = "") -> None:
        """Send an outgoing chat message to WhatsApp."""
        if not self.whatsapp_enabled or not self.whatsapp_notify_service:
            return
        try:
            parts = self.whatsapp_notify_service.strip().split(".", 1)
            domain = parts[0] if len(parts) > 1 else "notify"
            service = parts[1] if len(parts) > 1 else parts[0]
            msg_text = f"💬 *{sender_name}*: {text}" if sender_name else text
            service_data: dict[str, Any] = {"message": msg_text}
            if self.whatsapp_recipient:
                service_data["target"] = self.whatsapp_recipient
            await self.hass.services.async_call(domain, service, service_data)
            _LOGGER.info("Outgoing message dispatched to WhatsApp via %s", self.whatsapp_notify_service)
        except Exception as err:  # noqa: BLE001 - best-effort notify service dispatch
            _LOGGER.warning("Could not send WhatsApp message: %s", err)

    async def async_send_whatsapp_snapshot(
        self, filepath: str, peer_name: str = ""
    ) -> None:
        """Send visitor photo to WhatsApp."""
        if not self.whatsapp_enabled or not self.whatsapp_send_snapshot or not self.whatsapp_notify_service:
            return
        try:
            parts = self.whatsapp_notify_service.strip().split(".", 1)
            domain = parts[0] if len(parts) > 1 else "notify"
            service = parts[1] if len(parts) > 1 else parts[0]
            time_str = time.strftime("%H:%M:%S")
            caption = self._snapshot_caption(peer_name, time_str)
            service_data: dict[str, Any] = {
                "message": caption,
                "data": {
                    "image": filepath,
                    "photo": [{"file": filepath}],
                },
            }
            if self.whatsapp_recipient:
                service_data["target"] = self.whatsapp_recipient
            await self.hass.services.async_call(domain, service, service_data)
            _LOGGER.info("Visitor snapshot dispatched to WhatsApp (%s)", filepath)
        except Exception as err:  # noqa: BLE001 - best-effort notify service dispatch
            _LOGGER.warning("Could not send WhatsApp snapshot: %s", err)

    async def async_send_signal_message(self, text: str, sender_name: str = "") -> None:
        """Send an outgoing chat message to Signal."""
        if not self.signal_enabled or not self.signal_notify_service:
            return
        try:
            parts = self.signal_notify_service.strip().split(".", 1)
            domain = parts[0] if len(parts) > 1 else "notify"
            service = parts[1] if len(parts) > 1 else parts[0]
            msg_text = f"💬 {sender_name}: {text}" if sender_name else text
            service_data: dict[str, Any] = {"message": msg_text}
            if self.signal_recipient:
                service_data["target"] = [self.signal_recipient]
            await self.hass.services.async_call(domain, service, service_data)
            _LOGGER.info("Outgoing message dispatched to Signal via %s", self.signal_notify_service)
        except Exception as err:  # noqa: BLE001 - best-effort notify service dispatch
            _LOGGER.warning("Could not send Signal message: %s", err)

    async def async_send_signal_snapshot(
        self, filepath: str, peer_name: str = ""
    ) -> None:
        """Send visitor photo to Signal."""
        if not self.signal_enabled or not self.signal_send_snapshot or not self.signal_notify_service:
            return
        try:
            parts = self.signal_notify_service.strip().split(".", 1)
            domain = parts[0] if len(parts) > 1 else "notify"
            service = parts[1] if len(parts) > 1 else parts[0]
            time_str = time.strftime("%H:%M:%S")
            caption = self._snapshot_caption(peer_name, time_str)
            service_data: dict[str, Any] = {
                "message": caption,
                "data": {
                    "file": filepath,
                },
            }
            if self.signal_recipient:
                service_data["target"] = [self.signal_recipient]
            await self.hass.services.async_call(domain, service, service_data)
            _LOGGER.info("Visitor snapshot dispatched to Signal (%s)", filepath)
        except Exception as err:  # noqa: BLE001 - best-effort notify service dispatch
            _LOGGER.warning("Could not send Signal snapshot: %s", err)
