"""Livestream start for the door assistant, against a simulated Eufy server only."""

from __future__ import annotations

import asyncio
from copy import deepcopy
from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from test_door_dialog import PIPELINE, PROFILE, Identity

from custom_components.chatassistant import door_audio
from custom_components.chatassistant.door import dialog as _dialog
from custom_components.chatassistant.door.audio import eufy
from custom_components.chatassistant.doorbell import DoorbellManager, DoorVisit
from homeassistant.core import HomeAssistant

COMMANDS = ["start_livestream", "stop_livestream", "start_talkback", "stop_talkback"]


class Server:
    """Answers like eufy-security-ws; `started` delays the device event."""

    def __init__(
        self,
        *,
        started: float | None = 0,
        reject: tuple[str, ...] = (),
        running_after: int | None = None,
    ) -> None:
        self.started = started
        self.reject = reject
        # is_livestreaming turns true from this query on (another client)
        self.running_after = running_after
        self.commands: list[str] = []
        self.messages: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self.messages.put_nowait(
            {"type": "version", "minSchemaVersion": 13, "maxSchemaVersion": 21}
        )
        self.ws = MagicMock()
        self.ws.closed = False
        self.ws.send_json = self.send
        self.ws.receive_json = self.messages.get

    def event(self, name: str) -> None:
        self.messages.put_nowait(
            {
                "type": "event",
                "event": {"source": "device", "serialNumber": "test", "event": name},
            }
        )

    async def send(self, data: dict[str, Any]) -> None:
        command = data["command"]
        self.commands.append(command)
        queries = self.commands.count("device.is_livestreaming")
        running = self.running_after is not None and queries > self.running_after
        if command in self.reject:
            self.messages.put_nowait(
                {
                    "type": "result",
                    "messageId": data["messageId"],
                    "success": False,
                    "errorCode": "device_livestream_not_running",
                }
            )
            return
        self.messages.put_nowait(
            {
                "type": "result",
                "messageId": data["messageId"],
                "success": True,
                "result": {
                    "state": {"devices": ["test"]},
                    "livestreaming": running,
                    "talkbackOngoing": False,
                    "commands": COMMANDS,
                },
            }
        )
        if command == "device.start_livestream" and self.started is not None:
            asyncio.get_running_loop().call_later(
                self.started, self.event, "livestream started"
            )
        if command == "device.stop_livestream":
            self.event("livestream stopped")

    def connected(self) -> Any:
        client = patch.object(eufy, "async_get_clientsession")
        mock = client.start()
        mock.return_value.ws_connect.return_value.__aenter__.return_value = self.ws
        return client


async def opened(hass: HomeAssistant, server: Server, **kwargs: Any) -> list[str]:
    client = server.connected()
    try:
        async with door_audio.open_audio(
            hass, {"serial": "test", "url": "ws://example.invalid"}, **kwargs
        ):
            pass
    finally:
        client.stop()
    return server.commands


async def test_slow_camera_start_is_awaited(hass: HomeAssistant) -> None:
    """A camera that needs a few seconds to wake still gets the visitor."""
    commands = await opened(hass, Server(started=3.5))
    assert commands.count("device.start_livestream") == 1
    assert "device.stop_livestream" in commands, "an own livestream is stopped"


async def test_rejected_start_joins_running_stream(hass: HomeAssistant) -> None:
    """Another client's start is still preparing: wait and never stop it."""
    server = Server(reject=("device.start_livestream",), started=None, running_after=2)
    commands = await opened(hass, server)
    assert commands.count("device.start_livestream") == 1
    assert commands.count("device.is_livestreaming") >= 3
    assert "device.stop_livestream" not in commands


async def test_silent_start_joins_running_stream(hass: HomeAssistant) -> None:
    """No own start event, but the stream runs: it belongs to another client."""
    server = Server(started=None, running_after=1)
    commands = await opened(hass, server, start_s=0.5)
    assert "device.stop_livestream" not in commands


@pytest.mark.parametrize("reject", [False, True])
async def test_start_that_never_comes_fails(hass: HomeAssistant, reject: bool) -> None:
    server = Server(started=None, reject=("device.start_livestream",) if reject else ())
    with pytest.raises(TimeoutError if not reject else door_audio.CommandRejected):
        await opened(hass, server, start_s=0.5)
    assert "device.stop_livestream" not in server.commands


async def test_talkback_keeps_short_window(hass: HomeAssistant) -> None:
    """Only the livestream may join another client; talkback fails at once."""
    server = Server(reject=("device.start_talkback",))
    client = server.connected()
    try:
        async with door_audio.connection(
            hass, {"serial": "test", "url": "ws://example.invalid"}
        ) as audio:
            with pytest.raises(door_audio.CommandRejected):
                async with audio.stream("talkback"):
                    pytest.fail("talkback acquired")
    finally:
        client.stop()
    assert "device.is_livestreaming" not in server.commands


@pytest.mark.parametrize(("timeout", "window"), [(45, 15.0), (40, 10), (10, 3)])
async def test_dialog_start_window_and_failure_shown(
    hass: HomeAssistant, timeout: int, window: float
) -> None:
    """The start leaves time to talk; a failed start shows as failed."""
    manager = DoorbellManager(hass, lambda *_: 0)
    data = deepcopy(PROFILE)
    data["presentation"] = {"timeout_s": timeout}
    profile = manager.configure({"doorbell_profiles": [data]})[0]
    profile.assistant["url"] = "ws://example.invalid"
    with (
        patch.object(_dialog, "get_pipeline", return_value=PIPELINE),
        patch.object(_dialog, "vocabulary", return_value=Identity()),
        patch.object(_dialog, "open_audio") as transport,
        patch.object(
            DoorVisit, "stop", autospec=True, side_effect=DoorVisit.stop
        ) as stop,
    ):
        transport.return_value.__aenter__.side_effect = TimeoutError
        manager._ring(profile, {"event_id": "ring"}, test=False)
        await asyncio.wait_for(asyncio.gather(*manager.dialog_tasks), 2)
        await hass.async_block_till_done()
        assert stop.call_args_list[0].args[1:] == ("failed",)
    assert transport.call_args.args[2] == window
    await manager.unload()
