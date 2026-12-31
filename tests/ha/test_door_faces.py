"""A known face shortens the conversation and must never do more than that."""

from __future__ import annotations

from datetime import timedelta
import sys
import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from test_config_flow_coverage import _add_entry, _open_step
from test_door_dialog import PIPELINE, PROFILE, _visit

from custom_components.chatassistant import door_dialog, door_flow
from custom_components.chatassistant.door import dialog as _dialog
from custom_components.chatassistant.door_faces import (
    face_sources,
    parse_names,
    recognized,
)
from custom_components.chatassistant.doorbell import DoorbellManager
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

FACE = "sensor.front_last_recognized_face"
SETTINGS = {"faces": [FACE], "face_names": {"erika": "Oma", "max": "Opa"}}


class Texts(dict[str, str]):
    def __missing__(self, key: str) -> str:
        return key


TEXTS = Texts(welcome="Hallo {name}, bis gleich.", welcome_away="Hallo {name}.")


def see(hass: HomeAssistant, value: str, age: float = 0, **attributes: Any) -> None:
    hass.states.async_set(
        FACE,
        value,
        attributes,
        force_update=True,
        timestamp=(dt_util.utcnow() - timedelta(seconds=age)).timestamp(),
    )


@pytest.mark.parametrize(
    ("value", "age", "attributes", "expected"),
    [
        ("Erika", 5, {}, ["Oma"]),
        (" erika ", 19, {}, ["Oma"]),
        ("Erika", 25, {}, []),
        ("Erika", -10, {}, ["Oma"]),
        ("Erika", -25, {}, []),
        ("Fremd", 0, {}, []),
        ("None", 0, {}, []),
        ("unavailable", 0, {"name": "Erika"}, []),
        ("2027-01-01T00:00:00+00:00", 0, {"sub_label": ["Erika", 0.9]}, ["Oma"]),
        ("1", 0, {"matches": [{"name": "max", "match": True}]}, ["Opa"]),
        ("1", 0, {"matches": [{"name": "max", "match": False}]}, []),
        # Other attributes may contain a camera or room of the same name
        ("1", 0, {"friendly_name": "Erika", "area": "Max"}, []),
        ("2", 0, {"names": ["max", "Erika", "Fremd"]}, ["Opa", "Oma"]),
    ],
)
async def test_recognized(
    hass: HomeAssistant,
    value: str,
    age: float,
    attributes: dict[str, Any],
    expected: list[str],
) -> None:
    see(hass, value, age, **attributes)
    assert recognized(hass, SETTINGS, time.time()) == expected


async def test_nobody_without_source_or_in_a_crowd(hass: HomeAssistant) -> None:
    now = time.time()
    assert recognized(hass, {}, now) == []
    assert recognized(hass, SETTINGS, now) == [], "the entity was removed"
    names = {"a": "A", "b": "B", "c": "C"}
    see(hass, "3", names=["a", "b", "c"])
    assert recognized(hass, {**SETTINGS, "face_names": names}, now) == []


def test_names() -> None:
    assert parse_names("erika = Oma\n\n Max \n") == {"erika": "Oma", "Max": "Max"}
    for bad in ("= Oma", "a = {{ x }}", "a = https://x.invalid", "a = " + "x" * 61):
        with pytest.raises(ValueError):
            parse_names(bad)
    with pytest.raises(ValueError):
        parse_names("\n".join(f"n{i}" for i in range(31)))


async def test_sources(hass: HomeAssistant) -> None:
    for entity_id in ("sensor.temperature", "event.front_ring", "light.face_name"):
        hass.states.async_set(entity_id, "1")
    assert face_sources(hass, []) == []
    # A renamed entity is still found by its original name
    renamed = er.async_get(hass).async_get_or_create(
        "sensor", "frigate", "x:front_recognized_face", suggested_object_id="besuch"
    )
    for entity_id in (renamed.entity_id, "image_processing.door", FACE, "sensor.own"):
        hass.states.async_set(entity_id, "x")
    expected = ["image_processing.door", "sensor.besuch", FACE]
    assert face_sources(hass, []) == expected
    assert "sensor.own" in face_sources(hass, ["sensor.own"])


async def _talk(
    hass: HomeAssistant,
    answers: list[str],
    *,
    home: bool = True,
    after_first: Any = None,
    **assistant: Any,
) -> SimpleNamespace:
    """Run one conversation and return everything that left the assistant."""
    manager = DoorbellManager(hass, lambda *_: 0)
    data = {**PROFILE["assistant"], **SETTINGS, "presence": ["person.test"]}
    data["targets"] = [*data["targets"], "media_player.hall"]
    profile = manager.configure(
        {
            "doorbell_profiles": [
                {
                    **PROFILE,
                    "assistant": {**data, **assistant},
                    "actions": {"unlock_script": "script.open"},
                }
            ]
        }
    )[0]
    hass.states.async_set("person.test", "home" if home else "not_home")
    seen = SimpleNamespace(steps=[], decisions=[], scripts=[], tts=[])
    hass.services.async_register("script", "turn_on", seen.scripts.append)
    hass.services.async_register("tts", "speak", lambda c: seen.tts.append(c.data))
    hass.bus.async_listen(
        "chatassistant_door_step", callback(lambda e: seen.steps.append(e.data))
    )

    @callback
    def decide(event: Any) -> None:
        seen.decisions.append(event.data["state"])
        if event.data["state"] == "requested":
            manager.dialog.decide(event.data["session"], False)

    hass.bus.async_listen("chatassistant_door_decision", decide)
    notifier = SimpleNamespace(
        registered_targets={"mobile_app_example": "test"},
        async_send_message=AsyncMock(),
    )
    hass.data["mobile_app"] = {
        "notify": notifier,
        "config_entries": {"test": SimpleNamespace(data={"device_name": "Example"})},
    }
    manager.save = AsyncMock()
    visit = _visit(manager, profile)
    visit.stop = MagicMock()
    dialog = manager.dialog = door_dialog.Dialog(visit)
    audio = AsyncMock()

    async def listen(seconds: int) -> tuple[bytes, float]:
        if after_first:
            after_first()
        return (b"\x01\x00" if answers[0] else b""), time.time()

    audio.listen.side_effect = listen
    speaker = MagicMock(supported_languages=["en"])
    speaker.async_get_tts_audio = AsyncMock(return_value=("wav", b"test"))

    async def transcribe(*_: Any) -> str:
        return answers.pop(0)

    with (
        patch.object(_dialog, "get_pipeline", return_value=PIPELINE),
        patch.object(_dialog, "vocabulary", return_value=TEXTS),
        patch.object(_dialog, "get_speaker", return_value=speaker),
        patch.object(_dialog, "open_audio") as transport,
        patch.object(_dialog, "Transcriber") as provider,
    ):
        transport.return_value.__aenter__.return_value = audio
        provider.return_value.async_transcribe_stream = transcribe
        await dialog.run()
        await hass.async_block_till_done()
    seen.said = [c.args[0] for c in speaker.async_get_tts_audio.await_args_list]
    seen.push = [c.args[0] for c in notifier.async_send_message.await_args_list]
    seen.saved = manager.save.await_count
    manager.dialog = None
    await manager.unload()
    return seen


async def test_greeting_at_home(hass: HomeAssistant) -> None:
    """The house is still asked, nothing opens and only phones see the name."""
    see(hass, "erika")
    result = await _talk(hass, [], transcript=True)
    assert result.said == ["Hallo Oma, bis gleich."]
    assert result.push == ["known\nface: Oma", "open"]
    assert result.decisions == ["requested", "no"]
    assert result.scripts == [] and result.saved == 0
    assert [t["message"] for t in result.tts] == ["known", "open"]
    assert "Oma" not in repr([result.steps, result.tts, result.decisions])
    assert "known" in [s["step"] for s in result.steps]


async def test_two_people(hass: HomeAssistant) -> None:
    see(hass, "2", names=["erika", "max"])
    result = await _talk(hass, [])
    assert result.said == ["Hallo Oma and Opa, bis gleich."]


async def test_greeting_while_away(hass: HomeAssistant) -> None:
    see(hass, "erika")
    result = await _talk(hass, ["nein"], home=False)
    assert result.said == ["Hallo Oma.", "message", "goodbye"]
    assert result.push == ["known\nface: Oma"]
    assert result.decisions == [] and result.scripts == []


async def test_late_recognition(hass: HomeAssistant) -> None:
    """The camera needed until after the first question."""
    result = await _talk(hass, ["Ich bin es"], after_first=lambda: see(hass, "erika"))
    assert result.said == ["who", "Hallo Oma, bis gleich."]


@pytest.mark.parametrize(
    ("face", "answers", "said"),
    [
        ("Fremd", ["Besuch", "oben"], ["who", "whom", "wait"]),
        ("unavailable", ["Besuch", "oben"], ["who", "whom", "wait"]),
        # A parcel is still a parcel, whoever brings it
        ("late", ["DHL", "ja"], ["who", "signature", "help"]),
        ("late", ["Stopp"], ["who"]),
    ],
)
async def test_usual_dialog(
    hass: HomeAssistant, face: str, answers: list[str], said: list[str]
) -> None:
    late = (lambda: see(hass, "erika")) if face == "late" else None
    if not late:
        see(hass, face)
    result = await _talk(hass, answers, after_first=late)
    assert result.said == said
    assert "Oma" not in repr(result.push)


async def test_custom_flow_without_question(hass: HomeAssistant) -> None:
    """The house is only asked if the flow does so at all."""
    flow = door_flow.standard(TEXTS)
    for step in flow["steps"]:
        step.pop("decision", None)
    see(hass, "erika")
    with patch.object(
        door_flow.DoorFlows, "access", AsyncMock(return_value={"flow": flow})
    ):
        result = await _talk(hass, [], flow="custom")
    assert result.said == ["Hallo Oma, bis gleich."] and result.decisions == []


async def test_options(hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch) -> None:
    entry = _add_entry(hass, doorbell_profiles=[{**PROFILE, "assistant": {}}])
    hass.config.components.add("assist_pipeline")
    monkeypatch.setitem(
        sys.modules,
        "homeassistant.components.assist_pipeline",
        SimpleNamespace(async_get_pipelines=lambda _: [PIPELINE]),
    )
    submit = hass.config_entries.options.async_configure

    async def open_form() -> Any:
        page = await _open_step(hass, entry.entry_id, "doorbell")
        return await submit(page["flow_id"], {"profile_action": "front"})

    def fields(page: Any) -> set[str]:
        advanced = page["data_schema"].schema["advanced"].schema.schema
        return {str(key) for key in advanced if "face" in str(key)}

    def saved() -> dict[str, Any]:
        return entry.options["doorbell_profiles"][0]["assistant"]

    # Face recognition is offered only when a source exists.
    page = await open_form()
    assert not fields(page)

    see(hass, "x")
    page = await open_form()
    assert len(fields(page)) == 3
    values = {
        "trigger_entity": "binary_sensor.test_ring",
        "camera_entity": "camera.example",
        "dialog_faces": [FACE],
        "dialog_face_names": "erika = Oma",
        "dialog_face_seconds": 30,
    }
    bad = await submit(
        page["flow_id"], {"advanced": {**values, "dialog_face_names": "a = <b>"}}
    )
    assert bad["errors"] == {"dialog_face_names": "dialog_face_names_invalid"}
    await submit(page["flow_id"], {"advanced": values})
    expected = {"faces": [FACE], "face_names": {"erika": "Oma"}, "face_seconds": 30}
    assert expected.items() <= saved().items()

    # The source is gone: no error, and the choice survives saving the form
    hass.states.async_remove(FACE)
    page = await open_form()
    assert not fields(page)
    values = {k: v for k, v in values.items() if "face" not in k}
    await submit(page["flow_id"], {"advanced": values})
    assert expected.items() <= saved().items()
    hass.config.components.remove("assist_pipeline")
