from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.chatassistant.const import CONF_STT_ENGINE, DOMAIN
from custom_components.chatassistant.transcription import Transcriber
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er


@pytest.mark.parametrize(
    "filename", ["strings.json", "translations/de.json", "translations/en.json"]
)
def test_stt_translations(filename: str) -> None:
    root = Path(__file__).parents[2] / "custom_components" / DOMAIN
    strings = json.loads((root / filename).read_text(encoding="utf-8"))
    for key in ("auto", "local", "cloud", "unknown"):
        assert strings["common"][f"stt_{key}"]
    steps = strings["options"]["step"]
    assert "Whisper" in steps["transcription"]["description"]
    assert "Cloud" in steps["door_assistant"]["description"]
    assert "Cloud" in steps["doorbell_edit"]["data_description"]["dialog_pipeline"]


async def test_stt_choices(hass: HomeAssistant) -> None:
    """Use registry platforms even for renamed or temporarily missing entities."""
    registry = er.async_get(hass)
    expected = {}
    for platform, category in (
        ("vosk", "local"),
        ("speech_to_phrase", "local"),
        ("google", "Cloud"),
        ("google_cloud", "Cloud"),
        ("google_generative_ai_conversation", "Cloud"),
        ("openai", "Cloud"),
        ("openai_conversation", "Cloud"),
        ("elevenlabs", "Cloud"),
        ("custom_wyoming", "unknown"),
    ):
        entity_id = registry.async_get_or_create("stt", platform, platform).entity_id
        hass.states.async_set(entity_id, "idle")
        expected[entity_id] = category
    local = registry.async_get_or_create("stt", "wyoming", "missing").entity_id
    cloud = registry.async_get_or_create("stt", "cloud", "renamed").entity_id
    hass.states.async_set(cloud, "idle", {"friendly_name": "Whisper"})
    hass.states.async_set("stt.wyoming", "idle", {"friendly_name": "Other"})
    entry = MockConfigEntry(domain=DOMAIN, options={CONF_STT_ENGINE: local})
    entry.add_to_hass(hass)
    manager = hass.config_entries.options

    async def open_form():
        flow = await manager.async_init(entry.entry_id, context={"language": "en"})
        await manager.async_configure(flow["flow_id"], {"next_step_id": "intelligence"})
        return await manager.async_configure(
            flow["flow_id"], {"next_step_id": "transcription"}
        )

    form = await open_form()
    selector = form["data_schema"].schema[CONF_STT_ENGINE]
    labels = {item["value"]: item["label"] for item in selector.config["options"]}
    for entity_id, category in expected.items():
        assert labels[entity_id].endswith(f"({category})")
    assert labels[local].endswith("(local)")
    assert labels[cloud] == "Whisper (Cloud)"
    assert labels["stt.wyoming"] == "Other (unknown)"
    await manager.async_configure(form["flow_id"], {})
    assert entry.options[CONF_STT_ENGINE] == local

    form = await open_form()
    await manager.async_configure(form["flow_id"], {CONF_STT_ENGINE: "auto"})
    assert entry.options[CONF_STT_ENGINE] == ""
    info = {"engine": cloud, "engine_name": "Whisper", "available": True}
    with patch.object(Transcriber, "info", return_value=info):
        form = await open_form()
    assert form["description_placeholders"]["engine"] == "Whisper (Cloud)"
    await manager.async_configure(form["flow_id"], {CONF_STT_ENGINE: cloud})
    assert entry.options[CONF_STT_ENGINE] == cloud
