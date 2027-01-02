"""Private chat backgrounds for authenticated Home Assistant users."""

from __future__ import annotations

import asyncio
from base64 import b64decode, b64encode
from collections.abc import Callable
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from sqlite3 import Error as ArchiveError
from typing import TypedDict
from urllib.parse import parse_qs

from aiohttp import web
from PIL import Image

from homeassistant.components.http.const import KEY_HASS_USER
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.http import HomeAssistantView
from homeassistant.helpers.storage import Store
from homeassistant.util.hass_dict import HassKey

from .access import CHAT, MESSENGER
from .messenger.telegram_user import TelegramUserModule
from .runtime_data import ChatAssistantRuntimeData, get_runtime_data
from .texts import home_text

MAX_BYTES = 500_000
MAX_SIDE = 1920
MAX_OVERRIDES = 32
_DEFAULT = "default"
_ARCHIVE_PREFIX = "archive:"


class Background(TypedDict):
    """Stored image and independent wallpaper opacity."""

    image: str
    opacity: int


type Backgrounds = dict[str, dict[str, Background]]


def _sanitize_image(data: bytes) -> str:
    """Decode and strip metadata from a bounded, browser-prepared image."""
    with Image.open(BytesIO(data), formats=("JPEG",)) as image:
        if not (0 < max(image.size) <= MAX_SIDE):
            raise ValueError
        image.load()
        with image.convert("RGB") as rgb:
            rgb.info.clear()
            for quality in (85, 65, 45, 25):
                with BytesIO() as output:
                    rgb.save(output, format="JPEG", quality=quality)
                    if len(value := output.getvalue()) <= MAX_BYTES:
                        return b64encode(value).decode("ascii")
    raise ValueError


class ChatBackgroundStore:
    """Serialize changes, preserving the last durable setting on write failure."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.storage = Store[Backgrounds](
            hass,
            1,
            "chatassistant.chat_backgrounds",
            private=True,
            atomic_writes=True,
            serialize_in_event_loop=False,
        )
        self.lock = asyncio.Lock()
        self.data: Backgrounds | None = None
        self._restore: Backgrounds | None = None

    async def async_load(self) -> Backgrounds:
        """Return the current snapshot; callers must not mutate it."""
        if self._restore is not None:
            await self.async_restore(self._restore)
        if self.data is None:
            self.data = await self.storage.async_load() or {}
        return self.data

    async def async_save(self, data: Backgrounds) -> bool:
        """Confirm durability because HA Store logs write errors without raising."""
        self.data = None
        await self.storage.async_save(data)
        persisted = await self.storage.async_load() or {}
        self.data = persisted
        return await self.storage.hass.async_add_executor_job(
            dict.__eq__, persisted, data
        )

    async def async_restore(self, data: Backgrounds) -> None:
        """Undo a rejected write before this store can serve another request."""
        self._restore = data
        if not await self.async_save(data):
            raise HomeAssistantError
        self._restore = None

    async def async_remove(self) -> None:
        """Remove the persisted settings when the integration is removed."""
        async with self.lock:
            await self.storage.async_remove()
            self.data = None
            self._restore = None


_STORE = HassKey[ChatBackgroundStore]("chatassistant.chat_backgrounds")


def _archive_key(reference: str) -> str | None:
    return f"{_ARCHIVE_PREFIX}{reference}" if reference else None


def background_store(hass: HomeAssistant) -> ChatBackgroundStore:
    """Return the same store across entry reloads."""
    if _STORE not in hass.data:
        hass.data[_STORE] = ChatBackgroundStore(hass)
    return hass.data[_STORE]


@dataclass(frozen=True, slots=True)
class Scope:
    """Request scope; station IDs prove access but never identify a user bucket."""

    kind: str
    chat: str
    station: str
    module: str

    @classmethod
    def parse(cls, header: str) -> Scope:
        """Parse the bounded scope header without placing identifiers in URLs."""
        if len(header) > 4096:
            raise ValueError
        fields = parse_qs(header, strict_parsing=True, max_num_fields=4)
        if any(len(values) != 1 or len(values[0]) > 512 for values in fields.values()):
            raise ValueError
        return cls(
            *(
                fields.get(field, [""])[0]
                for field in ("kind", "chat", "station", "module")
            )
        )

    def key(
        self, runtime: ChatAssistantRuntimeData, user_id: str, *, admin: bool
    ) -> str | None:
        """Resolve the key only under the current grants."""
        manager = runtime.session_manager
        access = manager.access
        if self.kind == "default":
            return _DEFAULT if access.allows(user_id, CHAT, MESSENGER) else None
        if self.kind == "direct" and self.chat and access.allows(user_id, CHAT):
            station = manager.get_station(self.station)
            peer = manager.get_station(self.chat)
            if (
                station is not None
                and not station.is_remote
                and station.user_id == user_id
                and self.station != self.chat
                and peer is not None
                and peer.visible_to(user_id)
            ):
                return sha256(f"direct:{self.chat}".encode()).hexdigest()
        if (
            self.kind == "messenger"
            and self.module
            and self.chat
            and access.allows(user_id, MESSENGER)
        ):
            hub = runtime.messenger_hub
            if self.is_archive(runtime):
                return (
                    _archive_key(
                        hub.chat_reference(f"archive:{self.module}", self.chat)
                    )
                    if admin
                    else None
                )
            module = hub.modules.get(self.module)
            if module is not None and (
                admin
                or (
                    isinstance(module, TelegramUserModule)
                    and self.module == "telegram"
                    and self.chat in hub.child_contacts(user_id, module.account_id)
                )
            ):
                account = hub.wallpaper_account(module)
                return hub.chat_reference(f"{self.module}:{account}", self.chat) or None
        return None

    def is_archive(self, runtime: ChatAssistantRuntimeData) -> bool:
        """Identify imported chats and chats only reachable from the archive."""
        return self.kind == "messenger" and (
            self.chat.startswith("import_")
            or self.module not in runtime.messenger_hub.modules
        )


class ChatBackgroundView(HomeAssistantView):
    """Read or replace only the current user's authenticated background."""

    url = "/api/chatassistant/chat_background"
    name = "api:chatassistant:chat_background"
    requires_auth = True

    def __init__(self, hass: HomeAssistant) -> None:
        self._hass = hass

    def _error(self, status: int, code: str) -> web.Response:
        return web.json_response(
            {"code": code, "message": home_text(self._hass, f"chat_background_{code}")},
            status=status,
            headers={"Cache-Control": "no-store"},
        )

    async def _handle(self, request: web.Request) -> web.Response:
        try:
            return await self._async_request(request)
        except (HomeAssistantError, OSError, ArchiveError):
            return self._error(503, "unavailable")

    async def _async_request(self, request: web.Request) -> web.Response:
        hass = self._hass
        runtime = get_runtime_data(hass)
        if runtime is None or hass.is_stopping:
            return self._error(503, "unavailable")
        user = request.get(KEY_HASS_USER)
        if (
            not request.headers.get("Authorization", "").lower().startswith("bearer ")
            or request.query_string
            or user is None
            or not user.is_active
            or user.system_generated
        ):
            return self._error(403, "denied")
        try:
            scope = Scope.parse(request.headers.get("X-ChatAssistant-Background", ""))
        except ValueError:
            return self._error(400, "invalid")
        access = runtime.session_manager.access
        revision = access.revision(user.id)

        def current_key() -> str | None:
            if (
                get_runtime_data(hass) is not runtime
                or hass.is_stopping
                or not user.is_active
                or access.revision(user.id) != revision
            ):
                return None
            return scope.key(runtime, user.id, admin=user.is_admin)

        key = current_key()
        if key is None:
            return self._error(403, "denied")
        if scope.is_archive(
            runtime
        ) and not await runtime.messenger_hub.archive.async_get_messages(
            scope.module, scope.chat, limit=1
        ):
            return self._error(403, "denied")
        image: str | None = None
        opacity = 0
        if request.method == "PUT":
            try:
                opacity = int(request.headers.get("X-ChatAssistant-Opacity", ""))
                if not 0 <= opacity <= 100:
                    raise ValueError
                buffer = bytearray()
                async for chunk in request.content.iter_chunked(65536):
                    buffer.extend(chunk)
                    if len(buffer) > MAX_BYTES:
                        return self._error(413, "invalid")
                if buffer:
                    image = await hass.async_add_executor_job(
                        _sanitize_image, bytes(buffer)
                    )
            except (ValueError, OSError, Image.DecompressionBombError):
                return self._error(400, "invalid")
        store = background_store(hass)
        if request.method != "GET":
            # HA cancels HTTP handlers on disconnect. The transaction must keep
            # the lock until the atomic write and read-back have both finished.
            return await asyncio.shield(
                hass.async_create_task(
                    self._async_update(
                        store,
                        user.id,
                        key,
                        current_key,
                        request.method == "DELETE",
                        image,
                        opacity,
                        runtime,
                    ),
                    "chatassistant background write",
                )
            )
        async with store.lock:
            data = await store.async_load()
            if current_key() != key:
                return self._error(403, "denied")
            records = data.get(user.id, {})
            selected = key if key in records else _DEFAULT
            background = records.get(selected)
            headers = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}
            if background is None:
                return web.Response(status=204, headers=headers)
            body = await hass.async_add_executor_job(b64decode, background["image"])
            if current_key() != key:
                return self._error(403, "denied")
            return web.Response(
                body=body,
                content_type="image/jpeg",
                headers={
                    **headers,
                    "X-ChatAssistant-Opacity": str(background["opacity"]),
                    "X-ChatAssistant-Inherited": str(selected != key).lower(),
                },
            )

    async def _async_update(
        self,
        store: ChatBackgroundStore,
        user_id: str,
        key: str,
        current_key: Callable[[], str | None],
        delete: bool,
        image: str | None,
        opacity: int,
        runtime: ChatAssistantRuntimeData,
    ) -> web.Response:
        try:
            return await self._async_update_locked(
                store, user_id, key, current_key, delete, image, opacity, runtime
            )
        except (HomeAssistantError, OSError, ArchiveError):
            return self._error(503, "unavailable")

    async def _async_update_locked(
        self,
        store: ChatBackgroundStore,
        user_id: str,
        key: str,
        current_key: Callable[[], str | None],
        delete: bool,
        image: str | None,
        opacity: int,
        runtime: ChatAssistantRuntimeData,
    ) -> web.Response:
        async with store.lock:
            data = await store.async_load()
            if current_key() != key:
                return self._error(403, "denied")
            records = data.get(user_id, {})
            updated = dict(records)
            if delete:
                if key not in updated:
                    return web.Response(
                        status=204, headers={"Cache-Control": "no-store"}
                    )
                del updated[key]
            else:
                if image is None and key not in updated:
                    return self._error(400, "invalid")
                if (
                    key != _DEFAULT
                    and key not in updated
                    and len(updated) - int(_DEFAULT in updated) >= MAX_OVERRIDES
                ):
                    await self._async_prune_archives(runtime, updated)
                    if current_key() != key:
                        return self._error(403, "denied")
                    if len(updated) - int(_DEFAULT in updated) >= MAX_OVERRIDES:
                        return self._error(409, "limit")
                updated[key] = {
                    "image": image if image is not None else updated[key]["image"],
                    "opacity": opacity,
                }
            new_data = dict(data)
            if updated:
                new_data[user_id] = updated
            else:
                new_data.pop(user_id, None)
            try:
                saved = await store.async_save(new_data)
            finally:
                denied = current_key() != key
                if denied:
                    # Keep the lock through compensation so no request can see
                    # the rejected snapshot or use it as the base of a write.
                    await store.async_restore(data)
            if denied:
                return self._error(403, "denied")
            if not saved:
                return self._error(503, "unavailable")
            return web.Response(status=204, headers={"Cache-Control": "no-store"})

    async def _async_prune_archives(
        self, runtime: ChatAssistantRuntimeData, records: dict[str, Background]
    ) -> None:
        archive_keys = {key for key in records if key.startswith(_ARCHIVE_PREFIX)}
        if not archive_keys:
            return
        hub = runtime.messenger_hub

        def reference(module: str, chat: str) -> str | None:
            return _archive_key(hub.chat_reference(f"archive:{module}", chat))

        # Don't erase anything if the fingerprint key is temporarily missing.
        if reference("archive", "probe") is None:
            return
        live = await hub.archive.async_matching_chat_references(reference, archive_keys)
        for key in archive_keys - live:
            del records[key]

    get = put = delete = _handle
