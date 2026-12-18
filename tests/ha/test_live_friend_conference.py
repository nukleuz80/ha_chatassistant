"""Friends from other homes as guests in the house conference (v2.17.0)."""
from __future__ import annotations

from typing import Any

import pytest
from test_live_friends import KEY, _setup
from test_live_transcripts import DOMAIN, _card

from homeassistant.core import HomeAssistant

SDP = {"type": "offer", "sdp": "v=0\r\n"}
URL = "/api/chatassistant/remote_signal"
B_URL = "https://home-b.example"
C_URL = "https://home-c.example"
H_URL = "https://home-h.example"


def _sent(aioclient_mock: Any, action: str, url: str | None = None) -> list[dict[str, Any]]:
    return [
        c[2]
        for c in aioclient_mock.mock_calls
        if c[2] and c[2].get("action") == action and (url is None or str(c[1]).startswith(url))
    ]


def _friend(hass: HomeAssistant, name: str, url: str, secret: str) -> Any:
    manager = hass.data[DOMAIN]["session_manager"]
    friend = manager.friends.add(name, url, secret, None)
    manager.sync_friend_stations()
    return friend


@pytest.mark.parametrize("departure", ["conf_leave", "remove_friend"])
async def test_host_with_two_guests(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_client_no_auth: Any,
    aioclient_mock: Any,
    departure: str,
) -> None:
    aioclient_mock.post(f"{B_URL}{URL}", json={"status": "ok"})
    aioclient_mock.post(f"{C_URL}{URL}", json={"status": "ok"})
    await _setup(hass)
    fb = _friend(hass, "Tom", B_URL, "b" * 43)
    fc = _friend(hass, "Oma", C_URL, "c" * 43)
    a = await _card(hass_ws_client, "st_a", "iPhone")
    x = await _card(hass_ws_client, "st_x", "Tablet")
    http = await hass_client_no_auth()
    hb, hc = {KEY: "b" * 43}, {KEY: "c" * 43}

    # only from inside a conference
    bad = await x.cmd("chatassistant/conference/invite_friend", station_id="st_x", friend_id=fb.friend_id)
    assert bad["error"]["code"] == "not_in_conference"
    assert (await a.cmd("chatassistant/conference_join", station_id="st_a"))["success"]
    res = await a.cmd("chatassistant/conference/invite_friend", station_id="st_a", friend_id=fb.friend_id)
    assert res["success"], res
    assert _sent(aioclient_mock, "conf_invite", B_URL)[0]["inviter_name"].startswith("iPhone")

    # a friend without an invite cannot join
    resp = await http.post(URL, json={"action": "conf_join", "from": "c1"}, headers=hc)
    assert (await resp.json())["status"] == "expired"
    resp = await http.post(URL, json={"action": "conf_join", "from": "b1", "from_name": "Laptop"}, headers=hb)
    joined = await resp.json()
    assert joined["status"] == "ok" and [p["peer_id"] for p in joined["peers"]] == ["st_a"]
    vid_b = f"{fb.station_id}~b1"
    await a.drain()
    assert a.of("conference_peer_joined")[-1]["peer_id"] == vid_b
    assert a.of("conference_peer_joined")[-1]["peer_name"] == "Laptop (Tom)"

    # offer from the guest, answer and ICE back through Home Assistant
    offer = {"action": "conf_signal", "kind": "offer", "from": "b1", "to": "st_a", "sdp": SDP}
    assert (await (await http.post(URL, json=offer, headers=hb)).json())["status"] == "ok"
    await a.drain()
    ring = a.of("incoming_call")[-1]
    assert ring["caller_id"] == vid_b and ring["is_conference"]
    aioclient_mock.mock_calls.clear()
    ans = await a.cmd("chatassistant/call_answer", callee_id="st_a", target_id=vid_b, accepted_mode="video", sdp=SDP)
    assert ans["success"], ans
    ice = await a.cmd("chatassistant/ice_candidate", sender_id="st_a", target_id=vid_b, candidate={"candidate": "x"})
    assert ice["success"]
    await hass.async_block_till_done()
    sig = _sent(aioclient_mock, "conf_signal", B_URL)
    assert [(s["kind"], s["from"], s["to"]) for s in sig] == [("answer", "st_a", "b1"), ("ice", "st_a", "b1")]

    # ICE restart after a network switch, both ways (v2.59.0)
    renego = {**offer, "kind": "renego"}
    assert (await (await http.post(URL, json=renego, headers=hb)).json())["status"] == "ok"
    await a.drain()
    assert a.of("renegotiate")[-1] == {"event_type": "renegotiate", "sender_id": vid_b, "sdp": SDP}
    aioclient_mock.mock_calls.clear()
    back = await a.cmd("chatassistant/renegotiate", sender_id="st_a", target_id=vid_b, sdp={**SDP, "type": "answer"})
    assert back["result"]["success"] is True
    await hass.async_block_till_done()
    assert [(s["kind"], s["sdp"]["type"]) for s in _sent(aioclient_mock, "conf_signal", B_URL)] == [("renego", "answer")]
    stranger = await x.cmd("chatassistant/renegotiate", sender_id="st_x", target_id=vid_b, sdp=SDP)
    assert stranger["result"]["success"] is False

    huge = {**offer, "sdp": {"type": "offer", "sdp": "a" * 40000}}
    assert (await (await http.post(URL, json=huge, headers=hb)).json())["status"] == "invalid"
    # another friend cannot talk to the conference, nor pose as the guest
    offer_c = {**offer, "from": "b1"}
    assert (await (await http.post(URL, json=offer_c, headers=hc)).json())["status"] == "unknown_peer"
    # a device outside the conference is not reachable
    assert (await (await http.post(URL, json={**offer, "to": "st_x"}, headers=hb)).json())["status"] == "unknown_peer"
    # nor may a local device outside the conference send to the guest
    off = await x.cmd("chatassistant/call_offer", caller_id="st_x", target_id=vid_b, sdp=SDP, call_mode="video")
    assert not off["success"]

    # a later local joiner calls the guest too
    join_x = await x.cmd("chatassistant/conference_join", station_id="st_x")
    assert {p["peer_id"] for p in join_x["result"]["peers"]} == {"st_a", vid_b}

    # second friend: sees the first guest under an alias, the host relays between them
    assert (await a.cmd("chatassistant/conference/invite_friend", station_id="st_a", friend_id=fc.friend_id))["success"]
    again = await a.cmd("chatassistant/conference/invite_friend", station_id="st_a", friend_id=fb.friend_id)
    assert again["error"]["code"] == "already_in_conference"
    resp = await http.post(
        URL,
        json={"action": "conf_join", "from": "c1", "from_name": C_URL},
        headers=hc,
    )
    joined_c = await resp.json()
    alias_b = f"g-{fb.friend_id}-b1"
    assert {p["peer_id"] for p in joined_c["peers"]} == {"st_a", "st_x"}
    assert [g["peer_id"] for g in joined_c["guests"]] == [alias_b]
    await a.drain()
    assert a.of("conference_peer_joined")[-1]["peer_name"] == "Oma"
    aioclient_mock.mock_calls.clear()
    relay = {"action": "conf_signal", "kind": "offer", "from": "c1", "to": alias_b, "sdp": SDP}
    assert (await (await http.post(URL, json=relay, headers=hc)).json())["status"] == "ok"
    await hass.async_block_till_done()
    passed = _sent(aioclient_mock, "conf_signal", B_URL)[0]
    assert passed["from"] == f"g-{fc.friend_id}-c1" and passed["to"] == "b1" and passed["sdp"] == SDP

    # chat and subtitles (v2.18.0): local -> both guests, guest -> locals and the other guest
    aioclient_mock.mock_calls.clear()
    chat = await a.cmd("chatassistant/chat_message", sender_id="st_a", target_id="conf", text="Hallo zusammen", timestamp=1.0)
    assert chat["success"], chat
    await a.cmd("chatassistant/transcription", sender_id="st_a", target_id="conf", text="noch nicht", is_final=False)
    await a.cmd("chatassistant/transcription", sender_id="st_a", target_id="conf", text="Fertiger Satz", is_final=True)
    await hass.async_block_till_done()
    assert {c["to"] for c in _sent(aioclient_mock, "conf_chat")} == {"b1", "c1"}
    assert [c["text"] for c in _sent(aioclient_mock, "conf_tx", B_URL)] == ["Fertiger Satz"]
    aioclient_mock.mock_calls.clear()
    line = {"action": "conf_tx", "from": "b1", "from_name": "egal", "text": "Grüße aus B"}
    assert (await (await http.post(URL, json=line, headers=hb)).json())["status"] == "ok"
    msg = {"action": "conf_chat", "from": "b1", "text": "Bild kommt", "timestamp": 5}
    assert (await (await http.post(URL, json=msg, headers=hb)).json())["status"] == "ok"
    # a friend that is not a guest gets nothing through
    assert (await (await http.post(URL, json={**msg, "from": "zz"}, headers=hb)).json())["status"] == "unknown_peer"
    await hass.async_block_till_done()
    await x.drain()
    tx = x.of("transcription")[-1]
    assert tx["sender_id"] == vid_b and tx["sender_name"] == "Laptop (Tom)" and tx["text"] == "Grüße aus B"
    assert x.of("chat_message")[-1]["text"] == "Bild kommt"
    fwd = _sent(aioclient_mock, "conf_chat", C_URL)[0]
    assert fwd["from"] == alias_b and fwd["to"] == "c1"
    lines = hass.data[DOMAIN]["session_manager"]._session_transcripts["conf:hauskonferenz"]
    assert any(e["sender"] == "Laptop (Tom)" and e["text"] == "Grüße aus B" for e in lines)

    # the first guest leaves: locals and the other guest hear about it
    aioclient_mock.mock_calls.clear()
    if departure == "conf_leave":
        resp = await http.post(
            URL, json={"action": "conf_leave", "from": "b1"}, headers=hb
        )
        assert (await resp.json())["status"] == "ok"
    else:
        removed = await a.cmd("chatassistant/friends/remove", friend_id=fb.friend_id)
        assert removed["success"], removed
    await hass.async_block_till_done()
    await a.drain()
    assert a.of("conference_peer_left")[-1]["peer_id"] == vid_b
    assert _sent(aioclient_mock, "conf_peer_left", C_URL)[0]["peer"] == alias_b

    # Only C receives new conference messages, on its own endpoint.
    aioclient_mock.mock_calls.clear()
    await a.cmd(
        "chatassistant/chat_message",
        sender_id="st_a",
        target_id="conf",
        text="Noch da?",
        timestamp=6.0,
    )
    await a.cmd(
        "chatassistant/transcription",
        sender_id="st_a",
        target_id="conf",
        text="Weiter geht es",
        is_final=True,
    )
    await hass.async_block_till_done()
    for action, text in (("conf_chat", "Noch da?"), ("conf_tx", "Weiter geht es")):
        sent = _sent(aioclient_mock, action)
        assert [(m["to"], m["text"]) for m in sent] == [("c1", text)]
        assert sent == _sent(aioclient_mock, action, C_URL)

    # Late offers to local peers and C's alias, chat and subtitles all stop here.
    for card in (a, x):
        await card.drain()
        card.events.clear()
    aioclient_mock.mock_calls.clear()
    alias_c = f"g-{fc.friend_id}-c1"
    late_offers = (offer, {**offer, "to": "st_x"}, {**offer, "to": alias_c})
    for payload in (*late_offers, msg, line):
        resp = await http.post(URL, json=payload, headers=hb)
        if departure == "conf_leave":
            assert (await resp.json())["status"] == "unknown_peer"
        else:
            assert resp.status == 401
    await hass.async_block_till_done()
    for card in (a, x):
        await card.drain()
        for event in ("incoming_call", "chat_message", "transcription"):
            assert not card.of(event)
    for action in ("conf_signal", "conf_chat", "conf_tx"):
        assert not _sent(aioclient_mock, action)

    # the last local device leaves: the conference ends for the guest
    aioclient_mock.mock_calls.clear()
    await a.cmd("chatassistant/conference_leave", station_id="st_a")
    await hass.async_block_till_done()
    assert _sent(aioclient_mock, "conf_peer_left", C_URL)[0]["peer"] == "st_a"
    await x.cmd("chatassistant/conference_leave", station_id="st_x")
    await hass.async_block_till_done()
    assert _sent(aioclient_mock, "conf_end", C_URL)
    assert not hass.data[DOMAIN]["session_manager"].fconf.guests


async def test_guest_side(
    hass: HomeAssistant, hass_ws_client: Any, hass_client_no_auth: Any, aioclient_mock: Any
) -> None:
    aioclient_mock.post(
        f"{H_URL}{URL}",
        json={
            "status": "ok",
            "peers": [{"peer_id": "h1", "peer_name": "Küche"}, {"peer_id": "bad~id"}],
            "guests": [{"peer_id": "g-0000abcd-z9", "peer_name": "Oma (Oma)"}],
            "conference": "Hauskonferenz",
        },
    )
    await _setup(hass)
    fh = _friend(hass, "Familie Berg", H_URL, "h" * 43)
    g = await _card(hass_ws_client, "st_g", "iPhone")
    o = await _card(hass_ws_client, "st_o", "Tablet")
    http = await hass_client_no_auth()
    hh = {KEY: "h" * 43}

    # joining without an invite fails
    early = await g.cmd("chatassistant/conference/join_friend", station_id="st_g", friend_id=fh.friend_id)
    assert early["error"]["code"] == "expired"

    resp = await http.post(URL, json={"action": "conf_invite", "inviter_name": "Küche"}, headers=hh)
    assert (await resp.json())["status"] == "ok"
    await g.drain()
    inv = g.of("conference_invite")[-1]
    assert inv["friend_id"] == fh.friend_id and inv["inviter_name"] == "Küche"

    res = await g.cmd("chatassistant/conference/join_friend", station_id="st_g", friend_id=fh.friend_id)
    assert res["success"], res
    vid_h = f"{fh.station_id}~h1"
    vid_alias = f"{fh.station_id}~g-0000abcd-z9"
    assert [p["peer_id"] for p in res["result"]["peers"]] == [vid_h, vid_alias]
    assert res["result"]["host"] == "Familie Berg"
    await o.drain()
    assert o.of("conference_invite_closed")

    aioclient_mock.mock_calls.clear()
    off = await g.cmd("chatassistant/call_offer", caller_id="st_g", target_id=vid_h, sdp=SDP, call_mode="video")
    assert off["success"], off
    await hass.async_block_till_done()
    sent = _sent(aioclient_mock, "conf_signal", H_URL)[0]
    assert (sent["kind"], sent["from"], sent["to"]) == ("offer", "st_g", "h1")

    answer = {"action": "conf_signal", "kind": "answer", "from": "h1", "to": "st_g", "sdp": SDP}
    assert (await (await http.post(URL, json=answer, headers=hh)).json())["status"] == "ok"
    relayed = {"action": "conf_signal", "kind": "offer", "from": "g-0000abcd-z9", "to": "st_g", "sdp": SDP}
    assert (await (await http.post(URL, json=relayed, headers=hh)).json())["status"] == "ok"
    # the other device here is not a guest
    assert (await (await http.post(URL, json={**answer, "to": "st_o"}, headers=hh)).json())["status"] == "unknown_peer"
    await g.drain()
    assert g.of("call_answered")[-1]["callee_id"] == vid_h
    assert g.of("incoming_call")[-1]["caller_id"] == vid_alias

    # chat and subtitles (v2.18.0)
    aioclient_mock.mock_calls.clear()
    await g.cmd("chatassistant/chat_message", sender_id="st_g", target_id="conf", text="Hi", timestamp=1.0)
    await hass.async_block_till_done()
    sent_chat = _sent(aioclient_mock, "conf_chat", H_URL)[0]
    assert sent_chat["from"] == "st_g" and sent_chat["text"] == "Hi" and "to" not in sent_chat
    line = {"action": "conf_tx", "from": "h1", "from_name": "Küche", "text": "Willkommen", "to": "st_g"}
    assert (await (await http.post(URL, json=line, headers=hh)).json())["status"] == "ok"
    assert (await (await http.post(URL, json={**line, "to": "st_o"}, headers=hh)).json())["status"] == "unknown_peer"
    await g.drain()
    assert g.of("transcription")[-1]["text"] == "Willkommen"

    await http.post(URL, json={"action": "conf_peer_left", "peer": "h1", "to": "st_g"}, headers=hh)
    await g.drain()
    assert g.of("conference_peer_left")[-1]["peer_id"] == vid_h

    aioclient_mock.mock_calls.clear()
    await g.cmd("chatassistant/conference_leave", station_id="st_g")
    await hass.async_block_till_done()
    assert _sent(aioclient_mock, "conf_leave", H_URL)[0]["from"] == "st_g"
    # the guest's protocol was handed over, nothing is left in memory
    assert not any(k.startswith("conf:friend:") for k in hass.data[DOMAIN]["session_manager"]._session_transcripts)

    # invited again; this time the host ends the conference
    await http.post(URL, json={"action": "conf_invite", "inviter_name": "Küche"}, headers=hh)
    assert (await g.cmd("chatassistant/conference/join_friend", station_id="st_g", friend_id=fh.friend_id))["success"]
    await http.post(URL, json={"action": "conf_end"}, headers=hh)
    await g.drain()
    assert g.of("conference_ended")
    manager = hass.data[DOMAIN]["session_manager"]
    assert manager.get_station("st_g").status == "idle" and not manager.fconf.guest_of


async def test_invite_feedback(
    hass: HomeAssistant, hass_ws_client: Any, hass_client_no_auth: Any, aioclient_mock: Any
) -> None:
    from datetime import timedelta

    from pytest_homeassistant_custom_component.common import async_fire_time_changed

    from homeassistant.util import dt as dt_util

    d_url = "https://home-d.example"
    aioclient_mock.post(f"{B_URL}{URL}", json={"status": "ok"})
    aioclient_mock.post(f"{d_url}{URL}", json={"status": "busy"})
    await _setup(hass)
    fb = _friend(hass, "Tom", B_URL, "b" * 43)
    fd = _friend(hass, "Dora", d_url, "d" * 43)
    a = await _card(hass_ws_client, "st_a", "iPhone")
    http = await hass_client_no_auth()
    assert (await a.cmd("chatassistant/conference_join", station_id="st_a"))["success"]

    busy = await a.cmd("chatassistant/conference/invite_friend", station_id="st_a", friend_id=fd.friend_id)
    assert busy["error"]["code"] == "friend_busy"

    # declined
    assert (await a.cmd("chatassistant/conference/invite_friend", station_id="st_a", friend_id=fb.friend_id))["success"]
    await http.post(URL, json={"action": "conf_decline"}, headers={KEY: "b" * 43})
    await a.drain()
    assert a.of("conference_invite_answered")[-1]["outcome"] == "declined"
    late = await http.post(URL, json={"action": "conf_join", "from": "b1"}, headers={KEY: "b" * 43})
    assert (await late.json())["status"] == "expired"

    # no answer within 90 s
    assert (await a.cmd("chatassistant/conference/invite_friend", station_id="st_a", friend_id=fb.friend_id))["success"]
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=95))
    await hass.async_block_till_done()
    await a.drain()
    answered = a.of("conference_invite_answered")
    assert len(answered) == 2 and answered[-1]["outcome"] == "no_answer"
    assert not hass.data[DOMAIN]["session_manager"].fconf.pending


async def test_guest_declines(hass: HomeAssistant, hass_ws_client: Any, hass_client_no_auth: Any, aioclient_mock: Any) -> None:
    aioclient_mock.post(f"{H_URL}{URL}", json={"status": "ok"})
    await _setup(hass)
    fh = _friend(hass, "Familie Berg", H_URL, "h" * 43)
    g = await _card(hass_ws_client, "st_g", "iPhone")
    o = await _card(hass_ws_client, "st_o", "Tablet")
    http = await hass_client_no_auth()
    await http.post(URL, json={"action": "conf_invite", "inviter_name": "Küche"}, headers={KEY: "h" * 43})
    aioclient_mock.mock_calls.clear()
    res = await g.cmd("chatassistant/conference/decline_friend", station_id="st_g", friend_id=fh.friend_id)
    assert res["result"]["declined"]
    await hass.async_block_till_done()
    assert _sent(aioclient_mock, "conf_decline", H_URL)
    await o.drain()
    assert o.of("conference_invite_closed")
    # joining after declining is no longer possible
    late = await g.cmd("chatassistant/conference/join_friend", station_id="st_g", friend_id=fh.friend_id)
    assert late["error"]["code"] == "expired"
