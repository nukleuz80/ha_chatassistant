"""Run ChatAssistant inside a real Home Assistant test instance."""
from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
import sys

import pytest

# custom_components/ of this repository must be importable as a package
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

pytest_plugins = ["pytest_homeassistant_custom_component"]


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Load custom_components/chatassistant from this repository."""
    import custom_components

    ours = str(Path(__file__).resolve().parents[2] / "custom_components")
    if ours not in list(custom_components.__path__):
        custom_components.__path__.append(ours)


def _cleanup_test_storage() -> None:
    """Remove persisted ChatAssistant files from the shared HA test .storage dir."""
    from pytest_homeassistant_custom_component.common import get_test_config_dir

    storage_dir = Path(get_test_config_dir()) / ".storage"
    if not storage_dir.is_dir():
        return
    for entry in storage_dir.iterdir():
        if entry.name.startswith("chatassistant") and entry.is_file():
            entry.unlink(missing_ok=True)


@pytest.fixture(autouse=True)
def isolate_test_storage() -> Iterator[None]:
    """Ensure ChatAssistant archive/storage files do not leak between tests."""
    _cleanup_test_storage()
    try:
        yield
    finally:
        _cleanup_test_storage()
