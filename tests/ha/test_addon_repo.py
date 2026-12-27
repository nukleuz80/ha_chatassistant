"""Validation tests for the Home Assistant Add-on Repository layout (v2.41.0)."""
from __future__ import annotations

import json
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_repository_json_and_all_addons_valid() -> None:
    """repository.json and Telefon/WAHA/Signal add-on definitions are valid."""
    repo_meta = json.loads((REPO_ROOT / "repository.json").read_text(encoding="utf-8"))
    assert repo_meta["name"]
    assert repo_meta["url"] == "https://github.com/nukleuz80/ha_chatassistant"
    assert repo_meta["maintainer"]

    for folder in ("telefon", "waha", "signal"):
        addon_dir = REPO_ROOT / "addon" / folder
        cfg = yaml.safe_load((addon_dir / "config.yaml").read_text(encoding="utf-8"))
        for req in ("name", "version", "slug", "arch", "startup", "boot", "schema", "options"):
            assert req in cfg, f"Missing {req} in addon/{folder}/config.yaml"
        assert set(cfg["arch"]) >= {"amd64", "aarch64"}
        assert f"addon/{folder}" in cfg["url"]
        for req_file in ("Dockerfile", "build.yaml", "DOCS.md", "run.sh"):
            assert (addon_dir / req_file).is_file(), f"Missing {req_file} in addon/{folder}"


def test_signal_addon_receives_only_while_home_assistant_listens() -> None:
    """The Signal app fetches messages only while a receiver is connected."""
    addon_dir = REPO_ROOT / "addon" / "signal"
    run_sh = (addon_dir / "run.sh").read_text(encoding="utf-8")
    assert "export JSON_RPC_RECEIVE_MODE=manual\n" in run_sh
    assert run_sh.index("JSON_RPC_RECEIVE_MODE") < run_sh.index("exec ")
    cfg = yaml.safe_load((addon_dir / "config.yaml").read_text(encoding="utf-8"))
    changelog = (addon_dir / "CHANGELOG.md").read_text(encoding="utf-8")
    assert f"## {cfg['version']}\n" in changelog
