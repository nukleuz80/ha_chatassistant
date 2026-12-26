"""Regression tests for CardDAV destinations and phone book lifetime."""

from __future__ import annotations

import asyncio
import logging
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from custom_components.chatassistant import phonebook
from custom_components.chatassistant.phonebook import (
    CardDavLogin,
    Contact,
    FritzLogin,
    Phonebook,
    async_read_carddav,
)
from homeassistant.core import HomeAssistant

DAV = CardDavLogin("https://contacts.icloud.com/", "test", "test")
FRITZ = FritzLogin("router.example", 49000, "", "")
CONTACT = Contact("Test", "123456", "CardDAV")
CARD = "BEGIN:VCARD\r\nFN:Test\r\nTEL:123456\r\nEND:VCARD"


def _response(status: int, text: str = "", location: str = "") -> MagicMock:
    request = MagicMock()
    response = request.__aenter__.return_value
    response.status = status
    response.headers = {"Location": location} if location else {}
    response.text = AsyncMock(return_value=text)
    return request


@pytest.mark.parametrize(
    "target",
    [
        "https://noticloud.com/",
        "https://icloud.com.example/",
        "https://contacts.icloud.com:8443/",
        "http://contacts.icloud.com/",
        "https://user@contacts.icloud.com/",
        "http://p01-contacts.icloud.com/",
    ],
)
@pytest.mark.parametrize("redirect", [True, False])
async def test_carddav_checks_each_destination(
    hass: HomeAssistant, target: str, redirect: bool
) -> None:
    replies = (
        [_response(307, location=target)]
        if redirect
        else [
            _response(405),
            _response(207, f"<root><href>{target}test.vcf</href></root>"),
        ]
    )
    with patch.object(phonebook, "async_get_clientsession") as session:
        request = session.return_value.request
        request.side_effect = [*replies, _response(200, CARD)]
        with pytest.raises(ValueError):
            await async_read_carddav(hass, DAV)
        assert request.call_count == len(replies)


async def test_carddav_redirect_base_and_method(hass: HomeAssistant) -> None:
    """Resolve relative references against the final URL, retaining DAV methods."""
    with patch.object(phonebook, "async_get_clientsession") as session:
        request = session.return_value.request
        request.side_effect = [
            _response(301, location="https://p01-contacts.icloud.com:443/book/"),
            _response(405),
            _response(302, location="items/"),
            _response(207, "<root><href>test.vcf</href></root>"),
            _response(200, CARD),
        ]
        assert await async_read_carddav(hass, DAV) == [CONTACT]
        assert [c.args[0] for c in request.call_args_list] == [
            "REPORT",
            "REPORT",
            "PROPFIND",
            "PROPFIND",
            "GET",
        ]
        for call in request.call_args_list:
            assert call.kwargs["allow_redirects"] is False
            assert call.kwargs["auth"].login == DAV.user
        assert str(request.call_args.args[1]).endswith("/book/items/test.vcf")


async def test_carddav_redirect_limit(hass: HomeAssistant) -> None:
    with patch.object(phonebook, "async_get_clientsession") as session:
        request = session.return_value.request
        request.return_value = _response(308, location="/loop")
        with pytest.raises(ConnectionError):
            await async_read_carddav(hass, DAV)
        assert 1 < request.call_count <= 6


@pytest.mark.parametrize(
    "target",
    ["https://other.example/", "https://contacts.icloud.com/", "//dav.example:444/"],
)
async def test_carddav_principal_stays_on_configured_origin(
    hass: HomeAssistant, target: str
) -> None:
    login = CardDavLogin("https://dav.example/", "test", "test")
    principal = (
        f"<current-user-principal><href>{target}</href></current-user-principal>"
    )
    with patch.object(phonebook, "async_get_clientsession") as session:
        request = session.return_value.request
        request.side_effect = [
            _response(405),
            _response(404),
            _response(207, principal),
        ]
        with pytest.raises(ValueError):
            await async_read_carddav(hass, login)
        assert request.call_count == 3


async def test_carddav_default_port(hass: HomeAssistant) -> None:
    login = CardDavLogin("https://dav.example/", "test", "test")
    with patch.object(phonebook, "async_get_clientsession") as session:
        request = session.return_value.request
        request.side_effect = [
            _response(307, location="https://DAV.example:443/book/"),
            _response(200, CARD),
        ]
        assert await async_read_carddav(hass, login) == [CONTACT]
        assert request.call_count == 2


@pytest.mark.parametrize("reload_first", [False, True])
async def test_last_phonebook_removed(hass: HomeAssistant, reload_first: bool) -> None:
    book = Phonebook(hass)
    with patch.object(phonebook, "async_read_carddav", return_value=[CONTACT]):
        book.configure(None, DAV)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert book.lookup(CONTACT.number) == CONTACT.name
    if reload_first:
        book.async_stop()
        book = Phonebook(hass)
        await book.async_load()
        assert book.contacts == [CONTACT]
    book.configure(None)
    assert book.contacts == []
    assert book.lookup(CONTACT.number) == ""
    assert book.updated is None
    await hass.async_block_till_done()
    restored = Phonebook(hass)
    await restored.async_load()
    assert restored.contacts == []


async def test_phonebook_availability_per_source(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger=phonebook.__name__)
    book = Phonebook(hass)
    failure = OSError("private server message")
    with (
        patch.object(
            phonebook, "async_read_phonebooks", side_effect=[failure, failure, [], []]
        ),
        patch.object(
            phonebook, "async_read_carddav", side_effect=[[], failure, failure, []]
        ),
    ):
        book.configure(FRITZ, DAV)
        try:
            await hass.async_block_till_done(wait_background_tasks=True)
            for _ in range(3):
                await book.async_refresh()
        finally:
            book.async_stop()
    assert "private server message" not in caplog.text
    for label in ("FRITZ!Box", "CardDAV"):
        assert caplog.text.count(f"{label} is unavailable") == 1
        assert caplog.text.count(f"{label} is back online") == 1


async def test_remove_phonebook_during_save(hass: HomeAssistant) -> None:
    """A pending save must finish before the persisted cache is removed."""
    book = Phonebook(hass)
    started = asyncio.Event()
    release = asyncio.Event()
    save = book._store.async_save

    async def delayed_save(data: dict[str, object]) -> None:
        started.set()
        await release.wait()
        await save(data)

    with (
        patch.object(phonebook, "async_read_carddav", return_value=[CONTACT]),
        patch.object(book._store, "async_save", side_effect=delayed_save),
    ):
        book.configure(None, DAV)
        try:
            await asyncio.wait_for(started.wait(), 2)
            book.configure(None)
            assert not book.contacts
        finally:
            release.set()
            await hass.async_block_till_done(wait_background_tasks=True)
    assert await book._store.async_load() is None


async def test_login_log_keeps_only_http_status(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG, logger=phonebook.__name__)
    with patch.object(
        phonebook,
        "async_read_phonebooks",
        side_effect=phonebook.FritzConnectionError("HTTP 503, private server message"),
    ):
        assert await phonebook.async_test_login(hass, FRITZ) == "phonebook_failed"
    assert "HTTP 503" in caplog.text
    assert "private server message" not in caplog.text
