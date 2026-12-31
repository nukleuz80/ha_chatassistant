from __future__ import annotations

import asyncio
from datetime import datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest
from test_live_announce import _setup

from custom_components.chatassistant import announce
from custom_components.chatassistant.announce import VOLUME_DEFAULTS, VolumePlan
from homeassistant.components.media_player import MediaPlayerEntityFeature
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.data_entry_flow import FlowResultType

ECHO = "media_player.test_speaker"
OPTIONS = {
    **VOLUME_DEFAULTS,
    "announce_volume_enabled": True,
    "announce_quiet_from": "22:00:00",
    "announce_quiet_to": "07:00:00",
}


def test_levels() -> None:
    plan = VolumePlan.from_options(OPTIONS)
    assert plan
    for clock, expected in {
        "06:59": None,
        "07:00": 6,
        "17:59": 6,
        "18:00": 5,
        "19:00": 4,
        "20:00": 3,
        "21:59": 3,
        "22:00": None,
    }.items():
        assert plan.level(datetime.fromisoformat("2026-01-02T" + clock)) == expected
    late = VolumePlan.from_options(
        dict(OPTIONS, announce_quiet_from="01:00", announce_volume_start="23:00")
    )
    assert late and late.level(datetime(2026, 1, 2, 0, 15)) == 4
    midnight = VolumePlan.from_options(dict(OPTIONS, announce_quiet_from="07:00"))
    assert midnight and midnight.level(datetime(2026, 1, 2, 0, 15)) == 6
    assert VolumePlan.from_options({}) is None
    assert VolumePlan.from_options(VOLUME_DEFAULTS) is None
    for invalid in [True, 11, 0, None, "6", 3.5, 2]:
        assert (
            VolumePlan.from_options(dict(OPTIONS, announce_volume_day=invalid)) is None
        )


def test_dst() -> None:
    plan = VolumePlan.from_options(
        dict(
            OPTIONS,
            announce_quiet_from="",
            announce_quiet_to="",
            announce_volume_start="01:00",
        )
    )
    assert plan
    zone = ZoneInfo("Europe/Berlin")
    assert plan.level(datetime(2026, 3, 29, 3, tzinfo=zone)) == 3
    for fold in (0, 1):
        assert plan.level(datetime(2026, 10, 25, 2, tzinfo=zone, fold=fold)) == 4


async def test_schedule_flow(hass: HomeAssistant) -> None:
    entry = await _setup(hass, xplora_announce=True)
    assert entry.runtime_data.session_manager.scheduled_announcements is None
    flows = hass.config_entries.options
    flow = await flows.async_init(entry.entry_id)

    async def submit(**data):
        return await flows.async_configure(flow["flow_id"], data)

    await submit(next_step_id="notifications")
    form = await submit(next_step_id="announce")
    assert form["data_schema"]({})["announce_volume_enabled"] is False
    values = {
        "show_user_name": False,
        "announce_volume_enabled": True,
        "announce_quiet_from": "22:00:00",
    }
    assert (await submit(**values))["errors"]["base"] == "announce_quiet_pair"
    review = await submit(**values, announce_quiet_to="07:00:00")
    assert list(review["menu_options"]) == [
        "announce_save",
        "announce_schedule",
        "announce_exceptions",
        "announce",
        "announce_back",
    ]
    assert "announce_volume_enabled" not in entry.options
    form = await submit(next_step_id="announce_schedule")
    assert form["data_schema"]({}) == {**VOLUME_DEFAULTS, "back": False}
    for key, value in [
        ("announce_volume_day", 2),
        ("announce_volume_start", "23:00:00"),
        ("announce_volume_min", 2.5),
    ]:
        assert (await submit(**{**VOLUME_DEFAULTS, key: value}))["errors"]
    review = await submit(
        announce_volume_day=10, announce_volume_min=1, announce_volume_start="19:00:00"
    )
    assert "19:00" in review["description_placeholders"]["volume"]
    assert "announce_volume_enabled" not in entry.options
    assert (await submit(next_step_id="announce_save"))[
        "type"
    ] is FlowResultType.CREATE_ENTRY
    assert entry.options["announce_volume_day"] == 10
    assert entry.options["announce_volume_min"] == 1
    assert entry.options["xplora_announce"] is True
    assert entry.options["show_user_name"] is False
    await hass.async_block_till_done()
    await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize(
    ("scenario", "expected"),
    [
        ("conference", [0.5, "notify", 0.237]),
        ("ordinary", [0.3, "notify", 0.237]),
        ("normal", [0.4, "notify", 0.237]),
        ("manual", [0.4, "notify"]),
        ("music_started", [0.4, "notify"]),
        ("timeout", [0.4]),
        ("write_failed", [0.4, 0.237]),
        ("answered", [0.4, 0.237]),
        ("burst", [0.4, "notify", 0.237] * 2),
        ("playing", []),
        ("muted", []),
        ("group", []),
        ("quiet", []),
        ("same", ["notify"]),
        ("disabled", ["notify"]),
        ("quiet_after_set", [0.4, 0.237]),
        ("failure", [0.4, "notify", 0.237]),
        ("unload", [0.4, "notify", 0.237]),
        ("parallel", [0.4, "notify", 0.237] * 2),
    ],
)
async def test_automatic_volume(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, scenario: str, expected: list
) -> None:
    now = datetime(2026, 1, 1, 23 if scenario == "quiet" else 19)
    monkeypatch.setattr(announce, "dt_util", SimpleNamespace(now=lambda: now))
    calls = []
    spoken = asyncio.Event()
    attrs = {
        "supported_features": MediaPlayerEntityFeature.VOLUME_SET,
        "is_volume_muted": scenario == "muted",
        "group_members": [ECHO, "media_player.other"] if scenario == "group" else [],
    }

    def update(volume):
        hass.states.async_set(
            ECHO,
            "playing" if scenario == "playing" else "idle",
            {**attrs, "volume_level": volume},
        )

    async def volume_set(call: ServiceCall):
        nonlocal now
        assert call.data["entity_id"] == ECHO
        calls.append(call.data["volume_level"])
        if scenario == "timeout":
            return
        update(calls[-1])
        if scenario == "write_failed" and len(calls) == 1:
            raise TimeoutError
        if scenario == "answered":
            manager._sessions.pop("test", None)
        if scenario == "quiet_after_set":
            now = now.replace(hour=22)

    async def notify(call: ServiceCall):
        calls.append("notify")
        spoken.set()
        if scenario == "music_started":
            hass.states.async_set(ECHO, "playing", {**attrs, "volume_level": 0.4})
            update(0.4)
        if scenario == "burst" and len(calls) == 5:
            assert call.data["message"] == "summary"
        if scenario == "manual":
            update(0.8)
            update(0.4)
        if scenario == "failure":
            raise RuntimeError("private")

    options = OPTIONS if scenario != "disabled" else {}
    if scenario in ("conference", "ordinary"):
        options = {
            **OPTIONS,
            "announce_volume_exceptions": ["conference"],
            "announce_volume_echos": {
                ECHO: {"announce_volume_day": 5, "announce_volume_min": 2}
            },
        }
    entry = await _setup(hass, announce_echos=[ECHO], **options)
    # The setup brings the real media player actions along.
    hass.services.async_register("media_player", "volume_set", volume_set)
    hass.services.async_register("notify", "alexa_media", notify)
    manager = entry.runtime_data.session_manager
    update(0.4 if scenario == "same" else 0.237)
    if scenario != "unload":
        async def speech(*_args) -> None:
            # Real speech takes seconds; let queued state events arrive first
            # (older HA cores dispatch listeners asynchronously).
            for _ in range(5):
                await asyncio.sleep(0)

        monkeypatch.setattr(announce, "_wait_for_speech", speech)
    if scenario == "answered":
        manager._sessions["test"] = SimpleNamespace(state="ringing")
        manager.announce_call("A", "B", "audio", session_id="test")
    elif scenario in ("conference", "ordinary"):
        manager.announce_call("A", "B", "video", conference=scenario == "conference")
    elif scenario == "burst":
        for _ in range(4):
            manager.scheduled_announcements.submit(
                [ECHO, ECHO], "text", lambda: True, kind="xplora", summary="summary"
            )
    else:
        manager.announce_call("A", "B", "audio")
    if scenario == "parallel":
        manager.announce_call("A", "B", "audio")
    if scenario == "unload":
        await asyncio.wait_for(spoken.wait(), 2)
        await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert calls == expected


def test_echo_levels_and_daytime_exceptions() -> None:
    options = {
        **OPTIONS,
        "announce_volume_exceptions": ["video", "xplora"],
        "announce_volume_echos": {
            ECHO: {"announce_volume_day": 4, "announce_volume_min": 1},
            "bad": {"announce_volume_day": 2, "announce_volume_min": 3},
        },
    }
    plan = VolumePlan.from_options(options)
    assert plan
    now = datetime(2026, 1, 1, 21)
    assert plan.level(now, entity=ECHO, kind="audio") == 1
    assert plan.level(now, entity=ECHO, kind="conference") == 1
    assert plan.level(now, entity="bad", kind="audio") == 3
    for kind in ("video", "xplora"):
        assert plan.level(now, kind=kind) == 6
        assert plan.level(now, entity=ECHO, kind=kind) == 4
        assert plan.level(now.replace(hour=22), entity=ECHO, kind=kind) is None
    assert VolumePlan.from_options(dict(options, announce_volume_enabled=False)) is None


async def test_exceptions_flow(hass: HomeAssistant) -> None:
    entry = await _setup(hass, announce_echos=[ECHO], **OPTIONS)
    flows = hass.config_entries.options
    flow = await flows.async_init(entry.entry_id)

    async def submit(**data):
        return await flows.async_configure(flow["flow_id"], data)

    await submit(next_step_id="notifications")
    await submit(next_step_id="announce")
    await submit(show_user_name=True, announce_volume_enabled=True)
    form = await submit(next_step_id="announce_exceptions")
    assert form["data_schema"]({}) == {"announce_volume_exceptions": [], "back": False}
    form = await submit(announce_volume_exceptions=["conference"], echo=ECHO)
    assert form["data_schema"]({})["custom"] is False
    for day in (1, 3.5):
        result = await submit(
            custom=True, announce_volume_day=day, announce_volume_min=2
        )
        assert result["errors"]
    pair = {"announce_volume_day": 4, "announce_volume_min": 2}
    await submit(custom=True, **pair)
    assert "announce_volume_echos" not in entry.options
    await submit(next_step_id="announce_save")
    assert entry.options["announce_volume_echos"] == {ECHO: pair}
    assert entry.options["announce_volume_exceptions"] == ["conference"]
    await hass.async_block_till_done()
    flow = await flows.async_init(entry.entry_id)
    await submit(next_step_id="notifications")
    await submit(next_step_id="announce")
    await submit(show_user_name=True, announce_volume_enabled=True)
    await submit(next_step_id="announce_exceptions")
    form = await submit(announce_volume_exceptions=[], echo=ECHO)
    assert form["data_schema"]({}) == {"custom": True, **pair, "back": False}
    await submit(custom=False)
    await submit(next_step_id="announce_save")
    assert entry.options["announce_volume_echos"] == {}
    assert entry.options["announce_volume_exceptions"] == []
    await hass.async_block_till_done()
    await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize("from_review", [True, False])
async def test_back_keeps_volume_plan(hass: HomeAssistant, from_review: bool) -> None:
    """Save from either the announcement form or its review and keep navigating."""
    entry = await _setup(hass)
    api = hass.config_entries.options
    flow = await api.async_init(entry.entry_id)
    flow_id = flow["flow_id"]
    await api.async_configure(flow_id, {"next_step_id": "notifications"})
    await api.async_configure(flow_id, {"next_step_id": "announce"})
    result = await api.async_configure(
        flow_id,
        {
            "announce_volume_enabled": True,
            "advanced": {"announce_conference_text": "Test"},
            "back": not from_review,
        },
    )
    if from_review:
        assert result["step_id"] == "announce_review"
        result = await api.async_configure(flow_id, {"next_step_id": "announce_back"})
    assert result["step_id"] == "notifications"
    assert entry.options["announce_conference_text"] == "Test"
    assert entry.options["announce_volume_enabled"] is True
    await hass.async_block_till_done()
    main = await api.async_configure(flow_id, {"next_step_id": "init"})
    assert main["step_id"] == "init"
    api.async_abort(flow_id)
