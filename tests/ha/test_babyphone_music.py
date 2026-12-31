"""Sleep music of the baby monitor as Home Assistant entities."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

import pytest
from test_babyphone import MUSIC_STATE, PLAYLIST, command, music, music_events
from test_babyphone_server import REGISTER, UP, send
from test_live_call_log import _setup
from test_live_transcripts import Card, _card

from homeassistant.components.media_player.const import (
    MediaPlayerEntityFeature as Feature,
)
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

PLAYER = "media_player.chatassistant_hub_baby_monitor_music"
SWITCH = "switch.chatassistant_hub_baby_monitor_music"
QUIET = {**MUSIC_STATE, "playing": False, "remaining": 0, "title": ""}


@pytest.fixture
async def nursery(
    hass: HomeAssistant, hass_ws_client: Any
) -> AsyncGenerator[SimpleNamespace]:
    """Two devices in two nurseries."""
    entry = await _setup(hass)
    registry = er.async_get(hass)
    for entity in (PLAYER, SWITCH):
        registry.async_update_entity(entity, disabled_by=None)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    manager = entry.runtime_data.session_manager
    cards = [await _card(hass_ws_client, key, key) for key in ("cam", "twin")]

    async def start(card: Any, state: dict[str, Any] | None = MUSIC_STATE) -> None:
        assert await command(card, "start", token=card.station_id)
        assert await command(card, "ready", token=card.station_id)
        if state:
            await report(card, state)

    async def report(card: Any, state: dict[str, Any]) -> None:
        assert await command(card, "music_state", token=card.station_id, state=state)
        await hass.async_block_till_done()

    async def call(
        entity: str, action: str, user: str | None = None, **data: Any
    ) -> None:
        await hass.services.async_call(
            entity.split(".")[0],
            action,
            {"entity_id": entity, **data},
            blocking=True,
            context=Context(user_id=user),
        )

    async def sent(card: Any) -> list[dict[str, Any]]:
        await card.drain()
        found = [
            {key: e[key] for key in ("command", "volume") if key in e}
            for e in music_events(card, "music_command")
        ]
        card.events.clear()
        return found

    yield SimpleNamespace(
        manager=manager,
        monitors=manager.babyphones,
        cards=cards,
        start=start,
        report=report,
        call=call,
        sent=sent,
    )
    for card in cards:
        manager.babyphones.stop(card.station_id)
    await hass.async_block_till_done()


def states(hass: HomeAssistant) -> tuple[str, str]:
    return hass.states.get(PLAYER).state, hass.states.get(SWITCH).state


async def test_entities_follow_the_nursery(
    hass: HomeAssistant, nursery: SimpleNamespace
) -> None:
    """They show what the device reports, and nothing without one."""
    cam = nursery.cards[0]
    assert states(hass) == ("unavailable", "unavailable")
    await nursery.start(cam, None)
    assert states(hass) == ("unavailable", "unavailable"), "a device without music"
    await nursery.report(cam, {**MUSIC_STATE, "skip": True})
    assert states(hass) == ("playing", "on")
    state = hass.states.get(PLAYER)
    assert "media_title" in state.state_info["unrecorded_attributes"]
    player = state.attributes
    assert player["media_title"] == "Meeresrauschen"
    assert player["volume_level"] == 0.25
    skip = Feature.NEXT_TRACK | Feature.PREVIOUS_TRACK
    assert player["supported_features"] & skip == skip
    await nursery.report(cam, QUIET)
    assert states(hass) == ("idle", "off")
    player = hass.states.get(PLAYER).attributes
    assert "media_title" not in player
    assert not player["supported_features"] & skip
    # The player controls playback of the nursery's own selection.
    assert not player["supported_features"] & Feature.PLAY_MEDIA
    nursery.monitors.disconnect("cam")
    await hass.async_block_till_done()
    assert states(hass) == ("unavailable", "unavailable")
    with pytest.raises(HomeAssistantError) as err:
        hass.data["entity_components"]["switch"].get_entity(SWITCH)._command("play")
    assert err.value.translation_key == "babyphone_music_unavailable"
    assert await command(cam, "resume", token="cam")
    assert await command(cam, "ready", token="cam")
    await hass.async_block_till_done()
    assert states(hass) == ("unavailable", "unavailable")
    await nursery.report(cam, QUIET)
    assert states(hass) == ("idle", "off")


async def test_app_has_no_music(
    hass: HomeAssistant, hass_ws_client: Any, nursery: SimpleNamespace
) -> None:
    """A listening app neither enables the entities nor takes priority."""
    app = Card(await hass_ws_client(), "")
    assert await send(app, REGISTER) == {"weights": None}
    assert await send(app, UP)
    await hass.async_block_till_done()
    assert states(hass) == ("unavailable", "unavailable")
    cam = nursery.cards[0]
    await nursery.start(cam, QUIET)
    await nursery.call(SWITCH, "turn_on")
    assert await nursery.sent(cam) == [{"command": "play"}]
    nursery.monitors.stop("cam")
    await hass.async_block_till_done()
    assert states(hass) == ("unavailable", "unavailable")
    await app.ws.close()


async def test_commands_reach_the_nursery(
    hass: HomeAssistant, nursery: SimpleNamespace
) -> None:
    """Every action is one command, the limits of the device apply."""
    cam = nursery.cards[0]
    await nursery.start(cam, {**MUSIC_STATE, "skip": True})
    for entity, action, data in (
        (PLAYER, "media_play", {}),
        (PLAYER, "media_stop", {}),
        (PLAYER, "media_next_track", {}),
        (PLAYER, "media_previous_track", {}),
        (PLAYER, "volume_set", {"volume_level": 0.3}),
        (PLAYER, "volume_set", {"volume_level": 1}),
        (PLAYER, "volume_set", {"volume_level": 0}),
        (PLAYER, "volume_up", {}),
        (PLAYER, "volume_down", {}),
        (SWITCH, "turn_on", {}),
        (SWITCH, "turn_off", {}),
    ):
        await nursery.call(entity, action, **data)
    assert await nursery.sent(cam) == [
        {"command": "play"},
        {"command": "stop"},
        {"command": "next"},
        {"command": "previous"},
        {"command": "volume", "volume": 30},
        {"command": "volume", "volume": 40},
        {"command": "volume", "volume": 5},
        {"command": "volume", "volume": 30},
        {"command": "volume", "volume": 20},
        {"command": "play"},
        {"command": "stop"},
    ]
    # Only the device reports what really happened.
    assert states(hass) == ("playing", "on")
    with (
        patch.object(nursery.manager.get_station("cam"), "subscription_id", None),
        pytest.raises(HomeAssistantError),
    ):
        await nursery.call(SWITCH, "turn_on")
    with (
        patch.object(nursery.manager, "send_to_station", return_value=False),
        pytest.raises(HomeAssistantError) as err,
    ):
        await nursery.call(PLAYER, "media_stop")
    assert err.value.translation_key == "babyphone_music_unavailable"
    assert not await nursery.sent(cam)


async def test_player_cannot_target_itself(nursery: SimpleNamespace) -> None:
    """An old or manually supplied speaker choice cannot loop back to the hub."""
    cam = nursery.cards[0]
    await nursery.start(cam)
    assert not await music(cam, "start", token="cam", entity_id=PLAYER, **PLAYLIST)
    assert not await nursery.sent(cam)
    assert not nursery.monitors.speakers


async def test_two_nurseries(hass: HomeAssistant, nursery: SimpleNamespace) -> None:
    """The one that plays comes first, otherwise the one started first."""
    cam, twin = nursery.cards
    await nursery.start(cam, QUIET)
    await nursery.start(twin, QUIET)
    await nursery.call(SWITCH, "turn_on")
    assert await nursery.sent(cam) == [{"command": "play"}]
    await nursery.report(twin, {**MUSIC_STATE, "title": "Regen"})
    assert hass.states.get(PLAYER).attributes["media_title"] == "Regen"
    await nursery.call(SWITCH, "turn_off")
    assert await nursery.sent(twin) == [{"command": "stop"}]
    assert not await nursery.sent(cam)
    await nursery.report(cam, MUSIC_STATE)
    assert hass.states.get(PLAYER).attributes["media_title"] == MUSIC_STATE["title"]
    nursery.monitors.stop("cam")
    await hass.async_block_till_done()
    assert hass.states.get(PLAYER).attributes["media_title"] == "Regen"


async def test_restricted_user(
    hass: HomeAssistant, nursery: SimpleNamespace, hass_read_only_user: Any
) -> None:
    """Without the area for the baby monitor, the entity does not help either."""
    user = hass_read_only_user
    user.mock_policy({"entities": True})
    cam = nursery.cards[0]
    await nursery.start(cam)
    await nursery.manager.access.async_update({user.id: ["chat"]})
    for entity, action in ((PLAYER, "media_stop"), (SWITCH, "turn_off")):
        with pytest.raises(HomeAssistantError) as err:
            await nursery.call(entity, action, user.id)
        assert err.value.translation_key == "area_not_allowed"
    assert not await nursery.sent(cam)
    await nursery.manager.access.async_update({user.id: ["babyphone"]})
    await nursery.call(SWITCH, "turn_off", user.id)
    assert await nursery.sent(cam) == [{"command": "stop"}]


async def test_disabled_by_default(hass: HomeAssistant) -> None:
    """Nobody gets a control for the nursery without asking for it."""
    await _setup(hass)
    registry = er.async_get(hass)
    for entity, device_class in ((PLAYER, "speaker"), (SWITCH, "switch")):
        registered = registry.async_get(entity)
        assert registered.disabled_by is er.RegistryEntryDisabler.INTEGRATION
        assert registered.original_device_class == device_class
        assert registered.entity_category is None
        assert hass.states.get(entity) is None
