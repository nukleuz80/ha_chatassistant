from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest
from test_live_call_log import _setup
from test_live_transcripts import _card

from homeassistant.core import Context, HomeAssistant, callback
from homeassistant.exceptions import (
    HomeAssistantError,
    ServiceValidationError,
    Unauthorized,
)

DOMAIN = "chatassistant"
SERVICE = "announce_with_replies"
EVENT = "chatassistant_announcement_progress"
ACTION = "mobile_app_notification_action"


def _phones(hass: HomeAssistant) -> AsyncMock:
    send = AsyncMock()
    hass.data["mobile_app"] = {
        "config_entries": {
            name: SimpleNamespace(
                data={"device_name": name, "device_id": name, "user_id": name}
            )
            for name in ("first", "second")
        },
        "notify": SimpleNamespace(
            registered_targets={
                "mobile_app_first": "first",
                "mobile_app_second": "second",
            },
            async_send_message=send,
        ),
    }
    return send


async def _call(hass: HomeAssistant, **fields: Any) -> Any:
    return await hass.services.async_call(
        DOMAIN,
        SERVICE,
        {"message": "Private text", "phones": ["mobile_app_first"], **fields},
        blocking=True,
        return_response=True,
    )


@pytest.mark.parametrize(
    ("language", "labels"),
    [
        ("de", ["Komme", "5 Minuten", "Bin unterwegs"]),
        ("en", ["Coming", "5 minutes", "On my way"]),
    ],
)
async def test_progress(
    hass: HomeAssistant, hass_ws_client: Any, language: str, labels: list[str]
) -> None:
    hass.config.language = language
    await _setup(hass)
    local = await _card(hass_ws_client, "local", "Test")
    other = await _card(hass_ws_client, "other", "Other")
    send = _phones(hass)
    echo = AsyncMock()
    hass.services.async_register("notify", "alexa_media", echo)
    events = []
    hass.bus.async_listen(EVENT, callback(lambda event: events.append(event)))

    async def press(message: str, *, target: list[str], data: dict[str, Any]) -> None:
        assert message == "Private text"
        actions = data["actions"]
        assert [item["title"] for item in actions] == labels
        for user, index in [("wrong", 2), (target[0], 0), (target[0], 1)]:
            hass.bus.async_fire(
                ACTION,
                {"action": actions[index]["action"]},
                context=Context(user_id=user),
            )
        await asyncio.sleep(0)

    send.side_effect = press
    result = await _call(
        hass,
        phones=["mobile_app_first", "mobile_app_second"],
        stations=["local"],
        echoes=["media_player.test"],
        timeout=1,
    )
    await hass.async_block_till_done()
    await local.drain()
    await other.drain()
    assert local.of("chat_message")[0]["text"] == "Private text"
    assert not other.of("chat_message")
    assert send.await_count == 2
    assert echo.call_args.args[0].data["target"] == ["media_player.test"]
    assert result["counts"] == [2, 0, 0]
    assert result["answered"] == result["total"] == 2
    assert result["stations_sent"] == result["echoes_sent"] == 1
    # Older HA delivers the two progress events in either order.
    progress = sorted(
        (event.data["answered"], event.data["counts"]) for event in events
    )
    assert progress == [(1, [1, 0, 0]), (2, [2, 0, 0])]
    for event in events:
        assert set(event.data) == {"announcement_id", "answered", "total", "counts"}
        assert event.data["announcement_id"] == result["announcement_id"]


async def test_timeout_and_cleanup(hass: HomeAssistant) -> None:
    await _setup(hass)
    send = _phones(hass)
    before = hass.bus.async_listeners().get(ACTION)
    result = await _call(hass, replies=["Yes", "No"], timeout=1)
    assert result["counts"] == [0, 0]
    assert result["answered"] == 0
    assert [a["title"] for a in send.call_args.kwargs["data"]["actions"]] == [
        "Yes",
        "No",
    ]
    assert hass.bus.async_listeners().get(ACTION) == before
    send.side_effect = RuntimeError("Private text")
    with pytest.raises(HomeAssistantError) as error:
        await _call(hass)
    assert "Private text" not in str(error.value)
    assert hass.bus.async_listeners().get(ACTION) == before


async def test_validate_before_sending(hass: HomeAssistant) -> None:
    entry = await _setup(hass)
    send = _phones(hass)
    for fields in (
        {"phones": ["mobile_app_first", "mobile_app_missing"]},
        {"stations": ["missing"]},
        {"message": " "},
    ):
        with pytest.raises(ServiceValidationError):
            await _call(hass, **fields)
    registrations = hass.data["mobile_app"]["config_entries"]
    registrations["second"].data["device_name"] = "First"
    with pytest.raises(ServiceValidationError) as invalid:
        await _call(hass)
    assert invalid.value.translation_key == "announcement_phone"
    assert await hass.config_entries.async_unload(entry.entry_id)
    with pytest.raises(ServiceValidationError) as error:
        await _call(hass)
    assert error.value.translation_key == "not_loaded"
    send.assert_not_awaited()


async def test_admin_only(hass: HomeAssistant, hass_read_only_user: Any) -> None:
    await _setup(hass)
    send = _phones(hass)
    with pytest.raises(Unauthorized):
        await hass.services.async_call(
            DOMAIN,
            SERVICE,
            {"message": "Test", "phones": ["mobile_app_first"]},
            context=Context(user_id=hass_read_only_user.id),
            blocking=True,
        )
    send.assert_not_awaited()


async def test_unload_stops_collection(hass: HomeAssistant) -> None:
    entry = await _setup(hass)
    send = _phones(hass)
    started = asyncio.Event()
    before = hass.bus.async_listeners().get(ACTION, 0)

    async def notify(*args: Any, **kwargs: Any) -> None:
        started.set()

    send.side_effect = notify
    task = asyncio.create_task(_call(hass))
    async with asyncio.timeout(5):
        await started.wait()
        assert hass.bus.async_listeners()[ACTION] == before + 1
        assert await hass.config_entries.async_unload(entry.entry_id)
        with pytest.raises(asyncio.CancelledError):
            await task
    assert hass.bus.async_listeners().get(ACTION, 0) < before + 1


async def test_overlapping_announcements(hass: HomeAssistant) -> None:
    await _setup(hass)
    send = _phones(hass)
    actions: dict[str, str] = {}
    ready = asyncio.Event()

    async def notify(message: str, *, target: list[str], data: dict[str, Any]) -> None:
        actions[message] = data["actions"][1]["action"]
        if len(actions) == 2:
            ready.set()

    send.side_effect = notify
    first = asyncio.create_task(_call(hass, message="One", timeout=3))
    second = asyncio.create_task(_call(hass, message="Two", timeout=3))
    async with asyncio.timeout(5):
        await ready.wait()
        context = Context(user_id="first")
        hass.bus.async_fire(ACTION, {"action": actions["Two"]}, context=context)
        result = await second
        assert result["counts"] == [0, 1, 0]
        assert not first.done()
        hass.bus.async_fire(ACTION, {"action": actions["One"]}, context=context)
        other = await first
        assert other["counts"] == [0, 1, 0]
        assert other["announcement_id"] != result["announcement_id"]
