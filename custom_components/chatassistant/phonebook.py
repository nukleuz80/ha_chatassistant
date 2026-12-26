"""Names from the FRITZ!Box phone book for landline calls (v2.33.0).

The phone book is read over TR-064 (fritzconnection, which Home Assistant's
FRITZ!Box Tools integration uses too). Credentials either come from a chosen
FRITZ!Box Tools entry or are entered in the landline options. The contacts
are kept in a Store, so names work right after a restart and while the
FRITZ!Box does not answer. Smartphone contacts reach it through the FRITZ!Box's
own Google/iCloud sync.
"""
from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import timedelta
import hashlib
import json
import logging
import quopri
import re
import time
from typing import Any, Protocol
import xml.etree.ElementTree as ET

import aiohttp
from yarl import URL

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store

from .const import (
    CONF_CARDDAV_PASSWORD,
    CONF_CARDDAV_URL,
    CONF_CARDDAV_USER,
    CONF_PHONEBOOK_ENTRY,
    CONF_PHONEBOOK_HOST,
    CONF_PHONEBOOK_PASSWORD,
    CONF_PHONEBOOK_USER,
    DEFAULT_TR064_PORT,
)

_LOGGER = logging.getLogger(__name__)

STORE_KEY = "chatassistant.phonebook"
STORE_VERSION = 1
REFRESH_EVERY = timedelta(hours=6)
MAX_CONTACTS = 5000
# A stored short number (no area code) still matches a full caller number
MIN_SUFFIX = 6
DEFAULT_COUNTRY = "49"


def compact(number: str) -> str:
    """The number without separators and without the trunk zero in brackets.

    "+49 (0)30 123" is dialled as +4930123: after a country code the "(0)" is
    only a hint for callers from inside the country.
    """
    text = re.sub(r"[\s\-/.]", "", str(number or ""))
    return re.sub(r"^(\+|00)([1-9][0-9]{0,2})\(0\)", r"\1\2", text)


def normalize(number: str, country: str = DEFAULT_COUNTRY) -> str:
    """Digits in national format: +49 30 123 / 0049-30-123 / 030 123 -> 030123."""
    text = compact(number)
    plus = text.startswith("+")
    digits = re.sub(r"\D", "", text)
    if plus:
        digits = "00" + digits
    if digits.startswith("00" + country):
        digits = "0" + digits[2 + len(country):]
    return digits


@dataclass(frozen=True)
class Contact:
    """One number of one phone book entry."""

    name: str
    number: str
    book: str

    @property
    def id(self) -> str:
        """Stable identifier for this individual phone book number."""
        data = json.dumps((self.book, self.name, self.number)).encode()
        return hashlib.sha256(data).hexdigest()

    def as_dict(self) -> dict[str, str]:
        """For the card, including the ID used to share this number."""
        return {**asdict(self), "id": self.id}


@dataclass(frozen=True)
class FritzLogin:
    """Where and how to read the phone book."""

    host: str
    port: int
    user: str
    password: str
    ssl: bool = False


def login_from_options(hass: HomeAssistant, options: dict[str, Any]) -> FritzLogin | None:
    """FRITZ!Box login from the landline options: a Tools entry or an own one."""
    entry_id = str(options.get(CONF_PHONEBOOK_ENTRY) or "")
    if entry_id:
        entry = hass.config_entries.async_get_entry(entry_id)
        if entry is None or entry.domain != "fritz":
            return None
        data = entry.data
        return FritzLogin(
            str(data.get("host") or ""),
            int(data.get("port") or DEFAULT_TR064_PORT),
            str(data.get("username") or ""),
            str(data.get("password") or ""),
            bool(data.get("ssl", False)),
        )
    host = str(options.get(CONF_PHONEBOOK_HOST) or "").strip()
    if not host:
        return None
    return FritzLogin(
        host,
        DEFAULT_TR064_PORT,
        str(options.get(CONF_PHONEBOOK_USER) or "").strip(),
        str(options.get(CONF_PHONEBOOK_PASSWORD) or ""),
    )


class _PhonebookFactory(Protocol):
    """The fritzconnection constructor accepts untyped keyword arguments."""

    def __call__(
        self,
        *,
        address: str,
        port: int,
        user: str | None,
        password: str,
        use_tls: bool,
        timeout: int,
    ) -> _Phonebook: ...


class _Phonebook(Protocol):
    @property
    def phonebook_ids(self) -> list[int]: ...
    def phonebook_info(self, book_id: int, /) -> dict[str, Any]: ...
    def get_all_name_numbers(self, book_id: int, /) -> list[tuple[str, list[str]]]: ...


def read_phonebooks(login: FritzLogin) -> list[Contact]:
    """Blocking: every number of every phone book on the FRITZ!Box."""
    from fritzconnection.lib.fritzphonebook import FritzPhonebook

    factory: _PhonebookFactory = FritzPhonebook
    book = factory(
        address=login.host,
        port=login.port,
        user=login.user or None,
        password=login.password,
        use_tls=login.ssl,
        timeout=15,
    )
    contacts: list[Contact] = []
    for book_id in book.phonebook_ids:
        try:
            title = str(book.phonebook_info(book_id).get("name") or "")
        except Exception:  # noqa: BLE001 - the name is only decoration
            title = ""
        for name, numbers in book.get_all_name_numbers(book_id):
            for number in numbers or []:
                text = str(number or "").strip()
                if text and name:
                    contacts.append(Contact(str(name).strip()[:80], text[:40], title[:40]))
                if len(contacts) >= MAX_CONTACTS:
                    return contacts
    return contacts


@dataclass(frozen=True)
class CardDavLogin:
    """CardDAV address book settings for contacts without a FRITZ!Box (v2.39.0)."""

    url: str
    user: str
    password: str


def carddav_from_options(options: dict[str, Any]) -> CardDavLogin | None:
    """Extract CardDAV login from options when configured."""
    url = str(options.get(CONF_CARDDAV_URL) or "").strip()
    if not url:
        return None
    return CardDavLogin(
        url,
        str(options.get(CONF_CARDDAV_USER) or "").strip(),
        str(options.get(CONF_CARDDAV_PASSWORD) or ""),
    )


def _decode_vcard_value(raw: str, params: str) -> str:
    """Decode QUOTED-PRINTABLE and standard vCard backslash escapes."""
    text = raw
    if "QUOTED-PRINTABLE" in params.upper():
        try:
            text = quopri.decodestring(text.encode("utf-8", "replace")).decode("utf-8", "replace")
        except (ValueError, UnicodeDecodeError) as err:
            _LOGGER.debug("vCard quoted-printable decode fallback: %s", err)
    return re.sub(
        r"\\([,;nN\\])", lambda match: " " if match[1] in ("n", "N") else match[1], text
    ).strip()


def parse_vcards(
    vcf_text: str,
    book_name: str = "CardDAV",
    *,
    name_limit: int = 80,
    number_limit: int = 40,
) -> list[Contact]:
    """Parse one or more vCards (3.0/4.0) into phone book Contact records."""
    if not vcf_text:
        return []
    # RFC 6350 line unfolding (also merge soft-wrapped quoted-printable lines)
    unfolded = re.sub(r"=\r?\n(?![A-Z0-9-]+[:;])", "", vcf_text)
    unfolded = re.sub(r"\r?\n[ \t]", "", unfolded)

    contacts: list[Contact] = []
    for block in re.split(r"(?i)BEGIN:VCARD", unfolded)[1:]:
        body = re.split(r"(?i)END:VCARD", block, maxsplit=1)[0]
        fn = ""
        n_fallback = ""
        numbers: list[str] = []
        for line in body.splitlines():
            line = line.strip()
            if not line or ":" not in line:
                continue
            prop_part, value = line.split(":", 1)
            prop_name = prop_part.split(";", 1)[0].split(".", 1)[-1].upper()
            if prop_name == "FN":
                fn = _decode_vcard_value(value, prop_part)
            elif prop_name == "N" and not n_fallback:
                parts = [_decode_vcard_value(p, prop_part) for p in value.split(";")]
                # N:Family;Given;Additional;Prefix;Suffix
                first = parts[1] if len(parts) > 1 else ""
                last = parts[0] if parts else ""
                n_fallback = f"{first} {last}".strip()
            elif prop_name == "TEL":
                num = value.strip()
                if num.lower().startswith("tel:"):
                    num = num[4:].strip()
                if num:
                    numbers.append(num[:number_limit])
        name = (fn or n_fallback)[:name_limit]
        if not name or not numbers:
            continue
        for num in numbers:
            contacts.append(Contact(name, num, book_name[:40]))
            if len(contacts) >= MAX_CONTACTS:
                return contacts
    return contacts


_PROPFIND_PRINCIPAL = (
    '<?xml version="1.0" encoding="utf-8"?>'
    '<d:propfind xmlns:d="DAV:">'
    "<d:prop><d:current-user-principal/></d:prop>"
    "</d:propfind>"
)
_PROPFIND_HOME = (
    '<?xml version="1.0" encoding="utf-8"?>'
    '<d:propfind xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:carddav">'
    "<d:prop><c:addressbook-home-set/></d:prop>"
    "</d:propfind>"
)
_PROPFIND_BOOKS = (
    '<?xml version="1.0" encoding="utf-8"?>'
    '<d:propfind xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:carddav">'
    "<d:prop><d:resourcetype/><d:displayname/></d:prop>"
    "</d:propfind>"
)
_REPORT_ADDRESSBOOK = (
    '<?xml version="1.0" encoding="utf-8"?>'
    '<c:addressbook-query xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:carddav">'
    "<d:prop><d:getetag/><c:address-data/></d:prop>"
    "</c:addressbook-query>"
)


def _xml_find_hrefs(xml_text: str, local_name: str) -> list[str]:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []
    out: list[str] = []
    for elem in root.iter():
        if elem.tag.split("}")[-1] == local_name:
            for child in elem:
                if child.tag.split("}")[-1] == "href" and child.text and child.text.strip():
                    out.append(child.text.strip())
    return out


def _xml_find_addressbooks(xml_text: str, base_url: URL) -> list[tuple[URL, str]]:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []
    found: list[tuple[URL, str]] = []
    for resp in root.iter():
        if resp.tag.split("}")[-1] != "response":
            continue
        href = ""
        display = "CardDAV"
        is_ab = False
        for el in resp.iter():
            tag = el.tag.split("}")[-1]
            if tag == "href" and not href and el.text:
                href = el.text.strip()
            elif tag == "displayname" and el.text and el.text.strip():
                display = el.text.strip()
            elif tag == "addressbook":
                is_ab = True
        if is_ab and href:
            found.append((base_url.join(URL(href)), display[:40]))
    return found


def _xml_extract_card_data(xml_text: str) -> list[str]:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []
    return [
        el.text
        for el in root.iter()
        if el.tag.split("}")[-1] == "address-data" and el.text and "BEGIN:VCARD" in el.text.upper()
    ]


_CARDDAV_REDIRECT_LIMIT = 5
_CARDDAV_PROVIDERS = ("icloud.com",)


def _check_carddav_target(origin: URL, target: URL) -> None:
    """Check the exact URL aiohttp will receive, always against the initial login."""
    host = target.raw_host
    if (
        not host
        or target.scheme not in ("http", "https")
        or target.raw_user is not None
        or target.raw_password is not None
        or not target.port
    ):
        raise ValueError("invalid_carddav_url")
    if (
        target.scheme == origin.scheme
        and host == origin.raw_host
        and target.port == origin.port
    ):
        return
    # iCloud assigns the account to a different HTTPS host during discovery.
    if target.scheme == origin.scheme == "https" and target.port == origin.port == 443:
        for domain in _CARDDAV_PROVIDERS:
            if all(
                name == domain or name.endswith("." + domain)
                for name in (origin.raw_host or "", host)
            ):
                return
    raise ValueError("invalid_carddav_url")


async def async_read_carddav(hass: HomeAssistant, login: CardDavLogin) -> list[Contact]:
    """Read vCard contacts from a CardDAV endpoint (iCloud, Nextcloud, Google, etc.)."""
    origin = URL(login.url)
    session = async_get_clientsession(hass)
    auth = aiohttp.BasicAuth(login.user, login.password) if login.user else None
    timeout = aiohttp.ClientTimeout(total=20)
    xml_headers = {"Content-Type": "application/xml; charset=utf-8"}

    async def req(
        method: str, url: URL, body: str | None = None, depth: str = "0"
    ) -> tuple[int, str, URL]:
        headers = {**xml_headers, "Depth": depth} if body is not None else {}
        for _ in range(_CARDDAV_REDIRECT_LIMIT + 1):
            _check_carddav_target(origin, url)
            async with session.request(
                method,
                url,
                data=body,
                headers=headers,
                auth=auth,
                timeout=timeout,
                allow_redirects=False,
            ) as resp:
                if resp.status in (401, 403):
                    raise PermissionError(f"HTTP {resp.status}")
                if resp.status in (301, 302, 303, 307, 308):
                    if location := resp.headers.get("Location"):
                        url = url.join(URL(location))
                        continue
                    raise ConnectionError("Missing CardDAV redirect location")
                return resp.status, await resp.text(errors="replace"), url
        raise ConnectionError("Too many CardDAV redirects")

    async def fetch_collection(col_url: URL, name: str) -> list[Contact]:
        status, text, col_url = await req(
            "REPORT", col_url, _REPORT_ADDRESSBOOK, depth="1"
        )
        if 200 <= status < 300:
            cards = _xml_extract_card_data(text)
            if cards:
                out: list[Contact] = []
                for card in cards:
                    out.extend(parse_vcards(card, name))
                    if len(out) >= MAX_CONTACTS:
                        return out[:MAX_CONTACTS]
                return out
        # Direct .vcf or PROPFIND listing fallback
        if 200 <= status < 300 and "BEGIN:VCARD" in text.upper():
            return parse_vcards(text, name)
        st2, pf_text, col_url = await req(
            "PROPFIND", col_url, _PROPFIND_BOOKS, depth="1"
        )
        if st2 >= 400:
            return []
        try:
            root = ET.fromstring(pf_text)
        except ET.ParseError:
            return []
        vcf_urls = [
            col_url.join(URL(el.text.strip()))
            for el in root.iter()
            if el.tag.split("}")[-1] == "href" and el.text and el.text.strip().lower().endswith(".vcf")
        ]
        out = []
        for vcf_url in vcf_urls[:500]:
            vst, vtext, _ = await req("GET", vcf_url)
            if 200 <= vst < 300:
                out.extend(parse_vcards(vtext, name))
                if len(out) >= MAX_CONTACTS:
                    return out[:MAX_CONTACTS]
        return out

    # Try direct collection REPORT first (Nextcloud / direct addressbook URL)
    direct = await fetch_collection(origin, "CardDAV")
    if direct:
        return direct

    # Standard CardDAV discovery: principal -> addressbook-home-set -> addressbooks
    st_p, txt_p, target = await req("PROPFIND", origin, _PROPFIND_PRINCIPAL)
    if 200 <= st_p < 300:
        principals = _xml_find_hrefs(txt_p, "current-user-principal")
        if principals:
            target = target.join(URL(principals[0]))

    st_h, txt_h, home_url = await req("PROPFIND", target, _PROPFIND_HOME)
    if 200 <= st_h < 300:
        homes = _xml_find_hrefs(txt_h, "addressbook-home-set")
        if homes:
            home_url = home_url.join(URL(homes[0]))

    st_b, txt_b, home_url = await req(
        "PROPFIND", home_url, _PROPFIND_BOOKS, depth="1"
    )
    if st_b >= 400:
        raise ConnectionError(f"HTTP {st_b}")

    books = _xml_find_addressbooks(txt_b, home_url) or [(home_url, "CardDAV")]
    merged: list[Contact] = []
    for book_url, book_name in books:
        merged.extend(await fetch_collection(book_url, book_name))
        if len(merged) >= MAX_CONTACTS:
            return merged[:MAX_CONTACTS]
    return merged


class Phonebook:
    """Cached contacts from FRITZ!Box TR-064 and/or CardDAV (v2.39.0)."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Empty until async_load()."""
        # messenger.base imports the vCard parser from this module.
        from .messenger.base import AvailabilityLogger

        self._hass = hass
        self._fritz_status = AvailabilityLogger(_LOGGER, "Phone book FRITZ!Box")
        self._dav_status = AvailabilityLogger(_LOGGER, "Phone book CardDAV")
        self._store_lock = asyncio.Lock()
        self._store: Store[dict[str, Any]] = Store(hass, STORE_VERSION, STORE_KEY)
        self.contacts: list[Contact] = []
        self.updated: float | None = None
        self.error: str | None = None
        self._login: FritzLogin | None = None
        self._carddav: CardDavLogin | None = None
        self._by_number: dict[str, str] = {}
        self._unsub: CALLBACK_TYPE | None = None
        self.on_change: Callable[[], None] | None = None
        self.loaded = False

    async def async_load(self) -> None:
        """Read the cached contacts."""
        data = await self._store.async_load() or {}
        contacts = []
        for row in data.get("contacts") or []:
            if isinstance(row, dict) and row.get("name") and row.get("number"):
                contacts.append(
                    Contact(str(row["name"])[:80], str(row["number"])[:40], str(row.get("book") or "")[:40])
                )
        if not self.loaded and self.updated is None:
            self._set(contacts)
            self.updated = data.get("updated")
        self.loaded = True

    @property
    def enabled(self) -> bool:
        """True when a FRITZ!Box or CardDAV login is configured."""
        return self._login is not None or self._carddav is not None

    def configure(
        self,
        login: FritzLogin | None,
        carddav: CardDavLogin | None = None,
    ) -> None:
        """New logins (or none): refresh now and every few hours."""
        if (login, carddav) == (self._login, self._carddav) and self._unsub:
            return
        if login != self._login:
            self._fritz_status.reset()
        if carddav != self._carddav:
            self._dav_status.reset()
        self._login = login
        self._carddav = carddav
        if self._unsub is not None:
            self._unsub()
            self._unsub = None
        if not self.enabled:
            # This also handles a cache loaded before the first configure().
            if self.contacts or self.updated is not None or self.error:
                self._set([])
                self.updated = None
                self.error = None
                self._hass.async_create_task(self._async_clear_store())
                self._notify()
            return
        self._unsub = async_track_time_interval(
            self._hass, self._scheduled_refresh, REFRESH_EVERY, name="chatassistant phonebook"
        )
        self._hass.async_create_background_task(
            self.async_refresh(), name="chatassistant_phonebook_refresh"
        )

    async def _async_clear_store(self) -> None:
        """Remove cached numbers after any outstanding save has finished."""
        async with self._store_lock:
            await self._store.async_remove()

    def async_stop(self) -> None:
        """Entry unload."""
        if self._unsub is not None:
            self._unsub()
            self._unsub = None
        self._login = None
        self._carddav = None

    @callback
    def _scheduled_refresh(self, _now: Any) -> None:
        self._hass.async_create_background_task(
            self.async_refresh(), name="chatassistant_phonebook_refresh"
        )

    async def async_refresh(self) -> bool:
        """Read the FRITZ!Box and/or CardDAV contacts; keeps old contacts on failure."""
        login = self._login
        carddav = self._carddav
        if login is None and carddav is None:
            return False
        combined: list[Contact] = []
        seen: set[tuple[str, str]] = set()
        fritz_error: str | None = None
        dav_error: str | None = None

        def _add_many(items: list[Contact]) -> None:
            for item in items:
                # Check before adding: the limit applies across all sources
                # (v2.76.0-beta.7)
                if len(combined) >= MAX_CONTACTS:
                    break
                key = (normalize(item.number) or item.number, item.name)
                if key not in seen:
                    seen.add(key)
                    combined.append(item)

        if login is not None:
            try:
                _add_many(await self._hass.async_add_executor_job(read_phonebooks, login))
            except Exception as err:  # noqa: BLE001 - fritzconnection raises many kinds
                fritz_error = type(err).__name__
            if (login, carddav) != (self._login, self._carddav):
                return False

        if carddav is not None:
            try:
                _add_many(await async_read_carddav(self._hass, carddav))
            except Exception as err:  # noqa: BLE001 - network/XML/HTTP errors
                dav_error = type(err).__name__
            if (login, carddav) != (self._login, self._carddav):
                return False

        self.error = fritz_error or dav_error
        any_ok = False
        for source, status, error in (
            (login, self._fritz_status, fritz_error),
            (carddav, self._dav_status, dav_error),
        ):
            if source is None:
                continue
            if error:
                status.set_unavailable()
            else:
                status.set_available()
                any_ok = True
        if not any_ok:
            self._notify()
            return False
        self.updated = time.time()
        self._set(combined)
        async with self._store_lock:
            await self._store.async_save(
                {"updated": self.updated, "contacts": [asdict(c) for c in combined]}
            )
        _LOGGER.debug("Telefonbuch: %s Nummern geladen", len(combined))
        self._notify()
        return True

    def _notify(self) -> None:
        if self.on_change is not None:
            self.on_change()

    def _set(self, contacts: list[Contact]) -> None:
        self.contacts = contacts
        by_number: dict[str, str] = {}
        for contact in contacts:
            key = normalize(contact.number)
            if key:
                by_number.setdefault(key, contact.name)
        self._by_number = by_number

    def lookup(self, number: str) -> str:
        """Name for a caller number, "" when unknown."""
        key = normalize(number)
        if not key:
            return ""
        if key in self._by_number:
            return self._by_number[key]
        if len(key) < MIN_SUFFIX:
            return ""
        # Stored without area code, or the caller came without it: unique suffix
        names = {
            name
            for stored, name in self._by_number.items()
            if len(stored) >= MIN_SUFFIX and (key.endswith(stored) or stored.endswith(key))
        }
        return names.pop() if len(names) == 1 else ""

    def status(self) -> dict[str, Any]:
        """For the card and the options."""
        return {
            "enabled": self.enabled,
            "count": len(self.contacts),
            "updated": self.updated,
            "error": self.error,
        }


async def async_test_login(hass: HomeAssistant, login: FritzLogin) -> str | None:
    """None when the phone book can be read, else an error key."""
    try:
        await hass.async_add_executor_job(read_phonebooks, login)
    except Exception as err:  # noqa: BLE001
        name = type(err).__name__
        _LOGGER.debug("Telefonbuch-Test fehlgeschlagen: %s", name)
        if "Auth" in name or "Permission" in name or "401" in str(err):
            return "phonebook_auth"
        return "phonebook_failed"
    return None


async def async_test_carddav(hass: HomeAssistant, login: CardDavLogin) -> str | None:
    """None when the CardDAV address book can be read, else an error key (v2.39.0)."""
    try:
        await async_read_carddav(hass, login)
    except PermissionError:
        return "carddav_auth"
    except ValueError:
        return "carddav_invalid_url"
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("CardDAV-Test fehlgeschlagen: %s", type(err).__name__)
        return "carddav_failed"
    return None
