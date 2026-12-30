"""Setup wizard walked from zero: plain texts, sections in the remote step (D6)."""
from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any

from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_live_transcripts import DOMAIN

from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.setup import async_setup_component

COMPONENT = Path(__file__).parents[2] / "custom_components/chatassistant"
SECTIONS = ("own_addresses", "room", "cloudflare", "turn", "notify_bridges")


def _load(name: str) -> dict[str, Any]:
    return json.loads((COMPONENT / name).read_text(encoding="utf-8"))


async def test_user_step_then_card_step(hass: HomeAssistant) -> None:
    """A new install asks once, then offers where the card goes."""
    assert await async_setup_component(hass, "http", {})
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert flow["type"] is FlowResultType.FORM and flow["step_id"] == "user"
    card = await hass.config_entries.flow.async_configure(flow["flow_id"], {})
    assert card["type"] is FlowResultType.FORM and card["step_id"] == "card"
    done = await hass.config_entries.flow.async_configure(card["flow_id"], {"place": "none"})
    assert done["type"] is FlowResultType.CREATE_ENTRY
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_remote_step_sections_store_flat(hass: HomeAssistant) -> None:
    """Advanced fields sit in collapsed sections; options stay flat and kept."""
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(
        domain=DOMAIN, data={}, options={"ai_summary": False, "push_targets": ["x"]}, unique_id=DOMAIN
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    assert flow["menu_options"][-2:] == ["data_privacy", "finish"]
    page = await hass.config_entries.options.async_configure(flow["flow_id"], {"next_step_id": "remote"})
    keys = {str(k) for k in page["data_schema"].schema}
    assert keys == {"back", "friend_origins", "remote_enabled", "remote_provider", "remote_name", "remote_url", "shared_secret", *SECTIONS}
    done = await hass.config_entries.options.async_configure(
        page["flow_id"],
        {
            **{sec: {} for sec in SECTIONS},  # the frontend always sends each section
            "remote_name": "Alex",
            "turn": {"turn_server": "turn:t.example:3478"},
            "room": {"room_id": "ca-test"},
        },
    )
    assert done["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options["remote_name"] == "Alex"
    assert entry.options["turn_server"] == "turn:t.example:3478"
    assert entry.options["room_id"] == "ca-test"
    assert entry.options["push_targets"] == ["x"]
    assert not set(SECTIONS) & set(entry.options)
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


def test_card_placement_translations() -> None:
    """Placement works for any dashboard count and labels the safe default."""
    for name in ("strings.json", "translations/de.json", "translations/en.json"):
        catalog = _load(name)
        for flow in ("config", "options"):
            assert "{count}" not in catalog[flow]["step"]["card"]["description"]
        choices = catalog["selector"]["card_place"]["options"]
        assert choices["panel_keep"] and choices["panel_keep"] != choices["panel_off"]


def test_sections_translated_everywhere() -> None:
    """Each section and each of its fields has a label in every language file."""
    source = (COMPONENT / "config_flow.py").read_text(encoding="utf-8")
    for name in ("strings.json", "translations/de.json", "translations/en.json"):
        remote = _load(name)["options"]["step"]["remote"]
        for sec in SECTIONS:
            assert f'vol.Required("{sec}"): section(' in source
            entry = remote["sections"][sec]
            assert entry["name"] and entry["description"], (name, sec)
            assert entry["data"], (name, sec)


def test_german_uses_du_and_no_jargon_titles() -> None:
    """German texts say 'du' throughout; old jargon titles are gone."""
    text = (COMPONENT / "translations/de.json").read_text(encoding="utf-8")
    # The mandatory spoken disclosure addresses visitors, not the HA user.
    translations = json.loads(text)
    notice = translations["common"].pop("door_notice")
    assert notice == "Sie sprechen mit einem digitalen Assistenten."
    # Spoken questions address the visitor formally too.
    for key in ("who", "whom", "wait", "service", "signature", "drop",
                "liability", "help", "retry", "consent", "message", "record"):
        assert translations["common"].pop(f"dialog_{key}")
    # So does the phone doorman towards callers.
    for key in ("notice", "online", "start", "again", "more", "bye", "sales"):
        assert translations["common"].pop(f"phone_guard_say_{key}")
    text = json.dumps(translations, ensure_ascii=False)
    assert not re.search(r"\b(Sie|Ihre?[mnrs]?|Ihnen)\b", text)
    assert "Multi-Provider Federation" not in text
    assert "(DSGVO)" not in text


def test_navigation_translations() -> None:
    """The same menu, form switches and advanced fields exist in all catalogs."""
    from custom_components.chatassistant.config_flow import _ADVANCED_FIELDS, _MENUS

    for name in ("strings.json", "translations/de.json", "translations/en.json"):
        steps = _load(name)["options"]["step"]
        for menu, choices in _MENUS.items():
            # The Browser Mod page only shows up with Browser Mod installed.
            extra = ["tablet_wake"] if menu == "house" else []
            expected = choices if menu == "init" else [*choices, *extra, "init"]
            assert list(steps[menu]["menu_options"]) == expected
        assert set(steps["init"]["menu_option_descriptions"]) == set(
            _MENUS["init"][:-1]
        )
        for step in steps.values():
            if "data" in step:
                assert step["data"]["back"]
        for page, keys in _ADVANCED_FIELDS.items():
            advanced = steps[page]["sections"]["advanced"]
            assert advanced["name"]
            assert set(advanced["data"]) == keys
            assert not keys & steps[page]["data"].keys()
