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
from dataclasses import dataclass
import logging
import time
from typing import TYPE_CHECKING, Final

import aiohttp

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
from .runtime_data import require_runtime_data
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
_SENT: HassKey[deque[float]] = HassKey(f"{DOMAIN}_action_sent")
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


def chosen_contacts(options: Mapping[str, object], key: str | None = None) -> list[
    tuple[str, Chat]
]:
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


def _options(hass: HomeAssistant) -> Mapping[str, object]:
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    return entries[0].options if entries else {}


async def async_list_chats(module: MessengerModule) -> list[Chat]:
    """Named chats of one messenger, as the voice route sees them."""
    async with asyncio.timeout(LIST_TIMEOUT):
        chats = await module.async_list_chats(LIST_LIMIT)
    return [Chat(str(chat["id"]), str(chat["name"])) for chat in chats if listable(chat)]


def _match(text: str, known: list[Chat]) -> Chat | None:
    """IDs win over names; a name must mean exactly one chat."""
    if chat := next((c for c in known if c.chat_id == text), None):
        return chat
    wanted = norm(text)
    named = {c.chat_id: c for c in known if wanted and norm(c.name) == wanted}
    if len(named) > 1:
        raise _invalid("messenger_action_ambiguous", contact=text, count=str(len(named)))
    return next(iter(named.values()), None)


async def _resolve(
    module: MessengerModule, contacts: Sequence[str], chosen: list[Chat]
) -> list[Chat]:
    """Every contact, or an error before anything is sent."""
    listed: list[Chat] | None = None
    found: dict[str, Chat] = {}
    for query in contacts:
        text = query.strip()
        chat = next((c for c in chosen if c.chat_id == text), None)
        if chat is None:
            if listed is None:
                try:
                    listed = await async_list_chats(module)
                except SEND_ERRORS as err:
                    raise _failed(
                        "messenger_action_chats", messenger=module.name
                    ) from err
            chat = _match(text, [*chosen, *listed])
        if chat is None:
            raise _invalid(
                "messenger_action_unknown", contact=text, messenger=module.name
            )
        found.setdefault(chat.chat_id, chat)
    return list(found.values())


async def _snapshot(hass: HomeAssistant, entity_id: str) -> OutgoingMedia:
    """A current picture of the camera, within the snapshot limit."""
    from homeassistant.components.camera import async_get_image

    try:
        async with asyncio.timeout(CAMERA_TIMEOUT):
            image = await async_get_image(hass, entity_id)
    except (HomeAssistantError, TimeoutError) as err:
        raise _failed("messenger_action_camera", camera=entity_id) from err
    mime = image.content_type.split(";")[0].strip().lower()
    magic = _IMAGES.get(mime)
    if (
        magic is None
        or not image.content.startswith(magic)
        or len(image.content) > SNAPSHOT_MAX_BYTES
    ):
        raise _failed("messenger_action_picture", camera=entity_id)
    name = "snapshot.jpg" if mime == "image/jpeg" else "snapshot.png"
    return OutgoingMedia(image.content, name, mime, "photo")


def _reserve(hass: HomeAssistant, count: int) -> None:
    """Refuse runaway automations: at most RATE_LIMIT messages a minute."""
    now = time.monotonic()
    sent = hass.data.setdefault(_SENT, deque())
    while sent and now - sent[0] >= RATE_WINDOW:
        sent.popleft()
    if len(sent) + count > RATE_LIMIT:
        raise _invalid("messenger_action_rate_limit", limit=str(RATE_LIMIT))
    sent.extend([now] * count)


def _emit(hub: MessengerHub, module: MessengerModule, sent: object) -> str:
    """Show the message in open cards and return its ID."""
    if not isinstance(sent, Mapping) or sent.get("id") is None:
        return ""
    hub.emit({"type": "sent", "module": module.key, "message": dict(sent)})
    return str(sent["id"])


async def _send(
    hub: MessengerHub,
    module: MessengerModule,
    chat: Chat,
    text: str,
    media: OutgoingMedia | None,
) -> str:
    """One chat: picture with caption, or picture and text apart."""
    message_id = ""
    if media is not None:
        caption = "" if module.key in _SEPARATE_PICTURE else text
        async with asyncio.timeout(MEDIA_TIMEOUT):
            sent = await module.async_send_media(chat.chat_id, media, caption)
        message_id = _emit(hub, module, sent)
        if caption or not text:
            return message_id
    async with asyncio.timeout(SEND_TIMEOUT):
        sent = await module.async_send_text(chat.chat_id, text, None)
    return _emit(hub, module, sent) or message_id


async def async_send_messenger_message(call: ServiceCall) -> ServiceResponse:
    """Check everything first, then send to each contact once."""
    hass = call.hass
    hub = require_runtime_data(hass).messenger_hub
    key = str(call.data["messenger"])
    text = str(call.data.get("message") or "").strip()
    camera = call.data.get("camera_entity")
    if not text and not camera:
        raise _invalid("messenger_action_empty")
    module = hub.modules.get(key)
    if module is None:
        raise _invalid("messenger_action_disabled", messenger=MESSENGERS[key])
    if module.status != STATUS_CONNECTED:
        raise _failed("messenger_action_offline", messenger=module.name)
    if camera and "media_send" not in module.capabilities:
        raise _invalid("messenger_action_no_picture", messenger=module.name)
    chosen = [chat for _, chat in chosen_contacts(_options(hass), key)]
    chats = await _resolve(module, call.data["contact"], chosen)
    media = await _snapshot(hass, str(camera)) if camera else None
    parts = 2 if media and text and key in _SEPARATE_PICTURE else 1
    _reserve(hass, len(chats) * parts)
    results: list[JsonValueType] = []
    failed: list[str] = []
    unclear: list[str] = []
    for chat in chats:
        try:
            message_id = await _send(hub, module, chat, text, media)
        except SEND_ERRORS as err:
            _LOGGER.debug("Automation message to %s failed (%s)", key, type(err).__name__)
            sure = not isinstance(err, MessengerSendUnconfirmedError | TimeoutError)
            (failed if sure else unclear).append(chat.name)
            continue
        results.append({"messenger": key, "chat_id": chat.chat_id, "message_id": message_id})
    if failed or unclear:
        raise _failed(
            "messenger_action_failed",
            failed=", ".join(failed) or "-",
            unclear=", ".join(unclear) or "-",
            sent=str(len(results)),
        )
    return {"messages": results}


def async_update_contact_selector(
    hass: HomeAssistant, options: Mapping[str, object]
) -> None:
    """Offer exactly the chosen chats in the action editor."""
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
