"""Tests for the composed SessionManager submodules (E1e / #164)."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock

from custom_components.chatassistant.const import CONF_GLOBAL_REACHABILITY
from custom_components.chatassistant.session import (
    CallCoordinator,
    ConferenceCoordinator,
    RemoteLink,
    StationRegistry,
    TranscriptCoordinator,
)
from custom_components.chatassistant.session_manager import SessionManager
from homeassistant.core import HomeAssistant


def test_session_manager_composition_and_global_reachability(
    hass: HomeAssistant,
) -> None:
    """SessionManager composes all five coordinators and preserves global_reachability."""
    manager = SessionManager(hass)
    assert isinstance(manager.stations, StationRegistry)
    assert isinstance(manager.conference, ConferenceCoordinator)
    assert isinstance(manager.calls, CallCoordinator)
    assert isinstance(manager.transcripts, TranscriptCoordinator)
    assert isinstance(manager.remote, RemoteLink)

    sent: list[dict[str, Any]] = []
    conn = MagicMock()
    conn.send_message = MagicMock(side_effect=lambda msg: sent.append(msg))
    manager.register_station("st_1", "Wohnzimmer", conn, user_id="u1")
    manager.set_station_subscription("st_1", 1)
    assert len(manager.list_stations()) == 1

    manager.update_config({CONF_GLOBAL_REACHABILITY: False})
    assert manager.global_reachability is False
    assert any(
        m.get("event", {}).get("event_type") == "global_reachability"
        and m.get("event", {}).get("enabled") is False
        for m in sent
    )

    assert manager.join_conference("st_1") is not None
    assert manager.is_conference_host("st_1", "hauskonferenz") is True
    manager.leave_conference("st_1")
    assert manager.current_transcript("st_1") is None
    assert isinstance(manager.get_ice_servers(local_only=True), list)
    manager.unregister_station("st_1")
