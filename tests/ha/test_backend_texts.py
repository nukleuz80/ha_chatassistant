"""Backend presets and texts follow the language of Home Assistant."""

from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any
from unittest.mock import Mock

import pytest
from test_live_call_log import _setup
from test_live_push import Phones

from custom_components.chatassistant import texts
from custom_components.chatassistant.const import (
    LEGACY_AI_PROMPT,
    MODE_AUDIO,
    MODE_VIDEO,
)
from custom_components.chatassistant.doorbell import DoorbellProfile, push_data
from custom_components.chatassistant.session.calls import CallCoordinator
from homeassistant.core import HomeAssistant, ServiceCall

ROOT = Path(texts.__file__).parent
GERMAN_REPLIES = "Geht gerade nicht\nBin einkaufen\nBin unterwegs\nRufe gleich zurück"
ENGLISH_REPLIES = (
    "Can’t talk right now\nOut shopping\nOn my way\nI’ll call you right back"
)
# What installations up to 1.0.0-rc.37 have saved. Never change these: a changed
# preset has to be added as a legacy text, or it counts as the user's own.
SAVED = {
    "default_push_replies": GERMAN_REPLIES,
    "default_announce_text": "{art} von {anrufer} für {ziel}",
    "default_announce_conference_text": "{anrufer} startet eine Hauskonferenz",
    "default_remote_name": "Kumpel (Remote)",
    "default_room_name": "Kumpel (Raum)",
    "default_ai_prompt": (
        "Fasse das folgende Gespräch prägnant in 1-3 Sätzen auf Deutsch zusammen. "
        "Ist es die Nachricht eines Besuchers an der Haustür, nenne sein Anliegen."
        "\n\n{transcript}"
    ),
}


def _common(language: str) -> dict[str, str]:
    path = ROOT / "translations" / f"{language}.json"
    common: dict[str, str] = json.loads(path.read_text(encoding="utf-8"))["common"]
    return common


def test_every_used_key_exists() -> None:
    """A missing key would show up as raw text in a push or an announcement."""
    call = re.compile(r"\b(?:home_text|preset)\((.*?)\)", re.DOTALL)
    used = set()
    for path in ROOT.rglob("*.py"):
        if path.name == "texts.py":
            continue
        for arguments in call.findall(path.read_text(encoding="utf-8")):
            if key := re.search(r"(?<!f)[\"']([a-z]+(?:_[a-z0-9]+)+)[\"']", arguments):
                used.add(key[1])
    assert len(used) > 80
    for language in ("de", "en"):
        assert not used - _common(language).keys()


@pytest.mark.parametrize("key", SAVED)
@pytest.mark.parametrize("language", ["de", "en"])
async def test_saved_presets_follow_the_language(
    hass: HomeAssistant, language: str, key: str
) -> None:
    """An untouched preset is recognized in either language; own text stays."""
    await texts.async_load_texts(hass)
    hass.config.language = language
    assert _common("de")[key] == SAVED[key]
    expected = _common(language)[key]
    for stored in (None, "", SAVED[key], _common("en")[key], f" {SAVED[key]}\n"):
        assert texts.preset(hass, key, stored) == expected
    own = f"{SAVED[key]} – eigener Text"
    assert texts.preset(hass, key, own) == own


@pytest.mark.parametrize("language", ["de", "en"])
async def test_legacy_prompt_is_the_preset(hass: HomeAssistant, language: str) -> None:
    await texts.async_load_texts(hass)
    hass.config.language = language
    assert (
        texts.preset(hass, "default_ai_prompt", LEGACY_AI_PROMPT)
        == _common(language)["default_ai_prompt"]
    )


@pytest.mark.parametrize(
    ("language", "expected"),
    [("de", "Anruf"), ("gsw", "Anruf"), ("en", "Call"), ("en-GB", "Call"), ("fr", "Call")],
)
async def test_languages(hass: HomeAssistant, language: str, expected: str) -> None:
    await texts.async_load_texts(hass)
    hass.config.language = language
    assert texts.home_text(hass, "call_audio") == expected


@pytest.mark.parametrize(
    ("language", "title", "replies", "rest", "message"),
    [
        (
            "de",
            "📞 Anna ruft an",
            GERMAN_REPLIES,
            ["✏️ Antworten …", "🚫 Ablehnen"],
            "Flur · tippen zum Öffnen",
        ),
        (
            "en",
            "📞 Anna is calling",
            ENGLISH_REPLIES,
            ["✏️ Reply …", "🚫 Decline"],
            "Flur · tap to open",
        ),
    ],
)
async def test_push_with_saved_german_replies(
    hass: HomeAssistant,
    language: str,
    title: str,
    replies: str,
    rest: list[str],
    message: str,
) -> None:
    """Texts change with the language, the action ids the phone sends do not."""
    hass.config.language = language
    phones = Phones(hass)
    phones.add("Handy", "mobile_app_handy", "user", "iOS")
    entry = await _setup(
        hass, push_targets=["mobile_app_handy"], push_replies=GERMAN_REPLIES
    )
    push = entry.runtime_data.session_manager.push
    push.incoming_call("st_a", "Anna", "Flur", "audio", {"st_b"})
    await hass.async_block_till_done()
    (sent,) = phones.pushes()
    actions = sent["data"]["actions"]
    assert (sent["title"], sent["message"]) == (title, message)
    assert [a["title"] for a in actions] == [*replies.splitlines(), *rest]
    assert [a["action"].split("|")[0] for a in actions] == ["CA_R"] * 4 + ["CA_T", "CA_X"]

    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "push_replies": ""}
    )
    await hass.async_block_till_done()
    assert entry.runtime_data.session_manager.push.replies == []


@pytest.mark.parametrize(
    ("language", "video", "conference", "private"),
    [
        (
            "de",
            "Videoanruf von Anna für Flur",
            "Anna startet eine Hauskonferenz",
            "Es geht ein Anruf über ChatAssistant ein",
        ),
        (
            "en",
            "Video call from Anna for Flur",
            "Anna is starting a house conference",
            "There is an incoming ChatAssistant call",
        ),
    ],
)
async def test_announcements(
    hass: HomeAssistant,
    monkeypatch: pytest.MonkeyPatch,
    language: str,
    video: str,
    conference: str,
    private: str,
) -> None:
    hass.config.language = language
    said: list[str] = []

    async def announce(_hass: Any, _echos: Any, message: str) -> bool:
        said.append(message)
        return True

    monkeypatch.setattr(
        "custom_components.chatassistant.session_manager.async_announce", announce
    )
    entry = await _setup(
        hass,
        announce_echos=["media_player.echo"],
        announce_text=SAVED["default_announce_text"],
        announce_conference_text=SAVED["default_announce_conference_text"],
    )
    manager = entry.runtime_data.session_manager
    manager.announce_call("Anna", "Flur", MODE_VIDEO)
    manager.announce_call("Anna", "Flur", MODE_VIDEO, conference=True)
    manager.anonymize_notifications = True
    manager.announce_call("Anna", "Flur", MODE_AUDIO)
    await hass.async_block_till_done()
    assert said == [video, conference, private]


@pytest.mark.parametrize(
    ("language", "keyboard", "caption"),
    [
        (
            "de",
            [
                "📦 Paket ablegen:/ca_package, ⏳ Gleich da:/ca_moment",
                "🔓 Haustür öffnen:/ca_door, 🚫 Beenden:/ca_end",
            ],
            r"🔔 \*Besucher an Station Flur\* \(\d\d:\d\d:\d\d Uhr\)",
        ),
        (
            "en",
            [
                "📦 Leave parcel:/ca_package, ⏳ Be right there:/ca_moment",
                "🔓 Open front door:/ca_door, 🚫 End call:/ca_end",
            ],
            r"🔔 \*Visitor at station Flur\* \(\d\d:\d\d:\d\d\)",
        ),
    ],
)
async def test_telegram_buttons(
    hass: HomeAssistant, language: str, keyboard: list[str], caption: str
) -> None:
    hass.config.language = language
    photos: list[ServiceCall] = []
    hass.services.async_register("telegram_bot", "send_photo", photos.append)
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    manager.telegram_enabled = manager.telegram_send_snapshot = True
    await manager.async_send_telegram_snapshot("/tmp/test.jpg", "Flur")
    assert photos[0].data["inline_keyboard"] == keyboard
    assert re.fullmatch(caption, photos[0].data["caption"])


@pytest.mark.parametrize(
    ("language", "message", "buttons"),
    [
        ("de", "Es hat geklingelt.", ["Ansehen", "Tür öffnen"]),
        ("en", "Someone rang the doorbell.", ["View", "Open door"]),
    ],
)
async def test_doorbell_push(
    hass: HomeAssistant, language: str, message: str, buttons: list[str]
) -> None:
    await texts.async_load_texts(hass)
    hass.config.language = language
    profile = DoorbellProfile.from_dict(
        {
            "id": "front",
            "name": "Front",
            "trigger": {"entity_id": "binary_sensor.ring"},
            "live": {"camera_entity": "camera.front"},
        }
    )
    data = push_data(hass, profile, "token")
    assert data["message"] == message
    assert [a["title"] for a in data["data"]["actions"]] == buttons
    assert data["data"]["actions"][1]["action"].startswith("CA_DOOR_UNLOCK_front")


@pytest.mark.parametrize(
    ("language", "expected"),
    [
        ("de", "Zielstation 'st_x' ist nicht erreichbar."),
        ("en", "Station 'st_x' is not reachable."),
    ],
)
async def test_unreachable_station(
    hass: HomeAssistant, language: str, expected: str
) -> None:
    hass.config.language = language
    await texts.async_load_texts(hass)
    calls = CallCoordinator(Mock(hass=hass, get_station=Mock(return_value=None)))
    assert calls.initiate_call_offer("st_a", "st_x", MODE_AUDIO, {}) == (
        False,
        expected,
    )
