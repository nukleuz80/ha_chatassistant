"""Allowed areas per user: options, commands, events, calls, views and services."""
from __future__ import annotations

import ast
from collections.abc import Awaitable, Callable
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, MockUser
from test_live_transcripts import DOMAIN, Card, _card

from custom_components.chatassistant.access import AREAS, COMMANDS, EVENTS
from homeassistant.components.http.auth import async_sign_path
from homeassistant.core import Context, HomeAssistant, SupportsResponse
from homeassistant.exceptions import HomeAssistantError, Unauthorized
from homeassistant.setup import async_setup_component

SOURCE = Path(__file__).resolve().parents[2] / "custom_components/chatassistant"
SDP = {"type": "offer", "sdp": "v=0"}
Restrict = Callable[[list[str] | None], Awaitable[None]]


@pytest.fixture
async def entry(hass: HomeAssistant) -> MockConfigEntry:
    assert await async_setup_component(hass, "http", {})
    item = MockConfigEntry(
        domain=DOMAIN, data={}, options={"ai_summary": False}, unique_id=DOMAIN
    )
    item.add_to_hass(hass)
    assert await hass.config_entries.async_setup(item.entry_id)
    await hass.async_block_till_done()
    return item


@pytest.fixture
def restrict(
    hass: HomeAssistant, entry: MockConfigEntry, hass_read_only_user: MockUser
) -> Restrict:
    """Save areas for the normal user; None lifts the restriction."""

    async def save(areas: list[str] | None) -> None:
        saved = {} if areas is None else {hass_read_only_user.id: areas}
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, "user_areas": saved}
        )
        await hass.async_block_till_done()

    return save


async def _error(card: Card, command: str, **data: Any) -> str | None:
    answer = await card.cmd(f"chatassistant/{command}", **data)
    return None if answer["success"] else answer["error"]["code"]


async def _events(card: Card) -> list[dict[str, Any]]:
    """Return everything that arrived before the answer to a ping."""
    await card.cmd("ping")
    seen, card.events = card.events, []
    return seen


def test_every_command_and_event_is_assigned() -> None:
    """A new command or event must be assigned here before it can be used."""
    commands: set[str] = set()
    events: set[str] = set()
    for path in SOURCE.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Call) and ast.unparse(node.func).endswith(
                "websocket_command"
            ):
                commands |= {
                    item.value
                    for item in ast.walk(node)
                    if isinstance(item, ast.Constant)
                    and isinstance(item.value, str)
                    and item.value.startswith("chatassistant/")
                }
            if isinstance(node, ast.Dict):
                events |= {
                    value.value
                    for key, value in zip(node.keys, node.values, strict=True)
                    if isinstance(key, ast.Constant)
                    and key.value == "event_type"
                    and isinstance(value, ast.Constant)
                    and value.value
                }
    assert commands <= COMMANDS.keys()
    assert events <= EVENTS.keys()


async def test_registered_commands_match(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    registered = {
        name for name in hass.data["websocket_api"] if name.startswith("chatassistant/")
    }
    assert registered == set(COMMANDS)


SAMPLES: dict[str, tuple[str, dict[str, Any]]] = {
    "chat": ("direct_chat_history", {"peer_id": "st_b"}),
    "calls": ("get_conferences", {}),
    "phone": ("phone/config", {}),
    "xplora": ("xplora/threads", {}),
    "babyphone": ("babyphone_stats/list", {}),
    "cameras": ("cameras", {}),
    "history": ("transcript/search", {"query": "x"}),
    "messenger": ("messenger/starred/list", {}),
}


@pytest.mark.parametrize("area", AREAS)
async def test_command_per_area(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    restrict: Restrict,
    hass_read_only_user: MockUser,
    area: str,
) -> None:
    """Each area opens its own commands and no others."""
    access = hass.data[DOMAIN]["session_manager"].access
    user = hass_read_only_user.id
    name = SAMPLES[area][0]
    msg = {"type": f"chatassistant/{name}"}
    assert access.allows_command(user, msg)
    await restrict([area])
    assert access.allows_command(user, msg)
    await restrict([item for item in AREAS if area != item])
    # Stars also belong to other chats
    assert access.allows_command(user, msg) is (area == "messenger")
    await restrict([])
    assert not access.allows_command(user, msg)
    assert access.allows_command(user, {"type": "chatassistant/set_quiet"})
    assert not access.allows_command(user, {"type": "chatassistant/unknown"})


async def test_restricted_card(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
    restrict: Restrict,
) -> None:
    """The commands are refused on the wire and the card learns its areas."""
    await restrict(["chat", "xplora"])
    client = await hass_ws_client(access_token=hass_read_only_access_token)
    card = Card(client, "st_kid")
    reg = await card.cmd("chatassistant/register", station_id="st_kid", name="Tablet")
    assert reg["result"]["areas"] == ["chat", "xplora"]
    assert reg["result"]["phone_enabled"] is False
    assert reg["result"]["ice_servers"] == []
    await card.cmd("chatassistant/subscribe_events", station_id="st_kid")

    station = {"station_id": "st_kid"}
    denied = "area_not_allowed"
    assert await _error(card, "conference_join", **station) == denied
    assert await _error(card, "phone/config") == denied
    assert await _error(card, "cameras", **station) == denied
    assert await _error(card, "transcript/list", **station) == denied
    assert await _error(card, "babyphone_stats/list", **station) == denied
    assert await _error(card, "messenger/chats", module="telegram") == denied
    assert await _error(card, "xplora/threads") is None
    assert await _error(card, "set_dnd", **station, dnd=True) is None

    await restrict(None)
    assert await _error(card, "cameras", **station) is None
    events = await _events(card)
    updates = [e["areas"] for e in events if e["event_type"] == "access_updated"]
    assert updates[-1] is None


async def test_administrator_and_other_users_keep_everything(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    hass_admin_user: MockUser,
    hass_read_only_user: MockUser,
) -> None:
    access = hass.data[DOMAIN]["session_manager"].access
    stored = {hass_admin_user.id: [], "deleted": [], "broken": "chat"}
    await access.async_update(stored)
    assert access.areas(hass_admin_user.id) is None
    assert access.areas(hass_read_only_user.id) is None
    assert access.areas(None) is None
    # Unreadable settings close, they never open
    assert access.areas("broken") == []


async def test_lost_administrator_rights_apply_at_once(
    hass: HomeAssistant, entry: MockConfigEntry, hass_admin_user: MockUser
) -> None:
    hass.config_entries.async_update_entry(
        entry, options={"user_areas": {hass_admin_user.id: ["chat"]}}
    )
    await hass.async_block_till_done()
    access = hass.data[DOMAIN]["session_manager"].access
    assert access.areas(hass_admin_user.id) is None
    await hass.auth.async_update_user(hass_admin_user, group_ids=["system-users"])
    await hass.async_block_till_done()
    assert access.areas(hass_admin_user.id) == ["chat"]


async def test_calls_to_a_restricted_user(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
    restrict: Restrict,
) -> None:
    """The caller gets a clear answer and other cards can hide the button."""
    await restrict(["chat"])
    parent = await _card(hass_ws_client, "st_parent", "Flur")
    kid = await _card(
        hass_ws_client, "st_kid", "Tablet", access_token=hass_read_only_access_token
    )
    offer = {"caller_id": "st_parent", "call_mode": "audio", "sdp": SDP}
    answer = await parent.cmd(
        "chatassistant/call_offer", target_id="st_kid", **offer
    )
    assert not answer["success"]
    assert "does not take calls" in answer["error"]["message"]
    ring_all = await parent.cmd("chatassistant/call_offer", target_id="all", **offer)
    assert not ring_all["success"]
    manager = hass.data[DOMAIN]["session_manager"]
    listed = {s["station_id"]: s for s in manager.list_stations()}
    assert listed["st_kid"]["accepts_calls"] is False
    assert listed["st_kid"]["accepts_chat"] is True
    assert listed["st_parent"]["accepts_calls"] is True

    for event in ("incoming_call", "ice_candidate", "phone_transfer", "babyphone",
                  "doorbell_incoming", "never_seen"):
        assert not manager.send_to_station("st_kid", {"event_type": event})
    assert manager.send_to_station("st_kid", {"event_type": "call_ended"})
    message = {"event_type": "chat_message", "direct": True}
    assert manager.send_to_station("st_kid", message)
    assert "incoming_call" not in {e["event_type"] for e in await _events(kid)}


async def test_change_ends_a_running_call(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
    restrict: Restrict,
) -> None:
    parent = await _card(hass_ws_client, "st_parent", "Flur")
    kid = await _card(
        hass_ws_client, "st_kid", "Tablet", access_token=hass_read_only_access_token
    )
    offer = await parent.cmd(
        "chatassistant/call_offer",
        caller_id="st_parent",
        target_id="st_kid",
        call_mode="audio",
        sdp=SDP,
    )
    assert offer["success"]
    await restrict(["chat"])
    manager = hass.data[DOMAIN]["session_manager"]
    assert manager.get_station("st_kid").current_peer_id is None
    assert manager.get_station("st_parent").current_peer_id is None
    assert "call_ended" in {e["event_type"] for e in await _events(parent)}
    assert "call_ended" in {e["event_type"] for e in await _events(kid)}


async def test_stations_hidden_without_chat_and_calls(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
    hass_read_only_user: MockUser,
    restrict: Restrict,
) -> None:
    await _card(hass_ws_client, "st_parent", "Flur")
    await _card(
        hass_ws_client, "st_kid", "Tablet", access_token=hass_read_only_access_token
    )
    await restrict(["xplora"])
    manager = hass.data[DOMAIN]["session_manager"]
    listed = manager.list_stations(hass_read_only_user.id)
    assert [s["station_id"] for s in listed] == ["st_kid"]


async def test_message_in_a_call_belongs_to_the_call(
    hass: HomeAssistant, entry: MockConfigEntry, hass_read_only_user: MockUser,
    restrict: Restrict,
) -> None:
    access = hass.data[DOMAIN]["session_manager"].access
    station: Any = SimpleNamespace(
        user_id=hass_read_only_user.id,
        is_remote=False,
        current_peer_id="st_parent",
        conference_id=None,
    )
    text = {"event_type": "chat_message"}
    await restrict(["calls"])
    assert access.allows_event(station, text)
    assert not access.allows_event(station, {**text, "direct": True})
    assert not access.allows_event(station, {**text, "platform": "telegram"})
    station.current_peer_id = None
    assert not access.allows_event(station, text)
    # A stored protocol needs the protocols area, the text of a call does not
    process = {"type": "chatassistant/transcript/process"}
    assert access.allows_command(hass_read_only_user.id, {**process, "text": "x"})
    assert not access.allows_command(
        hass_read_only_user.id, {**process, "filename": "x.txt"}
    )


async def test_views(
    hass: HomeAssistant,
    hass_client: Any,
    hass_client_no_auth: Any,
    hass_read_only_access_token: str,
    restrict: Restrict,
) -> None:
    """Views refuse too, also behind a path signed before the change."""
    client = await hass_client(hass_read_only_access_token)
    paths = {
        "/api/chatassistant/snapshot/snap_1700000000_0123456789abcdef.jpg": "cameras",
        f"/api/chatassistant/call_media/{'a' * 32}": "chat",
        f"/api/chatassistant/door_message/{'a' * 32}": "cameras",
        "/api/chatassistant/phone/ws": "phone",
    }
    token = hass.auth.async_validate_access_token(hass_read_only_access_token)
    assert token is not None
    for path, area in paths.items():
        signed = async_sign_path(
            hass, path, expiration=timedelta(hours=1),
            refresh_token_id=token.id,
        )
        await restrict([area])
        assert (await client.get(path)).status != 403, path
        await restrict(["xplora"])
        assert (await client.get(path)).status == 403, path
        assert (await (await hass_client_no_auth()).get(signed)).status == 403, path


async def test_services(
    hass: HomeAssistant, entry: MockConfigEntry, hass_read_only_user: MockUser,
    hass_ws_client: Any, restrict: Restrict,
) -> None:
    """A restricted user is refused, an automation without a user is not."""
    await _card(hass_ws_client, "st_parent", "Flur")
    await restrict(["chat"])
    context = Context(user_id=hass_read_only_user.id)
    call = {"caller_id": "st_parent", "target_id": "all"}
    for service, data in (
        ("call", call),
        ("search_transcripts", {"query": "x"}),
        ("generate_summary", {"text": "x", "caller": "y"}),
    ):
        with pytest.raises(HomeAssistantError) as refused:
            await hass.services.async_call(
                DOMAIN, service, data, blocking=True, context=context,
                return_response=service == "search_transcripts",
            )
        assert refused.value.translation_key == "area_not_allowed"
    await hass.services.async_call(DOMAIN, "call", call, blocking=True)


# What a restricted user needs for each service, and data the schema accepts.
# ADMIN: Home Assistant refuses everybody else. OWN: only the user's own stations.
ADMIN, OWN = "admin", "own"
PARENT = {"station_id": "st_parent"}
SERVICES: dict[str, tuple[str, dict[str, Any]]] = {
    "announce_with_replies": (ADMIN, {"message": "x", "phones": ["mobile_app_x"]}),
    "babyphone": (ADMIN, {**PARENT, "active": False}),
    "babyphone_reset": (ADMIN, {}),
    "babyphone_retrain": (ADMIN, {}),
    "call": ("calls, own station", {"caller_id": "st_parent", "target_id": "all"}),
    "door_camera_audio_test": (ADMIN, {"camera_entity": "camera.x"}),
    "door_decision": (ADMIN, {"session": "x", "answer": False}),
    "door_flow_get": (ADMIN, {"profile_id": "x"}),
    "door_flow_reset": (ADMIN, {"profile_id": "x"}),
    "door_flow_set": (ADMIN, {"profile_id": "x", "flow": {}}),
    "door_talkback_test": (ADMIN, {"text": "x"}),
    "generate_summary": ("calls, phone or history", {"text": "x", "caller": "y"}),
    "read_unread": (ADMIN, {"target": "media_player.x"}),
    "reload_cards": (ADMIN, {}),
    "search_transcripts": ("history", {"query": "x"}),
    "send_broadcast_message": (ADMIN, {"message": "x"}),
    "send_messenger_message": (ADMIN, {"messenger": "signal", "contact": "c1", "message": "test"}),
    "set_dnd": (OWN, {**PARENT, "dnd": True}),
    "set_presence": (OWN, {**PARENT, "presence": "dnd"}),
    "set_quiet": (OWN, PARENT),
    "test_doorbell": (ADMIN, {}),
    "transcribe": (ADMIN, {"file": "/x"}),
    "weekly_review": (ADMIN, {}),
}


async def test_every_service_refuses_a_user_without_areas(
    hass: HomeAssistant, entry: MockConfigEntry, hass_read_only_user: MockUser,
    hass_ws_client: Any, restrict: Restrict,
) -> None:
    """A new service has to be added above, with the right it needs."""
    assert set(hass.services.async_services()[DOMAIN]) == set(SERVICES)
    await _card(hass_ws_client, "st_parent", "Flur")
    await restrict([])
    for service, (needs, data) in SERVICES.items():
        with pytest.raises(HomeAssistantError) as refused:
            await hass.services.async_call(
                DOMAIN, service, data, blocking=True,
                context=Context(user_id=hass_read_only_user.id),
                return_response=hass.services.supports_response(DOMAIN, service)
                is SupportsResponse.ONLY,
            )
        if needs == ADMIN:
            assert isinstance(refused.value, Unauthorized), service
        else:
            expected = "own_station_only" if needs == OWN else "area_not_allowed"
            assert refused.value.translation_key == expected, service


async def test_services_only_for_own_stations(
    hass: HomeAssistant, entry: MockConfigEntry, hass_read_only_user: MockUser,
    hass_ws_client: Any, hass_read_only_access_token: str, restrict: Restrict,
) -> None:
    """The same as in the card: own devices always, everything else never."""
    await _card(hass_ws_client, "st_parent", "Flur")
    await _card(
        hass_ws_client, "st_kid", "Kind", access_token=hass_read_only_access_token
    )
    manager = hass.data[DOMAIN]["session_manager"]

    async def call(service: str, user_id: str | None, **data: Any) -> None:
        await hass.services.async_call(
            DOMAIN, service, data, blocking=True, context=Context(user_id=user_id)
        )

    kid = hass_read_only_user.id
    # Not restricted: as before, also for the whole home
    await call("set_presence", kid, presence="away")
    await call("set_dnd", kid, station_id="st_parent", dnd=True)
    assert manager.presence.hub() == "away" and manager.get_station("st_parent").dnd

    await restrict([])
    await call("set_dnd", kid, station_id="st_kid", dnd=True)
    await call("set_presence", kid, station_id="st_kid", presence="dnd")
    await call("set_quiet", kid, station_id="st_kid")
    with pytest.raises(HomeAssistantError) as refused:
        await call("call", kid, caller_id="st_parent", target_id="st_kid")
    assert refused.value.translation_key == "area_not_allowed"
    await restrict(["calls"])
    await call("call", kid, caller_id="st_kid", target_id="st_parent")
    for service, data in (
        # Would open camera and microphone in another room
        ("call", {"caller_id": "st_parent", "target_id": "st_kid"}),
        ("set_presence", {"presence": "invisible"}),
        ("set_quiet", {"station_id": "st_unknown"}),
        ("set_dnd", {"station_id": "st_unknown", "dnd": True}),
    ):
        with pytest.raises(HomeAssistantError) as refused:
            await call(service, kid, **data)
        assert refused.value.translation_key == "own_station_only"
    assert manager.presence.hub() == "away"
    # An automation that no user started
    await call("call", None, caller_id="st_parent", target_id="st_kid")
    await call("set_presence", None, presence="online")
    assert manager.presence.hub() == "online"


async def test_push_skips_phones_of_restricted_users(
    hass: HomeAssistant, entry: MockConfigEntry, hass_read_only_user: MockUser,
    restrict: Restrict, monkeypatch: pytest.MonkeyPatch,
) -> None:
    push = hass.data[DOMAIN]["session_manager"].push
    phone = SimpleNamespace(service="mobile_app_kid", user_id=hass_read_only_user.id)
    monkeypatch.setattr(
        "custom_components.chatassistant.push.phone_targets", lambda _hass: [phone]
    )
    await restrict(["phone"])
    push.targets = ["mobile_app_kid"]
    assert push._targets("phone") == [phone]
    assert push._targets("calls") == []


async def test_options_flow(
    hass: HomeAssistant, entry: MockConfigEntry, hass_read_only_user: MockUser
) -> None:
    configure = hass.config_entries.options.async_configure

    async def save(**data: Any) -> dict[str, Any]:
        flow = await hass.config_entries.options.async_init(entry.entry_id)
        flow_id = flow["flow_id"]
        await configure(flow_id, {"next_step_id": "data_privacy"})
        form = await configure(flow_id, {"next_step_id": "user_access"})
        assert form["step_id"] == "user_access"
        form = await configure(flow_id, {"user": hass_read_only_user.id})
        assert form["step_id"] == "user_areas"
        await configure(flow_id, data)
        await hass.async_block_till_done()
        return dict(entry.options["user_areas"])

    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "user_areas": {"deleted": ["chat"]}}
    )
    await hass.async_block_till_done()
    user = hass_read_only_user.id
    # Stored in a fixed order, users that no longer exist are dropped
    assert await save(restricted=True, areas=["xplora", "chat"]) == {
        user: ["chat", "xplora"]
    }
    assert await save(restricted=True, areas=[]) == {user: []}
    assert await save(restricted=False, areas=["chat"]) == {}


async def test_options_flow_without_users(
    hass: HomeAssistant, entry: MockConfigEntry, hass_admin_user: MockUser
) -> None:
    configure = hass.config_entries.options.async_configure
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    await configure(flow["flow_id"], {"next_step_id": "data_privacy"})
    result = await configure(flow["flow_id"], {"next_step_id": "user_access"})
    assert result["reason"] == "no_restrictable_users"


def _record(kind: str, record_id: str, user_id: str | None) -> dict[str, Any]:
    """A finished call of the household, answered at a station of user_id."""
    return {
        "id": record_id,
        "kind": kind,
        "started": 1000.0,
        "status": "missed",
        "participants": [
            {"id": "ext", "remote": True, "user_id": None},
            {"id": "st_kid", "remote": False, "user_id": user_id},
        ],
    }


@pytest.mark.parametrize(
    ("areas", "expected"),
    [
        (["history"], ["call"]),
        (["history", "phone"], ["call", "landline"]),
        (["history", "cameras"], ["call", "door"]),
        (None, ["call", "landline", "door"]),
    ],
)
async def test_call_log_follows_phone_and_camera_areas(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_user: MockUser,
    hass_read_only_access_token: str,
    restrict: Restrict,
    areas: list[str] | None,
    expected: list[str],
) -> None:
    """Landline calls need the phone area, the door sign needs the cameras."""
    await restrict(areas)
    manager = hass.data[DOMAIN]["session_manager"]
    user_id = hass_read_only_user.id
    manager.call_log._records[:0] = [
        _record("call", "call", user_id),
        _record("phone", "landline", user_id),
        _record("door_sign", "door", user_id),
    ]
    client = await hass_ws_client(access_token=hass_read_only_access_token)
    card = Card(client, "st_kid")
    await card.cmd("chatassistant/register", station_id="st_kid", name="Tablet")
    answer = await card.cmd("chatassistant/call_log/list", station_id="st_kid")
    assert [r["id"] for r in answer["result"]["records"]] == expected
    export = await manager.async_export_user_data(user_id)
    assert [r["id"] for r in export["call_log"]] == expected


async def test_call_log_areas_leave_administrators_alone(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_admin_user: MockUser,
    entry: MockConfigEntry,
) -> None:
    """A stored restriction does not narrow an administrator's call log."""
    hass.config_entries.async_update_entry(
        entry,
        options={**entry.options, "user_areas": {hass_admin_user.id: ["history"]}},
    )
    await hass.async_block_till_done()
    manager = hass.data[DOMAIN]["session_manager"]
    manager.call_log._records[:0] = [
        _record("phone", "landline", None),
        _record("door_sign", "door", None),
    ]
    card = Card(await hass_ws_client(), "st_admin")
    await card.cmd("chatassistant/register", station_id="st_admin", name="Desk")
    answer = await card.cmd("chatassistant/call_log/list", station_id="st_admin")
    assert [r["id"] for r in answer["result"]["records"]] == ["landline", "door"]
