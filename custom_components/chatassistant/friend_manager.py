"""Friends (other Home Assistants and room partners) of the session manager (v2.14.0)."""
from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from datetime import timedelta
import ipaddress
import logging
import re
import secrets
import socket
import time
from typing import TYPE_CHECKING, Any, cast

import aiohttp
from yarl import URL

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_time_interval

from .const import DOMAIN, SIGNAL_FRIENDS_UPDATED, STATUS_IDLE
from .friends import (
    FRIEND_STATION_PREFIX,
    INVITE_TTL,
    Friend,
    InvitePinError,
    clean_name,
    clean_url,
    decode_invite,
    encode_invite_v2,
    generate_invite_pin,
)
from .link_preview import (
    LinkPreviewError,
    _SSRFPinnedResolver,
    _validate_and_pin_url,
    is_public_ip,
)
from .messenger.base import AvailabilityLogger
from .models import StationInfo
from .privacy import redact_sensitive_text
from .versioning import peer_version_info

_LOGGER = logging.getLogger(__name__)


REPAIR_FRIEND_URL = "friend_external_url"


def _friend_request_url(value: Any) -> str | None:
    """Accept HTTPS base URLs with a public IP or fully qualified host name."""
    url = clean_url(value)
    if not url or not url.startswith("https://"):
        return None
    try:
        parsed = URL(url)
        host = (parsed.raw_host or "").rstrip(".")
        if parsed.user is not None or not parsed.port or "%" in host:
            return None
        try:
            ipaddress.ip_address(host)
        except ValueError:
            labels = host.split(".")
            if (
                len(labels) < 2
                or labels[-1] in {"localhost", "local", "internal", "lan", "home", "arpa"}
                or not labels[-1][0:1].isalpha()
                or any(
                    not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                    for label in labels
                )
            ):
                return None
        else:
            if not is_public_ip(host):
                return None
        return str(parsed.with_host(host))
    except ValueError:
        return None


async def _async_friend_addresses(hass: HomeAssistant, url: URL) -> list[str]:
    """Resolve once per request and return only the validated destinations."""
    host = url.raw_host
    if not host or not url.port:
        raise LinkPreviewError("invalid_url")
    resolver = _SSRFPinnedResolver()
    try:
        await _validate_and_pin_url(hass, str(url), resolver=resolver)
        records = await resolver.resolve(host, url.port, socket.AF_UNSPEC)
        return [record["host"] for record in records]
    finally:
        await resolver.close()


@asynccontextmanager
async def async_friend_post(
    hass: HomeAssistant,
    session: aiohttp.ClientSession,
    base: str,
    *,
    json: dict[str, Any],
    timeout: aiohttp.ClientTimeout,
    headers: dict[str, str] | None = None,
) -> AsyncIterator[aiohttp.ClientResponse]:
    """Send only to freshly checked addresses, preserving the HTTPS hostname."""
    checked = _friend_request_url(base)
    if not checked:
        raise LinkPreviewError("invalid_url")
    url = URL(f"{checked}/api/chatassistant/remote_signal")
    # _friend_request_url already requires a host.
    request_headers = {
        **(headers or {}),
        "Host": cast(str, url.host_port_subcomponent),
        "Connection": "close",
    }
    async with asyncio.timeout(timeout.total), AsyncExitStack() as stack:
        addresses = await _async_friend_addresses(hass, url)
        for index, address in enumerate(addresses):
            try:
                response = await stack.enter_async_context(
                    session.post(
                        url.with_host(address),
                        server_hostname=url.raw_host,
                        allow_redirects=False,
                        json=json,
                        timeout=timeout,
                        headers=request_headers,
                    )
                )
            except aiohttp.ClientSSLError:
                raise
            except aiohttp.ClientConnectorError:
                if index + 1 == len(addresses):
                    raise
                continue
            yield response
            return
    raise LinkPreviewError("dns_failed")


if TYPE_CHECKING:
    from homeassistant.core import CALLBACK_TYPE, HomeAssistant

    from .friend_conference import FriendConference
    from .friends import FriendStore

    class _FriendsBase:
        """SessionManager state and operations needed by FriendsMixin."""

        hass: HomeAssistant
        friends: FriendStore
        fconf: FriendConference
        _friends_loaded: bool
        _friend_ping_unsub: CALLBACK_TYPE | None
        _refused_friends: set[str]
        _stations: dict[str, StationInfo]

        def broadcast_station_list(self) -> None: ...
        def get_my_nabu_url(self) -> str: ...
        def _cancel_ring_timer(self, station_id: str) -> None: ...
        def send_to_station(
            self, station_id: str, event_data: dict[str, Any]
        ) -> bool: ...
        async def _async_post_remote(
            self, url_base: str, secret: str, action: str, payload: dict[str, Any],
            timeout: float, queueable: bool, quiet: bool = False,
        ) -> dict[str, Any] | None: ...
else:
    _FriendsBase = object


class FriendsMixin(_FriendsBase):
    """Saving, checking and forgetting friends; part of SessionManager."""

    async def async_setup_friends(self) -> None:
        """Load the friends once, list them and check now and then who is online."""
        if not self._friends_loaded:
            await self.friends.async_load()
            self._friends_loaded = True
        self.sync_friend_stations()
        if self._friend_ping_unsub is None:
            self._friend_ping_unsub = async_track_time_interval(
                self.hass, self._async_ping_friends, timedelta(minutes=5)
            )
        self.hass.async_create_task(self._async_ping_friends())

    def sync_friend_stations(self) -> None:
        """Mirror the saved friends into the station list."""
        wanted = {f.station_id: f for f in self.friends.friends.values() if f.kind == "ha"}
        for station_id in [
            sid for sid in self._stations if sid.startswith(FRIEND_STATION_PREFIX)
        ]:
            if station_id not in wanted:
                self._stations.pop(station_id, None)
        for station_id, friend in wanted.items():
            station = self._stations.get(station_id)
            if station is None:
                self._stations[station_id] = StationInfo(
                    station_id=station_id,
                    name=friend.name,
                    is_remote=True,
                    remote_url=friend.url,
                    remote_provider="friend",
                    status=STATUS_IDLE,
                    friend_id=friend.friend_id,
                    user_id=friend.owner,
                    online=False,
                )
            else:
                station.name = friend.name
                station.remote_url = friend.url
                station.user_id = friend.owner
        self._update_friend_url_issue()
        self.broadcast_station_list()
        # Online sensors per friend come and go with the friends (v2.20.0)
        async_dispatcher_send(self.hass, SIGNAL_FRIENDS_UPDATED)

    def _update_friend_url_issue(self) -> None:
        """Check the return address only for saved Home Assistant peers."""
        has_peers = any(f.kind == "ha" for f in self.friends.friends.values())
        if not has_peers or clean_url(self.get_my_nabu_url()):
            self._clear_friend_url_issue()
            return
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            REPAIR_FRIEND_URL,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=REPAIR_FRIEND_URL,
        )

    def _clear_friend_url_issue(self) -> None:
        """Remove the warning when resolved or unloaded."""
        ir.async_delete_issue(self.hass, DOMAIN, REPAIR_FRIEND_URL)

    async def _async_ping_friends(self, _now: Any = None) -> None:
        """Ask every friend at once whether it is reachable."""
        # Cloud and HA external URLs can change without an entry reload.
        if _now is not None and self._friend_ping_unsub is not None:
            self._update_friend_url_issue()
        friends = [
            f
            for f in self.friends.friends.values()
            if f.kind == "ha" and f.friend_id not in self._refused_friends
        ]
        if not friends:
            return
        results = await asyncio.gather(
            *(
                self._async_post_remote(
                    f.url, f.secret, "ping", {"sender_id": "system"}, 8,
                    queueable=False, quiet=True,
                )
                for f in friends
            )
        )
        changed = False
        avail_map: dict[str, AvailabilityLogger] = getattr(
            self, "_friend_availability", {}
        )
        if not hasattr(self, "_friend_availability"):
            self._friend_availability = avail_map
        for friend, res in zip(friends, results, strict=True):
            if res and res.get("status") == "unauthorized":
                # The other side no longer knows us: stop knocking, or its
                # IP ban would count every ping as a wrong login
                self._refused_friends.add(friend.friend_id)
            station = self._stations.get(friend.station_id)
            if station is None:
                continue
            online = bool(res and res.get("status") == "ok")
            tracker = avail_map.setdefault(
                friend.friend_id,
                AvailabilityLogger(_LOGGER, f"Friend {friend.name or friend.friend_id}"),
            )
            if online:
                tracker.set_available()
            else:
                tracker.set_unavailable(str((res or {}).get("status") or "unreachable"))
            avail = "offline"
            if online and res is not None:
                station.last_seen = time.time()
                raw_avail = str(res.get("availability") or "online")
                avail = raw_avail if raw_avail in ("online", "away", "dnd") else "online"
            elif res and res.get("availability") == "hidden":
                avail = "hidden"
            if station.online != online or station.availability != avail:
                station.online = online
                station.availability = avail
                changed = True
            if online and res is not None and self._apply_peer_version(station, res):
                changed = True
        if changed:
            self.broadcast_station_list()

    @staticmethod
    def _apply_peer_version(station: StationInfo, res: dict[str, Any]) -> bool:
        """Remember the version a friend reported; True if it changed (v2.49.0)."""
        info = peer_version_info(res)
        if (
            station.version == info["version"]
            and station.protocol == info["protocol"]
            and station.min_protocol == info["min_protocol"]
            and station.features == info["features"]
        ):
            return False
        station.version = info["version"]
        station.protocol = info["protocol"]
        station.min_protocol = info["min_protocol"]
        station.features = info["features"]
        return True

    def create_friend_invite(self, user_id: str | None, shared: bool, my_name: str) -> dict[str, Any]:
        """One-time PIN-encrypted CAF2 invite code, valid for INVITE_TTL."""
        url = clean_url(self.get_my_nabu_url())
        if not url:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="no_external_url",
            )
        token = self.friends.create_invite(None if shared else user_id)
        pin = generate_invite_pin()
        code = encode_invite_v2(url, token, clean_name(my_name, "Home Assistant"), pin)
        return {"code": code, "pin": pin, "expires": time.time() + INVITE_TTL}

    async def async_accept_friend_invite(
        self,
        code: str,
        user_id: str | None,
        shared: bool,
        my_name: str,
        name: str | None = None,
        pin: str | None = None,
    ) -> Friend:
        """Redeem an invite at the other Home Assistant and save the friend."""
        try:
            invite = decode_invite(code, pin=pin)
        except InvitePinError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key=err.code,
            ) from err
        if invite is None:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="invalid_code",
            )
        my_url = clean_url(self.get_my_nabu_url())
        if not my_url:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="no_external_url",
            )
        if my_url == invite["url"]:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="own_code",
            )
        session = async_get_clientsession(self.hass)
        result: Any = None
        try:
            async with async_friend_post(
                self.hass,
                session,
                invite["url"],
                json={
                    "action": "friend_request",
                    "token": invite["token"],
                    "url": my_url,
                    "name": clean_name(my_name, "Home Assistant"),
                },
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status == 200:
                    result = await resp.json()
        except (aiohttp.ClientError, LinkPreviewError, TimeoutError, ValueError) as err:
            _LOGGER.warning(
                "Friend invite could not be redeemed: %s",
                redact_sensitive_text(err, url=invite["url"]) or type(err).__name__,
            )
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="unreachable",
            ) from None
        secret = result.get("secret") if isinstance(result, dict) else None
        if not isinstance(secret, str) or not 32 <= len(secret) <= 200:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="invite_refused",
            )
        try:
            friend = self.friends.add(
                name or invite["name"], invite["url"], secret, None if shared else user_id
            )
        except ValueError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="too_many_friends",
            ) from err
        self._refused_friends.discard(friend.friend_id)
        self.sync_friend_stations()
        self.hass.async_create_task(self._async_ping_friends())
        return friend

    def handle_friend_request(self, data: dict[str, Any]) -> dict[str, Any] | None:
        """The other side redeems our invite: answer with the friendship secret."""
        token = data.get("token")
        url = _friend_request_url(data.get("url"))
        if not isinstance(token, str) or not url:
            return None
        if any(
            friend.kind == "ha" and _friend_request_url(friend.url) == url
            for friend in self.friends.friends.values()
        ):
            return None
        invite = self.friends.redeem_invite(token)
        if invite is None:
            return None
        secret = secrets.token_urlsafe(32)
        try:
            friend = self.friends.add(data.get("name"), url, secret, invite.get("owner"))
        except ValueError:
            return None
        self.sync_friend_stations()
        station = self._stations.get(friend.station_id)
        if station:
            station.online = True
            station.last_seen = time.time()
        for local in self._stations.values():
            if not local.is_remote and station and station.visible_to(local.user_id):
                self.send_to_station(
                    local.station_id, {"event_type": "friend_added", "name": friend.name}
                )
        self.broadcast_station_list()
        return {"status": "ok", "secret": secret}

    def friend_for_user(self, friend_id: str, user_id: str | None) -> Friend | None:
        """A friend the user may see."""
        friend = self.friends.friends.get(friend_id)
        if friend is None or (friend.owner is not None and friend.owner != user_id):
            return None
        return friend

    def update_friend(
        self,
        friend: Friend,
        name: str | None = None,
        shared: bool | None = None,
        visibility: str | None = None,
    ) -> None:
        """Rename a friend, move it to shared contacts, or update presence visibility."""
        self.friends.update(friend, name=name, shared=shared, visibility=visibility)
        self.sync_friend_stations()
        self.notify_friends_changed()

    def add_room_friend(self, name: str, room_id: str, owner: str | None) -> Friend:
        """Save a room partner (v2.15.0)."""
        try:
            friend = self.friends.add_room(name, room_id, owner)
        except ValueError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="too_many_friends",
            ) from err
        self.notify_friends_changed()
        return friend

    def notify_friends_changed(self) -> None:
        """Cards reload their friends list (room friends are not stations)."""
        for station in self._stations.values():
            if not station.is_remote:
                self.send_to_station(station.station_id, {"event_type": "friends_changed"})

    async def async_remove_friend(self, friend: Friend) -> None:
        """Forget a friend here and tell the other side, so it stops calling."""
        url, secret = friend.url, friend.secret
        self._forget_friend(friend)
        if friend.kind != "ha":
            return
        await self._async_post_remote(
            url, secret, "friend_removed", {"sender_id": "system"}, 10,
            queueable=False, quiet=True,
        )

    def _forget_friend(self, friend: Friend) -> None:
        """Drop a friend and end a call with it."""
        self.fconf.forget_friend(friend)
        for station in self._stations.values():
            if not station.is_remote and station.current_peer_id == friend.station_id:
                station.status = STATUS_IDLE
                station.current_peer_id = None
                self.send_to_station(
                    station.station_id,
                    {"event_type": "call_ended", "sender_id": friend.station_id, "reason": "hangup"},
                )
        self._cancel_ring_timer(friend.station_id)
        self._refused_friends.discard(friend.friend_id)
        if hasattr(self, "_friend_availability"):
            self._friend_availability.pop(friend.friend_id, None)
        self.friends.remove(friend)
        self.sync_friend_stations()
        self.notify_friends_changed()
