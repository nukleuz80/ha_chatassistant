"""Transcript of a call with a friend whose side hangs up, in a real HA (v2.34.2).

Before, only the Home Assistant whose user hung up saved the transcript: the
side that got the partner's call_end dropped what both had written along.
"""
from __future__ import annotations

from pathlib import Path
import shutil
from typing import Any

from test_live_friends import B_URL, KEY, SDP, _setup
from test_live_transcripts import _card

from homeassistant.core import HomeAssistant


async def test_partner_hangup_saves_transcript(
    hass: HomeAssistant, hass_ws_client: Any, hass_client_no_auth: Any, aioclient_mock: Any
) -> None:
    shutil.rmtree(Path(hass.config.path("chatassistant")), ignore_errors=True)
    aioclient_mock.post(f"{B_URL}/api/chatassistant/remote_signal", json={"status": "ok"})
    await _setup(hass)
    a = await _card(hass_ws_client, "st_a", "iPhone")
    inv = (await a.cmd("chatassistant/friends/invite", shared=True))["result"]
    from custom_components.chatassistant.friends import decode_invite

    invite = decode_invite(inv["code"], pin=inv["pin"])
    http = await hass_client_no_auth()
    url = "/api/chatassistant/remote_signal"
    resp = await http.post(url, json={"action": "friend_request", "token": invite["token"], "url": B_URL, "name": "Kevin"})
    secret = (await resp.json())["secret"]
    await hass.async_block_till_done()
    sid = (await a.cmd("chatassistant/friends/list"))["result"]["friends"][0]["station_id"]

    offer = {"action": "call_offer", "caller_name": "Kevin", "call_mode": "audio", "sdp": SDP, "session_id": "s1"}
    assert (await (await http.post(url, json=offer, headers={KEY: secret})).json())["status"] == "ringing"
    res = await a.cmd("chatassistant/call_answer", callee_id="st_a", target_id=sid,
                      sdp={"type": "answer", "sdp": "v=0\r\n"}, accepted_mode="audio")
    assert res["success"], res

    # Both write along: this side over the websocket, the friend over HTTP
    assert (await a.cmd("chatassistant/transcription", sender_id="st_a", target_id=sid,
                        text="Hallo Kevin", is_final=True))["success"]
    await http.post(url, json={"action": "transcription", "text": "Hi Jan", "is_final": True}, headers={KEY: secret})

    # The friend hangs up
    resp = await http.post(url, json={"action": "call_end"}, headers={KEY: secret})
    assert (await resp.json())["status"] == "ended"
    await hass.async_block_till_done()

    res = await a.cmd("chatassistant/transcript/list", station_id="st_a")
    assert res["success"], res
    items = res["result"]["transcripts"]
    assert len(items) == 1, items
    assert items[0]["lines"] == 2
    assert items[0]["preview"] == ["iPhone (Mock User): Hallo Kevin", "Kevin: Hi Jan"], items[0]
    await a.drain()
    assert a.of("call_transcript"), a.events
    shutil.rmtree(Path(hass.config.path("chatassistant")), ignore_errors=True)
