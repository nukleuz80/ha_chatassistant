"""Privacy-by-Default, retention TTLs, GDPR deletion/export, and options (v2.35.3)."""
from __future__ import annotations

from dataclasses import dataclass
import os
import time
from typing import Any
from unittest.mock import AsyncMock

from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_live_transcripts import DOMAIN, _card

from custom_components.chatassistant.const import (
    DEFAULT_CALL_LOG_DAYS,
    DEFAULT_SNAPSHOT_RETENTION_DAYS,
    DEFAULT_TRANSCRIPT_RETENTION_DAYS,
    SIGNAL_SUMMARY_UPDATED,
)
from custom_components.chatassistant.models import StationInfo
from custom_components.chatassistant.snapshots import snapshot_dir
from custom_components.chatassistant.transcripts import transcript_dir
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.setup import async_setup_component


async def _setup(hass: HomeAssistant, **options: Any) -> MockConfigEntry:
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={"ai_summary": False, "my_nabu_url": "https://me.ui.nabu.casa", **options},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def test_privacy_default_constants() -> None:
    """Default retention periods match the GDPR Privacy Policy."""
    assert DEFAULT_SNAPSHOT_RETENTION_DAYS == 14
    assert DEFAULT_TRANSCRIPT_RETENTION_DAYS == 30
    assert DEFAULT_CALL_LOG_DAYS == 90


async def test_snapshot_and_transcript_ttl_pruning_and_clear(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_admin_user: Any,
    monkeypatch: Any,
) -> None:
    """Expired snapshots (>14d) and transcripts (>30d) are pruned automatically."""
    entry = await _setup(hass, snapshot_retention_days=14, transcript_retention_days=30)
    await hass.async_block_till_done(wait_background_tasks=True)
    manager = hass.data[DOMAIN]["session_manager"]
    sdir = snapshot_dir(hass)
    tdir = transcript_dir(hass)
    sdir.mkdir(parents=True, exist_ok=True)
    tdir.mkdir(parents=True, exist_ok=True)
    # Other tests share the config dir; start from empty folders.
    for folder in (sdir, tdir):
        for leftover in folder.iterdir():
            if leftover.is_file():
                leftover.unlink()

    fixed_now = 1_760_000_000.0
    monkeypatch.setattr(time, "time", lambda: fixed_now)
    now = fixed_now
    old_snap = sdir / "snap_100_aaaaaaaaaaaaaaaa.jpg"
    new_snap = sdir / "snap_200_bbbbbbbbbbbbbbbb.jpg"
    old_snap.write_bytes(b"old")
    new_snap.write_bytes(b"new")
    os.utime(old_snap, (now - 16 * 86400, now - 16 * 86400))
    os.utime(new_snap, (now - 2 * 86400, now - 2 * 86400))

    old_tx = tdir / "call_100_aaaaaaaaaaaaaaaa.txt"
    new_tx = tdir / "call_200_bbbbbbbbbbbbbbbb.txt"
    old_tx.write_text("old transcript", encoding="utf-8")
    new_tx.write_text("new transcript", encoding="utf-8")
    os.utime(old_tx, (now - 35 * 86400, now - 35 * 86400))
    os.utime(new_tx, (now - 3 * 86400, now - 3 * 86400))

    await manager.transcript_index.async_add({"filename": old_tx.name, "station_ids": ["st1"]})
    await manager.transcript_index.async_add({"filename": new_tx.name, "station_ids": ["st1"]})

    res = await manager.async_prune_privacy_files()
    assert res == {"snapshots": 1, "transcripts": 1}
    assert not old_snap.exists() and new_snap.exists()
    assert not old_tx.exists() and new_tx.exists()
    listed = await manager.transcript_index.async_list("st1", everything=False)
    assert [i["filename"] for i in listed] == [new_tx.name]

    card = await _card(hass_ws_client, "st1", "Flur")
    try:
        r1 = await card.cmd("chatassistant/snapshots/clear")
        r2 = await card.cmd("chatassistant/transcripts/clear")
        assert r1["result"]["removed"] == 1
        assert r2["result"]["removed"] == 1
        assert not new_snap.exists()
        assert not new_tx.exists()
    finally:
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


async def test_call_log_delete_own_and_gdpr_export_and_overview(
    hass: HomeAssistant, hass_ws_client: Any, hass_admin_user: Any
) -> None:
    """Users can delete their own call log records and export their own GDPR data."""
    entry = await _setup(hass)
    manager = hass.data[DOMAIN]["session_manager"]
    manager.call_log.add_external(
        StationInfo("st_other", "Gast", user_id="other_user"),
        [{"timestamp": int(time.time() * 1000) - 5000, "peerName": "Geheim", "mode": "audio", "status": "connected", "duration": 10}],
        "browser",
    )
    other_id = manager.call_log.records(None, None, is_admin=True)[0]["id"]

    card = await _card(hass_ws_client, "st_me", "Buero")
    try:
        manager.call_log.add_external(
            manager.get_station("st_me"),
            [{"timestamp": int(time.time() * 1000), "peerName": "Oma", "mode": "video", "status": "connected", "duration": 25}],
            "browser",
        )
        own_id = next(
            r["id"]
            for r in manager.call_log.records("st_me", hass_admin_user.id, is_admin=False)
            if any(p.get("name") == "Oma" for p in r.get("participants", []))
        )

        # Cannot delete another user's entry via delete_own
        denied = await card.cmd(
            "chatassistant/call_log/delete_own",
            record_id=other_id,
            station_id="st_other",
        )
        assert denied["result"]["removed"] is False

        # Can delete own entry
        deleted = await card.cmd(
            "chatassistant/call_log/delete_own",
            record_id=own_id,
            station_id="st_me",
        )
        assert deleted["result"]["removed"] is True

        ov = await card.cmd("chatassistant/privacy/overview")
        assert ov["success"]
        assert ov["result"]["ice_privacy_mode"] == "no_google"
        assert "me.ui.nabu.casa" not in str(ov["result"])

        exp = await card.cmd("chatassistant/privacy/export_my_data")
        assert exp["success"]
        assert exp["result"]["user_id"] == hass_admin_user.id
        assert all(
            not any(p.get("name") == "Geheim" for p in r.get("participants", []))
            for r in exp["result"]["call_log"]
        )
    finally:
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


async def test_summary_sensor_privacy_hides_text(
    hass: HomeAssistant,
) -> None:
    """When summary_sensor_privacy is enabled, the summary sensor hides caller/summary."""
    entry = await _setup(hass, summary_sensor_privacy=True)
    registry = er.async_get(hass)
    entity_id = "sensor.chatassistant_hub_last_ai_call_summary"
    registered = registry.async_get(entity_id)
    assert registered.disabled_by is er.RegistryEntryDisabler.INTEGRATION
    assert hass.states.get(entity_id) is None
    registry.async_update_entity(entity_id, disabled_by=None)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    manager = hass.data[DOMAIN]["session_manager"]
    manager.last_call_summary = {
        "summary": "Sensibler Gesprächsinhalt",
        "caller": "Geheimer Anrufer",
        "timestamp": time.time(),
        "transcript": "Wortlaut",
        "agent_used": "conversation.home_assistant",
    }
    async_dispatcher_send(hass, SIGNAL_SUMMARY_UPDATED)
    await hass.async_block_till_done()

    state = hass.states.get(entity_id)
    assert state is not None
    assert state.state == "unknown"
    assert "Sensibler" not in str(state.attributes)
    assert "Geheimer Anrufer" not in str(state.attributes)
    assert state.attributes.get("privacy_protected") is True

    hass.config_entries.async_update_entry(
        entry,
        options={**entry.options, "summary_sensor_privacy": False},
    )
    await hass.async_block_till_done()
    state2 = hass.states.get(entity_id)
    assert state2 is not None
    assert "Sensibler" in state2.state


async def test_anonymize_notifications_masks_caller_names(
    hass: HomeAssistant,
) -> None:
    """anonymize_notifications removes caller & target names from Echo and Push."""
    await _setup(
        hass,
        anonymize_notifications=True,
        announce_echos=["media_player.echo_flur"],
        push_targets=["notify.mobile_app_phone"],
    )
    manager = hass.data[DOMAIN]["session_manager"]

    calls: list[tuple[str, str, dict[str, Any]]] = []

    async def fake_service(call: Any) -> None:
        calls.append((call.domain, call.service, dict(call.data)))

    hass.services.async_register("notify", "alexa_media", fake_service)
    hass.services.async_register("notify", "mobile_app_phone", fake_service)

    manager.announce_call("Geheimer Anrufer", "Wohnzimmer", "video")
    await manager.async_send_push_notification("Geheimer Anrufer", "wohnzimmer", "s1", "video")
    await hass.async_block_till_done()

    assert calls
    assert all("Geheimer Anrufer" not in str(payload) for _, _, payload in calls)


async def test_messenger_read_receipts_suppressed_by_default(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """Opening a chat does not send read receipts unless messenger_send_read_receipts is on."""
    entry = await _setup(hass)
    hub = hass.data[DOMAIN]["messenger_hub"]
    mark_read = AsyncMock()
    stop_mod = AsyncMock()

    @dataclass
    class _FakeMod:
        key: str = "fake"
        name: str = "fake"
        enabled: bool = True
        connected: bool = True
        async_mark_read: Any = mark_read
        async_stop: Any = stop_mod

    hub.modules["fake"] = _FakeMod()
    client = await hass_ws_client()

    await client.send_json({"id": 1, "type": "chatassistant/messenger/mark_read", "module": "fake", "chat_id": "c1"})
    r1 = await client.receive_json()
    assert r1["success"] and r1["result"]["suppressed"] is True
    assert mark_read.await_count == 0

    hass.config_entries.async_update_entry(
        entry,
        options={**entry.options, "messenger_send_read_receipts": True},
    )
    await hass.async_block_till_done()
    hass.data[DOMAIN]["messenger_hub"].modules["fake"] = _FakeMod()

    await client.send_json({"id": 2, "type": "chatassistant/messenger/mark_read", "module": "fake", "chat_id": "c1"})
    r2 = await client.receive_json()
    assert r2["success"] and r2["result"].get("suppressed") is not True
    assert mark_read.await_count == 1


async def test_options_flow_privacy_step(hass: HomeAssistant) -> None:
    """The options flow privacy step persists all v2.35.3 settings."""
    entry = await _setup(hass)
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "data_privacy"}
    )
    assert flow["type"] is FlowResultType.MENU
    assert "privacy" in flow["menu_options"]

    flow = await hass.config_entries.options.async_configure(flow["flow_id"], {"next_step_id": "privacy"})
    assert flow["type"] is FlowResultType.FORM and flow["step_id"] == "privacy"

    res = await hass.config_entries.options.async_configure(
        flow["flow_id"],
        {
            "ice_privacy_mode": "local_or_own_turn",
            "away_behavior": "auto_reject",
            "auto_snapshot_on_call": False,
            "snapshot_retention_days": 7,
            "transcript_retention_days": 14,
            "summary_sensor_privacy": True,
            "anonymize_notifications": True,
            "messenger_send_read_receipts": False,
            "clear_snapshots_now": False,
            "clear_transcripts_now": False,
        },
    )
    assert res["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["ice_privacy_mode"] == "local_or_own_turn"
    assert entry.options["away_behavior"] == "auto_reject"
    assert entry.options["snapshot_retention_days"] == 7
    assert entry.options["transcript_retention_days"] == 14
    assert entry.options["summary_sensor_privacy"] is True
    assert entry.options["anonymize_notifications"] is True
    assert entry.options["messenger_send_read_receipts"] is False
