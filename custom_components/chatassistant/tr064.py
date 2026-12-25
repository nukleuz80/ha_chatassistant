"""Small asynchronous TR-064 client for the FRITZ!Box phone books.

It only knows the few read-only actions needed for them. Errors never contain
an address: the download link of a phone book carries a session ID.
"""
from __future__ import annotations

from typing import Final
import xml.etree.ElementTree as ET  # nosec B405

import aiohttp
from yarl import URL

# The user name FRITZ!OS before 7.24 expects when none is set
_DEFAULT_USER: Final = "dslf-config"
_USER_REQUIRED_SINCE: Final = (7, 24)

_PHONEBOOK: Final = (
    "/upnp/control/x_contact",
    "urn:dslforum-org:service:X_AVM-DE_OnTel:1",
)
_LOGIN: Final = (
    "/upnp/control/lanconfigsecurity",
    "urn:dslforum-org:service:LANConfigSecurity:1",
)

# Limits the wait for an answer, not the whole transfer
_TIMEOUT: Final = aiohttp.ClientTimeout(total=60, sock_connect=15, sock_read=15)
# The box first builds the file, which takes a while for large phone books
_DOWNLOAD_TIMEOUT: Final = aiohttp.ClientTimeout(
    total=120, sock_connect=15, sock_read=60
)
_MAX_ANSWER: Final = 1024 * 1024
_MAX_PHONEBOOK: Final = 16 * 1024 * 1024


class FritzConnectionError(Exception):
    """The FRITZ!Box did not answer as expected."""


class FritzAuthorizationError(FritzConnectionError):
    """The FRITZ!Box rejected user or password."""


class _SafeBuilder(ET.TreeBuilder):
    """Refuse document types, and with them every kind of entity trick."""

    def doctype(self, _name: str, _pubid: str | None, _system: str | None) -> None:
        raise FritzConnectionError("XML with a document type")


def parse_xml(data: bytes | str) -> ET.Element:
    """Parse XML from the box."""
    try:
        # _SafeBuilder stops at a document type, before any entity is defined
        return ET.fromstring(data, ET.XMLParser(target=_SafeBuilder()))  # nosec B314
    except (ET.ParseError, LookupError, ValueError):
        # LookupError and ValueError: unknown or broken encoding
        raise FritzConnectionError("Invalid XML") from None


def _local(node: ET.Element) -> str:
    return node.tag.rpartition("}")[2]


def _children(node: ET.Element, name: str) -> list[ET.Element]:
    return [child for child in node if _local(child) == name]


def _value(root: ET.Element, name: str) -> str | None:
    """Text of the first element with this name, None if there is none."""
    for node in root.iter():
        if _local(node) == name:
            return (node.text or "").strip()
    return None


def parse_phonebook(data: bytes) -> list[tuple[str, list[str]]]:
    """Names with their numbers from a phone book file."""
    entries = []
    for book in _children(parse_xml(data), "phonebook"):
        for contact in _children(book, "contact"):
            name = ""
            for person in _children(contact, "person"):
                for real_name in _children(person, "realName"):
                    name = (real_name.text or "").strip()
            numbers = [
                text
                for telephony in _children(contact, "telephony")
                for number in _children(telephony, "number")
                if (text := (number.text or "").strip())
            ]
            entries.append((name, numbers))
    return entries


class Tr064Client:
    """Reads the phone books of one FRITZ!Box."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        *,
        host: str,
        port: int,
        user: str,
        password: str,
        ssl: bool,
    ) -> None:
        """Use a session that accepts the box's self-signed certificate."""
        self._session = session
        self._user = user
        self._password = password
        self._auth: aiohttp.DigestAuthMiddleware | None = None
        try:
            address = host.split("//", 1)[-1].rstrip("/")
            base = URL(f"{'https' if ssl else 'http'}://{address}:{port}")
            if not base.host or base.path != "/" or base.user is not None:
                raise ValueError
        except ValueError:
            raise FritzConnectionError("Invalid address") from None
        self._base = base

    async def async_phonebook_ids(self) -> list[int]:
        """Return the IDs of all phone books."""
        root = await self._call(_PHONEBOOK, "GetPhonebookList")
        try:
            return [
                int(book) for book in (_value(root, "NewPhonebookList") or "").split(",")
            ]
        except ValueError:
            raise FritzConnectionError("No phone book list") from None

    async def async_phonebook(self, book_id: int) -> tuple[str, bytes]:
        """Return title and file of one phone book."""
        root = await self._call(
            _PHONEBOOK, "GetPhonebook", f"<NewPhonebookId>{book_id}</NewPhonebookId>"
        )
        url = self._own_url(_value(root, "NewPhonebookURL") or "")
        status, data = await self._request("GET", url, limit=_MAX_PHONEBOOK)
        self._check(status, data)
        return _value(root, "NewPhonebookName") or "", data

    def _own_url(self, link: str) -> URL:
        """Phone book link, but always on the box that was set up.

        The box names itself fritz.box or by its address, whichever way it was
        entered here. Comparing the hosts would refuse valid links.
        """
        try:
            url = URL(link)
            if url.scheme not in ("http", "https") or not url.host or not url.port:
                raise ValueError
            # Never fall back from an encrypted to an open connection
            keep = self._base.scheme == "https" and url.scheme == "http"
            return URL.build(
                scheme=self._base.scheme if keep else url.scheme,
                host=self._base.host or "",
                port=self._base.port if keep else url.port,
                path=url.raw_path,
                query_string=url.raw_query_string,
                encoded=True,
            )
        except ValueError:
            raise FritzConnectionError("Invalid phone book link") from None

    async def _authenticate(self) -> None:
        """Prepare the login. Without a user, use the last one, as AVM suggests."""
        if self._auth is not None or not self._password:
            return
        self._set_user(self._user or _DEFAULT_USER)
        if self._user:
            return
        status, data = await self._request("GET", self._base.with_path("/tr64desc.xml"))
        self._check(status, data)
        system = next(
            (node for node in parse_xml(data).iter() if _local(node) == "systemVersion"),
            None,
        )
        if system is None:
            return
        try:
            version = int(_value(system, "Minor") or ""), int(_value(system, "Patch") or "")
        except ValueError:
            return
        if version < _USER_REQUIRED_SINCE:
            return
        root = await self._call(_LOGIN, "X_AVM-DE_GetUserList")
        for node in parse_xml(_value(root, "NewX_AVM-DE_UserList") or ""):
            if _local(node) == "Username" and node.get("last_user") == "1" and node.text:
                self._set_user(node.text)
                return

    def _set_user(self, user: str) -> None:
        try:
            self._auth = aiohttp.DigestAuthMiddleware(user, self._password)
        except ValueError:
            raise FritzAuthorizationError("Invalid user name") from None

    async def _call(
        self, service: tuple[str, str], action: str, arguments: str = ""
    ) -> ET.Element:
        """Run one action and return its answer."""
        await self._authenticate()
        path, urn = service
        body = (
            '<?xml version="1.0" encoding="utf-8"?>'
            '<s:Envelope s:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"'
            ' xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"><s:Body>'
            f'<u:{action} xmlns:u="{urn}">{arguments}</u:{action}>'
            "</s:Body></s:Envelope>"
        )
        status, data = await self._request(
            "POST",
            self._base.with_path(path),
            body=body.encode(),
            headers={
                "Content-Type": 'text/xml; charset="utf-8"',
                "SOAPAction": f"{urn}#{action}",
            },
        )
        self._check(status, data)
        return parse_xml(data)

    @staticmethod
    def _check(status: int, data: bytes) -> None:
        """Raise for everything but success."""
        if status == 200:
            return
        if status == 401:
            raise FritzAuthorizationError("HTTP 401")
        try:
            code = _value(parse_xml(data), "errorCode") or ""
        except FritzConnectionError:
            code = ""
        raise FritzConnectionError(
            f"HTTP {status}, UPnP {code}" if code.isdecimal() else f"HTTP {status}"
        )

    async def _request(
        self,
        method: str,
        url: URL,
        *,
        body: bytes | None = None,
        headers: dict[str, str] | None = None,
        limit: int = _MAX_ANSWER,
    ) -> tuple[int, bytes]:
        """Return status and body, with a limit for the size."""
        for last_try in (False, True):
            try:
                async with self._session.request(
                    method,
                    url,
                    data=body,
                    headers=headers,
                    timeout=_TIMEOUT if limit == _MAX_ANSWER else _DOWNLOAD_TIMEOUT,
                    middlewares=(self._auth,) if self._auth else (),
                    allow_redirects=False,
                ) as response:
                    data = bytearray()
                    async for chunk in response.content.iter_chunked(64 * 1024):
                        data += chunk
                        if len(data) > limit:
                            raise FritzConnectionError("Answer too large")
                    return response.status, bytes(data)
            except aiohttp.ServerDisconnectedError:
                # The box closed an idle connection. Reading twice does no harm.
                if last_try:
                    raise FritzConnectionError("ServerDisconnectedError") from None
            except TimeoutError:
                raise FritzConnectionError("Timeout") from None
            except (aiohttp.ClientError, OSError, ValueError) as err:
                raise FritzConnectionError(type(err).__name__) from None
        raise AssertionError  # pragma: no cover - the last try returns or raises
