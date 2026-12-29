"""Friends (other Home Assistants saved by invite code) in a real Home Assistant (v2.14.0)."""
from __future__ import annotations

import logging
from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_live_transcripts import DOMAIN, Card, _card

from custom_components.chatassistant.friends import decode_invite, encode_invite
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

SDP = {"type": "offer", "sdp": "v=0\r\n"}
KEY = "X-ChatAssistant-Key"
B_URL = "https://home-b.example"
C_URL = "https://home-c.example"


async def _setup(hass: HomeAssistant) -> None:
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={"ai_summary": False, "my_nabu_url": "https://home-a.example"},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def _other_user_card(hass: HomeAssistant, hass_ws_client: Any, token: str, station_id: str) -> Card:
    card = Card(await hass_ws_client(hass, token), station_id)
    assert (await card.cmd("chatassistant/register", station_id=station_id, name="Tablet"))["success"]
    assert (await card.cmd("chatassistant/subscribe_events", station_id=station_id))["success"]
    return card


def _station(card: Card, friend_station: str) -> dict[str, Any] | None:
    lists = card.of("stations_updated")
    stations = lists[-1]["stations"] if lists else []
    return next((s for s in stations if s["station_id"] == friend_station), None)


@pytest.mark.parametrize("external", [None, "https://home-a.example/"])
async def test_invite_qr(
    hass: HomeAssistant,
    hass_ws_client: Any,
    monkeypatch: pytest.MonkeyPatch,
    external: str | None,
) -> None:
    await _setup(hass)
    hass.config.external_url = external
    card = await _card(hass_ws_client, "st_a", "Tablet")
    monkeypatch.setattr("custom_components.chatassistant.ws.friends.invite_qr", str)
    response = await card.cmd("chatassistant/friends/invite", card_path="/dashboard/chat")
    result = response["result"]
    prefix = "https://home-a.example/dashboard/chat#ca_invite=" if external else ""
    assert result["qr"] == prefix + result["code"]


async def test_invite_personal_friend(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_client_no_auth: Any,
    hass_read_only_access_token: str,
    aioclient_mock: Any,
    caplog: pytest.LogCaptureFixture,
) -> None:
    aioclient_mock.post(f"{B_URL}/api/chatassistant/remote_signal", json={"status": "ok"})
    await _setup(hass)
    a = await _card(hass_ws_client, "st_a", "iPhone")
    b = await _other_user_card(hass, hass_ws_client, hass_read_only_access_token, "st_b")

    res = await a.cmd("chatassistant/friends/invite", shared=False)
    assert res["success"], res
    assert res["result"]["code"].startswith("CAF2.")
    assert len(res["result"]["pin"]) == 12
    invite = decode_invite(res["result"]["code"], pin=res["result"]["pin"])
    assert invite and invite["url"] == "https://home-a.example"
    assert res["result"]["qr"].startswith("data:image/svg+xml")

    http = await hass_client_no_auth()
    url = "/api/chatassistant/remote_signal"
    req = {"action": "friend_request", "token": invite["token"], "url": B_URL, "name": "Tom <b>"}
    resp = await http.post(url, json=req)
    assert resp.status == 200
    secret = (await resp.json())["secret"]
    assert len(secret) >= 32
    # one-time only
    assert (await http.post(url, json=req)).status == 401
    await hass.async_block_till_done()

    lst = await a.cmd("chatassistant/friends/list")
    friend = lst["result"]["friends"][0]
    assert friend["name"] == "Tom <b>" and not friend["shared"] and "secret" not in friend
    sid = friend["station_id"]
    await a.drain()
    await b.drain()
    assert a.of("friend_added") and not b.of("friend_added")
    assert _station(a, sid) is not None and _station(b, sid) is None
    assert (await b.cmd("chatassistant/friends/list"))["result"]["friends"] == []

    # signals need the friend's secret
    logger = "custom_components.chatassistant.views"
    caplog.clear()
    with caplog.at_level(logging.DEBUG, logger=logger):
        response = await http.post(url, json={"action": "ping"}, headers={KEY: "x" * 40})
    assert response.status == 401
    assert (
        logger,
        logging.DEBUG,
        "ChatAssistant remote signaling rejected: invalid shared secret",
    ) in caplog.record_tuples
    assert any(
        record.name == "homeassistant.components.http.ban"
        and record.levelno == logging.WARNING
        and "invalid authentication" in record.message
        for record in caplog.records
    )
    ping = await http.post(url, json={"action": "ping"}, headers={KEY: secret})
    assert ping.status == 200 and (await ping.json())["status"] == "ok"

    # a personal friend rings only its owner's devices
    offer = {"action": "call_offer", "caller_name": "Fake", "call_mode": "audio", "sdp": SDP, "session_id": "s1"}
    resp = await http.post(url, json=offer, headers={KEY: secret})
    assert (await resp.json())["status"] == "ringing"
    await a.drain()
    await b.drain()
    ring = a.of("incoming_call")[-1]
    assert ring["caller_id"] == sid and ring["caller_name"].startswith("Tom <b>"), ring
    assert not b.of("incoming_call")
    await http.post(url, json={"action": "call_end"}, headers={KEY: secret})
    await hass.async_block_till_done()

    # nobody else may call, rename or remove it
    bad = await b.cmd("chatassistant/call_offer", caller_id="st_b", target_id=sid, sdp=SDP, call_mode="audio")
    assert not bad["success"], bad
    assert (await b.cmd("chatassistant/friends/remove", friend_id=friend["friend_id"]))["error"]["code"] == "not_found"

    # rename, then share with the household
    assert (await a.cmd("chatassistant/friends/update", friend_id=friend["friend_id"], name="Tom"))["success"]
    assert (await a.cmd("chatassistant/friends/update", friend_id=friend["friend_id"], shared=True))["success"]
    await b.drain()
    assert _station(b, sid)["name"] == "Tom"
    # shared contacts: only administrators remove them
    assert (await b.cmd("chatassistant/friends/remove", friend_id=friend["friend_id"]))["error"]["code"] == "unauthorized"

    aioclient_mock.mock_calls.clear()
    assert (await a.cmd("chatassistant/friends/remove", friend_id=friend["friend_id"]))["success"]
    sent = [c for c in aioclient_mock.mock_calls if c[2] and c[2].get("action") == "friend_removed"]
    assert sent and sent[0][3][KEY] == secret
    assert (await a.cmd("chatassistant/friends/list"))["result"]["friends"] == []
    assert (await http.post(url, json={"action": "ping"}, headers={KEY: secret})).status == 401


async def test_accept_invite_and_call(
    hass: HomeAssistant, hass_ws_client: Any, hass_client_no_auth: Any, aioclient_mock: Any
) -> None:
    remote_secret = "s" * 43
    aioclient_mock.post(
        f"{C_URL}/api/chatassistant/remote_signal", json={"status": "ok", "secret": remote_secret}
    )
    await _setup(hass)
    a = await _card(hass_ws_client, "st_a", "iPhone")

    bad = await a.cmd("chatassistant/friends/accept", code="CAF1.kaputt-kaputt")
    assert bad["error"]["code"] == "invalid_code"
    own = encode_invite("https://home-a.example", "t" * 43, "Ich")
    assert (await a.cmd("chatassistant/friends/accept", code=own))["error"]["code"] == "own_code"

    code = encode_invite(C_URL, "t" * 43, "Oma")
    res = await a.cmd("chatassistant/friends/accept", code=code, shared=True)
    assert res["success"], res
    friend = res["result"]["friend"]
    assert friend["name"] == "Oma" and friend["shared"]
    req = next(c for c in aioclient_mock.mock_calls if c[2] and c[2].get("action") == "friend_request")
    assert req[2]["token"] == "t" * 43 and req[2]["url"] == "https://home-a.example"

    aioclient_mock.mock_calls.clear()
    call = await a.cmd("chatassistant/call_offer", caller_id="st_a", target_id=friend["station_id"], sdp=SDP, call_mode="video")
    assert call["success"], call
    await hass.async_block_till_done()
    sent = next(c for c in aioclient_mock.mock_calls if c[2] and c[2].get("action") == "call_offer")
    assert sent[3][KEY] == remote_secret and sent[2]["secret"] == remote_secret
    await a.cmd("chatassistant/call_end", station_id="st_a")
    await hass.async_block_till_done()

    # the friend ends the friendship from its side
    http = await hass_client_no_auth()
    resp = await http.post("/api/chatassistant/remote_signal", json={"action": "friend_removed"}, headers={KEY: remote_secret})
    assert resp.status == 200
    assert (await a.cmd("chatassistant/friends/list"))["result"]["friends"] == []


async def test_room_friends(
    hass: HomeAssistant, hass_ws_client: Any, hass_read_only_access_token: str, aioclient_mock: Any
) -> None:
    await _setup(hass)
    a = await _card(hass_ws_client, "st_a", "iPhone")
    b = await _other_user_card(hass, hass_ws_client, hass_read_only_access_token, "st_b")

    short = await a.cmd("chatassistant/friends/add_room", room_id="kurz", name="Kumpel")
    assert not short["success"]
    res = await a.cmd("chatassistant/friends/add_room", room_id="CA-abcd-efgh-jkmn", name="Kumpel")
    assert res["success"], res
    friend = res["result"]["friend"]
    assert friend["kind"] == "room" and friend["room_id"] == "ca-abcd-efgh-jkmn" and not friend["shared"]
    await a.drain()
    await b.drain()
    assert a.of("friends_changed")
    # room friends are no stations, and the code stays with its owner
    assert all(not s.get("friend_id") for s in a.of("stations_updated")[-1]["stations"])
    assert (await b.cmd("chatassistant/friends/list"))["result"]["friends"] == []
    # saving the same room again replaces it
    again = await a.cmd("chatassistant/friends/add_room", room_id="ca-abcd-efgh-jkmn", name="Max")
    lst = (await a.cmd("chatassistant/friends/list"))["result"]["friends"]
    assert [f["name"] for f in lst] == ["Max"], lst

    room = {"room_id": "ca-zzzz-yyyy-xxxx", "name": "Oma", "shared": True}
    denied = await b.cmd("chatassistant/friends/add_room", **room)
    assert denied["error"]["code"] == "unauthorized"
    shared = await a.cmd("chatassistant/friends/add_room", **room)
    assert shared["success"]
    assert {f["name"] for f in (await a.cmd("chatassistant/friends/list"))["result"]["friends"]} == {"Max", "Oma"}

    aioclient_mock.mock_calls.clear()
    assert (await a.cmd("chatassistant/friends/remove", friend_id=again["result"]["friend"]["friend_id"]))["success"]
    assert not aioclient_mock.mock_calls
    assert [f["name"] for f in (await a.cmd("chatassistant/friends/list"))["result"]["friends"]] == ["Oma"]


async def test_friend_origin_options(hass: HomeAssistant) -> None:
    """Remote options default to no grants and canonicalize individual origins."""
    from test_config_flow_coverage import _add_entry, _open_step

    entry = _add_entry(hass)
    form = await _open_step(hass, entry.entry_id, "remote")
    fields = {
        "own_addresses": {}, "room": {}, "cloudflare": {}, "turn": {}, "notify_bridges": {}
    }
    assert form["data_schema"](fields)["friend_origins"] == []
    submit = hass.config_entries.options.async_configure
    invalid = await submit(form["flow_id"], {**fields, "friend_origins": ["http://peer.home"]})
    assert invalid["errors"] == {"friend_origins": "invalid_friend_origin"}
    result = await submit(form["flow_id"], {
        **fields, "friend_origins": ["https://PEER.home:443/", "https://peer.home"]
    })
    assert result["data"]["friend_origins"] == ["https://peer.home"]


async def test_friend_options_admin_only(hass: HomeAssistant) -> None:
    from unittest.mock import MagicMock, patch

    from test_config_flow_coverage import _add_entry, _open_step

    from homeassistant.components.http.const import KEY_HASS_USER

    entry = _add_entry(hass)
    with patch("custom_components.chatassistant.config_flow.current_request") as request:
        request.get.return_value = {KEY_HASS_USER: MagicMock(is_admin=False)}
        result = await _open_step(hass, entry.entry_id, "remote")
    assert result["reason"] == "friend_admin_only"
    assert "friend_origins" not in entry.options
