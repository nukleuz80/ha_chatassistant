"""Push notifications with reply buttons in a real Home Assistant (v2.25.0).

Two companion apps (one of the card's user, one of someone else) get fake
notify services. Checked: the push goes only to the called user's phone and
carries the reply buttons; a reply button sends the quick reply to the caller,
stops the ringing card and declines; an answered call clears the push; an
unanswered call turns into "Verpasster Anruf" with a call-back link; old
buttons do nothing; an older notify_service option keeps working.
"""
from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any
from unittest.mock import AsyncMock

import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)
from test_live_call_log import SDP, Clock, _setup
from test_live_transcripts import Card, _card

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.util import dt as dt_util

pytestmark = pytest.mark.usefixtures("german")

DOMAIN = "chatassistant"


class Phones:
    """Fake notify.mobile_app_* services; remembers every call."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.sent: list[tuple[str, dict[str, Any]]] = []
        self._hass = hass

    def add(self, name: str, service: str, user_id: str | None, os_name: str) -> None:
        MockConfigEntry(
            domain="mobile_app",
            title=name,
            data={"device_name": name, "user_id": user_id, "os_name": os_name},
        ).add_to_hass(self._hass)

        async def _handle(call: ServiceCall) -> None:
            self.sent.append((service, dict(call.data)))

        self._hass.services.async_register("notify", service, _handle)

    def pushes(self, service: str | None = None) -> list[dict[str, Any]]:
        return [
            d for s, d in self.sent
            if (service is None or s == service) and d.get("message") != "clear_notification"
        ]

    def clears(self, service: str) -> list[dict[str, Any]]:
        return [d for s, d in self.sent if s == service and d.get("message") == "clear_notification"]


async def _user_id(hass: HomeAssistant, card: Card) -> str:
    station = hass.data[DOMAIN]["session_manager"].get_station(card.station_id)
    assert station is not None and station.user_id
    return station.user_id


async def _press(hass: HomeAssistant, action: str, **extra: Any) -> None:
    hass.bus.async_fire("mobile_app_notification_action", {"action": action, **extra})
    await hass.async_block_till_done()


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    fake = Clock()
    for module in ("call_log", "session_manager"):
        monkeypatch.setattr(f"custom_components.chatassistant.{module}.time", fake)
    return fake


@pytest.fixture
def phones(hass: HomeAssistant) -> Phones:
    return Phones(hass)


async def test_push_reply_button_declines_with_message(
    hass: HomeAssistant, hass_ws_client: Any, hass_storage: dict[str, Any], clock: Clock, phones: Phones
) -> None:
    entry = await _setup(hass)
    a = await _card(hass_ws_client, "st_a", "Küche")
    b = await _card(hass_ws_client, "st_b", "Flur")
    me = await _user_id(hass, b)
    phones.add("Jan Handy", "mobile_app_jan_handy", me, "iOS")
    phones.add("Anna Handy", "mobile_app_anna_handy", "someone_else", "Android")
    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            "push_targets": ["mobile_app_jan_handy", "mobile_app_anna_handy"],
            "push_replies": "Geht gerade nicht\nBin einkaufen\nBin unterwegs",
        },
    )
    await hass.async_block_till_done()

    assert (await a.cmd("chatassistant/call_offer", caller_id="st_a", target_id="st_b", sdp=SDP, call_mode="audio"))["success"]
    await hass.async_block_till_done()
    # Only the called user's phone
    assert phones.pushes("mobile_app_anna_handy") == []
    (push,) = phones.pushes("mobile_app_jan_handy")
    assert push["title"] == "📞 Küche ruft an"
    assert push["data"]["url"] == "/chatassistant/home"
    assert push["data"]["tag"] == "chatassistant_call_st_a"
    titles = [x["title"] for x in push["data"]["actions"]]
    assert titles[:3] == ["Geht gerade nicht", "Bin einkaufen", "Bin unterwegs"]
    assert "✏️ Antworten …" in titles and "🚫 Ablehnen" in titles
    bin_einkaufen = push["data"]["actions"][1]["action"]

    clock.tick(5)
    await _press(hass, bin_einkaufen)
    await a.drain()
    await b.drain()
    chat = a.of("chat_message")
    assert chat and chat[-1]["text"] == "⚡ Schnellantwort: Bin einkaufen"
    rejected = a.of("call_rejected")
    assert rejected and rejected[-1]["reason"] == "Schnellantwort: Bin einkaufen"
    claimed = b.of("call_claimed_by_peer")
    assert claimed and claimed[-1]["claimed_by"] == "push" and claimed[-1]["text"] == "Bin einkaufen"
    # The incoming push disappears, no missed-call push follows
    assert phones.clears("mobile_app_jan_handy")
    assert len(phones.pushes("mobile_app_jan_handy")) == 1
    log = (await a.cmd("chatassistant/call_log/list", station_id="st_a"))["result"]
    assert log["records"][0]["status"] == "declined"

    # The same button again: the call is over, nothing happens
    before = len(a.of("chat_message"))
    await _press(hass, bin_einkaufen)
    await a.drain()
    assert len(a.of("chat_message")) == before


async def test_push_text_reply_answered_and_missed(
    hass: HomeAssistant, hass_ws_client: Any, hass_storage: dict[str, Any], clock: Clock, phones: Phones, freezer: Any
) -> None:
    entry = await _setup(hass)
    a = await _card(hass_ws_client, "st_a", "Küche")
    b = await _card(hass_ws_client, "st_b", "Flur")
    phones.add("Jan Handy", "mobile_app_jan_handy", await _user_id(hass, b), "Android")
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "push_targets": ["mobile_app_jan_handy"]}
    )
    await hass.async_block_till_done()

    # 1) own text from the phone
    assert (await a.cmd("chatassistant/call_offer", caller_id="st_a", target_id="st_b", sdp=SDP))["success"]
    await hass.async_block_till_done()
    push = phones.pushes()[-1]
    assert push["title"] == "📹 Küche ruft an"
    # Android: first reply, own text, decline
    assert [x["title"] for x in push["data"]["actions"]] == ["Geht gerade nicht", "✏️ Antworten …", "🚫 Ablehnen"]
    text_action = push["data"]["actions"][1]
    assert text_action["behavior"] == "textInput"
    await _press(hass, text_action["action"], reply_text="Bin in 10 Minuten da")
    await a.drain()
    assert a.of("chat_message")[-1]["text"] == "⚡ Schnellantwort: Bin in 10 Minuten da"

    # 2) answered at the card: push cleared, nothing else
    clock.tick(100)
    phones.sent.clear()
    assert (await a.cmd("chatassistant/call_offer", caller_id="st_a", target_id="st_b", sdp=SDP))["success"]
    clock.tick(3)
    assert (await b.cmd("chatassistant/call_answer", callee_id="st_b", target_id="st_a", sdp=SDP))["success"]
    await hass.async_block_till_done()
    assert len(phones.pushes()) == 1 and phones.clears("mobile_app_jan_handy")
    clock.tick(20)
    assert (await a.cmd("chatassistant/call_end", sender_id="st_a", target_id="st_b"))["success"]
    await hass.async_block_till_done()
    assert len(phones.pushes()) == 1

    # 3) nobody answers: "Verpasster Anruf" with a call-back link, same tag
    clock.tick(100)
    phones.sent.clear()
    assert (await a.cmd("chatassistant/call_offer", caller_id="st_a", target_id="st_b", sdp=SDP))["success"]
    clock.tick(60)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=61))
    await hass.async_block_till_done()
    missed = phones.pushes()[-1]
    assert missed["title"] == "Verpasster Anruf von Küche"
    assert missed["data"]["tag"] == "chatassistant_call_st_a"
    assert missed["data"]["actions"] == [
        {"action": "URI", "title": "📞 Zurückrufen", "uri": "/chatassistant/home?ca_call=st_a"}
    ]

    # 4) switched off: no push at all
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "push_targets": []}
    )
    await hass.async_block_till_done()
    phones.sent.clear()
    clock.tick(100)
    assert (await a.cmd("chatassistant/call_offer", caller_id="st_a", target_id="st_b", sdp=SDP))["success"]
    await hass.async_block_till_done()
    assert phones.sent == []


async def test_push_ring_all_and_old_notify_option(
    hass: HomeAssistant, hass_ws_client: Any, hass_storage: dict[str, Any], clock: Clock, phones: Phones
) -> None:
    # Older setups: one phone as notify_service, no push_targets yet
    await _setup(hass, notify_service="notify.mobile_app_jan_handy")
    a = await _card(hass_ws_client, "st_a", "Küche")
    b = await _card(hass_ws_client, "st_b", "Flur")
    c = await _card(hass_ws_client, "st_c", "Büro")
    phones.add("Jan Handy", "mobile_app_jan_handy", await _user_id(hass, b), "iOS")

    assert (await a.cmd("chatassistant/call_offer", caller_id="st_a", target_id="all", sdp=SDP))["success"]
    await hass.async_block_till_done()
    (push,) = phones.pushes()
    assert push["message"].startswith("Rundumruf")
    # Decline from the phone: every ringing card stops, the caller hears it once
    await _press(hass, next(x["action"] for x in push["data"]["actions"] if x["title"] == "🚫 Ablehnen"))
    for card in (a, b, c):
        await card.drain()
    assert b.of("call_claimed_by_peer") and c.of("call_claimed_by_peer")
    assert a.of("call_rejected")[-1]["reason"] == "all_declined"
    assert not a.of("chat_message")


async def test_landline_push_token(
    hass: HomeAssistant, phones: Phones, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The decline button is valid once for the current landline call."""
    from custom_components.chatassistant.telephony import PhoneCall

    await _setup(hass)
    manager = hass.data[DOMAIN]["session_manager"]
    phones.add("Test", "mobile_app_test", None, "Android")
    manager.push.configure(["mobile_app_test"], False, ["incoming"], [])
    hangup = AsyncMock()
    monkeypatch.setattr(manager.phone, "async_hangup", hangup)
    call = PhoneCall("test.1", "in", "", "", 0)
    manager.push.phone_incoming(call, set())
    await hass.async_block_till_done()
    action = phones.pushes()[0]["data"]["actions"][-1]["action"]
    base = f"CA_P|{call.key}"
    assert action.startswith(base + "|")
    for value in (base, base + "|x", base + "|other"):
        await _press(hass, value)
    hangup.assert_not_awaited()
    await _press(hass, action)
    await _press(hass, action)
    hangup.assert_awaited_once_with(call.key)
    manager.push.phone_done(call)
    await hass.async_block_till_done()
    assert len(phones.clears("mobile_app_test")) == 1


@pytest.mark.parametrize("event", ["incoming", "missed", "disconnected"])
async def test_push_respects_recipient_without_selected_phone(
    hass: HomeAssistant, phones: Phones, event: str
) -> None:
    """A signed-in recipient without a chosen phone must not notify others."""
    entry = await _setup(
        hass, push_targets=["mobile_app_other"], push_own_user_only=True
    )
    phones.add("Other", "mobile_app_other", "other", "Android")
    manager = entry.runtime_data.session_manager
    manager.register_station("desk", "Desk", None, user_id="recipient")
    if event == "incoming":
        manager.push.incoming_call("source", "Source", "Desk", "audio", {"desk"})
    else:
        if event == "disconnected":
            manager._stations.pop("desk")
        manager.push.call_finished(
            {
                "caller": "source",
                "status": "missed",
                "participants": [{"id": "desk", "user_id": "recipient"}],
            }
        )
    await hass.async_block_till_done()
    assert phones.sent == []
    # Keep the fallback for broadcasts and stations without an account.
    assert manager.push._phones_for({"recipient"}, broadcast=True)
    assert manager.push._phones_for(set())


async def test_anonymous_landline_push(hass: HomeAssistant, phones: Phones) -> None:
    """Neither the notification nor the callback link may reveal the caller."""
    from custom_components.chatassistant.telephony import PhoneCall

    entry = await _setup(
        hass, push_targets=["mobile_app_test"], anonymize_notifications=True
    )
    phones.add("Test", "mobile_app_test", None, "Android")
    push = entry.runtime_data.session_manager.push
    call = PhoneCall("test.1", "in", "5550199", "Private Caller", 1)
    push.phone_incoming(call, set())
    push.phone_done(call, missed=True)
    await hass.async_block_till_done()
    incoming, missed = phones.pushes()
    for notification in (incoming, missed):
        assert call.name not in str(notification)
        assert call.number not in str(notification)
    assert any(a["action"].startswith("CA_P|") for a in incoming["data"]["actions"])
    assert "ca_dial" not in str(missed)


async def test_push_errors_keep_provider_details_private(
    hass: HomeAssistant,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Providers can echo message contents in exceptions, including on clear."""
    entry = await _setup(hass, notify_service="notify.private_target")
    manager = entry.runtime_data.session_manager
    caplog.set_level(logging.DEBUG, logger="custom_components.chatassistant")
    failure = AsyncMock(side_effect=RuntimeError("private message"))
    monkeypatch.setattr(type(hass.services), "async_call", failure)
    manager.push._call_notify("private_target", {"message": "test"})
    await manager.async_send_push_notification("Source", "desk", "test", "audio")
    await manager.async_clear_push_notification("test")
    await hass.async_block_till_done()
    assert failure.await_count == 3
    assert "private message" not in caplog.text
    assert "private_target" not in caplog.text
    assert caplog.text.count("RuntimeError") == 3
