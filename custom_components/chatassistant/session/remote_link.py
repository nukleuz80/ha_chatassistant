"""Remote federation, partner signaling, direct encrypted chat forwarding, and polling."""

from __future__ import annotations

import asyncio
import base64
from contextlib import AbstractAsyncContextManager
import logging
import time
from typing import TYPE_CHECKING, Any
from uuid import uuid4

from aiohttp import ClientResponse, ClientTimeout

from homeassistant.helpers.aiohttp_client import async_get_clientsession

from ..call_media import (
    CALL_MEDIA_KINDS,
    CALL_MEDIA_REMOTE_MAX_BYTES,
    find_media,
    save_media,
)
from ..const import (
    AWAY_BEHAVIOR_REJECT,
    DOMAIN,
    HEADER_AUTH_KEY,
    MODE_VIDEO,
    POLL_PARTNER_WINDOW,
    POLL_QUEUE_MAX,
    POLL_QUEUE_TTL,
    PRESENCE_AWAY,
    PRESENCE_DND,
    PRESENCE_INVISIBLE,
    REMOTE_STATION_PREFIX,
    SNAPSHOT_MAX_BYTES,
    STATUS_AWAY,
    STATUS_CONNECTED,
    STATUS_DND,
    STATUS_IDLE,
    STATUS_RINGING,
)
from ..family_alerts import FamilyAlerts
from ..friend_manager import async_friend_post, friend_failure
from ..friends import Friend
from ..models import StationInfo
from ..privacy import mask_url, redact_sensitive_text
from ..remote_payload import sanitize_remote_payload
from ..shared_entities import CONTROL, SHARING, SharedEntities
from ..texts import home_text
from ..versioning import (
    CHAT_EDIT_KEYS,
    CHAT_EDIT_SINCE,
    CHAT_EXTRAS_SINCE,
    own_version_info,
    understands_chat_extras,
)

if TYPE_CHECKING:
    from ..session_manager import SessionManager

_LOGGER = logging.getLogger(__name__)
REMOTE_PARTNER_ID = f"{REMOTE_STATION_PREFIX}partner"
DISCONNECT_GRACE_SECONDS = 30.0
HELD_EVENT_SECONDS = 60.0
HELD_EVENT_MAX = 200
REMOTE_MEDIA_PER_HOUR = 20
_RENEGOTIATE_TYPES = ("offer", "answer")
_RENEGOTIATE_MAX_SDP = 32_000


class RemoteLink:
    """Remote federation, partner signaling, direct encrypted chat forwarding, and polling."""

    def __init__(self, mgr: SessionManager) -> None:
        """Bind coordinator to the owning SessionManager."""
        self._mgr = mgr
        self.sharing: SharedEntities | None = None
        self.family_alerts: FamilyAlerts | None = None
        self._media_times: dict[str, list[float]] = {}

    def _partner_polling(self) -> bool:
        """True while a partner behind CGNAT fetches its signals from us."""
        return time.time() - self._mgr._partner_polled_at < POLL_PARTNER_WINDOW

    def sync_remote_station(self) -> None:
        """Add or remove remote partner in station list based on configuration."""
        if self._mgr.remote_enabled and (self._mgr.remote_url or self._mgr._partner_polling()):
            remote_station = self._mgr._stations.get(REMOTE_PARTNER_ID)
            if not remote_station:
                remote_station = StationInfo(
                    station_id=REMOTE_PARTNER_ID,
                    name=self._mgr.remote_name,
                    is_remote=True,
                    remote_url=self._mgr.remote_url,
                    remote_provider=self._mgr.remote_provider,
                    status=STATUS_IDLE,
                    last_seen=time.time(),
                )
                self._mgr._stations[REMOTE_PARTNER_ID] = remote_station
            else:
                remote_station.name = self._mgr.remote_name
                remote_station.remote_url = self._mgr.remote_url
                remote_station.remote_provider = self._mgr.remote_provider
                remote_station.is_remote = True
        else:
            self._mgr._stations.pop(REMOTE_PARTNER_ID, None)

        self._mgr.broadcast_station_list()

    async def _async_send_chat_remote(
        self,
        sender_id: str,
        text: str | None,
        image: str | None,
        media: dict[str, Any] | None,
        timestamp: float,
        target_url: str | None,
        *,
        direct: bool = False,
        encrypted: dict[str, Any] | None = None,
    ) -> None:
        """Send a chat message to the paired Home Assistant; files go inline."""
        payload: dict[str, Any] = {
            "sender_id": sender_id,
            "text": text,
            "image": image,
            "timestamp": timestamp,
            "direct": direct,
        }
        if encrypted:
            payload["encrypted"] = encrypted
        if media:
            found = await self._mgr.hass.async_add_executor_job(
                find_media, self._mgr.hass, media["id"]
            )
            if found is None or found[1].size > CALL_MEDIA_REMOTE_MAX_BYTES:
                _LOGGER.warning("Call media too large or gone, not sent to the partner")
                return
            data = await self._mgr.hass.async_add_executor_job(found[0].read_bytes)
            payload["media"] = {
                "kind": media["kind"],
                "mime": media["mime"],
                "name": media.get("name") or "",
                "duration": media.get("duration"),
                "data": base64.b64encode(data).decode(),
            }
        await self._mgr.async_send_to_remote(
            "chat_message", payload, target_url=target_url, timeout=120 if media else 12
        )

    async def async_send_to_remote(
        self,
        action: str,
        payload: dict[str, Any],
        target_url: str | None = None,
        timeout: float = 12,
    ) -> dict[str, Any] | None:
        """Deliver signaling event via HTTPS to remote endpoint (Nabu Casa, Cloudflare, Tailscale)."""
        queueable = action not in ("ping", "poll_signals", "chat_e2ee_consent")
        url_base = (target_url or self._mgr.remote_url).rstrip("/")
        friend = self._mgr.friends.by_url(url_base) if url_base else None
        if friend is not None:
            # A friend has its own secret and never polls (v2.14.0)
            return await self._mgr._async_post_remote(
                url_base, friend.secret, action, payload, timeout, queueable=False
            )
        if queueable and self._mgr._partner_polling():
            # The partner cannot be reached directly but fetches its signals
            # from us every few seconds: hand them over through the queue.
            self._mgr._queue_partner_signal(action, payload)
            return {"status": "queued"}
        if not url_base:
            _LOGGER.warning("No remote URL configured to send action '%s'", action)
            return None
        return await self._mgr._async_post_remote(
            url_base, self._mgr.shared_secret, action, payload, timeout, queueable
        )

    async def _async_post_remote(
        self,
        url_base: str,
        secret: str,
        action: str,
        payload: dict[str, Any],
        timeout: float,
        queueable: bool,
        quiet: bool = False,
    ) -> dict[str, Any] | None:
        """POST one signal to a partner's remote_signal endpoint."""
        log = _LOGGER.debug if quiet else _LOGGER.warning
        endpoint = f"{url_base}/api/chatassistant/remote_signal"
        headers = {
            "Content-Type": "application/json",
            HEADER_AUTH_KEY: secret,
        }
        # Cloudflare Access keys belong to the configured partner only
        if self._mgr.cf_client_id and self._mgr.cf_client_secret and url_base == self._mgr.remote_url:
            headers["CF-Access-Client-Id"] = self._mgr.cf_client_id
            headers["CF-Access-Client-Secret"] = self._mgr.cf_client_secret

        body = {
            "action": action,
            "secret": secret,
            "remote_provider": self._mgr.remote_provider,
            **payload,
        }
        if action in (SHARING, CONTROL):
            body.pop("remote_provider")
        # Only legacy non-friend pairing ever falls back to sender_nabu_url on call_offer
        if (
            action == "call_offer"
            and not self._mgr.asymmetric_reverse
            and self._mgr.friends.by_url(url_base) is None
        ):
            body["sender_nabu_url"] = self._mgr.get_my_nabu_url()

        is_friend = action == "friend_removed" or self._mgr.friends.by_url(url_base) is not None
        masked_target = mask_url(url_base)  # never the address itself
        session = async_get_clientsession(self._mgr.hass)
        try:
            request: AbstractAsyncContextManager[ClientResponse]
            # A queued friend request may outlive its entry in the store.
            if (
                url_base != self._mgr.remote_url
                or secret != self._mgr.shared_secret
                or self._mgr.friends.by_url(url_base) is not None
                or action == "friend_removed"
            ):
                request = async_friend_post(
                    self._mgr.hass,
                    session,
                    url_base,
                    friend_request=is_friend,
                    json=body,
                    headers=headers,
                    timeout=ClientTimeout(total=timeout),
                )
            else:
                request = session.post(
                    endpoint,
                    allow_redirects=False,
                    json=body,
                    headers=headers,
                    timeout=ClientTimeout(total=timeout),
                )
            async with request as resp:
                if resp.status == 200:
                    response: dict[str, Any] = await resp.json()
                    return response
                if resp.status == 401:
                    log(
                        "Remote signal '%s' to %s was refused (401)",
                        action,
                        masked_target,
                    )
                    return {"status": "unauthorized"}
                log(
                    "Remote signal '%s' to %s returned HTTP %d",
                    action,
                    masked_target,
                    resp.status,
                )
                if 300 <= resp.status < 400:
                    return None
                # 502/530 from Cloudflare or Nabu Casa: the partner is offline,
                # keep the signal for its next poll like a network error
                if self._mgr.asymmetric_reverse and queueable:
                    self._mgr._queue_partner_signal(action, payload)
        except Exception as err:  # noqa: BLE001 - network errors of any kind
            if action == "ping" and "check_return" in payload:
                log("Failed to send remote signal 'ping': %s", friend_failure(err))
                return {"status": "offline", "failure": friend_failure(err)}
            safe_err = friend_failure(err) if is_friend else (
                redact_sensitive_text(str(err)) or type(err).__name__
            )
            if action == "poll_signals":
                # The poll loop retries every few seconds; log only on state change
                if self._mgr._poll_partner_online:
                    _LOGGER.warning(
                        "Remote partner %s unreachable for polling: %s",
                        masked_target,
                        safe_err,
                    )
                self._mgr._poll_partner_online = False
                return None
            log(
                "Failed to send remote signal '%s' to %s: %s",
                action,
                masked_target,
                safe_err,
            )
            if self._mgr.asymmetric_reverse and queueable:
                self._mgr._queue_partner_signal(action, payload)
        return None

    def _queue_partner_signal(self, action: str, payload: dict[str, Any]) -> None:
        """Buffer a signal for the polling partner (bounded, expiring)."""
        queue = self._mgr._asymmetric_poll_queue.setdefault(REMOTE_PARTNER_ID, [])
        session_id = payload.get("session_id")
        if action in ("call_end", "call_reject") and session_id:
            # The call is over: drop everything still pending for it
            queue[:] = [sig for sig in queue if sig.get("session_id") != session_id]
        queue.append({"action": action, **payload, "_queued_at": time.time()})
        del queue[:-POLL_QUEUE_MAX]

    def _pop_partner_signals(self, station_id: str) -> list[dict[str, Any]]:
        """Return queued, not yet expired signals for a polling partner."""
        cutoff = time.time() - POLL_QUEUE_TTL
        return [
            {k: v for k, v in sig.items() if k != "_queued_at"}
            for sig in self._mgr._asymmetric_poll_queue.pop(station_id, [])
            if sig.get("_queued_at", 0) >= cutoff
        ]

    async def async_ping_remote(self) -> bool:
        """Check if remote partner instance is reachable."""
        if self._mgr._partner_polling():
            # The partner polls us, so it is online even if we cannot reach it
            return True
        res = await self._mgr.async_send_to_remote(
            "ping",
            {
                "sender_id": "system",
                "sender_name": self._mgr.hass.config.location_name or "Home Assistant",
            },
        )
        remote_station = self._mgr._stations.get(REMOTE_PARTNER_ID)
        if res and res.get("status") == "ok":
            if remote_station:
                remote_station.last_seen = time.time()
                remote_station.status = STATUS_IDLE
            self._mgr.broadcast_station_list()
            return True

        if remote_station:
            remote_station.last_seen = 0.0
        self._mgr.broadcast_station_list()
        return False

    def can_direct_chat(self, sender_id: str, target_id: str) -> bool:
        """Return whether two known stations may chat without a call."""
        sender = self._mgr.get_station(sender_id)
        target = self._mgr.get_station(target_id)
        if (
            sender is None
            or sender.is_remote
            or sender_id == target_id
            or target is None
            or not target.visible_to(sender.user_id)
        ):
            return False
        if target.is_remote:
            return bool(target.online and target.remote_url)
        return bool(
            target.subscription_id is not None
            and target.connection is not None
        )

    async def async_direct_chat_keys(
        self, sender_id: str, target_id: str
    ) -> dict[str, dict[str, Any]]:
        """Return public recipient keys for an authorized direct chat."""
        if not self._mgr.can_direct_chat(sender_id, target_id):
            return {}
        target = self._mgr.get_station(target_id)
        if target is None:
            return {}
        if not target.is_remote:
            return (
                {target_id: target.public_key}
                if target.public_key is not None
                else {}
            )
        result = await self._mgr.async_send_to_remote(
            "chat_keys",
            {"sender_id": sender_id},
            target_url=target.remote_url,
            timeout=12,
        )
        if (
            not isinstance(result, dict)
            or not isinstance(result.get("keys"), dict)
            or len(result["keys"]) > 100
        ):
            return {}
        return {
            str(station_id): key
            for station_id, key in result["keys"].items()
            if isinstance(station_id, str)
            and isinstance(key, dict)
            and 1 <= len(station_id) <= 64
            and key.get("kty") == "EC"
            and key.get("crv") == "P-256"
            and isinstance(key.get("x"), str)
            and isinstance(key.get("y"), str)
            and len(key["x"]) == 43
            and len(key["y"]) == 43
            and key["x"].replace("-", "").replace("_", "").isalnum()
            and key["y"].replace("-", "").replace("_", "").isalnum()
        }

    def forward_chat_message(
        self,
        sender_id: str,
        target_id: str,
        text: str | None,
        image: str | None,
        timestamp: float,
        media: dict[str, Any] | None = None,
        *,
        direct: bool = False,
        encrypted: dict[str, Any] | None = None,
        meta: dict[str, Any] | None = None,
    ) -> bool:
        """Forward a chat message, photo, video or voice message to the peer(s)."""
        if direct and not encrypted:
            return False
        sender_station = self._mgr.get_station(sender_id)
        if sender_station and sender_station.conference_id and not direct:
            conf_id = sender_station.conference_id
            # Guests from other homes get text and photos; uploaded videos and
            # voice messages stay on this Home Assistant (v2.18.0)
            note = text or (
                home_text(self._mgr.hass, "log_media_home_only") if media else ""
            )
            if note or image:
                self._mgr.fconf.relay_out(
                    sender_id,
                    "conf_chat",
                    {"text": note, "image": image, "timestamp": timestamp},
                )
            # A reaction or live status alone would be an empty bubble on
            # older cards: those only get real messages (v2.50.0)
            extras_only = bool(meta) and not (text or image or media)
            since = (
                CHAT_EDIT_SINCE
                if meta and any(k in meta for k in CHAT_EDIT_KEYS)
                else CHAT_EXTRAS_SINCE
            )
            for peer_id in self._mgr._conferences.get(conf_id, set()):
                if peer_id == sender_id:
                    continue
                peer = self._mgr.get_station(peer_id)
                if extras_only and (
                    peer is None or not understands_chat_extras(peer.version, since)
                ):
                    continue
                event: dict[str, Any] = {
                    "event_type": "chat_message",
                    "sender_id": sender_id,
                    "sender_name": sender_station.label,
                    "text": text,
                    "image": image,
                    "media": media,
                    "timestamp": timestamp,
                    "is_conference": True,
                }
                if meta:
                    event["meta"] = meta
                self._mgr.send_to_station(peer_id, event)
        else:
            if target_id == "all" and sender_station is not None:
                # Ring-all: the caller's card may still address everyone
                target_id = sender_station.current_peer_id or target_id
            target = self._mgr.get_station(target_id)
            if direct:
                allowed = self._mgr.can_direct_chat(sender_id, target_id)
            else:
                # Only between the two sides of a call: the card files a message
                # under its call partner's name, so a third station must not get
                # one in.
                allowed = (
                    sender_station is not None
                    and target is not None
                    and (
                        sender_station.current_peer_id == target_id
                        or target.current_peer_id == sender_id
                    )
                )
            if not allowed or target is None or sender_station is None:
                _LOGGER.debug(
                    "Chat message from %s to %s dropped: %s",
                    sender_id,
                    target_id,
                    "direct target unavailable" if direct else "not in a call together",
                )
                return False
            if target.is_remote:
                self._mgr.hass.async_create_task(
                    self._mgr._async_send_chat_remote(
                        sender_id,
                        text,
                        image,
                        media,
                        timestamp,
                        target.remote_url,
                        direct=direct,
                        encrypted=encrypted,
                    )
                )
            else:
                if not self._mgr.send_to_station(
                    target_id,
                    {
                        "event_type": "chat_message",
                        "sender_id": sender_id,
                        "sender_name": sender_station.label,
                        "text": text,
                        "image": image,
                        "media": media,
                        "timestamp": timestamp,
                        "direct": direct,
                        "encrypted": encrypted,
                    },
                ):
                    return False

        station = self._mgr.get_station(sender_id)
        sender_name = station.label if station else sender_id
        if not direct:
            if media and not text:
                # The protocol notes that something was sent (v2.12.0)
                kind = media.get("kind")
                text_for_log = home_text(
                    self._mgr.hass,
                    f"log_{kind}" if kind in ("voice", "video", "audio") else "log_file",
                )
                if self._mgr._in_call(sender_id):
                    self._mgr._session_transcripts.setdefault(
                        self._mgr._transcript_key(sender_id, target_id), []
                    ).append(
                        {
                            "sender": sender_name,
                            "text": text_for_log,
                            "time": time.time(),
                        }
                    )
            if text and self._mgr._in_call(sender_id):
                pair_key = self._mgr._transcript_key(sender_id, target_id)
                if pair_key not in self._mgr._session_transcripts:
                    self._mgr._session_transcripts[pair_key] = []
                self._mgr._session_transcripts[pair_key].append(
                    {
                        "sender": sender_name,
                        "text": text.strip(),
                        # The card sends milliseconds; transcripts use seconds
                        "time": timestamp / 1000 if timestamp > 1e11 else timestamp,
                    }
                )
        if text:
            if self._mgr.telegram_enabled:
                self._mgr.hass.async_create_task(
                    self._mgr.async_send_telegram_message(text, sender_name)
                )
            if self._mgr.whatsapp_enabled:
                self._mgr.hass.async_create_task(
                    self._mgr.async_send_whatsapp_message(text, sender_name)
                )
            if self._mgr.signal_enabled:
                self._mgr.hass.async_create_task(
                    self._mgr.async_send_signal_message(text, sender_name)
                )
        return True

    def owner_key_for_station(self, station_id: str) -> str:
        """Return a stable owner key for HA-side direct-chat history."""
        station = self._mgr.get_station(station_id)
        if station and station.user_id:
            return f"user:{station.user_id}"
        return f"station:{station_id}"

    def own_chat_keys(self, station_id: str) -> dict[str, dict[str, Any]]:
        """Return public keys for all local stations of the same HA user."""
        station = self._mgr.get_station(station_id)
        if station is None:
            return {}
        keys: dict[str, dict[str, Any]] = {}
        for item in self._mgr._stations.values():
            if item.is_remote or item.public_key is None:
                continue
            if station.user_id:
                if item.user_id != station.user_id:
                    continue
            elif item.station_id != station_id:
                continue
            keys[item.station_id] = item.public_key
        return keys

    def _chat_consent_pending(self) -> dict[tuple[str, str], tuple[float, str]]:
        """Get live consent requests, dropping unanswered requests after ten minutes."""
        now = time.monotonic()
        for pair, (expiry, _) in list(self._mgr._chat_consent_requests.items()):
            if expiry <= now:
                self._mgr._chat_consent_requests.pop(pair, None)
        return self._mgr._chat_consent_requests

    async def async_forward_chat_e2ee_consent(
        self, sender_id: str, target_id: str, action: str
    ) -> bool:
        """Deliver a consent decision and persist the accepted state."""
        if not self._mgr.can_direct_chat(sender_id, target_id):
            return False
        sender = self._mgr.get_station(sender_id)
        target = self._mgr.get_station(target_id)
        if sender is None or target is None:
            return False

        outgoing = (sender_id, target_id)
        incoming = (target_id, sender_id)
        pending = self._mgr._chat_consent_pending()
        request = pending.get(incoming)
        if action in ("accept", "decline") and request is None:
            return False
        if action == "request":
            request = (time.monotonic() + 600, uuid4().hex)
            pending[outgoing] = request
        request_id = request[1] if request else None

        if target.is_remote:
            result = await self._mgr.async_send_to_remote(
                "chat_e2ee_consent",
                {"sender_name": sender.label, "consent": action, "request_id": request_id},
                target_url=target.remote_url,
                timeout=12,
            )
            if not isinstance(result, dict) or result.get("status") != "ok":
                if action == "request" and pending.get(outgoing) == request:
                    pending.pop(outgoing, None)
                return False
            if action in ("accept", "decline"):
                # The remote friend is one thread, even when several local
                # stations were notified of its request.
                for pair, (_, correlation) in list(pending.items()):
                    if pair[0] == target_id and correlation == request_id:
                        pending.pop(pair, None)
        elif action in ("accept", "decline"):
            pending.pop(incoming, None)

        if action in ("accept", "disable"):
            threads = [(self._mgr.owner_key_for_station(sender_id), target_id)]
            if not target.is_remote:
                threads.append((self._mgr.owner_key_for_station(target_id), sender_id))
            await self._mgr.direct_chats.async_set_e2ee(threads, action == "accept")
        if action == "disable":
            pending.pop(outgoing, None)
            pending.pop(incoming, None)
        if target.is_remote:
            return True

        delivered = self._mgr.send_to_station(
            target_id,
            {
                "event_type": "chat_e2ee_consent",
                "sender_id": sender_id,
                "sender_name": sender.label,
                "action": action,
            },
        )
        if action == "request" and not delivered:
            pending.pop(outgoing, None)
        return delivered or action in ("accept", "disable")

    @staticmethod
    def _valid_media_payload(media: Any) -> bool:
        """Check the envelope before looking for a recipient or decoding data."""
        return (
            isinstance(media, dict)
            and media.get("kind") in CALL_MEDIA_KINDS
            and isinstance(media.get("data"), str)
            and 0 < len(media["data"]) <= CALL_MEDIA_REMOTE_MAX_BYTES * 4 // 3 + 8
        )

    def _reserve_media(self, rid: str) -> bool:
        """Count attempts per remote station before yielding to the executor."""
        now = time.monotonic()
        for key, times in list(self._media_times.items()):
            recent = [t for t in times if t > now - 3600]
            if recent:
                self._media_times[key] = recent
            else:
                del self._media_times[key]
        times = self._media_times.setdefault(rid, [])
        if len(times) >= REMOTE_MEDIA_PER_HOUR:
            return False
        times.append(now)
        return True

    async def _async_store_remote_media(
        self, media: Any
    ) -> dict[str, Any] | str | None:
        """Save a file the partner sent inline; "bad" if it does not check out."""
        if media is None:
            return None
        if not self._valid_media_payload(media):
            return "bad"
        raw = media["data"]
        try:
            data = base64.b64decode(raw, validate=True)
            if len(data) > CALL_MEDIA_REMOTE_MAX_BYTES:
                return "bad"
            stored = await self._mgr.hass.async_add_executor_job(
                save_media, self._mgr.hass, data, str(media.get("mime") or ""), media["kind"]
            )
        except (ValueError, OSError) as err:
            _LOGGER.debug("Partner media refused: %s", type(err).__name__)
            return "bad"
        duration = media.get("duration")
        return {
            "id": stored.media_id,
            "kind": stored.kind,
            "mime": stored.mime,
            "size": stored.size,
            "name": str(media.get("name") or "")[:100],
            "duration": float(duration) if isinstance(duration, (int, float)) else None,
        }

    async def async_handle_remote_signal(
        self, data: dict[str, Any], friend: Friend | None = None
    ) -> dict[str, Any]:
        """Process a signal from the configured partner or from a friend."""
        if friend is not None:
            return await self._mgr._async_handle_partner_signal(data, friend)
        return await self._mgr._async_handle_partner_signal(data, None)

    async def _async_handle_partner_signal(
        self, data: dict[str, Any], friend: Friend | None
    ) -> dict[str, Any]:
        """Signals of one partner; rid is its id in the station list."""
        rid = friend.station_id if friend else REMOTE_PARTNER_ID
        action = data.get("action")
        sender_url = data.get("sender_nabu_url")
        sender_provider = data.get("remote_provider")

        if action in (SHARING, CONTROL):
            if self.sharing is None:
                return {"error": "unsupported_action"}
            return await self.sharing.receive(friend, data)

        if action == "family_alert":
            if self.family_alerts is None:
                return {"error": "unsupported_action"}
            return self.family_alerts.receive(friend, data.get("kind"))

        if action == "poll_signals":
            if friend is not None:
                return {"error": "unsupported_action", "action": action}
            self._mgr._partner_polled_at = time.time()

        if isinstance(action, str) and action.startswith("conf_"):
            if friend is None:
                return {"error": "unsupported_action", "action": action}
            result = await self._mgr.fconf.async_handle(action, data, friend)
            if action == "conf_join" and "error" not in result:
                self._mgr._conferences_without_verified_consent.update(
                    conf for conf, guests in self._mgr.fconf.guests.items() if guests
                )
            return result

        if action == "friend_removed":
            if friend is None:
                return {"error": "unsupported_action", "action": action}
            self._mgr._forget_friend(friend)
            return {"status": "ok"}

        # Automatically record remote partner station info
        remote_station = self._mgr._stations.get(rid)
        if not remote_station and friend is None and self._mgr.remote_enabled:
            self._mgr.sync_remote_station()
            remote_station = self._mgr._stations.get(rid)
        partner_name = remote_station.label if remote_station else self._mgr.remote_name

        if remote_station:
            remote_station.last_seen = time.time()
            if friend is None and not remote_station.online:
                remote_station.online = True
                self._mgr.broadcast_station_list()
            if friend is None and sender_url and not remote_station.remote_url:
                remote_station.remote_url = sender_url
            if sender_provider:
                remote_station.remote_provider = sender_provider

        if action == "poll_signals":
            station_id = data.get("station_id", rid)
            queued = self._mgr._pop_partner_signals(station_id)
            return {
                "status": "ok",
                "signals": queued,
                "remote_provider": self._mgr.remote_provider,
            }

        if action == "chat_keys":
            if self._mgr._external_presence_for(friend) == PRESENCE_INVISIBLE:
                return {"status": "offline", "keys": {}}
            owner_id = friend.owner if friend is not None else None
            keys = {
                station.station_id: station.public_key
                for station in self._mgr._stations.values()
                if not station.is_remote
                and station.public_key is not None
                and station.connection is not None
                and station.subscription_id is not None
                and (owner_id is None or station.user_id == owner_id)
            }
            return {"status": "ok", "keys": keys}

        ext_presence = self._mgr._external_presence_for(friend)

        if action == "ping":
            if (
                friend and self.sharing
                and (sender := self.sharing.senders.get(friend.friend_id))
            ):
                sender.ping()
            if ext_presence == PRESENCE_INVISIBLE:
                return {"status": "offline", "availability": "hidden"}
            # Our version only goes to partners that may see us at all (v2.49.0)
            version = own_version_info(self._mgr.version)
            if friend and data.get("check_return") is True:
                # The callback never asks for another callback.
                await self._mgr._async_ping_friends(callback_friend=friend)
                version["return_ok"] = bool(remote_station and remote_station.online)
            if ext_presence == PRESENCE_AWAY:
                return {"status": "ok", "availability": "away", "state": STATUS_AWAY, **version}
            if ext_presence == PRESENCE_DND:
                return {"status": "ok", "availability": "dnd", "state": STATUS_DND, **version}
            return {
                "status": "ok",
                "availability": "online",
                "state": STATUS_IDLE,
                **version,
            }

        if action == "call_offer":
            session_id = data.get("session_id", f"remote_{int(time.time())}")
            if ext_presence == PRESENCE_INVISIBLE:
                # Invisible mode hides reachability and refuses all incoming calls
                self._mgr.hass.async_create_task(
                    self._mgr.async_send_to_remote(
                        "call_reject",
                        {"callee_id": rid, "reason": "offline"},
                        target_url=remote_station.remote_url
                        if remote_station
                        else None,
                    )
                )
                return {"status": "offline", "session_id": session_id}
            if (
                ext_presence == PRESENCE_AWAY
                and self._mgr.away_behavior == AWAY_BEHAVIOR_REJECT
            ):
                self._mgr.hass.async_create_task(
                    self._mgr.async_send_to_remote(
                        "call_reject",
                        {"callee_id": rid, "reason": "away"},
                        target_url=remote_station.remote_url
                        if remote_station
                        else None,
                    )
                )
                return {"status": "away", "session_id": session_id}

            # A friend shows with the name saved here, not the one it sends
            caller_name = (
                partner_name if friend else data.get("caller_name", self._mgr.remote_name)
            )
            if not isinstance(caller_name, str):
                caller_name = self._mgr.remote_name
            caller_name = caller_name[:80]
            call_mode = data.get("call_mode", MODE_VIDEO)
            sdp = data.get("sdp", {})

            # Only free stations ring; they remember who calls, so a hangup,
            # a decline or another station picking up reaches all of them
            targets = [
                station
                for station in self._mgr._stations.values()
                if station.subscription_id is not None
                and self._mgr._station_accepts_incoming(station)
                # A personal friend rings only its owner's devices
                and (
                    friend is None
                    or friend.owner is None
                    or station.user_id == friend.owner
                )
            ]
            if not targets:
                # Tell the caller right away (also works in polling mode)
                self._mgr.hass.async_create_task(
                    self._mgr.async_send_to_remote(
                        "call_reject",
                        {"callee_id": rid, "reason": "busy"},
                        target_url=remote_station.remote_url
                        if remote_station
                        else None,
                    )
                )
                return {"status": "busy", "session_id": session_id}

            if remote_station:
                remote_station.status = STATUS_RINGING
            for station in targets:
                station.status = STATUS_RINGING
                station.current_peer_id = rid

            # Fire HA event
            self._mgr.hass.bus.async_fire(
                f"{DOMAIN}_call_event",
                {
                    "action": "incoming_call",
                    "caller_id": rid,
                    "caller_name": f"{caller_name} (Remote)",
                    "call_mode": call_mode,
                    "is_remote": True,
                },
            )

            if friend is None or friend.owner is None:
                self._mgr.announce_call(
                    caller_name,
                    home_text(self._mgr.hass, "call_everyone"),
                    call_mode,
                    stations={station.station_id for station in targets},
                )
            if friend is not None:
                self._mgr.friends.touch(friend)

            # Push to the ringing local stations
            for station in targets:
                self._mgr.send_to_station(
                    station.station_id,
                    {
                        "event_type": "incoming_call",
                        "session_id": session_id,
                        "caller_id": rid,
                        "caller_name": f"{caller_name} (Remote)",
                        "call_mode": call_mode,
                        "sdp": sdp,
                    },
                )

            self._mgr.push.incoming_call(
                rid,
                caller_name,
                home_text(self._mgr.hass, "call_friend") if friend is not None else "Partner",
                call_mode,
                {station.station_id for station in targets},
            )
            self._mgr.broadcast_station_list()
            self._mgr._start_remote_ring_timer(rid)
            return {"status": "ringing", "session_id": session_id}

        if action == "call_answer":
            accepted_mode = data.get("accepted_mode", MODE_VIDEO)
            sdp = data.get("sdp", {})

            # Find local station currently in call with remote partner
            for station in self._mgr._stations.values():
                if not station.is_remote and station.current_peer_id == rid:
                    station.status = STATUS_CONNECTED
                    if remote_station:
                        remote_station.status = STATUS_CONNECTED
                        remote_station.current_peer_id = station.station_id

                    self._mgr.send_to_station(
                        station.station_id,
                        {
                            "event_type": "call_answered",
                            "callee_id": rid,
                            "accepted_mode": accepted_mode,
                            "sdp": sdp,
                        },
                    )
                    break

            self._mgr.broadcast_station_list()
            return {"status": "connected"}

        if action == "call_reject":
            reason = data.get("reason", "declined")
            for station in self._mgr._stations.values():
                if not station.is_remote and station.current_peer_id == rid:
                    self._mgr.call_log.note_declined(station.station_id, reason)
                    # Partner declined: the outgoing session is over (v2.76.0-beta.7)
                    self._mgr._cancel_ring_timer(station.station_id)
                    self._mgr._drop_sessions(station.station_id)
                    station.status = STATUS_IDLE
                    station.current_peer_id = None
                    self._mgr.send_to_station(
                        station.station_id,
                        {
                            "event_type": "call_rejected",
                            "callee_id": rid,
                            "reason": reason,
                        },
                    )

            if remote_station:
                remote_station.status = STATUS_IDLE
                remote_station.current_peer_id = None

            self._mgr.broadcast_station_list()
            return {"status": "rejected"}

        if action == "renegotiate":
            sdp = data.get("sdp")
            if (
                not isinstance(sdp, dict)
                or sdp.get("type") not in _RENEGOTIATE_TYPES
                or not isinstance(sdp.get("sdp"), str)
                or len(sdp["sdp"]) > _RENEGOTIATE_MAX_SDP
            ):
                return {"status": "invalid"}
            for station in self._mgr._stations.values():
                if not station.is_remote and station.current_peer_id == rid:
                    self._mgr.send_to_station(
                        station.station_id,
                        {
                            "event_type": "renegotiate",
                            "sender_id": rid,
                            "sdp": {"type": sdp["type"], "sdp": sdp["sdp"]},
                        },
                    )
            return {"status": "ok"}

        if action == "call_end":
            reason = data.get("reason", "hangup")
            ended: list[str] = []
            for station in self._mgr._stations.values():
                if not station.is_remote and station.current_peer_id == rid:
                    ended.append(station.station_id)
                    # Partner hung up: forget the session too (v2.76.0-beta.7)
                    self._mgr._cancel_ring_timer(station.station_id)
                    self._mgr._drop_sessions(station.station_id)
                    station.status = STATUS_IDLE
                    station.current_peer_id = None
                    self._mgr.send_to_station(
                        station.station_id,
                        {
                            "event_type": "call_ended",
                            "sender_id": rid,
                            "reason": reason,
                        },
                    )

            if remote_station:
                remote_station.status = STATUS_IDLE
                remote_station.current_peer_id = None

            # The partner hung up: save what was written along here as well
            # (v2.34.2; before, only the side that hung up kept a transcript)
            partner = remote_station.label if remote_station else partner_name
            for sid in ended:
                me = self._mgr.get_station(sid)
                self._mgr._finish_transcript(
                    self._mgr._get_pair_key(sid, rid),
                    {sid, rid},
                    partner,
                    home_text(
                        self._mgr.hass,
                        "transcript_call",
                        first=me.label if me else sid,
                        second=partner,
                    ),
                )

            self._mgr.broadcast_station_list()
            return {"status": "ended"}

        if action == "ice_candidate":
            candidate = data.get("candidate", {})
            for station in self._mgr._stations.values():
                if not station.is_remote and station.current_peer_id == rid:
                    self._mgr.send_to_station(
                        station.station_id,
                        {
                            "event_type": "ice_candidate",
                            "sender_id": rid,
                            "candidate": candidate,
                        },
                    )
            return {"status": "ok"}

        if action == "chat_message":
            text = data.get("text")
            image = data.get("image")
            media = data.get("media")
            direct = data.get("direct") is True
            encrypted = data.get("encrypted")
            if direct and not isinstance(encrypted, dict):
                return {"error": "bad_request"}
            if direct and ext_presence == PRESENCE_INVISIBLE:
                return {"status": "offline"}
            timestamp = data.get("timestamp", time.time())
            # The partner is trusted by secret, but its data still goes into
            # every card: only plain text and inline pictures of sane size
            if text is not None and (not isinstance(text, str) or len(text) > 4000):
                return {"error": "bad_request"}
            if image is not None and (
                not isinstance(image, str)
                or not image.startswith(
                    ("data:image/jpeg;", "data:image/png;", "data:image/webp;")
                )
                or len(image) > SNAPSHOT_MAX_BYTES * 4 // 3 + 64
            ):
                return {"error": "bad_request"}
            if not text and not image and not media and not encrypted:
                return {"error": "bad_request"}
            if not isinstance(timestamp, (int, float)) or isinstance(timestamp, bool):
                timestamp = time.time()
            remote = self._mgr.get_station(rid)

            def recipient(station: StationInfo) -> bool:
                if station.is_remote:
                    return False
                active = (
                    station.connection is not None
                    and station.subscription_id is not None
                )
                if direct:
                    return active and remote is not None and remote.visible_to(
                        station.user_id
                    )
                return station.current_peer_id == rid and (
                    media is None or (active and station.status == STATUS_CONNECTED)
                )

            if media is not None:
                if not self._valid_media_payload(media):
                    return {"error": "bad_request"}
                if not any(recipient(st) for st in self._mgr._stations.values()):
                    return {"status": "offline"}
                if not self._reserve_media(rid):
                    return {"error": "rate_limited"}
                media = await self._mgr._async_store_remote_media(media)
                if media == "bad":
                    return {"error": "bad_request"}
            for station in self._mgr._stations.values():
                if recipient(station):
                    if not direct and text and text.strip():
                        # Like local chat: the partner's lines belong in the transcript
                        self._mgr._session_transcripts.setdefault(
                            self._mgr._get_pair_key(station.station_id, rid),
                            [],
                        ).append(
                            {
                                "sender": remote.label if remote else partner_name,
                                "text": text.strip(),
                                "time": time.time(),
                            }
                        )
                    self._mgr.send_to_station(
                        station.station_id,
                        {
                            "event_type": "chat_message",
                            "sender_id": rid,
                            "text": text,
                            "image": image,
                            "media": media,
                            "timestamp": timestamp,
                            "sender_name": remote.label if remote else partner_name,
                            "direct": direct,
                            "encrypted": encrypted,
                        },
                    )
            return {"status": "ok"}

        if action == "chat_e2ee_consent":
            consent = data.get("consent")
            if consent not in ("request", "accept", "decline", "disable"):
                return {"error": "bad_request"}
            request_id = data.get("request_id")
            if consent != "disable" and (
                not isinstance(request_id, str) or len(request_id) != 32
            ):
                return {"error": "bad_request"}
            remote = self._mgr.get_station(rid)
            if remote is None:
                return {"error": "unavailable"}
            sender_name = (
                remote.label
                if friend
                else str(data.get("sender_name") or "")[:80] or remote.label
            )
            pending = self._mgr._chat_consent_pending()
            await self._mgr.direct_chats.async_load()
            stations = [
                station for station in self._mgr._stations.values()
                if not station.is_remote
                and remote.visible_to(station.user_id)
                and station.connection is not None
                and station.subscription_id is not None
            ]
            if consent in ("accept", "decline"):
                stations = [
                    station for station in stations
                    if pending.get((station.station_id, rid), (0, ""))[1] == request_id
                ]
            elif consent == "disable":
                stations = [
                    station for station in stations
                    if self._mgr.direct_chats.is_e2ee_enabled(
                        self._mgr.owner_key_for_station(station.station_id), rid
                    )
                ]
            if not stations:
                return {"error": "unavailable"}

            if consent in ("accept", "disable"):
                await self._mgr.direct_chats.async_set_e2ee(
                    [(self._mgr.owner_key_for_station(station.station_id), rid)
                     for station in stations],
                    consent == "accept",
                )
            for station in stations:
                station_id = station.station_id
                if consent == "request" and isinstance(request_id, str):
                    pending[rid, station_id] = (time.monotonic() + 600, request_id)
                else:
                    pending.pop((station_id, rid), None)
                    if consent == "disable":
                        pending.pop((rid, station_id), None)
                self._mgr.send_to_station(
                    station_id,
                    {
                        "event_type": "chat_e2ee_consent",
                        "sender_id": rid,
                        "sender_name": sender_name,
                        "action": consent,
                    },
                )
            return {"status": "ok"}

        if action == "transcript_consent":
            consent = data.get("consent")
            if consent not in ("request", "accept", "decline", "stop"):
                return {"error": "bad_request"}
            sender_name = (
                partner_name
                if friend
                else str(data.get("sender_name") or "")[:80] or partner_name
            )
            informed = data.get("analysis_notice") is True
            for station in self._mgr._stations.values():
                if not station.is_remote and station.current_peer_id == rid:
                    if station.status == STATUS_CONNECTED:
                        self._mgr._record_transcript_consent(
                            self._mgr._get_pair_key(station.station_id, rid), rid,
                            {station.station_id}, consent, informed,
                        )
                    self._mgr.send_to_station(
                        station.station_id,
                        {
                            "event_type": "transcript_consent",
                            "analysis_notice": informed,
                            "sender_id": rid,
                            "sender_name": sender_name,
                            "action": consent,
                            "is_conference": False,
                        },
                    )
            return {"status": "ok"}

        if action == "mute_state":
            # The partner muted or unmuted its microphone (v2.27.0)
            muted = data.get("muted")
            if not isinstance(muted, bool):
                return {"error": "bad_request"}
            for station in self._mgr._stations.values():
                if not station.is_remote and station.current_peer_id == rid:
                    self._mgr.send_to_station(
                        station.station_id,
                        {"event_type": "peer_muted", "sender_id": rid, "muted": muted},
                    )
            return {"status": "ok"}

        if action == "transcription":
            text = data.get("text", "")
            is_final = data.get("is_final", True)
            if not isinstance(text, str) or not isinstance(is_final, bool):
                return {"error": "bad_request"}
            for station in self._mgr._stations.values():
                if not station.is_remote and station.current_peer_id == rid:
                    if text.strip() and is_final:
                        # Partner's words belong into the call summary too
                        remote = self._mgr.get_station(rid)
                        self._mgr._session_transcripts.setdefault(
                            self._mgr._get_pair_key(station.station_id, rid),
                            [],
                        ).append(
                            {
                                "sender": remote.label if remote else partner_name,
                                "text": text.strip(),
                                "time": time.time(),
                            }
                        )
                    self._mgr.send_to_station(
                        station.station_id,
                        {
                            "event_type": "transcription",
                            "sender_id": rid,
                            "text": text,
                            "is_final": is_final,
                        },
                    )
            return {"status": "ok"}

        return {"error": "unsupported_action", "action": action}

    async def _async_asymmetric_poll_loop(self) -> None:
        """Background worker polling remote partner when operating in asymmetric reverse mode."""
        _LOGGER.info("Starting asymmetric reverse polling loop for remote federation")
        while self._mgr.asymmetric_reverse and self._mgr.remote_enabled and self._mgr.remote_url:
            try:
                res = await self._mgr.async_send_to_remote(
                    "poll_signals",
                    {"station_id": REMOTE_PARTNER_ID},
                )
                if res is not None and not self._mgr._poll_partner_online:
                    _LOGGER.info("Remote partner reachable again for polling")
                    self._mgr._poll_partner_online = True
                if res and isinstance(res, dict):
                    signals = res.get("signals")
                    if signals and isinstance(signals, list):
                        for sig in signals:
                            if isinstance(sig, dict):
                                await self._mgr.async_handle_remote_signal(
                                    sanitize_remote_payload(sig)
                                )
            except asyncio.CancelledError:
                break
            except Exception as err:  # noqa: BLE001 - keep polling loop alive
                _LOGGER.debug("Error in asymmetric poll iteration: %s", err)

            try:
                await asyncio.sleep(2.5)
            except asyncio.CancelledError:
                break
        _LOGGER.info("Asymmetric reverse polling loop stopped")

