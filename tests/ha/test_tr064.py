"""Phone books over TR-064, against a FRITZ!Box rebuilt with aiohttp.

The box checks the digest login like a real one. All data is made up.
"""
from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
import hashlib
import ipaddress
import logging
from pathlib import Path
import re
import ssl
from typing import Any
from unittest.mock import patch
from xml.sax.saxutils import escape

import aiohttp
from aiohttp import web
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID
import pytest

from custom_components.chatassistant import phonebook, tr064
from custom_components.chatassistant.phonebook import (
    Contact,
    FritzLogin,
    async_read_phonebooks,
    async_test_login,
)
from custom_components.chatassistant.tr064 import (
    FritzAuthorizationError,
    FritzConnectionError,
    parse_phonebook,
    parse_xml,
)
from homeassistant.core import HomeAssistant

pytestmark = pytest.mark.usefixtures("socket_enabled")

SID = "0123456789abcdef"
USER, PASSWORD = "test-user", "test-password"


def _contact(name: str, *numbers: str) -> str:
    items = "".join(f'<number type="home">{number}</number>' for number in numbers)
    return (
        f"<contact><category>0</category><person><realName>{name}</realName></person>"
        f'<telephony nid="1">{items}</telephony><services/></contact>'
    )


def _book(*contacts: str) -> str:
    return (
        '<?xml version="1.0" encoding="utf-8"?><phonebooks><phonebook name="Test">'
        f"<timestamp>1</timestamp>{''.join(contacts)}</phonebook></phonebooks>"
    )


class FakeBox:
    """Answers the few TR-064 actions the integration uses."""

    def __init__(self) -> None:
        self.users = {USER: PASSWORD}
        self.books: dict[int, tuple[str | None, str]] = {
            0: ("Telefonbuch", _book(_contact("Test One", " 2025550101 ", "2025550102"))),
        }
        self.version = ("7", "57")
        self.user_list = f'<List><Username last_user="0">old</Username><Username last_user="1">{USER}</Username></List>'
        self.link = "{origin}/phonebook.lua?sid={sid}&pbid={book}"
        self.requests: list[str] = []
        self.delay = 0.0
        self.disconnect = 0
        self.fault: tuple[int, str] | None = None
        self.app = web.Application()
        self.app.router.add_get("/tr64desc.xml", self.description)
        self.app.router.add_post("/upnp/control/{service}", self.action)
        self.app.router.add_get("/phonebook.lua", self.download)

    def _user(self, request: web.Request) -> str | None:
        """Name of the user with a valid digest answer."""
        header = request.headers.get("Authorization", "")
        fields = dict(re.findall(r'(\w+)="?([^",]*)"?', header))
        password = self.users.get(fields.get("username", ""))
        if password is None:
            return None

        def md5(*parts: str) -> str:
            return hashlib.md5(":".join(parts).encode()).hexdigest()

        expected = md5(
            md5(fields["username"], "HTTPS Access", password),
            "nonce", fields["nc"], fields["cnonce"], "auth",
            md5(request.method, fields["uri"]),
        )
        return fields["username"] if fields["response"] == expected else None

    async def description(self, _request: web.Request) -> web.Response:
        self.requests.append("description")
        minor, patch_level = self.version
        return web.Response(
            text='<?xml version="1.0"?><root xmlns="urn:dslforum-org:device-1-0">'
            f"<systemVersion><Major>1</Major><Minor>{minor}</Minor>"
            f"<Patch>{patch_level}</Patch></systemVersion></root>",
            content_type="text/xml",
        )

    async def action(self, request: web.Request) -> web.StreamResponse:
        action = request.headers["SOAPAction"].split("#")[1]
        body = await request.text()
        assert f"<u:{action} " in body
        parse_xml(body)
        if self.disconnect:
            self.disconnect -= 1
            assert request.transport is not None
            request.transport.close()
            return web.Response()
        await asyncio.sleep(self.delay)
        user = self._user(request)
        if user is None and action != "X_AVM-DE_GetUserList":
            return web.Response(
                status=401,
                text="<HTML><BODY>401 Unauthorized</BODY></HTML>",
                headers={
                    "WWW-Authenticate": 'Digest realm="HTTPS Access",nonce="nonce",'
                    'algorithm=MD5,qop="auth"'
                },
            )
        self.requests.append(f"{action}:{user}")
        if self.fault:
            status, code = self.fault
            return web.Response(
                status=status,
                text='<s:Envelope xmlns:s="x"><s:Body><s:Fault><detail><UPnPError>'
                f"<errorCode>{code}</errorCode></UPnPError></detail></s:Fault></s:Body>"
                "</s:Envelope>",
            )
        if action == "X_AVM-DE_GetUserList":
            fields = {"NewX_AVM-DE_UserList": self.user_list}
        elif action == "GetPhonebookList":
            fields = {"NewPhonebookList": ",".join(map(str, self.books))}
        else:
            match = re.search(r"<NewPhonebookId>(\d+)</NewPhonebookId>", body)
            assert match
            book = int(match[1])
            origin = f"{request.scheme}://fritz.box.invalid:{request.url.port}"
            fields = {
                "NewPhonebookURL": self.link.format(origin=origin, sid=SID, book=book)
            }
            if (title := self.books[book][0]) is not None:
                fields["NewPhonebookName"] = title
        values = "".join(f"<{key}>{escape(value)}</{key}>" for key, value in fields.items())
        return web.Response(
            text=f'<s:Envelope xmlns:s="x"><s:Body><u:R xmlns:u="y">{values}</u:R>'
            "</s:Body></s:Envelope>",
            content_type="text/xml",
        )

    async def download(self, request: web.Request) -> web.Response:
        assert request.query["sid"] == SID
        book = int(request.query["pbid"])
        self.requests.append(f"download:{book}")
        return web.Response(text=self.books[book][1], content_type="text/xml")


@pytest.fixture
def box() -> FakeBox:
    return FakeBox()


@pytest.fixture
async def login(box: FakeBox, aiohttp_server: Any) -> FritzLogin:
    server = await aiohttp_server(box.app)
    return FritzLogin("127.0.0.1", server.port, USER, PASSWORD)


def _with(login: FritzLogin, **changes: Any) -> FritzLogin:
    return FritzLogin(**{**login.__dict__, **changes})


async def test_reads_all_books_with_login(
    hass: HomeAssistant, box: FakeBox, login: FritzLogin
) -> None:
    box.books[1] = ("", _book())
    box.books[2] = (
        None,
        _book(
            _contact("Test &amp; Two", "2025550103", ""),
            _contact("", "2025550104"),
            _contact("Without number"),
            _contact("N" * 100, "2" * 50),
        ),
    )
    assert await async_read_phonebooks(hass, login) == [
        Contact("Test One", "2025550101", "Telefonbuch"),
        Contact("Test One", "2025550102", "Telefonbuch"),
        Contact("Test & Two", "2025550103", ""),
        Contact("N" * 80, "2" * 40, ""),
    ]
    assert box.requests == [
        "GetPhonebookList:test-user",
        "GetPhonebook:test-user", "download:0",
        "GetPhonebook:test-user", "download:1",
        "GetPhonebook:test-user", "download:2",
    ]
    assert await async_test_login(hass, login) is None
    # An address copied from the browser works too
    assert await async_test_login(hass, _with(login, host="http://127.0.0.1")) is None


@pytest.mark.parametrize(
    "changes", [{"password": "wrong"}, {"user": "nobody"}, {"password": ""}, {"user": "a:b"}]
)
async def test_wrong_login_is_reported_as_such(
    hass: HomeAssistant, box: FakeBox, login: FritzLogin, changes: dict[str, str]
) -> None:
    login = _with(login, **changes)
    with pytest.raises(FritzAuthorizationError):
        await async_read_phonebooks(hass, login)
    assert await async_test_login(hass, login) == "phonebook_auth"
    assert not box.requests


@pytest.mark.parametrize(
    ("version", "user_list", "user"),
    [
        (("7", "57"), None, USER),
        (("8", "02"), None, USER),
        (("7", "21"), None, "dslf-config"),
        (("", ""), None, "dslf-config"),
        (("7", "57"), "<List/>", "dslf-config"),
    ],
)
async def test_empty_user_uses_the_last_one_or_the_old_default(
    hass: HomeAssistant,
    box: FakeBox,
    login: FritzLogin,
    version: tuple[str, str],
    user_list: str | None,
    user: str,
) -> None:
    box.version = version
    box.user_list = user_list or box.user_list
    box.users = {user: PASSWORD}
    assert len(await async_read_phonebooks(hass, _with(login, user=""))) == 2
    assert box.requests[0] == "description"
    assert f"GetPhonebookList:{user}" in box.requests


async def test_tls_with_the_boxs_own_certificate(
    hass: HomeAssistant, box: FakeBox, aiohttp_server: Any, tmp_path: Path
) -> None:
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "box.invalid")])
    now = datetime.now(UTC)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(name).issuer_name(name).public_key(key.public_key())
        .serial_number(1).not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + timedelta(days=1))
        .add_extension(
            x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address("192.0.2.1"))]),
            critical=False,
        )
        .sign(key, hashes.SHA256())
    )
    pem = tmp_path / "box.pem"
    pem.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
        + certificate.public_bytes(serialization.Encoding.PEM)
    )

    def _context() -> ssl.SSLContext:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(pem)
        return context

    context = await hass.async_add_executor_job(_context)
    server = await aiohttp_server(box.app, ssl=context)
    login = FritzLogin("127.0.0.1", server.port, USER, PASSWORD, ssl=True)
    assert len(await async_read_phonebooks(hass, login)) == 2
    # The session ID never leaves the encrypted connection
    box.link = "http://fritz.box.invalid:1/phonebook.lua?sid={sid}&pbid={book}"
    assert len(await async_read_phonebooks(hass, login)) == 2


@pytest.mark.parametrize(
    "link",
    ["", "file:///etc/passwd", "/phonebook.lua?sid={sid}", "http://[", "http://box:x/?sid={sid}"],
)
async def test_unusable_links_are_refused_without_naming_them(
    hass: HomeAssistant, box: FakeBox, login: FritzLogin, link: str
) -> None:
    box.link = link
    with pytest.raises(FritzConnectionError, match="^Invalid phone book link$"):
        await async_read_phonebooks(hass, login)


async def test_redirects_are_not_followed(
    hass: HomeAssistant, box: FakeBox, login: FritzLogin
) -> None:
    async def moved(_request: web.Request) -> web.Response:
        raise web.HTTPFound("http://other.invalid/")

    box.app.router._frozen = False
    box.app.router.add_get("/moved", moved)
    box.link = "{origin}/moved?sid={sid}"
    with pytest.raises(FritzConnectionError, match="^HTTP 302$"):
        await async_read_phonebooks(hass, login)


@pytest.mark.parametrize(
    "xml",
    [
        "",
        "<phonebooks><phonebook>",
        "<html>Error<br></html>",
        '<?xml version="1.0" encoding="nonsense"?><phonebooks/>',
        '<!DOCTYPE p [<!ENTITY a "b">]><phonebooks>&a;</phonebooks>',
        '<!DOCTYPE p SYSTEM "file:///etc/passwd"><phonebooks/>',
    ],
)
async def test_broken_or_unsafe_xml(
    hass: HomeAssistant, box: FakeBox, login: FritzLogin, xml: str
) -> None:
    box.books[0] = ("Test", xml)
    with pytest.raises(FritzConnectionError):
        await async_read_phonebooks(hass, login)
    assert await async_test_login(hass, login) == "phonebook_failed"


@pytest.mark.parametrize(
    ("fault", "text"), [((500, "820"), "HTTP 500, UPnP 820"), ((500, "?"), "HTTP 500")]
)
async def test_error_code_of_the_box(
    hass: HomeAssistant, box: FakeBox, login: FritzLogin, fault: tuple[int, str], text: str
) -> None:
    box.fault = fault
    with pytest.raises(FritzConnectionError) as error:
        await async_read_phonebooks(hass, login)
    assert str(error.value) == text


async def test_no_phone_book_list_keeps_the_old_contacts(
    hass: HomeAssistant, box: FakeBox, login: FritzLogin
) -> None:
    box.books = {}
    with pytest.raises(FritzConnectionError, match="No phone book list"):
        await async_read_phonebooks(hass, login)


async def test_timeout_and_closed_connection(
    hass: HomeAssistant, box: FakeBox, login: FritzLogin
) -> None:
    assert tr064._TIMEOUT.sock_connect == tr064._TIMEOUT.sock_read == 15
    box.disconnect = 1
    assert len(await async_read_phonebooks(hass, login)) == 2
    box.disconnect = 2
    with pytest.raises(FritzConnectionError, match="ServerDisconnectedError"):
        await async_read_phonebooks(hass, login)
    box.delay = 5
    with patch.object(tr064, "_TIMEOUT", aiohttp.ClientTimeout(sock_read=0.05)):
        with pytest.raises(FritzConnectionError, match="^Timeout$"):
            await async_read_phonebooks(hass, login)
        assert await async_test_login(hass, login) == "phonebook_failed"


async def test_limits_for_size_and_contacts(
    hass: HomeAssistant, box: FakeBox, login: FritzLogin
) -> None:
    box.books[1] = ("Second", _book(_contact("Test Two", "2025550103")))
    with patch.object(phonebook, "MAX_CONTACTS", 2):
        assert len(await async_read_phonebooks(hass, login)) == 2
    assert "download:1" not in box.requests
    with (
        patch.object(tr064, "_MAX_PHONEBOOK", 100),
        pytest.raises(FritzConnectionError, match="Answer too large"),
    ):
        await async_read_phonebooks(hass, login)


@pytest.mark.parametrize("host", ["", "a b", "192.0.2.1/path", "user@192.0.2.1", "["])
async def test_invalid_address(hass: HomeAssistant, host: str) -> None:
    login = FritzLogin(host, 49000, USER, PASSWORD)
    assert await async_test_login(hass, login) == "phonebook_failed"


async def test_nothing_secret_in_the_log(
    hass: HomeAssistant, box: FakeBox, login: FritzLogin, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    book = phonebook.Phonebook(hass)
    book._login = login
    assert await book.async_refresh()
    box.link = "{origin}/missing.lua?sid={sid}"
    assert not await book.async_refresh()
    assert len(book.contacts) == 2 and book.error == "FritzConnectionError"
    assert await async_test_login(hass, login) == "phonebook_failed"
    records = [r.getMessage() for r in caplog.records if "chatassistant" in r.name]
    assert any("HTTP 404" in text for text in records)
    for secret in (SID, PASSWORD, "Test One", "2025550101", "127.0.0.1"):
        assert not any(secret in text for text in records), secret


def test_phonebook_file_with_namespace_and_comments() -> None:
    data = (
        '<p:phonebooks xmlns:p="x"><!-- c --><p:phonebook><p:contact><p:person>'
        "<p:realName> Test </p:realName></p:person><p:telephony><p:number>1</p:number>"
        "</p:telephony></p:contact></p:phonebook></p:phonebooks>"
    )
    assert parse_phonebook(data.encode()) == [("Test", ["1"])]
