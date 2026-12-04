"""Verification tests for local MediaPipe Face Landmarker face effects (v2.38.0)."""
from __future__ import annotations

import json
from pathlib import Path
import re

REPO_ROOT = Path(__file__).resolve().parents[2]
CARDS_DIR = REPO_ROOT / "custom_components/chatassistant/cards"


def test_mediapipe_assets_are_bundled_locally_without_cloud_urls() -> None:
    """All MediaPipe Face Landmarker assets exist locally and contain no external URLs."""
    mp_dir = CARDS_DIR / "mediapipe"
    expected = [
        mp_dir / "vision_bundle.mjs",
        mp_dir / "wasm/vision_wasm_internal.js",
        mp_dir / "wasm/vision_wasm_internal.wasm",
        mp_dir / "face_landmarker.task",
    ]
    for path in expected:
        assert path.is_file(), f"Missing local MediaPipe asset: {path}"
        assert path.stat().st_size > 10_000, f"Unexpectedly small MediaPipe asset: {path}"

    bundle_src = (mp_dir / "vision_bundle.mjs").read_text(encoding="utf-8")
    assert "FaceLandmarker" in bundle_src
    assert not re.findall(r"https?://", bundle_src), "vision_bundle.mjs must not call cloud URLs"


def test_card_implements_facefx_effects_and_webrtc_filter() -> None:
    """Frontend card defines CaFaceFxEngine, all 8 kid effects, and clean version sync."""
    manifest = json.loads((REPO_ROOT / "custom_components/chatassistant/manifest.json").read_text(encoding="utf-8"))
    ver = manifest["version"]
    src = (CARDS_DIR / "chatassistant-card.js").read_text(encoding="utf-8")

    m = re.search(r"const CA_VERSION = '([^']+)';", src)
    assert m is not None and m.group(1) == ver

    for symbol in [
        "const CA_MEDIAPIPE_BASE = '/chatassistant_card/mediapipe';",
        "class CaFaceFxEngine",
        "setVideoFilterTrack(",
        "_toggleFaceFxTray(",
        "_selectFaceFx(",
        "id=\"btnFaceFx\"",
        "id=\"faceFxTray\"",
        "reindeer",
        "cat",
        "dog",
        "glasses",
        "crown",
        "pirate",
        "wizard",
        "butterfly",
    ]:
        assert symbol in src, f"Missing FaceFX symbol in chatassistant-card.js: {symbol}"
