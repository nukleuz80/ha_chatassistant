"""Interpreting at the door with fake providers and a scripted doorbell."""

from __future__ import annotations

import asyncio
import base64
from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import asynccontextmanager
import json
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

import pytest
from test_live_camera_tabs import DOORBELL, RESTRICTED, _cameras, _profile
from test_live_doorbell import _setup
from test_live_transcripts import Card, _card

from custom_components.chatassistant.const import CONF_DOORBELL_PROFILES
from custom_components.chatassistant.door import translate as _translate
from custom_components.chatassistant.door_phrases import AGAIN, CHOICES, NOTICE, PHRASES
from custom_components.chatassistant.doorbell import DoorVisit
from custom_components.chatassistant.transcription import (
    EngineChoice,
    TranscriptionError,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

ROOT = "custom_components.chatassistant."
AGENT = "ai_task.test_translator"
SPEECH = b"\x01\x00" * 800
ASSISTANT = {
    "mode": "off",
    "serial": "demo-device",
    "url": "ws://example.test",
    "pipeline": "demo",
    "translate": True,
}


class Door:
    """The doorbell, its recognizer, its voice and the translating AI."""

    default_options = None

    def __init__(self) -> None:
        self.heard: asyncio.Queue[bytes | Exception] = asyncio.Queue()
        self.said: list[tuple[str, str]] = []
        self.events: list[str] = []
        self.understood: dict[str, str] = {}
        self.voices = ["de-DE", "en-US", "pl-PL", "fr-FR"]
        self.ears = ["de-DE", "pl-PL", "fr-FR"]
        self.voice_error: Exception | None = None
        self.silent = False
        self.ai_error = False
        self.opened = 0
        self.closed = 0
        self.play_gate: asyncio.Event | None = None

    # speaker
    @property
    def supported_languages(self) -> list[str]:
        return self.voices

    async def async_get_tts_audio(
        self, text: str, language: str, options: dict[str, Any]
    ) -> tuple[str, bytes]:
        if self.voice_error:
            raise self.voice_error
        return ("wav", b"" if self.silent else f"{language}|{text}".encode())

    # doorbell
    async def play(self, audio: bytes, started: Callable[[], None]) -> None:
        self.events.append("play")
        started()
        if self.play_gate:
            await self.play_gate.wait()
        language, _, text = audio.decode().partition("|")
        self.said.append((language, text))

    async def listen(self, seconds: int) -> tuple[bytes, float]:
        self.events.append("listen")
        try:
            result = await self.heard.get()
        except asyncio.CancelledError:
            self.events.append("released")
            raise
        if isinstance(result, Exception):
            raise result
        return result, 0.0

    @asynccontextmanager
    async def open(self, *args: Any) -> AsyncIterator[Door]:
        self.opened += 1
        try:
            yield self
        finally:
            self.closed += 1

    # AI
    async def generate(self, hass: HomeAssistant, **kwargs: Any) -> Any:
        if self.ai_error:
            raise HomeAssistantError("down")
        prompt = kwargs["instructions"]
        text = prompt.split("<<<TEXT\n")[1].split("\nTEXT>>>")[0]
        target = prompt.split("Target language: ")[1].split(")")[0].split("(")[1]
        return SimpleNamespace(data={"language": "xx", "translation": f"{target}:{text}"})


@pytest.fixture
def door() -> Iterator[Door]:
    fake = Door()

    class Recognizer:
        engine_option = ""

        def __init__(self, hass: HomeAssistant) -> None:
            pass

        def resolve(self, language: str | None = None) -> EngineChoice:
            if not fake.ears:
                raise TranscriptionError("no_engine", "none")
            engine = SimpleNamespace(supported_languages=fake.ears)
            return EngineChoice("stt.demo", engine, fake.ears[0], "Demo")

        async def async_transcribe_stream(
            self, choice: EngineChoice, stream: AsyncIterator[bytes]
        ) -> str:
            assert b"".join([chunk async for chunk in stream])
            return fake.understood.get(choice.language, "")

    pipeline = SimpleNamespace(
        language="de",
        tts_engine="tts.demo",
        tts_language="de-DE",
        tts_voice="x",
        stt_engine="stt.demo",
        stt_language="de-DE",
    )
    with (
        patch(ROOT + "door.dialog.get_pipeline", return_value=pipeline),
        patch(ROOT + "door.dialog.get_speaker", return_value=fake),
        patch(ROOT + "door_audio.open_audio", fake.open),
        patch(ROOT + "door.translate.Transcriber", Recognizer),
        patch(ROOT + "translation._async_generate_data", fake.generate),
    ):
        yield fake


class Talk:
    """One resident with the card open."""

    def __init__(self, card: Card, doors: Any) -> None:
        self.card = card
        self.doors = doors
        self.subscription = 0

    async def start(self, language: str = "pl", profile: str = RESTRICTED) -> Any:
        reply = await self.card.cmd(
            "chatassistant/door_translate",
            station_id=self.card.station_id,
            action="start",
            profile_id=profile,
            value=language,
        )
        self.subscription = self.card.next_id
        return reply

    async def send(self, action: str, value: str = "", event: str = "") -> bool:
        await self.card.drain()
        return bool(
            (
                await self.card.cmd(
                    "chatassistant/door_translate",
                    station_id=self.card.station_id,
                    action=action,
                    event_id=event or self.card.events[-1]["event_id"],
                    value=value,
                )
            )["success"]
        )

    async def until(self, check: Callable[[dict[str, Any]], Any]) -> dict[str, Any]:
        async with asyncio.timeout(5):
            while True:
                await self.card.drain()
                if self.card.events and check(self.card.events[-1]):
                    return self.card.events[-1]
                await asyncio.sleep(0.01)

    async def phase(self, name: str) -> dict[str, Any]:
        return await self.until(lambda event: event["phase"] == name)

    async def finish(self) -> None:
        if self.doors.visit:
            self.doors.visit.stop()
        await asyncio.gather(*self.doors.dialog_tasks, return_exceptions=True)
        assert self.doors.visit is None


async def _talk(
    hass: HomeAssistant,
    hass_ws_client: Any,
    ai: bool = True,
    *,
    adapter: str = "eufy",
    **assistant: Any,
) -> Talk:
    profile = _profile(
        RESTRICTED, adapter=adapter, assistant={**ASSISTANT, **assistant}
    )
    entry = await _setup(hass, door_ai=False, **{CONF_DOORBELL_PROFILES: [profile]})
    hass.config.language = "de"
    if ai:
        hass.states.async_set(AGENT, "unknown")
        entry.runtime_data.translator.update_options(
            {"translation_agent": AGENT, "translation_language": "de"}
        )
    card = await _card(hass_ws_client, "st_demo_admin", "Test")
    return Talk(card, entry.runtime_data.session_manager.doorbells)


def test_every_language_has_every_sentence() -> None:
    keys = {NOTICE, AGAIN, *CHOICES}
    for language, sentences in PHRASES.items():
        assert set(sentences) == keys, language
        assert all(text.strip() == text and text for text in sentences.values())


async def test_conversation_in_both_directions(
    hass: HomeAssistant,
    hass_ws_client: Any,
    door: Door,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Notice first, then turns; nothing of it remains afterwards."""
    talk = await _talk(hass, hass_ws_client)
    door.understood = {"pl-PL": "Mam paczkę", "de-DE": "Einen Moment"}
    assert (await talk.start())["success"]
    await talk.phase("listening")
    assert door.said == [("pl-PL", PHRASES["pl"][NOTICE])]
    assert door.events[:2] == ["play", "listen"]

    door.heard.put_nowait(SPEECH)
    state = await talk.until(lambda e: e["lines"])
    assert state["lines"][0] == {
        "who": "guest",
        "text": "de:Mam paczkę",
        "other": "Mam paczkę",
        "state": "done",
    }
    await talk.phase("listening")

    # Speaking waits until the decoder of the microphone is closed.
    door.events.clear()
    assert await talk.send("phrase", "leave")
    await talk.until(lambda e: e["lines"][-1]["state"] == "spoken")
    assert door.events[:2] == ["released", "play"]
    assert door.said[-1] == ("pl-PL", PHRASES["pl"]["leave"])

    assert await talk.send("text", " Danke! ")
    await talk.until(lambda e: len(e["lines"]) == 3 and e["lines"][2]["state"] == "spoken")
    assert door.said[-1] == ("pl-PL", "pl:Danke!")

    assert await talk.send("audio", base64.b64encode(SPEECH).decode())
    state = await talk.until(
        lambda e: len(e["lines"]) == 4 and e["lines"][3]["state"] == "spoken"
    )
    assert state["lines"][3]["text"] == "Einen Moment"
    assert door.said[-1] == ("pl-PL", "pl:Einen Moment")

    visit = talk.doors.visit
    assert (
        await talk.card.cmd("unsubscribe_events", subscription=talk.subscription)
    )["success"]
    await talk.finish()
    assert door.opened == door.closed == 1
    assert not visit.talk and not visit.waiting
    entry = hass.config_entries.async_entries("chatassistant")[0]
    memory = str(entry.runtime_data.translator._memory)
    logged = "".join(
        record.getMessage()
        for record in caplog.records
        if record.name.startswith("custom_components")
    )
    for text in ("Mam paczkę", "Danke", "Einen Moment"):
        assert text not in logged
        assert text not in memory


async def test_offer_depends_on_services(
    hass: HomeAssistant, hass_ws_client: Any, door: Door
) -> None:
    """The card only offers what the door can say and understand."""
    talk = await _talk(hass, hass_ws_client)

    async def offer() -> dict[str, Any] | None:
        camera = (await _cameras(talk.card))[0]
        assert "demo-device" not in json.dumps(camera)
        return camera.get("translate")

    found = await offer()
    assert found and found["home"] == "de"
    assert {i["code"]: i["hear"] for i in found["languages"]} == {
        "en": False,
        "pl": True,
        "fr": True,
    }
    assert found["text"] and found["voice"]
    assert [p["key"] for p in found["phrases"]] == list(CHOICES)
    assert found["phrases"][0]["text"] == PHRASES["de"]["leave"]

    door.ears = []
    found = await offer()
    assert found and not found["voice"]
    assert not any(item["hear"] for item in found["languages"])

    # Without an AI only the enclosed sentences remain.
    hass.states.async_remove(AGENT)
    found = await offer()
    assert found and not found["text"]
    assert [item["code"] for item in found["languages"]] == ["en", "pl"]

    door.voices = ["de-DE"]
    assert await offer() is None
    door.voices = ["pl"]
    with patch(ROOT + "door.dialog.get_pipeline", side_effect=KeyError):
        assert await offer() is None


@pytest.mark.parametrize(
    ("adapter", "assistant"),
    [("generic", {}), ("eufy", {"translate": False}), ("eufy", {"url": ""})],
)
async def test_off_by_default(
    hass: HomeAssistant,
    hass_ws_client: Any,
    door: Door,
    adapter: str,
    assistant: dict[str, Any],
) -> None:
    talk = await _talk(hass, hass_ws_client, adapter=adapter, **assistant)
    assert "translate" not in (await _cameras(talk.card))[0]
    assert (await talk.start())["error"]["code"] == "unavailable"
    assert door.opened == 0


async def test_only_administrators_and_known_doors(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
    door: Door,
) -> None:
    talk = await _talk(hass, hass_ws_client)
    guest = Card(
        await hass_ws_client(access_token=hass_read_only_access_token), "st_guest"
    )
    await guest.cmd("chatassistant/register", station_id="st_guest", name="Gast")
    assert not (await Talk(guest, talk.doors).start())["success"]
    assert "translate" not in (await _cameras(guest))[0]
    assert not (await talk.start(profile="other"))["success"]
    assert not (await talk.start("ja"))["success"]
    assert door.opened == 0

    # A second device neither speaks nor reads along.
    assert (await talk.start())["success"]
    event = (await talk.phase("listening"))["event_id"]
    other = Talk(await _card(hass_ws_client, "st_other", "Zweites"), talk.doors)
    assert (await other.start())["error"]["code"] == "busy"
    other.card.events.append({"event_id": event})
    assert not await other.send("phrase", "leave")
    assert not (
        await other.card.cmd(
            "chatassistant/door_visit",
            station_id="st_other",
            event_id=event,
            action="watch",
        )
    )["success"]
    assert not await talk.send("phrase", "leave", event="wrong")
    await talk.finish()
    assert not await talk.send("phrase", "leave")


async def test_ready_sentences_without_ai_or_microphone(
    hass: HomeAssistant, hass_ws_client: Any, door: Door
) -> None:
    """Stage one: no recognition, so there is no notice and no listening."""
    talk = await _talk(hass, hass_ws_client, ai=False)
    assert (await talk.start())["success"]
    await talk.phase("paused")
    assert door.events == []
    assert await talk.send("phrase", "coming")
    await talk.until(lambda e: e["lines"] and e["lines"][0]["state"] == "spoken")
    assert door.said == [("pl-PL", PHRASES["pl"]["coming"])]
    # Free text needs the AI. The conversation survives the refusal.
    assert await talk.send("text", "Hallo")
    await talk.until(lambda e: e["lines"][-1]["state"] == "failed")
    await talk.phase("paused")
    assert "listen" not in door.events
    await talk.finish()


async def test_invalid_input_is_refused(
    hass: HomeAssistant, hass_ws_client: Any, door: Door
) -> None:
    talk = await _talk(hass, hass_ws_client)
    await talk.start()
    await talk.phase("listening")
    for action, value in (
        ("phrase", NOTICE),
        ("phrase", "unlock"),
        ("text", "  "),
        ("text", "x" * 301),
        ("audio", "%%"),
        ("audio", ""),
        ("audio", base64.b64encode(b"abc").decode()),
        ("language", "ja"),
    ):
        assert not await talk.send(action, value), (action, value)
    door.play_gate = asyncio.Event()
    assert await talk.send("phrase", "leave")
    await talk.phase("speaking")
    assert [await talk.send("phrase", "wait") for _ in range(4)] == [True] * 3 + [False]
    door.play_gate.set()
    await talk.finish()


async def test_not_understood_and_quiet_visitor(
    hass: HomeAssistant, hass_ws_client: Any, door: Door
) -> None:
    """Ask once, then leave it to the resident instead of listening forever."""
    talk = await _talk(hass, hass_ws_client)
    await talk.start()
    await talk.phase("listening")
    door.heard.put_nowait(SPEECH)
    async with asyncio.timeout(5):
        while len(door.said) < 2:
            await asyncio.sleep(0.01)
    assert door.said[-1] == ("pl-PL", PHRASES["pl"][AGAIN])
    door.heard.put_nowait(SPEECH)
    door.heard.put_nowait(b"")
    await talk.phase("paused")
    assert len(door.said) == 2
    door.understood = {"pl-PL": "Dzień dobry"}
    assert await talk.send("listen")
    await talk.phase("listening")
    door.heard.put_nowait(SPEECH)
    assert (await talk.until(lambda e: e["lines"]))["lines"][0]["who"] == "guest"
    # The resident's own answer was not understood either.
    assert await talk.send("audio", base64.b64encode(SPEECH).decode())
    await talk.until(lambda e: e["lines"][-1]["state"] == "unheard")
    assert len(door.said) == 2
    await talk.finish()


async def test_failing_services(
    hass: HomeAssistant, hass_ws_client: Any, door: Door
) -> None:
    """The original stays readable and ready-made sentences keep working."""
    talk = await _talk(hass, hass_ws_client)
    door.understood = {"pl-PL": "Dzień dobry"}
    await talk.start()
    await talk.phase("listening")
    door.ai_error = True
    door.heard.put_nowait(SPEECH)
    state = await talk.until(lambda e: e["lines"])
    assert state["lines"][0]["state"] == "untranslated"
    assert state["lines"][0]["other"] == "Dzień dobry"
    assert await talk.send("phrase", "leave")
    await talk.until(lambda e: e["lines"][-1]["state"] == "spoken")
    door.voice_error = HomeAssistantError("down")
    assert await talk.send("phrase", "wait")
    await talk.until(lambda e: e["lines"][-1]["state"] == "failed")
    door.voice_error = None
    door.silent = True
    assert await talk.send("phrase", "thanks")
    await talk.until(lambda e: len(e["lines"]) == 4 and e["lines"][-1]["state"] == "failed")
    await talk.phase("listening")
    # A lost doorbell ends the conversation.
    door.heard.put_nowait(ConnectionError("gone"))
    await talk.phase("failed")
    await talk.finish()
    assert door.opened == door.closed == 1


async def test_no_listening_without_the_notice(
    hass: HomeAssistant, hass_ws_client: Any, door: Door
) -> None:
    talk = await _talk(hass, hass_ws_client)
    door.voice_error = HomeAssistantError("down")
    await talk.start()
    await talk.phase("failed")
    await talk.finish()
    assert "listen" not in door.events


async def test_other_language_and_translated_notice(
    hass: HomeAssistant, hass_ws_client: Any, door: Door
) -> None:
    """A language without enclosed sentences gets them from the AI."""
    talk = await _talk(hass, hass_ws_client)
    await talk.start()
    await talk.phase("listening")
    assert await talk.send("language", "fr")
    await talk.until(lambda e: e["language"] == "fr" and e["phase"] == "listening")
    assert door.said[-1] == ("fr-FR", "fr:" + PHRASES["en"][NOTICE])
    assert await talk.send("phrase", "coming")
    await talk.until(lambda e: e["lines"] and e["lines"][-1]["state"] == "spoken")
    assert door.said[-1] == ("fr-FR", "fr:" + PHRASES["en"]["coming"])
    # English can be spoken here, but not understood: no notice, no listening.
    said = len(door.said)
    assert await talk.send("language", "en")
    await talk.until(lambda e: e["language"] == "en" and e["phase"] == "paused")
    assert len(door.said) == said
    await talk.finish()


async def test_takes_over_from_the_assistant(
    hass: HomeAssistant, hass_ws_client: Any, door: Door
) -> None:
    """The device is opened only after the assistant has released it."""
    talk = await _talk(hass, hass_ws_client)
    released = asyncio.Event()

    async def dialog() -> None:
        try:
            await asyncio.Event().wait()
        finally:
            await released.wait()

    old = talk.doors.visit = DoorVisit(talk.doors, talk.doors.profiles[0], "ring")
    old.phase = "autonomous"
    old.task = hass.async_create_background_task(dialog(), "dialog")
    await asyncio.sleep(0)
    assert (await talk.start())["success"]
    await asyncio.sleep(0.05)
    assert door.opened == 0
    released.set()
    await talk.phase("listening")
    assert door.opened == 1
    # A ring meanwhile leaves the running conversation alone.
    visit = talk.doors.visit
    hass.states.async_set("binary_sensor.demo_door", "off")
    hass.states.async_set("binary_sensor.demo_door", "on")
    await hass.async_block_till_done()
    assert talk.doors.visit is visit
    await talk.finish()


async def test_time_limit(hass: HomeAssistant, hass_ws_client: Any, door: Door) -> None:
    talk = await _talk(hass, hass_ws_client)
    with patch.object(_translate, "VISIT_S", 0.2):
        await talk.start()
        await talk.phase("ended")
    await talk.finish()
    assert door.closed == door.opened


async def test_option_needs_a_complete_eufy_profile(hass: HomeAssistant) -> None:
    """The switch is saved only with everything the door needs to speak."""
    entry = await _setup(
        hass, **{CONF_DOORBELL_PROFILES: [_profile(RESTRICTED, adapter="generic")]}
    )
    configure = hass.config_entries.options.async_configure

    async def form() -> dict[str, Any]:
        flow = await hass.config_entries.options.async_init(entry.entry_id)
        await configure(flow["flow_id"], {"next_step_id": "doors"})
        await configure(flow["flow_id"], {"next_step_id": "doorbell"})
        return await configure(flow["flow_id"], {"profile_action": RESTRICTED})

    page = await form()
    data = page["data_schema"]({})
    assert data["advanced"]["dialog_translate"] is False
    data["advanced"]["camera_entity"] = DOORBELL
    page = await configure(
        page["flow_id"],
        {**data, "advanced": {**data["advanced"], "dialog_translate": True}},
    )
    assert page["errors"] == {"dialog_translate": "dialog_translate_invalid"}
    page = await configure(page["flow_id"], data)
    assert page["type"] == "create_entry", page
    assert "translate" not in page["data"][CONF_DOORBELL_PROFILES][0]["assistant"]
