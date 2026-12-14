"""FRITZ!Box phone book for landline calls, in a real Home Assistant (v2.33.0).

read_phonebooks (TR-064 via fritzconnection) is replaced by a fake. Checked:
number matching, names for incoming and outgoing calls (push, announcement,
call log), the card's contact list, a failed refresh keeping the contacts,
the cache surviving a reload, and the options step with a FRITZ!Box Tools
entry and with an own login.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import patch

from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_live_phone import SECRET, FakeAmi, _phone, _phone_env, _wait

from custom_components.chatassistant.phonebook import (
    Contact,
    FritzLogin,
    Phonebook,
    normalize,
)
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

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
    book = Phonebook(hass)
    book._set(BOOK)
    assert book.lookup("0711123456") == "Oma"
    assert book.lookup("+49711123456") == "Oma"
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
    from test_live_call_log import _setup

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
                    "phone_ami_port": ami.port, "phone_ws_port": 8188,
                    "phone_secret": SECRET}

            async def step(values: dict[str, Any]) -> dict[str, Any]:
                flow = await hass.config_entries.options.async_init(entry.entry_id)
                flow = await hass.config_entries.options.async_configure(
                    flow["flow_id"], {"next_step_id": "phone"}
                )
                schema = flow["data_schema"].schema
                choices = next(k for k in schema if str(k) == "phonebook_entry")
                options = schema[choices].config["options"]
                assert {"value": fritz.entry_id, "label": "FRITZ!Box 7590 (192.168.0.2)"} in options
                return await hass.config_entries.options.async_configure(flow["flow_id"], values)

            # Manual without address
            res = await step({**base, "phonebook_entry": "manual"})
            assert res["errors"] == {"phonebook_host": "phonebook_host_missing"}
            # Manual, wrong password
            res = await step({**base, "phonebook_entry": "manual", "phonebook_host": "fritz.box",
                              "phonebook_user": "x", "phonebook_password": "falsch"})
            assert res["errors"] == {"base": "phonebook_auth"}
            # The FRITZ!Box Tools entry
            res = await step({**base, "phonebook_entry": fritz.entry_id})
            assert res["type"] is FlowResultType.CREATE_ENTRY
            assert entry.options["phonebook_entry"] == fritz.entry_id
            assert entry.options["phonebook_host"] == ""
            await hass.async_block_till_done()
            await _wait(hass, lambda: _phone(hass).phonebook.contacts)
            assert seen[-1] == FritzLogin("192.168.0.2", 49000, "jan", "geheim", False)
            # Off again
            res = await step({**base, "phonebook_entry": "off"})
            assert res["type"] is FlowResultType.CREATE_ENTRY
            await hass.async_block_till_done()
            assert entry.options["phonebook_entry"] == ""
            assert not _phone(hass).phonebook.enabled
            await hass.config_entries.async_unload(entry.entry_id)
            await hass.async_block_till_done()
    finally:
        await ami.stop()


async def test_carddav_vcf_and_direct_sync(
    hass: HomeAssistant, hass_ws_client: Any, aiohttp_server: Any, socket_enabled: None
) -> None:
    """CardDAV (iCloud/Nextcloud/Google style) & vCard parsing work without a FRITZ!Box (v2.39.0)."""
    from aiohttp import web
    from test_live_call_log import _setup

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
