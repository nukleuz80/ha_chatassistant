"""Action ``send_messenger_message``: automations write to a chat (#771).

Only administrators and automations without a user may send. Every contact
is resolved and the picture is taken before the first message leaves, so a
typo never sends half of the messages. A send with an unclear result is
never repeated.
"""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from io import BytesIO
import logging
import time
from typing import TYPE_CHECKING, Final

import aiohttp
from PIL import Image

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.selector import SelectOptionDict
from homeassistant.helpers.service import (
    async_register_admin_service,
    async_set_service_schema,
)
from homeassistant.util.hass_dict import HassKey
from homeassistant.util.json import JsonValueType

from .const import CONF_ACTION_CONTACTS, DOMAIN, SNAPSHOT_MAX_BYTES, STATUS_CONNECTED
from .messenger import MessengerHub
from .messenger.base import (
    MessengerError,
    MessengerModule,
    MessengerSendUnconfirmedError,
    OutgoingMedia,
)
from .messenger.discord import MAX_TEXT as DISCORD_MAX_TEXT, split_text
from .messenger.matrix import MatrixModule
from .messenger.whatsapp_waha import WahaWhatsAppModule
from .runtime_data import ChatAssistantConfigEntry
from .voice_messenger import LIST_LIMIT, LIST_TIMEOUT, SEND_TIMEOUT, listable, norm

_LOGGER = logging.getLogger(__name__)

SERVICE_SEND_MESSENGER: Final = "send_messenger_message"
MESSENGERS: Final = {
    "whatsapp": "WhatsApp",
    "telegram": "Telegram",
    "signal": "Signal",
    "matrix": "Matrix",
    "discord": "Discord",
    "playstation": "PlayStation",
}
# Text and picture are separate messages there
_SEPARATE_PICTURE: Final = frozenset({"playstation"})
RATE_LIMIT: Final = 20
RATE_WINDOW: Final = 60.0
MAX_CONTACTS: Final = 20
MESSAGE_MAX: Final = 4096
CAMERA_TIMEOUT: Final = 10
MEDIA_TIMEOUT: Final = 90
_IMAGES: Final = {"image/jpeg": b"\xff\xd8\xff", "image/png": b"\x89PNG\r\n\x1a\n"}


@dataclass(slots=True)
class _Limit:
    """Pending parts keep their slots until attempted or released."""

    sent: deque[float] = field(default_factory=deque)
    pending: int = 0

    def reserve(self, count: int) -> None:
        now = time.monotonic()
        while self.sent and now - self.sent[0] >= RATE_WINDOW:
            self.sent.popleft()
        if len(self.sent) + self.pending + count > RATE_LIMIT:
            raise _invalid("messenger_action_rate_limit", limit=str(RATE_LIMIT))
        self.pending += count


_SENT: HassKey[_Limit] = HassKey(f"{DOMAIN}_action_sent")

SEND_ERRORS = (
    MessengerError,
    HomeAssistantError,
    TimeoutError,
    OSError,
    ValueError,
    aiohttp.ClientError,
)

SCHEMA = vol.Schema(
    {
        vol.Required("messenger"): vol.In(list(MESSENGERS)),
        vol.Required("contact"): vol.All(
            cv.ensure_list,
            [vol.All(cv.string, vol.Length(min=1, max=200))],
            vol.Length(min=1, max=MAX_CONTACTS),
        ),
        vol.Optional("message", default=""): vol.All(
            cv.string, vol.Length(max=MESSAGE_MAX)
        ),
        vol.Optional("camera_entity"): cv.entity_domain("camera"),
    }
)


@dataclass(frozen=True, slots=True)
class Chat:
    """One chat of the chosen messenger."""

    chat_id: str
    name: str


def _invalid(key: str, **placeholders: str) -> ServiceValidationError:
    return ServiceValidationError(
        translation_domain=DOMAIN,
        translation_key=key,
        translation_placeholders=placeholders or None,
    )


def _failed(key: str, **placeholders: str) -> HomeAssistantError:
    return HomeAssistantError(
        translation_domain=DOMAIN,
        translation_key=key,
        translation_placeholders=placeholders or None,
    )


def chosen_contacts(
    options: Mapping[str, object], key: str | None = None
) -> list[tuple[str, Chat]]:
    """Chats an administrator offered to automations, as (messenger, chat)."""
    saved = options.get(CONF_ACTION_CONTACTS)
    if not isinstance(saved, list):
        return []
    chats: list[tuple[str, Chat]] = []
    for item in saved:
        if not isinstance(item, Mapping):
            continue
        module, chat_id = str(item.get("module") or ""), str(item.get("id") or "")
        if module in MESSENGERS and chat_id and key in (None, module):
            chats.append((module, Chat(chat_id, str(item.get("name") or chat_id))))
    return chats


async def async_list_chats(module: MessengerModule) -> list[Chat]:
    """Offer named chats, excluding invitations."""
    async with asyncio.timeout(LIST_TIMEOUT):
        chats = await module.async_list_chats(LIST_LIMIT)
    return [
        Chat(str(chat["id"]), str(chat["name"]))
        for chat in chats
        if listable(chat) and not chat.get("invite")
    ]


def _match(text: str, known: list[Chat]) -> Chat | None:
    """IDs win over names; a name must mean exactly one chat."""
    if chat := next((c for c in known if c.chat_id == text), None):
        return chat
    wanted = norm(text)
    named = {c.chat_id: c for c in known if wanted and norm(c.name) == wanted}
    if len(named) > 1:
        raise _invalid("messenger_action_ambiguous", count=str(len(named)))
    return next(iter(named.values()), None)


def _check_room(module: MessengerModule, chat_id: str) -> None:
    if isinstance(module, MatrixModule) and not module.is_joined(chat_id):
        raise _invalid("messenger_action_unknown", messenger=module.name)


def _resolve(
    module: MessengerModule, contacts: Sequence[str], chosen: list[Chat]
) -> list[tuple[str, Chat]]:
    """Only approved recipients, retaining input positions for private errors."""
    found: dict[str, tuple[str, Chat]] = {}
    for position, query in enumerate(contacts, 1):
        chat = _match(query.strip(), chosen)
        if chat is None:
            raise _invalid("messenger_action_unknown", messenger=module.name)
        _check_room(module, chat.chat_id)
        key = (
            module.canonical_chat_id(chat.chat_id)
            if isinstance(module, WahaWhatsAppModule)
            else chat.chat_id
        )
        found.setdefault(key, (str(position), chat))
    return list(found.values())


def _valid_image(data: bytes, mime: str) -> bool:
    """Decode off the event loop to reject incomplete snapshots."""
    try:
        with Image.open(BytesIO(data), formats=[mime.split("/")[1].upper()]) as image:
            image.load()
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return False
    return True


async def _snapshot(hass: HomeAssistant, entity_id: str) -> OutgoingMedia:
    """A current picture of the camera, within the snapshot limit."""
    try:
        from homeassistant.components.camera import async_get_image

        async with asyncio.timeout(CAMERA_TIMEOUT):
            image = await async_get_image(hass, entity_id)
    except (HomeAssistantError, OSError, ImportError, aiohttp.ClientError):
        raise _failed("messenger_action_camera", camera=entity_id) from None
    return await async_validate_picture(hass, entity_id, image.content, image.content_type)


async def async_validate_picture(
    hass: HomeAssistant, entity_id: str, content: bytes, content_type: str
) -> OutgoingMedia:
    """Share size, signature and decode checks with doorbell pictures."""
    mime = content_type.split(";")[0].strip().lower()
    magic = _IMAGES.get(mime)
    if (
        magic is None
        or not content.startswith(magic)
        or len(content) > SNAPSHOT_MAX_BYTES
        or not await hass.async_add_executor_job(_valid_image, content, mime)
    ):
        raise _failed("messenger_action_picture", camera=entity_id)
    name = "snapshot.jpg" if mime == "image/jpeg" else "snapshot.png"
    return OutgoingMedia(content, name, mime, "photo")


def _emit(hub: MessengerHub, module: MessengerModule, sent: object) -> str:
    """Show the message in open cards and return its ID."""
    if not isinstance(sent, Mapping) or sent.get("id") is None:
        return ""
    hub.emit({"type": "sent", "module": module.key, "message": dict(sent)})
    return str(sent["id"])


async def async_send_messenger_message(call: ServiceCall) -> ServiceResponse:
    """Run separately so unloading cancels the send, never the calling script."""
    entries = call.hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries:
        raise _invalid("not_loaded")
    entry: ChatAssistantConfigEntry = entries[0]
    hub = entry.runtime_data.messenger_hub
    task = entry.async_create_background_task(
        call.hass, _deliver(call, entry), "chatassistant messenger action"
    )
    hub.action_tasks.add(task)
    try:
        return await task
    except asyncio.CancelledError:
        if (current := asyncio.current_task()) and current.cancelling():
            raise
        raise _failed("not_loaded") from None
    finally:
        hub.action_tasks.discard(task)


async def _deliver(
    call: ServiceCall, entry: ChatAssistantConfigEntry
) -> ServiceResponse:
    """Check all targets and reserve the complete batch before sending."""
    return await _send(
        call.hass,
        entry,
        str(call.data["messenger"]),
        call.data["contact"],
        str(call.data.get("message") or "").strip(),
        camera=str(call.data.get("camera_entity") or ""),
    )


async def async_send_ring(
    hass: HomeAssistant, targets: list[str], text: str, picture: OutgoingMedia | None
) -> list[str]:
    """Send once per approved chat. Only anonymous outcomes go to the recorder."""
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    results: list[str] = []
    seen: set[tuple[str, str]] = set()
    for target in targets:
        key, _, chat_id = target.partition(":")
        try:
            if not entries:
                raise _invalid("not_loaded")
            entry: ChatAssistantConfigEntry = entries[0]
            module = entry.runtime_data.messenger_hub.modules.get(key)
            if not any(
                chat.chat_id == chat_id
                for _, chat in chosen_contacts(entry.options, key)
            ):
                raise _invalid("messenger_action_unknown", messenger=key)
            canonical = (
                module.canonical_chat_id(chat_id)
                if isinstance(module, WahaWhatsAppModule)
                else chat_id
            )
            if (key, canonical) in seen:
                results.append("duplicate")
                continue
            seen.add((key, canonical))
            # Some providers require a separate text message for a caption.
            media = (
                picture
                if (
                    module
                    and "media_send" in module.capabilities
                    and key not in _SEPARATE_PICTURE
                )
                else None
            )
            await _send(hass, entry, key, [chat_id], text, media=media)
        except Exception as err:  # noqa: BLE001 - isolate provider failures
            _LOGGER.warning("Ring message failed (%s)", type(err).__name__)
            results.append("failed")
        else:
            results.append("sent")
    return results


async def _send(
    hass: HomeAssistant,
    entry: ChatAssistantConfigEntry,
    key: str,
    contacts: Sequence[str],
    text: str,
    *,
    camera: str = "",
    media: OutgoingMedia | None = None,
) -> ServiceResponse:
    """Shared resolution, reservation, delivery and error handling."""
    hub = entry.runtime_data.messenger_hub
    if not text and not camera and not media:
        raise _invalid("messenger_action_empty")
    module = hub.modules.get(key)
    if module is None:
        raise _invalid("messenger_action_disabled", messenger=MESSENGERS[key])
    if module.status != STATUS_CONNECTED:
        raise _failed("messenger_action_offline", messenger=module.name)
    if camera and "media_send" not in module.capabilities:
        raise _invalid("messenger_action_no_picture", messenger=module.name)
    chosen = [chat for _, chat in chosen_contacts(entry.options, key)]
    chats = _resolve(module, contacts, chosen)
    if (camera or media) and key == "discord" and len(text) > DISCORD_MAX_TEXT:
        raise _invalid("messenger_action_caption", limit=str(DISCORD_MAX_TEXT))
    if camera:
        media = await _snapshot(hass, camera)
    parts: list[tuple[OutgoingMedia | None, str]]
    if media:
        parts = [(media, "" if key in _SEPARATE_PICTURE else text)]
        if text and key in _SEPARATE_PICTURE:
            parts.append((None, text))
    else:
        texts = split_text(text) if key == "discord" else [text]
        parts = [(None, part) for part in texts]

    results: list[JsonValueType] = []
    failed: list[str] = []
    unclear: list[str] = []
    partial: list[str] = []
    errors: tuple[type[Exception], ...] = SEND_ERRORS
    if key == "telegram":
        # The connected Telegram client has already loaded Telethon.
        from telethon.errors import RPCError

        errors = (*errors, RPCError)
    limit = hass.data.setdefault(_SENT, _Limit())
    remaining = len(chats) * len(parts)
    limit.reserve(remaining)
    try:
        for position, chat in chats:
            message_id = ""
            for index, (picture, body) in enumerate(parts):
                if (
                    hub.modules.get(key) is not module
                    or module.status != STATUS_CONNECTED
                ):
                    raise _failed("messenger_action_offline", messenger=module.name)
                _check_room(module, chat.chat_id)
                remaining -= 1
                limit.pending -= 1
                limit.sent.append(time.monotonic())
                try:
                    if picture is not None:
                        async with asyncio.timeout(MEDIA_TIMEOUT):
                            sent = await module.async_send_media(
                                chat.chat_id, picture, body
                            )
                    else:
                        async with asyncio.timeout(SEND_TIMEOUT):
                            sent = await module.async_send_text(
                                chat.chat_id, body, None
                            )
                except errors as err:
                    _LOGGER.debug(
                        "Automation send via %s failed (%s)", key, type(err).__name__
                    )
                    if index:
                        partial.append(position)
                    if isinstance(err, MessengerSendUnconfirmedError | TimeoutError):
                        unclear.append(position)
                    elif not index:
                        failed.append(position)
                    break
                message_id = _emit(hub, module, sent) or message_id
            else:
                results.append(
                    {
                        "messenger": key,
                        "chat_id": chat.chat_id,
                        "message_id": message_id,
                    }
                )
    finally:
        limit.pending -= remaining
    if failed or unclear or partial:
        raise _failed(
            "messenger_action_failed",
            failed=", ".join(failed) or "-",
            unclear=", ".join(unclear) or "-",
            partial=", ".join(partial) or "-",
            sent=str(len(results)),
        )
    return {"messages": results}


def async_update_contact_selector(
    hass: HomeAssistant, options: Mapping[str, object]
) -> None:
    """Offer exactly the chosen chats in the action editor."""
    if not hass.services.has_service(DOMAIN, SERVICE_SEND_MESSENGER):
        return
    choices: list[SelectOptionDict] = [
        {"value": chat.chat_id, "label": f"{chat.name} · {MESSENGERS[module]}"}
        for module, chat in chosen_contacts(options)
    ]
    async_set_service_schema(
        hass,
        DOMAIN,
        SERVICE_SEND_MESSENGER,
        {
            "fields": {
                "messenger": {
                    "required": True,
                    "selector": {
                        "select": {
                            "options": list(MESSENGERS),
                            "translation_key": "action_messenger",
                        }
                    },
                },
                "contact": {
                    "required": True,
                    "selector": {
                        "select": {
                            "options": choices,
                            "multiple": True,
                            "custom_value": True,
                        }
                    },
                },
                "message": {"selector": {"text": {"multiline": True}}},
                "camera_entity": {"selector": {"entity": {"domain": "camera"}}},
            }
        },
    )


def async_setup_messenger_action(hass: HomeAssistant) -> None:
    """Register the action; administrators and automations only."""
    async_register_admin_service(
        hass,
        DOMAIN,
        SERVICE_SEND_MESSENGER,
        async_send_messenger_message,
        SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
