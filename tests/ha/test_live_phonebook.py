"""FRITZ!Box phone book for landline calls, in a real Home Assistant (v2.33.0).

read_phonebooks (TR-064 via fritzconnection) is replaced by a fake. Checked:
number matching, names for incoming and outgoing calls (push, announcement,
call log), the card's contact list, a failed refresh keeping the contacts,
the cache surviving a reload, and the options step with a FRITZ!Box Tools
entry and with an own login.
"""
from __future__ import annotations

import asyncio
from datetime import timedelta
from pathlib import Path
import sys
from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock, patch

from aiohttp import web
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)
from test_live_call_log import _setup
from test_live_phone import SECRET, FakeAmi, _phone, _phone_env, _wait
from test_live_transcripts import _card

from custom_components.chatassistant import phonebook
from custom_components.chatassistant.const import DOMAIN
from custom_components.chatassistant.phonebook import (
    CardDavLogin,
    Contact,
    FritzLogin,
    Phonebook,
    normalize,
)
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util

READ = "custom_components.chatassistant.phonebook.read_phonebooks"
BOOK = [
    Contact("Oma", "+49 711 123456", "Telefonbuch"),
    Contact("Pizza Roma", "0711/987 654", "Telefonbuch"),
    Contact("Nachbar", "555123", "Telefonbuch"),
    Contact("Küche", "**610", "Telefonbuch"),
]


def test_normalize_and_lookup(hass: HomeAssistant) -> None:
    assert normalize("+49 711 123456") == "0711123456"
    assert normalize("0049-711-123456") == "0711123456"
    assert normalize("0711/123 456") == "0711123456"
    assert normalize("+43 1 2345") == "00431" + "2345"
    # The trunk zero in brackets is not dialled after a country code
    assert normalize("+49 (0)711 123456") == "0711123456"
    assert normalize("+49(0)711-123456") == "0711123456"
    assert normalize("0049 (0) 711 123456") == "0711123456"
    assert normalize("+43 (0)1 2345") == "00431" + "2345"
    assert normalize("(0711) 123456") == "0711123456"
    book = Phonebook(hass)
    book._set(BOOK)
    assert book.lookup("0711123456") == "Oma"
    assert book.lookup("+49711123456") == "Oma"
    assert book.lookup("+49 (0)711 123456") == "Oma"
    assert book.lookup("0711987654") == "Pizza Roma"
    # Stored without area code: unique suffix of at least 6 digits
    assert book.lookup("0711555123") == "Nachbar"
    assert book.lookup("**610") == "Küche"
    assert book.lookup("0711000000") == ""
    assert book.lookup("") == ""
    # Ambiguous suffix: no guess
    book._set([*BOOK, Contact("Andere", "9555123", "")])
    assert book.lookup("089555123") == ""
    assert book.lookup("555123") == "Nachbar"


async def test_phonebook_names_on_calls(
    hass: HomeAssistant, hass_ws_client: Any, aiohttp_server: Any,
    hass_storage: dict[str, Any], socket_enabled: None,
) -> None:
    logins: list[FritzLogin] = []

    def fake_read(login: FritzLogin) -> list[Contact]:
        logins.append(login)
        return list(BOOK)

    with patch(READ, side_effect=fake_read):
        env = await _phone_env(hass, hass_ws_client, aiohttp_server)
        entry = env["entry"]
        hass.config_entries.async_update_entry(
            entry,
            options={**entry.options, "phonebook_host": "192.168.178.1",
                     "phonebook_user": "ha", "phonebook_password": "pw"},
        )
        await hass.async_block_till_done()
        await _wait(hass, lambda: _phone(hass).connected and _phone(hass).phonebook.contacts)
    ami, a, phones, said = env["ami"], env["a"], env["phones"], env["said"]
    try:
        assert logins[-1] == FritzLogin("192.168.178.1", 49000, "ha", "pw")
        book = _phone(hass).phonebook
        assert book.status()["count"] == 4
        assert hass_storage["chatassistant.phonebook"]["data"]["contacts"][0]["name"] == "Oma"

        # The card gets the contacts for searching
        res = await a.cmd("chatassistant/phone/contacts")
        assert res["success"], res
        assert res["result"]["count"] == 4
        assert res["result"]["contacts"] == [c.as_dict() for c in book.contacts]
        assert len({c["id"] for c in res["result"]["contacts"]}) == 4
        assert "pw" not in str(res["result"])

        # Incoming without a name from the FRITZ!Box: the phone book names it
        ami.event(Event="UserEvent", UserEvent="CAIncoming", Uniqueid="200.1",
                  Channel="PJSIP/fritzbox-1", Number="0711123456", Name="0711123456")
        await _wait(hass, lambda: phones.pushes())
        assert phones.pushes()[0]["title"] == "☎️ Oma ruft an"
        await _wait(hass, lambda: said)
        assert said[-1] == "Anruf von Oma für das Festnetz"
        ami.event(Event="Hangup", Uniqueid="200.1")
        await _wait(hass, lambda: not _phone(hass).calls)
        await hass.async_block_till_done()
        log = await a.cmd("chatassistant/call_log/list", station_id="st_a")
        peer = next(p for p in log["result"]["records"][0]["participants"] if p["id"].startswith("tel:"))
        assert peer["name"] == "Oma" and peer["number"] == "0711123456"

        # A name the FRITZ!Box sends wins
        phones.sent.clear()
        ami.event(Event="UserEvent", UserEvent="CAIncoming", Uniqueid="201.1",
                  Channel="PJSIP/fritzbox-2", Number="0711123456", Name="Großmutter")
        await _wait(hass, lambda: phones.pushes())
        assert phones.pushes()[0]["title"] == "☎️ Großmutter ruft an"
        ami.event(Event="Hangup", Uniqueid="201.1")
        await _wait(hass, lambda: not _phone(hass).calls)

        # Outgoing: named as well
        await a.cmd("chatassistant/phone/dialing", station_id="st_a", number="0711987654")
        ami.event(Event="UserEvent", UserEvent="CAOutgoing", Uniqueid="202.1", Number="0711987654")
        await _wait(hass, lambda: "202.1" in _phone(hass).calls)
        assert _phone(hass).calls["202.1"].name == "Pizza Roma"
        ami.event(Event="Hangup", Uniqueid="202.1")
        await _wait(hass, lambda: not _phone(hass).calls)

        # FRITZ!Box gone: the old contacts stay, the error shows
        with patch(READ, side_effect=OSError("no route")):
            assert not await book.async_refresh()
        assert book.status()["count"] == 4 and book.status()["error"] == "OSError"
        await hass.async_block_till_done()
        sensor = next(s for s in hass.states.async_all("binary_sensor")
                      if s.entity_id.endswith(("festnetz_verbunden", "landline_connected")))
        assert sensor.attributes["phonebook_contacts"] == 4
        assert sensor.attributes["phonebook_error"] == "OSError"

        # Reload with an unreachable FRITZ!Box: names come from the cache
        with patch(READ, side_effect=OSError("no route")):
            assert await hass.config_entries.async_reload(entry.entry_id)
            await hass.async_block_till_done()
        assert _phone(hass).phonebook.lookup("+49711123456") == "Oma"
    finally:
        await ami.stop()
        await hass.config_entries.async_unload(env["entry"].entry_id)
        await hass.async_block_till_done()


async def test_phonebook_options(hass: HomeAssistant, socket_enabled: None) -> None:
    ami = FakeAmi()
    await ami.start()
    fritz = MockConfigEntry(
        domain="fritz", title="FRITZ!Box 7590",
        data={"host": "192.168.0.2", "port": 49000, "username": "jan",
              "password": "geheim", "ssl": False},
    )
    fritz.add_to_hass(hass)
    seen: list[FritzLogin] = []

    def fake_read(login: FritzLogin) -> list[Contact]:
        seen.append(login)
        if login.password != "geheim":
            raise PermissionError("401 Unauthorized")
        return list(BOOK)

    try:
        with patch(READ, side_effect=fake_read):
            entry = await _setup(hass)
            base = {"phone_enabled": True, "phone_host": "127.0.0.1",
                    "advanced": {"phone_ami_port": ami.port, "phone_ws_port": 8188},
                    "phone_secret": SECRET}

            async def step(values: dict[str, Any]) -> dict[str, Any]:
                flow = await hass.config_entries.options.async_init(entry.entry_id)
                flow = await hass.config_entries.options.async_configure(
                    flow["flow_id"], {"next_step_id": "phone"}
                )
                # No choice of another integration's login is offered
                assert "phonebook_entry" not in {str(k) for k in flow["data_schema"].schema}
                return await hass.config_entries.options.async_configure(flow["flow_id"], values)

            issues = ir.async_get(hass)
            # A choice made before 1.0.7: nothing is taken over, the user is asked
            hass.config_entries.async_update_entry(
                entry, options={**entry.options, **base, "phonebook_entry": fritz.entry_id}
            )
            await hass.async_block_till_done()
            assert issues.async_get_issue(DOMAIN, "phonebook_login_needed")
            assert not _phone(hass).phonebook.enabled and not seen
            # Password without address
            res = await step({**base, "phonebook_password": "falsch"})
            assert res["errors"] == {"phonebook_host": "phonebook_host_missing"}
            # Wrong password
            res = await step({**base, "phonebook_host": "fritz.box",
                              "phonebook_user": "x", "phonebook_password": "falsch"})
            assert res["errors"] == {"base": "phonebook_auth"}
            # Own login
            res = await step({**base, "phonebook_host": "fritz.box",
                              "phonebook_user": "jan", "phonebook_password": "geheim"})
            assert res["type"] is FlowResultType.CREATE_ENTRY
            assert entry.options["phonebook_entry"] == ""
            await hass.async_block_till_done()
            await _wait(hass, lambda: _phone(hass).phonebook.contacts)
            assert seen[-1] == FritzLogin("fritz.box", 49000, "jan", "geheim", False)
            assert not issues.async_get_issue(DOMAIN, "phonebook_login_needed")
            # Off again: no address, the password is forgotten
            res = await step({**base})
            assert res["type"] is FlowResultType.CREATE_ENTRY
            await hass.async_block_till_done()
            assert entry.options["phonebook_password"] == ""
            assert not _phone(hass).phonebook.enabled
            await hass.config_entries.async_unload(entry.entry_id)
            await hass.async_block_till_done()
    finally:
        await ami.stop()


async def test_carddav_vcf_and_direct_sync(
    hass: HomeAssistant, hass_ws_client: Any, aiohttp_server: Any, socket_enabled: None
) -> None:
    """CardDAV (iCloud/Nextcloud/Google style) & vCard parsing work without a FRITZ!Box (v2.39.0)."""
    from custom_components.chatassistant.phonebook import parse_vcards

    # 1. Pure vCard parser handles 3.0/4.0, folded lines, QUOTED-PRINTABLE, and tel: URIs
    sample_vcf = (
        "BEGIN:VCARD\r\n"
        "VERSION:3.0\r\n"
        "FN;CHARSET=UTF-8;ENCODING=QUOTED-PRINTABLE:M=C3=BCller, Max\r\n"
        "TEL;TYPE=CELL:+49 170 5551234\r\n"
        "TEL;TYPE=HOME;VALUE=uri:tel:030-998877\r\n"
        "END:VCARD\r\n"
        "BEGIN:VCARD\r\n"
        "VERSION:4.0\r\n"
        "N:Schulz;Anna;;;\r\n"
        "item1.TEL:+4930123456\r\n"
        "END:VCARD\r\n"
    )
    parsed = parse_vcards(sample_vcf, "iCloud")
    assert len(parsed) == 3
    assert parsed[0].name == "Müller, Max" and parsed[0].book == "iCloud"
    assert parsed[2].name == "Anna Schulz"

    # 2. Local fake CardDAV server supports discovery (PROPFIND) + REPORT addressbook-query
    async def dav_handler(request: web.Request) -> web.Response:
        if request.headers.get("Authorization") != "Basic amFuOnNlY3JldA==":  # jan:secret
            return web.Response(status=401, text="Unauthorized")
        if request.method == "PROPFIND" and request.path == "/":
            return web.Response(
                status=207,
                content_type="application/xml",
                text=(
                    '<d:multistatus xmlns:d="DAV:"><d:response><d:propstat><d:prop>'
                    "<d:current-user-principal><d:href>/principal/</d:href></d:current-user-principal>"
                    "</d:prop></d:propstat></d:response></d:multistatus>"
                ),
            )
        if request.method == "PROPFIND" and request.path == "/principal/":
            return web.Response(
                status=207,
                content_type="application/xml",
                text=(
                    '<d:multistatus xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:carddav">'
                    "<d:response><d:propstat><d:prop>"
                    "<c:addressbook-home-set><d:href>/books/</d:href></c:addressbook-home-set>"
                    "</d:prop></d:propstat></d:response></d:multistatus>"
                ),
            )
        if request.method == "PROPFIND" and request.path == "/books/":
            return web.Response(
                status=207,
                content_type="application/xml",
                text=(
                    '<d:multistatus xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:carddav">'
                    "<d:response><d:href>/books/familie/</d:href><d:propstat><d:prop>"
                    "<d:resourcetype><d:collection/><c:addressbook/></d:resourcetype>"
                    "<d:displayname>Familie</d:displayname>"
                    "</d:prop></d:propstat></d:response></d:multistatus>"
                ),
            )
        if request.method == "REPORT" and request.path == "/books/familie/":
            return web.Response(
                status=207,
                content_type="application/xml",
                text=(
                    '<d:multistatus xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:carddav">'
                    f"<d:response><d:propstat><d:prop><c:address-data>{sample_vcf}</c:address-data>"
                    "</d:prop></d:propstat></d:response></d:multistatus>"
                ),
            )
        return web.Response(status=404)

    app = web.Application()
    app.router.add_route("*", "/{tail:.*}", dav_handler)
    srv = await aiohttp_server(app)
    dav_url = f"http://127.0.0.1:{srv.port}/"

    entry = await _setup(hass)
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    flow = await hass.config_entries.options.async_configure(flow["flow_id"], {"next_step_id": "phone"})
    # Wrong password rejected cleanly
    bad = await hass.config_entries.options.async_configure(
        flow["flow_id"],
        {"phone_enabled": False, "carddav_url": dav_url, "carddav_user": "jan", "carddav_password": "wrong"},
    )
    assert bad["errors"] == {"base": "carddav_auth"}

    ok = await hass.config_entries.options.async_configure(
        flow["flow_id"],
        {"phone_enabled": False, "carddav_url": dav_url, "carddav_user": "jan", "carddav_password": "secret"},
    )
    assert ok["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    await _wait(hass, lambda: len(_phone(hass).phonebook.contacts) == 3)
    assert _phone(hass).phonebook.lookup("+491705551234") == "Müller, Max"
    assert _phone(hass).phonebook.lookup("030123456") == "Anna Schulz"

    # WebSocket exposes CardDAV contacts even without a FRITZ!Box
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "chatassistant/phone/contacts"})
    resp = await ws.receive_json()
    assert resp["success"] and len(resp["result"]["contacts"]) == 3
    assert resp["result"]["contacts"][0]["book"] == "Familie"

    # Card JS exposes Android browser contact picker integration
    card_src = (
        Path(__file__).resolve().parents[2]
        / "custom_components/chatassistant/cards/chatassistant-card.js"
    ).read_text(encoding="utf-8")
    assert "navigator.contacts.select" in card_src
    assert "id=\"phPickContact\"" in card_src


def test_fritz_phonebook_reads_numbers_when_book_title_is_unavailable() -> None:
    module = "fritzconnection.lib.fritzphonebook"
    tr064 = Mock(phonebook_ids=[0, 1])
    tr064.phonebook_info.side_effect = [{"name": "Test Book"}, OSError("no title")]
    tr064.get_all_name_numbers.side_effect = [
        [(" Test Contact ", [" 2025550101 ", "2025550102", ""]), ("", ["2025550103"])],
        [("Other Test Contact", ["2025550104"]), ("Without number", None)],
    ]
    factory = Mock(return_value=tr064)
    login = FritzLogin("router.example.invalid", 49443, "", "test-password", True)
    with patch.dict(sys.modules, {module: SimpleNamespace(FritzPhonebook=factory)}):
        assert phonebook.read_phonebooks(login) == [
            Contact("Test Contact", "2025550101", "Test Book"),
            Contact("Test Contact", "2025550102", "Test Book"),
            Contact("Other Test Contact", "2025550104", ""),
        ]
    factory.assert_called_once_with(
        address=login.host,
        port=login.port,
        user=None,
        password=login.password,
        use_tls=True,
        timeout=15,
    )


async def test_phonebook_ignores_old_entry_and_reports_unreachable_fritz(
    hass: HomeAssistant,
) -> None:
    assert phonebook.login_from_options({"phonebook_entry": "old-entry"}) is None
    login = FritzLogin("router.example.invalid", 49000, "test-user", "test-password")
    with patch(READ, side_effect=OSError("connection refused")):
        assert await phonebook.async_test_login(hass, login) == "phonebook_failed"


CARD = "BEGIN:VCARD\r\nVERSION:4.0\r\nFN:Test Contact\r\nTEL:2025550101\r\nEND:VCARD"


@pytest.mark.parametrize(
    "report_status", [200, 405], ids=["plain-vcard", "vcf-listing"]
)
async def test_carddav_falls_back_to_plain_or_listed_vcards(
    hass: HomeAssistant,
    aiohttp_server: Any,
    report_status: int,
    socket_enabled: None,
) -> None:
    requests: list[tuple[str, str, str | None]] = []

    async def dav_handler(request: web.Request) -> web.Response:
        requests.append((request.method, request.path, request.headers.get("Depth")))
        assert "Authorization" not in request.headers
        if request.method == "REPORT":
            return web.Response(
                status=report_status, text=CARD if report_status == 200 else ""
            )
        if request.method == "PROPFIND":
            return web.Response(
                status=207,
                text=(
                    '<d:multistatus xmlns:d="DAV:"><d:response><d:href>/book/</d:href>'
                    "</d:response><d:response><d:href>gone.vcf</d:href></d:response>"
                    "<d:response><d:href>contact.VCF</d:href></d:response>"
                    "</d:multistatus>"
                ),
            )
        if request.path == "/book/contact.VCF":
            return web.Response(text=CARD)
        return web.Response(status=404)

    app = web.Application()
    app.router.add_route("*", "/{tail:.*}", dav_handler)
    server = await aiohttp_server(app)
    login = CardDavLogin(str(server.make_url("/book/")), "", "")
    assert await phonebook.async_read_carddav(hass, login) == [
        Contact("Test Contact", "2025550101", "CardDAV")
    ]
    expected = [("REPORT", "/book/", "1")]
    if report_status == 405:
        expected.extend(
            [
                ("PROPFIND", "/book/", "1"),
                ("GET", "/book/gone.vcf", None),
                ("GET", "/book/contact.VCF", None),
            ]
        )
    assert requests == expected


async def test_carddav_reports_invalid_url_and_failed_discovery(
    hass: HomeAssistant,
    aiohttp_server: Any,
    socket_enabled: None,
) -> None:
    async def dav_handler(request: web.Request) -> web.Response:
        if request.method == "PROPFIND" and request.headers.get("Depth") == "0":
            return web.Response(status=207, text="<broken")
        return web.Response(status=503)

    app = web.Application()
    app.router.add_route("*", "/", dav_handler)
    server = await aiohttp_server(app)
    assert (
        await phonebook.async_test_carddav(
            hass, CardDavLogin("ftp://dav.example.invalid/", "", "")
        )
        == "carddav_invalid_url"
    )
    assert (
        await phonebook.async_test_carddav(
            hass, CardDavLogin(str(server.make_url("/")), "", "")
        )
        == "carddav_failed"
    )


async def test_contact_refresh_merges_sources_and_preserves_partial_success(
    hass: HomeAssistant,
    hass_ws_client: Any,
    aiohttp_server: Any,
) -> None:
    dav_status = 200
    carddav_contact = Contact("Second Test Contact", "2025550102", "CardDAV")
    dav_cards = CARD

    async def dav_handler(request: web.Request) -> web.Response:
        assert request.method == "REPORT"
        return web.Response(status=dav_status, text=dav_cards)

    app = web.Application()
    app.router.add_route("REPORT", "/", dav_handler)
    server = await aiohttp_server(app)
    fritz_contact = Contact("Test Contact", "202 555 0101", "FRITZ!Box")
    with patch(READ, return_value=[fritz_contact]):
        entry = await _setup(hass)
        try:
            book = _phone(hass).phonebook
            book.configure(
                FritzLogin("router.example.invalid", 49000, "", ""),
                CardDavLogin(str(server.make_url("/")), "", ""),
            )
            await _wait(hass, lambda: bool(book.contacts))
            assert book.contacts == [fritz_contact]
            card = await _card(hass_ws_client, "test_station", "Test Station")

            dav_status = 403
            result = await card.cmd("chatassistant/phone/contacts_refresh")
            assert result["success"]
            assert result["result"] == {**book.status(), "ok": True}
            assert result["result"]["error"] == "PermissionError"
            assert book.contacts == [fritz_contact]

            dav_status = 200
            dav_cards = f"{CARD}\r\n" + CARD.replace(
                "Test Contact", carddav_contact.name
            ).replace("2025550101", carddav_contact.number)
            async_fire_time_changed(
                hass, dt_util.utcnow() + phonebook.REFRESH_EVERY + timedelta(seconds=1)
            )
            await _wait(hass, lambda: book.error is None and len(book.contacts) == 2)
            assert book.contacts == [fritz_contact, carddav_contact]
        finally:
            assert await hass.config_entries.async_unload(entry.entry_id)


async def test_phonebook_discards_refresh_after_reconfiguration(
    hass: HomeAssistant,
) -> None:
    book = Phonebook(hass)
    started = asyncio.Event()
    release = asyncio.Event()

    async def read_carddav(_hass: HomeAssistant, _login: CardDavLogin) -> list[Contact]:
        started.set()
        await release.wait()
        return [Contact("Stale Test Contact", "2025550101", "CardDAV")]

    with patch.object(phonebook, "async_read_carddav", side_effect=read_carddav):
        book.configure(None, CardDavLogin("https://dav.example.invalid/", "", ""))
        try:
            await asyncio.wait_for(started.wait(), 2)
        finally:
            book.configure(None)
            release.set()
        await hass.async_block_till_done(wait_background_tasks=True)
    assert book.status() == {
        "count": 0,
        "enabled": False,
        "error": None,
        "updated": None,
    }
    assert not await book.async_refresh()


async def test_phonebook_contact_limit_applies_across_sources(
    hass: HomeAssistant,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(phonebook, "MAX_CONTACTS", 2)
    book = Phonebook(hass)
    fritz_contacts = [
        Contact("Test Contact A", "2025550101", "FRITZ!Box"),
        Contact("Test Contact B", "2025550102", "FRITZ!Box"),
    ]
    with (
        patch(READ, return_value=fritz_contacts),
        patch.object(
            phonebook,
            "async_read_carddav",
            return_value=[Contact("Test Contact C", "2025550103", "CardDAV")],
        ),
    ):
        book.configure(
            FritzLogin("router.example.invalid", 49000, "", ""),
            CardDavLogin("https://dav.example.invalid/", "", ""),
        )
        try:
            await _wait(hass, lambda: book.updated is not None)
        finally:
            book.async_stop()
    assert book.contacts == fritz_contacts
