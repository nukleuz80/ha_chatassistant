"""Run ChatAssistant inside a real Home Assistant test instance."""
from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
import sys
from typing import Any

import pytest

# pytest-aiohttp ships a fixture of the same name, and which plugin wins depends
# on the install order. Only this one lets HA register views after server start.
from pytest_homeassistant_custom_component.plugins import aiohttp_client  # noqa: F401
from yarl import URL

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


@pytest.fixture
def aioclient_mock(aioclient_mock: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    """Keep simulated friends reachable by the names registered in the HTTP mock."""
    from custom_components.chatassistant import friend_manager

    resolve = friend_manager._async_friend_addresses

    async def mock_addresses(hass: Any, url: URL) -> list[str]:
        host = url.raw_host
        if host and (
            host.endswith(".example")
            or host in {"geheim-freund.ui.nabu.casa", "partner-caf2.ui.nabu.casa"}
        ):
            return [host]
        return await resolve(hass, url)

    monkeypatch.setattr(friend_manager, "_async_friend_addresses", mock_addresses)
    return aioclient_mock


@pytest.fixture
def german(hass: Any) -> None:
    """Run the test on a German Home Assistant."""
    hass.config.language = "de"


@pytest.fixture
def german_texts(monkeypatch: pytest.MonkeyPatch) -> None:
    """German backend texts for tests with a mocked Home Assistant."""
    import json

    from custom_components.chatassistant import texts

    path = Path(texts.__file__).parent / "translations" / "de.json"
    common = json.loads(path.read_text(encoding="utf-8"))["common"]
    monkeypatch.setattr(texts, "_language", lambda _hass: "de")
    monkeypatch.setattr(texts, "_lookup", lambda _hass, _language, key: common[key])
