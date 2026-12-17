from __future__ import annotations

import pytest

from custom_components.chatassistant import direct_chat_store
from custom_components.chatassistant.direct_chat_store import DirectChatStore
from custom_components.chatassistant.privacy import ENC_PREFIX, UrlCipher


@pytest.mark.parametrize("encrypted", [False, True])
async def test_persisted_message_actions(hass, encrypted):
    """Apply metadata to both storage formats without leaking plaintext."""
    store = DirectChatStore(hass, UrlCipher(hass))
    thread = ("owner", "peer")
    await store.async_append(*thread, {"mid": "older"})
    entry = {"mid": "new", "text": "private text", "image": "image data"}
    if encrypted:
        await store.async_set_e2ee([thread], True)
        entry["encrypted"] = {"ciphertext": "opaque"}
    assert await store.async_append(*thread, entry)

    async def update(**meta):
        await store.async_apply_meta(*thread, meta, who="owner")
        restored = DirectChatStore(hass, UrlCipher(hass))
        return await restored.async_get_thread(*thread)

    result = await update(
        pin={"mid": "new"},
        react={"mid": "new", "emoji": "👍"},
        edit={"mid": "new", "text": "updated text"},
    )
    assert result["pin"] == "new"
    assert result["e2ee_enabled"] is encrypted
    message = result["messages"][1]
    assert message["reactions"] == {"owner": "👍"}
    if encrypted:
        assert message["encrypted"] == entry["encrypted"]
        assert "text" not in message and "image" not in message
    else:
        assert message["edited"] and message["text"] == "updated text"
    raw = await store._store.async_load()
    assert "private text" not in str(raw) and "updated text" not in str(raw)

    result = await update(react={"mid": "new", "emoji": ""})
    assert result["messages"][1]["reactions"] == {}
    result = await update(**{"del": {"mid": "new"}})
    assert result["pin"] is None
    assert result["messages"][0]["mid"] == "older"
    deleted = result["messages"][1]
    assert deleted["deleted"] and not deleted["reactions"]
    assert not deleted.get("text") and not deleted.get("image")


async def test_history_limits_and_isolation(hass, monkeypatch):
    monkeypatch.setattr(direct_chat_store, "DIRECT_CHAT_MAX_MESSAGES", 2)
    store = DirectChatStore(hass, UrlCipher(hass))
    await store.async_apply_meta("a", "missing", {"pin": {"mid": "1"}}, who="a")
    for mid in ("1", "2", "2", "3", "2"):
        assert await store.async_append("a", "chat", {"mid": mid})
    await store.async_append("a", "other", {"mid": "4"})
    result = await store.async_get_thread("a", "chat")
    assert [m["mid"] for m in result["messages"]] == ["2", "3"]
    await store.async_clear_thread("a", "chat")
    assert not (await store.async_get_thread("a", "chat"))["messages"]
    assert (await store.async_get_thread("a", "other"))["messages"] == [{"mid": "4"}]
    await store.async_clear_all()
    restored = DirectChatStore(hass, UrlCipher(hass))
    assert not (await restored.async_get_thread("a", "other"))["messages"]


async def test_corrupt_history_keeps_valid_entries(hass):
    store = DirectChatStore(hass, UrlCipher(hass))
    messages = [
        None,
        {},
        {"sealed": ENC_PREFIX + "broken"},
        {"sealed": "{"},
        {"sealed": "[]"},
        {"encrypted": "valid"},
    ]
    await store._store.async_save({"owners": {"a": {"b": {"messages": messages}}}})
    result = await store.async_get_thread("a", "b")
    assert result["messages"] == [{"encrypted": "valid"}]
