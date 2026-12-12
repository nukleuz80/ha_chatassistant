"""Secure direct text and media chat outside an active call."""
from __future__ import annotations

from pathlib import Path
import shutil
from typing import Any

import aiohttp
from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_live_transcripts import DOMAIN, _card

from custom_components.chatassistant.direct_chat_store import DirectChatStore
from custom_components.chatassistant.models import StationInfo
from custom_components.chatassistant.privacy import UrlCipher
from custom_components.chatassistant.session_manager import REMOTE_PARTNER_ID
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

PUBLIC_KEY = {
    "kty": "EC",
    "crv": "P-256",
    "x": "A" * 43,
    "y": "B" * 43,
}


def _form(station_id: str, target_id: str, data: bytes) -> aiohttp.FormData:
    form = aiohttp.FormData()
    form.add_field("station_id", station_id)
    form.add_field("target_id", target_id)
    form.add_field("direct", "1")
    form.add_field("encrypted", "1")
    form.add_field("original_mime", "audio/ogg")
    form.add_field("voice", "1")
    form.add_field("file", data, filename="encrypted.bin")
    return form


async def _setup(hass: HomeAssistant) -> None:
    folder = Path(hass.config.path("chatassistant"))
    shutil.rmtree(folder, ignore_errors=True)
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={"ai_summary": False, "save_transcripts": True},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_direct_chat_requires_encryption_and_not_a_call(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    await _setup(hass)
    a = await _card(hass_ws_client, "st_a", "Tablet")
    b = await _card(hass_ws_client, "st_b", "Wandstation")
    manager = hass.data[DOMAIN]["session_manager"]
    manager.get_station("st_b").public_key = PUBLIC_KEY

    keys = await a.cmd(
        "chatassistant/chat_keys", sender_id="st_a", target_id="st_b"
    )
    assert keys["result"]["keys"] == {"st_b": PUBLIC_KEY}, keys

    plain = await a.cmd(
        "chatassistant/chat_message",
        sender_id="st_a",
        target_id="st_b",
        text="Klartext",
        timestamp=1,
        direct=True,
    )
    assert plain["error"]["code"] == "encryption_required", plain

    envelope = {
        "version": 1,
        "algorithm": "ECDH-P256+A256GCM",
        "ciphertext": "opaque",
        "recipients": {"st_b": {"iv": "opaque", "key": "opaque"}},
    }
    secure = await a.cmd(
        "chatassistant/chat_message",
        sender_id="st_a",
        target_id="st_b",
        encrypted=envelope,
        timestamp=2,
        direct=True,
    )
    assert secure["success"], secure
    await b.drain()
    event = b.of("chat_message")[-1]
    assert event["direct"] is True
    assert event["encrypted"] == envelope
    assert event.get("text") is None
    assert "st_a:st_b" not in manager._session_transcripts

    unknown = await a.cmd(
        "chatassistant/chat_message",
        sender_id="st_a",
        target_id="missing",
        encrypted=envelope,
        timestamp=3,
        direct=True,
    )
    assert unknown["error"]["code"] == "chat_target_unavailable", unknown

    manager.get_station("st_a").current_peer_id = "st_b"
    manager.get_station("st_b").current_peer_id = "st_a"
    call_chat = await a.cmd(
        "chatassistant/chat_message",
        sender_id="st_a",
        target_id="st_b",
        encrypted=envelope,
        timestamp=4,
        direct=False,
    )
    assert call_chat["success"], call_chat
    await b.drain()
    call_event = b.of("chat_message")[-1]
    assert call_event["direct"] is False
    assert call_event["encrypted"] == envelope
    assert call_event.get("text") is None
    assert not manager._session_transcripts

    remote_id = "friend_test"
    manager._stations[remote_id] = StationInfo(
        station_id=remote_id,
        name="Remote Home",
        is_remote=True,
        remote_url="https://remote.example",
        online=True,
    )
    sent: list[tuple[str, dict[str, Any]]] = []

    async def fake_send(
        action: str,
        payload: dict[str, Any],
        target_url: str | None = None,
        timeout: float = 12,
    ) -> dict[str, Any]:
        sent.append((action, payload))
        if action == "chat_keys":
            return {"status": "ok", "keys": {"remote_station": PUBLIC_KEY}}
        return {"status": "ok"}

    manager.async_send_to_remote = fake_send
    remote_keys = await a.cmd(
        "chatassistant/chat_keys", sender_id="st_a", target_id=remote_id
    )
    assert remote_keys["result"]["keys"] == {"remote_station": PUBLIC_KEY}
    remote_chat = await a.cmd(
        "chatassistant/chat_message",
        sender_id="st_a",
        target_id=remote_id,
        encrypted=envelope,
        timestamp=4,
        direct=True,
    )
    assert remote_chat["success"]
    await hass.async_block_till_done()
    forwarded = [payload for action, payload in sent if action == "chat_message"]
    assert forwarded[-1]["direct"] is True
    assert forwarded[-1]["encrypted"] == envelope


async def test_direct_chat_consent_persists_both_sides(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    await _setup(hass)
    a = await _card(hass_ws_client, "st_a", "Tablet")
    b = await _card(hass_ws_client, "st_b", "Wall station")
    manager = hass.data[DOMAIN]["session_manager"]

    async def consent(card: Any, sender: str, target: str, action: str) -> bool:
        result = await card.cmd(
            "chatassistant/direct_chat_consent",
            sender_id=sender,
            target_id=target,
            action=action,
        )
        return result["result"]["delivered"]

    async def history(card: Any, station: str, thread: str) -> dict[str, Any]:
        result = await card.cmd(
            "chatassistant/direct_chat_history", station_id=station, thread_id=thread,
        )
        return result["result"]

    assert await consent(a, "st_a", "st_b", "request")
    assert await consent(b, "st_b", "st_a", "decline")
    assert not (await history(a, "st_a", "st_b"))["e2ee_enabled"]
    assert not (await history(b, "st_b", "st_a"))["e2ee_enabled"]
    assert await consent(a, "st_a", "st_b", "request")
    assert await consent(b, "st_b", "st_a", "accept")
    assert (await history(a, "st_a", "st_b"))["e2ee_enabled"]
    assert (await history(b, "st_b", "st_a"))["e2ee_enabled"]

    # Recreate the store as on restart, then save before opening either history.
    manager.direct_chats = DirectChatStore(hass, UrlCipher(hass))
    rejected = await a.cmd(
        "chatassistant/direct_chat_save", station_id="st_a", thread_id="st_b",
        entry={"mid": "test1", "text": "Test message"},
    )
    assert rejected["error"]["code"] == "e2ee_required"
    encrypted = await a.cmd(
        "chatassistant/direct_chat_save", station_id="st_a", thread_id="st_b",
        entry={"mid": "test2", "encrypted": {"ciphertext": "fixture"}},
    )
    assert encrypted["result"]["saved"] is True
    thread = await history(a, "st_a", "st_b")
    assert thread["e2ee_enabled"] and len(thread["messages"]) == 1
    assert thread["messages"][0]["mid"] == "test2"

    assert await consent(b, "st_b", "st_a", "disable")
    assert not (await history(a, "st_a", "st_b"))["e2ee_enabled"]
    assert not (await history(b, "st_b", "st_a"))["e2ee_enabled"]


async def test_remote_chat_consent_requires_delivered_request(
    hass: HomeAssistant, hass_ws_client: Any, monkeypatch: Any
) -> None:
    await _setup(hass)
    await _card(hass_ws_client, "st_a", "Tablet")
    manager = hass.data[DOMAIN]["session_manager"]
    manager._stations[REMOTE_PARTNER_ID] = StationInfo(
        station_id=REMOTE_PARTNER_ID,
        name="Remote",
        is_remote=True,
        online=True,
        remote_url="https://remote.example",
    )
    remote_response = {"error": "unavailable"}

    sent: list[dict[str, Any]] = []

    async def send_remote(
        action: str, payload: dict[str, Any], **kwargs: Any,
    ) -> dict[str, str]:
        sent.append(payload)
        return remote_response

    monkeypatch.setattr(manager, "async_send_to_remote", send_remote)
    assert not await manager.async_forward_chat_e2ee_consent(
        "st_a", REMOTE_PARTNER_ID, "request",
    )
    assert not (await manager.direct_chats.async_get_thread(
        manager.owner_key_for_station("st_a"), REMOTE_PARTNER_ID,
    ))["e2ee_enabled"]

    remote_response = {"status": "ok"}
    assert await manager.async_forward_chat_e2ee_consent(
        "st_a", REMOTE_PARTNER_ID, "request",
    )
    assert await manager.async_handle_remote_signal({
        "action": "chat_e2ee_consent", "consent": "accept",
        "request_id": sent[-1]["request_id"],
    }) == {"status": "ok"}
    assert (await manager.direct_chats.async_get_thread(
        manager.owner_key_for_station("st_a"), REMOTE_PARTNER_ID,
    ))["e2ee_enabled"]


async def test_direct_encrypted_media_upload(
    hass: HomeAssistant, hass_ws_client: Any, hass_client: Any
) -> None:
    await _setup(hass)
    await _card(hass_ws_client, "st_a", "Tablet")
    await _card(hass_ws_client, "st_b", "Wandstation")
    client = await hass_client()

    plaintext = await client.post(
        "/api/chatassistant/call_media",
        data=aiohttp.FormData(),
    )
    assert plaintext.status == 400

    response = await client.post(
        "/api/chatassistant/call_media",
        data=_form("st_a", "st_b", b"ciphertext-only"),
    )
    assert response.status == 200, await response.text()
    payload = await response.json()
    assert payload["mime"] == "audio/ogg"
    assert payload["size"] == len(b"ciphertext-only")
