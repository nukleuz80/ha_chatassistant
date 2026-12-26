"""Unit tests for ChatAssistant diagnostics redaction (privacy-first)."""

from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from custom_components.chatassistant.const import DOMAIN
from custom_components.chatassistant.diagnostics import (
    async_get_config_entry_diagnostics,
)

SENSITIVE_SAMPLES = [
    "super-secret-token-xyz",
    "secret-ami-password-123",
    "secret-api-hash-999",
    "+15550009999",
    "9876543210",
    "abcdef.ui.nabu.casa",
    "https://secret.example.org:8123",
    "Alice SecretName",
    "Private message content",
    "Secret call transcript text",
    "192.168.99.42",
]


@pytest.mark.asyncio
async def test_diagnostics_redacts_all_sensitive_fields() -> None:
    """Verify no tokens, secrets, phone numbers, chat IDs, URLs, names, or texts leak."""

    class Phone:
        enabled = True
        registered = False
        error = "Cannot connect to host abcdef.ui.nabu.casa ssl: fail"

        @property
        def connected(self) -> bool:
            return True

    hass = MagicMock()
    manager = SimpleNamespace(
        version="2.71.0",
        _stations={"st1": SimpleNamespace(name="Alice SecretName")},
        friends=SimpleNamespace(
            friends={"f1": SimpleNamespace(name="Alice SecretName")}
        ),
        _sessions={"s1": SimpleNamespace(transcript="Secret call transcript text")},
        phone=Phone(),
    )
    mod = SimpleNamespace(
        status="error",
        capabilities=frozenset({"reactions", "location"}),
        error="Auth failed for https://secret.example.org:8123 with +15550009999",
    )
    hub = SimpleNamespace(modules={"matrix": mod})
    hass.data = {DOMAIN: {"session_manager": manager, "messenger_hub": hub}}

    entry = SimpleNamespace(
        title="Alice SecretName",
        data={
            "token": "super-secret-token-xyz",
            "api_hash": "secret-api-hash-999",
            "external_url": "https://abcdef.ui.nabu.casa",
        },
        options={
            "ami_secret": "secret-ami-password-123",
            "telegram_chat_id": "9876543210",
            "whatsapp_recipient": "+15550009999",
            "waha_url": "http://192.168.99.42:3000",
            "last_text": "Private message content",
            "transcript": "Secret call transcript text",
            "archive_enabled": True,
        },
    )

    result = await async_get_config_entry_diagnostics(hass, entry)  # type: ignore[arg-type]
    serialized = json.dumps(result)

    for sample in SENSITIVE_SAMPLES:
        assert sample not in serialized, f"Sensitive value leaked: {sample}"

    assert result["version"] == "2.71.0"
    assert result["counts"] == {
        "stations": 1,
        "friends": 1,
        "active_sessions": 1,
        "messengers": 1,
    }
    assert result["modules"]["messengers"]["matrix"]["status"] == "error"
    assert result["modules"]["telephony"]["enabled"] is True
    assert result["modules"]["telephony"]["connected"] is True
    assert result["entry"]["options"]["archive_enabled"] is True
    assert result["external_url_provider"] == "nabu_casa"
    assert result["error_counts"] == {"messenger": 1, "phone": 1}


@pytest.mark.asyncio
async def test_diagnostics_exports_only_reviewed_boolean_settings() -> None:
    """Omit arbitrary keys, nested credentials, and invalid values of known flags."""
    entry = SimpleNamespace(
        data={
            "remote_enabled": True,
            "private-key": [{"session": "private-session"}],
            "phone_enabled": "private-token",
            "future_flag": True,
        },
        options={
            "messenger_archive_enabled": False,
            "remote_enabled": 1,
            "assistant": {"serial": "private-serial"},
            "future_credentials": "private-value",
        },
    )
    hass = MagicMock(data={})
    result = await async_get_config_entry_diagnostics(hass, entry)  # type: ignore[arg-type]
    assert result["entry"]["data"] == {"remote_enabled": True}
    assert result["entry"]["options"] == {"messenger_archive_enabled": False}
    assert "private-" not in json.dumps(result)
    assert entry.data["phone_enabled"] == "private-token"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("error", "category"),
    [
        ("private-provider-message", "error"),
        (TimeoutError("private-session"), "timeout"),
        (ConnectionError("private-token"), "connection"),
    ],
)
async def test_diagnostics_omits_provider_messages(
    error: object, category: str
) -> None:
    """Preserve error counts and categories without serializing error details."""
    entry = SimpleNamespace(
        data={},
        options={},
        runtime_data=SimpleNamespace(
            session_manager=SimpleNamespace(phone=SimpleNamespace(error=lambda: error)),
            messenger_hub=SimpleNamespace(
                modules={"matrix": SimpleNamespace(error=error)}
            ),
        ),
    )
    result = await async_get_config_entry_diagnostics(MagicMock(), entry)  # type: ignore[arg-type]
    assert result["last_error_categories"] == {
        "messenger_matrix": category,
        "phone": category,
    }
    assert result["error_counts"] == {"messenger": 1, "phone": 1}
    assert "private-" not in json.dumps(result)
