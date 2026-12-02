"""Run ChatAssistant inside a real Home Assistant test instance."""
from __future__ import annotations

from pathlib import Path
import sys

import pytest

# custom_components/ of this repository must be importable as a package
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

pytest_plugins = ["pytest_homeassistant_custom_component"]


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Load custom_components/chatassistant from this repository."""
    import custom_components  # noqa: PLC0415

    ours = str(Path(__file__).resolve().parents[2] / "custom_components")
    if ours not in list(custom_components.__path__):
        custom_components.__path__.append(ours)
