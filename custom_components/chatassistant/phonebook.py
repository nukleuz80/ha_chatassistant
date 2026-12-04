"""Names from the FRITZ!Box phone book for landline calls (v2.33.0).

The phone book is read over TR-064 (fritzconnection, which Home Assistant's
FRITZ!Box Tools integration uses too). Credentials either come from a chosen
FRITZ!Box Tools entry or are entered in the landline options. The contacts
are kept in a Store, so names work right after a restart and while the
FRITZ!Box does not answer. Smartphone contacts reach it through the FRITZ!Box's
own Google/iCloud sync.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
import logging
import re
import time
from typing import Any

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store

from .const import (
    CONF_PHONEBOOK_ENTRY,
    CONF_PHONEBOOK_HOST,
    CONF_PHONEBOOK_PASSWORD,
    CONF_PHONEBOOK_USER,
    DEFAULT_TR064_PORT,
)
from .privacy import mask_host, redact_sensitive_text

_LOGGER = logging.getLogger(__name__)

STORE_KEY = "chatassistant.phonebook"
STORE_VERSION = 1
REFRESH_EVERY = timedelta(hours=6)
MAX_CONTACTS = 5000
# A stored short number (no area code) still matches a full caller number
MIN_SUFFIX = 6
DEFAULT_COUNTRY = "49"


def normalize(number: str, country: str = DEFAULT_COUNTRY) -> str:
    """Digits in national format: +49 30 123 / 0049-30-123 / 030 123 -> 030123."""
    text = str(number or "").strip()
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

    def as_dict(self) -> dict[str, str]:
        """For the card."""
        return {"name": self.name, "number": self.number, "book": self.book}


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


def read_phonebooks(login: FritzLogin) -> list[Contact]:
    """Blocking: every number of every phone book on the FRITZ!Box."""
    from fritzconnection.lib.fritzphonebook import FritzPhonebook

    book = FritzPhonebook(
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


class Phonebook:
    """Cached contacts with number lookup and search."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Empty until async_load()."""
        self._hass = hass
        self._store: Store[dict[str, Any]] = Store(hass, STORE_VERSION, STORE_KEY)
        self.contacts: list[Contact] = []
        self.updated: float | None = None
        self.error: str | None = None
        self._login: FritzLogin | None = None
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
        """True when a FRITZ!Box login is configured."""
        return self._login is not None

    def configure(self, login: FritzLogin | None) -> None:
        """New login (or none): refresh now and every few hours."""
        if login == self._login and (login is None or self._unsub is not None):
            return
        self._login = login
        if self._unsub is not None:
            self._unsub()
            self._unsub = None
        if login is None:
            self.error = None
            return
        self._unsub = async_track_time_interval(
            self._hass, self._scheduled_refresh, REFRESH_EVERY, name="chatassistant phonebook"
        )
        self._hass.async_create_background_task(
            self.async_refresh(), name="chatassistant_phonebook_refresh"
        )

    def async_stop(self) -> None:
        """Entry unload."""
        if self._unsub is not None:
            self._unsub()
            self._unsub = None
        self._login = None

    @callback
    def _scheduled_refresh(self, _now: Any) -> None:
        self._hass.async_create_background_task(
            self.async_refresh(), name="chatassistant_phonebook_refresh"
        )

    async def async_refresh(self) -> bool:
        """Read the phone books again; keeps the old contacts on failure."""
        login = self._login
        if login is None:
            return False
        try:
            contacts = await self._hass.async_add_executor_job(read_phonebooks, login)
        except Exception as err:  # noqa: BLE001 - fritzconnection raises many kinds
            self.error = type(err).__name__
            _LOGGER.warning(
                "FRITZ!Box-Telefonbuch nicht lesbar (%s): %s",
                mask_host(login.host),
                redact_sensitive_text(str(err)) or self.error,
            )
            self._notify()
            return False
        if login != self._login:
            return False
        self.error = None
        self.updated = time.time()
        self._set(contacts)
        await self._store.async_save(
            {"updated": self.updated, "contacts": [c.as_dict() for c in contacts]}
        )
        _LOGGER.debug("FRITZ!Box-Telefonbuch: %s Nummern", len(contacts))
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
        _LOGGER.debug(
            "Telefonbuch-Test fehlgeschlagen: %s",
            redact_sensitive_text(str(err)) or name,
        )
        if "Auth" in name or "Permission" in name or "401" in str(err):
            return "phonebook_auth"
        return "phonebook_failed"
    return None
