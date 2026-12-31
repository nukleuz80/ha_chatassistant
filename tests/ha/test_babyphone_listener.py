"""A parent device that lost its live view is reported when nobody else listens."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import timedelta
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed
from test_babyphone import command
from test_babyphone_restart import Home
from test_babyphone_server import REGISTER, SOURCE, UP, send
from test_live_call_log import _setup
from test_live_transcripts import Card, _card

from custom_components.chatassistant import babyphone
from custom_components.chatassistant.access import BABYPHONE
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

CLEAR = "clear_notification"
ARGS = {"source": "cam", "token": "live", "video": False}


class Night(Home):
    """A sender and two parents, each with an own account and a chosen phone."""

    def __init__(self, hass: HomeAssistant, client: Any, tokens: dict[str, str]) -> None:
        super().__init__(hass, client)
        self.tokens = tokens
        self.token = "live"
        self.cards: dict[str, Card] = {}
        self.sent: list[tuple[str, str, dict[str, Any]]] = []
        self.titles: list[str | None] = []
        self.gate: asyncio.Event | None = None

    async def deliver(
        self,
        message: str,
        *,
        target: list[str],
        data: dict[str, Any],
        title: str | None = None,
    ) -> None:
        if self.gate:
            await self.gate.wait()
        if self.broken:
            raise HomeAssistantError("private")
        self.sent.append((target[0], message, data))
        self.titles.append(title)

    async def join(self, key: str) -> Card:
        token = self.tokens.get(key)
        client = {"access_token": token} if token else {}
        name = "Nursery" if key == "cam" else key
        self.cards[key] = await _card(self.client, key, name, **client)
        return self.cards[key]

    async def connect(self) -> None:
        for key in ("cam", "mum", "dad"):
            await self.join(key)
        self.cam = self.cards["cam"]
        entries = {
            key: SimpleNamespace(
                data={
                    "device_name": key,
                    "device_id": key,
                    "user_id": self.manager.get_station(key).user_id,
                }
            )
            for key in ("mum", "dad")
        }
        self.hass.data["mobile_app"] = {
            "config_entries": entries,
            "notify": SimpleNamespace(
                registered_targets={f"mobile_app_{key}": key for key in entries},
                async_send_message=self.deliver,
            ),
        }

    async def begin(self, *listening: str, phones: bool = True, **options: Any) -> None:
        self.entry = await _setup(self.hass)
        await self.connect()
        targets = ["mum", "dad"]
        assert await command(self.cam, "start", token="live", targets=targets, **options)
        assert await command(self.cam, "ready", token="live")
        for key in listening:
            await self.watch(key)
            if phones:
                phone = f"mobile_app_{key}"
                assert await command(self.cards[key], "watch", phone=phone, **ARGS)

    async def watch(self, key: str) -> Any:
        result = await command(self.cards[key], "watch", **ARGS)
        assert result
        await self.hass.async_block_till_done()
        return result

    async def leave(self, key: str, **data: Any) -> Any:
        return await command(self.cards[key], "leave", source="cam", token="live", **data)

    def lose(self, key: str) -> None:
        self.manager.unregister_station(key, immediate=True)

    async def passed(self, seconds: float) -> None:
        """Fire what is due by then, counted from now."""
        async_fire_time_changed(self.hass, dt_util.utcnow() + timedelta(seconds=seconds))
        await self.hass.async_block_till_done()

    @property
    def told(self) -> list[str]:
        return [phone for phone, message, _ in self.sent if message != CLEAR]

    @property
    def cleared(self) -> list[str]:
        return [phone for phone, message, _ in self.sent if message == CLEAR]

    async def alone(self) -> bool:
        await self.cam.drain()
        status = [e for e in self.cam.of("babyphone") if e["action"] == "viewers"]
        return status[-1].get("alone", False)

    async def restart(self, state: CoreState = CoreState.starting) -> None:
        await self.hass.async_block_till_done()
        assert await self.hass.config_entries.async_unload(self.entry.entry_id)
        manager = self.hass.data["chatassistant"]["session_manager"]
        for key in self.cards:
            manager.unregister_station(key, immediate=True)
        manager.babyphones = babyphone.Babyphones(manager)
        self.hass.set_state(state)
        assert await self.hass.config_entries.async_setup(self.entry.entry_id)
        await self.hass.async_block_till_done()
        await self.started()
        self.cam = await self.join("cam")
        await self.resume()


@pytest.fixture
def night(
    hass: HomeAssistant, hass_ws_client: Any, hass_read_only_access_token: str
) -> Night:
    """Dad has an account of his own, the sender uses the one of mum."""
    return Night(hass, hass_ws_client, {"dad": hass_read_only_access_token})


@pytest.mark.parametrize("how", ["connection", "page"])
async def test_lost_viewer_is_told_once(night: Night, how: str) -> None:
    await night.begin("mum")

    async def lose() -> None:
        if how == "page":
            assert await night.leave("mum", failed=True)
        else:
            night.lose("mum")

    await lose()
    await night.passed(58)
    assert not night.sent
    await night.passed(62)
    ((phone, message, data),) = night.sent
    session = night.monitors.sessions["cam"]
    assert phone == "mum"
    assert night.titles == ["Nursery"]
    assert "mum" in message and "Nursery" not in message and "still arrive" in message
    assert data["url"] == data["clickAction"]
    assert data["url"].endswith(f"?ca_babyphone={session.link}")
    # Heard through a focus, but not as loud as an outage.
    assert data["push"] == {"interruption-level": "time-sensitive"}
    assert "live" not in data["tag"]
    assert not await night.alone()
    await night.passed(4000)
    assert len(night.sent) == 1
    # Neither an outage of the sender nor a failure in the statistics.
    assert not session.down and not session.warned
    assert not night.monitors.stats.totals()["failures"]

    if how == "connection":
        await night.join("mum")
    await night.watch("mum")
    assert night.sent[1:] == [("mum", CLEAR, {"tag": data["tag"]})]
    assert night.titles[-1] is None
    await lose()
    await night.passed(62)
    assert night.told == ["mum", "mum"]


async def test_anonymous_listener_warning(night: Night) -> None:
    await night.begin("mum")
    night.manager.anonymize_notifications = True
    night.lose("mum")
    await night.passed(62)
    ((phone, message, _),) = night.sent
    assert phone == "mum" and night.titles == [None]
    assert "mum" not in message and "Nursery" not in message


async def test_listener_name_belongs_to_original_viewer(night: Night) -> None:
    await night.begin("dad")
    night.lose("dad")
    await _card(night.client, "dad", "Replacement")
    night.lose("dad")
    await night.passed(62)
    ((phone, message, _),) = night.sent
    assert phone == "dad" and night.titles == ["Nursery"]
    assert "Replacement" not in message and "dad" in message


async def test_offline_phone_without_the_area_learns_no_room(night: Night) -> None:
    await night.begin("mum", "dad")
    owner = night.manager.get_station("dad").user_id
    night.lose("dad")
    night.hass.config_entries.async_update_entry(
        night.entry, options={**night.entry.options, "user_areas": {owner: ["chat"]}}
    )
    await night.hass.async_block_till_done()
    session = night.monitors.sessions["cam"]
    assert session.restored and not night.manager.access.allows(owner, BABYPHONE)
    await night.passed(32)
    await night.resume()
    await night.monitors.alert("cam", session, "yamnet", "baby")
    await night.hass.async_block_till_done()
    told = list(zip(night.told, night.titles, strict=True))
    # The alerts themselves still arrive, but only the allowed account sees the room.
    assert told.count(("mum", "Nursery")) == 3
    assert {title for phone, title in told if phone == "dad"} == {None}
    assert not [text for _, text, _ in night.sent if "Nursery" in text]


async def test_back_in_time(night: Night) -> None:
    await night.begin("mum")
    night.lose("mum")
    await night.join("mum")
    await night.watch("mum")
    await night.passed(4000)
    assert not night.sent


async def _own_end(night: Night) -> None:
    assert await night.leave("mum")


async def _own_end_while_lost(night: Night) -> None:
    night.lose("mum")
    await night.join("mum")
    await night.leave("mum")


async def _stopped(night: Night) -> None:
    night.lose("mum")
    assert await command(night.cam, "stop", token="live")


async def _removed(night: Night) -> None:
    night.lose("mum")
    assert await command(night.cam, "leave", token="live", peer="mum")


async def _sender_lost(night: Night) -> None:
    night.lose("mum")
    night.lose("cam")


async def _no_longer_allowed(night: Night) -> None:
    owner = night.manager.get_station("mum").user_id
    night.lose("mum")
    allows = night.manager.access.allows
    night.manager.access.allows = lambda user, *areas: (
        (user, areas) != (owner, (BABYPHONE,)) and allows(user, *areas)
    )


async def _shutdown(night: Night) -> None:
    night.lose("mum")
    night.hass.set_state(CoreState.stopping)


@pytest.mark.parametrize(
    "end",
    [
        _own_end,
        _own_end_while_lost,
        _stopped,
        _removed,
        _sender_lost,
        _no_longer_allowed,
        _shutdown,
    ],
)
async def test_nothing_to_tell(night: Night, end: Callable[[Night], Any]) -> None:
    await night.begin("mum")
    await end(night)
    await night.passed(100)
    assert not [text for _, text, _ in night.sent if "longer" in text]
    night.hass.set_state(CoreState.running)


async def test_switched_off(night: Night) -> None:
    await night.begin("mum", listener_warning=False)
    night.lose("mum")
    await night.passed(62)
    assert not night.sent and not await night.alone()


async def test_sender_returns_without_the_viewer(night: Night) -> None:
    """The time starts again with the sender, and an own goodbye still counts."""
    await night.begin("mum", "dad")
    night.lose("cam")
    night.lose("mum")
    await night.leave("dad")
    await night.join("cam")
    night.cam = night.cards["cam"]
    await night.resume()
    await night.passed(58)
    assert not night.told
    await night.passed(62)
    assert night.told == ["mum"]


async def test_two_viewers(night: Night) -> None:
    await night.begin("mum", "dad")
    night.lose("mum")
    await night.passed(62)
    assert not night.sent
    # Only the device whose view ended now, mum knows since her own loss.
    night.lose("dad")
    await night.passed(62)
    assert night.told == ["dad"]
    # Dad is back, that says nothing about the phone of mum.
    await night.join("dad")
    await night.watch("dad")
    assert night.cleared == ["dad"]


async def test_two_viewers_lost_together(night: Night) -> None:
    await night.begin("mum", "dad")
    night.lose("mum")
    night.lose("dad")
    await night.passed(62)
    assert sorted(night.told) == ["dad", "mum"]
    await night.join("mum")
    await night.watch("mum")
    assert night.cleared == ["mum"]


async def test_last_listener_leaves_within_the_time(night: Night) -> None:
    await night.begin("mum", "dad")
    night.lose("mum")
    assert await night.leave("dad")
    await night.passed(62)
    assert night.told == ["mum"]


async def test_two_devices_of_one_account(night: Night) -> None:
    night.tokens = {}
    await night.begin("mum", "dad")
    night.lose("mum")
    night.lose("dad")
    await night.passed(62)
    # Both accounts chose the same phone last.
    assert night.told == ["dad"]
    await night.join("mum")
    await night.watch("mum")
    assert night.cleared == ["dad"]


async def test_restart_does_not_tell_again(night: Night) -> None:
    await night.begin("mum")
    night.lose("mum")
    await night.passed(62)
    assert night.told == ["mum"]
    await night.restart()
    await night.passed(200)
    assert night.told == ["mum"] and not night.cleared
    await night.join("mum")
    await night.watch("mum")
    assert night.cleared == ["mum"]
    assert len({data["tag"] for _, _, data in night.sent}) == 1


async def test_viewer_missing_after_a_restart(night: Night) -> None:
    await night.begin("mum")
    assert await night.leave("mum", failed=True)
    await night.watch("mum")
    assert night.manager.rename_station("mum", "Parent tablet")
    await night.restart()
    assert night.monitors.sessions["cam"].viewers["mum"].name == "Parent tablet"
    await night.passed(118)
    assert not night.sent
    await night.passed(122)
    assert night.told == ["mum"]
    assert "Parent tablet" in night.sent[0][1]


async def test_still_starting(night: Night) -> None:
    """The Companion app may not be there yet: wait instead of giving up."""
    await night.begin("mum")
    night.lose("mum")
    night.hass.set_state(CoreState.starting)
    await night.passed(62)
    assert not night.sent
    night.hass.set_state(CoreState.running)
    await night.passed(62)
    assert night.told == ["mum"]


async def test_no_phone_chosen(night: Night) -> None:
    await night.begin("mum", phones=False)
    night.lose("mum")
    assert not await night.alone()
    await night.passed(62)
    assert not night.sent and await night.alone()
    await night.join("mum")
    await night.watch("mum")
    assert not await night.alone()
    night.lose("mum")
    await night.passed(62)
    assert await night.alone()
    await night.join("mum")
    await night.leave("mum")
    await night.watch("dad")
    await night.leave("dad")
    assert not await night.alone()


async def test_failed_push_is_repeated(night: Night) -> None:
    await night.begin("mum")
    night.broken = True
    night.lose("mum")
    await night.passed(62)
    assert not night.sent and await night.alone()
    night.broken = False
    await night.passed(32)
    assert night.told == ["mum"] and not await night.alone()


async def test_paused_detection(night: Night) -> None:
    await night.begin("mum")
    assert await command(night.cam, "ready", token="live", paused=True)
    night.lose("mum")
    await night.passed(62)
    (message,) = [text for _, text, _ in night.sent if "longer" in text]
    assert "still arrive" not in message and "paused" in message
    assert night.titles[-1] == "Nursery" and "Nursery" not in message


async def test_phones_of_the_action_are_not_used(night: Night) -> None:
    """Their service names do not prove an account, so only a choice counts."""
    hass = night.hass
    night.entry = await _setup(hass)
    await night.connect()
    hass.services.async_register("notify", "mobile_app_mum", night.push)
    await hass.services.async_call(
        "chatassistant",
        "babyphone",
        {
            "station_id": "cam",
            "active": True,
            "targets": ["mum"],
            "phones": ["mobile_app_mum"],
            "echo": ["media_player.kitchen"],
        },
        blocking=True,
    )
    args = {**ARGS, "token": night.monitors.sessions["cam"].token}
    assert await command(night.cam, "ready", token=args["token"])
    assert await command(night.cards["mum"], "watch", **args)
    night.lose("mum")
    with patch.object(babyphone, "async_announce") as announce:
        await night.passed(62)
    announce.assert_not_called()
    assert not night.pushes and not night.sent and await night.alone()


@pytest.mark.parametrize("cut", ["connection", "media"])
async def test_reconnect_without_sound_is_not_listening(
    night: Night, cut: str
) -> None:
    """Home Assistant is reachable, but the live view never comes up again."""
    await night.begin("mum")
    if cut == "connection":
        night.lose("mum")
        await night.join("mum")
    mum = night.cards["mum"]
    for _ in range(5):
        assert await command(mum, "resume", **ARGS, probe=True)
    await night.passed(58)
    assert not night.sent
    assert await command(mum, "resume", **ARGS, probe=True)
    await night.passed(62)
    assert night.told == ["mum"]
    assert await command(mum, "resume", **ARGS, probe=True)
    await night.passed(200)
    assert night.told == ["mum"] and not night.cleared
    # The browser reports the connection, now it really listens again.
    assert await command(mum, "ready", source="cam", token="live")
    await night.hass.async_block_till_done()
    assert night.cleared == ["mum"]


async def test_reconnect_with_sound_in_time(night: Night) -> None:
    await night.begin("mum")
    mum = night.cards["mum"]
    assert await command(mum, "resume", **ARGS, probe=True)
    assert await command(mum, "ready", source="cam", token="live")
    await night.passed(200)
    assert not night.sent


@pytest.mark.parametrize("change", ["stopped", "rights"])
async def test_ended_while_the_link_is_read(night: Night, change: str) -> None:
    await night.begin("mum")
    owner = night.manager.get_station("mum").user_id
    night.lose("mum")
    allows = night.manager.access.allows

    async def path(_hass: HomeAssistant) -> str:
        if change == "stopped":
            night.monitors.stop("cam")
        else:
            night.manager.access.allows = lambda user, *areas: (
                user != owner and allows(user, *areas)
            )
        return "/test"

    with patch.object(babyphone, "async_card_path", path):
        await night.passed(62)
    assert not night.sent


async def test_settled_loss_does_not_return(night: Night) -> None:
    await night.begin("mum", "dad")
    night.lose("mum")
    await night.passed(62)
    # Dad was still there when it counted, and ends the night on purpose.
    assert await night.leave("dad")
    await night.restart()
    await night.passed(200)
    assert not night.sent and not await night.alone()


@pytest.mark.parametrize("before", [True, False])
async def test_link_after_a_restart(night: Night, before: bool) -> None:
    await night.begin("mum")
    night.lose("mum")
    if before:
        await night.passed(62)
    await night.restart()
    await night.passed(122)
    ((_, _, data),) = night.sent
    link = data["url"].partition("=")[2]
    await night.join("mum")
    assert await command(night.cards["mum"], "list", link=link) == {"cam": "live"}


async def test_removed_device_loses_its_message(night: Night) -> None:
    await night.begin("dad")
    night.lose("dad")
    await night.passed(62)
    assert await command(night.cam, "leave", token="live", peer="dad")
    await night.hass.async_block_till_done()
    assert night.told == ["dad"] and night.cleared == ["dad"]


async def test_message_that_cannot_be_removed(
    night: Night, caplog: pytest.LogCaptureFixture
) -> None:
    await night.begin("mum")
    night.lose("mum")
    await night.passed(62)
    night.broken = True
    assert await command(night.cam, "stop", token="live")
    await night.hass.async_block_till_done()
    assert "message not removed (HomeAssistantError)" in caplog.text


@pytest.mark.parametrize("meanwhile", ["back", "stopped", "reload"])
async def test_push_on_its_way(night: Night, meanwhile: str) -> None:
    await night.begin("mum")
    night.lose("mum")
    night.gate = asyncio.Event()
    async_fire_time_changed(night.hass, dt_util.utcnow() + timedelta(seconds=62))
    for _ in range(50):
        await asyncio.sleep(0)
    assert night.monitors.sessions["cam"].informing
    if meanwhile == "reload":
        assert await night.hass.config_entries.async_unload(night.entry.entry_id)
        night.gate.set()
        await night.hass.async_block_till_done()
        assert await night.hass.config_entries.async_setup(night.entry.entry_id)
        await night.hass.async_block_till_done()
        assert night.monitors.sessions["cam"].unheard
        await night.resume()
        await night.passed(200)
        assert night.told == ["mum"] and not night.cleared
        return
    if meanwhile == "back":
        await night.join("mum")
        assert await command(night.cards["mum"], "watch", **ARGS)
    else:
        assert await command(night.cam, "stop", token="live")
    night.gate.set()
    await night.hass.async_block_till_done()
    assert night.told == ["mum"] and night.cleared == ["mum"]


async def test_message_ends_with_the_monitor(night: Night) -> None:
    await night.begin("mum")
    night.lose("mum")
    await night.passed(62)
    assert await command(night.cam, "stop", token="live")
    await night.hass.async_block_till_done()
    assert night.told == ["mum"] and night.cleared == ["mum"]


async def test_server_app(night: Night) -> None:
    """The time only runs while the app hears the room, also after it reconnects."""
    night.entry = await _setup(night.hass)
    await night.connect()
    owner = night.manager.get_station("mum").user_id
    config = {
        **REGISTER,
        "targets": [{"station_id": "mum", "user_id": owner}],
    }
    app = Card(await night.client(), "")
    assert await send(app, config)
    assert await send(app, UP)
    token = night.monitors.sessions[SOURCE].token
    args = {"source": SOURCE, "token": token}
    assert await command(night.cards["mum"], "watch", **args)
    phone = "mobile_app_mum"
    assert await command(night.cards["mum"], "watch", phone=phone, **args)
    night.lose("mum")
    await app.ws.close()
    await night.hass.async_block_till_done()
    app = Card(await night.client(), "")
    assert await send(app, config)
    assert night.monitors.sessions[SOURCE].token == token
    await night.passed(20)
    assert await send(app, UP)
    await night.passed(58)
    assert not night.told
    await night.passed(62)
    assert night.told == ["mum"]
    assert night.titles == ["Test"] and SOURCE not in night.sent[0][1]
    assert await send(app, {**UP, "ready": False})
    await night.join("mum")
    assert await command(night.cards["mum"], "resume", **args) == "offline"
    assert await send(app, UP)
    assert await command(night.cards["mum"], "resume", **args)
    await night.hass.async_block_till_done()
    assert night.cleared == ["mum"]
    # Lost while the app itself has no sound: the time starts with its return.
    assert await send(app, {**UP, "ready": False})
    assert not await command(night.cards["mum"], "leave", failed=True, **args)
    assert await send(app, UP)
    await night.passed(62)
    assert night.told == ["mum", "mum"]
    assert await send(app, {"action": "stop"})
    await app.ws.close()
