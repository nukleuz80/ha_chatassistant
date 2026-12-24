"""Landline through the Asterisk app, in a real Home Assistant (v2.32.0).

A fake Asterisk manager (AMI) and a fake SIP websocket stand in for the app.
Checked: login and registration state, the connectivity sensor, the card's
config with a signed tunnel path, the tunnel itself, an incoming call with
push, Echo announcement, bus event and call log, declining from the push,
a missed call with "Zurückrufen", an outgoing call, and the options step.
"""
from __future__ import annotations

import asyncio
import hashlib
from pathlib import Path
import shutil
import subprocess
from typing import Any
from unittest.mock import AsyncMock, Mock, call

from aiohttp import WSMsgType, web
import pytest
from test_live_call_log import _setup
from test_live_push import Phones, _press, _user_id
from test_live_transcripts import _card

from custom_components.chatassistant import telephony
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import issue_registry as ir

pytestmark = pytest.mark.usefixtures("german")

DOMAIN = "chatassistant"
SECRET = "testsecret-0123456789"


class FakeAmi:
    """Speaks just enough of the Asterisk manager protocol."""

    def __init__(self, secret: str = SECRET) -> None:
        self.secret = secret
        self.actions: list[dict[str, str]] = []
        self.writers: list[asyncio.StreamWriter] = []
        self.server: asyncio.base_events.Server | None = None
        self.port = 0
        self.stopping = False

    async def start(self) -> None:
        self.server = await asyncio.start_server(self._client, "127.0.0.1", 0)
        self.port = self.server.sockets[0].getsockname()[1]

    async def stop(self) -> None:
        self.stopping = True
        if self.server is not None:
            self.server.close()
        for writer in self.writers:
            writer.close()
        if self.server is not None:
            await self.server.wait_closed()

    @staticmethod
    def _enc(fields: dict[str, str]) -> bytes:
        return ("".join(f"{k}: {v}\r\n" for k, v in fields.items()) + "\r\n").encode()

    async def _client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        if self.stopping:
            # Connected while the server stops: nobody else would close it.
            writer.close()
            return
        writer.write(b"Asterisk Call Manager/9.0.0\r\n")
        self.writers.append(writer)
        msg: dict[str, str] = {}
        try:
            while line := await reader.readline():
                text = line.decode().rstrip("\r\n")
                if text:
                    k, _, v = text.partition(":")
                    msg[k.strip()] = v.strip()
                    continue
                if not msg:
                    continue
                self.actions.append(msg)
                self._answer(writer, msg)
                msg = {}
        except ConnectionError:
            pass

    def _answer(self, writer: asyncio.StreamWriter, msg: dict[str, str]) -> None:
        aid = {"ActionID": msg["ActionID"]} if "ActionID" in msg else {}
        action = msg.get("Action")
        if action == "Login":
            ok = msg.get("Secret") == self.secret
            writer.write(
                self._enc(
                    {"Response": "Success" if ok else "Error",
                     "Message": "Authentication accepted" if ok else "Authentication failed", **aid}
                )
            )
        elif action == "PJSIPShowRegistrationsOutbound":
            writer.write(self._enc({"Response": "Success", "EventList": "start", **aid}))
            writer.write(self._enc({"Event": "OutboundRegistrationDetail", "Status": "Registered"}))
        elif action == "Hangup":
            writer.write(self._enc({"Response": "Success", **aid}))
        else:
            writer.write(self._enc({"Response": "Success", **aid}))

    def event(self, **fields: str) -> None:
        for writer in self.writers:
            writer.write(self._enc(fields))


async def _phone_env(hass: HomeAssistant, hass_ws_client: Any, aiohttp_server: Any) -> dict[str, Any]:
    ami = FakeAmi()
    await ami.start()
    sip_frames: list[str] = []

    async def sip_ws(request: web.Request) -> web.WebSocketResponse:
        ws = web.WebSocketResponse(protocols=("sip",))
        await ws.prepare(request)
        async for msg in ws:
            if msg.type == WSMsgType.TEXT:
                sip_frames.append(msg.data)
                await ws.send_str(f"echo:{msg.data}")
        return ws

    app = web.Application()
    app.router.add_get("/ws", sip_ws)
    sip_server = await aiohttp_server(app)

    said: list[str] = []

    async def fake_alexa(call: ServiceCall) -> None:
        said.append(call.data["message"])

    hass.services.async_register("notify", "alexa_media_echo_kuche", fake_alexa)
    entry = await _setup(
        hass,
        announce_echos=["media_player.echo_kuche"],
        phone_enabled=True,
        phone_host="127.0.0.1",
        phone_secret=SECRET,
        phone_ami_port=ami.port,
        phone_ws_port=sip_server.port,
    )
    a = await _card(hass_ws_client, "st_a", "Küche")
    phones = Phones(hass)
    phones.add("Jan Handy", "mobile_app_jan_handy", await _user_id(hass, a), "iOS")
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "push_targets": ["mobile_app_jan_handy"]}
    )
    await hass.async_block_till_done()
    await _wait(hass, lambda: _phone(hass).connected and _phone(hass).registered)
    return {"ami": ami, "a": a, "phones": phones, "said": said, "entry": entry,
            "sip_frames": sip_frames}


def _phone(hass: HomeAssistant) -> Any:
    return hass.data[DOMAIN]["session_manager"].phone


async def _wait(hass: HomeAssistant, cond: Any, rounds: int = 100) -> None:
    for _ in range(rounds):
        if cond():
            return
        await asyncio.sleep(0.02)
        await hass.async_block_till_done()
    raise AssertionError("condition not met")


def _sensor(hass: HomeAssistant) -> Any:
    return next(
        s for s in hass.states.async_all("binary_sensor")
        if s.entity_id.endswith("festnetz_verbunden") or s.entity_id.endswith("landline_connected")
    )


async def test_phone_incoming_push_announce_log(
    hass: HomeAssistant, hass_ws_client: Any, aiohttp_server: Any, hass_client: Any,
    socket_enabled: None,
) -> None:
    env = await _phone_env(hass, hass_ws_client, aiohttp_server)
    ami, a, phones, said = env["ami"], env["a"], env["phones"], env["said"]
    try:
        assert _sensor(hass).state == "on"

        # The card's login: signed tunnel path, derived password
        cfg = await a.cmd("chatassistant/phone/config")
        assert cfg["success"], cfg
        res = cfg["result"]
        assert res["enabled"] and res["registered"] is True
        assert res["ws_path"].startswith("/api/chatassistant/phone/ws?authSig=")
        assert res["password"] == hashlib.sha256(f"sip:{SECRET}".encode()).hexdigest()[:32]
        assert isinstance(res["ice_servers"], list)
        assert SECRET not in str(res)

        # The tunnel passes frames both ways; unsigned it is refused
        client = await hass_client()
        async with client.ws_connect(res["ws_path"], protocols=("sip",)) as ws:
            await ws.send_str("REGISTER sip:chatassistant")
            reply = await ws.receive(timeout=5)
            assert reply.data == "echo:REGISTER sip:chatassistant"
        assert env["sip_frames"] == ["REGISTER sip:chatassistant"]

        events: list[dict[str, Any]] = []
        hass.bus.async_listen(
            f"{DOMAIN}_phone_event", callback(lambda e: events.append(dict(e.data)))
        )

        # Incoming call: push with Öffnen/Ablehnen, announcement digit by digit
        ami.event(Event="UserEvent", UserEvent="CAIncoming", Uniqueid="100.1",
                  Channel="PJSIP/fritzbox-00000001", Number="0711123", Name="0711123")
        await _wait(hass, lambda: phones.pushes())
        (push,) = phones.pushes()
        assert push["title"] == "☎️ 0711123 ruft an"
        titles = [x["title"] for x in push["data"]["actions"]]
        assert titles == ["☎️ Öffnen", "🚫 Ablehnen"]
        await _wait(hass, lambda: said)
        assert said == ["Anruf von 0 7 1 1 1 2 3 für das Festnetz"], said
        assert events[-1]["action"] == "incoming"

        # The card answers: push cleared, call logged as answered
        assert (await a.cmd("chatassistant/phone/answered", station_id="st_a"))["result"]["ok"]
        ami.event(Event="Newstate", Uniqueid="100.1", Linkedid="100.1", ChannelState="6")
        await _wait(hass, lambda: _phone(hass).calls["100.1"].answered)
        await _wait(hass, lambda: phones.clears("mobile_app_jan_handy"))
        active = _phone(hass).calls["100.1"]
        saved = await a.cmd(
            "chatassistant/phone/transcript/save",
            station_id="st_a",
            number=active.number,
            direction=active.direction,
            started=active.started * 1000,
            lines=[
                {"sender": "Ich", "text": "Guten Tag.", "time": active.started + 1},
                {"sender": "Gegenstelle", "text": "Hallo!", "time": active.started + 2},
            ],
        )
        assert saved["success"] and saved["result"]["saved"], saved
        ami.event(Event="Hangup", Uniqueid="100.1")
        await _wait(hass, lambda: not _phone(hass).calls)
        assert events[-1] == {"action": "ended", "direction": "in", "number": "0711123",
                              "name": "", "station_id": "st_a", "status": "answered"}
        await hass.async_block_till_done()
        log = await a.cmd("chatassistant/call_log/list", station_id="st_a")
        record = log["result"]["records"][0]
        assert record["kind"] == "phone" and record["status"] == "answered"
        assert record["transcript_file"] == saved["result"]["filename"]
        assert record["transcript_lines"] == 2
        assert {p["id"] for p in record["participants"]} == {"tel:0711123", "st_a"}

        # Declined from the push: AMI Hangup with the call's channel
        phones.sent.clear()
        ami.event(Event="UserEvent", UserEvent="CAIncoming", Uniqueid="101.1",
                  Channel="PJSIP/fritzbox-00000002", Number="", Name="")
        await _wait(hass, lambda: phones.pushes())
        ring = phones.pushes()[0]
        assert ring["title"] == "☎️ Unbekannt ruft an"
        await _press(hass, ring["data"]["actions"][1]["action"])
        await _wait(hass, lambda: any(x.get("Action") == "Hangup" for x in ami.actions))
        hangup = next(x for x in ami.actions if x.get("Action") == "Hangup")
        assert hangup["Channel"] == "PJSIP/fritzbox-00000002"
        ami.event(Event="Hangup", Uniqueid="101.1")
        await _wait(hass, lambda: not _phone(hass).calls)
        assert events[-1]["status"] == "declined"
        assert not [p for p in phones.pushes() if p["title"].startswith("Verpasst")]

        # Missed: own push with "Zurückrufen"
        phones.sent.clear()
        ami.event(Event="UserEvent", UserEvent="CAIncoming", Uniqueid="102.1",
                  Channel="PJSIP/fritzbox-00000003", Number="+49711999", Name="Oma")
        await _wait(hass, lambda: phones.pushes())
        ami.event(Event="Hangup", Uniqueid="102.1")
        await _wait(hass, lambda: len(phones.pushes()) == 2)
        missed = phones.pushes()[1]
        assert missed["title"] == "Verpasster Anruf von Oma"
        assert missed["data"]["actions"][0]["uri"].endswith("?ca_dial=%2B49711999")

        # Outgoing from the card
        assert (await a.cmd("chatassistant/phone/dialing", station_id="st_a", number="0711555"))["success"]
        bad = await a.cmd("chatassistant/phone/dialing", station_id="st_a", number="07 11; x")
        assert not bad["success"]
        ami.event(Event="UserEvent", UserEvent="CAOutgoing", Uniqueid="103.1", Number="0711555")
        await _wait(hass, lambda: "103.1" in _phone(hass).calls)
        assert _phone(hass).calls["103.1"].station_id == "st_a"
        ami.event(Event="Hangup", Uniqueid="103.1")
        await _wait(hass, lambda: not _phone(hass).calls)
        assert events[-1]["status"] == "no_answer" and events[-1]["direction"] == "out"

        # App gone: sensor off
        await ami.stop()
        await _wait(hass, lambda: not _phone(hass).connected)
        assert _sensor(hass).state == "off"
    finally:
        await ami.stop()


async def test_phone_options_step(hass: HomeAssistant, socket_enabled: None) -> None:
    ami = FakeAmi()
    await ami.start()
    try:
        entry = await _setup(hass)
        assert _phone(hass).enabled is False
        flow = await hass.config_entries.options.async_init(entry.entry_id)
        assert "phone" in flow["menu_options"]
        flow = await hass.config_entries.options.async_configure(flow["flow_id"], {"next_step_id": "phone"})
        assert flow["step_id"] == "phone"
        base = {"phone_enabled": True, "phone_host": "127.0.0.1",
                "advanced": {"phone_ami_port": ami.port, "phone_ws_port": 8188}}
        res = await hass.config_entries.options.async_configure(
            flow["flow_id"], {**base, "phone_secret": "kurz"}
        )
        assert res["errors"] == {"phone_secret": "phone_secret_short"}
        res = await hass.config_entries.options.async_configure(
            flow["flow_id"], {**base, "phone_secret": "falsches-geheimnis-123"}
        )
        assert res["errors"] == {"base": "phone_invalid_auth"}
        res = await hass.config_entries.options.async_configure(
            flow["flow_id"], {**base, "advanced": {"phone_ami_port": 1}, "phone_secret": SECRET}
        )
        assert res["errors"] == {"base": "phone_cannot_connect"}
        res = await hass.config_entries.options.async_configure(
            flow["flow_id"], {**base, "phone_secret": SECRET}
        )
        assert res["type"] is FlowResultType.CREATE_ENTRY
        assert entry.options["phone_secret"] == SECRET
        await hass.async_block_till_done()
        await _wait(hass, lambda: _phone(hass).connected)

        # Empty secret keeps the stored one
        flow = await hass.config_entries.options.async_init(entry.entry_id)
        flow = await hass.config_entries.options.async_configure(flow["flow_id"], {"next_step_id": "phone"})
        res = await hass.config_entries.options.async_configure(flow["flow_id"], base)
        assert res["type"] is FlowResultType.CREATE_ENTRY
        assert entry.options["phone_secret"] == SECRET
        await hass.async_block_till_done()
    finally:
        await ami.stop()


async def test_phone_hold_and_transfer(
    hass: HomeAssistant, hass_ws_client: Any, aiohttp_server: Any, socket_enabled: None
) -> None:
    """Hold/unhold and blind transfer of incoming & outgoing landline calls (v2.37.0)."""
    from pathlib import Path

    env = await _phone_env(hass, hass_ws_client, aiohttp_server)
    ami, a, phones = env["ami"], env["a"], env["phones"]
    try:
        b = await _card(hass_ws_client, "st_b", "Wohnzimmer")
        events: list[dict[str, Any]] = []
        hass.bus.async_listen(
            f"{DOMAIN}_phone_event", callback(lambda e: events.append(dict(e.data)))
        )

        # 1. Incoming call answered on st_a
        ami.event(
            Event="UserEvent",
            UserEvent="CAIncoming",
            Uniqueid="200.1",
            Channel="PJSIP/fritzbox-00000010",
            Number="0711888",
            Name="Opa",
        )
        await _wait(hass, lambda: "200.1" in _phone(hass).calls)
        await a.cmd("chatassistant/phone/answered", station_id="st_a")
        ami.event(Event="Newstate", Uniqueid="200.1", Linkedid="200.1", ChannelState="6")
        await _wait(hass, lambda: _phone(hass).calls["200.1"].answered is not None)

        # Hold and unhold via WS command
        res_hold = await a.cmd("chatassistant/phone/hold", station_id="st_a", held=True)
        assert res_hold["success"] and res_hold["result"]["held"] is True
        await hass.async_block_till_done()
        assert _phone(hass).calls["200.1"].held is True
        assert events[-1]["action"] == "hold"

        res_unhold = await a.cmd("chatassistant/phone/hold", station_id="st_a", held=False)
        assert res_unhold["success"] and res_unhold["result"]["held"] is False
        await hass.async_block_till_done()
        assert _phone(hass).calls["200.1"].held is False
        assert events[-1]["action"] == "unhold"

        # Invalid self-transfer fails
        self_xfer = await a.cmd("chatassistant/phone/transfer", station_id="st_a", target_station_id="st_a")
        assert not self_xfer["success"]

        # Transfer to st_b
        phones.sent.clear()
        ami.actions.clear()
        xfer = await a.cmd("chatassistant/phone/transfer", station_id="st_a", target_station_id="st_b")
        assert xfer["success"], xfer
        await b.drain()
        xfers = b.of("phone_transfer")
        assert len(xfers) == 1
        assert xfers[0]["target_station_id"] == "st_b"
        assert xfers[0]["from_name"] == "Küche"
        redirect = next(x for x in ami.actions if x.get("Action") == "Redirect")
        assert redirect["Channel"] == "PJSIP/fritzbox-00000010"
        assert redirect["Context"] == "from-fritz"
        assert redirect["Exten"] == "ring"

        # Asterisk redirects channel back into from-fritz -> targets only st_b
        ami.event(
            Event="UserEvent",
            UserEvent="CAIncoming",
            Uniqueid="200.1",
            Channel="PJSIP/fritzbox-00000010",
            Number="0711888",
            Name="Opa",
        )
        await _wait(hass, lambda: _phone(hass).calls["200.1"].station_id == "st_b")
        assert any(e["action"] == "transferred_in" and e["target_station_id"] == "st_b" for e in events)
        ami.event(Event="Newstate", Uniqueid="200.1", Linkedid="200.1", ChannelState="6")
        await _wait(hass, lambda: _phone(hass).calls["200.1"].answered is not None)
        ami.event(Event="Hangup", Uniqueid="200.1")
        await _wait(hass, lambda: not _phone(hass).calls)

        # 2. Outgoing call captures DestChannel from DialBegin & survives CA leg hangup
        await a.cmd("chatassistant/phone/dialing", station_id="st_a", number="0711999")
        ami.event(
            Event="UserEvent",
            UserEvent="CAOutgoing",
            Uniqueid="300.1",
            Channel="PJSIP/ca-00000021",
            Number="0711999",
        )
        await _wait(hass, lambda: "300.1" in _phone(hass).calls)
        ami.event(
            Event="DialBegin",
            Uniqueid="300.1",
            Linkedid="300.1",
            Channel="PJSIP/ca-00000021",
            DestChannel="PJSIP/fritzbox-00000022",
            DestUniqueid="300.2",
        )
        ami.event(Event="Newstate", Uniqueid="300.1", Linkedid="300.1", ChannelState="6")
        await _wait(hass, lambda: _phone(hass).calls["300.1"].external_channel == "PJSIP/fritzbox-00000022")

        ami.actions.clear()
        xfer2 = await a.cmd("chatassistant/phone/transfer", station_id="st_a", target_station_id="st_b")
        assert xfer2["success"], xfer2
        redirect2 = next(x for x in ami.actions if x.get("Action") == "Redirect")
        assert redirect2["Channel"] == "PJSIP/fritzbox-00000022"

        # Old PJSIP/ca leg hangs up before Redirect finishes -> call log not finished yet
        ami.event(Event="Hangup", Uniqueid="300.1")
        await asyncio.sleep(0.05)
        await hass.async_block_till_done()
        ami.event(
            Event="UserEvent",
            UserEvent="CAIncoming",
            Uniqueid="300.2",
            Channel="PJSIP/fritzbox-00000022",
            Number="ignore",
            Name="ignore",
        )
        await _wait(hass, lambda: "300.2" in _phone(hass).calls)
        assert _phone(hass).calls["300.2"].number == "0711999"
        assert _phone(hass).calls["300.2"].direction == "out"
        ami.event(Event="Hangup", Uniqueid="300.2")
        await _wait(hass, lambda: not _phone(hass).calls)

        # 3. Verify frontend symbols & version in bundle
        import json
        import re

        repo_root = Path(__file__).resolve().parents[2]
        manifest = json.loads((repo_root / "custom_components/chatassistant/manifest.json").read_text(encoding="utf-8"))
        card_js = (repo_root / "custom_components/chatassistant/cards/chatassistant-card.js").read_text(encoding="utf-8")
        ver_match = re.search(r"const CA_VERSION = '([^']+)';", card_js)
        assert ver_match is not None and ver_match.group(1) == manifest["version"]
        for sym in (
            "toggleHold()",
            "chatassistant/phone/hold",
            "chatassistant/phone/transfer",
            "id=\"phHold\"",
            "id=\"phTransfer\"",
        ):
            assert sym in card_js
    finally:
        await ami.stop()


async def test_fritz_unreachable_and_auth_errors(
    hass: HomeAssistant, hass_ws_client: Any, aiohttp_server: Any, socket_enabled: None
) -> None:
    """Detect unreachable / auth-failing FRITZ!Box & advertise IP guidance (v2.40.0)."""
    from pathlib import Path

    env = await _phone_env(hass, hass_ws_client, aiohttp_server)
    ami, a = env["ami"], env["a"]
    try:
        events: list[dict[str, Any]] = []
        hass.bus.async_listen(
            f"{DOMAIN}_phone_event", callback(lambda e: events.append(dict(e.data)))
        )

        # 1. Rejected / auth error -> fritz_auth
        ami.event(Event="Registry", Status="Rejected", Cause="401 Unauthorized")
        await _wait(hass, lambda: _phone(hass).fritz_error == "fritz_auth")
        assert _phone(hass).registered is False
        assert _phone(hass).fritz_reachable is False
        assert _sensor(hass).state == "off"
        assert _sensor(hass).attributes["fritz_error"] == "fritz_auth"
        assert events[-1] == {"action": "fritz_unreachable", "reason": "fritz_auth"}

        # 2. Recover cleanly
        ami.event(Event="Registry", Status="Registered")
        await _wait(hass, lambda: _phone(hass).fritz_error is None)
        assert _phone(hass).fritz_reachable is True
        assert _sensor(hass).state == "on"
        assert events[-1] == {"action": "fritz_recovered"}

        # 3. Qualify ContactStatus Unreachable -> fritz_unreachable
        ami.event(Event="ContactStatus", AOR="fritzbox", Status="Unreachable")
        await _wait(hass, lambda: _phone(hass).fritz_error == "fritz_unreachable")
        cfg = await a.cmd("chatassistant/phone/config")
        assert cfg["result"]["fritz_error"] == "fritz_unreachable"
        assert cfg["result"]["fritz_reachable"] is False

        ami.event(
            Event="ContactStatusDetail",
            URI="sip:fritzbox@router.example.invalid",
            Status="Reachable",
        )
        await _wait(hass, lambda: _phone(hass).fritz_error is None)
        assert _phone(hass).fritz_reachable is True
        assert events[-1] == {"action": "fritz_recovered"}

        card_js = (
            Path(__file__).resolve().parents[2]
            / "custom_components/chatassistant/cards/chatassistant-card.js"
        ).read_text(encoding="utf-8")
        assert "192.168.178.1" in card_js and "fritz_unreachable" in card_js
    finally:
        await ami.stop()


async def test_sip_provider_trunk_and_turn_away_from_home(
    hass: HomeAssistant, hass_ws_client: Any, aiohttp_server: Any, socket_enabled: None
) -> None:
    """Custom SIP providers (sipgate/Telekom) and TURN relays for mobile calls (v2.42.0)."""
    from pathlib import Path

    env = await _phone_env(hass, hass_ws_client, aiohttp_server)
    ami, a, entry = env["ami"], env["a"], env["entry"]
    try:
        # Configure custom TURN relay and confirm ws_phone_config delivers it to cards
        hass.config_entries.async_update_entry(
            entry,
            options={
                **entry.options,
                "turn_server": "turn:turn.example.org:3478",
                "turn_username": "ca",
                "turn_password": "secret",
            },
        )
        await hass.async_block_till_done()
        await _wait(hass, lambda: _phone(hass).connected and _phone(hass).registered)
        cfg = await a.cmd("chatassistant/phone/config")
        assert cfg["success"]
        ice = cfg["result"]["ice_servers"]
        assert any("turn:turn.example.org:3478" in str(x.get("urls", "")) for x in ice)

        # ContactStatus for non-FRITZ!Box generic SIP trunk (siptrunk) updates reachability
        ami.event(Event="ContactStatus", AOR="siptrunk", Status="Unreachable")
        await _wait(hass, lambda: _phone(hass).fritz_error == "fritz_unreachable")
        ami.event(Event="Registry", Status="Registered")
        await _wait(hass, lambda: _phone(hass).fritz_error is None)

        ami.event(
            Event="ContactStatusDetail",
            URI="sip:siptrunk2@easybell.example.invalid",
            Status="Reachable",
        )
        await _wait(hass, lambda: len(_phone(hass).lines_list()) == 2)
        assert _phone(hass).line_label("line2") == "easybell"
        ami.event(
            Event="Registry",
            ServerUri="sip:siptrunk2@easybell.example.invalid",
            Status="Rejected",
            Cause="403",
        )
        await _wait(hass, lambda: _phone(hass).lines_list()[1]["error"] == "fritz_auth")
        assert _phone(hass).lines_list()[0]["registered"] is True
        assert _phone(hass).registered is True

        repo_root = Path(__file__).resolve().parents[2]
        run_sh = (repo_root / "addon/telefon/run.sh").read_text(encoding="utf-8")
        assert "sipconnect.sipgate.de" in run_sh
        assert "tel.t-online.de" in run_sh
        assert "rtp_symmetric = yes" in run_sh
        assert "rewrite_contact = yes" in run_sh
        assert "\\${EXTEN}" not in run_sh

        card_js = (repo_root / "custom_components/chatassistant/cards/chatassistant-card.js").read_text(encoding="utf-8")
        assert "this.config.ice_servers" in card_js
    finally:
        await ami.stop()


async def test_ami_outage_creates_and_clears_repair_issue(
    hass: HomeAssistant, hass_ws_client: Any, monkeypatch: Any
) -> None:
    """Detect AMI outage separately from fritz_unreachable after grace period (#153)."""
    from custom_components.chatassistant import telephony

    ami = FakeAmi()
    await ami.start()
    events: list[dict[str, Any]] = []
    unsub = hass.bus.async_listen(
        f"{DOMAIN}_phone_event", callback(lambda e: events.append(e.data))
    )
    try:
        entry = await _setup(
            hass,
            phone_enabled=True,
            phone_host="127.0.0.1",
            phone_ami_port=ami.port,
            phone_ws_port=8188,
            phone_secret=SECRET,
        )
        await _wait(hass, lambda: _phone(hass).connected)
        assert ir.async_get(hass).async_get_issue(DOMAIN, "telefon_ami_unreachable") is None

        # Short outage (< 2 min grace period): no repair issue, no ami_unreachable/ami_recovered
        await ami.stop()
        await _wait(
            hass,
            lambda: not _phone(hass).connected and _phone(hass).error == "ami_unreachable",
        )
        assert _phone(hass).fritz_error is None
        assert ir.async_get(hass).async_get_issue(DOMAIN, "telefon_ami_unreachable") is None
        assert {"action": "ami_unreachable", "reason": "ami_unreachable"} not in events

        ami_short = FakeAmi()
        ami_short.server = await asyncio.start_server(ami_short._client, "127.0.0.1", ami.port)
        try:
            await _wait(hass, lambda: _phone(hass).connected, 250)
            assert {"action": "ami_recovered"} not in events

            # Long outage (>= grace period, patched to 0): repair issue + events fire
            monkeypatch.setattr(telephony, "AMI_OUTAGE_GRACE_SECONDS", 0.0)
            await ami_short.stop()
            await _wait(
                hass,
                lambda: not _phone(hass).connected and _phone(hass).error == "ami_unreachable",
            )
            assert _phone(hass).fritz_error is None
            assert ir.async_get(hass).async_get_issue(DOMAIN, "telefon_ami_unreachable") is not None
            assert {"action": "ami_unreachable", "reason": "ami_unreachable"} in events

            client = await hass_ws_client(hass)
            await client.send_json({"id": 1, "type": "chatassistant/phone/config"})
            cfg = await client.receive_json()
            assert cfg["result"]["connected"] is False
            assert cfg["result"]["error"] == "ami_unreachable"
            assert cfg["result"]["fritz_error"] is None

            # Restart AMI on the same port -> repair issue clears automatically
            ami2 = FakeAmi()
            ami2.server = await asyncio.start_server(ami2._client, "127.0.0.1", ami.port)
            try:
                await _wait(hass, lambda: _phone(hass).connected, 250)
                assert _phone(hass).error is None
                assert ir.async_get(hass).async_get_issue(DOMAIN, "telefon_ami_unreachable") is None
                assert {"action": "ami_recovered"} in events
            finally:
                await ami2.stop()
        finally:
            await ami_short.stop()
        assert entry is not None
    finally:
        unsub()
        await ami.stop()


async def test_ami_rejection_before_hub_start_still_starts_reauth(
    hass: HomeAssistant,
    socket_enabled: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An AMI rejection that arrives before the hub knows its entry is not lost."""
    from custom_components.chatassistant.messenger import MessengerHub

    start_hub = MessengerHub.async_start

    async def late_start(self: MessengerHub, *args: Any, **kwargs: Any) -> None:
        # Hold the hub back until the phone app has rejected the login.
        async with asyncio.timeout(5):
            while _phone(hass).error != "auth":
                await asyncio.sleep(0.02)
        await start_hub(self, *args, **kwargs)

    monkeypatch.setattr(MessengerHub, "async_start", late_start)
    ami = FakeAmi()
    await ami.start()
    try:
        entry = await _setup(
            hass,
            phone_enabled=True,
            phone_host="127.0.0.1",
            phone_ami_port=ami.port,
            phone_ws_port=8188,
            phone_secret="invalid-test-secret",
        )
        try:
            await _wait(hass, lambda: _phone(hass).error == "auth")
            await hass.async_block_till_done()
            flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
            assert [flow["context"]["module"] for flow in flows] == ["phone"]
        finally:
            assert await hass.config_entries.async_unload(entry.entry_id)
    finally:
        await ami.stop()


async def test_ami_reauth_checks_secret_against_server(
    hass: HomeAssistant,
    socket_enabled: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ami = FakeAmi()
    answer = ami._answer
    hub_ready = False
    pending: list[tuple[asyncio.StreamWriter, dict[str, str]]] = []

    def respond(writer: asyncio.StreamWriter, msg: dict[str, str]) -> None:
        # Let the hub attach to the config entry before the server replies.
        if hub_ready:
            answer(writer, msg)
        else:
            pending.append((writer, msg))

    monkeypatch.setattr(ami, "_answer", respond)
    await ami.start()
    phone_options = {
        "phone_enabled": True,
        "phone_host": "127.0.0.1",
        "phone_ami_port": ami.port,
        "phone_ws_port": 8188,
        "phone_secret": "invalid-test-secret",
    }
    try:
        entry = await _setup(hass, **phone_options)
        hub_ready = True
        for writer, msg in pending:
            answer(writer, msg)
        try:
            await _wait(hass, lambda: _phone(hass).error == "auth")
            await hass.async_block_till_done()
            assert _sensor(hass).state == STATE_UNAVAILABLE
            flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
            assert len(flows) == 1
            assert flows[0]["context"]["module"] == "phone"
            flow_id = flows[0]["flow_id"]
            values = {
                key: value
                for key, value in phone_options.items()
                if key != "phone_enabled"
            }
            rejected = await hass.config_entries.flow.async_configure(flow_id, values)
            assert rejected["errors"] == {"base": "phone_invalid_auth"}
            assert entry.options["phone_secret"] == values["phone_secret"]

            reloads: list[str] = []
            reload = hass.config_entries.async_reload

            async def count_reload(entry_id: str) -> bool:
                reloads.append(entry_id)
                return await reload(entry_id)

            monkeypatch.setattr(hass.config_entries, "async_reload", count_reload)
            accepted = await hass.config_entries.flow.async_configure(
                flow_id, {**values, "phone_secret": SECRET}
            )
            assert accepted["type"] is FlowResultType.ABORT
            assert accepted["reason"] == "reauth_successful"
            await _wait(
                hass, lambda: _phone(hass).connected and _phone(hass).registered
            )
            await hass.async_block_till_done()
            assert reloads == [entry.entry_id]
            assert entry.options["phone_secret"] == SECRET
            assert _phone(hass).error is None
            assert _sensor(hass).state == "on"
            assert [a["Events"] for a in ami.actions if a["Action"] == "Login"] == [
                "call,user,system,dtmf",
                "off",
                "off",
                "call,user,system,dtmf",
            ]
        finally:
            assert await hass.config_entries.async_unload(entry.entry_id)
    finally:
        await ami.stop()


@pytest.mark.parametrize(
    "banner", [None, b"Unexpected service\r\n", b"Asterisk Call Manager\r\n"]
)
async def test_ami_probe_handles_refused_or_incomplete_connection(
    monkeypatch: pytest.MonkeyPatch,
    banner: bytes | None,
) -> None:
    reader = asyncio.StreamReader()
    writer = Mock(drain=AsyncMock())
    connect = AsyncMock()
    if banner is None:
        connect.side_effect = OSError("connection refused")
    else:
        reader.feed_data(banner)
        reader.feed_eof()
        connect.return_value = (reader, writer)
    monkeypatch.setattr(telephony.asyncio, "open_connection", connect)

    assert (
        await telephony.async_test_app("ami.example.invalid", 5038, SECRET)
        == "cannot_connect"
    )
    connect.assert_awaited_once_with("ami.example.invalid", 5038)
    if banner is not None:
        writer.close.assert_called_once()
        if banner.startswith(b"Asterisk"):
            writer.drain.assert_awaited_once()
        else:
            writer.write.assert_not_called()


async def test_ami_disconnect_fails_pending_action_after_event_handler_error(
    hass: HomeAssistant,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    reader = asyncio.StreamReader()
    reader.feed_data(b"Asterisk Call Manager\r\n")
    reader.feed_data(
        b"\r\nIgnored line\r\nResponse: Success\r\nActionID: login\r\n\r\n"
    )
    writer = Mock(drain=AsyncMock())
    monkeypatch.setattr(
        telephony.asyncio, "open_connection", AsyncMock(return_value=(reader, writer))
    )
    on_state = Mock()
    on_event = Mock(side_effect=[ValueError("test event handler failure"), None])
    ami = telephony.AmiClient("ami.example.invalid", 5038, SECRET, on_event, on_state)

    with pytest.raises(ConnectionError, match="not connected"):
        await ami.action({"Action": "Ping"})
    ami.start(hass)
    try:
        await _wait(hass, lambda: ami.connected)
        sent = asyncio.Event()
        writer.drain.side_effect = sent.set

        async def disconnect_after_send() -> None:
            await sent.wait()
            reader.feed_data(FakeAmi._enc({"Event": "First"}))
            reader.feed_data(FakeAmi._enc({"Event": "Second"}))
            reader.feed_eof()

        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(disconnect_after_send())
            with pytest.raises(ConnectionError, match="AMI closed"):
                await ami.action({"Action": "Ping"}, timeout=2)

        assert ami.error == "ami_unreachable"
        assert not ami.connected
        assert [call.args[0] for call in on_event.call_args_list] == [
            {"Event": "First"},
            {"Event": "Second"},
        ]
        assert [call.args[0] for call in on_state.call_args_list] == [True, False]
        assert "Telefon-Ereignis First nicht verarbeitet" in caplog.text
        writer.close.assert_called_once()
    finally:
        await ami.stop()


@pytest.mark.parametrize(
    ("reply", "registered"),
    [
        ({"Response": "Error"}, None),
        ({"Response": "Success", "EventList": "start"}, False),
    ],
    ids=["rejected-query", "waiting-for-registration-events"],
)
async def test_ami_registration_query_states(
    hass: HomeAssistant,
    reply: dict[str, str],
    registered: bool | None,
) -> None:
    phone = telephony.PhoneManager(hass, Mock())
    action = AsyncMock(side_effect=[reply, {"Response": "Success"}])
    phone._ami = Mock(connected=True, action=action)
    await phone._async_check_registration()
    assert phone.registered is registered
    assert action.await_args_list == [
        call({"Action": "PJSIPShowRegistrationsOutbound"}),
        call({"Action": "PJSIPShowContacts"}),
    ]


async def test_phone_transfer_handles_rejected_redirect_and_remote_hangup(
    hass: HomeAssistant,
    hass_ws_client: Any,
    aiohttp_server: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env = await _phone_env(hass, hass_ws_client, aiohttp_server)
    ami, caller = env["ami"], env["a"]
    answer = ami._answer
    reject_redirect = True

    def respond(writer: asyncio.StreamWriter, msg: dict[str, str]) -> None:
        if msg["Action"] == "Redirect" and reject_redirect:
            writer.write(ami._enc({"Response": "Error", "ActionID": msg["ActionID"]}))
        else:
            answer(writer, msg)

    monkeypatch.setattr(ami, "_answer", respond)
    events: list[dict[str, Any]] = []
    unsubscribe = hass.bus.async_listen(
        f"{DOMAIN}_phone_event", callback(lambda e: events.append(e.data))
    )
    try:
        phone = _phone(hass)
        transfer = "chatassistant/phone/transfer"
        ids = {"station_id": caller.station_id, "target_station_id": "test_target"}
        reply = await caller.cmd(transfer, **ids)
        assert reply["error"]["code"] == "target_unavailable"
        await _card(hass_ws_client, "test_target", "Test Target")

        ami.event(
            Event="UserEvent",
            UserEvent="CAOutgoing",
            Uniqueid="test-echo",
            Number=telephony.ECHO_TEST,
        )
        await _wait(hass, lambda: "test-echo" in phone.calls)
        reply = await caller.cmd(transfer, **ids)
        assert reply["error"]["code"] == "echo_no_transfer"
        ami.event(Event="Hangup", Uniqueid="test-echo")
        await _wait(hass, lambda: not phone.calls)

        ami.event(
            Event="UserEvent",
            UserEvent="CAOutgoing",
            Uniqueid="test-local",
            Channel="PJSIP/ca-test",
            Number="2025550101",
        )
        await _wait(hass, lambda: "test-local" in phone.calls)
        reply = await caller.cmd(transfer, **ids)
        assert reply["error"]["code"] == "no_external_channel"
        ami.event(
            Event="BridgeEnter",
            Uniqueid="test-provider",
            Linkedid="test-local",
            Channel="PJSIP/siptrunk-test",
        )
        ami.event(Event="Newstate", Uniqueid="test-local", ChannelState="6")
        await _wait(hass, lambda: any(e["action"] == "answered" for e in events))
        assert phone.calls["test-local"].external_uid == "test-provider"
        for event, expected in (("Hold", "hold"), ("Unhold", "unhold")):
            ami.event(Event=event, Uniqueid="test-provider", Linkedid="test-local")
            await _wait(hass, lambda action=expected: events[-1]["action"] == action)
            assert phone.calls["test-local"].held is (event == "Hold")

        reply = await caller.cmd(transfer, **ids)
        assert reply["error"]["code"] == "transfer_failed"
        assert phone.calls["test-local"].transferring_to is None

        reject_redirect = False
        assert (await caller.cmd(transfer, **ids))["success"]
        reply = await caller.cmd(transfer, **ids)
        assert reply["error"]["code"] == "transfer_in_progress"
        ami.event(Event="Hangup", Uniqueid="test-local")
        ami.event(Event="Hangup", Uniqueid="test-provider")
        await _wait(hass, lambda: events[-1]["action"] == "ended")
        assert events[-1]["status"] == "answered"
        assert events[-1]["station_id"] == "test_target"
        assert not phone.calls
    finally:
        unsubscribe()
        await hass.config_entries.async_unload(env["entry"].entry_id)
        await ami.stop()


async def test_phone_websocket_contacts_and_transcript_when_call_is_missing(
    hass: HomeAssistant,
    hass_ws_client: Any,
) -> None:
    await _setup(hass, save_transcripts=True)
    card = await _card(hass_ws_client, "test_station", "Test Station")
    config = await card.cmd("chatassistant/phone/config")
    assert config["success"] and config["result"]["enabled"] is False
    assert "password" not in config["result"]
    contacts = await card.cmd("chatassistant/phone/contacts")
    assert contacts["success"] and contacts["result"]["contacts"] == []
    result = await card.cmd(
        "chatassistant/phone/transcript/save",
        station_id=card.station_id,
        number="2025550101",
        direction="in",
        started=1000,
        call_id="test-ended-call",
        lines=[{"sender": "Ich", "text": "Test transcript"}],
    )
    assert result["success"] is False
    assert result["error"]["code"] == "phone_call_not_found"


def test_telefon_addon_pjsip_conf_ca_hardening(tmp_path: Path) -> None:
    """Generated pjsip.conf for [ca] enforces bounded contacts and cleanup (#153)."""
    repo_root = Path(__file__).resolve().parents[2]
    run_sh = (repo_root / "addon/telefon/run.sh").read_text(encoding="utf-8")
    start_marker = "cat <<CONF\n[global]"
    end_marker = "} > $C/pjsip.conf"
    assert start_marker in run_sh and end_marker in run_sh

    sh_bin = shutil.which("sh")
    assert sh_bin is not None
    # Extract the pjsip.conf generation block and render it into tmp_path
    block_start = run_sh.index("{\ncat <<CONF\n[global]")
    block_end = run_sh.index(end_marker) + len(end_marker)
    snippet = run_sh[block_start:block_end]
    out_conf = tmp_path / "pjsip.conf"
    script = (
        f"C={tmp_path}\n"
        "SIP_PORT=5060\n"
        "SIP_PASSWORD=testpass\n"
        "LINE1_ENABLED=no\n"
        "LINE2_ENABLED=no\n"
        f"{snippet}\n"
    )
    subprocess.run([sh_bin, "-c", script], check=True)
    rendered = out_conf.read_text(encoding="utf-8")
    assert "[ca]\ntype = aor" in rendered
    assert "max_contacts = 5" in rendered
    assert "remove_existing = yes" in rendered
    assert "remove_unavailable = yes" in rendered
    assert "qualify_frequency = 0" in rendered
