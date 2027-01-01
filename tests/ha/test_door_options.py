from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, Mock, patch

import pytest
from test_config_flow_coverage import _add_entry, _open_step
from test_door_dialog import PIPELINE, PROFILE
from test_live_doorbell import _setup
from test_live_transcripts import _card

from custom_components.chatassistant import websocket
from custom_components.chatassistant.config_flow import ChatAssistantOptionsFlow
from custom_components.chatassistant.config_flow_steps.calls import CallsOptionsMixin
from custom_components.chatassistant.door_flow import default_flow
from custom_components.chatassistant.doorbell import VISIT_TYPES
from homeassistant import components
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.data_entry_flow import FlowManagerIndexView
from homeassistant.helpers.storage import Store


@pytest.mark.parametrize(
    "filename", ["strings.json", "translations/de.json", "translations/en.json"]
)
async def test_door_texts(hass: HomeAssistant, filename: str) -> None:
    """Every field, section and mode has a label in both languages."""
    path = Path(__file__).parents[2] / "custom_components/chatassistant" / filename
    catalog = json.loads(path.read_text(encoding="utf-8"))
    steps = catalog["options"]["step"]
    entry = _add_entry(hass, doorbell_profiles=[PROFILE], door_pipeline="saved")
    assert set(steps["doors"]["menu_options"]) == {
        "doorbell",
        "door_assistant",
        "door_dialog",
        "init",
    }
    for page in ("door_assistant", "door_dialog"):
        form = await _open_step(hass, entry.entry_id, page)
        if page == "door_dialog":
            form = await hass.config_entries.options.async_configure(
                form["flow_id"], {}
            )
        # Exercise HA's actual selector serialization, including nested rule lists.
        view = FlowManagerIndexView(hass.config_entries.options)
        json.dumps(view._prepare_result_json(form)["data_schema"])
        labels = steps[form["step_id"]]
        for key, field in form["data_schema"].schema.items():
            if key in labels.get("sections", {}):
                section = labels["sections"][key]
                assert section["name"]
                assert set(field.schema.schema) == set(section["data"])
            else:
                assert labels["data"][key]
        hass.config_entries.options.async_abort(form["flow_id"])
    for key in ("dialog_mode", "door_expect", "door_action", "door_route"):
        assert all(catalog["selector"][key]["options"].values())
    classic = steps["door_assistant"]
    assert "Ollama" in classic["sections"]["advanced"]["description"]
    editor = steps["doorbell_edit"]
    advanced = editor["sections"]["advanced"]
    assert "FFmpeg" in advanced["data_description"]["dialog_url"]
    assert "FFmpeg" not in editor["data_description"]["dialog_mode"]
    assert (
        not {"dialog_replies_de", "dialog_flow", "dialog_faces"} & editor["data"].keys()
    )
    assert {"dialog_targets", "dialog_pipeline"} <= editor["data"].keys()


async def test_classic_migration(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, hass_storage: dict[str, Any]
) -> None:
    """Reopen old card data with offline targets, preserving private account binding."""
    entry = _add_entry(
        hass, door_ai=True, door_pipeline="test", advanced={"door_keep": True}
    )
    store = Store[dict[str, Any]](hass, 1, "chatassistant.door", private=True)
    old = {
        "enabled": True,
        "knowledge": "Public",
        "quick": "Please wait",
        "snapshot": True,
        "auto_station": "demo_offline",
        "chat_id": "-55",
        "account": 42,
        "bot": "demo",
        "senders": ["21", "22"],
    }
    await store.async_save(old)
    hass.config.components.add("assist_pipeline")
    monkeypatch.setattr(
        components,
        "assist_pipeline",
        SimpleNamespace(async_get_pipelines=lambda _: [PIPELINE]),
        raising=False,
    )
    submit = hass.config_entries.options.async_configure
    form = await _open_step(hass, entry.entry_id, "door_assistant")
    fields = form["data_schema"]({})
    assert fields["door_ai"] and fields["advanced"]["door_keep"]
    assert "enabled" not in fields
    assert fields["unknown"]["route"] == "chat"
    assert fields["unknown"]["knowledge"] == "Public"
    assert fields["telegram"] == "demo/-55"
    assert fields["auto_station"] == "demo_offline"
    assert (await submit(form["flow_id"], {}))["type"] is FlowResultType.CREATE_ENTRY
    assert hass_storage["chatassistant.door"]["data"] == old
    assert entry.options == {
        "door_ai": True,
        "door_pipeline": "test",
        "door_keep": True,
    }

    # Migrate all five profiles without detaching unavailable entities or senders.
    common = {"enabled": True, "knowledge": "Info", "quick": "Wait"}
    old["visits"] = {
        "unknown": {"route": "chat"},
        "appointment": {
            **common,
            "route": "echo",
            "target": "media_player.demo",
            "keywords": "Test",
            "calendar": "calendar.demo",
        },
        "parcel": {
            **common,
            "route": "push",
            "target": "mobile_app_demo",
            "keywords": "Box",
            "dropoff": "Garage",
            "labels": "package",
            "label_sensor": "sensor.demo",
            "shipment": "binary_sensor.demo",
        },
        "shopping": {
            **common,
            "route": "",
            "start": "12:00",
            "end": "13:00",
            "keywords": "Food",
        },
        "private": {
            **common,
            "route": "ring",
            "faces": True,
            "face_sensor": "sensor.demo_face",
            "trained": "Demo",
        },
    }
    await store.async_save(old)
    form = await _open_step(hass, entry.entry_id, "door_assistant")
    await submit(form["flow_id"], {"back": True})
    assert hass_storage["chatassistant.door"]["data"] == old
    hass.config_entries.options.async_abort(form["flow_id"])
    # A new group requires a fresh sender list even if both use the same bot.
    bot = SimpleNamespace(bot=SimpleNamespace(username="demo", id=42))
    available = {"demo/-77": bot}
    with (
        patch(
            "custom_components.chatassistant.config_flow_steps.calls.door_bots",
            return_value=available,
        ),
        patch.object(websocket, "door_bots", return_value=available),
    ):
        form = await _open_step(hass, entry.entry_id, "door_assistant")
        changed = await submit(form["flow_id"], {"telegram": "demo/-77"})
        assert changed["errors"] == {"base": "door_invalid_chat"}
        assert not changed["data_schema"]({})["senders"]
        assert hass_storage["chatassistant.door"]["data"] == old
        result = await submit(
            form["flow_id"], {"telegram": "demo/-77", "senders": "33"}
        )
        assert result["type"] is FlowResultType.CREATE_ENTRY, result.get("errors")
        updated = hass_storage["chatassistant.door"]["data"]
        assert updated["chat_id"] == "-77" and updated["senders"] == ["33"]
        assert updated["visits"] == old["visits"]
    hass.config.components.remove("assist_pipeline")


@pytest.mark.parametrize(
    ("option", "card"), [(True, False), (False, True), (False, False)]
)
async def test_no_implicit_activation(
    hass: HomeAssistant, option: bool, card: bool, hass_storage: dict[str, Any]
) -> None:
    entry = _add_entry(hass, door_ai=option, door_pipeline="offline")
    store = Store[dict[str, Any]](hass, 1, "chatassistant.door", private=True)
    await store.async_save({"enabled": card, "knowledge": "Public", "quick": ""})
    form = await _open_step(hass, entry.entry_id, "door_assistant")
    values = form["data_schema"]({})
    assert not values["door_ai"] and not values["snapshot"]
    assert not values["telegram"] and not values["auto_station"]
    for kind in VISIT_TYPES:
        assert not values[kind].get("enabled")
        assert values[kind]["route"] in ("none", "ring")
    await hass.config_entries.options.async_configure(form["flow_id"], {})
    assert entry.options["door_ai"] is option
    assert entry.options["door_pipeline"] == "offline"
    assert hass_storage["chatassistant.door"]["data"]["enabled"] is card


async def test_station_and_telegram(hass: HomeAssistant, hass_ws_client: Any) -> None:
    entry = await _setup(hass)
    runtime = entry.runtime_data
    await _card(hass_ws_client, "demo", "Demo")
    manager = runtime.session_manager
    store = manager.doorbells.settings
    submit = hass.config_entries.options.async_configure
    form = await _open_step(hass, entry.entry_id, "door_assistant")
    fid = form["flow_id"]
    for data, error in (
        ({"load_chats": True}, "door_chat_unavailable"),
        ({"unknown": {"route": "push"}}, "door_invalid_target"),
        ({"shopping": {"start": "29:00"}}, "door_settings_invalid"),
    ):
        result = await submit(fid, data)
        assert result["errors"] == {"base": error}
    module = SimpleNamespace(
        _user_id=321,
        async_stop=AsyncMock(),
        async_list_chats=AsyncMock(
            return_value=[{"id": "-55", "name": "Demo", "kind": "group"}]
        ),
    )
    runtime.messenger_hub.modules["telegram"] = module
    loaded = await submit(fid, {"load_chats": True})
    assert loaded["data_schema"]({"telegram": "-55"})["telegram"] == "-55"
    assert not await store.async_load()
    values = {"telegram": "-55", "unknown": {"route": "chat"}, "auto_station": "demo"}
    invalid = await submit(fid, values.copy())
    assert invalid["errors"] == {"base": "door_invalid_chat"}
    with patch.object(manager.doorbells, "visit", Mock()) as visit:
        visit.stop.side_effect = lambda: setattr(manager.doorbells, "visit", None)
        result = await submit(fid, {**values, "senders": "12, 34"})
        visit.stop.assert_called_once()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    saved = await store.async_load()
    assert saved["account"] == 321 and saved["senders"] == ["12", "34"]
    assert saved["auto_station"] == "demo"
    assert not {"telegram", "visits", "senders", "account"} & entry.options.keys()
    await hass.async_block_till_done()
    await hass.config_entries.async_unload(entry.entry_id)


async def test_custom_flow(hass: HomeAssistant) -> None:
    entry = await _setup(hass, doorbell_profiles=[{**PROFILE, "assistant": {}}])
    flows = entry.runtime_data.session_manager.doorbells.flows
    submit = hass.config_entries.options.async_configure
    default = await default_flow(hass, {})

    async def open_editor() -> Any:
        form = await _open_step(hass, entry.entry_id, "door_dialog")
        return await submit(form["flow_id"], {"profile": "front"})

    page = await open_editor()
    stale = await open_editor()
    assert page["step_id"] == "door_dialog_edit"
    # HA 2026.2 needs selector dictionaries before the form is serialized.
    step_fields = page["data_schema"].schema["steps"].config["fields"]
    rule_fields = step_fields["rules"]["selector"]["object"]["fields"]
    for group in (step_fields, rule_fields):
        assert all(isinstance(field["selector"], dict) for field in group.values())
    fields = page["data_schema"]({})
    fid = page["flow_id"]
    assert fields["steps"] == default["steps"]
    fields["steps"] = deepcopy(fields["steps"])
    fields["steps"][0]["text"] = "Test?"
    fields["auto_repeat"] = False
    invalid = await submit(fid, {**fields, "start": "missing"})
    assert invalid["errors"] == {"base": "door_flow_target"}
    invalid = await submit(fid, {**fields, "steps": []})
    assert invalid["errors"] == {"base": "door_flow_invalid"}
    preview = await submit(
        fid, {**fields, "action": "preview", "current": "who", "answer": "DHL"}
    )
    assert preview["description_placeholders"]["detail"] == "signature"
    preview = await submit(fid, {**fields, "action": "preview", "answer": "DHL\nja"})
    assert preview["description_placeholders"]["detail"] == "who → signature → help"
    invalid = await submit(fid, {**fields, "action": "preview", "answer": "x" * 501})
    assert invalid["errors"] == {"base": "door_flow_invalid"}
    assert not (await flows.access("front", default))["custom"]
    saved = await submit(fid, {**fields, "back": True})
    assert saved["step_id"] == "doors"
    hass.config_entries.options.async_abort(fid)
    record = await flows.access("front", default)
    assert record["custom"] and record["flow"]["steps"][0]["text"] == "Test?"
    assert not record["flow"]["auto_repeat"]
    conflict = await submit(stale["flow_id"], {"action": "reset"})
    assert conflict["errors"] == {"base": "door_flow_conflict"}
    hass.config_entries.options.async_abort(stale["flow_id"])
    page = await open_editor()
    await submit(page["flow_id"], {"action": "reset"})
    assert not (await flows.access("front", default))["custom"]
    assert "steps" not in entry.options
    await hass.config_entries.async_unload(entry.entry_id)


async def test_private_status(
    hass: HomeAssistant, hass_ws_client: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    entry = await _setup(hass, door_ai=True, door_pipeline="test")
    doors = entry.runtime_data.session_manager.doorbells
    card = await _card(hass_ws_client, "demo", "Demo")
    profile = doors.profiles[0]

    async def check(*missing: str, first: str = "", mode: str = "assisted") -> None:
        reply = await card.cmd("chatassistant/door_flow", action="status")
        assert reply["result"] == [
            {
                "id": profile.id,
                "name": profile.name,
                "mode": mode,
                # Cards from before the full list read only this single key.
                "missing": first or next(iter(missing), ""),
                "missing_all": list(missing),
            }
        ]

    await check("disabled", "no_pipeline")
    await doors.settings.async_save({"enabled": True, "knowledge": "Private"})
    await check("no_pipeline", first="pipeline")
    pipeline = SimpleNamespace(**vars(PIPELINE), conversation_engine=None)
    hass.config.components.add("assist_pipeline")
    monkeypatch.setitem(
        sys.modules,
        "homeassistant.components.assist_pipeline",
        SimpleNamespace(async_get_pipelines=lambda _: [pipeline]),
    )
    # The chosen one is gone: another one can be chosen only if there is one.
    doors.options = {**doors.options, "door_pipeline": "gone"}
    await check("pipeline")
    pipeline.tts_engine = None
    await check("no_pipeline", first="pipeline")
    doors.options = {**doors.options, "door_pipeline": "test"}
    # Everything that is missing shows up at once.
    pipeline.tts_engine = None
    pipeline.stt_language = None
    await check("voice", "speech", "agent", "local")
    # Also before the classic AI is switched on.
    await doors.settings.async_save({"enabled": False})
    await check("disabled", "voice", "speech", "agent", "local")
    with patch.object(doors.settings, "async_load", side_effect=OSError):
        await check("storage", "voice", "speech", "agent", "local")
    await doors.settings.async_save({"enabled": True})
    pipeline.tts_engine = "tts.demo"
    pipeline.stt_language = "en"
    await check("agent", "local")
    registry = er.async_get(hass)
    pipeline.conversation_engine = registry.async_get_or_create(
        "conversation", "ollama", "demo"
    ).entity_id
    with patch.object(websocket, "transcript_agent_supported", return_value=True):
        await check("local")
        pipeline.tts_engine = registry.async_get_or_create(
            "tts", "wyoming", "demo"
        ).entity_id
        pipeline.stt_engine = registry.async_get_or_create(
            "stt", "wyoming", "demo"
        ).entity_id
        await check()
    profile.assistant = {"mode": "autonomous"}
    everything = ("connection", "serial", "own_pipeline")
    await check(*everything, first="pipeline", mode="autonomous")
    profile.assistant["url"] = "ws://user@example.invalid"
    await check(*everything, first="pipeline", mode="autonomous")
    profile.assistant.update(url="ws://example.invalid", pipeline="test")
    await check("serial", first="connection", mode="autonomous")
    profile.assistant["serial"] = "test"
    await check(mode="autonomous")
    # Its status does not depend on the file of the classic AI.
    with patch.object(doors.settings, "async_load", side_effect=OSError):
        await check(mode="autonomous")
    profile.assistant["mode"] = "off"
    await check(mode="off")
    profile.enabled = False
    assert (await card.cmd("chatassistant/door_flow", action="status"))["result"] == []
    hass.config.components.remove("assist_pipeline")
    await hass.config_entries.async_unload(entry.entry_id)


async def test_profile_preserves_offline_options(hass: HomeAssistant) -> None:
    """A mode switch must not discard a disconnected pipeline, replies or sensors."""
    previous = {
        **PROFILE["assistant"],
        "flow": "custom",
        "replies": {"de": ["Einen Moment"], "en": ["One moment"]},
        "presence": ["person.demo"],
        "rings": True,
        "transcript": True,
    }
    entry = _add_entry(hass, doorbell_profiles=[{**PROFILE, "assistant": previous}])
    page = await _open_step(hass, entry.entry_id, "doorbell")
    submit = hass.config_entries.options.async_configure
    edit = await submit(page["flow_id"], {"profile_action": "front"})
    assert edit["data_schema"]({})["dialog_pipeline"] == "test"
    targets = edit["data_schema"].schema["dialog_targets"].config["options"]
    assert targets[0]["label"].startswith("example · ")
    await submit(edit["flow_id"], {"dialog_mode": "off"})
    assert {**previous, "mode": "off"}.items() <= entry.options["doorbell_profiles"][0][
        "assistant"
    ].items()


async def test_camera_selection(hass: HomeAssistant) -> None:
    """Without cameras Back works. Multiple cameras use their display names."""
    entry = _add_entry(hass)
    page = await _open_step(hass, entry.entry_id, "doorbell")
    assert set(page["data_schema"].schema) == {"back"}
    submit = hass.config_entries.options.async_configure
    menu = await submit(page["flow_id"], {"back": True})
    assert menu["step_id"] == "doors"
    assert not entry.options
    for key, name in (("front", "Door"), ("side", "Door"), ("back", "Garden")):
        hass.states.async_set(f"camera.{key}", "idle", {"friendly_name": name})
    page = await submit(page["flow_id"], {"next_step_id": "doorbell"})
    selector = page["data_schema"].schema["doorbell_camera_entity"]
    labels = {item["value"]: item["label"] for item in selector.config["options"]}
    assert labels["camera.back"] == "Garden"
    assert labels["camera.front"] != labels["camera.side"]
    edit = await submit(page["flow_id"], {"doorbell_camera_entity": "camera.back"})
    assert edit["description_placeholders"]["name"] == "Garden"


async def test_doorbell_edit_without_schema(hass: HomeAssistant) -> None:
    """Pass through a form without a schema from the profile editor."""
    flow = ChatAssistantOptionsFlow()
    flow.hass = hass
    form = {
        "type": FlowResultType.FORM,
        "step_id": "doorbell_edit",
        "data_schema": None,
    }
    with patch.object(CallsOptionsMixin, "async_step_doorbell_edit", return_value=form):
        assert await flow.async_step_doorbell_edit() is form


async def test_replace_suggested_event(hass: HomeAssistant) -> None:
    """The suggested motion event must not filter out the selected ring."""
    entry = _add_entry(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("demo", "door")}
    )
    registry = er.async_get(hass)
    registry.async_get_or_create(
        "camera", "demo", "front", device_id=device.id, config_entry=entry
    )
    motion = registry.async_get_or_create(
        "event", "demo", "motion", device_id=device.id, config_entry=entry
    )
    hass.states.async_set(motion.entity_id, "idle", {"event_types": ["motion"]})
    hass.states.async_set("event.button", "idle", {"event_types": ["motion", "ding"]})
    page = await _open_step(hass, entry.entry_id, "doorbell")
    assert page["data_schema"]({})["advanced"]["trigger_event_type"] == "motion"
    await hass.config_entries.options.async_configure(
        page["flow_id"], {"trigger_entity": "event.button"}
    )
    trigger = entry.options["doorbell_profiles"][0]["trigger"]
    assert trigger["entity_id"] == "event.button"
    assert trigger["event_type"] == "ding"


async def test_first_door_setup(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One camera, no voice, then multiple voices and a deliberate opt-in."""
    entry = _add_entry(hass)
    hass.states.async_set("camera.demo", "idle", {"friendly_name": "Demo"})
    submit = hass.config_entries.options.async_configure
    page = await _open_step(hass, entry.entry_id, "doorbell")
    schema = page["data_schema"]
    assert set(schema.schema) == {"dialog_mode", "advanced", "trigger_entity", "back"}
    assert schema({})["dialog_mode"] == "off"
    assert page["description_placeholders"]["voice"]
    assert page["description_placeholders"]["alerts"]
    view = FlowManagerIndexView(hass.config_entries.options)
    json.dumps(view._prepare_result_json(page)["data_schema"])
    values = {
        "trigger_entity": "event.demo",
        "dialog_mode": "autonomous",
        "advanced": {"dialog_url": "ws://example.invalid"},
    }
    flow_id = page["flow_id"]
    assert (await submit(flow_id, values))["errors"] == {"base": "door_serial"}
    values["advanced"]["dialog_serial"] = "demo"
    assert (await submit(flow_id, values))["errors"] == {"base": "door_no_voice"}
    hass.config.components.add("assist_pipeline")
    pipelines = [PIPELINE, SimpleNamespace(**{**vars(PIPELINE), "id": "second"})]
    monkeypatch.setitem(
        sys.modules,
        "homeassistant.components.assist_pipeline",
        SimpleNamespace(async_get_pipelines=lambda _: pipelines),
    )
    choices = await submit(flow_id, values)
    assert choices["errors"] == {"base": "door_voice"}
    assert "dialog_pipeline" in choices["data_schema"].schema
    assert not entry.options
    await submit(flow_id, {**values, "dialog_pipeline": "second"})
    profile = entry.options["doorbell_profiles"][0]
    assert profile["assistant"]["pipeline"] == "second"
    assert profile["trigger"]["kind"] == "event"
    assert profile["assistant"]["targets"] == []
    assert profile["live"]["camera_entity"] == "camera.demo"
    hass.config.components.remove("assist_pipeline")


async def test_door_voice_disappears(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Never silently substitute a different voice when a form is open."""
    entry = _add_entry(hass, doorbell_profiles=[{**PROFILE, "assistant": {}}])
    hass.config.components.add("assist_pipeline")
    pipelines = [PIPELINE]
    monkeypatch.setitem(
        sys.modules,
        "homeassistant.components.assist_pipeline",
        SimpleNamespace(async_get_pipelines=lambda _: pipelines),
    )
    page = await _open_step(hass, entry.entry_id, "doorbell")
    submit = hass.config_entries.options.async_configure
    form = await submit(page["flow_id"], {"profile_action": "front"})
    pipelines[0] = SimpleNamespace(**{**vars(PIPELINE), "id": "other"})
    result = await submit(
        form["flow_id"],
        {
            "dialog_mode": "autonomous",
            "advanced": {"dialog_url": "ws://example.invalid", "dialog_serial": "demo"},
        },
    )
    assert result["errors"] == {"base": "door_voice_changed"}
    assert not entry.options["doorbell_profiles"][0]["assistant"]
    hass.config.components.remove("assist_pipeline")


async def test_disabled_door_keeps_unavailable_voice(hass: HomeAssistant) -> None:
    """A disabled profile retains its voice, scripts and poster while collapsed."""
    profile = {
        **PROFILE,
        "enabled": False,
        "actions": {"prepare_script": "script.prepare", "unlock_script": "script.open"},
        "poster": {"image_entity": "image.poster"},
    }
    entry = _add_entry(hass, doorbell_profiles=[profile])
    page = await _open_step(hass, entry.entry_id, "doorbell")
    submit = hass.config_entries.options.async_configure
    edit = await submit(page["flow_id"], {"profile_action": "front"})
    await submit(edit["flow_id"], {})
    saved = entry.options["doorbell_profiles"][0]
    assert saved["assistant"]["pipeline"] == "test"
    assert saved["poster"]["image_entity"] == "image.poster"
    assert saved["actions"] == profile["actions"]
    assert not saved["enabled"]


async def test_discovered_doorbell(hass: HomeAssistant) -> None:
    """Match the physical button and serial only to the same camera device."""
    entry = _add_entry(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={("eufy_security", "demo")},
        serial_number="demo",
    )
    registry = er.async_get(hass)
    registry.async_get_or_create(
        "camera", "eufy_security", "demo", device_id=device.id, config_entry=entry
    )
    button = registry.async_get_or_create(
        "binary_sensor",
        "eufy_security",
        "demo_button",
        device_id=device.id,
        config_entry=entry,
        translation_key="visitor",
    )
    form = await _open_step(hass, entry.entry_id, "doorbell")
    assert form["step_id"] == "doorbell_edit"
    assert "trigger_entity" not in form["data_schema"].schema
    defaults = form["data_schema"]({})["advanced"]
    assert list(form["data_schema"].schema["advanced"].schema.schema)[:2] == [
        "dialog_url",
        "dialog_serial",
    ]
    assert defaults["dialog_serial"] == "demo"
    assert defaults["trigger_entity"] == button.entity_id
    assert defaults["adapter"] == "eufy"
    assert not entry.options


async def test_ring_message_options(hass: HomeAssistant) -> None:
    from custom_components.chatassistant.texts import async_load_texts

    await async_load_texts(hass)
    entry = _add_entry(
        hass,
        doorbell_profiles=[{**PROFILE, "assistant": {}}],
        action_contacts=[
            {"module": "signal", "id": "demo", "name": "Demo", "account": "mock"}
        ],
    )
    page = await _open_step(hass, entry.entry_id, "doorbell")
    submit = hass.config_entries.options.async_configure
    edit = await submit(page["flow_id"], {"profile_action": "front"})
    # Without a label the form shows the bare field name.
    fields = {str(key) for key in edit["data_schema"].schema["advanced"].schema.schema}
    source = Path(__file__).parents[2] / "custom_components/chatassistant"
    for name in ("strings.json", "translations/de.json", "translations/en.json"):
        catalog = json.loads((source / name).read_text(encoding="utf-8"))
        labels = catalog["options"]["step"]["doorbell_edit"]["sections"]["advanced"]
        assert {"ring_picture", "ring_targets"} <= fields <= set(labels["data"])
    defaults = edit["data_schema"]({})["advanced"]
    assert not defaults["ring_picture"] and not defaults["ring_targets"]
    assert defaults["ring_cooldown"] == 60
    assert "{doorbell}" in defaults["ring_text"] and "{time}" in defaults["ring_text"]
    invalid = await submit(
        edit["flow_id"], {"advanced": {"ring_text": "{visitor.name}"}}
    )
    assert invalid["errors"]["ring_text"] == "ring_placeholder"
    result = await submit(
        edit["flow_id"],
        {
            "advanced": {
                "ring_text": "{doorbell} {time} {person} {visitor}",
                "ring_targets": ["mock:signal:demo"],
                "ring_picture": True,
                "ring_start": "8:00",
                "ring_end": "18:00",
            }
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY, result.get("errors")
    saved = entry.options["doorbell_profiles"][0]
    assert saved["ring_picture"]
    assert saved["ring_message"]["start"] == "08:00:00"
    assert saved["ring_message"]["end"] == "18:00:00"
    assert saved["ring_message"]["targets"] == ["mock:signal:demo"]


async def test_ring_link_option(hass: HomeAssistant) -> None:
    entry = _add_entry(
        hass,
        doorbell_profiles=[
            {**PROFILE, "assistant": {}, "actions": {"unlock_lock": "lock.demo"}}
        ],
        action_contacts=[
            {"module": "signal", "id": "demo", "name": "Demo", "account": "mock"}
        ],
    )
    submit = hass.config_entries.options.async_configure

    async def edit():
        page = await _open_step(hass, entry.entry_id, "doorbell")
        return await submit(page["flow_id"], {"profile_action": "front"})

    page = await edit()
    assert page["data_schema"]({})["advanced"]["ring_link"] is False
    await submit(
        page["flow_id"],
        {"advanced": {"unlock_script": "lock.demo", "ring_link": True}},
    )
    assert entry.options["doorbell_profiles"][0]["ring_message"]["link"]
    page = await edit()
    assert page["data_schema"]({})["advanced"]["ring_link"] is True
    await submit(page["flow_id"], {"advanced": {"ring_link": True}})
    assert not entry.options["doorbell_profiles"][0]["ring_message"]["link"]
    assert "ring_link" not in (await edit())["data_schema"]({})["advanced"]


async def test_ring_contacts_require_admin(hass, hass_read_only_user):
    """The doorbell editor also exposes the automation contact selection."""
    from homeassistant.components.http.const import KEY_HASS_USER
    from homeassistant.helpers.http import current_request

    entry = _add_entry(hass, doorbell_profiles=[PROFILE])
    page = await _open_step(hass, entry.entry_id, "doorbell")
    token = current_request.set({KEY_HASS_USER: hass_read_only_user})
    try:
        result = await hass.config_entries.options.async_configure(
            page["flow_id"], {"profile_action": "front"}
        )
        assert result["reason"] == "action_contacts_admin_only"
    finally:
        current_request.reset(token)
