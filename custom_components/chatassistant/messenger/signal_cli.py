"""Signal through a local signal-cli-rest-api gateway (json-rpc mode).

Signal keeps no message history on its servers, so the chats this module shows
are stored locally in ``.storage`` from the moment the account is connected.
"""
from __future__ import annotations

import asyncio
import base64
import binascii
from collections.abc import Iterable
from dataclasses import replace
from datetime import UTC, datetime
import hashlib
import json
import logging
from pathlib import Path
import re
import secrets
import time
from typing import TYPE_CHECKING, Any
from urllib.parse import quote

import aiohttp

from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import STORAGE_DIR, Store
from homeassistant.util.hass_dict import HassKey

from ..const import (
    MESSENGER_MEDIA_MAX_BYTES,
    SIGNAL_HISTORY_MAX_CHATS,
    SIGNAL_HISTORY_MAX_MESSAGES,
    SIGNAL_HISTORY_STORE_KEY,
    SIGNAL_HISTORY_STORE_VERSION,
)
from ..texts import home_text
from .base import (
    CALL_RING_SECONDS,
    STATUS_CONNECTED,
    STATUS_ERROR,
    STATUS_PAIRING,
    STATUS_STARTING,
    STATUS_STOPPED,
    STATUS_UNAUTHORIZED,
    ContactCard,
    MessageDeleteNotAllowed,
    MessageEditNotAllowed,
    MessageForwardNotAllowed,
    MessengerError,
    MessengerMessage,
    MessengerModule,
    MessengerSendUnconfirmedError,
    OutgoingMedia,
    ReactionState,
    animation_kind,
    contact_card,
    deleted_message,
    ephemeral_dict,
    location_dict,
    map_url_coords,
    mention_entry,
    message_window_open,
    messenger_action_error,
    reaction_emoji,
    single_message_media,
    text_matches,
)
from .media import async_convert_voice

if TYPE_CHECKING:
    from . import MessengerHub

_LOGGER = logging.getLogger(__name__)
_NUMBER_RE = re.compile(r"(?:\+|%2B)\d{5,}", re.IGNORECASE)


def _without_numbers(err: object) -> str:
    """Gateway answers and URLs name the account or the contact."""
    return _NUMBER_RE.sub("[number]", str(err))

KEY = "signal"
DEVICE_NAME = "Home Assistant"
PHONE_RE = re.compile(r"^\+[1-9][0-9]{6,14}$")
ACI_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.IGNORECASE
)
QR_CACHE_SECONDS = 90
RECEIPT_BATCH = 30
# Signal keeps no copy of what we send, so sent files are kept here to show
# them again later (oldest are removed first)
SENT_MEDIA_DIR = (".storage", "chatassistant.signal_media")
SENT_MEDIA_KEEP = 200
LOCAL_ATT_RE = re.compile(r"^local:[0-9]{1,16}$")
GATEWAY_ATT_RE = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9_.=+-]{0,255}")
EDIT_WINDOW_MS = 24 * 60 * 60 * 1000
DELETE_WINDOW_MS = 24 * 60 * 60 * 1000
MAX_EDITS = 10
AVATAR_PREFIX = "avatar-"
AVATAR_MAX_BYTES = 2 * 1024 * 1024
AVATAR_TYPES = frozenset({"image/jpeg", "image/png", "image/webp", "image/gif"})
_MEDIA_LABELS = {
    "photo": "📷",
    "sticker": "🙂",
    "voice": "🎤",
    "video": "🎬",
    "audio": "🎵",
    "document": "📎",
}


def valid_phone(number: str) -> bool:
    """Return True for an E.164 phone number such as +4917012345678."""
    return bool(PHONE_RE.match(number))


def valid_account(account: str) -> bool:
    """Return True for a phone number or the ACI of an account without one."""
    return valid_phone(account) or bool(ACI_RE.match(account))


def _iso(ms: int) -> str | None:
    try:
        return datetime.fromtimestamp(ms / 1000, UTC).isoformat()
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _media_kind(content_type: str) -> str:
    if content_type == "image/webp":
        return "sticker"
    if content_type.startswith("image/"):
        return "photo"
    if content_type.startswith("video/"):
        return "video"
    if content_type.startswith("audio/"):
        return "voice" if "aac" in content_type or "ogg" in content_type else "audio"
    return "document"


def _shared_contact(message: dict[str, Any]) -> ContactCard | None:
    for raw in message.get("contacts") or []:
        if not isinstance(raw, dict) or not isinstance(name := raw.get("name"), dict):
            continue
        full_name = " ".join(
            part for key in ("prefix", "given", "middle", "family", "suffix")
            if isinstance(part := name.get(key), str) and part
        )
        numbers = (
            item.get("value")
            for item in raw.get("phone") or []
            if isinstance(item, dict)
        )
        if contact := contact_card(full_name or name.get("nickname"), numbers):
            return contact
    return None


def user_chat_id(uuid: str | None, number: str | None) -> str | None:
    """Chat id of a person: the ACI uuid when known, else the phone number."""
    if uuid:
        return f"u:{uuid}"
    if number and valid_phone(number):
        return f"n:{number[1:]}"
    return None


def group_chat_id(internal_id: str) -> str | None:
    """Chat id of a group (hex keeps it URL safe)."""
    try:
        return "g:" + base64.b64decode(internal_id, validate=True).hex()
    except (binascii.Error, ValueError):
        return None


def recipient_for(chat_id: str) -> str:
    """Translate a chat id into a signal-cli-rest-api recipient."""
    kind, _, value = chat_id.partition(":")
    if kind == "u" and re.fullmatch(r"[0-9a-fA-F-]{36}", value):
        return value
    if kind == "n" and value.isdigit():
        return f"+{value}"
    if kind == "g" and re.fullmatch(r"[0-9a-f]{2,128}", value):
        internal = base64.b64encode(bytes.fromhex(value)).decode()
        return "group." + base64.b64encode(internal.encode()).decode()
    raise MessengerError("Unknown chat")


# Result types signal-cli reports for a recipient; anything else is replaced
_SEND_FAILURES = frozenset(
    {
        "NETWORK_FAILURE",
        "UNREGISTERED_FAILURE",
        "IDENTITY_FAILURE",
        "RATE_LIMIT_FAILURE",
        "INVALID_PRE_KEY_FAILURE",
    }
)
# Seconds a stop waits for a confirmed send to reach the history
SETTLE_TIMEOUT = 10
# Milliseconds since 1970; values outside cannot be a message id
_STAMP_RANGE = range(1, 10**14)


def _valid_stamp(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        stamp = value
    elif (
        isinstance(value, str)
        and len(value) <= 16
        and value.isascii()
        and value.isdigit()
    ):
        stamp = int(value)
    else:
        return None
    return stamp if stamp in _STAMP_RANGE else None


# Last local stamp handed out when the gateway confirmed none
_last_fallback = [0]


def _fallback_stamp() -> int:
    """Local time, but never twice: a stamp also names a sent file."""
    _last_fallback[0] = max(int(time.time() * 1000), _last_fallback[0] + 1)
    return _last_fallback[0]


def sent_timestamp(result: Any, *, group: bool, required: bool = False) -> int:
    """Read the gateway's answer to /v2/send and return the message timestamp.

    The gateway answers with a list of results (one per recipient type);
    older versions sent one object. Every successful answer carries the
    timestamp; without one, a send falls back to the local time and an edit
    (``required``) counts as unconfirmed. A one-to-one message that reached
    no recipient raises, failed group members are only logged.
    """
    if result is not None and not isinstance(result, (list, dict)):
        # A proxy page or similar: no proof that Signal took the message
        raise MessengerSendUnconfirmedError("Signal gateway sent no valid answer")
    entries = result if isinstance(result, list) else [result]
    stamp: int | None = None
    reasons: list[str] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        if stamp is None:
            stamp = _valid_stamp(entry.get("timestamp"))
        if entry.get("error") and _valid_stamp(entry.get("timestamp")) is None:
            # An error report instead of a send result
            raise MessengerSendUnconfirmedError("Signal gateway reported an error")
        errors = entry.get("errors")
        failed = errors.get("recipients") if isinstance(errors, dict) else None
        if isinstance(failed, list):
            reasons += [
                reason
                if isinstance(reason := item.get("reason"), str)
                and reason in _SEND_FAILURES
                else "UNKNOWN"
                for item in failed
                if isinstance(item, dict)
            ]
    if reasons and not group:
        raise MessengerSendUnconfirmedError(
            f"Signal could not deliver the message ({reasons[0]})",
            translation_key="messenger_send_not_delivered",
        )
    if reasons:
        _LOGGER.warning(
            "Signal could not deliver a group message to %d members (%s)",
            len(reasons),
            ", ".join(sorted(set(reasons))),
        )
    if stamp is None and required:
        raise MessengerSendUnconfirmedError("Signal gateway confirmed no timestamp")
    return stamp if stamp is not None else _fallback_stamp()


def _message_id(chat_id: str, stamp: int, author: str | None, *, out: bool) -> str:
    if not out and chat_id.startswith("g:"):
        return f"{stamp}-{(author or '')[:8]}"
    return str(stamp)


# Only the names ChatAssistant writes: the history, the per-account files
# of newer versions (random 16 hex digits) and their index
_HISTORY_FILE_RE = re.compile(
    rf"{re.escape(SIGNAL_HISTORY_STORE_KEY)}(?:\.[0-9a-f]{{16}}|_accounts)?"
)


async def async_remove_history(hass: HomeAssistant) -> None:
    """Delete the Signal chat histories and their index (integration removed)."""
    # No stopped instance owns a file any more: a send confirmed late must
    # not write a deleted history back
    hass.data.pop(_HISTORY_OWNERS, None)
    folder = Path(hass.config.path(STORAGE_DIR))

    def remove() -> int:
        removed = 0
        for path in sorted(folder.glob(f"{SIGNAL_HISTORY_STORE_KEY}*")):
            if not _HISTORY_FILE_RE.fullmatch(path.name):
                # e.g. a backup the user made: not ours to delete
                continue
            try:
                path.unlink(missing_ok=True)
            except OSError as err:
                # One file that cannot go must not keep the others
                _LOGGER.warning(
                    "Could not delete the Signal chat history %s: %s", path.name, err
                )
            else:
                removed += 1
        return removed

    try:
        removed = await hass.async_add_executor_job(remove)
    except OSError as err:
        _LOGGER.warning("Could not delete the Signal chat history: %s", err)
        return
    if removed:
        _LOGGER.debug("Deleted %s Signal chat history files", removed)


_INDEX_KEY = f"{SIGNAL_HISTORY_STORE_KEY}_accounts"
# History file -> the instance that opened it last; only that one writes it
_HISTORY_OWNERS: HassKey[dict[str, SignalModule]] = HassKey(
    f"{SIGNAL_HISTORY_STORE_KEY}_owners"
)
# The file before the split per account, or one per account
_HISTORY_KEY_RE = re.compile(rf"{re.escape(SIGNAL_HISTORY_STORE_KEY)}(?:\.[0-9a-f]{{16}})?")


def _history_files(folder: Path) -> list[str]:
    """The Signal history files in the storage folder (blocking)."""
    return sorted(
        f.name for f in folder.glob(f"{SIGNAL_HISTORY_STORE_KEY}*")
        if _HISTORY_KEY_RE.fullmatch(f.name)
    )


def _identity(value: object) -> dict[str, str]:
    """The account fields of an index entry or history file."""
    if not isinstance(value, dict):
        return {}
    return {
        k: v for k, v in value.items() if k in ("aci", "number") and isinstance(v, str) and v
    }


def _find_entry(
    entries: list[dict[str, str]],
    number: str,
    aci: str | None,
    current: object = None,
) -> dict[str, str] | None:
    """The history of an account: by ACI, else by number alone.

    An entry with another ACI under the same number is another account (the
    number was registered again); a missing ACI never hides a known one.
    When the number fits several entries, none is guessed: only an entry
    without ACI that was the last one used (made for this very case) counts.
    """
    if aci:
        for entry in entries:
            if entry.get("aci") == aci:
                return entry
    found = [
        entry
        for entry in entries
        if entry.get("number") == number and not (aci and entry.get("aci"))
    ]
    if len(found) == 1:
        return found[0]
    for entry in found:
        if entry["key"] == current and not entry.get("aci"):
            return entry
    return None


class SignalClient:
    """Small REST client for signal-cli-rest-api."""

    def __init__(self, hass: HomeAssistant, url: str) -> None:
        """Initialize the client."""
        self.hass = hass
        self.url = url.rstrip("/")

    async def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: Any = None,
        timeout: float = 20,
        raw: bool = False,
        missing_ok: bool = False,
        send: bool = False,
    ) -> Any:
        """Call the gateway and return JSON (or bytes and content type).

        With ``send``, a connection lost after the request went out raises
        MessengerSendUnconfirmedError: Signal may have taken the message.
        """
        session = async_get_clientsession(self.hass)
        try:
            async with session.request(
                method,
                f"{self.url}{path}",
                params=params,
                json=json_body,
                timeout=aiohttp.ClientTimeout(total=timeout),
            ) as resp:
                if missing_ok and resp.status == 404:
                    return None
                if send and resp.status in (502, 504):
                    # A proxy lost or gave up on the gateway: it may still send
                    raise MessengerSendUnconfirmedError("Signal gateway did not answer")
                if resp.status >= 400:
                    text = await resp.text()
                    try:
                        detail = str(json.loads(text).get("error") or text)
                    except (ValueError, AttributeError):
                        detail = text
                    raise MessengerError(detail[:300] or f"Signal error {resp.status}")
                if raw:
                    if (resp.content_length or 0) > MESSENGER_MEDIA_MAX_BYTES:
                        raise MessengerError("File too large")
                    return await resp.read(), resp.content_type
                if resp.status == 204:
                    return None
                text = await resp.text()
                if not text:
                    return None
                try:
                    return json.loads(text)
                except ValueError:
                    return text
        except (aiohttp.ClientConnectorError, aiohttp.ConnectionTimeoutError) as err:
            raise MessengerError(f"Signal gateway not reachable: {err}") from err
        except aiohttp.ClientError as err:
            if send:
                raise MessengerSendUnconfirmedError(
                    f"Signal gateway connection lost: {err}"
                ) from err
            raise MessengerError(f"Signal gateway not reachable: {err}") from err
        except TimeoutError as err:
            if send:
                raise MessengerSendUnconfirmedError(
                    "Signal gateway did not answer"
                ) from err
            raise MessengerError("Signal gateway did not answer") from err

    @staticmethod
    def num(number: str) -> str:
        """Phone number for a URL path."""
        return quote(number, safe="+")

    async def about(self) -> dict[str, Any]:
        """Return gateway information (mode, versions)."""
        result = await self.request("GET", "/v1/about", timeout=10)
        return result if isinstance(result, dict) else {}

    async def accounts(self) -> list[str]:
        """Return the registered or linked accounts (number, else ACI)."""
        return list(await self.account_identities())

    async def account_identities(self) -> dict[str, str | None]:
        """Return each account (phone number, else ACI) and its ACI."""
        result = await self.request("GET", "/v1/accounts", timeout=10)
        if not isinstance(result, list):
            # e.g. a login page of a proxy: no account list, decide nothing
            raise MessengerError("Signal gateway sent no account list")
        accounts: dict[str, str | None] = {}
        for item in result:
            if isinstance(item, str) and valid_phone(item):
                # Older gateways returned only the phone number.
                accounts[item] = None
            elif isinstance(item, dict):
                number = item.get("number")
                aci = item.get("aci")
                aci = aci if isinstance(aci, str) and ACI_RE.match(aci) else None
                if isinstance(number, str) and number:
                    accounts[number] = aci
                elif aci is not None:
                    # Gateway 0.102 lists accounts that only have an ACI
                    accounts[aci] = aci
        return accounts

    async def register(self, number: str, captcha: str, use_voice: bool) -> None:
        """Ask Signal to send a verification code to a new number."""
        await self.request(
            "POST",
            f"/v1/register/{self.num(number)}",
            json_body={"captcha": captcha, "use_voice": use_voice},
            timeout=60,
        )

    async def verify(self, number: str, code: str, pin: str | None) -> None:
        """Finish the registration with the received code."""
        body = {"pin": pin} if pin else {}
        await self.request(
            "POST",
            f"/v1/register/{self.num(number)}/verify/{quote(code, safe='')}",
            json_body=body,
            timeout=60,
        )

    async def set_pin(self, number: str, pin: str) -> None:
        """Protect the account with a Signal PIN (registration lock)."""
        await self.request(
            "POST", f"/v1/accounts/{self.num(number)}/pin", json_body={"pin": pin}, timeout=60
        )

    async def set_profile_name(self, number: str, name: str) -> None:
        """Set the name other Signal users see."""
        await self.request(
            "PUT", f"/v1/profiles/{self.num(number)}", json_body={"name": name}, timeout=60
        )


async def async_test_connection(hass: HomeAssistant, url: str) -> list[str]:
    """Check the gateway; return its accounts. Raise MessengerError if unusable."""
    client = SignalClient(hass, url)
    about = await client.about()
    if about.get("mode") not in ("json-rpc", "json-rpc-native"):
        raise MessengerError("wrong_mode")
    return await client.accounts()


class SignalModule(MessengerModule):
    """A Signal account (registered here or linked to a phone)."""

    key = KEY
    name = "Signal"
    capabilities = frozenset(
        {"any_reaction", "contact_send",
         "media_send", "mentions", "reactions", "read_receipts",
         "typing", "voice_send"}
    )

    def __init__(
        self,
        hass: HomeAssistant,
        hub: MessengerHub,
        url: str,
        number: str,
        link_known: Iterable[str] | None = None,
        *,
        show_last: bool = True,
    ) -> None:
        """Initialize the module.

        ``link_known`` is set while the user links a new phone: the accounts
        listed there already existed and are never picked.

        One instance serves one account. When the gateway switches to another
        account, the hub swaps in a new instance (show_last=False, so it waits
        for the gateway instead of showing the previous account's history).
        """
        super().__init__()
        self.hass = hass
        self._hub = hub
        self._client = SignalClient(hass, url)
        self._number = number
        self._link_known = None if link_known is None else frozenset(link_known)
        # Several accounts, or only one without a phone number: never guess
        self._choose_account = False
        self.account: str | None = None
        # One history file per account. A file is only loaded when its
        # account is used, never copied, overwritten by another account or
        # removed; the index maps accounts to files. An instance opens one
        # file at most and keeps it, so a pending save always writes the
        # data of its own file.
        # Not loaded until _history_key is set; never written before that
        self._store: Store[dict[str, Any]] = self._history_store(SIGNAL_HISTORY_STORE_KEY)
        self._history_key: str | None = None
        self._show_last = show_last
        # The account written into the history file, to rebuild a lost index
        self._identity: dict[str, str] = {}
        self._index_loaded = False
        self._index_store: Store[dict[str, Any]] = Store(
            hass, SIGNAL_HISTORY_STORE_VERSION, _INDEX_KEY, private=True
        )
        self._index: dict[str, Any] = {}
        # Own identifiers, most telling first; "" where unknown
        self.account_ids: tuple[str, ...] = ()
        self._account_aci: str | None = None
        self._account_count = 0
        self._chats: dict[str, dict[str, Any]] = {}
        self._names: dict[str, str] = {}
        self._contacts: dict[str, str] = {}
        # chat_id -> avatar id of the contact's profile picture (v2.75.12)
        self._avatars: dict[str, str] = {}
        self._groups: dict[str, dict[str, Any]] = {}
        self._by_number: dict[str, str] = {}
        self._task: asyncio.Task[None] | None = None
        self._stopping = False
        self._qr: tuple[float, str] | None = None
        self._edit_lock = asyncio.Lock()
        self._attachment_cleanup: set[str] = set()
        self._attachment_task: asyncio.Task[None] | None = None
        # Sends the gateway confirmed whose history entry is still being written
        self._settling: set[asyncio.Task[dict[str, Any]]] = set()

    async def _refresh_edit_capability(self) -> None:
        # Older gateways can silently drop edit_timestamp and send a new message.
        try:
            about = await self._client.about()
        except MessengerError:
            about = {}
        version = re.match(r"^(\d+)\.(\d+)(?:[.\-]|$)", str(about.get("version") or ""))
        gateway_version = tuple(map(int, version.groups())) if version else (0, 0)
        self.capabilities = type(self).capabilities
        if gateway_version >= (0, 82):
            self.capabilities |= {"edit"}
        if gateway_version >= (0, 90):
            # Groups accept a timer since 0.90, contacts did before.
            self.capabilities |= {"disappearing"}
        if gateway_version >= (0, 94):
            # Older gateways ignore view_once and would send a permanent photo.
            self.capabilities |= {"view_once"}
        if gateway_version >= (0, 95):
            self.capabilities |= {"delete_for_all"}

    @property
    def reply_account(self) -> str | None:
        """Local account identity for automatic reply permissions."""
        if not self.account:
            return None
        return self._by_number.get(self.account) or self.account

    @property
    def can_new_chat(self) -> bool:
        """Signal chats can be started with a phone number."""
        return True

    # ---- lifecycle -------------------------------------------------------

    async def async_start(self) -> None:
        """Show the last used history and start the receive loop."""
        try:
            await self._async_load_index()
            current = self._index.get("current")
            if self._show_last and isinstance(current, str):
                await self._async_open_history(current)
        except (HomeAssistantError, OSError) as err:
            # The receive loop reads it again once the gateway answers
            _LOGGER.warning("Could not read the Signal history: %s", type(err).__name__)
        self.status = STATUS_STARTING
        self._stopping = False
        self._task = self.hass.async_create_background_task(
            self._run(), name="chatassistant_signal_receive"
        )

    async def async_stop(self) -> None:
        """Stop receiving and write the history."""
        self._stopping = True
        self.status = STATUS_STOPPED
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        if self._attachment_task is not None and not self._attachment_task.done():
            self._attachment_task.cancel()
            try:
                await self._attachment_task
            except asyncio.CancelledError:
                pass
        if self._settling:
            # A send Signal already took gets its attachment and history entry
            await asyncio.wait(set(self._settling), timeout=SETTLE_TIMEOUT)
        if self._history_key is None:
            # No history was loaded: saving now would wipe a stored one
            return
        await self._store.async_save(self._data())

    def _history_store(self, key: str) -> Store[dict[str, Any]]:
        return Store(self.hass, SIGNAL_HISTORY_STORE_VERSION, key, private=True)

    async def _async_load_index(self) -> None:
        """Read which history file belongs to which account."""
        if self._index_loaded:
            return
        data = await self._index_store.async_load()
        if not isinstance(data, dict):
            # Missing, or corrupt (Home Assistant moved it aside)
            data = await self._async_rebuild_index()
        listed = data.get("entries")
        entries = [
            {**_identity(entry), "key": entry["key"]}
            for entry in (listed if isinstance(listed, list) else [])
            if isinstance(entry, dict)
            and isinstance(entry.get("key"), str)
            and _HISTORY_KEY_RE.fullmatch(entry["key"])
        ]
        self._index = {**data, "entries": entries}
        current = self._index.get("current")
        if not isinstance(current, str) or current not in {
            entry["key"] for entry in entries
        }:
            # Never a file the entries do not name, whatever it says
            self._index.pop("current", None)
        self._index_loaded = True

    async def _async_rebuild_index(self) -> dict[str, Any]:
        """Find the history files again from the account each one names."""
        names = await self.hass.async_add_executor_job(
            _history_files, Path(self.hass.config.path(".storage"))
        )
        if not names:
            return {}
        entries: list[dict[str, str]] = []
        legacy_adopted = False
        for key in names:
            ids = _identity((await self._history_store(key).async_load() or {}).get("account"))
            if not ids:
                # Never written by an account: stays where it is, unused
                continue
            entries.append({**ids, "key": key})
            legacy_adopted |= key == SIGNAL_HISTORY_STORE_KEY
        _LOGGER.warning("Signal history index rebuilt from %d files", len(entries))
        index: dict[str, Any] = {"entries": entries}
        if legacy_adopted:
            index["legacy"] = "adopted"
        elif entries:
            index["legacy"] = "set_aside"
        return index

    async def _async_save_index(self, index: dict[str, Any]) -> None:
        """Write the index and read it back: Store only logs a failed write."""
        await self._index_store.async_save(index)
        if await self._index_store.async_load() != index:
            raise OSError("Signal history index not written")
        self._index = index

    async def _bind_account(self, number: str) -> bool:
        """Load the history of the account the gateway uses.

        Each account has its own file. Files are only ever loaded and written
        by their own account: never copied, merged or removed. The history of
        the time before this split goes to an account only when it is the one
        account of the gateway; otherwise it stays untouched and hidden.

        Returns False when this instance already shows another account's
        history: it stops receiving and the hub swaps in a new instance.
        """
        await self._async_load_index()
        aci = self._account_aci
        # Changed on a copy: only a verified write makes it the index
        index = {**self._index, "entries": [dict(e) for e in self._index["entries"]]}
        entries: list[dict[str, str]] = index["entries"]
        entry = _find_entry(entries, number, aci, index.get("current"))
        if self._history_key is not None and (
            entry is None or entry["key"] != self._history_key
        ):
            self._hub.replace_module(self, self._replacement())
            return False
        if entry is None:
            key = f"{SIGNAL_HISTORY_STORE_KEY}.{secrets.token_hex(8)}"
            if "legacy" not in index:
                adopt = self._account_count == 1 and not entries
                index["legacy"] = "adopted" if adopt else "set_aside"
                if adopt:
                    key = SIGNAL_HISTORY_STORE_KEY
            entry = {"key": key, "number": number}
            entries.append(entry)
        if aci:
            entry["aci"] = aci
        entry["number"] = number
        index["current"] = entry["key"]
        if index != self._index:
            # Written before the history: a file always has its account
            await self._async_save_index(index)
        await self._async_open_history(entry["key"])
        if (ids := _identity(entry)) != self._identity:
            self._identity = ids
            self._save()
        if entry.get("aci"):
            self._by_number[number] = entry["aci"]
        # ACI first, then the number, each in its own position
        account_ids = (entry.get("aci", ""), number)
        if account_ids != self.account_ids:
            self.account_ids = account_ids
            if self.status == STATUS_CONNECTED:
                # A changed number without a status change still has to reach the card
                self._hub.emit({"type": "status", **self.as_dict()})
        return True

    def _replacement(self) -> SignalModule:
        """A fresh instance for the account the gateway uses now."""
        return SignalModule(
            self.hass,
            self._hub,
            self._client.url,
            self._number,
            self._link_known,
            show_last=False,
        )

    async def _async_open_history(self, key: str) -> None:
        """Make the history file *key* the shown one (once per instance)."""
        if self._history_key is not None:
            return
        store = self._history_store(key)
        data = await store.async_load() or {}
        self._store = store
        self._history_key = key
        self.hass.data.setdefault(_HISTORY_OWNERS, {})[key] = self
        self._identity = _identity(data.get("account"))
        self._chats = data.get("chats") or {}
        self._names = data.get("names") or {}
        self._attachment_cleanup = set(data.get("attachment_cleanup") or [])
        self._tidy_history()

    def _tidy_history(self) -> None:
        self._prune_expired()
        for chat_id, chat in self._chats.items():
            for message in chat.get("messages", []):
                if not message.get("deleted") and self._hub.is_deleted(
                    KEY, chat_id, message["id"]
                ):
                    self._mark_deleted(chat_id, message["id"], message)
                elif self._scrub_quote(message):
                    self._save()

    def _data(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "chats": self._chats, "names": self._names,
            "attachment_cleanup": sorted(self._attachment_cleanup),
        }
        if self._identity:
            data["account"] = dict(self._identity)
        return data

    def _save(self) -> None:
        if self._stopping or self._history_key is None:
            # A reloaded module owns the history now, or none is loaded yet
            return
        self._store.async_delay_save(self._data, 5)

    def _owns_history(self) -> bool:
        """Whether no newer instance opened this instance's history file."""
        return (
            self._history_key is not None
            and self.hass.data.get(_HISTORY_OWNERS, {}).get(self._history_key) is self
        )

    def _sent_stamp(
        self, result: Any, chat_id: str, *, required: bool = False, late: bool = False
    ) -> int:
        """Check a send or edit answer before it changes any state.

        After a stop only a send (*late*) may still be kept, in this
        instance's own file, and only while no newer instance opened it.
        """
        if self._stopping and not (late and self._owns_history()):
            # Late answer after a reload: the new module must not be overwritten
            raise MessengerSendUnconfirmedError("Signal was stopped")
        return sent_timestamp(result, group=chat_id.startswith("g:"), required=required)

    def _set_status(self, status: str, error: str | None = None) -> None:
        if status == self.status and error == self.error:
            return
        self.status = status
        self.error = error
        self._hub.emit({"type": "status", **self.as_dict()})

    async def _find_account(self) -> str | None:
        """Return the account to open, never another one than before."""
        accounts = await self._client.account_identities()
        self._choose_account = False
        self._account_count = len(accounts)
        if self._link_known is not None and not self._number:
            new = [
                account for account, aci in accounts.items()
                if account not in self._link_known and aci not in self._link_known
            ]
            if len(new) > 1:
                # Nothing tells which of them the phone just linked: ask
                self._choose_account = True
            if len(new) != 1:
                return None
            # The phone scanned the code: keep this account from now on,
            # unless the link was ended or replaced meanwhile
            if not self._hub.signal_linked(new[0], self._client.url, self._link_known):
                return None
            # Bound like any stored account: a reload of the entry, if one
            # comes, replaces this instance anyway
            self._number = new[0]
            self._link_known = None
        if not self._number and (
            len(accounts) > 1 or not all(map(valid_phone, accounts))
        ):
            # An account without a phone number may be someone else's: only a
            # link or a choice stores it, even if it is the only one
            self._choose_account = True
            return None
        number = self._number or next(iter(accounts), None)
        if number is None or number not in accounts:
            return None
        if not self._number:
            # From now on a second account in the app changes nothing here
            self._number = number
            self._hub.remember_signal_number(number)
        if aci := accounts[number]:
            self._by_number[number] = aci
        self._account_aci = aci
        return number

    async def _run(self) -> None:
        backoff = 2
        session = async_get_clientsession(self.hass)
        while not self._stopping:
            try:
                account = await self._find_account()
                if account is None:
                    if self._choose_account:
                        self._set_status(STATUS_UNAUTHORIZED, "choose_account")
                        await asyncio.sleep(30)
                    elif self._number:
                        # A number was set but is not registered in the gateway
                        self._set_status(STATUS_UNAUTHORIZED, "not_registered")
                        await asyncio.sleep(30)
                    else:
                        self._set_status(STATUS_PAIRING)
                        await asyncio.sleep(5)
                    continue
                if not await self._bind_account(account):
                    # Another account: a new instance takes over
                    self._set_status(STATUS_STARTING)
                    return
                self.account = account
                self._qr = None
                await self._refresh_edit_capability()
                await self._refresh_directory()
                ws_url = self._client.url.replace("http", "ws", 1)
                ws_url += f"/v1/receive/{SignalClient.num(account)}"
                async with session.ws_connect(ws_url, heartbeat=30) as ws:
                    backoff = 2
                    self._set_status(STATUS_CONNECTED)
                    self._schedule_attachment_cleanup()
                    async for msg in ws:
                        if msg.type == aiohttp.WSMsgType.TEXT:
                            try:
                                await self._handle(json.loads(msg.data))
                            except (ValueError, KeyError, TypeError) as err:
                                _LOGGER.debug("Ignoring Signal message: %s", _without_numbers(err))
                        elif msg.type in (aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.ERROR):
                            break
            except asyncio.CancelledError:
                raise
            except MessengerError as err:
                self._set_status(STATUS_ERROR, _without_numbers(err))
            except (aiohttp.ClientError, TimeoutError) as err:
                _LOGGER.debug("Signal receive connection lost: %s", _without_numbers(err))
                if self.status == STATUS_CONNECTED:
                    self._set_status(STATUS_STARTING)
            except (HomeAssistantError, OSError) as err:
                # History file not readable or writable: try again later
                _LOGGER.warning("Could not open the Signal history: %s", type(err).__name__)
                self._set_status(STATUS_ERROR, "history_unavailable")
            if self._stopping:
                break
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 60)

    async def _refresh_directory(self) -> None:
        """Read contact and group names from the gateway."""
        assert self.account is not None
        num = SignalClient.num(self.account)
        try:
            contacts = await self._client.request("GET", f"/v1/contacts/{num}")
            directory: dict[str, str] = {}
            avatars: dict[str, str] = {}
            for contact in contacts or []:
                chat_id = user_chat_id(contact.get("uuid"), contact.get("number"))
                name = (
                    contact.get("name")
                    or contact.get("profile_name")
                    or contact.get("given_name")
                    or contact.get("username")
                    or contact.get("number")
                )
                if chat_id and name:
                    self._names[chat_id] = str(name)
                if chat_id and not contact.get("blocked"):
                    directory[chat_id] = str(contact.get("number") or "")
                    profile = contact.get("profile") or {}
                    if contact.get("uuid") and profile.get("has_avatar"):
                        updated = profile.get("last_updated_timestamp") or ""
                        stamp = f"{contact['uuid']}:{updated}"
                        avatars[chat_id] = (
                            AVATAR_PREFIX + hashlib.sha256(stamp.encode()).hexdigest()[:24]
                        )
                if contact.get("uuid") and contact.get("number"):
                    self._by_number[str(contact["number"])] = str(contact["uuid"])
            self._contacts = directory
            self._avatars = avatars
            groups = await self._client.request("GET", f"/v1/groups/{num}")
            self._groups = {}
            for group in groups or []:
                chat_id = group_chat_id(str(group.get("internal_id") or ""))
                if chat_id and group.get("member", True) and not group.get("blocked"):
                    self._groups[chat_id] = group
                    self._names[chat_id] = str(group.get("name")
                        or home_text(self.hass, "messenger_group")
                    )
        except MessengerError as err:
            _LOGGER.debug("Signal directory not available: %s", _without_numbers(err))

    # ---- incoming --------------------------------------------------------

    def _chat(self, chat_id: str, kind: str) -> dict[str, Any]:
        chat = self._chats.get(chat_id)
        if chat is None:
            chat = {"kind": kind, "unread": 0, "messages": []}
            self._chats[chat_id] = chat
            if len(self._chats) > SIGNAL_HISTORY_MAX_CHATS:
                oldest = min(self._chats, key=lambda c: self._chats[c].get("last_sort", 0))
                self._chats.pop(oldest, None)
        return chat

    def _merge_number_chat(self, uuid: str | None, number: str | None) -> None:
        """A chat started by number becomes the uuid chat once the uuid is known."""
        if not uuid or not number or not valid_phone(number):
            return
        old, new = f"n:{number[1:]}", f"u:{uuid}"
        if old in self._chats and new not in self._chats:
            self._chats[new] = self._chats.pop(old)
            for message in self._chats[new]["messages"]:
                message["chat_id"] = new
        if old in self._names and new not in self._names:
            self._names[new] = self._names[old]

    def _chat_dict(self, chat_id: str) -> dict[str, Any]:
        chat = self._chats.get(chat_id) or {"kind": "group" if chat_id.startswith("g:") else "user"}
        last = chat["messages"][-1] if chat.get("messages") else None
        return {
            "module": KEY,
            "id": chat_id,
            "name": self._names.get(chat_id) or self._fallback_name(chat_id),
            "unread": int(chat.get("unread") or 0),
            "last_text": self._preview(last),
            "last_out": bool(last and last.get("out")),
            "last_ts": last.get("ts") if last else None,
            "last_message_id": last["id"] if last else None,
            "kind": chat.get("kind", "user"),
            "pinned": False,
            "muted": False,
            "avatar_id": self._avatars.get(chat_id, ""),
        }

    def _fallback_name(self, chat_id: str) -> str:
        kind, _, value = chat_id.partition(":")
        if kind == "n":
            return f"+{value}"
        return home_text(
            self.hass, "messenger_group" if kind == "g" else "signal_contact"
        )

    @staticmethod
    def _preview(message: dict[str, Any] | None) -> str:
        if not message:
            return ""
        media = message.get("media")
        if media:
            return f"{_MEDIA_LABELS.get(media, '📎')} {message.get('text') or ''}".strip()
        return str(message.get("text") or "")

    def _add_message(
        self,
        chat_id: str,
        kind: str,
        *,
        ts: int,
        text: str,
        out: bool,
        author: str | None,
        sender: str,
        attachments: list[dict[str, Any]],
        expires_in: int = 0,
        quote_info: dict[str, Any] | None = None,
        contact: ContactCard | None = None,
        sticker: bool = False,
        view_once: bool = False,
        media_lost: bool = False,
    ) -> dict[str, Any] | None:
        chat = self._chat(chat_id, kind)
        msg_id = _message_id(chat_id, ts, author, out=out)
        if any(m["id"] == msg_id for m in chat["messages"][-50:]):
            return None
        attachment = attachments[0] if attachments else None
        content_type = str((attachment or {}).get("contentType") or "")
        message: dict[str, Any] = {
            "module": KEY,
            "chat_id": chat_id,
            "id": msg_id,
            "text": text,
            "ts": _iso(ts),
            "out": out,
            "sender": "" if out or kind == "user" else sender,
            "media": _media_kind(content_type) if attachment else None,
            "read": False,
            "sort": ts,
            "cursor": ts,
            "author": author,
            "att": {
                "id": attachment.get("id"),
                "type": content_type,
                "name": str(attachment.get("filename") or ""),
                "size": int(attachment.get("size") or 0),
            }
            if attachment
            else None,
            "reply": self._reply_from_quote(chat_id, chat, quote_info),
        }
        if contact is not None:
            message["contact"] = contact
        if sticker:
            message["kind"] = "sticker"
        if len(attachments) > 1:
            message["extra_attachment_ids"] = [
                attachment["id"]
                for attachment in attachments[1:] if attachment.get("id")
            ]
        if (
            out and isinstance(quote_info, dict)
            and not (message["reply"] or {}).get("deleted")
            and (quote := self._quote_snapshot(quote_info))
        ):
            message["edit_quote"] = quote
        if view_once:
            message["view_once"] = True
        if media_lost:
            # Sent with a file whose copy is missing: still no text message
            message["media_lost"] = True
        if expires_in > 0:
            # Disappearing messages are removed here as well
            exp_at = time.time() + expires_in
            message["expires"] = exp_at
            if eph := ephemeral_dict(expires_in, expires_at=int(exp_at)):
                message["ephemeral"] = eph
        if self._hub.is_deleted(KEY, chat_id, msg_id):
            self._forget_attachments(message)
            message = deleted_message(message)
        chat["messages"].append(message)
        chat["messages"].sort(key=lambda m: m["sort"])
        del chat["messages"][:-SIGNAL_HISTORY_MAX_MESSAGES]
        chat["last_sort"] = max(chat.get("last_sort", 0), ts)
        if not out:
            chat["unread"] = int(chat.get("unread") or 0) + 1
        self._save()
        return message

    @staticmethod
    def _quote_snapshot(info: dict[str, Any]) -> dict[str, Any] | None:
        author = (
            info.get("authorUuid") or info.get("authorNumber") or info.get("author")
        )
        stamp = info.get("id")
        if not isinstance(author, str) or not author or not stamp:
            return None
        return {
            "quote_timestamp": int(stamp),
            "quote_author": author,
            "quote_message": str(info.get("text") or ""),
        }

    def _reply_from_quote(
        self, chat_id: str, chat: dict[str, Any], info: dict[str, Any] | None
    ) -> dict[str, Any] | None:
        """Link a quote (timestamp + author) to the stored message it answers."""
        if not isinstance(info, dict) or not info.get("id"):
            return None
        if not str(info["id"]).isdigit():
            return None
        ts = int(info["id"])
        author = info.get("authorUuid") or info.get("authorNumber") or info.get("author")
        own = author is None or self._is_own_author(author)
        actor = self._actor_id(author or "")
        ids = self._target_ids(chat_id, ts, author or "", out=own)
        match = next(
            (m for m in chat["messages"] if m["sort"] == ts and m["out"] == own
             and (own or m["id"] in ids
                  or self._actor_id(m.get("author") or "") == actor)),
            None,
        )
        message_id = match["id"] if match else ids[0]
        deleted = bool(match and match.get("deleted")) or any(
            self._hub.is_deleted(KEY, chat_id, mid) for mid in ids
        )
        if deleted:
            return {"id": message_id, "text": "", "sender": "", "deleted": True}
        if match is not None:
            sender = home_text(self.hass, "messenger_you") if match["out"] else match.get("sender") or self._author_name(author)
            return {"id": match["id"], "text": self._preview(match)[:200], "sender": sender}
        return {
            "id": message_id,
            "text": str(info.get("text") or "")[:200],
            "sender": home_text(self.hass, "messenger_you") if own else self._author_name(author),
        }

    def _author_name(self, author: str | None) -> str:
        if not author:
            return ""
        chat_id = (
            user_chat_id(None, author) if author.startswith("+") else user_chat_id(author, None)
        )
        return self._names.get(chat_id or "", "")

    def _editability(self, message: dict[str, Any]) -> tuple[bool, int | None]:
        if (
            "edit" not in self.capabilities or not message["out"]
            or not message["text"] or message.get("att") or message.get("media_lost")
            # Contact cards can't be edited, the card hides it already (v2.76.0-beta.7)
            or message.get("contact")
            or message.get("expires", float("inf")) <= time.time()
            or self._edit_quote_fields(message) is None
        ):
            return False, None
        account = self._actor_id(self.account or "")
        kind, _, peer = message["chat_id"].partition(":")
        notes = kind != "g" and (
            peer == account or (self.account and f"+{peer}" == self.account)
        )
        if notes:
            return True, None
        deadline = message["sort"] + EDIT_WINDOW_MS
        return message.get("edit_count", 0) < MAX_EDITS, deadline

    def _message(self, message: dict[str, Any]) -> MessengerMessage:
        """Normalize an entry from Signal's existing local history."""
        att = message.get("att") or {}
        file_info = None
        if att and not str(att.get("type", "")).startswith("image/"):
            file_info = {
                "name": att.get("name", ""),
                "size": att.get("size", 0),
                "mime": att.get("type", ""),
            }
        edit_allowed, deadline = self._editability(message)
        edit_stamp = message.get("edit_stamp")
        raw_mentions = message.get("mentions") or []
        mentions = [
            mention_entry(
                actor := str(m.get("uuid") or m.get("number") or m.get("author") or ""),
                self._author_name(actor),
                offset=m.get("start"),
                length=m.get("length"),
                me=self._is_own_author(actor) if actor else False,
            )
            for m in raw_mentions
            if isinstance(m, dict) and (m.get("uuid") or m.get("number") or m.get("author"))
        ] or None
        coords = map_url_coords(message.get("text"))
        return MessengerMessage(
            module=message["module"],
            chat_id=message["chat_id"],
            id=message["id"],
            text=message["text"],
            ts=message["ts"],
            out=message["out"],
            sender=message["sender"],
            media=single_message_media(message.get("media"), file_info),
            location=location_dict(*coords) if coords else None,
            mentions=mentions,
            mentioned_me=(any(m.get("me") for m in mentions) if mentions else None),
            edited_at=_iso(edit_stamp) if edit_stamp is not None else None,
            edit_allowed=edit_allowed and not message.get("contact"),
            edit_until=deadline,
            delete_allowed=bool(
                "delete_for_all" in self.capabilities and message["out"]
                and not message.get("deleted")
            ),
            delete_until=message["sort"] + DELETE_WINDOW_MS,
            deleted=message.get("deleted"),
            view_once=message.get("view_once"),
            ephemeral=message.get("ephemeral"),
            read=message["read"],
            sort=message["sort"],
            cursor=message["cursor"],
            anchor=int(message.get("sort") or 0) + 1,
            reply=message.get("reply"),
            contact=message.get("contact"),
            kind=message.get("kind") or animation_kind(
                message.get("media"), str(att.get("type") or "")
            ),
            reaction_state=(
                SignalModule._reaction_state(message) if "reaction_actors" in message else None
            ),
        )

    @staticmethod
    def _reaction_state(message: dict[str, Any]) -> ReactionState:
        return ReactionState.from_actors(
            (emoji, name, actor == "")
            for actor, (emoji, name) in message.get("reaction_actors", {}).items()
        )

    def _apply_reaction(
        self, message: dict[str, Any], actor: str, emoji: str, name: str, *, remove: bool
    ) -> None:
        if message.get("deleted"):
            return
        actors = message.setdefault("reaction_actors", {})
        previous = actors.get(actor)
        if remove:
            if not previous or (emoji and previous[0] != emoji):
                return
            del actors[actor]
        else:
            if not emoji or list(previous or ()) == [emoji, name]:
                return
            actors[actor] = [emoji, name]
        self._save()
        self._hub.emit_reactions(
            KEY, message["chat_id"], message["id"], self._reaction_state(message)
        )

    def _actor_id(self, author: str) -> str:
        return self._by_number.get(author, author)

    def _is_own_author(self, author: str) -> bool:
        return bool(
            self.account and self._actor_id(author) == self._actor_id(self.account)
        )

    def _target_ids(
        self, chat_id: str, stamp: int, author: str, *, out: bool,
    ) -> tuple[str, ...]:
        if out or not chat_id.startswith("g:"):
            return (_message_id(chat_id, stamp, author, out=out),)
        actor = self._actor_id(author)
        numbers = (n for n, uuid in self._by_number.items() if uuid == actor)
        aliases = [author, actor, *numbers]
        return tuple(dict.fromkeys(
            _message_id(chat_id, stamp, alias, out=False) for alias in aliases
        ))

    def _incoming_reaction(
        self, chat_id: str, reaction: dict[str, Any], actor: str, name: str
    ) -> None:
        targets = {
            self._actor_id(value)
            for key in ("targetAuthorUuid", "targetAuthorNumber", "targetAuthor")
            if isinstance(value := reaction.get(key), str) and value
        }
        account = self.account or ""
        for message in reversed(self._chats.get(chat_id, {}).get("messages", [])):
            author = account if message["out"] else message.get("author") or ""
            if (
                message["sort"] == reaction.get("targetSentTimestamp")
                and self._actor_id(author) in targets
            ):
                self._apply_reaction(
                    message, actor, str(reaction.get("emoji") or ""), name,
                    remove=bool(reaction.get("isRemove")),
                )
                break

    def _prune_expired(self) -> None:
        now = time.time()
        changed = False
        for chat in self._chats.values():
            kept = [m for m in chat["messages"] if m.get("expires", now + 1) > now]
            if len(kept) != len(chat["messages"]):
                chat["messages"] = kept
                changed = True
        if changed:
            self._save()

    def _emit_message(self, chat_id: str, message: dict[str, Any]) -> None:
        self._hub.emit(
            {
                "type": "message",
                "module": KEY,
                "chat": self._chat_dict(chat_id),
                "message": self._message(message).to_dict(),
            }
        )

    async def _handle(self, data: dict[str, Any]) -> None:
        envelope = data.get("envelope") if isinstance(data, dict) else None
        if not isinstance(envelope, dict):
            return
        uuid = envelope.get("sourceUuid")
        number = envelope.get("sourceNumber") or envelope.get("source")
        if isinstance(number, str) and not number.startswith("+"):
            number = None
        call = envelope.get("callMessage")
        if isinstance(call, dict):
            self._handle_call(call, user_chat_id(uuid, number), envelope)
            return
        typing = envelope.get("typingMessage")
        if isinstance(typing, dict):
            self._handle_typing(typing, uuid, number)
            return
        self._merge_number_chat(uuid, number)
        if uuid and number:
            self._by_number[number] = uuid
        source_chat = user_chat_id(uuid, number)
        source_name = str(envelope.get("sourceName") or "")
        if source_chat and source_name and source_chat not in self._names:
            self._names[source_chat] = source_name

        data_message = envelope.get("dataMessage")
        edit = envelope.get("editMessage")
        sync = envelope.get("syncMessage")
        receipt = envelope.get("receiptMessage")
        if isinstance(edit, dict) and (author := uuid or number):
            self._receive_edit(edit, envelope, source_chat, author, out=False)
        elif isinstance(data_message, dict):
            self._handle_data(data_message, envelope, source_chat, source_name, uuid or number)
        elif isinstance(sync, dict):
            if self.account and uuid:
                self._by_number[self.account] = uuid
            self._handle_sync(sync)
        elif isinstance(receipt, dict) and receipt.get("isRead"):
            self._handle_read_receipt(receipt, source_chat)

    def _receive_edit(
        self, edit: dict[str, Any], envelope: dict[str, Any], chat_id: str | None,
        author: str, *, out: bool,
    ) -> None:
        data = edit.get("dataMessage") or {}
        group = (data.get("groupInfo") or {}).get("groupId")
        if group:
            chat_id = group_chat_id(str(group))
        text = data.get("message")
        stamp = data.get("timestamp") or envelope.get("timestamp")
        target = edit.get("targetSentTimestamp")
        if (
            not chat_id or not isinstance(text, str) or not isinstance(stamp, int)
            or not isinstance(target, int) or stamp <= target
        ):
            return
        actor = self._actor_id(author)
        for message in reversed(self._chats.get(chat_id, {}).get("messages", [])):
            if (
                message["sort"] == target and message["out"] == out
                and (out or self._actor_id(message.get("author") or "") == actor)
            ):
                self._apply_edit(message, text, stamp)
                return
        if edited_at := _iso(stamp):
            self._hub.emit_edit(
                KEY, chat_id, _message_id(chat_id, target, author, out=out),
                text, edited_at,
            )

    def _apply_edit(self, message: dict[str, Any], text: str, stamp: int) -> None:
        edited_at = _iso(stamp)
        if (
            message.get("deleted") or edited_at is None
            or stamp <= message.get("edit_stamp", message["sort"])
        ):
            return
        message["text"] = text
        message["edit_stamp"] = stamp
        message["edit_count"] = message.get("edit_count", 0) + 1
        allowed, _ = self._editability(message)
        self._save()
        self._hub.emit_edit(
            KEY, message["chat_id"], message["id"], text, edited_at,
            edit_allowed=allowed,
        )

    def _handle_typing(
        self, typing: dict[str, Any], uuid: str | None, number: str | None
    ) -> None:
        action = typing.get("action")
        if action not in ("STARTED", "STOPPED") or not (uuid or number):
            return
        actor = self._actor_id(uuid or number or "")
        account = self.account
        if account and (number == account or actor == self._actor_id(account)):
            return
        stamp = typing.get("timestamp")
        if isinstance(stamp, int) and stamp < (time.time() - 15) * 1000:
            return
        group = typing.get("groupId")
        if isinstance(group, str) and group:
            chat_id = group_chat_id(group)
        else:
            chat_id = user_chat_id(uuid, number)
            number_chat = user_chat_id(None, number)
            if chat_id not in self._chats and number_chat in self._chats:
                chat_id = number_chat
        if chat_id:
            self._hub.emit_typing(
                KEY, chat_id, {actor: action == "STARTED"}, timeout=15
            )

    def _handle_data(
        self,
        data_message: dict[str, Any],
        envelope: dict[str, Any],
        source_chat: str | None,
        source_name: str,
        author: str | None,
    ) -> None:
        text = str(data_message.get("message") or "")
        attachments = [a for a in data_message.get("attachments") or [] if isinstance(a, dict)]
        contact = _shared_contact(data_message)
        sticker = isinstance(data_message.get("sticker"), dict)
        if data_message.get("viewOnce"):
            # View-once media is only meant for the phone
            attachments, text = [], text or home_text(self.hass, "messenger_view_once")
            contact, sticker = None, False
        group = data_message.get("groupInfo") or {}
        chat_id = group_chat_id(str(group.get("groupId") or "")) if group else source_chat
        if not chat_id:
            return
        deletion = data_message.get("remoteDelete")
        if isinstance(deletion, dict) and author:
            self._receive_delete(chat_id, deletion, author, out=False)
            return
        if self._receive_admin_delete(chat_id, data_message.get("adminDelete")):
            return
        reaction = data_message.get("reaction")
        if isinstance(reaction, dict) and author:
            actor = self._actor_id(author)
            own = actor == self._actor_id(self.account or "")
            self._incoming_reaction(
                chat_id, reaction, "" if own else actor,
                source_name or self._author_name(author) or author,
            )
            return
        if "expiresInSeconds" in data_message and (
            chat_id in self._chats or text or attachments
        ):
            self._remember_timer(chat_id, int(data_message["expiresInSeconds"] or 0))
        if not (text or attachments or contact or sticker):
            return
        kind = "group" if chat_id.startswith("g:") else "user"
        if kind == "group" and group.get("groupName") and chat_id not in self._names:
            self._names[chat_id] = str(group["groupName"])
        ts = int(data_message.get("timestamp") or envelope.get("timestamp") or time.time() * 1000)
        message = self._add_message(
            chat_id,
            kind,
            ts=ts,
            text=text or (contact["name"] if contact else ""),
            out=False,
            author=author,
            sender=source_name or self._names.get(source_chat or "", ""),
            attachments=attachments,
            expires_in=int(data_message.get("expiresInSeconds") or 0),
            quote_info=data_message.get("quote"),
            contact=contact,
            sticker=sticker,
            view_once=bool(data_message.get("viewOnce")),
        )
        if message:
            self._emit_message(chat_id, message)

    def _handle_sync(self, sync: dict[str, Any]) -> None:
        sent = sync.get("sentMessage")
        if isinstance(sent, dict):
            text = str(sent.get("message") or "")
            attachments = [a for a in sent.get("attachments") or [] if isinstance(a, dict)]
            contact = _shared_contact(sent)
            sticker = isinstance(sent.get("sticker"), dict)
            group = sent.get("groupInfo") or {}
            chat_id = (
                group_chat_id(str(group.get("groupId") or ""))
                if group
                else user_chat_id(
                    sent.get("destinationUuid"),
                    sent.get("destinationNumber") or sent.get("destination"),
                )
            )
            edit = sent.get("editMessage")
            reaction = sent.get("reaction")
            if chat_id in self._chats and "expiresInSeconds" in sent:
                self._remember_timer(chat_id, int(sent["expiresInSeconds"] or 0))
            deletion = sent.get("remoteDelete")
            if isinstance(edit, dict):
                self._receive_edit(edit, sent, chat_id, self.account or "", out=True)
            elif chat_id and isinstance(deletion, dict):
                self._receive_delete(chat_id, deletion, self.account or "", out=True)
            elif chat_id and self._receive_admin_delete(
                chat_id, sent.get("adminDelete")
            ):
                pass
            elif chat_id and isinstance(reaction, dict):
                self._incoming_reaction(chat_id, reaction, "", "")
            elif chat_id and (text or attachments or contact or sticker):
                message = self._add_message(
                    chat_id,
                    "group" if chat_id.startswith("g:") else "user",
                    ts=int(sent.get("timestamp") or time.time() * 1000),
                    text=text or (contact["name"] if contact else ""),
                    out=True,
                    author=None,
                    sender="",
                    attachments=attachments,
                    expires_in=int(sent.get("expiresInSeconds") or 0),
                    quote_info=sent.get("quote"),
                    contact=contact,
                    sticker=sticker,
                    view_once=bool(sent.get("viewOnce")),
                )
                if message:
                    self._emit_message(chat_id, message)
        for read in sync.get("readMessages") or []:
            # Read on the phone: clear the unread counter of that chat
            chat_id = user_chat_id(read.get("senderUuid"), read.get("senderNumber") or read.get("sender"))
            for cid, chat in self._chats.items():
                if chat.get("unread") and (cid == chat_id or self._has_author(chat, read)):
                    self._clear_unread(cid)

    @staticmethod
    def _has_author(chat: dict[str, Any], read: dict[str, Any]) -> bool:
        ts = read.get("timestamp")
        author = read.get("senderUuid") or read.get("senderNumber") or read.get("sender")
        return chat.get("kind") == "group" and any(
            m.get("sort") == ts and m.get("author") == author for m in chat["messages"][-50:]
        )

    def _clear_unread(self, chat_id: str) -> None:
        chat = self._chats[chat_id]
        chat["unread"] = 0
        for message in chat["messages"]:
            if not message["out"]:
                message["read"] = True
        self._save()
        self._hub.emit({"type": "read", "module": KEY, "chat_id": chat_id, "outbox": False})

    def _handle_read_receipt(self, receipt: dict[str, Any], source_chat: str | None) -> None:
        stamps = {str(ts) for ts in receipt.get("timestamps") or []}
        if not stamps:
            return
        candidates = [source_chat] if source_chat in self._chats else []
        candidates += [c for c, chat in self._chats.items() if chat.get("kind") == "group"]
        for chat_id in candidates:
            ids = []
            for message in self._chats[chat_id]["messages"]:
                if message["out"] and not message["read"] and message["id"] in stamps:
                    message["read"] = True
                    ids.append(message["id"])
            if ids:
                self._save()
                self._hub.emit(
                    {"type": "read", "module": KEY, "chat_id": chat_id, "ids": ids, "outbox": True}
                )

    # ---- MessengerModule API ---------------------------------------------

    def _require_connected(self) -> str:
        if self.status != STATUS_CONNECTED or not self.account:
            raise MessengerError("Signal is not connected")
        return self.account

    async def async_list_chats(self, limit: int) -> list[dict[str, Any]]:
        """Return the newest chats from the local history (plus groups)."""
        self._require_connected()
        self._prune_expired()
        ids = sorted(self._chats, key=lambda c: self._chats[c].get("last_sort", 0), reverse=True)
        ids += [g for g in self._groups if g not in self._chats]
        return [self._chat_dict(chat_id) for chat_id in ids[:limit]]

    async def async_get_messages(
        self, chat_id: str, limit: int, before: int | str | None
    ) -> list[dict[str, Any]]:
        """Return stored messages oldest first."""
        self._require_connected()
        self._prune_expired()
        messages = (self._chats.get(chat_id) or {}).get("messages") or []
        if before:
            try:
                limit_sort = int(before)
            except (TypeError, ValueError) as err:
                raise MessengerError("Invalid cursor") from err
            messages = [m for m in messages if m["sort"] < limit_sort]
        return [self._message(m).to_dict() for m in messages[-limit:]]

    async def async_get_forward_source(
        self, chat_id: str, message_id: str
    ) -> MessengerMessage:
        """Find the original in Signal's local, non-expired history."""
        self._require_connected()
        self._prune_expired()
        messages = self._chats.get(chat_id, {}).get("messages", [])
        original = next(
            (message for message in messages if message["id"] == message_id), None
        )
        if original is None or original.get("extra_attachment_ids"):
            raise MessageForwardNotAllowed
        message = self._message(original)
        att = original.get("att")
        if message.media and message.media[0].file is None and att:
            message.media[0].file = {"name": att.get("name"), "size": att.get("size")}
        return message

    def _quote_fields(
        self, chat_id: str, reply_to: str | None
    ) -> tuple[dict[str, Any], dict[str, Any] | None]:
        """Request fields and stored quote for an answer to a message."""
        if not reply_to:
            return {}, None
        messages = (self._chats.get(chat_id) or {}).get("messages") or []
        quoted = next((m for m in messages if m["id"] == reply_to), None)
        if quoted is None or quoted.get("deleted"):
            raise MessengerError("Message not found")
        author = self.account if quoted["out"] else quoted.get("author")
        if not author:
            raise MessengerError("Cannot answer this message")
        fields = {
            "quote_timestamp": quoted["sort"],
            "quote_author": author,
            "quote_message": str(quoted.get("text") or ""),
        }
        return fields, {
            "id": quoted["sort"], "author": author, "text": fields["quote_message"],
        }

    def _edit_quote_fields(self, message: dict[str, Any]) -> dict[str, Any] | None:
        reply = message.get("reply")
        if not reply:
            return {}
        if reply.get("deleted") or self._hub.is_deleted(
            KEY, message["chat_id"], reply["id"],
        ):
            return None
        snapshot: dict[str, Any] | None = message.get("edit_quote")
        if snapshot:
            return snapshot
        # Older stored messages only have the display quote and the source ID.
        try:
            fields, _ = self._quote_fields(message["chat_id"], reply["id"])
        except MessengerError:
            return None
        return fields

    async def _async_send(
        self,
        chat_id: str,
        text: str,
        reply_to: str | None,
        attachment: tuple[OutgoingMedia, str] | None = None,
        mentions: list[dict[str, Any]] | None = None,
        account: str | None = None,
    ) -> dict[str, Any]:
        # The account the caller started with; this instance never changes it
        connected = self._require_connected()
        if account is not None and account != connected:
            raise MessengerError("Signal is not connected")
        account = connected
        fields, quote_info = self._quote_fields(chat_id, reply_to)
        body: dict[str, Any] = {
            "number": account,
            "recipients": [recipient_for(chat_id)],
            "message": text,
            **fields,
        }
        if mentions:
            sig_mentions = [
                {
                    "start": m["offset"],
                    "length": m["length"],
                    "author": str(m["id"]),
                }
                for m in mentions
                if isinstance(m, dict)
                and m.get("id")
                and isinstance(m.get("offset"), int)
                and isinstance(m.get("length"), int)
            ]
            if sig_mentions:
                body["mentions"] = sig_mentions
        if attachment is not None:
            body["base64_attachments"] = [attachment[1]]
            if attachment[0].view_once:
                body["view_once"] = True
        result = await self._client.request(
            "POST", "/v2/send", json_body=body, timeout=120, send=True
        )
        ts = self._sent_stamp(result, chat_id, late=True)
        late = self._stopping
        # Signal took the message: its history entry must survive a caller
        # that is cancelled meanwhile, e.g. the family bridge on unload.
        task = self.hass.async_create_task(
            self._settle_sent(chat_id, ts, text, attachment, quote_info),
            "chatassistant signal sent message",
            eager_start=True,
        )
        self._settling.add(task)
        task.add_done_callback(self._settling.discard)
        sent = await asyncio.shield(task)
        if late:
            # Answered after the stop: kept in this account's history, but
            # not reported, the card may show another account by now
            raise MessengerSendUnconfirmedError("Signal was stopped")
        return sent

    async def _settle_sent(
        self,
        chat_id: str,
        ts: int,
        text: str,
        attachment: tuple[OutgoingMedia, str] | None,
        quote_info: dict[str, Any] | None,
    ) -> dict[str, Any]:
        """Keep a confirmed send: its file and its history entry."""
        attachments: list[dict[str, Any]] = []
        once = attachment is not None and attachment[0].view_once
        media_lost = False
        if attachment is not None:
            media = attachment[0]
        if attachment is not None and not once:
            # A view-once photo stays with the recipient, here only the note.
            try:
                name = await self.hass.async_add_executor_job(
                    self._write_sent, ts, media.data
                )
                if self._hub.is_deleted(KEY, chat_id, ts):
                    await self.hass.async_add_executor_job(self._remove_sent, name)
            except OSError as err:
                # Sent anyway: a local copy is missing, not the message
                _LOGGER.warning("Could not keep the sent Signal file: %s", err)
                media_lost = True
            else:
                attachments = [
                    {
                        "id": f"local:{name}",
                        "contentType": media.mime,
                        "filename": media.filename,
                        "size": len(media.data),
                    }
                ]
        message = self._add_message(
            chat_id,
            "group" if chat_id.startswith("g:") else "user",
            ts=ts,
            text=text or (home_text(self.hass, "messenger_view_once") if once else ""),
            out=True,
            author=None,
            sender="",
            attachments=attachments,
            expires_in=self._chat_timer(chat_id) or 0,
            quote_info=quote_info,
            view_once=once,
            media_lost=media_lost,
        )
        if self._stopping and message is not None and self._owns_history():
            # Too late for the delayed save of a running instance
            await self._store.async_save(self._data())
        if message is None:
            return MessengerMessage(
                module=KEY, chat_id=chat_id, id=None, text=text, out=True
            ).to_dict()
        return self._message(message).to_dict()

    async def async_send_text(
        self,
        chat_id: str,
        text: str,
        reply_to: str | None = None,
        mentions: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Send a message as the account."""
        return await self._async_send(chat_id, text, reply_to, mentions=mentions)

    async def async_list_participants(self, chat_id: str) -> list[dict[str, Any]]:
        """Return known participants from the chat history/directory."""
        chat = self._chats.get(chat_id)
        if chat is None:
            return []
        if not chat_id.startswith("g:"):
            return [{"id": chat_id.split(":", 1)[-1], "name": self._names.get(chat_id, "")}]
        seen: dict[str, str] = {}
        for msg in chat.get("messages", []):
            author = msg.get("author")
            if isinstance(author, str) and author and not self._is_own_author(author):
                actor = self._actor_id(author)
                if actor not in seen:
                    seen[actor] = self._author_name(author) or msg.get("sender") or actor
        return [{"id": uid, "name": name} for uid, name in seen.items()]

    async def async_edit_message(
        self, chat_id: str, message_id: str, text: str
    ) -> None:
        """Use the original Signal timestamp to edit an outgoing message."""
        async with self._edit_lock:
            account = self._require_connected()
            messages = self._chats.get(chat_id, {}).get("messages", [])
            original = next(
                (message for message in messages if message["id"] == message_id),
                None,
            )
            if original is None:
                raise MessageEditNotAllowed
            allowed, deadline = self._editability(original)
            if not allowed or not message_window_open(deadline):
                raise MessageEditNotAllowed
            quote_fields = self._edit_quote_fields(original)
            if quote_fields is None:
                raise MessageEditNotAllowed
            result = await self._client.request(
                "POST", "/v2/send",
                json_body={
                    "number": account, "recipients": [recipient_for(chat_id)],
                    "message": text, "edit_timestamp": original["sort"], **quote_fields,
                },
            )
            stamp = self._sent_stamp(result, chat_id, required=True)
            self._apply_edit(original, text, stamp)

    def _receive_admin_delete(self, chat_id: str, deletion: Any) -> bool:
        if not isinstance(deletion, dict) or not chat_id.startswith("g:"):
            return False
        uuid = deletion.get("targetAuthorUuid")
        number = deletion.get("targetAuthorNumber")
        if isinstance(uuid, str) and isinstance(number, str) and valid_phone(number):
            self._by_number[number] = uuid
        author = uuid or number or deletion.get("targetAuthor")
        if isinstance(author, str) and author:
            self._receive_delete(
                chat_id, deletion, author, out=self._is_own_author(author)
            )
        return True

    def _receive_delete(
        self, chat_id: str, deletion: dict[str, Any], author: str, *, out: bool
    ) -> None:
        target = deletion.get("targetTimestamp", deletion.get(
            "targetSentTimestamp", deletion.get("timestamp"),
        ))
        if type(target) is not int or target <= 0:
            return
        ids = self._target_ids(chat_id, target, author, out=out)
        for original in reversed(self._chats.get(chat_id, {}).get("messages", [])):
            if original["sort"] != target or original["id"] not in ids:
                continue
            if original["out"] == out:
                self._mark_deleted(chat_id, original["id"], original)
            elif not chat_id.startswith("g:"):
                return  # A direct-chat timestamp may also belong to the other author.
        for mid in ids:
            self._mark_deleted(chat_id, mid)

    def _scrub_quote(self, message: dict[str, Any], target_id: str = "") -> bool:
        reply = message.get("reply")
        if not reply or reply.get("deleted"):
            return False
        chat_id = message["chat_id"]
        mid = str(reply["id"])
        deleted = self._hub.is_deleted(KEY, chat_id, mid)
        if not deleted and chat_id.startswith("g:") and mid.isdigit():
            # Older fallbacks saved only the timestamp, even for group messages.
            if snapshot := message.get("edit_quote"):
                author = snapshot["quote_author"]
                ids = self._target_ids(
                    chat_id, int(mid), author, out=self._is_own_author(author),
                )
                deleted = any(self._hub.is_deleted(KEY, chat_id, mid) for mid in ids)
            else:
                deleted = bool(target_id and target_id.partition("-")[0] == mid)
        if not deleted:
            return False
        message["reply"] = {**reply, "text": "", "deleted": True}
        message.pop("edit_quote", None)
        return True

    def _mark_deleted(
        self, chat_id: str, message_id: str, original: dict[str, Any] | None = None
    ) -> None:
        changed = original is not None and not original.get("deleted")
        if original is not None:
            self._forget_attachments(original)
            sanitized = deleted_message(original)
            original.clear()
            original.update(sanitized)
        self._hub.emit_deleted(KEY, chat_id, message_id, original)
        for message in self._chats.get(chat_id, {}).get("messages", []):
            changed = self._scrub_quote(message, message_id) or changed
        if changed:
            self._save()
        kind, _, peer = chat_id.partition(":")
        if kind == "u":
            for number, uuid in self._by_number.items():
                if uuid == peer:
                    self._hub.emit_deleted(KEY, f"n:{number[1:]}", message_id)
        elif kind == "n" and (peer_uuid := self._by_number.get(f"+{peer}")):
            self._hub.emit_deleted(KEY, f"u:{peer_uuid}", message_id)

    async def async_delete_message(self, chat_id: str, message_id: str) -> None:
        """Check author and age before requesting a Signal remote deletion."""
        async with self._edit_lock:
            account = self._require_connected()
            self._prune_expired()
            messages = self._chats.get(chat_id, {}).get("messages", [])
            original = next((m for m in messages if m["id"] == message_id), None)
            if original is None:
                raise MessageDeleteNotAllowed
            message = self._message(original)
            if not message.delete_allowed or not message_window_open(
                message.delete_until
            ):
                raise MessageDeleteNotAllowed
            await self._client.request(
                "DELETE", f"/v1/remote-delete/{SignalClient.num(account)}",
                json_body={
                    "recipient": recipient_for(chat_id), "timestamp": original["sort"],
                },
            )
            self._mark_deleted(chat_id, message_id, original)

    def _forget_attachments(self, message: dict[str, Any]) -> None:
        primary = (message.get("att") or {}).get("id")
        for attachment in [primary, *message.get("extra_attachment_ids", [])]:
            if isinstance(attachment, str) and (
                LOCAL_ATT_RE.fullmatch(attachment)
                or GATEWAY_ATT_RE.fullmatch(attachment)
            ):
                self._attachment_cleanup.add(attachment)
        self._schedule_attachment_cleanup()

    def _schedule_attachment_cleanup(self) -> None:
        if not self._attachment_cleanup or self.status != STATUS_CONNECTED:
            return
        if self._attachment_task is None or self._attachment_task.done():
            self._attachment_task = self.hass.async_create_background_task(
                self._async_clear_attachments(), "chatassistant_signal_delete_media"
            )

    async def _async_clear_attachments(self) -> None:
        attempted: set[str] = set()
        while pending := self._attachment_cleanup - attempted:
            # Keep retryable IDs in the store even after deleting the message locally.
            await self._store.async_save(self._data())
            for attachment in pending:
                try:
                    if LOCAL_ATT_RE.fullmatch(attachment):
                        await self.hass.async_add_executor_job(
                            self._remove_sent, attachment[6:]
                        )
                    else:
                        await self._client.request(
                            "DELETE", f"/v1/attachments/{quote(attachment, safe='')}",
                            missing_ok=True,
                        )
                except (MessengerError, OSError) as err:
                    _LOGGER.debug(
                        "Signal attachment cleanup failed (%s)", type(err).__name__
                    )
                else:
                    self._attachment_cleanup.discard(attachment)
            attempted.update(pending)
        self._save()

    def _remove_sent(self, stamp: str) -> None:
        (self._media_dir() / stamp).unlink(missing_ok=True)

    async def async_send_typing(self, chat_id: str) -> None:
        """Send a typing indicator through signal-cli-rest-api."""
        account = self._require_connected()
        await self._client.request(
            "PUT",
            f"/v1/typing-indicator/{SignalClient.num(account)}",
            json_body={"recipient": recipient_for(chat_id)},
        )

    async def async_react(
        self, chat_id: str, message_id: str, emoji: str, *, remove: bool
    ) -> None:
        """React to the stored message using its author and send timestamp."""
        account = self._require_connected()
        self._prune_expired()
        messages = self._chats.get(chat_id, {}).get("messages", [])
        message = next((item for item in messages if item["id"] == message_id), None)
        if message is None:
            raise MessengerError
        author = account if message["out"] else message.get("author")
        if not author:
            raise MessengerError
        own = message.get("reaction_actors", {}).get("")
        if remove and (not own or reaction_emoji(own[0]) != emoji):
            return
        value = own[0] if remove else emoji
        await self._client.request(
            "DELETE" if remove else "POST",
            f"/v1/reactions/{SignalClient.num(account)}",
            json_body={
                "recipient": recipient_for(chat_id),
                "reaction": value,
                "target_author": author,
                "timestamp": message["sort"],
            },
        )
        self._apply_reaction(message, "", value, "", remove=remove)

    async def async_send_contact(
        self, chat_id: str, contact: ContactCard, reply_to: str | None = None
    ) -> dict[str, Any]:
        """Send the contact as a Signal file attachment."""
        return await self._async_send_contact_file(chat_id, contact, reply_to)

    @callback
    def _handle_call(
        self, call: dict[str, Any], chat_id: str | None, envelope: dict[str, Any]
    ) -> None:
        """Announce a call; Signal offers no way to answer or reject it here."""
        for key in ("hangupMessage", "busyMessage", "answerMessage"):
            if isinstance(end := call.get(key), dict):
                self._hub.end_call(KEY, str(end.get("id") or ""))
        offer = call.get("offerMessage")
        if not chat_id or not isinstance(offer, dict):
            return
        # Offers delivered after a reconnect belong to calls that are long over.
        sent_at = int(envelope.get("timestamp") or 0) / 1000
        if sent_at and time.time() - sent_at > CALL_RING_SECONDS:
            return
        self._hub.emit_call(
            self,
            str(offer.get("id") or ""),
            chat_id,
            self._names.get(chat_id) or str(envelope.get("sourceName") or ""),
            video="VIDEO" in str(offer.get("type") or "").upper(),
        )

    def _chat_timer(self, chat_id: str) -> int | None:
        """Return the last timer seen in this chat, None if there was none."""
        timer = (self._chats.get(chat_id) or {}).get("timer")
        return timer if isinstance(timer, int) else None

    def chat_timer_options(self, chat_id: str) -> tuple[int, ...]:
        """Signal's gateway drops a zero silently, so "off" is not offered."""
        return tuple(sec for sec in super().chat_timer_options(chat_id) if sec)

    async def async_chat_info(self, chat_id: str) -> dict[str, Any]:
        """Return what the local directory knows about the chat."""
        self._require_connected()
        group = chat_id.startswith("g:")
        info: dict[str, Any] = {
            "name": self._names.get(chat_id) or chat_id,
            "kind": "group" if group else "direct",
        }
        if (timer := self._chat_timer(chat_id)) is not None:
            info["chat_timer"] = timer
        if group and (
            description := str(
                (self._groups.get(chat_id) or {}).get("description") or ""
            ).strip()
        ):
            info["description"] = description
        return info

    async def async_set_chat_timer(
        self, chat_id: str, seconds: int
    ) -> dict[str, Any]:
        """Set the timer of a contact or group."""
        account = SignalClient.num(self._require_connected())
        if seconds not in self.chat_timer_options(chat_id):
            raise messenger_action_error("messenger_timer_off_unsupported")
        recipient = recipient_for(chat_id)
        if chat_id.startswith("g:"):
            await self._client.request(
                "PUT",
                f"/v1/groups/{account}/{quote(recipient, safe='')}",
                json_body={"expiration_time": seconds},
                timeout=60,
            )
        else:
            await self._client.request(
                "PUT",
                f"/v1/contacts/{account}",
                json_body={"recipient": recipient, "expiration_in_seconds": seconds},
                timeout=60,
            )
        self._remember_timer(chat_id, seconds)
        return {"chat_id": chat_id, "seconds": seconds}

    def _remember_timer(self, chat_id: str, seconds: int) -> None:
        chat = self._chat(chat_id, "group" if chat_id.startswith("g:") else "user")
        if chat.get("timer") != seconds:
            chat["timer"] = seconds
            self._save()

    async def async_send_media(
        self,
        chat_id: str,
        media: OutgoingMedia,
        caption: str,
        reply_to: str | None = None,
    ) -> dict[str, Any]:
        """Send a photo, video, voice message or file."""
        if media.view_once and "view_once" not in self.capabilities:
            raise messenger_action_error("messenger_view_once_unsupported")
        if media.view_once and media.kind not in ("photo", "video"):
            raise messenger_action_error("messenger_view_once_media_only")
        account = self._require_connected()
        if media.kind == "voice":
            converted = await async_convert_voice(self.hass, media, "aac")
            media = converted or replace(media, kind="audio")
        name = re.sub(r"[;,\s]", "_", media.filename) or "file"
        data_url = (
            f"data:{media.mime};filename={name};base64,"
            + base64.b64encode(media.data).decode()
        )
        return await self._async_send(
            chat_id, caption, reply_to, (media, data_url), account=account
        )

    async def async_search(
        self, chat_id: str, query: str, limit: int
    ) -> list[dict[str, Any]]:
        """Search the local history of a chat, newest first."""
        self._require_connected()
        self._prune_expired()
        messages = (self._chats.get(chat_id) or {}).get("messages") or []
        hits = [
            m
            for m in reversed(messages)
            if not m.get("deleted") and (
                text_matches(m.get("text"), query)
                or text_matches((m.get("att") or {}).get("name"), query)
            )
        ]
        return [self._message(m).to_dict() for m in hits[:limit]]

    def _media_dir(self) -> Path:
        return Path(self.hass.config.path(*SENT_MEDIA_DIR))

    def _write_sent(self, ts: int, data: bytes) -> str:
        """Keep a sent file and return its name.

        A stamp from the gateway and a local fallback stamp can be equal:
        the second file then gets a longer name, which no stamp can have.
        """
        folder = self._media_dir()
        folder.mkdir(parents=True, exist_ok=True)
        for name in (str(ts), *(f"{ts}{index:02d}" for index in range(1, 100))):
            try:
                with (folder / name).open("xb") as file:
                    file.write(data)
            except FileExistsError:
                continue
            break
        else:
            raise OSError("No free name for the sent Signal file")
        files = sorted(folder.iterdir(), key=lambda f: f.stat().st_mtime)
        for old in files[:-SENT_MEDIA_KEEP]:
            old.unlink(missing_ok=True)
        return name

    def _read_sent(self, ts: str) -> bytes | None:
        path = self._media_dir() / ts
        return path.read_bytes() if path.is_file() else None

    async def async_mark_read(self, chat_id: str) -> None:
        """Send read receipts for unread messages and clear the counter."""
        account = self._require_connected()
        chat = self._chats.get(chat_id)
        if not chat:
            return
        unread = [m for m in chat["messages"] if not m["out"] and not m["read"]]
        chat["unread"] = 0
        for message in unread:
            message["read"] = True
        self._save()
        num = SignalClient.num(account)
        for message in unread[-RECEIPT_BATCH:]:
            if not message.get("author"):
                continue
            try:
                await self._client.request(
                    "POST",
                    f"/v1/receipts/{num}",
                    json_body={
                        "receipt_type": "read",
                        "recipient": message["author"],
                        "timestamp": message["sort"],
                    },
                )
            except MessengerError as err:
                _LOGGER.debug("Signal read receipt failed: %s", _without_numbers(err))

    async def async_get_media(self, chat_id: str, message_id: str) -> tuple[bytes, str]:
        """Return the attachment of a message (received via gateway or sent here)."""
        account = self._require_connected()
        if message_id.startswith(AVATAR_PREFIX):
            if not chat_id.startswith("u:") or self._avatars.get(chat_id) != message_id:
                raise MessengerError("No avatar")
            num = SignalClient.num(account)
            data, mime = await self._client.request(
                "GET", f"/v1/contacts/{num}/{quote(chat_id[2:], safe='')}/avatar",
                raw=True, timeout=30,
            )
            mime = str(mime or "").split(";")[0].strip()
            if mime not in AVATAR_TYPES or len(data) > AVATAR_MAX_BYTES:
                raise MessengerError("Unsupported avatar image")
            return data, mime
        messages = (self._chats.get(chat_id) or {}).get("messages") or []
        message = next((m for m in messages if m["id"] == message_id), None)
        att = (message or {}).get("att") or {}
        content_type = str(att.get("type") or "") or "application/octet-stream"
        att_id = str(att.get("id") or "")
        if not att_id:
            raise MessengerError("No attachment")
        if att_id.startswith("local:"):
            if not LOCAL_ATT_RE.match(att_id):
                raise MessengerError("No attachment")
            local = await self.hass.async_add_executor_job(self._read_sent, att_id[6:])
            if local is None:
                raise MessengerError("No attachment")
            return local, content_type
        data, _ = await self._client.request(
            "GET", f"/v1/attachments/{quote(str(att['id']), safe='.')}", raw=True, timeout=60
        )
        if len(data) > MESSENGER_MEDIA_MAX_BYTES:
            raise MessengerError("File too large")
        return data, content_type

    async def async_list_contacts(self) -> list[dict[str, Any]]:
        """Return the Signal contacts of the linked account (v2.75.9)."""
        account = self._require_connected()
        own = user_chat_id(self._by_number.get(account), account)
        contacts = [
            {
                "id": chat_id,
                "name": self._names.get(chat_id) or number or self._fallback_name(chat_id),
                "detail": number,
            }
            for chat_id, number in self._contacts.items()
            if chat_id != own
        ]
        return sorted(contacts, key=lambda c: c["name"].casefold())

    async def async_open_chat(self, address: str) -> dict[str, Any]:
        """Start a chat with a phone number registered at Signal or a known contact."""
        account = self._require_connected()
        if address in self._contacts:
            return self._chat_dict(address)
        number = address.replace(" ", "").replace("-", "").replace("/", "")
        if number.startswith("00"):
            number = "+" + number[2:]
        if not valid_phone(number):
            raise MessengerError(home_text(self.hass, "signal_number_format"))
        result = await self._client.request(
            "GET", f"/v1/search/{SignalClient.num(account)}", params={"numbers": number}
        )
        entry = next((r for r in result or [] if isinstance(r, dict)), {})
        if not entry.get("registered"):
            raise MessengerError(home_text(self.hass, "signal_number_unused"))
        uuid = self._by_number.get(number)
        chat_id = f"u:{uuid}" if uuid else f"n:{number[1:]}"
        self._names.setdefault(chat_id, number)
        return self._chat_dict(chat_id)

    async def async_get_qr(self) -> str | None:
        """Return a QR code to link this gateway to a phone (data URL)."""
        if self.status != STATUS_PAIRING:
            return None
        now = time.monotonic()
        if self._qr and now - self._qr[0] < QR_CACHE_SECONDS:
            return self._qr[1]
        data, content_type = await self._client.request(
            "GET", "/v1/qrcodelink", params={"device_name": DEVICE_NAME}, raw=True, timeout=30
        )
        mime = content_type if content_type.startswith("image/") else "image/png"
        url = f"data:{mime};base64,{base64.b64encode(data).decode()}"
        self._qr = (now, url)
        return url
