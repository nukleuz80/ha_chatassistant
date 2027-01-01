"""Common interface for messenger modules."""
from __future__ import annotations

from abc import ABC, abstractmethod
import asyncio
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
import logging
import math
import re
from time import time
from typing import TYPE_CHECKING, Any, Literal, TypedDict
import unicodedata

from homeassistant.exceptions import HomeAssistantError

from ..const import DOMAIN
from ..phonebook import parse_vcards
from ..privacy import redact_sensitive_text

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

STATUS_STARTING = "starting"
STATUS_PAIRING = "pairing"
STATUS_CONNECTED = "connected"
STATUS_UNAUTHORIZED = "unauthorized"
STATUS_ERROR = "error"
STATUS_STOPPED = "stopped"
# Error of a module whose pairing QR code ran out before it was ever linked
QR_EXPIRED = "qr_expired"
_LOGGER = logging.getLogger(__name__)


class AvailabilityLogger:
    """Log one info entry when an external service goes down and one when it recovers."""

    def __init__(self, logger: logging.Logger, label: str) -> None:
        self._logger = logger
        self._label = label
        self._unavailable_logged = False

    def set_unavailable(self, reason: str = "") -> None:
        """Log unavailability once per outage; subsequent retries log at debug."""
        safe = redact_sensitive_text(str(reason or "").strip())[:200]
        if not self._unavailable_logged:
            self._unavailable_logged = True
            if safe:
                self._logger.info("%s is unavailable (%s)", self._label, safe)
            else:
                self._logger.info("%s is unavailable", self._label)
        elif safe:
            self._logger.debug("%s still unavailable (%s)", self._label, safe)

    def set_available(self) -> None:
        """Log recovery once when returning from an unavailable state."""
        if self._unavailable_logged:
            self._unavailable_logged = False
            self._logger.info("%s is back online", self._label)

    def reset(self) -> None:
        """Clear outage state without logging."""
        self._unavailable_logged = False

MessengerCapability = Literal[
    "any_reaction",
    "reactions",
    "edit",
    "delete_for_all",
    "typing",
    "presence",
    "read_receipts",
    "polls",
    "location",
    "mentions",
    "forward",
    "media_send",
    "voice_send",
    "contact_send",
    "sticker_send",
    "disappearing",
    "view_once",
    "member_tags",
    "group_create",
    "status",
    "status_text",
    "status_photo",
]
REACTION_EMOJIS = ("👍", "❤️", "😂", "😮", "😢", "🙏")
DISAPPEARING_TIMER_SECONDS: tuple[int, ...] = (0, 86400, 604800, 7776000)
# A call rings about a minute; older offers belong to calls that are over
CALL_RING_SECONDS = 60


def is_emoji(value: str) -> bool:
    """One emoji, including skin tones and joined ones; no letters or custom keys."""
    kinds = {unicodedata.category(char) for char in value}
    return len(value) <= 16 and "So" in kinds and kinds <= {"So", "Sk", "Mn", "Cf"}


def reaction_emoji(emoji: str) -> str:
    """Use one key for both forms of the heart emoji."""
    return "❤️" if emoji == "❤" else emoji


def mention_entry(
    user_id: Any,
    name: Any = "",
    *,
    offset: int | None = None,
    length: int | None = None,
    me: bool = False,
) -> dict[str, Any]:
    """Build a normalized mention entry for incoming/outgoing messages."""
    entry: dict[str, Any] = {"id": str(user_id), "name": str(name or "")}
    if (
        isinstance(offset, int)
        and isinstance(length, int)
        and offset >= 0
        and length > 0
    ):
        entry["offset"] = offset
        entry["length"] = length
    if me:
        entry["me"] = True
    return entry


@dataclass(slots=True)
class ReactionState:
    """Names, totals and the account's own reactions on one message."""

    names: dict[str, list[str]] = field(default_factory=dict)
    counts: dict[str, int] = field(default_factory=dict)
    mine: list[str] = field(default_factory=list)

    @classmethod
    def from_actors(cls, actors: Iterable[tuple[str, str, bool]]) -> ReactionState:
        """Build the full snapshot when individual reactions are available."""
        state = cls()
        for emoji, name, own in actors:
            emoji = reaction_emoji(emoji)
            state.counts[emoji] = state.counts.get(emoji, 0) + 1
            if name and not own:
                state.names.setdefault(emoji, []).append(name)
            if own and emoji not in state.mine:
                state.mine.append(emoji)
        return state

    def to_dict(self) -> dict[str, Any]:
        """Serialize the reaction fields of a messenger message."""
        return {
            "reactions": self.names,
            "reaction_counts": self.counts,
            "own_reactions": self.mine,
        }


# Shared media view of a chat (v2.21.0), like "Media, links and docs" in WhatsApp
MEDIA_KINDS = ("media", "docs", "links")
MEDIA_PAGE = 100  # messages fetched per step while scanning a chat
MEDIA_SCAN_MAX = 1000  # messages scanned per request at most
_URL_RE = re.compile(r"https?://[^\s<>\"]+")
_GEO_URI_RE = re.compile(
    r"^geo:([+-]?\d+(?:\.\d+)?),([+-]?\d+(?:\.\d+)?)(?:,[+-]?\d+(?:\.\d+)?)?(?:;.*)?$"
)
_MAP_URL_RE = re.compile(
    r"https?://(?:www\.)?(?:openstreetmap\.org/\?(?:[^#\s]*&)?mlat=([+-]?\d+(?:\.\d+)?)&mlon=([+-]?\d+(?:\.\d+)?)|(?:maps\.google\.com|google\.com/maps)/(?:\?q=|@)([+-]?\d+(?:\.\d+)?),([+-]?\d+(?:\.\d+)?))"
)


def location_dict(
    lat: Any,
    lon: Any,
    *,
    name: Any = None,
    address: Any = None,
    accuracy: Any = None,
    zone: Any = None,
) -> dict[str, Any] | None:
    """Build a validated, privacy-safe location payload."""
    try:
        lat_f = float(lat)
        lon_f = float(lon)
    except (TypeError, ValueError):
        return None
    if (
        not math.isfinite(lat_f)
        or not math.isfinite(lon_f)
        or not (-90.0 <= lat_f <= 90.0)
        or not (-180.0 <= lon_f <= 180.0)
    ):
        return None
    data: dict[str, Any] = {"lat": lat_f, "lon": lon_f}
    if isinstance(name, str) and (clean := name.strip()):
        data["name"] = clean[:200]
    if isinstance(address, str) and (clean := address.strip()):
        data["address"] = clean[:300]
    if accuracy is not None:
        try:
            acc_f = float(accuracy)
        except (TypeError, ValueError):
            acc_f = 0.0
        if math.isfinite(acc_f) and acc_f > 0:
            data["accuracy"] = acc_f
    if isinstance(zone, str) and (clean := zone.strip()):
        data["zone"] = clean[:100]
    return data


def geo_uri_coords(uri: Any) -> tuple[float, float] | None:
    """Extract (lat, lon) from an RFC 5870 geo: URI."""
    if not isinstance(uri, str):
        return None
    match = _GEO_URI_RE.match(uri.strip())
    if not match:
        return None
    parsed = location_dict(match.group(1), match.group(2))
    return (parsed["lat"], parsed["lon"]) if parsed else None


def map_url_coords(text: Any) -> tuple[float, float] | None:
    """Extract (lat, lon) from an OpenStreetMap or Google Maps link."""
    if not isinstance(text, str):
        return None
    match = _MAP_URL_RE.search(text)
    if not match:
        return None
    lat = match.group(1) or match.group(3)
    lon = match.group(2) or match.group(4)
    parsed = location_dict(lat, lon)
    return (parsed["lat"], parsed["lon"]) if parsed else None


def resolve_ha_zone(hass: HomeAssistant, lat: float, lon: float) -> str | None:
    """Return the friendly name of the HA zone containing (lat, lon), if any."""
    try:
        from homeassistant.util.location import distance

        states = hass.states.async_all("zone")
    except Exception:  # noqa: BLE001 - optional zone lookup must never fail messaging
        return None
    best_name: str | None = None
    best_radius = float("inf")
    for state in states:
        attrs = getattr(state, "attributes", {})
        z_lat = attrs.get("latitude")
        z_lon = attrs.get("longitude")
        radius = attrs.get("radius")
        if z_lat is None or z_lon is None or radius is None:
            continue
        try:
            dist = distance(lat, lon, float(z_lat), float(z_lon))
            rad_f = float(radius)
        except (TypeError, ValueError):
            continue
        if dist is not None and dist <= rad_f < best_radius:
            best_radius = rad_f
            best_name = str(getattr(state, "name", "") or attrs.get("friendly_name") or "").strip() or None
    return best_name


def message_in_media_kind(message: dict[str, Any], kind: str) -> bool:
    """Whether a message belongs to the media, docs or links view."""
    if message.get("deleted"):
        return False
    media = message.get("media")
    if kind == "media":
        return media in ("photo", "video")
    if kind == "docs":
        return media in ("document", "audio")
    if kind == "links":
        if message.get("link") or message.get("links"):
            return True
        return bool(_URL_RE.search(str(message.get("text") or "")))
    return False


class MessengerError(Exception):
    """Raised when a messenger action fails."""


class MessengerSendUnconfirmedError(MessengerError):
    """The gateway took a message, but its answer confirms no clean delivery.

    The message may have reached the chat, so callers must not send the same
    content again in another form. ``translation_key`` names the text shown
    to the user instead of the gateway's own English message.
    """

    def __init__(
        self,
        message: str = "",
        *,
        translation_key: str = "messenger_send_unconfirmed",
    ) -> None:
        super().__init__(message)
        self.translation_key = translation_key


def error_summary(err: Exception) -> str:
    """Return the kind of an error without the gateway's own text.

    Gateway answers and connection errors may hold addresses or keys:
    ``"WAHA error 502: <page>"`` becomes ``"WAHA error 502"``.
    """
    return str(err).split(":", 1)[0].strip() or type(err).__name__


class ChatInfoUnsupportedError(MessengerError):
    """Raised when a messenger module does not support chat_info."""


class GroupManagementUnsupportedError(MessengerError):
    """Raised when a messenger module or chat does not support group management."""


class GroupCreateUnsupportedError(MessengerError):
    """Raised when a messenger module does not support creating new groups."""


class MemberTagUnsupportedError(MessengerError):
    """Raised when a messenger module or chat does not support member tags."""

    def __init__(
        self, message: str = "", *, translation_key: str | None = None
    ) -> None:
        super().__init__(message)
        self.translation_key = translation_key


class DisappearingUnsupportedError(MessengerError):
    """Raised when a messenger module or chat does not support disappearing timers."""


class StatusUnsupportedError(MessengerError):
    """Raised when a messenger module does not support status updates."""


class CallRejectUnsupportedError(MessengerError):
    """Raised when a messenger call cannot be rejected from here."""


class PollUnsupportedError(MessengerError):
    """Raised when a messenger module or chat does not support polls."""


class PollVoteNotAllowedError(MessengerError):
    """Raised when voting in a poll is not allowed (e.g., Discord bot accounts)."""


class ContactCard(TypedDict):
    """Contact fields shared across messengers and the archive."""

    name: str
    numbers: list[str]


VCARD_MIME = "text/vcard"
VCARD_MAX_BYTES = 64 * 1024
TGS_MIME = "application/x-tgsticker"
_CONTACT_NUMBER = re.compile(r"[+0-9(). /#*xX-]{1,80}")


def contact_card(name: Any, numbers: Iterable[Any]) -> ContactCard | None:
    """Normalize usable names and telephone numbers without accepting vCard fields."""
    clean_numbers = list(dict.fromkeys(
        value for number in numbers
        if isinstance(number, str)
        and _CONTACT_NUMBER.fullmatch(value := number.strip())
        and any(ch.isdigit() for ch in value)
    ))
    clean_name = " ".join(name.split())[:200] if isinstance(name, str) else ""
    if not clean_name or not clean_numbers:
        return None
    return {"name": clean_name, "numbers": clean_numbers[:20]}


def contact_from_vcards(cards: Iterable[str]) -> ContactCard | None:
    """Read the first usable contact in one or more vCards."""
    for card in cards:
        if not isinstance(card, str) or len(card) > VCARD_MAX_BYTES:
            continue
        for block in re.split(r"(?im)^END:VCARD\s*$", card):
            rows = parse_vcards(block, name_limit=200, number_limit=80)
            if rows and (contact := contact_card(
                rows[0].name, (row.number for row in rows)
            )):
                return contact
    return None


def contact_vcard(contact: ContactCard) -> str:
    """Build a vCard 3.0 with only the explicitly shared fields."""
    name = contact["name"].replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
    lines = ["BEGIN:VCARD", "VERSION:3.0", f"FN:{name}", f"N:{name};;;;"]
    lines.extend(f"TEL;TYPE=VOICE:{number}" for number in contact["numbers"])
    return "\r\n".join([*lines, "END:VCARD", ""])


def animation_kind(
    media: str | None, mime: str, *, animated: bool = False
) -> Literal["sticker", "gif"] | None:
    """Describe animation without changing the existing attachment type."""
    if media == "sticker" or mime == TGS_MIME:
        return "sticker"
    if animated or mime.split(";", 1)[0].strip().lower() == "image/gif":
        return "gif"
    return None


def messenger_action_error(key: str) -> HomeAssistantError:
    """Return a localized error for a contact or sticker command."""
    return HomeAssistantError(translation_domain=DOMAIN, translation_key=key)


class MessageEditNotAllowed(MessengerError):
    """The message cannot be edited by this account."""


class MessageDeleteNotAllowed(MessengerError):
    """The message cannot be deleted for everyone by this account."""


class MessageForwardNotAllowed(MessengerError):
    """The original message is unavailable or cannot be forwarded."""


def message_window_open(deadline: int | None) -> bool:
    """Check a messenger's action deadline, in Unix milliseconds."""
    return deadline is None or time() * 1000 < deadline


def deletion_id(module: str, message_id: int | str) -> str:
    """Normalize WAHA IDs whose optional participant suffix varies by engine."""
    mid = str(message_id)
    return "_".join(mid.split("_", 3)[:3]) if module == "whatsapp" else mid


def deletion_ids(module: str, message_id: int | str) -> tuple[str, str]:
    """Include the WAHA target without a direction when the gateway omitted it."""
    mid = deletion_id(module, message_id)
    if module == "whatsapp" and mid.startswith(("true_", "false_")):
        return mid, "_" + mid.partition("_")[2]
    return mid, mid


def telegram_channel(chat_id: str) -> bool:
    """Recognize Telethon's marked IDs for channels and supergroups."""
    return chat_id.removeprefix("-").isdigit() and int(chat_id) < -10**12


def group_event_dict(
    event_type: str,
    *,
    actor: str = "",
    target: str = "",
    value: str = "",
) -> dict[str, Any]:
    """Build a normalized group system event payload (F22)."""
    data: dict[str, Any] = {"type": str(event_type)}
    if actor:
        data["actor"] = str(actor)[:120]
    if target:
        data["target"] = str(target)[:120]
    if value:
        data["value"] = str(value)[:300]
    return data


def deleted_message(message: dict[str, Any]) -> dict[str, Any]:
    """Keep only the metadata needed to position a deleted message."""
    return {
        **{
            key: message[key]
            for key in (
                "module", "chat_id", "chat_name", "id", "ts", "out", "sender",
                "read", "sort", "cursor", "anchor", "archived",
            )
            if key in message
        },
        "deleted": True,
        "text": "",
        "media": None,
        "file": None,
        "reply": None,
    }


@dataclass(frozen=True, slots=True)
class MessengerPresence:
    """A contact's availability, with a gateway-provided last-seen timestamp."""

    online: bool
    last_seen: str | None = None
    online_until: datetime | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize the presence for the messenger card."""
        return {"online": self.online, "last_seen": self.last_seen}


@dataclass(slots=True)
class MessageMedia:
    """An attachment and the file details known to the module."""

    kind: str | None
    file: dict[str, Any] | None = None


def single_message_media(
    kind: str | None, file: dict[str, Any] | None
) -> list[MessageMedia]:
    """Convert a module's primary attachment into the message media list."""
    return [MessageMedia(kind, file)] if kind is not None or file is not None else []


@dataclass(slots=True, kw_only=True)
class MessengerMessage:
    """A message normalized by a messenger module before delivery to the card."""

    module: str
    chat_id: str
    id: int | str | None
    text: str
    out: bool
    sender: str = ""
    ts: str | None = None
    media: list[MessageMedia] = field(default_factory=list)
    reply: dict[str, Any] | None = None
    forwarded: bool | None = None
    edited_at: str | None = None
    edit_updated_at: str | None = None
    edit_allowed: bool = False
    edit_until: int | None = None
    delete_allowed: bool = False
    delete_until: int | None = None
    deleted: bool | None = None
    reactions: dict[str, list[str]] | None = None
    reaction_state: ReactionState | None = None
    reaction_allowed: bool | None = None
    location: dict[str, Any] | None = None
    read: bool = False
    sort: int = 0
    cursor: int | str | None = None
    anchor: int | str | None = None
    link: dict[str, Any] | None = None
    links: list[dict[str, Any]] | None = None
    mentions: list[dict[str, Any]] | None = None
    mentioned_me: bool | None = None
    poll: dict[str, Any] | None = None
    contact: ContactCard | None = None
    kind: Literal["sticker", "gif"] | None = None
    group_event: dict[str, Any] | None = None
    ephemeral: dict[str, int] | None = None
    view_once: bool | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize with the existing card keys and the primary attachment."""
        message: dict[str, Any] = {
            "module": self.module,
            "chat_id": self.chat_id,
            "id": self.id,
            "text": self.text,
            "out": self.out,
        }
        if self.id is None:
            # Some gateways acknowledge a send before its message is available.
            if self.contact is not None:
                message["contact"] = self.contact
            if self.kind is not None:
                message["kind"] = self.kind
            return message

        primary = self.media[0] if self.media else None
        message.update(
            {
                "ts": self.ts,
                "sender": self.sender,
                "media": primary.kind if primary else None,
                "file": primary.file if primary else None,
                "read": self.read,
                "sort": self.sort,
                "cursor": self.cursor,
                "anchor": self.anchor,
                "reply": self.reply,
            }
        )
        if self.deleted:
            return deleted_message(message)
        if self.links is not None or self.link is not None:
            # Telegram includes both keys even when there are no links.
            message.update(
                link=self.link, links=self.links if self.links is not None else []
            )
        optional = {
            "forwarded": self.forwarded,
            "edited_at": self.edited_at,
            "edit_updated_at": self.edit_updated_at,
            "edit_allowed": True if self.edit_allowed else None,
            "edit_until": self.edit_until if self.edit_allowed else None,
            "delete_allowed": True if self.delete_allowed else None,
            "delete_until": self.delete_until if self.delete_allowed else None,
            "deleted": self.deleted,
            "reactions": self.reactions,
            "reaction_allowed": self.reaction_allowed,
            "location": self.location,
            "mentions": self.mentions,
            "mentioned_me": True if self.mentioned_me else None,
            "poll": self.poll,
            "contact": self.contact,
            "kind": self.kind,
            "group_event": self.group_event,
            "ephemeral": self.ephemeral,
            "view_once": True if self.view_once else None,
        }
        message.update(
            {key: value for key, value in optional.items() if value is not None}
        )
        if self.reaction_state is not None:
            message.update(self.reaction_state.to_dict())
        return message


@dataclass(slots=True)
class OutgoingMedia:
    """A file the user sends from the card."""

    data: bytes
    filename: str
    mime: str
    kind: str  # photo, video, voice, audio, document or sticker
    duration: int = 0  # seconds, known for converted voice messages
    view_once: bool = False


def ephemeral_dict(
    seconds: Any,
    *,
    ts: float | None = None,
    expires_at: float | None = None,
) -> dict[str, int] | None:
    """Normalize ephemeral message timer metadata for cards and archive."""
    try:
        sec = int(seconds)
    except (TypeError, ValueError):
        return None
    if sec <= 0:
        return None
    result: dict[str, int] = {"seconds": sec}
    if expires_at is not None:
        try:
            exp = int(expires_at)
        except (TypeError, ValueError):
            exp = 0
        if exp > 0:
            result["expires_at"] = exp
    elif ts is not None:
        try:
            stamp = int(ts)
        except (TypeError, ValueError):
            stamp = 0
        if stamp > 0:
            result["expires_at"] = stamp + sec
    return result


def media_kind_for_mime(mime: str) -> str:
    """Pick how an outgoing file is sent from its content type."""
    if mime in ("image/jpeg", "image/png", "image/webp", "image/gif"):
        return "photo"
    if mime.startswith("video/"):
        return "video"
    if mime.startswith("audio/"):
        return "audio"
    return "document"


def text_matches(text: str | None, query: str) -> bool:
    """Case-insensitive search used by modules without server-side search."""
    return bool(text) and query.casefold() in str(text).casefold()


def poll_dict(
    *,
    poll_id: Any,
    question: Any,
    options: Iterable[dict[str, Any]],
    multiple_answers: bool = False,
    closed: bool = False,
    total_votes: int | None = None,
) -> dict[str, Any]:
    """Normalize a messenger poll payload across modules and archive."""
    norm_options: list[dict[str, Any]] = []
    computed_total = 0
    for idx, opt in enumerate(options):
        votes = max(0, int(opt.get("votes") or 0))
        computed_total += votes
        norm_options.append(
            {
                "id": str(opt.get("id") if opt.get("id") is not None else idx),
                "text": str(opt.get("text") or ""),
                "votes": votes,
                "voted": bool(opt.get("voted", False)),
            }
        )
    return {
        "id": str(poll_id or ""),
        "question": str(question or ""),
        "multiple_answers": bool(multiple_answers),
        "closed": bool(closed),
        "total_votes": int(total_votes) if total_votes is not None else computed_total,
        "options": norm_options,
    }


SEARCH_ALL_KINDS = ("text", "media", "link", "document")
SEARCH_ALL_CHAT_SCAN = 25


def classify_message_kind(message: dict[str, Any]) -> str:
    """Classify a message centrally into text, media, link or document."""
    media = message.get("media")
    if media in ("photo", "video", "sticker"):
        return "media"
    if media in ("document", "audio", "voice", "other") or message.get("file"):
        return "document"
    if (
        message.get("link")
        or message.get("links")
        or _URL_RE.search(str(message.get("text") or ""))
    ):
        return "link"
    return "text"


def build_search_snippet(
    message: dict[str, Any], query: str, max_len: int = 160
) -> dict[str, Any]:
    """Return plain-text snippet and character match offsets (never HTML)."""
    source = str(message.get("text") or "").strip()
    if not source:
        file_info = message.get("file") or {}
        link_info = message.get("link") or {}
        source = str(
            file_info.get("name")
            or link_info.get("title")
            or link_info.get("url")
            or message.get("sender")
            or ""
        ).strip()
    if not source:
        return {"text": "", "matches": []}

    clean_q = query.strip()
    if not clean_q:
        truncated = source[:max_len] + ("…" if len(source) > max_len else "")
        return {"text": truncated, "matches": []}

    folded_src = source.casefold()
    folded_q = clean_q.casefold()
    idx = folded_src.find(folded_q)
    if idx < 0:
        truncated = source[:max_len] + ("…" if len(source) > max_len else "")
        return {"text": truncated, "matches": []}

    half = max(20, (max_len - len(clean_q)) // 2)
    start = max(0, idx - half)
    end = min(len(source), start + max_len)
    if end - start < max_len and start > 0:
        start = max(0, end - max_len)

    prefix = "…" if start > 0 else ""
    suffix = "…" if end < len(source) else ""
    window = source[start:end]
    snippet_text = f"{prefix}{window}{suffix}"

    matches: list[dict[str, int]] = []
    search_pos = 0
    folded_win = window.casefold()
    offset = len(prefix)
    while True:
        pos = folded_win.find(folded_q, search_pos)
        if pos < 0:
            break
        matches.append({"start": offset + pos, "end": offset + pos + len(clean_q)})
        search_pos = pos + max(1, len(folded_q))

    return {"text": snippet_text, "matches": matches}


class MessengerModule(ABC):
    """A messenger account that ChatAssistant shows as a normal chat app.

    Modules return plain dicts to existing callers. Message dicts come from
    MessengerMessage.to_dict() so callers do not depend on a messenger library:

    chat:    {"module", "id", "name", "unread", "last_text", "last_ts",
              "kind" (user/group/channel/bot), "pinned", "muted"}
    message: {"module", "chat_id", "id" (int or str), "text", "ts", "out",
              "sender", "media" (photo/video/voice/audio/document/sticker/
              other/None), "read", "sort" (number for ordering),
              "cursor" (value to pass as ``before`` for older messages),
              "anchor" (value to pass as ``before`` to get this message and
              older ones, used to jump to a search hit),
              "reply" ({"id", "text", "sender"} of the quoted message or None),
              "file" ({"name", "size", "mime"} of the attachment or None)}
    """

    key: str
    name: str
    capabilities: frozenset[MessengerCapability] = frozenset()

    def __init__(self) -> None:
        """Initialize the module state."""
        self.status = STATUS_STOPPED
        self.error: str | None = None
        # IDs of the linked account. Each position holds one kind of ID, the most
        # reliable first and "" for an unknown one: the card compares by position.
        # Only the hub's marks of them leave the server. If they change without a
        # new status, the module has to emit its status.
        self.account_ids: tuple[str, ...] = ()
        self._availability = AvailabilityLogger(
            _LOGGER, f"Messenger {getattr(self, 'key', type(self).__name__)}"
        )

    @property
    def reply_account(self) -> str | None:
        """Local account identity for automatic reply permissions."""
        return None

    @property
    def _unavailable_logged(self) -> bool:
        return self._availability._unavailable_logged

    def log_unavailable(self, reason: str = "") -> None:
        """Log unavailability once per outage."""
        self._availability.set_unavailable(reason)

    def log_available(self) -> None:
        """Log recovery once after an outage."""
        self._availability.set_available()

    def as_dict(self) -> dict[str, Any]:
        """Describe the module for the card."""
        return {
            "key": self.key,
            "name": self.name,
            "status": self.status,
            "error": self.error,
            "new_chat": self.can_new_chat and self.status == STATUS_CONNECTED,
            "capabilities": sorted(self.capabilities),
        }

    async def async_unread_count(self, chat_id: str) -> int | None:
        """Current unread count from the server, None if unknown (v2.56.1)."""
        return None

    @property
    def can_new_chat(self) -> bool:
        """Whether a chat can be started by phone number."""
        return False

    @abstractmethod
    async def async_start(self) -> None:
        """Connect the account and start receiving messages."""

    @abstractmethod
    async def async_stop(self) -> None:
        """Disconnect the account."""

    @abstractmethod
    async def async_list_chats(self, limit: int) -> list[dict[str, Any]]:
        """Return the most recent chats."""

    @abstractmethod
    async def async_get_messages(
        self, chat_id: str, limit: int, before: int | str | None
    ) -> list[dict[str, Any]]:
        """Return messages of a chat, oldest first."""

    @abstractmethod
    async def async_send_text(
        self,
        chat_id: str,
        text: str,
        reply_to: str | None = None,
        mentions: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Send a text message (optionally as answer) and return it."""

    async def async_send_media(
        self,
        chat_id: str,
        media: OutgoingMedia,
        caption: str,
        reply_to: str | None = None,
    ) -> dict[str, Any]:
        """Send a photo, video, voice message or file and return it."""
        raise MessengerError(f"{self.name} cannot send files")

    async def async_send_contact(
        self, chat_id: str, contact: ContactCard, reply_to: str | None = None
    ) -> dict[str, Any]:
        """Send a contact as a native message or a vCard attachment."""
        raise messenger_action_error("messenger_contact_unsupported")

    async def _async_send_contact_file(
        self, chat_id: str, contact: ContactCard, reply_to: str | None
    ) -> dict[str, Any]:
        media = OutgoingMedia(
            contact_vcard(contact).encode(), "contact.vcf", VCARD_MIME, "document"
        )
        sent = await self.async_send_media(chat_id, media, "", reply_to)
        return sent if sent.get("deleted") else {**sent, "contact": contact}

    async def async_send_sticker(
        self, chat_id: str, media: OutgoingMedia, reply_to: str | None = None
    ) -> dict[str, Any]:
        """Upload a sticker in a format supported by the module."""
        raise messenger_action_error("messenger_sticker_unsupported")

    async def async_react(
        self, chat_id: str, message_id: str, emoji: str, *, remove: bool
    ) -> None:
        """Set or remove the account's reaction to a message."""
        raise MessengerError

    async def async_edit_message(
        self, chat_id: str, message_id: str, text: str
    ) -> None:
        """Validate ownership and editability, then replace the account's text."""
        raise MessageEditNotAllowed

    async def async_delete_message(self, chat_id: str, message_id: str) -> None:
        """Validate ownership and delete the message for everyone."""
        raise MessageDeleteNotAllowed

    async def async_forward_message(
        self, chat_id: str, message_id: str, target_chat_id: str
    ) -> dict[str, Any] | None:
        """Forward natively and return the sent message if the network provides it."""
        raise MessageForwardNotAllowed

    async def async_get_forward_source(
        self, chat_id: str, message_id: str
    ) -> MessengerMessage:
        """Read a copyable original from the given chat."""
        raise MessageForwardNotAllowed

    async def async_missing_messages(self, chat_id: str, ids: list[str]) -> set[str]:
        """Return archived IDs whose removal the gateway confirms."""
        return set()

    async def async_reaction_details(
        self, chat_id: str, message_id: str, emoji: str | None
    ) -> ReactionState:
        """Fetch current totals or the reactors for a particular emoji."""
        raise MessengerError

    async def async_poll_reactions(
        self, chat_id: str, message_ids: list[int]
    ) -> dict[int, ReactionState]:
        """Fetch current reactions on a batch of visible messages."""
        raise MessengerError

    async def async_send_typing(self, chat_id: str) -> None:
        """Renew the account's typing indicator in this chat."""
        raise MessengerError

    async def async_send_location(
        self,
        chat_id: str,
        lat: float,
        lon: float,
        name: str | None = None,
        address: str | None = None,
        reply_to: str | None = None,
    ) -> dict[str, Any]:
        """Send a structured location message (optional)."""
        raise MessengerError(f"{self.name} cannot send locations")

    async def async_list_participants(self, chat_id: str) -> list[dict[str, Any]]:
        """Return known participants of a chat/group for @mention selection."""
        return []

    async def async_list_contacts(self) -> list[dict[str, Any]]:
        """Return contacts a new chat can be started with (id, name, detail)."""
        return []

    async def async_chat_info(self, chat_id: str) -> dict[str, Any]:
        """Return chat metadata and optional members (default: unsupported)."""
        raise ChatInfoUnsupportedError(f"{self.name} does not support chat_info")

    def chat_timer_options(self, chat_id: str) -> tuple[int, ...]:
        """Return the timers the gateway can really set for this chat."""
        return DISAPPEARING_TIMER_SECONDS if "disappearing" in self.capabilities else ()

    async def async_reject_call(self, call_id: str) -> None:
        """Reject a ringing call of this messenger."""
        raise CallRejectUnsupportedError(f"{self.name} cannot reject calls")

    async def async_list_status(self) -> list[dict[str, Any]]:
        """Return the status updates of the last 24 hours, newest first.

        Each item has "id", "chat_id" (for the media URL), "author_id", "author",
        "out", "ts", "text" and "media" (photo, video, voice or None).
        """
        raise StatusUnsupportedError(f"{self.name} does not support status updates")

    async def async_send_status(self, text: str, photo: OutgoingMedia | None) -> None:
        """Publish a status update to the contacts."""
        raise StatusUnsupportedError(f"{self.name} does not support status updates")

    async def async_delete_status(self, status_id: str) -> None:
        """Take back an own status update."""
        raise StatusUnsupportedError(f"{self.name} does not support status updates")

    async def async_set_chat_timer(
        self, chat_id: str, seconds: int
    ) -> dict[str, Any]:
        """Set or disable disappearing messages timer for a chat."""
        raise DisappearingUnsupportedError(
            f"{self.name} does not support disappearing messages"
        )

    async def async_group_update(
        self,
        chat_id: str,
        *,
        name: str | None = None,
        description: str | None = None,
        avatar: bytes | None = None,
    ) -> dict[str, Any]:
        """Update group name, description, or avatar (default: unsupported)."""
        raise GroupManagementUnsupportedError(
            f"{self.name} does not support group management"
        )

    async def async_group_members(
        self, chat_id: str, action: str, member_ids: list[str]
    ) -> dict[str, Any]:
        """Add or remove group members (default: unsupported)."""
        raise GroupManagementUnsupportedError(
            f"{self.name} does not support group management"
        )

    async def async_group_admin(
        self, chat_id: str, member_id: str, admin: bool
    ) -> dict[str, Any]:
        """Promote or demote a group admin (default: unsupported)."""
        raise GroupManagementUnsupportedError(
            f"{self.name} does not support group management"
        )

    async def async_group_leave(self, chat_id: str) -> None:
        """Leave a group chat (default: unsupported)."""
        raise GroupManagementUnsupportedError(
            f"{self.name} does not support group management"
        )

    async def async_group_create(
        self,
        name: str,
        member_ids: list[str],
        *,
        description: str | None = None,
    ) -> dict[str, Any]:
        """Create a new group chat (default: unsupported)."""
        raise GroupCreateUnsupportedError(
            f"{self.name} does not support group creation"
        )

    async def async_set_member_tag(
        self, chat_id: str, member_id: str, tag: str
    ) -> dict[str, Any]:
        """Set or clear a member tag/title in a group (default: unsupported)."""
        raise MemberTagUnsupportedError(
            f"{self.name} does not support member tags"
        )

    async def async_create_poll(
        self,
        chat_id: str,
        question: str,
        options: list[str],
        *,
        multiple_answers: bool = False,
    ) -> dict[str, Any]:
        """Create a poll message in a chat (default: unsupported)."""
        raise PollUnsupportedError(f"{self.name} does not support polls")

    async def async_vote_poll(
        self, chat_id: str, message_id: str, option_ids: list[str]
    ) -> dict[str, Any]:
        """Vote on an existing poll message (default: unsupported)."""
        raise PollUnsupportedError(f"{self.name} does not support voting in polls")

    async def async_search(
        self, chat_id: str, query: str, limit: int
    ) -> list[dict[str, Any]]:
        """Return messages of a chat containing the text, newest first."""
        raise MessengerError(f"{self.name} cannot search")

    async def async_search_all(
        self, query: str, limit: int, before: float | None = None
    ) -> list[dict[str, Any]]:
        """Search across recent chats of this module, newest first."""
        from ..archive import message_timestamp

        chats = await self.async_list_chats(SEARCH_ALL_CHAT_SCAN)
        sem = asyncio.Semaphore(4)

        async def _search_one(chat: dict[str, Any]) -> list[dict[str, Any]]:
            cid = str(chat.get("id") or "")
            if not cid or cid.startswith("import_"):
                return []
            cname = str(chat.get("name") or cid)
            owner = chat.get("owner")
            async with sem:
                try:
                    hits = await self.async_search(cid, query, limit)
                except MessengerError:
                    return []
            enriched: list[dict[str, Any]] = []
            for msg in hits:
                if before is not None and message_timestamp(msg.get("ts")) > before:
                    continue
                item = dict(msg)
                item.setdefault("chat_name", cname)
                if owner is not None:
                    item.setdefault("owner", owner)
                enriched.append(item)
            return enriched

        batches = await asyncio.gather(*(_search_one(c) for c in chats))
        merged: list[dict[str, Any]] = []
        for batch in batches:
            merged.extend(batch)
        return merged

    async def async_list_media(
        self, chat_id: str, kind: str, limit: int, before: int | str | None
    ) -> dict[str, Any]:
        """Return photos/videos, files or links of a chat, newest first.

        Generic version: pages through the history with async_get_messages and
        keeps the matching messages. Modules with a server-side filter override
        it. Result: {"items", "next" (pass as ``before`` for more, None when
        the chat start is reached), "scanned"}. Whole pages are kept, so a
        result may hold a few more items than ``limit``; a chat that ends
        with a short page costs one extra empty request.
        """
        items: list[dict[str, Any]] = []
        seen: set[str] = set()
        scanned = 0
        cursor = before
        while scanned < MEDIA_SCAN_MAX:
            page = await self.async_get_messages(chat_id, MEDIA_PAGE, cursor)
            # Some gateways repeat the oldest message of the previous page
            # (WhatsApp filters by timestamp, inclusive)
            fresh = [m for m in page if str(m.get("id")) not in seen]
            if not fresh:
                return {"items": items, "next": None, "scanned": scanned}
            seen.update(str(m.get("id")) for m in fresh)
            scanned += len(fresh)
            items.extend(
                m for m in reversed(fresh) if message_in_media_kind(m, kind)
            )
            oldest = page[0]
            older = oldest.get("cursor", oldest.get("id"))
            if older is None or older == cursor:
                return {"items": items, "next": None, "scanned": scanned}
            cursor = older
            if len(items) >= limit:
                break
        return {"items": items, "next": cursor, "scanned": scanned}

    @abstractmethod
    async def async_mark_read(self, chat_id: str) -> None:
        """Mark all messages of a chat as read."""

    @abstractmethod
    async def async_get_media(self, chat_id: str, message_id: str) -> tuple[bytes, str]:
        """Return the attachment of a message as (bytes, content type)."""

    async def async_get_qr(self) -> str | None:
        """Return a pairing QR code as data URL while pairing (else None)."""
        return None

    async def async_restart_pairing(self) -> None:
        """Show a new pairing QR code after the last one ran out (optional)."""
        raise MessengerError(f"{self.name} cannot restart pairing")

    async def async_open_chat(self, address: str) -> dict[str, Any]:
        """Start a chat with a phone number and return it (optional)."""
        raise MessengerError(f"{self.name} cannot start new chats here")

    async def async_logout(self) -> None:
        """Unlink the account (optional)."""
