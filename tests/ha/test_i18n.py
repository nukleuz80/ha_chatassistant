from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any

import pytest
import regex
import yaml

_INTEGRATION = Path(__file__).resolve().parents[2] / "custom_components" / "chatassistant"
_CATALOGS = ("strings.json", "translations/en.json", "translations/de.json")
_PLACEHOLDER = re.compile(r"\{(\w+)\}")


def _text_entries(
    catalog: dict[str, Any], prefix: str = ""
) -> dict[str, str]:
    entries = {}
    for key, value in catalog.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict) and value:
            entries.update(_text_entries(value, path))
        else:
            assert isinstance(value, str) and value.strip(), f"Empty text at {path}"
            entries[path] = value
    return entries


@pytest.fixture(scope="module")
def catalogs() -> dict[str, dict[str, Any]]:
    return {
        name: json.loads((_INTEGRATION / name).read_text(encoding="utf-8"))
        for name in _CATALOGS
    }


def test_translation_keys_and_placeholders(catalogs: dict[str, dict[str, Any]]) -> None:
    source = _text_entries(catalogs["strings.json"])
    for name in _CATALOGS[1:]:
        translated = _text_entries(catalogs[name])
        missing = sorted(source.keys() - translated.keys())
        extra = sorted(translated.keys() - source.keys())
        assert not (missing or extra), f"{name}: missing {missing}, extra {extra}"
        for key, original in source.items():
            assert sorted(_PLACEHOLDER.findall(translated[key])) == sorted(
                _PLACEHOLDER.findall(original)
            ), f"{name}: placeholders differ at {key}"


def test_menu_icons(catalogs: dict[str, dict[str, Any]]) -> None:
    """Each menu uses distinct emoji, consistent across languages."""
    prefix = regex.compile(
        r"(\p{Extended_Pictographic})\uFE0F? (?=[^\s\p{Extended_Pictographic}])"
    )
    for name, catalog in catalogs.items():
        for flow in ("config", "options"):
            for step, data in catalog[flow]["step"].items():
                seen = set()
                for key, label in data.get("menu_options", {}).items():
                    path = f"{name}: {flow}.step.{step}.menu_options.{key}"
                    match = prefix.match(label)
                    assert match, f"{path}: expected one leading emoji in {label!r}"
                    icon = match[1]
                    assert icon not in seen, f"{path}: duplicate {icon}"
                    seen.add(icon)
                    source = catalogs["strings.json"][flow]["step"][step]
                    assert source["menu_options"][key].startswith(match[0]), path
                    if step == "messengers":
                        assert "Messenger: " not in label, path


def test_service_translations(catalogs: dict[str, dict[str, Any]]) -> None:
    services = yaml.safe_load(
        (_INTEGRATION / "services.yaml").read_text(encoding="utf-8")
    )

    for name, catalog in catalogs.items():
        translations = catalog["services"]
        assert translations.keys() == services.keys(), name
        for service, schema in services.items():
            fields = schema.get("fields", {})
            entry = translations[service]
            path = f"{name}: services.{service}"
            assert {"name", "description"} <= entry.keys(), path
            assert entry.get("fields", {}).keys() == fields.keys(), path
            for field, info in fields.items():
                assert {"name", "description"} <= entry["fields"][field].keys(), (
                    f"{path}.fields.{field}"
                )
                select = info.get("selector", {}).get("select", {})
                if key := select.get("translation_key"):
                    assert set(catalog["selector"][key]["options"]) == set(
                        select["options"]
                    ), f"{name}: selector.{key}.options"


def test_english_echo_help_describes_builtin_values(
    catalogs: dict[str, dict[str, Any]],
) -> None:
    for name in _CATALOGS[:2]:
        announce = catalogs[name]["options"]["step"]["announce"]
        for value in ("Call", "Video call", "everyone"):
            assert f"`{value}`" in announce["description"], name
        assert catalogs[name]["common"]["default_announce_text"] in announce["data_description"]["announce_text"]


def test_no_quoted_placeholders(catalogs: dict[str, dict[str, Any]]) -> None:
    """Hassfest refuses placeholders inside single quotes."""
    for name in _CATALOGS:
        for key, text in _text_entries(catalogs[name]).items():
            assert not re.search(r"'\{\w+\}'", text), f"{name}: {key}"
