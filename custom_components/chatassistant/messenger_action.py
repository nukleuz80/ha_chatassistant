"""Action ``send_messenger_message``: automations write to a chat (#771).

Only administrators and automations without a user may send. Every contact
is resolved and the picture is taken before the first message leaves, so a
typo never sends half of the messages. A send with an unclear result is
never repeated.
"""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import partial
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

from homeassistant.config_entries import ConfigEntryState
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
from .messenger import ACTION_ALLOWED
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
from .voice_messenger import LIST_LIMIT, LIST_TIMEOUT, SEND_TIMEOUT, emit_sent, listable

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

_SEND_ERRORS = (
    MessengerError,
    HomeAssistantError,
    TimeoutError,
    OSError,
    ValueError,
    aiohttp.ClientError,
)


def module_errors(key: str) -> tuple[type[Exception], ...]:
    """Include client errors for both Telegram listing and delivery."""
    if key == "telegram":
        # A connected Telegram client has already loaded Telethon.
        from telethon.errors import RPCError

        return (*_SEND_ERRORS, RPCError)
    return _SEND_ERRORS


_FIELDS = vol.Schema(
    {
        vol.Required("messenger"): vol.In(list(MESSENGERS)),
        vol.Required("contact"): vol.All(
            cv.ensure_list,
            [vol.All(cv.string, vol.Length(min=1, max=512))],
            vol.Length(min=1, max=MAX_CONTACTS),
        ),
        vol.Optional("message", default=""): vol.All(
            cv.string, vol.Length(max=MESSAGE_MAX)
        ),
        vol.Optional("camera_entity"): cv.entity_domain("camera"),
    }
)


@dataclass(frozen=True, slots=True, repr=False)
class _Delivery:
    """Keep the private fields out of ServiceCall's string representation."""

    contacts: list[str]
    message: str
    camera: str | None


def _private_call(data: dict[str, object]) -> dict[str, object]:
    """HA fires call_service with the input dict, then logs the processed call.

    Consume private inputs here, before either path and before the admin check.
    A handler alone would be too late even for rejected calls.
    """
    try:
        fields = _FIELDS(data)
    finally:
        data.clear()
    data["messenger"] = fields["messenger"]
    return {
        **data,
        "delivery": _Delivery(
            fields["contact"], fields["message"], fields.get("camera_entity")
        ),
    }


SCHEMA = vol.Schema(_private_call)


@dataclass(frozen=True, slots=True)
class Chat:
    """One chat of the chosen messenger."""

    chat_id: str
    name: str
    account: str = ""

    def saved(self, module: str) -> dict[str, str]:
        """Keep offline legacy selections unchanged until explicitly approved."""
        record = {"module": module, "id": self.chat_id, "name": self.name}
        if self.account:
            record["account"] = self.account
        return record

    def option(self, module: str) -> SelectOptionDict:
        """Bind the editor choice to its messenger and distinguish namesakes."""
        return {
            "value": f"{module}:{self.chat_id}",
            "label": f"{self.name} · {MESSENGERS[module]} ({self.chat_id})",
        }

    def ring_option(self, module: str) -> SelectOptionDict:
        """Keep a saved ring selection bound to its approved account."""
        option = self.option(module)
        option["value"] = f"{self.account}:{option['value']}"
        return option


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
            name = str(item.get("name") or chat_id)
            chats.append((module, Chat(chat_id, name, str(item.get("account") or ""))))
    return chats


async def async_list_chats(module: MessengerModule) -> list[Chat]:
    """Offer named chats, excluding invitations."""
    async with asyncio.timeout(LIST_TIMEOUT):
        chats = await module.async_list_chats(LIST_LIMIT)
    return [
        Chat(str(chat["id"]), str(chat["name"]))
        for chat in chats
        if listable(chat)
        and not chat.get("invite")
        and _available(module, str(chat["id"]))
    ]


def _match(key: str, text: str, known: list[Chat]) -> Chat | None:
    """IDs win over names; a name must mean exactly one chat."""
    prefix, sep, chat_id = text.partition(":")
    if sep and prefix in MESSENGERS:
        # Never reinterpret a stale selection as a name or another module's ID.
        if prefix != key:
            return None
        return next((c for c in known if c.chat_id == chat_id), None)
    if chat := next((c for c in known if c.chat_id == text), None):
        return chat
    # An unapproved ID must not fall through to a different chat's name.
    if (
        (key in ("telegram", "discord") and text.removeprefix("-").isdigit())
        or (
            key == "whatsapp"
            and text.endswith(("@lid", "@c.us", "@g.us", "@newsletter"))
        )
        or (key == "matrix" and text.startswith("!") and ":" in text)
        or (key == "signal" and text.startswith(("u:", "n:", "g:")))
        or (key == "playstation" and text.startswith("~"))
    ):
        return None
    wanted = text.casefold()
    named = {c.chat_id: c for c in known if wanted and c.name.casefold() == wanted}
    if len(named) > 1:
        raise _invalid("messenger_action_ambiguous", count=str(len(named)))
    return next(iter(named.values()), None)


def _available(module: MessengerModule, chat_id: str) -> bool:
    return not isinstance(module, MatrixModule) or module.can_send_automation(chat_id)


def _resolve(
    module: MessengerModule, contacts: Sequence[str], chosen: list[Chat]
) -> list[tuple[str, Chat]]:
    """Only approved recipients, retaining input positions for private errors."""
    found: dict[str, tuple[str, Chat]] = {}
    for position, query in enumerate(contacts, 1):
        chat = _match(module.key, query.strip(), chosen)
        if chat is None or not _available(module, chat.chat_id):
            raise _invalid("messenger_action_unknown", messenger=module.name)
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
        raise _failed("messenger_action_camera") from None
    return await async_validate_picture(hass, image.content, image.content_type)


async def async_validate_picture(
    hass: HomeAssistant, content: bytes, content_type: str
) -> OutgoingMedia:
    """Apply the same size, signature and decode checks to ring pictures."""
    mime = content_type.split(";")[0].strip().lower()
    magic = _IMAGES.get(mime)
    if (
        magic is None
        or not content.startswith(magic)
        or len(content) > SNAPSHOT_MAX_BYTES
        or not await hass.async_add_executor_job(_valid_image, content, mime)
    ):
        raise _failed("messenger_action_picture")
    name = "snapshot.jpg" if mime == "image/jpeg" else "snapshot.png"
    return OutgoingMedia(content, name, mime, "photo")


async def async_send_messenger_message(call: ServiceCall) -> ServiceResponse:
    """Run separately so unloading cancels the send, never the calling script."""
    entries = call.hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries:
        raise _invalid("not_loaded")
    entry: ChatAssistantConfigEntry = entries[0]
    hub = entry.runtime_data.messenger_hub
    task = entry.async_create_background_task(
        call.hass,
        _deliver(call.hass, entry, call.data["messenger"], call.data["delivery"]),
        "chatassistant messenger action",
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


async def async_send_ring(
    hass: HomeAssistant,
    targets: list[str],
    text: str,
    picture: OutgoingMedia | None,
    *,
    allowed: Callable[[], bool] | None = None,
) -> list[str]:
    """Attempt one message per selected chat, reporting only anonymous outcomes."""
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries:
        return ["failed"] * len(targets)
    entry: ChatAssistantConfigEntry = entries[0]
    results: list[str] = []
    attempted: dict[str, list[str]] = {}
    hub = entry.runtime_data.messenger_hub
    for selection in targets:
        account, _, target = selection.partition(":")
        key, _, chat_id = target.partition(":")
        try:
            module = hub.modules.get(key)
            if not module or not account or hub.action_account(module) != account:
                raise _invalid("messenger_action_unknown", messenger=key)
            previous = attempted.setdefault(key, [])
            if _duplicate(module, chat_id, previous):
                results.append("duplicate")
                continue
            previous.append(chat_id)
            # Never split a ring into a photo and a second text message.
            media = (
                picture
                if "media_send" in module.capabilities
                and key not in _SEPARATE_PICTURE
                else None
            )
            # Preserve the qualified ID so a revoked chat cannot match a name.
            await _deliver(
                hass,
                entry,
                key,
                _Delivery([target], text, None),
                media,
                ring_allowed=allowed,
            )
        except Exception as err:  # noqa: BLE001 - isolate provider failures
            _LOGGER.warning("Ring message failed (%s)", type(err).__name__)
            results.append("failed")
        else:
            results.append("sent")
    return results


def _duplicate(
    module: MessengerModule, chat_id: str, previous: list[str]
) -> bool:
    """A previous response may have just linked a WhatsApp LID to a phone."""
    if isinstance(module, WahaWhatsAppModule):
        return module.canonical_chat_id(chat_id) in {
            module.canonical_chat_id(other) for other in previous
        }
    return chat_id in previous


async def _deliver(
    hass: HomeAssistant,
    entry: ChatAssistantConfigEntry,
    key: str,
    delivery: _Delivery,
    media: OutgoingMedia | None = None,
    *,
    ring_allowed: Callable[[], bool] | None = None,
) -> ServiceResponse:
    """Check all targets and reserve the complete batch before sending."""
    hub = entry.runtime_data.messenger_hub
    text = delivery.message.strip()
    camera = delivery.camera
    if not text and not camera:
        raise _invalid("messenger_action_empty")
    module = hub.modules.get(key)
    if module is None:
        raise _invalid("messenger_action_disabled", messenger=MESSENGERS[key])
    if module.status != STATUS_CONNECTED:
        raise _failed("messenger_action_offline", messenger=module.name)
    if camera and "media_send" not in module.capabilities:
        raise _invalid("messenger_action_no_picture", messenger=module.name)
    approved = chosen_contacts(entry.options, key)
    account = hub.action_account(module)
    chosen = [chat for _, chat in approved if account and chat.account == account]
    chats = _resolve(module, delivery.contacts, chosen)

    def allowed(recipient: Chat) -> bool:
        return (
            entry.state is ConfigEntryState.LOADED
            and (ring_allowed is None or ring_allowed())
            and hub.modules.get(key) is module
            and module.status == STATUS_CONNECTED
            and hub.action_account(module) == account
            and chosen_contacts(entry.options, key) == approved
            and _available(module, recipient.chat_id)
        )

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
    incomplete: list[str] = []
    errors = module_errors(key)
    limit = hass.data.setdefault(_SENT, _Limit())
    remaining = len(chats) * len(parts)
    limit.reserve(remaining)
    attempted: list[str] = []
    try:
        for position, chat in chats:
            if _duplicate(module, chat.chat_id, attempted):
                continue
            attempted.append(chat.chat_id)
            message_id = ""
            for index, (picture, body) in enumerate(parts):
                # A snapshot or an earlier delivery may have yielded to a reload
                # or a revocation. Report skipped parts without charging attempts.
                if not allowed(chat):
                    (incomplete if index else failed).append(position)
                    break
                remaining -= 1
                limit.pending -= 1
                limit.sent.append(time.monotonic())
                token = ACTION_ALLOWED.set(partial(allowed, chat))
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
                        incomplete.append(position)
                    if isinstance(err, MessengerSendUnconfirmedError | TimeoutError):
                        unclear.append(position)
                    elif not index:
                        failed.append(position)
                    break
                finally:
                    ACTION_ALLOWED.reset(token)
                message_id = emit_sent(hub, key, sent) or message_id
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
    if failed or unclear or incomplete:
        raise _failed(
            "messenger_action_failed",
            failed=", ".join(failed) or "-",
            unclear=", ".join(unclear) or "-",
            partial=", ".join(incomplete) or "-",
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
        chat.option(module) for module, chat in chosen_contacts(options)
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
