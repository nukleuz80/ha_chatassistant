from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from test_live_reconnect import _setup
from test_live_transcripts import Card, _card

from custom_components.chatassistant import snapshots
from custom_components.chatassistant.const import DOMAIN
from custom_components.chatassistant.phonebook import Contact
from custom_components.chatassistant.services import (
    SERVICE_BROADCAST,
    SERVICE_TRANSCRIBE,
)
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import Unauthorized


@pytest.fixture
async def reader(
    hass: HomeAssistant, hass_ws_client: Any, hass_read_only_access_token: str
) -> Card:
    """Open a non-admin connection without registering a station yet."""
    await _setup(hass)
    return Card(await hass_ws_client(hass, hass_read_only_access_token), "station_b")


async def test_active_registration(
    hass: HomeAssistant, hass_ws_client: Any, reader: Card
) -> None:
    manager = hass.data[DOMAIN]["session_manager"]
    admin = await _card(hass_ws_client, "station_a", "A")
    previous = manager.get_station(admin.station_id)
    denied = await reader.cmd(
        "chatassistant/register", station_id=admin.station_id, name="B", resume=True
    )
    assert denied["error"]["code"] == "unauthorized"
    assert manager.get_station(admin.station_id) is previous
    for card in (reader, reader, admin):
        registered = await card.cmd(
            "chatassistant/register", station_id=reader.station_id, name="B"
        )
        assert registered["success"]


async def test_friend_visibility(reader: Card) -> None:
    for command, args in (("invite", {}), ("accept", {"code": "test-invite"})):
        result = await reader.cmd(
            f"chatassistant/friends/{command}", shared=True, **args
        )
        assert result["error"]["code"] == "unauthorized"
    private = await reader.cmd(
        "chatassistant/friends/add_room", name="Room", room_id="ca-abcd-efgh-jkmn"
    )
    friend_id = private["result"]["friend"]["friend_id"]
    update = "chatassistant/friends/update"
    denied = await reader.cmd(update, friend_id=friend_id, shared=True)
    assert denied["error"]["code"] == "unauthorized"
    renamed = await reader.cmd(update, friend_id=friend_id, name="New")
    assert not renamed["result"]["friend"]["shared"]


@pytest.mark.parametrize(
    ("service", "data"),
    [
        (SERVICE_BROADCAST, {"message": "Test"}),
        (SERVICE_TRANSCRIBE, {"module": "signal", "chat_id": "c", "message_id": "m"}),
    ],
)
async def test_admin_services(
    hass: HomeAssistant,
    hass_admin_user: Any,
    hass_read_only_user: Any,
    service: str,
    data: dict[str, str],
) -> None:
    runtime = (await _setup(hass)).runtime_data
    transcribe = service == SERVICE_TRANSCRIBE
    with (
        patch.object(runtime.session_manager, "broadcast_chat_message") as broadcast,
        patch.object(
            runtime.transcriber, "async_transcribe_message", return_value="Test"
        ) as transcription,
    ):
        for user in (hass_read_only_user, hass_admin_user):
            call = hass.services.async_call(
                DOMAIN,
                service,
                data,
                blocking=True,
                context=Context(user_id=user.id),
                return_response=transcribe,
            )
            if not user.is_admin:
                with pytest.raises(Unauthorized):
                    await call
                broadcast.assert_not_called()
                transcription.assert_not_awaited()
            elif transcribe:
                assert await call == {"text": "Test"}
            else:
                await call
                broadcast.assert_called_once()


async def test_snapshot_permissions(
    hass_ws_client: Any, reader: Card, tmp_path: Path, freezer: Any
) -> None:
    admin = await _card(hass_ws_client, "station_a", "A")
    save = "chatassistant/save_snapshot"
    delete = "chatassistant/delete_snapshot"
    image = "/9j/2Q=="
    denied = await reader.cmd(save, station_id=admin.station_id, image=image)
    assert denied["error"]["code"] == "not_owner"
    with patch.object(snapshots, "snapshot_dir", return_value=tmp_path):
        for station in (reader.station_id, "station_c"):
            await reader.cmd("chatassistant/register", station_id=station, name="B")
        saved = await reader.cmd(save, station_id=reader.station_id, image=image)
        filename = saved["result"]["filename"]
        limited = await reader.cmd(save, station_id="station_c", image=image)
        assert limited["error"]["code"] == "rate_limited"
        freezer.tick(2)
        assert (await reader.cmd(save, station_id="station_c", image=image))["success"]
        denied = await reader.cmd(
            delete, station_id=reader.station_id, filename=filename
        )
        assert denied["error"]["code"] == "unauthorized"
        other = await admin.cmd(delete, station_id=reader.station_id, filename=filename)
        assert other["error"]["code"] == "not_owner"
        removed = await admin.cmd(
            delete, station_id=admin.station_id, filename=filename
        )
        assert removed["result"]["success"]


async def test_phone_permissions(
    hass: HomeAssistant, hass_ws_client: Any, reader: Card
) -> None:
    phone = hass.data[DOMAIN]["session_manager"].phone
    admin = Card(await hass_ws_client(), "station_a")
    contact = Contact("Test", "123", "Book")
    phone._ensure_line("fritzbox")
    with (
        patch.object(phone, "enabled", True),
        patch.object(phone.phonebook, "contacts", [contact]),
    ):
        for command in ("chatassistant/phone/config", "chatassistant/phone/contacts"):
            assert (await reader.cmd(command))["error"]["code"] == "unauthorized"
            assert (await admin.cmd(command))["success"]
        await reader.cmd(
            "chatassistant/register", station_id=reader.station_id, name="B"
        )
        config = (await reader.cmd("chatassistant/phone/config"))["result"]
        assert config["password"] and config["ws_path"]
        assert "server" not in config["lines"][0]
        assert "phonebook" not in config and "calls" not in config
        contacts = await reader.cmd("chatassistant/phone/contacts")
        assert contacts["result"] == {"contacts": [contact.as_dict()]}
