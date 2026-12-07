"""Nothing leaves the house by default on new installs; old installs keep theirs (D8)."""
from __future__ import annotations

from pathlib import Path

from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_live_transcripts import DOMAIN

from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

COMPONENT = Path(__file__).parents[2] / "custom_components/chatassistant"


async def _unload(hass: HomeAssistant, entry_id: str) -> None:
    await hass.config_entries.async_unload(entry_id)
    await hass.async_block_till_done()


async def test_new_install_keeps_data_at_home(hass: HomeAssistant) -> None:
    """A fresh entry: AI summary off, subtitles only through Home Assistant."""
    assert await async_setup_component(hass, "http", {})
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    card = await hass.config_entries.flow.async_configure(flow["flow_id"], {})
    await hass.config_entries.flow.async_configure(card["flow_id"], {"place": "none"})
    await hass.async_block_till_done()
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    assert entry.minor_version == 2
    assert "ai_summary_enabled" not in entry.options
    assert hass.data[DOMAIN]["session_manager"].ai_summary_enabled is False
    assert hass.data[DOMAIN]["transcriber"].call_mode == "ha"
    await _unload(hass, entry.entry_id)


async def test_old_install_keeps_previous_behaviour(hass: HomeAssistant) -> None:
    """An entry from before D8 gets the old defaults written down once."""
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(domain=DOMAIN, data={}, options={"remote_name": "Oma"}, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    assert entry.minor_version == 1
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.minor_version == 2
    assert entry.options["ai_summary_enabled"] is True
    assert entry.options["call_transcription"] == "auto"
    assert entry.options["remote_name"] == "Oma"
    assert hass.data[DOMAIN]["session_manager"].ai_summary_enabled is True
    await _unload(hass, entry.entry_id)


async def test_old_install_explicit_choice_wins(hass: HomeAssistant) -> None:
    """A choice the user made before is never overwritten."""
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={"ai_summary_enabled": False, "call_transcription": "off"},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.options["ai_summary_enabled"] is False
    assert entry.options["call_transcription"] == "off"
    await _unload(hass, entry.entry_id)


def test_card_ha_mode_never_uses_browser() -> None:
    """'Home Assistant only' must not fall back to the browser (Chrome sends audio to Google)."""
    card = (COMPONENT / "cards/chatassistant-card.js").read_text(encoding="utf-8")
    assert "else if (wanted === 'ha') mode = hasHa ? 'ha' : 'off';" in card
    assert "this._haOnly = this._requireHa || wanted === 'ha';" in card
    assert "if (!this._requireHa && !this._haOnly && (window.SpeechRecognition" in card


def test_leaves_home_marked_in_both_languages() -> None:
    """Every 'leaves your home' sentence exists in German and English."""
    de = (COMPONENT / "translations/de.json").read_text(encoding="utf-8")
    en = (COMPONENT / "translations/en.json").read_text(encoding="utf-8")
    strings = (COMPONENT / "strings.json").read_text(encoding="utf-8")
    assert de.count("🌍 Verlässt das Haus") == en.count("🌍 Leaves your home") >= 12
    assert strings.count("🌍 Leaves your home") == en.count("🌍 Leaves your home")
