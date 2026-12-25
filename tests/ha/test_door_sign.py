"""QR door sign: what strangers can and, above all, cannot do."""

from __future__ import annotations

from http import HTTPStatus
from pathlib import Path
from typing import Any

import pytest
from test_live_call_log import Clock, _setup
from test_live_transcripts import Card, _card

from custom_components.chatassistant import door_sign
from custom_components.chatassistant.door_sign import (
    DoorSign,
    private_sdp,
    voice_extension,
)
from homeassistant.core import HomeAssistant, callback

WEBM = b"\x1aE\xdf\xa3" + b"0" * 50
SDP = (
    "v=0\r\n"
    "o=- 1 2 IN IP4 192.0.2.10\r\n"
    "m=audio 5000 UDP/TLS/RTP/SAVPF 111\r\n"
    "c=IN IP4 10.0.0.5\r\n"
    "a=rtcp:5001 IN IP4 10.0.0.5\r\n"
    "a=candidate:1 1 udp 1 10.0.0.5 5000 typ host\r\n"
    "a=candidate:2 1 udp 1 fd00::5 5000 typ host\r\n"
    "a=candidate:3 1 udp 1 abc.local 5000 typ host\r\n"
    "a=candidate:4 1 udp 1 1.1.1.1 5000 typ srflx raddr 10.0.0.5 rport 5000\r\n"
    "a=candidate:5 1 udp 1 8.8.8.8 6000 typ relay raddr 1.1.1.1 rport 5000\r\n"
)


class Visitor:
    """The page of one visitor, without any account."""

    def __init__(self, client: Any, code: str) -> None:
        self.client, self.code, self.token = client, code, ""

    async def post(self, action: str, **data: Any) -> tuple[int, Any]:
        response = await self.client.post(
            f"/api/chatassistant/door/{self.code}/{action}",
            json=data, headers={"X-Visit": self.token},
        )
        body = await response.json() if response.content_type == "application/json" else None
        return response.status, body

    async def ring(self, media: str = "audio") -> int:
        status, body = await self.post("ring", media=media)
        if status == HTTPStatus.OK:
            self.token = body["visit"]
        return status

    async def state(self) -> str:
        return (await self.post("poll"))[1]["state"]


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    fake = Clock()
    for module in ("call_log", "door_sign"):
        monkeypatch.setattr(f"custom_components.chatassistant.{module}.time", fake)
    return fake


@pytest.fixture
async def signs(hass: HomeAssistant, clock: Clock) -> Any:
    entry = await _setup(hass)
    return entry.runtime_data.session_manager.door_signs


def _door(card: Card) -> list[dict[str, Any]]:
    """Everything about visits, without the comparison after connecting."""
    return [e for e in card.of("door_sign") if e["action"] != "sync"]


async def _sign(signs: Any, **data: Any) -> DoorSign:
    values = {"name": "Front door", "stations": [], "paused": False, **data}
    return await signs.async_save_sign(None, **values)


async def _until(visitor: Visitor, clock: Clock, seconds: int) -> list[str]:
    """States a page sees when it asks every ten seconds."""
    seen = []
    for _ in range(seconds // 10):
        seen.append(await visitor.state())
        clock.tick(10)
    return seen


async def test_off_wrong_and_paused_look_the_same(
    hass: HomeAssistant, hass_client_no_auth: Any, signs: Any
) -> None:
    client = await hass_client_no_auth()
    answers = []

    async def look(code: str) -> None:
        page = await client.get(f"/api/chatassistant/door/{code}")
        ring = await client.post(f"/api/chatassistant/door/{code}/ring", json={"media": "audio"})
        answers.append((page.status, await page.text(), ring.status, await ring.text()))

    await look("A" * 22)  # no sign at all: the default
    sign = await _sign(signs)
    await look("A" * 22)
    await signs.async_save_sign(sign.id, sign.name, [], True)
    await look(sign.code)
    assert set(answers) == {(404, "", 404, "")}
    assert not signs.visits


async def test_page_is_locked_down(
    hass: HomeAssistant, hass_client_no_auth: Any, signs: Any
) -> None:
    sign = await _sign(signs, name='<img src=x onerror=1> "A"')
    client = await hass_client_no_auth()
    response = await client.get(f"/api/chatassistant/door/{sign.code}")
    text = await response.text()
    policy = response.headers["Content-Security-Policy"]
    assert response.status == HTTPStatus.OK
    assert "<img" not in text and "{{" not in text and sign.code not in text
    assert "default-src 'none'" in policy and "frame-ancestors 'none'" in policy
    assert "unsafe" not in policy
    assert response.headers["X-Robots-Tag"].startswith("noindex")
    assert "Set-Cookie" not in response.headers


async def test_only_listed_actions_and_formats(
    hass: HomeAssistant, hass_client_no_auth: Any, signs: Any
) -> None:
    sign = await _sign(signs)
    client = await hass_client_no_auth()
    visitor = Visitor(client, sign.code)
    for action in ("unlock", "chat", "accept", "service"):
        assert (await visitor.post(action))[0] == HTTPStatus.NOT_FOUND
    assert (await visitor.post("ring", media="screen"))[0] == HTTPStatus.BAD_REQUEST
    assert (await visitor.post("poll"))[0] == HTTPStatus.NOT_FOUND
    url = f"/api/chatassistant/door/{sign.code}/ring"
    # A form on another website could send this without asking the browser
    plain = await client.post(url, data='{"media":"audio"}', headers={"Content-Type": "text/plain"})
    assert plain.status == HTTPStatus.BAD_REQUEST
    for body in ("[]", "{", "[" * 50_000):
        response = await client.post(url, data=body, headers={"Content-Type": "application/json"})
        assert response.status == HTTPStatus.BAD_REQUEST
    big = await client.post(url, data="x" * 70_000, headers={"Content-Type": "application/json"})
    assert big.status == HTTPStatus.REQUEST_ENTITY_TOO_LARGE
    assert not signs.visits


@pytest.mark.parametrize("case", ["nobody", "dnd", "quiet", "declined", "ignored", "busy"])
async def test_visitor_cannot_tell_why_nobody_answers(
    hass: HomeAssistant, hass_ws_client: Any, hass_client_no_auth: Any,
    signs: Any, clock: Clock, case: str,
) -> None:
    """Every reason shows the full ringing time and the same answers."""
    manager = signs._manager
    sign = await _sign(signs)
    client = await hass_client_no_auth()
    card = None
    if case != "nobody":
        card = await _card(hass_ws_client, "tablet", "Tablet")
    if case == "dnd":
        manager.set_station_dnd("tablet", True)
    if case == "quiet":
        manager.set_station_quiet("tablet", "1h")
    if case == "busy":
        assert await Visitor(client, sign.code).ring() == HTTPStatus.OK
    visitor = Visitor(client, sign.code)
    assert await visitor.ring() == HTTPStatus.OK
    await hass.async_block_till_done()
    if card and case == "declined":
        await card.drain()
        visit_id = _door(card)[0]["visit_id"]
        await card.cmd(
            "chatassistant/door_sign/call", station_id="tablet", visit_id=visit_id, action="end"
        )
    assert await _until(visitor, clock, 60) == ["ringing"] * 6
    assert await visitor.post("poll") == (200, {"state": "unavailable"})
    if card:
        await card.drain()
        rings = [e for e in _door(card) if e["action"] == "ringing"]
        assert len(rings) == (0 if case == "dnd" else 1)


async def test_answered_call(
    hass: HomeAssistant, hass_ws_client: Any, hass_client_no_auth: Any,
    signs: Any, clock: Clock, monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = signs._manager
    monkeypatch.setattr(
        manager, "get_ice_servers",
        lambda *_a, **_k: [{"urls": "turn:turn.example:3478?transport=udp", "username": "u", "credential": "secret"}],
    )
    fired: list[Any] = []
    hass.bus.async_listen(
        "chatassistant_door_sign_event", callback(lambda e: fired.append(e.data))
    )
    first = await _card(hass_ws_client, "first", "First")
    second = await _card(hass_ws_client, "second", "Second")
    sign = await _sign(signs)
    visitor = Visitor(await hass_client_no_auth(), sign.code)
    await visitor.ring("video")
    await first.drain()
    visit_id = _door(first)[0]["visit_id"]

    async def call(card: Card, action: str, **data: Any) -> dict[str, Any]:
        return await card.cmd(
            "chatassistant/door_sign/call", station_id=card.station_id,
            visit_id=visit_id, action=action, **data,
        )

    accepted = await call(first, "accept")
    assert accepted["result"]["relay_only"] is True
    assert (await call(second, "accept"))["error"]["code"] == "gone"
    assert await visitor.state() == "ringing"
    assert (await call(second, "offer", sdp=SDP))["error"]["code"] == "gone"
    # Busy for everybody else while it talks to the visitor
    assert manager.get_station("first").status == "connected"
    busy = await second.cmd(
        "chatassistant/call_offer", caller_id="second", target_id="first", sdp=SDP
    )
    assert not busy["success"]
    assert (await call(first, "offer", sdp=SDP))["success"]
    _status, offered = await visitor.post("poll")
    assert offered["state"] == "offered"
    assert offered["stun"] == ["stun:turn.example:3478"]
    assert "secret" not in str(offered) and "10.0.0.5" not in str(offered)
    assert "typ relay" in offered["sdp"] and "1.1.1.1" not in offered["sdp"]
    assert (await visitor.post("answer", sdp="v=0 answer"))[0] == HTTPStatus.OK
    assert (await visitor.post("answer", sdp="v=0 again"))[0] == HTTPStatus.CONFLICT
    await first.drain()
    await second.drain()
    assert _door(first)[-1]["sdp"] == "v=0 answer"
    assert _door(second)[-1]["action"] == "claimed"
    clock.tick(5)
    await call(first, "end")
    assert await visitor.state() == "ended"
    assert manager.get_station("first").status == "idle"
    record = manager.call_log.records(None, None, False)[0]
    assert (record["kind"], record["status"], record["talk_s"]) == ("door_sign", "answered", 5)
    # Nothing a door opener could hang on to, no code and no address
    await hass.async_block_till_done()
    assert [data["action"] for data in fired] == ["ring", "answered"]
    assert all(set(data) == {"action", "sign_id", "sign_name"} for data in fired)
    events = str(first.events + second.events + fired) + str(record)
    assert "unlock" not in events and sign.code not in events and "127.0.0.1" not in events


async def test_no_relay_address_ends_instead_of_leaking(
    hass: HomeAssistant, hass_ws_client: Any, hass_client_no_auth: Any,
    signs: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        signs._manager, "get_ice_servers", lambda *_a, **_k: [{"urls": ["turns:turn.example"]}]
    )
    await _card(hass_ws_client, "tablet", "Tablet")
    sign = await _sign(signs)
    visitor = Visitor(await hass_client_no_auth(), sign.code)
    await visitor.ring()
    await hass.async_block_till_done()
    visit = next(iter(signs.visits.values()))
    assert signs.accept("tablet", visit.id)
    assert signs.offer("tablet", visit.id, SDP.split("a=candidate:5")[0]) == "relay_unreachable"
    assert visit.offer is None
    assert await visitor.post("poll") == (200, {"state": "ended"})


def test_private_sdp() -> None:
    open_sdp = private_sdp(SDP, False)
    assert open_sdp is not None
    for hidden in ("10.0.0.5", "fd00::5", "192.0.2.10", " 5000 UDP"):
        assert hidden not in open_sdp
    assert "abc.local" in open_sdp and "1.1.1.1" in open_sdp


async def test_limits_warn_the_house_once(
    hass: HomeAssistant, hass_client_no_auth: Any, signs: Any, clock: Clock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    shown: list[str] = []
    monkeypatch.setattr(
        door_sign.persistent_notification, "async_create",
        lambda _hass, message, *_a: shown.append(message),
    )
    sign = await _sign(signs)
    # Addresses behind a proxy are not counted, public ones are
    for _ in range(3):
        signs.ring(sign, "audio", "8.8.8.8")
    with pytest.raises(door_sign.LimitReached):
        signs.ring(sign, "audio", "8.8.8.8")
    assert not shown
    visitor = Visitor(await hass_client_no_auth(), sign.code)
    assert [await visitor.ring() for _ in range(9)] == [200] * 7 + [429] * 2
    assert len(shown) == 1 and "Front door" in shown[0]
    clock.tick(3601)
    assert await visitor.ring() == HTTPStatus.OK


async def test_ipv6_visitors_count_per_network(signs: Any) -> None:
    sign = await _sign(signs)
    for host in range(3):
        signs.ring(sign, "audio", f"2606:4700:1:2::{host + 1}")
    with pytest.raises(door_sign.LimitReached):
        signs.ring(sign, "audio", "2606:4700:1:2::99")
    signs.ring(sign, "audio", "2606:4700:1:3::1")


async def test_messages(
    hass: HomeAssistant, hass_ws_client: Any, hass_client_no_auth: Any,
    hass_client: Any, signs: Any, clock: Clock, hass_read_only_access_token: str,
) -> None:
    client = await hass_client_no_auth()
    sign = await _sign(signs)
    visitor = Visitor(client, sign.code)
    await visitor.ring()
    # Not while it still rings
    assert (await visitor.post("text", text="Hi"))[0] == HTTPStatus.TOO_MANY_REQUESTS
    await _until(visitor, clock, 60)
    assert await visitor.state() == "unavailable"
    assert (await visitor.post("text", text="x" * 501))[0] == HTTPStatus.REQUEST_ENTITY_TOO_LARGE
    assert (await visitor.post("text", text=" \n "))[0] == HTTPStatus.BAD_REQUEST
    assert (await visitor.post("text", text="<b>Parcel</b>\nnext door"))[0] == HTTPStatus.OK
    assert (await visitor.post("text", text="again"))[0] == HTTPStatus.TOO_MANY_REQUESTS

    second = Visitor(client, sign.code)
    await second.ring()
    await _until(second, clock, 60)
    await second.state()
    url = f"/api/chatassistant/door/{sign.code}/voice"
    headers = {"X-Visit": second.token, "Content-Type": "audio/webm;codecs=opus"}
    bad = await client.post(url, data=b"<html>", headers=headers)
    assert bad.status == HTTPStatus.BAD_REQUEST
    good = await client.post(url, data=WEBM, headers=headers)
    assert good.status == HTTPStatus.OK

    admin = await _card(hass_ws_client, "tablet", "Tablet")
    messages = (await admin.cmd("chatassistant/door_sign/messages"))["result"]["messages"]
    assert [m["text"] for m in messages] == ["", "‹b›Parcel‹/b› next door"]
    voice_url = f"/api/chatassistant/door_message/{messages[0]['id']}"
    assert (await client.get(voice_url)).status == HTTPStatus.UNAUTHORIZED
    signed_in = await hass_client()
    played = await signed_in.get(voice_url)
    assert await played.read() == WEBM and played.headers["Content-Type"] == "audio/webm"
    assert "sandbox" in played.headers["Content-Security-Policy"]
    path = signs.voice_path(messages[0]["id"])
    assert isinstance(path, Path) and path.is_file()

    guest = Card(await hass_ws_client(access_token=hass_read_only_access_token), "guest")
    assert (await guest.cmd("chatassistant/door_sign/messages"))["success"]
    denied = await guest.cmd("chatassistant/door_sign/messages", delete=True)
    assert denied["error"]["code"] == "unauthorized"
    left = await admin.cmd("chatassistant/door_sign/messages", delete=True)
    assert left["result"]["messages"] == [] and not path.exists()


async def test_messages_follow_call_log_retention(signs: Any, clock: Clock) -> None:
    signs.messages = [door_sign.DoorMessage("m", "s", "Door", clock.now, "Hi")]
    signs._manager.call_log.retention_days = 7
    clock.tick(6 * 86400)
    await signs.async_prune()
    assert signs.messages
    clock.tick(2 * 86400)
    await signs.async_prune()
    assert not signs.messages


async def test_new_code_ends_calls_and_old_signs(
    hass: HomeAssistant, hass_client_no_auth: Any, signs: Any
) -> None:
    sign = await _sign(signs)
    old = sign.code
    visitor = Visitor(await hass_client_no_auth(), old)
    await visitor.ring()
    await signs.async_rotate(sign.id)
    assert sign.code != old and len(sign.code) == 22
    assert (await visitor.post("poll"))[0] == HTTPStatus.NOT_FOUND
    assert signs.by_code(old) is None and signs.by_code(sign.code) is sign
    assert not signs.visits


async def test_closed_page_and_long_calls_end(
    hass: HomeAssistant, hass_ws_client: Any, hass_client_no_auth: Any, signs: Any, clock: Clock
) -> None:
    await _card(hass_ws_client, "tablet", "Tablet")
    sign = await _sign(signs)
    visitor = Visitor(await hass_client_no_auth(), sign.code)
    await visitor.ring()
    await hass.async_block_till_done()
    visit = next(iter(signs.visits.values()))
    clock.tick(16)
    visit.timer()
    signs._watch(visit, None)
    assert visit.state == door_sign.ENDED and visit.timer is None

    await visitor.ring()
    await hass.async_block_till_done()
    visit = list(signs.visits.values())[-1]
    assert signs.accept("tablet", visit.id)
    assert signs.offer("tablet", visit.id, SDP) is None
    assert (await visitor.post("answer", sdp="v=0"))[0] == HTTPStatus.OK
    assert set(await _until(visitor, clock, 600)) == {"talking"}
    assert await visitor.state() == "ended"


@pytest.mark.parametrize("back", ["resumed", "reloaded", "never"])
async def test_station_lost_during_the_call(
    hass: HomeAssistant, hass_ws_client: Any, hass_client_no_auth: Any,
    signs: Any, clock: Clock, back: str,
) -> None:
    """A short interruption changes nothing, a lost station frees the door."""
    house = await _card(hass_ws_client, "tablet", "Tablet")
    sign = await _sign(signs)
    client = await hass_client_no_auth()
    visitor = Visitor(client, sign.code)
    await visitor.ring()
    await hass.async_block_till_done()
    visit = next(iter(signs.visits.values()))
    assert signs.accept("tablet", visit.id)
    assert signs.offer("tablet", visit.id, SDP) is None
    assert (await visitor.post("answer", sdp="v=0"))[0] == HTTPStatus.OK

    await house.ws.close()
    await hass.async_block_till_done()
    assert signs._manager.get_station("tablet") is None
    clock.tick(20)
    assert await visitor.state() == "talking"
    if back != "never":
        other = Card(await hass_ws_client(), "tablet")
        registered = await other.cmd(
            "chatassistant/register", station_id="tablet", name="Tablet",
            resume=back == "resumed",
        )
        assert registered["success"]
    clock.tick(20)
    assert await visitor.state() == ("talking" if back == "resumed" else "ended")
    if back != "never":
        # Busy for others exactly as long as it talks
        busy = signs._manager.get_station("tablet").status == "connected"
        assert busy is (back == "resumed")
    second = Visitor(client, sign.code)
    await second.ring()
    await hass.async_block_till_done()
    assert list(signs.visits.values())[-1].silent is (back == "resumed")


async def test_settings_are_for_admins(
    hass: HomeAssistant, hass_ws_client: Any, signs: Any, hass_read_only_access_token: str
) -> None:
    admin = Card(await hass_ws_client(), "admin")
    save = {"name": "Door"}
    assert (await admin.cmd("chatassistant/door_sign/save", **save))["error"]["code"] == "not_accepted"
    sign = (await admin.cmd("chatassistant/door_sign/save", accept_public=True, **save))["result"]
    assert sign["path"].startswith("/api/chatassistant/door/") and "code" not in sign
    listed = (await admin.cmd("chatassistant/door_sign/list"))["result"]["signs"]
    assert listed == [sign] and sign["url"] == "" and sign["qr"] is None
    signs._manager.my_nabu_url = "https://home.example/"
    listed = (await admin.cmd("chatassistant/door_sign/list"))["result"]["signs"][0]
    assert listed["url"] == f"https://home.example{sign['path']}"
    assert listed["qr"].startswith("data:image/svg")
    empty = await admin.cmd("chatassistant/door_sign/save", accept_public=True, name=" ")
    assert empty["error"]["code"] == "door_sign_name"
    for number in range(4):
        await admin.cmd("chatassistant/door_sign/save", accept_public=True, name=f"{number}")
    full = await admin.cmd("chatassistant/door_sign/save", accept_public=True, name="6")
    assert full["error"]["code"] == "door_sign_too_many"
    changed = await admin.cmd(
        "chatassistant/door_sign/change", sign_id=sign["id"], action="new_code"
    )
    assert changed["result"]["path"] != sign["path"]
    guest = Card(await hass_ws_client(access_token=hass_read_only_access_token), "guest")
    for command, data in (
        ("list", {}), ("save", save), ("change", {"sign_id": sign["id"], "action": "delete"}),
    ):
        answer = await guest.cmd(f"chatassistant/door_sign/{command}", **data)
        assert answer["error"]["code"] == "unauthorized"
    gone = await admin.cmd("chatassistant/door_sign/change", sign_id=sign["id"], action="delete")
    assert gone["success"] and sign["id"] not in signs.signs


async def test_signs_survive_a_reload(hass: HomeAssistant, signs: Any) -> None:
    sign = await _sign(signs)
    entry = hass.config_entries.async_entries("chatassistant")[0]
    await hass.config_entries.async_unload(entry.entry_id)
    assert signs.by_code(sign.code) is None
    await hass.config_entries.async_setup(entry.entry_id)
    again = entry.runtime_data.session_manager.door_signs.by_code(sign.code)
    assert again is not None and again.name == "Front door"


async def test_push_only_opens_the_card(
    hass: HomeAssistant, hass_client_no_auth: Any, signs: Any, clock: Clock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from custom_components.chatassistant import push as push_module

    phone = push_module.PhoneTarget(service="mobile_app_a", name="A", user_id="u", android=True)
    monkeypatch.setattr(push_module, "phone_targets", lambda _hass: [phone])
    push = signs._manager.push
    push.targets = ["mobile_app_a"]
    sent: list[dict[str, Any]] = []
    monkeypatch.setattr(push, "_call_notify", lambda _service, data: sent.append(data))
    sign = await _sign(signs)
    visitor = Visitor(await hass_client_no_auth(), sign.code)
    await visitor.ring()
    await hass.async_block_till_done()
    assert sent[0]["title"] == "🔔 Front door" and sent[0]["data"]["actions"] == []
    await _until(visitor, clock, 60)
    await visitor.state()
    assert sent[-1]["message"] == "clear_notification"
    await visitor.post("text", text="clear_notification")
    assert sent[-1]["message"] == "„clear_notification“"
    signs._manager.anonymize_notifications = True
    push.door_sign_message("Front door", "secret")
    assert "secret" not in str(sent[-1]) and "Front door" not in str(sent[-1])


def test_voice_content_must_match() -> None:
    assert voice_extension(WEBM, "audio/webm") == "weba"
    assert voice_extension(b"OggS1234", "audio/ogg; codecs=opus") == "ogg"
    assert voice_extension(b"\0\0\0\x20ftypM4A ", "audio/mp4") == "m4a"
    assert voice_extension(WEBM, "audio/mp4") is None
    assert voice_extension(WEBM, "text/html") is None




@pytest.mark.parametrize("bad", ["v=0\ud800", "v=0\0", "v=0\u00e4", "v=0\x7f", "x=0"])
async def test_visitor_answer_is_plain_ascii(
    hass: HomeAssistant, hass_ws_client: Any, hass_client_no_auth: Any,
    signs: Any, caplog: pytest.LogCaptureFixture, bad: str,
) -> None:
    """Anything else could break the message to the station."""
    card = await _card(hass_ws_client, "tablet", "Tablet")
    sign = await _sign(signs)
    visitor = Visitor(await hass_client_no_auth(), sign.code)
    await visitor.ring()
    await hass.async_block_till_done()
    visit = next(iter(signs.visits.values()))
    signs.accept("tablet", visit.id)
    signs.offer("tablet", visit.id, SDP)
    caplog.clear()
    assert (await visitor.post("answer", sdp=bad))[0] == HTTPStatus.BAD_REQUEST
    assert visit.state == door_sign.OFFERED
    assert (await visitor.post("answer", sdp="v=0\r\ns=-\r\n"))[0] == HTTPStatus.OK
    await card.drain()
    assert _door(card)[-1]["sdp"] == "v=0\r\ns=-\r\n"
    assert not [r for r in caplog.records if r.levelname == "ERROR"]


async def test_odd_storage_does_not_stop_the_integration(
    hass: HomeAssistant, hass_storage: dict[str, Any], clock: Clock
) -> None:
    """Going back from a later version, or a damaged file."""
    good = {
        "id": "a", "name": "Door", "code": "A" * 22, "paused": False,
        "stations": [], "created": 1, "later": {"x": 1},
    }
    note = {"id": "m", "sign_id": "a", "sign_name": "Door", "created": clock.now, "text": "Hi"}
    hass_storage["chatassistant.door_signs"] = {
        "version": 1, "minor_version": 1, "key": "chatassistant.door_signs",
        "data": {
            "signs": [good, {"id": "b"}, "x", None, {**good, "id": "c", "code": None}],
            "messages": [{**note, "later": 1}, {**note, "created": "x"}, 5],
        },
    }
    entry = await _setup(hass)
    signs = entry.runtime_data.session_manager.door_signs
    assert list(signs.signs) == ["a"] and signs.by_code("A" * 22)
    assert [m.text for m in signs.messages] == ["Hi"]


async def test_card_opened_after_the_ring_still_rings(
    hass: HomeAssistant, hass_ws_client: Any, hass_client_no_auth: Any, signs: Any
) -> None:
    """The push opens the card, the card then has to show the visitor."""
    sign = await _sign(signs, stations=["phone"])
    visitor = Visitor(await hass_client_no_auth(), sign.code)
    await visitor.ring()
    await hass.async_block_till_done()
    other = await _card(hass_ws_client, "tablet", "Tablet")
    phone = await _card(hass_ws_client, "phone", "Phone")
    await other.drain()
    await phone.drain()
    assert not _door(other)
    ring = _door(phone)[0]
    assert ring["action"] == "ringing"
    # The card stops by itself together with the server.
    assert 0 < ring["seconds"] <= door_sign.RING_S
    accepted = await phone.cmd(
        "chatassistant/door_sign/call", station_id="phone",
        visit_id=ring["visit_id"], action="accept",
    )
    assert accepted["success"]


async def test_back_online_the_card_learns_which_visits_still_ring(
    hass: HomeAssistant, hass_ws_client: Any, hass_client_no_auth: Any, clock: Clock, signs: Any
) -> None:
    """A ring whose end got lost must not go on for ever."""
    sign = await _sign(signs)
    card = await _card(hass_ws_client, "tablet", "Tablet")
    visitor = Visitor(await hass_client_no_auth(), sign.code)
    await visitor.ring()
    await hass.async_block_till_done()
    await card.drain()
    visit_id = _door(card)[0]["visit_id"]

    async def known() -> list[str]:
        again = await _card(hass_ws_client, "tablet", "Tablet")
        await again.drain()
        (sync,) = [e for e in again.of("door_sign") if e["action"] == "sync"]
        # The comparison comes first, a ring that goes on follows.
        assert again.of("door_sign")[0] is sync
        return list(sync["visits"])

    assert await known() == [visit_id]
    signs.decline("tablet", visit_id)
    assert await known() == []
