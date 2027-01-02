"""Autonomous visits use fake providers and a simulated Eufy server only."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager, nullcontext
from copy import deepcopy
from io import BytesIO
import math
import shutil
import struct
import sys
import threading
import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch
import wave

import pytest
from test_live_doorbell import _setup
from test_live_transcripts import Card, _card

from custom_components.chatassistant import door_audio, door_dialog, door_flow
from custom_components.chatassistant.const import CONF_DOORBELL_PROFILES
from custom_components.chatassistant.door import dialog as _dialog
from custom_components.chatassistant.door.audio import eufy
from custom_components.chatassistant.doorbell import DoorbellManager, DoorVisit
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError

PROFILE = {
    "id": "front",
    "trigger": {"entity_id": "binary_sensor.test_ring"},
    "live": {"camera_entity": "camera.example"},
    "assistant": {
        "mode": "autonomous",
        "serial": "test",
        "pipeline": "test",
        "targets": ["notify.mobile_app_example"],
        "delivery": "sensor.expected",
    },
}
PIPELINE = SimpleNamespace(
    id="test",
    language="de",
    tts_engine="tts.test",
    tts_language="de",
    tts_voice=None,
    stt_engine="stt.test",
    stt_language="de",
    name="Test",
)


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        *[
            (key, "signature")
            for key in [*door_flow.CARRIERS, "D H L", "D.P.D.", "Hermez", "Amazoon"]
        ],
        *[
            (f"DHL mit {key}", "help")
            for key in [*door_flow.HELP, "Post Ident", "Unterschrift!", "Nachnahmee"]
        ],
        ("Hier darf ich das Paket von der Tür abstellen.", "liability"),
        ("Hermes, darf ich das Paket vor der Tür abstellen?", "liability"),
        ("vor der Tuer?", "liability"),
        ("Hier", "whom"),
        ("Lieferung", "service"),
        ("Schwups", "whom"),
        ("Paket", "service"),
        ("", ""),
    ],
)
def test_lab_rules(answer: str, expected: str) -> None:
    flow = door_flow.standard(Identity())
    if answer:
        assert (
            door_flow.simulate(flow, "who", answer, False, english=True)["target"]
            == expected
        )
    else:
        assert door_flow.route(flow["steps"][0], answer) is None


@pytest.mark.parametrize(
    ("step", "answer", "target"),
    [
        ("who", "Hallo, hier ist Max. Ich möchte zu Felix.", "whom"),
        ("whom", "Zu Felix, der wohnt hier", "wait"),
        ("who", "Ich habe ein Paket für Sie", "service"),
        ("whom", "Ich habe hier ein Paket", "service"),
    ],
)
def test_parcel_routing(step: str, answer: str, target: str) -> None:
    flow = door_flow.standard(Identity())
    assert door_flow.simulate(flow, step, answer, False)["target"] == target


@pytest.mark.parametrize(
    ("answer", "accepted"),
    [
        *[
            (answer, True)
            for answer in (
                "Ja.",
                "Yes!",
                "Yeah.",
                "Ya.",
                "Yea",
                "Ja, bitte.",
                "Ja, gerne.",
                "Ja klar",
                "Jawohl!",
                "Yeah, bitte",
            )
        ],
        *[
            (answer, False)
            for answer in (
                "",
                "Ja, aber",
                "Ja, nein",
                "Ja, bitte nicht",
                "Ja und?",
                "Na ja",
                "Ja, wer ist da?",
                "Yeah, no",
                "Bitte",
                "Klar ist das nicht",
                "Я.",
                "No.",
            )
        ],
    ],
)
def test_only_a_clear_yes_is_a_consent(answer: str, accepted: bool) -> None:
    assert (door_flow.words(answer) in door_flow.YES) is accepted
    step = {"expect": "yes_no", "yes": "a", "no": "b"}
    assert (door_flow.route(step, answer) == "a") is accepted


def test_misheard_yes_stays_german() -> None:
    for answer in ("Yeah.", "Ya.", "Yea", "Yeah, bitte"):
        assert door_flow.Repetitions().check(answer) is None
    assert door_flow.Repetitions().check("Yes.") == "english"


@pytest.mark.parametrize(
    ("answer", "heard", "certain"),
    [
        ("De Ha El", ["dhl"], ["dhl"]),
        ("Hier ist de pe de", ["dpd"], ["dpd"]),
        ("Dichl.", ["dhl"], []),
        ("Lieferung von Dichl", ["dhl"], ["dhl"]),
        ("Mein Name ist Dichl", [], []),
        # Too close to ordinary words, names or another carrier
        *[
            (answer, [], [])
            for answer in (
                "Oops.",
                "Michael!",
                "Deal es.",
                "D h.",
                "Der PD",
                "DLS",
                "Paket von DLS",
                "Diehl",
            )
        ],
    ],
)
def test_carrier_variants(answer: str, heard: list[str], certain: list[str]) -> None:
    phrase = door_flow.words(answer)
    assert door_flow.carriers(phrase) == heard
    assert door_flow.carriers(phrase, certain=True) == certain


async def test_custom_parcel_keyword(hass: HomeAssistant) -> None:
    flows = door_flow.DoorFlows(hass)
    default = door_flow.standard(Identity())
    custom = deepcopy(default)
    rules = custom["steps"][0]["rules"]
    parcel = next(rule for rule in rules if rule["next"] == "service")
    parcel["keywords"].append("hier")
    await flows.access("front", default, "set", custom)
    stored = (await flows.access("front", default))["flow"]
    assert door_flow.simulate(stored, "who", "Hier", False)["target"] == "service"


def _visit(manager: DoorbellManager, profile: Any) -> DoorVisit:
    """A real visit without its timers, as the autonomous ring creates it."""
    visit = DoorVisit(manager, profile, "event")
    visit.auto.cancel()
    visit.deadline.cancel()
    visit.phase = "autonomous"
    visit.outcome = "unanswered"
    return visit


class Identity(dict[str, str]):
    def __missing__(self, key: str) -> str:
        return key


@pytest.mark.parametrize(
    "change",
    [
        {"next": "missing"},
        {"next": "who"},
        {"seconds": True},
        {"seconds": 31},
        {"text": ""},
        {"text": "x" * 301},
        {"text": "{{command}}"},
        {"text": "https://example.invalid"},
        {"action": "open"},
        {"rules": [{"keywords": [], "next": "wait"}]},
        {"rules": [{}]},
        {"rules": True},
        {"expect": "bad"},
        {"id": "wait"},
        {"timeout": None},
        {"retry": {}},
        {"requires_delivery": True},
        {"expect": "choice", "rules": []},
    ],
)
def test_validation(change: dict[str, Any]) -> None:
    flow = door_flow.standard(Identity())
    door_flow.validate(flow)
    flow["steps"][0].update(change)
    with pytest.raises(ValueError):
        door_flow.validate(flow)


async def test_services(hass: HomeAssistant) -> None:
    entry = await _setup(hass, doorbell_profiles=[PROFILE])

    async def call(action: str, **kwargs: Any) -> Any:
        return await hass.services.async_call(
            "chatassistant",
            "door_flow_" + action,
            {"profile_id": "front", **kwargs},
            blocking=True,
            return_response=True,
        )

    try:
        record = await call("get")
        assert not record["custom"]
        flow = record["flow"]
        flow["steps"][0]["text"] = "Hallo?"
        saved = await call("set", flow=flow, revision=0)
        assert saved["revision"] == 1 and saved["custom"]
        with pytest.raises(ServiceValidationError):
            await call("set", flow=flow, revision=0)
        with pytest.raises(ServiceValidationError):
            await call("set", flow={**flow, "schema": 2})
        assert await call("get") == saved
        reset = await call("reset", revision=1)
        assert reset["revision"] == 2 and reset["flow"] != flow
        doors = entry.runtime_data.session_manager.doorbells
        dialog = doors.dialog = door_dialog.Dialog(_visit(doors, doors.profiles[0]))
        dialog.decision = hass.loop.create_future()
        result = await hass.services.async_call(
            "chatassistant",
            "door_decision",
            {"session": dialog.session, "answer": False},
            blocking=True,
            return_response=True,
        )
        assert result == {"accepted": True} and dialog.decision.result() is False
        doors.dialog = None
        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(
                "chatassistant",
                "door_decision",
                {"session": "old", "answer": True},
                blocking=True,
            )
    finally:
        await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize(
    ("answers", "expected", "sensor"),
    [
        (
            ["DHL", "nein", "vor der Tür?", "Postident"],
            ["who", "signature", "drop", "liability", "help"],
            "dhl",
        ),
        (["Paket", "DHL", "nein"], ["who", "service", "signature", "help"], "ups"),
        (["DHL", "nein", ""], ["who", "signature", "drop", "end"], "dhl"),
        (["DHL", "ja"], ["who", "signature", "help"], "dhl"),
        (["DHL", "nein oder ja"], ["who", "signature", "help"], "dhl"),
        (["Paket von DHL mit Nachnamen"], ["who", "help"], "dhl"),
        (["", "wie bitte", ""], ["who", "retry", "retry", "end"], ""),
        (["was"] * 4, ["who"] * 4 + ["help"], ""),
        (["wie bitte", "nein", "Stopp"], ["consent", "consent", "who"], ""),
        (
            ["was"] * 3 + ["DHL", "was", "ja"],
            ["who"] * 4 + ["signature"] * 2 + ["help"],
            "",
        ),
        (["", ""], ["who", "retry", "end"], ""),
        (["ja", "DHL", "ja"], ["consent", "who", "signature", "help"], ""),
        (["nein", "Stopp"], ["consent", "who"], ""),
        # A German "Ja" that the speech engine wrote in English stays German.
        (
            ["Yeah.", "DHL", "nein", ""],
            ["consent", "who", "signature", "drop", "end"],
            "dhl",
        ),
        (["Ja, gerne.", "Stopp"], ["consent", "who"], ""),
        (["Ja, aber nicht speichern", "Stopp"], ["consent", "who"], ""),
        (["Ja, nein", "Stopp"], ["consent", "who"], ""),
        # A garbled carrier is understood, but alone it never clears a drop-off.
        (["Dichl.", "nein"], ["who", "signature", "help"], "dhl"),
        (["Paket von Dichl", "nein", ""], ["who", "signature", "drop", "end"], "dhl"),
        (["Geheim", "Erdgeschoss"], ["who", "whom", "wait"], ""),
    ],
)
async def test_dialog(
    hass: HomeAssistant, answers: list[str], expected: list[str], sensor: str
) -> None:
    profile = deepcopy(PROFILE)
    profile["actions"] = {"unlock_script": "script.example"}
    profile["push"] = {"unlock": True, "targets": ["notify.mobile_app_ring"]}
    scripts = []
    pushes = []
    hass.services.async_register("script", "turn_on", scripts.append)
    hass.services.async_register("notify", "mobile_app_ring", pushes.append)
    profile["assistant"]["transcript"] = expected[0] == "consent"
    if expected[-1] == "wait":
        profile["assistant"]["flow"] = "custom"
        profile["assistant"]["presence"] = ["person.example"]
        hass.states.async_set("person.example", "home")
    manager = DoorbellManager(hass, lambda *_: 0)
    manager.save = AsyncMock()
    manager.configure({"doorbell_profiles": [profile]})
    if profile["assistant"].get("flow") == "custom":
        flow = door_flow.standard(Identity())
        await manager.flows.access("front", flow, "set", flow)
    hass.states.async_set("sensor.expected", sensor)
    played = []
    messages = []
    steps = []
    decisions = []
    hass.bus.async_listen(
        "chatassistant_door_step", callback(lambda e: steps.append(e.data))
    )
    hass.services.async_register(
        "notify", "mobile_app_example", lambda c: messages.append(c.data["message"])
    )

    async def decide(event: Any) -> None:
        decisions.append(event.data)
        if event.data["state"] == "requested":
            assert manager.dialog
            with pytest.raises(ValueError):
                manager.dialog.decide("old", True)
            manager.dialog.decide(event.data["session"], True)
            with pytest.raises(ValueError):
                manager.dialog.decide(event.data["session"], False)

    hass.bus.async_listen("chatassistant_door_decision", decide)
    feed: list[dict[str, Any]] = []

    async def play(data: bytes, started: Callable[[], None]) -> None:
        if manager.visit and not feed:
            manager.visit.watchers["station"] = feed.append
        started()
        played.append(data.decode())

    async def synthesize(text: str, *args: Any) -> tuple[str, bytes]:
        return "wav", text.encode()

    speaker = MagicMock()
    speaker.get_entity.return_value.async_get_tts_audio = synthesize

    audio = AsyncMock()
    audio.play.side_effect = play
    audio.listen.return_value = (b"pcm", time.time())
    with (
        patch.object(_dialog, "get_pipeline", return_value=PIPELINE),
        patch.object(_dialog, "vocabulary", return_value=Identity()),
        patch.object(_dialog, "get_speaker", speaker.get_entity),
        patch.object(_dialog, "open_audio") as transport,
        patch.object(_dialog, "Transcriber") as transcriber,
    ):
        transport.return_value.__aenter__.return_value = audio
        transcriber.return_value.async_transcribe_stream = AsyncMock(
            side_effect=answers
        )
        hass.states.async_set("binary_sensor.test_ring", "off")
        hass.states.async_set("binary_sensor.test_ring", "on")
        await hass.async_block_till_done()
        await asyncio.gather(*manager.dialog_tasks)
        await hass.async_block_till_done()
        transport.return_value.__aexit__.assert_awaited_once()
    assert played == expected
    (push,) = pushes
    assert [a["action"] for a in push.data["data"]["actions"]] == ["URI"]
    assert not manager._unlocks
    assert scripts == []
    assert len(messages) == sum(bool(a) for a in answers) - sum(
        s["step"] == "repeat" for s in steps
    ) + int(expected[-1] == "wait")
    assert all(step["presence"] is True for step in steps)
    assert "Geheim" not in repr([messages, steps, decisions])
    assert {"K", "B", "E", "F", "ended"} <= {s["step"] for s in steps}
    if expected[-1] == "wait":
        assert [d["state"] for d in decisions] == ["requested", "yes"]
    consent = answers[0] in ("ja", "Yeah.", "Ja, gerne.")
    assert manager.save.await_count == int(consent)
    # The stations see each step; the sentence only after the visitor's yes.
    activities = {event["activity"] for event in feed}
    assert {"listen", "busy"} <= activities <= {"", "play", "listen", "busy"}
    assert feed[-1]["phase"] == "ended" and feed[-1]["activity"] == ""
    assert feed[-1]["transcript_consent"] is consent
    sentences = [e["visitor_sentence"] for e in feed if "visitor_sentence" in e]
    later = [a for a in answers[1:] if a]
    assert set(sentences) <= set(later)
    assert bool(sentences) is (consent and bool(later))
    carrier = any(door_dialog.carriers(door_dialog.words(a)) for a in answers)
    assert feed[-1]["outcome"] == (
        "parcel" if carrier else "visitor" if any(answers) else "unanswered"
    )
    assert manager.visit is None
    await manager.unload()


@pytest.mark.parametrize("slow", ["decision", "drain", "save", "notify"])
async def test_finish_after_conversation(
    hass: HomeAssistant, slow: str, caplog: pytest.LogCaptureFixture
) -> None:
    manager = DoorbellManager(hass, lambda *_: 0)
    profile = manager.configure({"doorbell_profiles": [deepcopy(PROFILE)]})[0]
    profile.unlock_script = "script.door_open"
    profile.timeout_s = 0.05
    steps = []
    unsub = hass.bus.async_listen(
        "chatassistant_door_step", callback(lambda e: steps.append(e.data["step"]))
    )

    async def talk(dialog: door_dialog.Dialog, *_: Any) -> bool:
        dialog.entries.append({"text": "private"})
        return True

    async def decision() -> None:
        # The indoor decision may legitimately outlast the visitor timeout.
        await asyncio.sleep(0.08)

    manager.save = AsyncMock(side_effect=TimeoutError if slow == "save" else None)
    with (
        patch.object(_dialog, "get_pipeline", return_value=PIPELINE),
        patch.object(_dialog, "vocabulary", return_value=Identity()),
        patch.object(_dialog, "open_audio"),
        patch.object(_dialog.Dialog, "interactive", talk),
        patch.object(_dialog.Dialog, "ask_inside", side_effect=decision) as ask,
        patch.object(
            door_dialog.Dialog,
            "drain",
            side_effect=[
                TimeoutError if slow == "drain" else None,
                TimeoutError if slow == "notify" else None,
            ],
        ) as drain,
    ):
        manager._ring(profile, {"event_id": "ring"}, test=False)
        await asyncio.gather(*manager.dialog_tasks)
        await hass.async_block_till_done()
    assert steps[-1] == "ended" and "failed" not in steps
    assert drain.await_count == 2
    manager.save.assert_awaited_once()
    ask.assert_awaited_once()
    if slow == "decision":
        assert "TimeoutError" not in caplog.text
    else:
        assert f"finish/{slow} (TimeoutError)" in caplog.text
        assert ("save_failed" if slow == "save" else "delivery_failed") in steps
    unsub()
    assert manager.visit is manager.dialog is None
    await manager.unload()


@pytest.mark.parametrize("language", ["de", "en"])
@pytest.mark.parametrize(
    "mode",
    ["no_opener", "opener", "custom_no_opener", "custom_fallback_no_opener"],
)
async def test_no_open_question_without_opener(
    hass: HomeAssistant, language: str, mode: str
) -> None:
    """Standard flow (including custom fallback) skips open-door question without opener."""
    hass.config.language = language
    manager = DoorbellManager(hass, lambda *_: 0)
    raw = deepcopy(PROFILE)
    raw["assistant"] = {
        **raw["assistant"],
        "targets": ["notify.mobile_app_example", "media_player.example"],
    }
    if mode == "opener":
        raw["actions"] = {"unlock_script": "script.door_open"}
    elif mode in ("custom_no_opener", "custom_fallback_no_opener"):
        raw["assistant"] = {**raw["assistant"], "flow": "custom"}
    profile = manager.configure({"doorbell_profiles": [raw]})[0]
    hass.states.async_set("person.example", "home")
    woke: list[tuple[str, float]] = []
    manager.on_question = lambda prof, seconds: woke.append((prof.id, seconds))
    messages: list[str] = []
    spoken_inside: list[str] = []
    hass.services.async_register(
        "notify", "mobile_app_example", lambda c: messages.append(c.data["message"])
    )
    hass.services.async_register(
        "tts", "speak", lambda c: spoken_inside.append(c.data["message"])
    )
    decisions: list[str] = []

    async def decide(event: Any) -> None:
        decisions.append(event.data["state"])
        if event.data["state"] == "requested" and manager.dialog:
            manager.dialog.decide(event.data["session"], True)

    unsub_dec = hass.bus.async_listen("chatassistant_door_decision", decide)
    pipeline = SimpleNamespace(
        id="test",
        language=language,
        tts_engine="tts.test",
        tts_language=language,
        tts_voice=None,
        stt_engine="stt.test",
        stt_language=language,
    )
    played: list[str] = []

    async def play(data: bytes, started: Callable[[], None]) -> None:
        started()
        played.append(data.decode())

    async def synthesize(text: str, *args: Any) -> tuple[str, bytes]:
        return "wav", text.encode()

    speaker = MagicMock()
    speaker.get_entity.return_value.async_get_tts_audio = synthesize
    audio = AsyncMock()
    audio.play.side_effect = play
    audio.listen.return_value = (b"pcm", time.time())
    answers = ["Max Mustermann", "Anna"] if language == "de" else ["John Doe", "Anna"]
    if mode == "custom_no_opener":
        custom_flow = {
            "schema": 1,
            "start": "wait",
            "steps": [
                {
                    "id": "wait",
                    "text": "Wait here" if language == "en" else "Bitte warten",
                    "expect": "end",
                    "decision": True,
                }
            ],
        }
        await manager.flows.access(
            "front", door_flow.standard(Identity()), "set", custom_flow
        )

    try:
        with (
            patch.object(_dialog, "get_pipeline", return_value=pipeline),
            patch.object(_dialog, "get_speaker", speaker.get_entity),
            patch.object(_dialog, "open_audio") as transport,
            patch.object(_dialog, "Transcriber") as transcriber,
        ):
            transport.return_value.__aenter__.return_value = audio
            transcriber.return_value.async_transcribe_stream = AsyncMock(
                side_effect=answers
            )
            manager._ring(profile, {"event_id": "ring"}, test=False)
            await asyncio.gather(*manager.dialog_tasks)
            await hass.async_block_till_done()

        open_text = (
            "Should the door be opened?"
            if language == "en"
            else "Soll die Tür geöffnet werden?"
        )
        wait_text = (
            "Wait here"
            if mode == "custom_no_opener" and language == "en"
            else "Bitte warten"
            if mode == "custom_no_opener"
            else "Please wait a moment."
            if language == "en"
            else "Bitte warten Sie einen Moment."
        )
        assert played[-1] == wait_text
        assert all(
            "open" not in line.casefold() and "geöffnet" not in line.casefold()
            for line in played
        )
        expect_question = mode in ("opener", "custom_no_opener")
        assert (open_text in messages) is expect_question
        assert (open_text in spoken_inside) is expect_question
        assert decisions == (["requested", "yes"] if expect_question else [])
        assert woke == ([("front", _dialog.QUESTION_S)] if expect_question else [])
    finally:
        unsub_dec()
        assert manager.visit is manager.dialog is None
        await manager.unload()


@pytest.mark.parametrize("reason", ["unload", "accept", "timeout"])
async def test_abort(hass: HomeAssistant, reason: str) -> None:
    manager = DoorbellManager(hass, lambda *_: 0)
    profile = manager.configure({"doorbell_profiles": [PROFILE]})[0]
    started = asyncio.Event()
    closed = asyncio.Event()

    @asynccontextmanager
    async def channel(*args: Any) -> AsyncIterator[Any]:
        try:
            started.set()
            yield MagicMock()
        finally:
            closed.set()

    async def wait(*args: Any) -> bool:
        await asyncio.Future()
        return False

    if reason == "timeout":
        profile.timeout_s = 0.01
    with (
        patch.object(_dialog, "get_pipeline", return_value=PIPELINE),
        patch.object(_dialog, "vocabulary", return_value=Identity()),
        patch.object(_dialog, "open_audio", channel),
        patch.object(_dialog.Dialog, "converse", wait),
    ):
        manager._ring(profile, {"event_id": "a"}, test=False)
        await asyncio.wait_for(started.wait(), 2)
        manager._ring(profile, {"event_id": "b"}, test=False)
        assert manager.visit and manager.visit.event_id == "a"
        if reason == "accept":
            manager.visit.stop("accepted")
        if reason == "timeout":
            await asyncio.wait_for(closed.wait(), 2)
        await manager.unload()
        assert closed.is_set() and not manager.dialog_tasks


@pytest.mark.parametrize("shared,stops", [(False, 0), (True, 0), (True, 1), (True, 2)])
async def test_stream(
    hass: HomeAssistant, shared: bool, stops: int, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("DEBUG", logger=door_audio.__name__)
    ws = MagicMock()
    ws.closed = False
    messages: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
    messages.put_nowait(
        {"type": "version", "minSchemaVersion": 13, "maxSchemaVersion": 23}
    )
    commands = []
    sent_at = {}

    async def send(data: dict[str, Any]) -> None:
        command = data["command"]
        if command == "device.start_talkback" and command in sent_at:
            assert time.monotonic() - sent_at[command] >= 0.99
        sent_at[command] = time.monotonic()
        commands.append(command)
        early_stop = (
            command == "device.start_talkback" and commands.count(command) <= stops
        )
        if not early_stop and command.startswith(("device.start_", "device.stop_")):
            verb, kind = command[7:].split("_")
            for serial in ("other", "test"):
                messages.put_nowait(
                    {
                        "type": "event",
                        "event": {
                            "source": "device",
                            "serialNumber": serial,
                            "event": kind
                            + (" started" if verb == "start" else " stopped"),
                        },
                    }
                )
        messages.put_nowait(
            {
                "type": "result",
                "messageId": data["messageId"],
                "success": True,
                "result": {
                    "state": {"devices": ["test"]},
                    "livestreaming": shared,
                    "talkbackOngoing": stops == 1
                    and commands.count("device.is_talkback_ongoing") == 1,
                    "commands": [
                        "start_livestream",
                        "stop_livestream",
                        "start_talkback",
                        "stop_talkback",
                    ],
                },
            }
        )

        if early_stop:
            device = {"source": "device", "serialNumber": "test"}
            if stops == 2:
                event = {
                    **device,
                    "event": "command result",
                    "command": "start_talkback",
                    "returnCode": -114 if commands.count(command) == 1 else -106,
                    "customData": "private-payload",
                }
                messages.put_nowait({"type": "event", "event": event})
            messages.put_nowait(
                {"type": "event", "event": {**device, "event": "talkback stopped"}}
            )

    ws.send_json = send
    ws.receive_json = messages.get
    started = MagicMock()
    with (
        patch.object(eufy, "async_get_clientsession") as client,
        patch.object(eufy, "encode", return_value=[b"frame"]) as encode,
        pytest.raises(door_audio.TalkbackStoppedBeforeStart)
        if stops == 2
        else nullcontext(),
    ):
        client.return_value.ws_connect.return_value.__aenter__.return_value = ws
        async with door_audio.open_audio(
            hass, {"serial": "test", "url": "ws://example.invalid"}
        ) as audio:
            await audio.play(b"audio", started)
    assert ("device.stop_livestream" in commands) is not shared
    assert commands.count("device.start_livestream") == 1
    if stops == 1:
        assert commands.count("device.is_talkback_ongoing") == 2
        assert "talkback still active" in caplog.text
        assert (
            commands.index("device.start_talkback")
            == commands.index("device.is_talkback_ongoing") + 2
        )
    encode.assert_awaited_once()
    assert commands.count("device.start_talkback") == (2 if stops else 1)
    if stops:
        assert caplog.text.count("retrying in 1 s") == 1
    if stops == 2:
        assert "outcome=busy" in caplog.text
        assert "private-payload" not in caplog.text
        assert "outcome=someone responding" in caplog.text
        assert "talkback stopped before start twice" in caplog.text
        assert "device.stop_talkback" not in commands
        assert "device.talkback_audio_data" not in commands
        started.assert_not_called()
        return
    assert commands.count("device.talkback_audio_data") == 1
    assert commands.count("device.stop_talkback") == 1
    assert sent_at["device.start_talkback"] - sent_at["device.start_livestream"] >= 0.49
    started.assert_called_once()


@pytest.mark.parametrize("delay", [0.09, 1.2])
async def test_talkback_frame_pacing(
    hass: HomeAssistant, delay: float, caplog: pytest.LogCaptureFixture
) -> None:
    """One AAC-LC ADTS frame per WS command, with two frames of headroom."""
    caplog.set_level("DEBUG", logger=door_audio.__name__)
    # MPEG-4 AAC-LC, frequency index 8 (16 kHz), stereo, nine bytes per frame.
    frames = [bytes.fromhex("fff16080013ffc") + bytes([i, 0]) for i in range(7)]
    proc = MagicMock(returncode=0)
    proc.communicate = AsyncMock(return_value=(b"".join(frames), b""))
    now = 0.0
    sent = []
    ws = MagicMock(closed=False)
    messages: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
    ws.receive_json = messages.get

    async def advance(seconds: float) -> None:
        nonlocal now
        now += seconds

    async def send(data: dict[str, Any]) -> None:
        command = data["command"]
        if command == "device.talkback_audio_data":
            sent.append((now, bytes(data["buffer"])))
            await advance(delay if len(sent) == 3 else 0.005)
        else:
            event = (
                "talkback started"
                if command == "device.start_talkback"
                else "talkback stopped"
            )
            if event == "talkback stopped":
                assert now == pytest.approx((0.448 if delay < 1 else 1.466) + 0.3)
            messages.put_nowait(
                {
                    "type": "event",
                    "event": {
                        "source": "device",
                        "serialNumber": "test",
                        "event": event,
                    },
                }
            )
        messages.put_nowait(
            {
                "type": "result",
                "messageId": data["messageId"],
                "success": True,
                "result": {},
            }
        )

    ws.send_json = send
    with (
        patch.object(eufy.asyncio, "create_subprocess_exec", return_value=proc),
        patch.object(eufy, "time", SimpleNamespace(monotonic=lambda: now)),
        patch.object(eufy.asyncio, "sleep", advance),
    ):
        await door_audio.Eufy(hass, ws, "test").play(
            b"audio", MagicMock(), variant=door_audio.VARIANTS["legacy"]
        )
    assert [frame for _, frame in sent] == frames
    assert [stamp for stamp, _ in sent] == pytest.approx(
        [0, 0.005, 0.010, 0.100, 0.128, 0.192, 0.256]
        if delay < 1
        else [0, 0.005, 0.010, 1.210, 1.215, 1.220, 1.274]
    )
    assert ("buffer underrun" in caplog.text) == (delay > 1)
    assert "lead_in_ms=800" in caplog.text
    assert "frames=7/7 target_ms=448.0" in caplog.text
    assert "gaps_gt_20ms=1" in caplog.text
    assert ("max_late_ms=1146.0" if delay > 1 else "max_late_ms=36.0") in caplog.text


@pytest.mark.parametrize(
    ("variant", "times"),
    [
        ("standard", [0, 5, 10, 15, 20, 25, 30, 51.2, 102.4]),
        ("rc6", [0, 64, 128, 192, 256]),
        ("fast", [0, 57.6, 115.2, 172.8, 230.4]),
        ("fast_buffer_4", [0, 5, 10, 15, 20, 57.6]),
        ("buffer_2", [0, 5, 10, 64, 128]),
        ("buffer_4", [0, 5, 10, 15, 20]),
        ("rate_8000", [0, 128, 256, 384, 512]),
        ("pair", [0, 128, 256]),
        ("unpaced", [0, 5, 10, 15, 20]),
    ],
)
async def test_talkback_variants(
    hass: HomeAssistant,
    variant: str,
    times: list[float],
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level("DEBUG", logger=door_audio.__name__)
    device = door_audio.Eufy(hass, MagicMock(), "test")
    now = 0.0
    sent = []

    async def advance(seconds: float) -> None:
        nonlocal now
        now += seconds

    async def request(command: str, buffer: list[int]) -> None:
        assert command == "device.talkback_audio_data"
        sent.append((now * 1000, buffer))
        await advance(0.005)

    with (
        patch.object(device, "request", request),
        patch.object(eufy, "time", SimpleNamespace(monotonic=lambda: now)),
        patch.object(eufy.asyncio, "sleep", advance),
    ):
        settings = door_audio.VARIANTS[variant]
        count = 5 if variant == "pair" else len(times)
        await device.send_frames([bytes([i]) for i in range(count)], settings)
    assert [t for t, _ in sent] == pytest.approx(times)
    assert [b for _, b in sent] == (
        [[0, 1], [2, 3], [4]] if variant == "pair" else [[i] for i in range(count)]
    )
    assert now == pytest.approx(count * 1024 / settings.rate + 0.3)
    late = settings.prebuffer * 5
    assert f"max_late_ms={late}.0 gaps_gt_20ms=0" in caplog.text
    assert f"actual_ms={times[-1] + 5:.1f}" in caplog.text
    kbps = 16 if variant == "standard" else 20
    assert f"channels=2 kbps={kbps}" in caplog.text


async def test_talkback_service(hass: HomeAssistant) -> None:
    import voluptuous as vol

    from homeassistant.exceptions import HomeAssistantError

    entry = await _setup(hass, doorbell_profiles=[PROFILE])
    doors = entry.runtime_data.session_manager.doorbells
    speaker = MagicMock()
    speaker.async_get_tts_audio = AsyncMock(return_value=("wav", b"audio"))
    speaker.default_options = {"audio_output": "mp3"}
    device = MagicMock(play=AsyncMock())

    async def call(**data: Any) -> None:
        await hass.services.async_call(
            "chatassistant",
            "door_talkback_test",
            {"text": "Test", **data},
            blocking=True,
        )

    try:
        with (
            patch.object(door_dialog, "get_pipeline", return_value=PIPELINE),
            patch.object(door_dialog, "get_speaker", return_value=speaker),
            patch.object(door_audio, "open_audio") as opened,
        ):
            opened.return_value.__aenter__.return_value = device
            with pytest.raises(vol.Invalid):
                await call(variant="unknown")
            with pytest.raises(vol.Invalid):
                await call(text="  ")
            with pytest.raises(ServiceValidationError):
                await call(profile_id="missing")
            for key, value in [
                ("channels", 3),
                ("channels", True),
                ("sample_rate", 44100),
                ("bitrate_kbps", 0),
                ("lead_in_ms", -1),
                ("lead_in_ms", 2001),
                ("lead_in_ms", True),
                ("lead_in_ms", 1.5),
                ("prebuffer_frames", -1),
                ("frames_per_message", 0),
                ("frames_per_message", 1.5),
                ("pace_factor", 0),
                ("pace_factor", 1.1),
                ("pace_factor", float("nan")),
            ]:
                with pytest.raises(vol.Invalid):
                    await call(**{key: value})
            doors.visit = MagicMock()
            with pytest.raises(ServiceValidationError):
                await call()
            doors.visit = None
            opened.assert_not_called()
            await call()
            speaker.async_get_tts_audio.assert_awaited_once_with(
                "Test", "de", {"audio_output": "mp3"}
            )
            standard = door_audio.Talkback(
                rate=16000, channels=2, kbps=16, prebuffer=6, pace_factor=0.8, frames=1
            )
            assert standard.lead_in_ms == 800
            assert door_audio.DEFAULT == standard
            assert device.play.await_args.kwargs["variant"] == standard
            for delay in (0, 500, 1000, 2000):
                await call(lead_in_ms=delay)
                assert device.play.await_args.kwargs["variant"].lead_in_ms == delay
            await call(variant="rc6")
            assert device.play.await_args.kwargs["variant"] == door_audio.Talkback(
                rate=16000, channels=2, kbps=20, prebuffer=0, pace_factor=1.0, frames=1
            )
            await call(profile_id="front", variant="pair")
            assert device.play.await_args.kwargs["variant"].frames == 2
            await call(variant="fast_buffer_4", channels=1)
            assert device.play.await_args.kwargs["variant"] == door_audio.Talkback(
                channels=1, prebuffer=4, pace_factor=0.9
            )
            await call(
                variant="unpaced",
                bitrate_kbps=16,
                channels=1,
                sample_rate=8000,
                prebuffer_frames=3,
                frames_per_message=2,
                pace_factor=0.8,
            )
            assert device.play.await_args.kwargs["variant"] == door_audio.Talkback(
                kbps=16, channels=1, rate=8000, prebuffer=3, frames=2, pace_factor=0.8
            )
            await call(variant="standard")
            assert device.play.await_args.kwargs["variant"] == standard
            device.play.side_effect = ValueError("private")
            with pytest.raises(HomeAssistantError) as exc:
                await call()
            assert "private" not in str(exc.value)
            assert not doors.dialog_tasks and not doors.visit
    finally:
        await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize("pipe", ["stdin", "stdout"])
async def test_live_missing_pipe(hass: HomeAssistant, pipe: str) -> None:
    """Fail before opening the microphone if FFmpeg lacks a pipe."""
    device = door_audio.Eufy(hass, MagicMock(), "test")
    started = MagicMock()
    with patch.object(device, "stream"), patch.object(eufy, "ffmpeg") as encoder:
        setattr(encoder.return_value.__aenter__.return_value, pipe, None)
        with pytest.raises(RuntimeError, match="Missing FFmpeg talkback pipe"):
            await device.live(asyncio.Queue(), started)
    started.assert_not_called()


async def test_live_lead_in(hass: HomeAssistant) -> None:
    """Prepend silent mono s16le samples once per microphone stream."""
    device = door_audio.Eufy(hass, MagicMock(), "test")
    packets: asyncio.Queue[bytes] = asyncio.Queue()
    packets.put_nowait(b"first")
    packets.put_nowait(b"second")
    written: asyncio.Queue[bytes] = asyncio.Queue()
    proc = MagicMock()
    proc.stdin.write.side_effect = written.put_nowait
    proc.stdin.drain = AsyncMock()
    proc.stdout.readexactly = asyncio.StreamReader().readexactly
    with patch.object(device, "stream"), patch.object(eufy, "ffmpeg") as encoder:
        encoder.return_value.__aenter__.return_value = proc
        task = hass.async_create_background_task(
            device.live(packets, MagicMock()), "mic"
        )
        try:
            async with asyncio.timeout(2):
                assert await written.get() == bytes(2 * 12800)
                assert await written.get() == b"first"
                assert await written.get() == b"second"
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="requires FFmpeg")
async def test_audio(hass: HomeAssistant) -> None:
    """Loop a synthetic tone and silence through both codecs, entirely in memory."""
    buf = BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", ""))
        wav.writeframes(
            b"".join(
                struct.pack("<h", int(3000 * math.sin(i * 0.1))) for i in range(8000)
            )
            + bytes(64000)
        )
    for name, frequency, channels in [
        ("rate_8000", 11, 2),
        ("mono", 8, 1),
        ("mono_8000", 11, 1),
        ("legacy", 8, 2),
    ]:
        variant = door_audio.VARIANTS[name]
        encoded = await door_audio.encode(hass, buf.getvalue(), variant)
        assert all(
            (frame[2] >> 2) & 15 == frequency and frame[3] >> 6 == channels
            for frame in encoded
        )
        assert 3.3 <= len(encoded) * 1024 / variant.rate < 3.3 + 2048 / variant.rate
    frames = await door_audio.encode(hass, buf.getvalue())
    assert all(
        f[:2] == b"\xff\xf1"
        and f[2] >> 6 == 1  # AAC-LC
        and (f[2] >> 2) & 15 == 8  # 16 kHz
        and (f[3] >> 6) == 2  # Stereo
        and f[6] & 3 == 0  # One raw data block per ADTS frame
        for f in frames
    )
    ws = MagicMock()
    messages: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
    for frame in frames:
        messages.put_nowait(
            {
                "type": "event",
                "event": {
                    "source": "device",
                    "serialNumber": "test",
                    "event": "livestream audio data",
                    "metadata": {"audioCodec": "AAC"},
                    "buffer": {"data": list(frame)},
                },
            }
        )
    ws.receive_json = messages.get
    pcm, stamp = await door_audio.Eufy(hass, ws, "test").listen(3)
    assert stamp and 56000 < len(pcm) < 76000
    # AAC adds one 1024-sample priming frame before the requested silence.
    onset = next(
        i
        for i, (sample,) in enumerate(struct.iter_unpack("<h", pcm))
        if abs(sample) > 3000
    )
    assert abs(onset - 1024 - 12800) < 256
    assert max(abs(item[0]) for item in struct.iter_unpack("<h", pcm)) >= 29999


def test_choice_and_ambiguity() -> None:
    flow = door_flow.standard(Identity())
    question = flow["steps"][0]
    assert door_flow.route(question, "DHL oder UPS") == "service"
    assert door_flow.route(flow["steps"][3], "Vor der Tür?") == "liability"
    question["expect"] = "choice"
    assert not door_flow.route(question, "Unbekannt")
    assert door_flow.route(question, "Paket") == "service"
    door_flow.validate(flow)
    for invalid in [
        [],
        {},
        {"id": "other", "text": "ok", "expect": "end"},
        {"id": "other", "text": "ok", "expect": "end", "decision": 3},
    ]:
        with pytest.raises(ValueError):
            door_flow.validate({**flow, "steps": [*flow["steps"], invalid]})
    question["rules"][0]["keywords"] = ["!"]
    with pytest.raises(ValueError):
        door_flow.validate(flow)


async def test_push_quotes_visitor(hass: HomeAssistant) -> None:
    """Phones get the visitor's words on line two; other targets never do."""
    manager = DoorbellManager(hass, lambda *_: 0)
    profile = manager.configure({"doorbell_profiles": [deepcopy(PROFILE)]})[0]
    dialog = door_dialog.Dialog(_visit(manager, profile))
    dialog.t = Identity()
    dialog.pipeline = PIPELINE
    dialog.settings["targets"] = [
        "notify.mobile_app_example",
        "notify.mobile_app_legacy",
        "media_player.second",
    ]
    hass.states.async_set("person.example", "home")
    spoken_tts: list[dict[str, Any]] = []
    legacy: list[dict[str, Any]] = []
    hass.services.async_register("tts", "speak", lambda c: spoken_tts.append(c.data))
    hass.services.async_register(
        "notify", "mobile_app_legacy", lambda c: legacy.append(c.data)
    )
    notifier = SimpleNamespace(
        registered_targets={"mobile_app_example": "test"},
        async_send_message=AsyncMock(),
    )
    hass.data["mobile_app"] = {
        "notify": notifier,
        "config_entries": {"test": SimpleNamespace(data={"device_name": "Example"})},
    }
    dialog.notify("recipient", spoken="  Ich  möchte zu\nFrau Muster ")
    dialog.notify("answered", spoken="x" * 400)
    dialog.notify("parcel", spoken="   ")
    await dialog.drain()
    messages = [c.args[0] for c in notifier.async_send_message.await_args_list]
    assert messages[0] == "recipient\nguest: Ich möchte zu Frau Muster"
    assert messages[1].startswith("answered\nguest: xxx")
    assert len(messages[1].split("\n")[1]) == len("guest: ") + door_dialog.SPOKEN_MAX
    assert messages[1].endswith("…")
    assert messages[2] == "parcel"
    # Spoken aloud and service-bus targets never carry the visitor's words.
    assert "Muster" not in repr([spoken_tts, legacy])
    assert [m["message"] for m in legacy] == ["recipient", "answered", "parcel"]
    dialog.refused = True
    dialog.notify("answered", spoken="Ich möchte zu Frau Muster")
    await dialog.drain()
    assert notifier.async_send_message.await_args.args[0] == "answered"
    await manager.unload()


async def test_alerts(hass: HomeAssistant) -> None:
    manager = DoorbellManager(hass, lambda *_: 0)
    profile = manager.configure({"doorbell_profiles": [deepcopy(PROFILE)]})[0]
    dialog = door_dialog.Dialog(_visit(manager, profile))
    dialog.t = Identity()
    dialog.pipeline = PIPELINE
    dialog.settings["targets"] = [
        "echo:media_player.first",
        "media_player.second",
        "media_player.second",
        "notify.mobile_app_missing",
    ]
    sent = []
    hass.services.async_register("tts", "speak", lambda c: sent.append(c.data))
    hass.states.async_set("person.example", "home")
    with patch.object(_dialog, "async_announce", side_effect=[1, 0]) as echo:
        dialog.notify("answered")
        dialog.notify("parcel")
        await dialog.drain()
        assert [msg["message"] for msg in sent] == ["answered", "parcel"]
        assert echo.await_count == 2
        hass.states.async_set("person.example", "unknown")
        dialog.notify("needed")
        await dialog.drain()
        with patch.object(_dialog, "in_quiet_time", return_value=True):
            dialog.notify("answered")
            await dialog.drain()
        assert echo.await_count == 2 and len(sent) == 2
    assert not dialog.allowed()
    dialog.settings["delivery"] = ""
    assert not dialog.allowed()
    await manager.unload()


@pytest.mark.parametrize("stop", ["rejected", "timeout", "disconnect"])
async def test_late_talkback_and_failed_stop(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture, stop: str
) -> None:
    caplog.set_level("DEBUG", logger=door_audio.__name__)
    ws = AsyncMock()
    ws.closed = False
    serial = "private-serial"
    device = door_audio.Eufy(hass, ws, serial)
    result = {"type": "result", "messageId": "1", "success": True, "result": {}}
    started = {
        "type": "event",
        "event": {
            "source": "device",
            "serialNumber": serial,
            "event": "talkback started",
        },
    }
    rejected = {
        "type": "result",
        "messageId": "3",
        "success": False,
        "errorCode": "device_talkback_not_running",
    }
    ws.receive_json.side_effect = [
        result,
        {
            "type": "event",
            "event": {"source": "station", "event": "livestream stopped"},
        },
        {"type": "event", "event": {"source": "device", "event": "talkback stopped"}},
        started,
        {"type": "event", "event": {**started["event"], "event": "talkback stopped"}},
        {"rejected": rejected, "timeout": TimeoutError(), "disconnect": OSError()}[
            stop
        ],
    ]

    def mark() -> None:
        assert ws.receive_json.await_count == 4

    with (
        patch.object(eufy, "encode", return_value=[b"secret"]),
        pytest.raises(ConnectionError, match="talkback stopped"),
    ):
        await device.play(b"audio", mark)
    assert [call.args[0]["command"] for call in ws.send_json.await_args_list] == [
        "device.start_talkback",
        "device.talkback_audio_data",
        "device.stop_talkback",
    ]
    assert "Eufy event talkback started" in caplog.text
    assert "Eufy stop talkback failed" in caplog.text
    if stop == "rejected":
        assert "success=False errorCode=device_talkback_not_running" in caplog.text
    assert serial not in caplog.text
    assert str(list(b"secret")) not in caplog.text


async def test_unconfirmed_talkback(hass: HomeAssistant) -> None:
    ws = AsyncMock()
    ws.closed = False
    ws.receive_json.side_effect = [
        {"type": "result", "messageId": "1", "success": True, "result": {}},
        TimeoutError(),
    ]
    with pytest.raises(TimeoutError):
        async with door_audio.Eufy(hass, ws, "test").stream("talkback"):
            pytest.fail("No start event")
    assert ws.send_json.await_count == 1


async def test_protocol_errors(hass: HomeAssistant) -> None:
    ws = MagicMock()
    server = door_audio.Eufy(hass, ws, "test")
    ws.send_json = AsyncMock()
    ws.receive_json = AsyncMock(
        return_value={"type": "version", "minSchemaVersion": 22, "maxSchemaVersion": 23}
    )
    with pytest.raises(ValueError):
        await server.connect()
    ws.receive_json.return_value = {
        "type": "result",
        "messageId": "1",
        "success": False,
    }
    with pytest.raises(ValueError):
        await server.request("device.start_livestream")
    event = {"source": "device", "serialNumber": "test", "event": "livestream stopped"}
    ws.receive_json.return_value = {"type": "event", "event": event}
    with pytest.raises(ConnectionError):
        await server.request("device.start_talkback")
    with pytest.raises(ConnectionError):
        await server.feed_audio(MagicMock())
    event.update(
        {"event": "livestream audio data", "metadata": {"audioCodec": "unknown"}}
    )
    with pytest.raises(ValueError):
        await server.feed_audio(MagicMock())
    event.update({"metadata": {"audioCodec": "AAC"}, "buffer": {"data": "invalid"}})
    with pytest.raises(ValueError):
        await server.feed_audio(MagicMock())
    assert not door_audio.Vad().normalized()
    with patch.object(
        server, "request", new=AsyncMock(side_effect=[{}, {"state": {"devices": []}}])
    ):
        ws.receive_json.return_value = {
            "type": "version",
            "minSchemaVersion": 13,
            "maxSchemaVersion": 21,
        }
        with pytest.raises(ValueError):
            await server.connect()


async def test_pending_timeout_and_cancel(hass: HomeAssistant) -> None:
    manager = DoorbellManager(hass, lambda *_: 0)
    profile = manager.configure({"doorbell_profiles": [deepcopy(PROFILE)]})[0]
    dialog = door_dialog.Dialog(_visit(manager, profile))
    dialog.settings["targets"] = []
    decisions = []
    hass.bus.async_listen(
        "chatassistant_door_decision",
        callback(lambda e: decisions.append(e.data["state"])),
    )
    deadline = asyncio.timeout(0)
    with patch.object(_dialog.asyncio, "timeout", return_value=deadline):
        await dialog.ask_inside()
    task = asyncio.create_task(dialog.ask_inside())
    await asyncio.sleep(0)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    await hass.async_block_till_done()
    assert decisions == ["requested", "expired", "requested", "cancelled"]
    await manager.unload()


async def test_profile_options(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    from test_config_flow_coverage import _add_entry, _open_step

    entry = _add_entry(hass, doorbell_profiles=[{**PROFILE, "assistant": {}}])
    hass.config.components.add("assist_pipeline")
    monkeypatch.setitem(
        sys.modules,
        "homeassistant.components.assist_pipeline",
        SimpleNamespace(async_get_pipelines=lambda _: [PIPELINE]),
    )
    hass.states.async_set("media_player.example", "idle", {"friendly_name": "Kitchen"})
    page = await _open_step(hass, entry.entry_id, "doorbell")
    submit = hass.config_entries.options.async_configure
    page = await submit(page["flow_id"], {"profile_action": "front"})
    assert page["step_id"] == "doorbell_edit"
    targets = page["data_schema"].schema["dialog_targets"].config["options"]
    assert {t["value"] for t in targets} == {
        "media_player.example",
        "echo:media_player.example",
    }
    assert all(t["label"].startswith("Kitchen · ") for t in targets)
    assert "dialog_pipeline" not in page["data_schema"].schema
    assert "Test" in page["description_placeholders"]["voice"]
    assert page["data_schema"].schema["advanced"].options["collapsed"]
    fields = {
        "dialog_mode": "autonomous",
        "dialog_targets": ["media_player.example"],
    }
    advanced = {
        "dialog_serial": "test",
        "dialog_presence": [
            "person.example",
            "zone.example",
            "group.test",
            "binary_sensor.test",
        ],
        "dialog_flow": "custom",
    }
    bad = await submit(
        page["flow_id"],
        {**fields, "advanced": {**advanced, "dialog_url": "https://example.invalid"}},
    )
    assert bad["errors"] == {"base": "door_address"}
    assert not bad["data_schema"].schema["advanced"].options["collapsed"]
    advanced["dialog_url"] = "ws://example.invalid"
    bad = await submit(
        page["flow_id"],
        {**fields, "advanced": {**advanced, "dialog_replies_de": "a\nb\nc\nd\ne"}},
    )
    assert bad["errors"] == {"dialog_replies_de": "dialog_replies_invalid"}
    advanced.update(dialog_replies_de=" Gleich da ", dialog_replies_en="Coming")
    await submit(page["flow_id"], {**fields, "advanced": advanced})
    saved = entry.options["doorbell_profiles"][0]["assistant"]
    assert saved["mode"] == "autonomous" and saved["flow"] == "custom"
    assert saved["presence"] == advanced["dialog_presence"]
    assert saved["pipeline"] == "test"
    assert saved["replies"] == {"de": ["Gleich da"], "en": ["Coming"]}
    assert not saved["transcript"] and not saved["confirm_phone"]
    hass.config.components.remove("assist_pipeline")


async def test_pipeline_providers(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(
        sys.modules,
        "homeassistant.components.assist_pipeline.pipeline",
        SimpleNamespace(async_get_pipeline=lambda _, key: PIPELINE),
    )
    assert door_dialog.get_pipeline(hass, "test") is PIPELINE
    monkeypatch.setitem(
        sys.modules,
        "homeassistant.components.tts.const",
        SimpleNamespace(DATA_COMPONENT="tts_test"),
    )
    component = hass.data["tts_test"] = MagicMock()
    assert (
        door_dialog.get_speaker(hass, "tts.test") is component.get_entity.return_value
    )
    component.get_entity.return_value = None
    with pytest.raises(ValueError):
        door_dialog.get_speaker(hass, "tts.test")
    manager = DoorbellManager(hass, lambda *_: 0)
    profile = manager.configure({"doorbell_profiles": [deepcopy(PROFILE)]})[0]
    dialog = door_dialog.Dialog(_visit(manager, profile))
    audio = AsyncMock()
    manager.dialog = dialog
    audio.listen.return_value = (b"", 0)
    assert not await dialog.hear(audio, 1)
    dialog.pipeline = PIPELINE
    dialog.consent = False

    async def recognize(choice: Any, stream: AsyncIterator[bytes]) -> str:
        assert [len(chunk) async for chunk in stream] == [1024, 10]
        return "DHL"

    audio.listen.return_value = (bytes(1034), time.time())
    with patch.object(_dialog, "Transcriber") as provider:
        provider.return_value.async_transcribe_stream = recognize
        assert await dialog.hear(audio, 1) == "DHL"
    await manager.unload()


@pytest.mark.parametrize(("data", "code"), [(b"", 1), (b"", 0), (b"invalid", 0)])
async def test_bad_encoder(hass: HomeAssistant, data: bytes, code: int) -> None:
    proc = MagicMock()
    proc.communicate = AsyncMock(return_value=(data, b""))
    proc.returncode = code
    with (
        patch.object(eufy.asyncio, "create_subprocess_exec", return_value=proc),
        pytest.raises(ValueError),
    ):
        await door_audio.encode(hass, b"test")


async def test_decoder_timeout(hass: HomeAssistant) -> None:
    proc = MagicMock()
    proc.returncode = 0
    ws = MagicMock()
    ws.receive_json = asyncio.Queue().get
    with patch.object(eufy.asyncio, "create_subprocess_exec", return_value=proc):
        server = door_audio.Eufy(hass, ws, "test")
        proc.stdout.readexactly = asyncio.StreamReader().readexactly
        assert await server.listen(0) == (b"", 0.0)


async def test_reject_incomplete_server(hass: HomeAssistant) -> None:
    ws = MagicMock()
    ws.receive_json = AsyncMock(
        return_value={"type": "version", "minSchemaVersion": 13, "maxSchemaVersion": 21}
    )
    server = door_audio.Eufy(hass, ws, "test")
    with (
        patch.object(
            server,
            "request",
            new=AsyncMock(
                side_effect=[{}, {"state": {"devices": ["test"]}}, {"commands": []}]
            ),
        ),
        pytest.raises(ValueError),
    ):
        await server.connect()
    with (
        patch.object(eufy, "async_get_clientsession"),
        patch.object(door_audio.Eufy, "connect", new=AsyncMock()),
        patch.object(
            door_audio.Eufy,
            "request",
            new=AsyncMock(return_value={"livestreaming": None}),
        ),
        pytest.raises(ValueError),
    ):
        async with door_audio.open_audio(
            hass, {"serial": "test", "url": "ws://example.invalid"}
        ):
            pytest.fail("Unknown ownership must not start a stream")


async def test_direct_rings_and_shutdown(hass: HomeAssistant) -> None:
    from homeassistant.const import EVENT_HOMEASSISTANT_STOP

    delivered = MagicMock(return_value=1)
    manager = DoorbellManager(hass, delivered)
    profile = deepcopy(PROFILE)
    profile["assistant"]["rings"] = True
    received: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
    pending = asyncio.Event()
    closed = asyncio.Event()

    async def hang() -> None:
        pending.set()
        try:
            await asyncio.Future()
        finally:
            closed.set()

    with (
        patch.object(eufy, "connection") as connection,
        patch.object(_dialog.Dialog, "run", side_effect=hang),
    ):
        connection.return_value.__aenter__.return_value.receive = received.get
        manager.configure({"doorbell_profiles": [profile]})
        hass.states.async_set("binary_sensor.test_ring", "off")
        hass.states.async_set("binary_sensor.test_ring", "on")
        await hass.async_block_till_done()
        delivered.assert_not_called()
        for state in (False, True):
            received.put_nowait({"event": {"event": "rings", "state": state}})
        await asyncio.wait_for(pending.wait(), 2)
        assert manager.active_payloads()
        delivered.assert_called_once()
        hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
        await hass.async_block_till_done()
        assert closed.is_set() and not manager.listeners and not manager.dialog_tasks
        connection.return_value.__aexit__.assert_awaited_once()


async def test_ring_backoff(hass: HomeAssistant) -> None:
    with (
        patch.object(eufy, "connection", side_effect=ConnectionError),
        patch.object(
            eufy.asyncio, "sleep", side_effect=[None, asyncio.CancelledError]
        ) as sleep,
        pytest.raises(asyncio.CancelledError),
    ):
        await door_audio.watch_rings(hass, {}, MagicMock())
    assert [call.args[0] for call in sleep.await_args_list] == [1, 2]


async def test_editor(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """Preview drafts with the real router, without changing the saved record."""
    from test_live_transcripts import _card

    entry = await _setup(hass, doorbell_profiles=[PROFILE])
    card = await _card(hass_ws_client, "test", "Test")

    async def call(action: str, **fields: Any) -> Any:
        response = await card.cmd(
            "chatassistant/door_flow", action=action, profile_id="front", **fields
        )
        assert response["success"], response
        return response["result"]

    try:
        assert await call("list") == [
            {
                "id": "front",
                "name": "Türklingel",
                "mode": "autonomous",
                "source": "standard",
                "enabled": True,
            }
        ]
        flow = (await call("get"))["flow"]
        flow["steps"][0]["text"] = "Test?"

        async def preview(
            current: str = "", answer: str = "", repeated: bool = False
        ) -> Any:
            return await call(
                "simulate", flow=flow, current=current, answer=answer, repeated=repeated
            )

        assert (await preview())["target"] == "who"
        repeat = await preview("who", "wie bitte")
        assert repeat["text"] == "Test?" and repeat["target"] == "who"
        switched = await preview("who", "hello")
        assert switched["english"] and switched["text"] == flow["steps"][0]["text_en"]

        async def follow(state: dict[str, Any], answer: str) -> Any:
            return await call(
                "simulate",
                flow=flow,
                current=state["target"],
                answer=answer,
                repeated=state.get("repeated", state["reason"] == "retry"),
                english=state["english"],
                count=state.get("count", 0),
            )

        retry = await follow(switched, "")
        assert retry["reason"] == "retry" and retry["count"] == 1
        again = await follow(retry, "what?")
        assert again["repeated"] and again["text"] == retry["text"]
        third = await follow(again, "again")
        assert third["count"] == 3
        limit = await follow(third, "repeat")
        assert limit["reason"] == "limit" and limit["target"] is None
        en = await door_flow.vocabulary(hass, "en")
        assert limit["text"] == en["help"]
        signature = next(s for s in flow["steps"] if s["id"] == "signature")
        del signature["text_en"]
        following = await follow(third, "DHL")
        assert following["english"] and following["text"] == en["signature"]
        assert "count" not in following
        minimal = {
            "schema": 1,
            "start": "ask",
            "steps": [
                {
                    "id": "ask",
                    "expect": "text",
                    "text": "Test?",
                    "seconds": 10,
                    "timeout": "done",
                    "next": "done",
                    "rules": [],
                },
                {"id": "done", "expect": "end", "text": "Ende"},
            ],
        }
        help_result = await call(
            "simulate", flow=minimal, current="ask", answer="was", count=3
        )
        assert help_result["reason"] == "limit" and help_result["text"]
        assert await preview("who", "Hermez") == {
            "reason": "rule",
            "rule": 2,
            "target": "signature",
        }
        assert (await preview("who", "DHL mit Zoll"))["rule"] == 0
        assert (await preview("who", "DHL UPS"))["reason"] == "ambiguous"
        assert (await preview("who"))["reason"] == "retry"
        assert (await preview("who", repeated=True))["target"] == "end"
        assert (await preview("who", "Stopp"))["target"] is None
        assert (await preview("signature", "nein"))["blocked"]
        assert (await preview("signature", "ja"))["target"] == "help"
        absent = await call(
            "simulate", flow=flow, current="signature", answer="ja", presence=False
        )
        assert absent["target"] == "message"
        assert (await preview("wait"))["error"] == "step"
        assert (await call("get"))["revision"] == 0
        assert (await call("set", flow=flow, revision=0))["custom"]
        assert (await call("reset", revision=0))["error"] == "revision"
        assert (await call("reset"))["error"] == "revision"
        assert not (await call("reset", revision=1))["custom"]
        for field, value, reason in [
            ("text", "", "sentence"),
            ("seconds", 40, "seconds"),
            ("next", "", "target"),
            ("next", "who", "cycle"),
            ("next", "help", "unreachable"),
            ("expect", "wrong", "step"),
            ("rules", [{"keywords": [], "next": "end"}], "keyword"),
            ("rules", [{}] * 21, "rules"),
        ]:
            step = flow["steps"][1]
            old = step[field]
            step[field] = value
            error = await preview()
            assert error == {
                "error": reason,
                "index": 6 if reason == "unreachable" else 1,
            }
            step[field] = old
        assert (await call("configure"))["error"] == "profile"
        assert (await call("configure", mode="assisted", source="custom"))[
            "error"
        ] == "pilot"
        assert (await call("configure", mode="autonomous", source="custom"))[
            "error"
        ] == "setup"
        assert (await call("configure", mode="off", source="custom"))["saved"]
        await hass.async_block_till_done()
        assert entry.options["doorbell_profiles"][0]["assistant"] == {
            **PROFILE["assistant"],
            "mode": "off",
            "flow": "custom",
        }
    finally:
        await hass.config_entries.async_unload(entry.entry_id)


def test_editor_choice_fallback() -> None:
    flow = door_flow.standard(Identity())
    step = flow["steps"][0]
    step["expect"] = "choice"
    assert door_flow.simulate(flow, "who", "Test", False)["reason"] == "retry"
    # The fallback does not turn an unknown answer into a carrier notification.
    assert door_flow.transition(step, "Test", True) == (
        None,
        {"target": "whom", "reason": "next"},
    )
    assert door_flow.simulate(flow, "who", "", True)["target"] == "end"


async def test_editor_mode_and_permissions(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_admin_user: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from test_live_transcripts import _card

    profile = deepcopy(PROFILE)
    profile["assistant"].update(mode="off", url="ws://example.invalid")
    other = {**PROFILE, "id": "other", "assistant": {}}
    entry = await _setup(hass, doorbell_profiles=[profile, other])
    card = await _card(hass_ws_client, "test", "Test")
    command = "chatassistant/door_flow"
    hass.config.components.add("assist_pipeline")
    monkeypatch.setitem(
        sys.modules,
        "homeassistant.components.assist_pipeline",
        SimpleNamespace(async_get_pipelines=lambda _: [PIPELINE]),
    )
    try:
        assert (await card.cmd(command, action="get"))["result"]["error"] == "profile"
        assert (await card.cmd(command, action="get", profile_id="front"))["result"][
            "flow"
        ]
        saved = await card.cmd(
            command,
            action="configure",
            profile_id="front",
            mode="autonomous",
            source="custom",
        )
        assert saved["result"]["saved"]
        await hass.async_block_till_done()
        first, second = entry.options["doorbell_profiles"]
        assert first["assistant"]["mode"] == "autonomous"
        assert first["assistant"]["flow"] == "custom"
        assert second == other
        hass_admin_user.groups = []
        hass_admin_user.is_owner = False
        denied = await card.cmd(command, action="list")
        assert not denied["success"]
    finally:
        await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize(
    "answer",
    [
        "Wie, bitte?",
        "Wie bite",
        "was",
        "bitte?",
        "nochmal",
        "noch einmal",
        "wiederholen",
        "nicht verstanden",
        "Hab ich nicht verstanden!",
        "Entschuldigung?",
        "sorry",
        "pardon",
        "what",
        "again",
        "repeat",
        "I don't understand",
        "excuse me",
    ],
)
@pytest.mark.parametrize("kind", ["text", "choice", "yes_no"])
def test_repeat_before_rules(answer: str, kind: str) -> None:
    flow = door_flow.standard(Identity())
    step = flow["steps"][3 if kind == "yes_no" else 0]
    step["expect"] = kind
    step["rules"].insert(0, {"keywords": [answer], "next": "help"})
    door_flow.validate(flow)
    result = door_flow.simulate(flow, step["id"], answer, False)
    assert result["target"] == step["id"]
    assert result["count"] == 1
    assert result["reason"] in ("repeat", "english")
    assert not result["repeated"]


def test_preview_repeats() -> None:
    flow = door_flow.standard(Identity())
    step = flow["steps"][0]
    step.update(text_en="Who's calling?", retry_en="Say that again?")
    door_flow.validate(flow)
    en = {"signature": "Signature?", "help": "Please wait."}
    first = door_flow.simulate(flow, "who", "Hello", False, translations=en)
    assert first["english"] and first["text"] == step["text_en"]
    retry = door_flow.simulate(
        flow, "who", "", False, count=1, english=True, translations=en
    )
    assert retry["count"] == 1 and retry["reason"] == "retry"
    again = door_flow.simulate(
        flow, "who", "what?", True, count=1, english=True, translations=en
    )
    assert again["repeated"] and again["text"] == step["retry_en"]
    assert again["count"] == 2
    next_step = door_flow.simulate(
        flow, "who", "DHL", True, count=2, english=True, translations=en
    )
    assert next_step["text"] == "Signature?" and "count" not in next_step
    limit = door_flow.simulate(
        flow, "signature", "repeat", False, count=3, english=True, translations=en
    )
    assert limit["target"] is None and limit["text"] == "Please wait."
    next(s for s in flow["steps"] if s["id"] == "help")["text_en"] = "Hold on."
    assert (
        door_flow.simulate(flow, "who", "what?", False, count=3, english=True)["text"]
        == "Hold on."
    )
    assert (
        door_flow.simulate(flow, "who", "was", False, count=3, translations=en)["text"]
        == "help"
    )
    assert door_flow.simulate(flow, "who", "DHL bitte", False)["target"] == "signature"
    assert door_flow.simulate(flow, "drop", "wie bitte", False)["target"] == "drop"


async def test_language_change(hass: HomeAssistant) -> None:
    manager = DoorbellManager(hass, lambda *_: 0)
    profile = manager.configure({"doorbell_profiles": [deepcopy(PROFILE)]})[0]
    dialog = door_dialog.Dialog(_visit(manager, profile))
    dialog.t = Identity()
    dialog.pipeline = PIPELINE
    dialog.settings["replies"] = {"de": ["Gleich da"], "en": ["Coming now"]}
    assert dialog.reply_text("coming") == "Gleich da"
    manager.dialog = dialog
    audio = AsyncMock()
    audio.listen.return_value = (b"pcm", time.time())
    speaker = MagicMock(supported_languages=["de", "en-GB"])
    speaker.async_get_tts_audio = AsyncMock(return_value=("wav", b"test"))
    events = []
    hass.bus.async_listen(
        "chatassistant_door_step", callback(lambda e: events.append(e.data["step"]))
    )
    flow = door_flow.standard(Identity())
    flow["steps"][0]["text_en"] = "Who is there?"
    with (
        patch.object(_dialog, "get_speaker", return_value=speaker),
        patch.object(
            _dialog,
            "vocabulary",
            return_value={"signature": "Signature?", "help": "Wait."},
        ),
        patch.object(_dialog, "Transcriber") as provider,
        patch.object(dialog, "notify") as notify,
    ):
        engine = SimpleNamespace(supported_languages=["de", "en-US"])
        provider.return_value.resolve.side_effect = lambda _: SimpleNamespace(
            engine=engine, language="de"
        )
        transcribe = provider.return_value.async_transcribe_stream = AsyncMock(
            side_effect=["Hello, DHL", "DHL", "repeat", "yes"]
        )
        assert not await dialog.converse(audio, flow)
        assert [c.args[0].language for c in transcribe.await_args_list] == [
            "de",
            "en-US",
            "en-US",
            "en-US",
        ]
        assert [c.args[:2] for c in speaker.async_get_tts_audio.await_args_list] == [
            ("who", "de"),
            ("Who is there?", "en-GB"),
            ("Signature?", "en-GB"),
            ("Signature?", "en-GB"),
            ("Wait.", "en-GB"),
        ]
        assert notify.call_count == 2
        assert dialog.reply_text("coming") == "Coming now"
    await hass.async_block_till_done()
    assert events.count("language_en") == 1 and events.count("repeat") == 2
    manager.dialog = None
    await manager.unload()


def test_repeat_settings() -> None:
    flow = door_flow.standard(Identity())
    flow["auto_repeat"] = False
    door_flow.validate(flow)
    assert door_flow.simulate(flow, "who", "was", False)["target"] == "whom"
    assert door_flow.simulate(flow, "who", "hello", False)["target"] == "whom"
    with pytest.raises(ValueError):
        door_flow.validate({**flow, "auto_repeat": 1})
    flow["steps"][0]["text_en"] = "<invalid>"
    with pytest.raises(door_flow.FlowError):
        door_flow.validate(flow)
    assert door_flow.Repetitions(english=True).check("hello") is None
    assert door_flow.Repetitions(english=True).check("what?") == "repeat"


@pytest.mark.parametrize(
    "damage", ["target", "cycle", "blank", "schema", "record", "root", "legacy"]
)
async def test_stored_flow_recovery(hass: HomeAssistant, damage: str) -> None:
    flows = door_flow.DoorFlows(hass)
    default = door_flow.standard(Identity())
    flow = deepcopy(default)
    step = flow["steps"][0]
    step["text"] = "Custom"
    if damage == "schema":
        flow["schema"] = 0
    elif damage == "cycle":
        step["timeout"] = step["id"]
    elif damage == "target":
        step["next"] = "missing"
    elif damage == "blank":
        step["text"] = " "
    record = {"revision": 7, "flow": flow}
    data = {"front": record, "other": {"revision": 2}}
    if damage == "legacy":
        data["front"] = flow
    elif damage == "record":
        data["front"] = ["broken"]
    await flows.store.async_save(["broken"] if damage == "root" else data)
    result = await flows.access("front", default)
    assert result["custom"] is (damage == "legacy")
    assert result["flow"] == (flow if damage == "legacy" else default)
    revision = 0 if damage in ("record", "root", "legacy") else 7
    assert result["revision"] == revision
    saved = await flows.access("front", default, "set", default, revision)
    assert saved["revision"] == revision + 1
    if damage != "root":
        assert (await flows.store.async_load())["other"] == {"revision": 2}


async def test_unreadable_store(hass: HomeAssistant) -> None:
    flows = door_flow.DoorFlows(hass)
    default = door_flow.standard(Identity())
    with (
        patch.object(flows.store, "async_load", side_effect=NotImplementedError),
        patch.object(flows.store, "async_save") as save,
    ):
        assert (await flows.access("front", default))["flow"] == default
        with pytest.raises(ValueError):
            await flows.access("front", default, "reset")
        save.assert_not_called()


@pytest.mark.parametrize("kind", ["talkback", "livestream"])
async def test_busy_stream(hass: HomeAssistant, kind: str) -> None:
    ws = AsyncMock()
    ws.closed = False

    async def receive() -> dict[str, Any]:
        await asyncio.sleep(0.01)
        return {"type": "result", "messageId": "1", "success": False}

    ws.receive_json.side_effect = receive
    device = door_audio.Eufy(hass, ws, "test")
    with pytest.raises(door_audio.CommandRejected):
        async with device.stream(kind, start_s=0.2):
            pytest.fail("Busy stream acquired")
    sent = [call.args[0]["command"] for call in ws.send_json.await_args_list]
    assert sent[0] == f"device.start_{kind}"
    # A busy livestream may belong to another client that is still starting
    assert set(sent[1:]) == (
        {"device.is_livestreaming"} if kind == "livestream" else set()
    )


@pytest.mark.parametrize(
    "reason", ["accept", "stop", "reload", "shutdown", "disconnect", "timeout"]
)
async def test_interrupt_talkback(
    hass: HomeAssistant,
    hass_ws_client: Any,
    reason: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    from test_live_transcripts import _card

    from homeassistant.const import EVENT_HOMEASSISTANT_STOP

    entry = await _setup(hass, doorbell_profiles=[PROFILE])
    manager = entry.runtime_data.session_manager.doorbells
    profile = manager.profiles[0]
    if reason == "timeout":
        profile.timeout_s = 0.9
    speaking = asyncio.Event()
    commands = []
    device = door_audio.Eufy(hass, SimpleNamespace(closed=False), "test")

    async def request(command: str, *args: Any, **kwargs: Any) -> dict[str, Any]:
        commands.append(command)
        if command == "device.talkback_audio_data":
            speaking.set()
            if reason == "disconnect":
                raise ConnectionError("private-error")
            await asyncio.Future()
        return {"livestreaming": False}

    with (
        patch.object(eufy, "connection") as transport,
        patch.object(device, "request", request),
        patch.object(door_audio, "encode", return_value=[b"frame"]),
        patch.object(_dialog, "get_pipeline", return_value=PIPELINE),
        patch.object(_dialog, "vocabulary", return_value=Identity()),
        patch.object(_dialog, "get_speaker", return_value=AsyncMock()) as speaker,
    ):
        transport.return_value.__aenter__.return_value = device
        speaker.return_value.async_get_tts_audio.return_value = ("wav", b"speech")
        try:
            manager._ring(profile, {"event_id": "ring"}, test=False)
            await asyncio.wait_for(speaking.wait(), 2)
            if reason in ("accept", "stop"):
                cards = [
                    await _card(hass_ws_client, key, key) for key in ("first", "second")
                ]
                command = "chatassistant/door_visit"
                for card in cards:
                    assert (
                        await card.cmd(
                            command,
                            station_id=card.station_id,
                            action="watch",
                            event_id="ring",
                        )
                    )["success"]
                for card, expected in zip(cards, (True, False), strict=True):
                    result = await card.cmd(
                        command,
                        station_id=card.station_id,
                        action=reason,
                        event_id="ring",
                    )
                    assert result["success"] is expected
            elif reason == "reload":
                assert await hass.config_entries.async_reload(entry.entry_id)
                assert manager.profiles[0] is not profile
                assert not manager.dialog_tasks
            elif reason == "shutdown":
                hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
                await hass.async_block_till_done()
            await asyncio.wait_for(
                asyncio.gather(*manager.dialog_tasks, return_exceptions=True), 2
            )
            assert not manager.dialog_tasks and manager.visit is manager.dialog is None
            assert commands[-2:] == ["device.stop_talkback", "device.stop_livestream"]
            transport.return_value.__aexit__.assert_awaited_once()
            if reason == "disconnect":
                assert "greeting/talkback (ConnectionError)" in caplog.text
            assert "private-error" not in caplog.text
            assert "Task was destroyed" not in caplog.text
        finally:
            await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize(
    "failure", ["pipeline", "offline", "tts", "stt", "empty", "missing", "notify"]
)
async def test_provider_failure(
    hass: HomeAssistant, failure: str, caplog: pytest.LogCaptureFixture
) -> None:
    manager = DoorbellManager(hass, lambda *_: 0)
    profile = manager.configure({"doorbell_profiles": [deepcopy(PROFILE)]})[0]
    profile.assistant["url"] = "ws://example.invalid"
    steps = []

    @callback
    def track(event: Any) -> None:
        steps.append(event.data["step"])

    hass.bus.async_listen("chatassistant_door_step", track)
    error = ConnectionError("private-error")
    if failure == "notify":

        async def fail(call: Any) -> None:
            raise error

        hass.services.async_register("notify", "mobile_app_example", fail)

    audio = AsyncMock()
    audio.listen.return_value = (b"pcm", time.time())
    speaker = AsyncMock()
    speaker.async_get_tts_audio.return_value = ("wav", b"speech")
    if failure == "tts":
        speaker.async_get_tts_audio.side_effect = error
    with (
        patch.object(_dialog, "get_pipeline", return_value=PIPELINE) as pipeline,
        patch.object(_dialog, "get_speaker", return_value=speaker),
        patch.object(_dialog, "vocabulary", return_value=Identity()),
        patch.object(eufy, "async_get_clientsession") as client,
        patch.object(_dialog, "Transcriber") as transcriber,
        patch.object(_dialog, "open_audio") as transport,
    ):
        if failure == "pipeline":
            pipeline.side_effect = error
        if failure == "offline":
            transport.side_effect = door_audio.open_audio
            client.return_value.ws_connect.return_value.__aenter__.side_effect = error
        transport.return_value.__aenter__.return_value = audio
        transcriber.return_value.async_transcribe_stream = AsyncMock(
            side_effect=error
            if failure == "stt"
            else ([" ", ""] if failure == "empty" else ["DHL", "ja"])
        )
        manager._ring(profile, {"event_id": "ring"}, test=False)
        await asyncio.wait_for(asyncio.gather(*manager.dialog_tasks), 2)
        await hass.async_block_till_done()
        assert steps[-1] == "ended"
        assert ("failed" in steps) == (failure in ("pipeline", "offline", "tts", "stt"))
        if failure in ("missing", "notify", "empty"):
            assert audio.play.await_count == 3
            assert ("delivery_failed" in steps) == (failure != "empty")
        if failure not in ("pipeline", "offline"):
            transport.return_value.__aexit__.assert_awaited_once()
        assert "private-error" not in caplog.text
        assert manager.visit is manager.dialog is None
        await manager.unload()


async def test_autonomous_permissions(
    hass: HomeAssistant,
    hass_read_only_user: Any,
    hass_read_only_access_token: str,
    hass_ws_client: Any,
) -> None:
    from test_live_camera_tabs import _cameras
    from test_live_transcripts import Card, _card

    from custom_components.chatassistant.diagnostics import (
        async_get_config_entry_diagnostics,
    )
    from homeassistant.core import Context
    from homeassistant.exceptions import Unauthorized

    profile = deepcopy(PROFILE)
    profile.update(actions={"unlock_script": "script.example"}, push={"unlock": True})
    profile["assistant"]["serial"] = "private-serial"
    entry = await _setup(hass, doorbell_profiles=[profile])
    doors = entry.runtime_data.session_manager.doorbells
    try:
        assert not doors.profiles[0].notify_unlock
        scripts = []
        hass.services.async_register("script", "turn_on", scripts.append)
        guest = Card(
            await hass_ws_client(access_token=hass_read_only_access_token), "guest"
        )
        registration = await guest.cmd(
            "chatassistant/register", station_id=guest.station_id, name="Guest"
        )
        assert registration["success"]
        assert (await _cameras(guest))[0]["has_unlock"] is False
        denied = await guest.cmd(
            "chatassistant/camera_unlock",
            station_id=guest.station_id,
            profile_id="front",
        )
        assert denied["error"]["code"] == "unauthorized"
        assert scripts == []

        card = await _card(hass_ws_client, "indoor", "Indoor")
        assert (await _cameras(card))[0]["has_unlock"] is True
        await doors.async_test_ring("front", push=False)
        await card.drain()
        assert card.of("doorbell_incoming")[0]["unlock_script"] == "script.example"
        opened = await card.cmd(
            "chatassistant/camera_unlock",
            station_id=card.station_id,
            profile_id="front",
        )
        assert opened["success"]
        assert [call.data["entity_id"] for call in scripts] == ["script.example"]
        assert "private-serial" not in repr(
            await async_get_config_entry_diagnostics(hass, entry)
        )
        for service, data in (
            ("door_flow_get", {"profile_id": "front"}),
            ("door_flow_reset", {"profile_id": "front"}),
            ("door_flow_set", {"profile_id": "front", "flow": {}}),
            ("door_decision", {"session": "old", "answer": True}),
            ("door_talkback_test", {"text": "Test"}),
        ):
            with pytest.raises(Unauthorized):
                await hass.services.async_call(
                    "chatassistant",
                    service,
                    data,
                    blocking=True,
                    return_response=service != "door_talkback_test",
                    context=Context(user_id=hass_read_only_user.id),
                )
    finally:
        await hass.config_entries.async_unload(entry.entry_id)


async def test_repeat_rings_and_late_audio(hass: HomeAssistant) -> None:
    delivered = MagicMock(return_value=1)
    manager = DoorbellManager(hass, delivered)
    first, second = manager.configure(
        {
            "doorbell_profiles": [
                {**PROFILE, "id": "stop_dialog"},
                {
                    **PROFILE,
                    "id": "other",
                    "trigger": {"entity_id": "binary_sensor.other"},
                },
            ]
        }
    )
    audio = AsyncMock()
    listening = asyncio.Event()

    async def late(seconds: int) -> tuple[bytes, float]:
        listening.set()
        try:
            await asyncio.Future()
        except asyncio.CancelledError:
            return b"pcm", time.time()

    audio.listen.side_effect = late
    with (
        patch.object(_dialog, "open_audio") as transport,
        patch.object(_dialog, "get_pipeline", return_value=PIPELINE),
        patch.object(_dialog, "get_speaker", return_value=AsyncMock()) as speaker,
        patch.object(_dialog, "vocabulary", return_value=Identity()),
        patch.object(_dialog, "Transcriber") as transcriber,
    ):
        speaker.return_value.async_get_tts_audio.return_value = ("wav", b"speech")
        transport.return_value.__aenter__.return_value = audio
        for profile in (first, first, second):
            hass.states.async_set(profile.trigger_entity, "off")
            hass.states.async_set(profile.trigger_entity, "on")
        await asyncio.wait_for(listening.wait(), 2)
        await hass.async_block_till_done()
        assert manager.visit.profile is first
        assert delivered.call_count == 2 and transport.call_count == 1
        await manager.unload()
        transcriber.assert_not_called()
        assert not manager.dialog_tasks
        manager._direct_ring(first)
        hass.states.async_set(first.trigger_entity, "off")
        hass.states.async_set(first.trigger_entity, "on")
        await hass.async_block_till_done()
        assert delivered.call_count == 2


async def test_listener_cancel_during_close(hass: HomeAssistant) -> None:
    """A failed socket close during shutdown must not start a reconnect loop."""
    ready = asyncio.Event()

    async def receive() -> None:
        ready.set()
        await asyncio.Future()

    with patch.object(eufy, "connection") as connection:
        connection.return_value.__aenter__.return_value.receive = receive
        connection.return_value.__aexit__.side_effect = ConnectionError
        task = hass.async_create_background_task(
            door_audio.watch_rings(hass, {}, MagicMock()), "test ring listener"
        )
        await asyncio.wait_for(ready.wait(), 2)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(task, 2)
        connection.assert_called_once()


async def test_closed_socket_during_playback(hass: HomeAssistant) -> None:
    ws = AsyncMock()
    ws.closed = False
    device = door_audio.Eufy(hass, ws, "test")

    async def request(command: str, *args: Any, **kwargs: Any) -> None:
        if command == "device.talkback_audio_data":
            ws.closed = True
            raise ConnectionError
        assert command.startswith("device.start_")

    with (
        patch.object(device, "request", request),
        patch.object(eufy, "encode", return_value=[b"frame"]),
        pytest.raises(ConnectionError),
    ):
        async with device.stream("livestream"):
            await device.play(b"audio", MagicMock())


@pytest.mark.parametrize(
    ("entity", "value"),
    [
        ("person.test", "home"),
        ("binary_sensor.test", "on"),
        ("group.test", "home"),
        ("zone.test", "2"),
    ],
)
async def test_presence(hass: HomeAssistant, entity: str, value: str) -> None:
    manager = DoorbellManager(hass, lambda *_: 0)
    profile = manager.configure({"doorbell_profiles": [deepcopy(PROFILE)]})[0]
    dialog = door_dialog.Dialog(_visit(manager, profile))
    assert dialog.presence
    dialog.settings["presence"] = ["person.missing", entity]
    hass.states.async_set(entity, "0" if entity.startswith("zone.") else "off")
    assert not dialog.presence
    hass.states.async_set(entity, value)
    assert dialog.presence
    await manager.unload()


async def test_presence_migration(hass: HomeAssistant) -> None:
    flows = door_flow.DoorFlows(hass)
    legacy = {
        "schema": 1,
        "start": "message",
        "steps": [{"id": "message", "text": "Test", "expect": "end", "decision": True}],
    }
    await flows.store.async_save({"front": legacy})
    default = door_flow.standard(Identity())
    flow = (await flows.access("front", default))["flow"]
    door_flow.validate(flow)
    assert door_flow.simulate(flow, "", "", False)["target"] == "message"
    absent = door_flow.simulate(flow, "", "", False, presence=False)
    assert absent["target"] != "message"
    assert (await flows.access("front", default, "set", flow))["flow"] == flow
    guard = next(s for s in flow["steps"] if s["expect"] == "presence")
    guard["no"] = guard["id"]
    with pytest.raises(door_flow.FlowError, match="cycle"):
        door_flow.validate(flow)
    del guard["no"]
    with pytest.raises(door_flow.FlowError, match="step"):
        door_flow.validate(flow)


@pytest.mark.parametrize(
    ("answers", "prompts", "saved"),
    [
        (["Zoll", "nein"], ["who", "message", "goodbye"], False),
        (["Besuch", "oben", ""], ["who", "whom", "message", "goodbye"], False),
        (["Zoll", "ja", ""], ["who", "message", "record", "goodbye"], False),
        (["Zoll", "ja", "Privat"], ["who", "message", "record", "goodbye"], True),
        (
            ["Zoll", "wie bitte", "yes", "yes", "repeat", "Privat"],
            ["who", "message", "message", "message", "record", "record", "goodbye"],
            True,
        ),
        (["was"] * 4 + ["nein"], ["who"] * 4 + ["message", "goodbye"], False),
    ],
)
async def test_leave_message(
    hass: HomeAssistant,
    answers: list[str],
    prompts: list[str],
    saved: bool,
    tmp_path: Any,
) -> None:
    manager = DoorbellManager(hass, lambda *_: 0)
    profile = manager.configure({"doorbell_profiles": [deepcopy(PROFILE)]})[0]
    profile.assistant["presence"] = ["person.test"]
    hass.states.async_set("person.test", "not_home")
    visit = _visit(manager, profile)
    dialog = manager.dialog = door_dialog.Dialog(visit)
    logs = []

    async def save(entries: Any, *args: Any, **kwargs: Any) -> None:
        logs.extend(entries)

    manager.save = save
    events = []
    hass.bus.async_listen(
        "chatassistant_door_step", callback(lambda e: events.append(e.data))
    )
    services = []
    hass.services.async_register(
        "notify", "mobile_app_example", lambda c: services.append(c.data)
    )
    notifier = SimpleNamespace(
        registered_targets={"mobile_app_example": "test"},
        async_send_message=AsyncMock(),
    )
    hass.data["mobile_app"] = {
        "notify": notifier,
        "config_entries": {"test": SimpleNamespace(data={"device_name": "Example"})},
    }
    audio = AsyncMock()
    audio.listen.side_effect = [
        (b"\x01\x00" if answer else b"", time.time()) for answer in answers
    ]
    speaker = MagicMock(supported_languages=["en"])
    speaker.async_get_tts_audio = AsyncMock(return_value=("wav", b"test"))
    with (
        patch.object(_dialog, "get_pipeline", return_value=PIPELINE),
        patch.object(_dialog, "vocabulary", return_value=Identity()),
        patch.object(_dialog, "get_speaker", return_value=speaker),
        patch.object(_dialog, "open_audio") as transport,
        patch.object(_dialog, "Transcriber") as provider,
        patch(
            "custom_components.chatassistant.call_media.media_dir",
            return_value=tmp_path,
        ),
    ):
        transport.return_value.__aenter__.return_value = audio
        provider.return_value.async_transcribe_stream = AsyncMock(
            side_effect=[a for a in answers if a]
        )
        await dialog.run()
        await hass.async_block_till_done()
    assert [c.args[0] for c in speaker.async_get_tts_audio.await_args_list] == prompts
    assert all(e["presence"] is False for e in events)
    assert "Privat" not in repr([services, events])
    assert dialog.decision is None
    attachments = [
        call
        for call in notifier.async_send_message.await_args_list
        if "attachment" in call.kwargs["data"]
    ]
    assert len(attachments) == len(logs) == int(saved)
    files = list(tmp_path.glob("*.voice.wav"))
    assert len(files) == int(saved)
    if saved:
        call = attachments[0]
        assert call.args[0] == "voicemail\nPrivat"
        assert logs[0]["text"] == "Privat"
        assert call.kwargs["target"] == ["test"]
        assert call.kwargs["data"]["attachment"]["url"].endswith(
            files[0].name.split(".")[0]
        )
        assert audio.listen.await_args.args == (20,)
        with wave.open(str(files[0])) as stream:
            assert stream.getframerate() == door_audio.RATE
            assert stream.readframes(1) == b"\x01\x00"
    manager.dialog = None
    await manager.unload()


@pytest.mark.parametrize(
    ("phase", "kept"), [("accepted", True), ("intercom", True), ("ended", False)]
)
async def test_takeover_during_goodbye(
    hass: HomeAssistant, phase: str, kept: bool, tmp_path: Any
) -> None:
    """A resident taking over must not lose the message the visitor just left."""
    manager = DoorbellManager(hass, lambda *_: 0)
    profile = manager.configure({"doorbell_profiles": [deepcopy(PROFILE)]})[0]
    profile.assistant["presence"] = ["person.test"]
    hass.states.async_set("person.test", "not_home")
    visit = _visit(manager, profile)
    dialog = manager.dialog = door_dialog.Dialog(visit)
    notifier = SimpleNamespace(
        registered_targets={"mobile_app_example": "test"},
        async_send_message=AsyncMock(),
    )
    hass.data["mobile_app"] = {
        "notify": notifier,
        "config_entries": {"test": SimpleNamespace(data={"device_name": "Example"})},
    }
    answers = ["Zoll", "ja", "Privat"]
    audio = AsyncMock()
    heard: list[str] = []
    task: asyncio.Task[None] | None = None

    async def listen(*args: Any) -> tuple[bytes, float]:
        heard.append(answers[len(heard)])
        return b"\x01\x00", time.time()

    taken = threading.Event()
    real_save = door_dialog.save_voice

    def save_voice(*args: Any) -> str:
        # Storage still runs when the resident takes over.
        taken.wait(5)
        return real_save(*args)

    async def play(*args: Any) -> None:
        if len(heard) == len(answers) and task:
            taken.set()
            # The goodbye: what accept, talk or the visit end do to the dialog.
            visit.phase = phase
            if phase != "intercom":
                manager.dialog = None
            task.cancel()
            await asyncio.sleep(0)

    audio.listen.side_effect = listen
    audio.play.side_effect = play
    speaker = MagicMock(supported_languages=["en"])
    speaker.async_get_tts_audio = AsyncMock(return_value=("wav", b"test"))
    with (
        patch.object(_dialog, "get_pipeline", return_value=PIPELINE),
        patch.object(_dialog, "vocabulary", return_value=Identity()),
        patch.object(_dialog, "get_speaker", return_value=speaker),
        patch.object(_dialog, "open_audio") as transport,
        patch.object(_dialog, "Transcriber") as provider,
        patch.object(_dialog, "save_voice", save_voice),
        patch(
            "custom_components.chatassistant.call_media.media_dir",
            return_value=tmp_path,
        ),
    ):
        transport.return_value.__aenter__.return_value = audio
        provider.return_value.async_transcribe_stream = AsyncMock(side_effect=answers)
        task = hass.async_create_task(dialog.run())
        await asyncio.gather(task, return_exceptions=True)
        await hass.async_block_till_done()
    sent = [
        call.args[0]
        for call in notifier.async_send_message.await_args_list
        if "attachment" in call.kwargs["data"]
    ]
    assert sent == (["voicemail\nPrivat"] if kept else [])
    assert visit.outcome == ("message" if kept else "visitor")
    manager.dialog = None
    await manager.unload()


@pytest.mark.parametrize("reply", ["coming", "takeover", "leave", "service"])
async def test_quick_reply(
    hass: HomeAssistant, reply: str, caplog: pytest.LogCaptureFixture
) -> None:
    """Only one phone wins, even while the door is still speaking."""
    profile = deepcopy(PROFILE)
    profile["assistant"].update(
        transcript=True,
        targets=["notify.mobile_app_first", "notify.mobile_app_second"],
        replies={"de": ["Gleich da"], "en": ["Coming now"]},
    )
    entry = await _setup(hass, doorbell_profiles=[profile])
    manager = entry.runtime_data.session_manager.doorbells
    hass.states.async_set("sensor.expected", "dhl")
    notifier = SimpleNamespace(
        registered_targets={"mobile_app_first": "a", "mobile_app_second": "b"},
        async_send_message=AsyncMock(),
    )
    hass.data["mobile_app"] = {
        "notify": notifier,
        "config_entries": {
            "a": SimpleNamespace(data={"device_name": "First", "os_name": "iOS"}),
            "b": SimpleNamespace(data={"device_name": "Second", "os_name": "Android"}),
        },
    }
    speaking = asyncio.Event()
    played = []
    interrupted = asyncio.Event()
    logs = []

    async def save(entries: Any, *args: Any, **kwargs: Any) -> None:
        logs.extend(entries)

    manager.save = save
    audio = AsyncMock()
    audio.listen.return_value = (b"pcm", time.time())
    speaker = MagicMock(supported_languages=["de", "en-GB"])

    async def synthesize(text: str, language: str, options: Any) -> tuple[str, bytes]:
        return "wav", text.encode()

    speaker.async_get_tts_audio = AsyncMock(side_effect=synthesize)

    async def play(data: bytes, started: Callable[[], None]) -> None:
        started()
        played.append(data.decode())
        if len(played) == 4:
            speaking.set()
            try:
                await asyncio.Future()
            finally:
                await asyncio.sleep(0)
                interrupted.set()
        if len(played) > 4:
            assert interrupted.is_set()

    audio.play.side_effect = play
    event = "mobile_app_notification_action"
    caplog.set_level("DEBUG", logger="custom_components.chatassistant.doorbell")
    with (
        patch.object(_dialog, "get_pipeline", return_value=PIPELINE),
        patch.object(_dialog, "get_speaker", return_value=speaker),
        patch.object(_dialog, "open_audio") as transport,
        patch.object(_dialog, "Transcriber") as provider,
    ):
        transport.return_value.__aenter__.return_value = audio
        provider.return_value.async_transcribe_stream = AsyncMock(
            side_effect=["ja", "DHL", "nein"]
        )
        try:
            manager._ring(manager.profiles[0], {"event_id": "ring"}, test=False)
            await asyncio.wait_for(speaking.wait(), 5)
            dialog = manager.dialog
            await dialog.drain()
            calls = notifier.async_send_message.await_args_list
            ios = [
                c.kwargs["data"]["actions"]
                for c in calls
                if c.kwargs["target"] == ["a"]
            ]
            android = [
                c.kwargs["data"]["actions"]
                for c in calls
                if c.kwargs["target"] == ["b"]
            ]
            assert [a["title"] for a in ios[-1]] == [
                "Gleich da",
                "Bitte abstellen",
                "Bitte morgen wiederkommen",
                "Ich übernehme",
            ]
            assert all(len(batch) <= 3 for batch in android)
            assert all(a in android[-1] + android[-2] for a in ios[-1])
            assert len(ios[1]) == 3  # Still waiting for signature confirmation.
            actions = {a["action"].split("_")[-1]: a["action"] for a in ios[-1]}
            hass.bus.async_fire(
                event, {"action": actions["coming"].replace(dialog.visit_id, "old")}
            )
            hass.states.async_set("sensor.expected", "other")
            hass.bus.async_fire(event, {"action": actions["leave"]})
            await hass.async_block_till_done()
            assert dialog.reply is None
            hass.states.async_set("sensor.expected", "dhl")
            if reply == "service":
                result = await hass.services.async_call(
                    "chatassistant",
                    "door_decision",
                    {"session": dialog.session, "reply": "tomorrow"},
                    blocking=True,
                    return_response=True,
                )
                assert result == {"accepted": True}
            else:
                hass.bus.async_fire(event, {"action": actions[reply], "device_id": "a"})
                hass.bus.async_fire(
                    event, {"action": actions["tomorrow"], "device_id": "b"}
                )
            await asyncio.wait_for(asyncio.gather(*manager.dialog_tasks), 3)
            assert interrupted.is_set() and manager.dialog is None
            assert len(played) == (4 if reply == "takeover" else 5)
            expected = ios[-1][
                {"coming": 0, "leave": 1, "service": 2, "takeover": 3}[reply]
            ]["title"]
            if reply != "takeover":
                assert played[-1] == expected
            assert logs[-1]["sender"] == "Antwort per Handy"
            assert logs[-1]["text"] == expected
            caplog.clear()
            hass.bus.async_fire(event, {"action": actions["coming"]})
            await hass.async_block_till_done()
            assert "Ignored stale" in caplog.text
            assert "Gleich da" not in caplog.text
            assert dialog.decision is None
        finally:
            await hass.config_entries.async_unload(entry.entry_id)
            assert manager._action_unsub is None


async def test_monitor_metadata_and_isolation(hass: HomeAssistant) -> None:
    """Ignore other devices and prefer packet metadata over stream metadata."""
    ws = AsyncMock()
    device = door_audio.Eufy(hass, ws, "test")
    started = {
        "source": "device",
        "serialNumber": "test",
        "event": "livestream started",
    }
    audio = {**started, "event": "livestream audio data", "buffer": {"data": [1, 2]}}
    ws.receive_json.side_effect = [
        {"type": "event", "event": {**started, "metadata": {"audioCodec": "AAC_LC"}}},
        {"type": "event", "event": {**audio, "serialNumber": "other"}},
        {"type": "event", "event": audio},
        {"type": "event", "event": {**audio, "metadata": {"audioCodec": "unknown"}}},
    ]
    writer = MagicMock(drain=AsyncMock())
    with pytest.raises(ValueError):
        await device.feed_audio(writer)
    writer.write.assert_called_once_with(b"\x01\x02")


async def test_monitor_subscription(hass: HomeAssistant) -> None:
    """Joining a shared stream never touches talkback or sends stop."""
    ws = AsyncMock()
    ws.receive_json.side_effect = [
        {"type": "result", "messageId": "1", "success": True, "result": {}},
        {
            "type": "event",
            "event": {
                "source": "device",
                "serialNumber": "test",
                "event": "livestream started",
            },
        },
    ]
    device = door_audio.Eufy(hass, ws, "test")
    reader = asyncio.StreamReader()
    reader.feed_data(bytes(2000))
    packets: asyncio.Queue[bytes] = asyncio.Queue()

    @asynccontextmanager
    async def decoder(fmt: str) -> AsyncIterator[asyncio.StreamReader]:
        assert fmt == "s16le"
        yield reader

    with patch.object(device, "decoded_audio", decoder):
        async with asyncio.TaskGroup() as group:
            task = group.create_task(device.monitor(packets.put_nowait))
            async with asyncio.timeout(2):
                assert await packets.get() == bytes(2000)
            task.cancel()
    ws.send_json.assert_awaited_once_with(
        {"command": "device.start_livestream", "serialNumber": "test", "messageId": "1"}
    )


@pytest.mark.parametrize("fail", [False, True])
async def test_listen_ws(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
    fail: bool,
) -> None:
    """Only admins on the authorized station can receive the private audio."""
    profile = {
        **PROFILE,
        "adapter": "eufy",
        "assistant": {"url": "ws://example.test", "serial": "test"},
    }
    entry = await _setup(hass, **{CONF_DOORBELL_PROFILES: [profile]})
    admin = await _card(hass_ws_client, "st_audio", "Audio")
    guest = Card(
        await hass_ws_client(access_token=hass_read_only_access_token), "st_guest"
    )
    assert (
        await guest.cmd(
            "chatassistant/register", station_id=guest.station_id, name="Guest"
        )
    )["success"]

    async def camera(card: Card) -> dict[str, Any]:
        result = await card.cmd("chatassistant/cameras", station_id=card.station_id)
        return result["result"]["cameras"][0]

    async def listen(card: Card, **extra: Any) -> dict[str, Any]:
        return await card.cmd(
            "chatassistant/camera_prepare",
            station_id=card.station_id,
            profile_id="front",
            listen=True,
            **extra,
        )

    assert (await camera(admin))["listen"]
    assert not (await camera(guest)).get("listen")
    assert not (await listen(guest))["success"]
    assert not (await listen(admin, talkback="live"))["success"]
    sent, closed = asyncio.Event(), asyncio.Event()

    async def monitor(send: Callable[[bytes], None]) -> None:
        send(b"\x00\x01")
        sent.set()
        if fail:
            raise ConnectionError
        await asyncio.Future()

    @asynccontextmanager
    async def opened(*args: Any) -> AsyncIterator[Any]:
        try:
            yield SimpleNamespace(monitor=monitor)
        finally:
            closed.set()

    with patch.object(eufy, "connection", opened):
        reply = await listen(admin)
        assert reply["success"]
        async with asyncio.timeout(3):
            await sent.wait()
            await admin.drain()
            await guest.drain()
            assert {"pcm": "AAE="} in admin.events
            assert not any("pcm" in event for event in guest.events)
            assert ({"ended": True} in admin.events) is fail
            assert (await admin.cmd("unsubscribe_events", subscription=reply["id"]))[
                "success"
            ]
            await closed.wait()
    await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize("consent", [True, False])
async def test_visit_feed(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
    caplog: pytest.LogCaptureFixture,
    consent: bool,
) -> None:
    """Admins see what the door does; the sentence only with the visitor's yes."""
    entry = await _setup(hass, **{CONF_DOORBELL_PROFILES: [deepcopy(PROFILE)]})
    doors = entry.runtime_data.session_manager.doorbells
    visit = doors.visit = _visit(doors, doors.profiles[0])
    admin = await _card(hass_ws_client, "st_feed", "Feed")
    guest = Card(
        await hass_ws_client(access_token=hass_read_only_access_token), "st_guest"
    )
    assert (
        await guest.cmd(
            "chatassistant/register", station_id=guest.station_id, name="Guest"
        )
    )["success"]
    for card, allowed in ((admin, True), (guest, False)):
        watch = await card.cmd(
            "chatassistant/door_visit",
            station_id=card.station_id,
            action="watch",
            event_id="event",
        )
        status = await card.cmd("chatassistant/door_flow", action="status")
        assert watch["success"] is status["success"] is allowed
        if allowed:
            assert status["result"][0]["id"] == "front"
    visit.show("listen")
    visit.show("listen")
    visit.heard("Private sentence")
    visit.transcript_consent = consent
    visit.heard("")
    visit.heard("Private sentence")
    visit.note("parcel")
    visit.note("visitor")
    visit.show("busy")
    visit.stop()
    visit.heard("Too late")
    await admin.drain()
    await guest.drain()
    feed = [event for event in admin.events if "phase" in event]
    assert [e["activity"] for e in feed] == [
        "",
        "listen",
        *(["listen"] if consent else []),
        "busy",
        "",
    ]
    assert [e["transcript_consent"] for e in feed][-1] is consent
    sentences = [e["visitor_sentence"] for e in feed if "visitor_sentence" in e]
    assert sentences == (["Private sentence"] * 2 if consent else [])
    assert feed[-1]["phase"] == "ended" and feed[-1]["outcome"] == "parcel"
    assert "visitor_sentence" not in feed[-1]
    assert not [event for event in guest.events if "phase" in event]
    # HA's own websocket debug log shows sent frames; ours must not.
    assert not [
        r
        for r in caplog.records
        if "chatassistant" in r.name and "Private" in r.message
    ]
    await hass.config_entries.async_unload(entry.entry_id)


async def test_visit_outcome(hass: HomeAssistant) -> None:
    """Takeover, hang-up and error each leave a clear outcome."""
    manager = DoorbellManager(hass, lambda *_: 0)
    profile = manager.configure({"doorbell_profiles": [deepcopy(PROFILE)]})[0]
    # A classic visit has no outcome and never shows a sentence.
    plain = DoorVisit(manager, profile, "plain")
    plain.auto.cancel()
    plain.deadline.cancel()
    plain.transcript_consent = True
    manager.visit = plain
    plain.note("parcel")
    plain.heard("x")
    plain.publish()
    assert plain.outcome == plain.visitor_sentence == ""
    sent: list[dict[str, Any]] = []
    plain.watchers["w"] = sent.append
    plain.publish()
    assert "outcome" not in sent[-1] and "activity" not in sent[-1]
    for end, before, outcome in (
        ("takeover", "", "visitor"),
        ("takeover", "parcel", "parcel"),
        ("accepted", "", "visitor"),
        ("accepted", "message", "message"),
        ("ended", "", "unanswered"),
        ("ended", "visitor", "visitor"),
    ):
        visit = manager.visit = _visit(manager, profile)
        visit.activity = "play"
        if before:
            visit.note(before)
        if end == "takeover":
            visit.takeover("resident")
        else:
            visit.stop(end)
        assert (visit.outcome, visit.activity) == (outcome, ""), end
    manager.visit = None
    await manager.unload()
