"""Outdated cards are reloaded from afar: once, never in a loop, admins only."""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    MockUser,
    async_fire_time_changed,
)
from test_live_reconnect import _start_p2p_call
from test_live_transcripts import DOMAIN, Card

from custom_components.chatassistant.card_reload import ANSWER_S, RELOAD_S
from custom_components.chatassistant.session_manager import SessionManager
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import ServiceValidationError, Unauthorized
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

NEW = "1.4.0-rc.14"
OLD = "1.4.0-rc.9"


@pytest.fixture
async def manager(hass: HomeAssistant) -> SessionManager:
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(
        domain=DOMAIN, data={}, options={"ai_summary": False}, unique_id=DOMAIN
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    manager: SessionManager = hass.data[DOMAIN]["session_manager"]
    manager.version = NEW
    return manager


async def _register(card: Card, version: str | None) -> None:
    extra = {"version": version} if version else {}
    for command, data in (
        ("register", {"name": card.station_id, **extra}),
        ("subscribe_events", {}),
    ):
        answer = await card.cmd(
            f"chatassistant/{command}", station_id=card.station_id, **data
        )
        assert answer["success"], answer


async def _open(
    hass_ws_client: Any, station_id: str, version: str | None, **client: Any
) -> Card:
    card = Card(await hass_ws_client(**client), station_id)
    await _register(card, version)
    return card


def _listed(
    manager: SessionManager, station_id: str
) -> tuple[bool, str | None, str | None]:
    station = manager.get_station(station_id)
    assert station is not None
    user_id = station.user_id
    item = next(
        s for s in manager.list_stations(user_id) if s["station_id"] == station_id
    )
    return item["card_outdated"], item["card_reload"], item["card_reload_reason"]


async def _ask(card: Card, *station_ids: str) -> dict[str, str]:
    data = {"station_ids": list(station_ids)} if station_ids else {}
    answer = await card.cmd("chatassistant/card_reload", **data)
    assert answer["success"], answer
    return dict(answer["result"]["stations"])


async def _report(card: Card, state: str, **data: Any) -> None:
    answer = await card.cmd(
        "chatassistant/card_reload/report",
        station_id=card.station_id,
        state=state,
        **data,
    )
    assert answer["success"], answer


async def _wait(hass: HomeAssistant, seconds: float) -> None:
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=seconds))
    await hass.async_block_till_done()


async def test_only_outdated_stations_reload(
    manager: SessionManager, hass_ws_client: Any
) -> None:
    """Numbers count, not letters: rc.9 is older than rc.14."""
    admin = await _open(hass_ws_client, "st_new", NEW)
    old = await _open(hass_ws_client, "st_old", OLD)
    newer = await _open(hass_ws_client, "st_newer", "1.4.0")
    assert _listed(manager, "st_new") == (False, None, None)
    assert _listed(manager, "st_old") == (True, None, None)
    assert _listed(manager, "st_newer") == (False, None, None)

    assert await _ask(admin) == {"st_old": "sent"}
    for card in (old, newer, admin):
        await card.drain()
    assert old.of("card_reload") == [{"event_type": "card_reload", "target": NEW}]
    assert not newer.of("card_reload") and not admin.of("card_reload")
    assert await _ask(admin, "st_new", "st_gone") == {
        "st_new": "current",
        "st_gone": "offline",
    }


async def test_unreachable_station_is_never_queued(
    manager: SessionManager, hass_ws_client: Any
) -> None:
    admin = await _open(hass_ws_client, "st_admin", NEW)
    old = await _open(hass_ws_client, "st_old", OLD)
    with patch.object(manager, "send_to_station", return_value=False):
        assert await _ask(admin) == {"st_old": "offline"}
    station = manager.get_station(old.station_id)
    assert station is not None
    station.subscription_id = None
    station.current_peer_id = "st_admin"
    assert await _ask(admin) == {"st_old": "offline"}
    station.current_peer_id = None
    assert old.station_id not in manager._held_events
    assert not manager.card_reload.deadlines


async def test_busy_station_waits_and_then_has_the_new_card(
    hass: HomeAssistant, manager: SessionManager, hass_ws_client: Any
) -> None:
    admin = await _open(hass_ws_client, "st_new", NEW)
    old = await _open(hass_ws_client, "st_old", OLD)
    await _ask(admin)
    await _report(old, "waiting", reason="babyphone")
    # As long as it takes: a night with the baby monitor is no failure
    await _wait(hass, 8 * 3600)
    assert _listed(manager, "st_old") == (True, "waiting", "babyphone")
    assert await _ask(admin) == {"st_old": "waiting"}
    # A dropped connection is no reload
    await _register(old, OLD)
    assert _listed(manager, "st_old") == (True, "waiting", "babyphone")

    await _report(old, "reloading")
    assert _listed(manager, "st_old") == (True, "reloading", None)
    await _register(old, NEW)
    assert _listed(manager, "st_old") == (False, None, None)
    await _wait(hass, RELOAD_S + 1)
    assert _listed(manager, "st_old") == (False, None, None)


async def test_no_second_attempt_for_the_same_version(
    hass: HomeAssistant, manager: SessionManager, hass_ws_client: Any
) -> None:
    admin = await _open(hass_ws_client, "st_new", NEW)
    old = await _open(hass_ws_client, "st_old", OLD)
    await _ask(admin)
    await _report(old, "reloading")
    await _register(old, OLD)
    # This tab saw the attempt marker for the target in its session storage.
    await _report(old, "failed")
    assert _listed(manager, "st_old") == (True, "failed", None)
    await _report(old, "waiting", reason="call")
    assert await _ask(admin) == {"st_old": "failed"}
    await old.drain()
    assert len(old.of("card_reload")) == 1


async def test_card_that_stays_open_or_already_tried(
    hass: HomeAssistant, manager: SessionManager, hass_ws_client: Any
) -> None:
    admin = await _open(hass_ws_client, "st_new", NEW)
    stuck = await _open(hass_ws_client, "st_stuck", OLD)
    tried = await _open(hass_ws_client, "st_tried", OLD)
    await _ask(admin)
    await _report(stuck, "reloading")
    deadline = manager.card_reload.deadlines["st_stuck"]
    await _report(stuck, "reloading")
    assert manager.card_reload.deadlines["st_stuck"] is deadline
    await _report(tried, "failed", reason="text")
    await _wait(hass, RELOAD_S + 1)
    assert _listed(manager, "st_stuck") == (True, "failed", None)
    assert _listed(manager, "st_tried") == (True, "failed", None)


async def test_card_without_the_command_is_named(
    hass: HomeAssistant, manager: SessionManager, hass_ws_client: Any
) -> None:
    """A card from before this feature stays silent and may be asked again."""
    admin = await _open(hass_ws_client, "st_new", NEW)
    await _open(hass_ws_client, "st_ancient", None)
    assert await _ask(admin) == {"st_ancient": "sent"}
    assert await _ask(admin) == {"st_ancient": "sent"}
    await _wait(hass, ANSWER_S + 1)
    assert _listed(manager, "st_ancient") == (True, "no_answer", None)
    assert await _ask(admin) == {"st_ancient": "sent"}


async def test_a_card_cannot_report_without_a_request(
    manager: SessionManager, hass_ws_client: Any
) -> None:
    old = await _open(hass_ws_client, "st_old", OLD)
    other = await _open(hass_ws_client, "st_other", OLD)
    await _report(old, "failed")
    assert _listed(manager, "st_old") == (True, None, None)
    answer = await other.cmd(
        "chatassistant/card_reload/report", station_id="st_old", state="failed"
    )
    assert answer["error"]["code"] == "not_owner"


async def test_only_administrators_may_ask(
    hass: HomeAssistant,
    manager: SessionManager,
    hass_ws_client: Any,
    hass_read_only_user: MockUser,
    hass_read_only_access_token: str,
) -> None:
    old = await _open(
        hass_ws_client, "st_old", OLD, access_token=hass_read_only_access_token
    )
    answer = await old.cmd("chatassistant/card_reload")
    assert answer["error"]["code"] == "unauthorized"
    with pytest.raises(Unauthorized):
        await hass.services.async_call(
            DOMAIN,
            "reload_cards",
            {},
            blocking=True,
            context=Context(user_id=hass_read_only_user.id),
        )
    assert not old.of("card_reload")
    assert not manager.card_reload.deadlines


async def test_only_admins_see_progress(
    manager: SessionManager, hass_ws_client: Any, hass_read_only_access_token: str
) -> None:
    admin = await _open(hass_ws_client, "st_admin", NEW)
    old = await _open(
        hass_ws_client, "st_old", OLD, access_token=hass_read_only_access_token
    )
    assert await _ask(admin) == {"st_old": "sent"}
    await _report(old, "waiting", reason="text")
    await admin.drain()
    await old.drain()
    assert (
        admin.of("stations_updated")[-1]["stations"][-1]["card_reload_reason"] == "text"
    )
    assert old.of("card_reload")
    for items in (manager.list_stations(), old.of("stations_updated")[-1]["stations"]):
        for item in items:
            assert {"card_reload", "card_reload_reason", "card_outdated"}.isdisjoint(
                item
            )


async def test_reconnect_confirms_or_expires_wait(
    hass: HomeAssistant, manager: SessionManager, hass_ws_client: Any
) -> None:
    admin = await _open(hass_ws_client, "st_admin", NEW)
    old = await _open(hass_ws_client, "st_old", OLD)
    await _ask(admin)
    await _report(old, "waiting", reason="call")
    await _register(old, OLD)
    await _report(old, "waiting", reason="call")
    await _wait(hass, ANSWER_S + 1)
    assert _listed(manager, "st_old") == (True, "waiting", "call")
    await _register(old, OLD)
    await _wait(hass, ANSWER_S + 1)
    assert _listed(manager, "st_old") == (True, "no_answer", None)
    await old.drain()
    assert len(old.of("card_reload")) == 1


async def test_action_names_offline_and_unknown_stations(
    hass: HomeAssistant, manager: SessionManager, hass_ws_client: Any
) -> None:
    old = await _open(hass_ws_client, "st_old", OLD)
    gone = await _open(hass_ws_client, "st_gone", OLD)
    await gone.ws.close()
    await hass.async_block_till_done()

    async def call(**data: Any) -> Any:
        return await hass.services.async_call(
            DOMAIN, "reload_cards", data, blocking=True, return_response=True
        )

    with pytest.raises(ServiceValidationError) as error:
        await call(stations=["st_old", "st_typo"])
    assert error.value.translation_key == "unknown_station"
    assert not manager.card_reload.deadlines
    assert await call(stations=["st_old", "st_gone"]) == {
        "stations": {"st_old": "sent", "st_gone": "offline"}
    }
    await old.drain()
    assert len(old.of("card_reload")) == 1
    assert await call() == {"stations": {"st_old": "sent"}}


async def test_versions_that_cannot_be_compared(
    hass: HomeAssistant, manager: SessionManager, hass_ws_client: Any
) -> None:
    await _open(hass_ws_client, "st_old", OLD)
    assert _listed(manager, "st_old")[0]
    manager.version = "nightly build"
    assert not _listed(manager, "st_old")[0]
    manager.version = ""
    assert not _listed(manager, "st_old")[0]


async def test_unload_pauses_reload_deadlines(
    hass: HomeAssistant, manager: SessionManager, hass_ws_client: Any
) -> None:
    admin = await _open(hass_ws_client, "st_new", NEW)
    await _open(hass_ws_client, "st_old", OLD)
    await _ask(admin)
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    assert await hass.config_entries.async_unload(entry.entry_id)
    await _wait(hass, ANSWER_S + 1)
    assert _listed(manager, "st_old")[1] == "sent"
    assert await hass.config_entries.async_setup(entry.entry_id)
    await _wait(hass, ANSWER_S + 1)
    assert _listed(manager, "st_old")[1] == "no_answer"
    assert not manager.card_reload.deadlines


async def test_reloaded_tab_cannot_replace_live_call(
    manager: SessionManager, hass_ws_client: Any
) -> None:
    owner = await _open(hass_ws_client, "st_old", OLD)
    peer = await _open(hass_ws_client, "st_peer", NEW)
    await _start_p2p_call(owner, peer)
    await _ask(peer)
    await _report(owner, "waiting", reason="call")
    other = Card(await hass_ws_client(), owner.station_id)
    answer = await other.cmd(
        "chatassistant/register",
        station_id=owner.station_id,
        name="Other tab",
        resume=False,
        version=NEW,
    )
    assert answer["error"]["code"] == "home_assistant_error"
    await _report(owner, "waiting", reason="call")
    station = manager.get_station(owner.station_id)
    assert station and station.current_peer_id == peer.station_id
    await peer.drain()
    assert not peer.of("call_ended")


async def test_new_leader_confirms_wait_after_other_tab_reloads(
    hass: HomeAssistant, manager: SessionManager, hass_ws_client: Any
) -> None:
    admin = await _open(hass_ws_client, "st_admin", NEW)
    leader = await _open(hass_ws_client, "st_old", OLD)
    await _ask(admin)
    await _report(leader, "reloading")
    await leader.ws.close()
    await hass.async_block_till_done()
    other = await _open(hass_ws_client, "st_old", OLD)
    await _report(other, "waiting", reason="editor")
    await _wait(hass, ANSWER_S + 1)
    assert _listed(manager, "st_old") == (True, "waiting", "editor")
    await _report(other, "reloading")
    assert _listed(manager, "st_old") == (True, "reloading", None)
    await _report(other, "failed")
    assert await _ask(admin) == {"st_old": "failed"}
    fresh = await _open(hass_ws_client, "st_old", OLD)
    assert await _ask(admin) == {"st_old": "sent"}
    await fresh.drain()
    assert len(fresh.of("card_reload")) == 1


async def test_unload_rechecks_waits_after_lost_progress(
    hass: HomeAssistant, manager: SessionManager, hass_ws_client: Any
) -> None:
    admin = await _open(hass_ws_client, "st_admin", NEW)
    lost = await _open(hass_ws_client, "st_lost", OLD)
    busy = await _open(hass_ws_client, "st_busy", OLD)
    await _ask(admin)
    for card in (lost, busy):
        await _report(card, "waiting", reason="editor")
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    assert await hass.config_entries.async_unload(entry.entry_id)
    answer = await lost.cmd(
        "chatassistant/card_reload/report", station_id="st_lost", state="reloading"
    )
    assert answer["error"]["code"] == "home_assistant_error"
    assert await hass.config_entries.async_setup(entry.entry_id)
    await busy.drain()
    assert busy.of("card_reload")[-1] == {
        "event_type": "card_reload",
        "check_only": True,
    }
    await _report(busy, "waiting", reason="editor")
    await _wait(hass, 210)
    assert _listed(manager, "st_busy") == (True, "waiting", "editor")
    assert _listed(manager, "st_lost") == (True, "no_answer", None)
    assert await _ask(admin, "st_lost") == {"st_lost": "sent"}
