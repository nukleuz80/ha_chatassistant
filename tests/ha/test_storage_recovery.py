from __future__ import annotations

import pytest

from custom_components.chatassistant import mute_store, privacy


async def test_mute_store_restores_valid_entries_only(hass):
    store = mute_store.UserMuteStore(hass)
    await store._store.async_save(
        {
            "users": {
                "broken": "invalid",
                "user": {
                    "contacts": {"muted": None, "bad": "invalid"},
                    "chats": {"expired": 1},
                },
            }
        }
    )
    await store.async_load()
    assert store.list_for("user") == {"contacts": {"muted": None}, "chats": {}}
    assert not store.is_muted("user", "chats", "expired")
    assert not store.is_muted("user", "unknown", "muted")
    with pytest.raises(ValueError, match="kind"):
        store.set_mute("user", "unknown", "target", mute_store.MUTE_ALWAYS)
    with pytest.raises(ValueError, match="duration"):
        store.set_mute("user", "chats", "target", "invalid")
    with pytest.raises(ValueError, match="duration"):
        mute_store.mute_until("invalid")


async def test_cipher_recovers_from_invalid_key(hass):
    cipher = privacy.UrlCipher(hass)
    await cipher._store.async_save({"key": "broken"})
    await cipher.async_load()
    assert cipher.ready
    value = "https://test.invalid"
    token = cipher.encrypt(value)
    assert token.startswith(privacy.ENC_PREFIX)
    assert cipher.encrypt(token) == token
    restored = privacy.UrlCipher(hass)
    assert not restored.ready and restored.decrypt(token) == ""
    await restored.async_load()
    await restored.async_load()
    assert restored.decrypt(token) == value
    assert restored.decrypt(value) == value


def test_redaction_handles_invalid_input():
    assert privacy.redact_sensitive_text(None) == ""
    assert privacy.redact_sensitive_text("failure", url="https://[") == "failure"
