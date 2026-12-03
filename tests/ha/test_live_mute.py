"""Muting the microphone in a call is shown to the others (v2.27.0).

Checked: in a 1:1 call only the partner learns it; in the house conference
every other device does; a device outside the call cannot fake it; a remote
partner gets it over the partner link and its own mute arrives in the card;
friends in the house conference get it both ways.
"""
from __future__ import annotations

from typing import Any

from test_live_call_log import SDP, _setup
from test_live_friend_conference import B_URL, URL, _friend, _sent
from test_live_friends import KEY, _setup as _setup_friends
from test_live_transcripts import DOMAIN, _card

from homeassistant.core import HomeAssistant


async def test_mute_local_call_and_conference(hass: HomeAssistant, hass_ws_client: Any) -> None:
    await _setup(hass)
    a = await _card(hass_ws_client, "st_a", "Küche")
    b = await _card(hass_ws_client, "st_b", "Flur")
    c = await _card(hass_ws_client, "st_c", "Büro")

    assert (await a.cmd("chatassistant/call_offer", caller_id="st_a", target_id="st_b", sdp=SDP, call_mode="audio"))["success"]
    assert (await b.cmd("chatassistant/call_answer", callee_id="st_b", target_id="st_a", sdp=SDP))["success"]
    res = await a.cmd("chatassistant/mute_state", sender_id="st_a", target_id="st_b", muted=True)
    assert res["success"], res
    # outside the call: not delivered
    assert (await c.cmd("chatassistant/mute_state", sender_id="st_c", target_id="st_b", muted=True))["success"]
    await hass.async_block_till_done()
    for card in (a, b, c):
        await card.drain()
    assert [(e["sender_id"], e["muted"]) for e in b.of("peer_muted")] == [("st_a", True)]
    assert not a.of("peer_muted") and not c.of("peer_muted")
    # someone else's station cannot be used
    other = await c.cmd("chatassistant/mute_state", sender_id="st_a", target_id="st_b", muted=False)
    assert not other["success"]
    assert (await a.cmd("chatassistant/call_end", sender_id="st_a", target_id="st_b"))["success"]

    for card in (a, b, c):
        assert (await card.cmd("chatassistant/conference_join", station_id=card.station_id))["success"]
    assert (await b.cmd("chatassistant/mute_state", sender_id="st_b", target_id="all", muted=True))["success"]
    await hass.async_block_till_done()
    for card in (a, b, c):
        await card.drain()
    for card in (a, c):
        got = card.of("peer_muted")[-1]
        assert (got["sender_id"], got["muted"], got["is_conference"]) == ("st_b", True, True)
    assert len(b.of("peer_muted")) == 1  # only the earlier 1:1 event


async def test_mute_remote_partner(hass: HomeAssistant, hass_ws_client: Any) -> None:
    from custom_components.chatassistant.models import StationInfo
    from custom_components.chatassistant.session_manager import REMOTE_PARTNER_ID

    await _setup(hass)
    manager = hass.data[DOMAIN]["session_manager"]
    sent: list[tuple[str, dict[str, Any]]] = []

    async def fake_send(action: str, payload: dict[str, Any], target_url: str | None = None, timeout: float = 12) -> dict[str, Any]:
        sent.append((action, payload))
        return {"status": "ok"}

    manager.async_send_to_remote = fake_send
    a = await _card(hass_ws_client, "st_a", "Küche")
    manager._stations[REMOTE_PARTNER_ID] = StationInfo(
        station_id=REMOTE_PARTNER_ID, name="Tom", is_remote=True,
        remote_url="https://partner.example", current_peer_id="st_a", status="busy",
    )
    st = manager.get_station("st_a")
    st.current_peer_id, st.status = REMOTE_PARTNER_ID, "busy"

    assert (await a.cmd("chatassistant/mute_state", sender_id="st_a", target_id=REMOTE_PARTNER_ID, muted=True))["success"]
    await hass.async_block_till_done()
    assert sent == [("mute_state", {"sender_id": "st_a", "muted": True})]

    assert await manager.async_handle_remote_signal({"action": "mute_state", "muted": True}) == {"status": "ok"}
    assert await manager.async_handle_remote_signal({"action": "mute_state", "muted": "ja"}) == {"error": "bad_request"}
    await a.drain()
    got = a.of("peer_muted")
    assert [(e["sender_id"], e["muted"]) for e in got] == [(REMOTE_PARTNER_ID, True)]


async def test_mute_friend_guest(
    hass: HomeAssistant, hass_ws_client: Any, hass_client_no_auth: Any, aioclient_mock: Any
) -> None:
    aioclient_mock.post(f"{B_URL}{URL}", json={"status": "ok"})
    await _setup_friends(hass)
    fb = _friend(hass, "Tom", B_URL, "b" * 43)
    a = await _card(hass_ws_client, "st_a", "iPhone")
    http = await hass_client_no_auth()
    hb = {KEY: "b" * 43}
    assert (await a.cmd("chatassistant/conference_join", station_id="st_a"))["success"]
    assert (await a.cmd("chatassistant/conference/invite_friend", station_id="st_a", friend_id=fb.friend_id))["success"]
    resp = await http.post(URL, json={"action": "conf_join", "from": "b1", "from_name": "Laptop"}, headers=hb)
    assert (await resp.json())["status"] == "ok"
    vid_b = f"{fb.station_id}~b1"

    aioclient_mock.mock_calls.clear()
    assert (await a.cmd("chatassistant/mute_state", sender_id="st_a", target_id="all", muted=True))["success"]
    await hass.async_block_till_done()
    (out,) = _sent(aioclient_mock, "conf_mute", B_URL)
    assert (out["from"], out["to"], out["muted"]) == ("st_a", "b1", True)

    msg = {"action": "conf_mute", "from": "b1", "muted": True}
    assert (await (await http.post(URL, json=msg, headers=hb)).json())["status"] == "ok"
    bad = {**msg, "muted": 1}
    assert (await (await http.post(URL, json=bad, headers=hb)).json())["status"] == "invalid"
    stranger = {**msg, "from": "zz"}
    assert (await (await http.post(URL, json=stranger, headers=hb)).json())["status"] == "unknown_peer"
    await a.drain()
    got = a.of("peer_muted")
    assert [(e["sender_id"], e["muted"]) for e in got] == [(vid_b, True)]
