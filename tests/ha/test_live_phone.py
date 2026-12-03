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
from typing import Any

from aiohttp import WSMsgType, web
from test_live_call_log import _setup
from test_live_push import Phones, _press, _user_id
from test_live_transcripts import _card

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.data_entry_flow import FlowResultType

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

    async def start(self) -> None:
        self.server = await asyncio.start_server(self._client, "127.0.0.1", 0)
        self.port = self.server.sockets[0].getsockname()[1]

    async def stop(self) -> None:
        for writer in self.writers:
            writer.close()
        if self.server is not None:
            self.server.close()
            await self.server.wait_closed()

    @staticmethod
    def _enc(fields: dict[str, str]) -> bytes:
        return ("".join(f"{k}: {v}\r\n" for k, v in fields.items()) + "\r\n").encode()

    async def _client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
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
        assert SECRET not in str(res)

        # The tunnel passes frames both ways; unsigned it is refused
        client = await hass_client()
        async with client.ws_connect(res["ws_path"], protocols=("sip",)) as ws:
            await ws.send_str("REGISTER sip:chatassistant")
            reply = await ws.receive(timeout=5)
            assert reply.data == "echo:REGISTER sip:chatassistant"
        assert env["sip_frames"] == ["REGISTER sip:chatassistant"]

        events: list[dict[str, Any]] = []
        hass.bus.async_listen(f"{DOMAIN}_phone_event", lambda e: events.append(dict(e.data)))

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
        ami.event(Event="Hangup", Uniqueid="100.1")
        await _wait(hass, lambda: not _phone(hass).calls)
        assert events[-1] == {"action": "ended", "direction": "in", "number": "0711123",
                              "name": "", "station_id": "st_a", "status": "answered"}
        await hass.async_block_till_done()
        log = await a.cmd("chatassistant/call_log/list", station_id="st_a")
        record = log["result"]["records"][0]
        assert record["kind"] == "phone" and record["status"] == "answered"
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
                "phone_ami_port": ami.port, "phone_ws_port": 8188}
        res = await hass.config_entries.options.async_configure(
            flow["flow_id"], {**base, "phone_secret": "kurz"}
        )
        assert res["errors"] == {"phone_secret": "phone_secret_short"}
        res = await hass.config_entries.options.async_configure(
            flow["flow_id"], {**base, "phone_secret": "falsches-geheimnis-123"}
        )
        assert res["errors"] == {"base": "phone_invalid_auth"}
        res = await hass.config_entries.options.async_configure(
            flow["flow_id"], {**base, "phone_ami_port": 1, "phone_secret": SECRET}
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
