from __future__ import annotations

from unittest.mock import AsyncMock, Mock

import pytest

from custom_components.chatassistant import announce, doorbell as bell, push
from homeassistant.core import HomeAssistant


async def test_invalid_quiet_time_and_partial_delivery() -> None:
    assert not announce.in_quiet_time("bad", "12:00")
    hass = Mock()
    hass.services.async_call = AsyncMock(side_effect=[TimeoutError, None])
    assert await announce.async_announce(hass, [], "test") == 0
    assert (
        await announce.async_announce(
            hass, ["sensor.bad", "media_player.a", "media_player.b"], "test"
        )
        == 1
    )
    assert hass.services.async_call.await_count == 2


async def test_ignore_unusable_push_actions(monkeypatch: pytest.MonkeyPatch) -> None:
    hass = Mock()
    manager = Mock(_stations={})
    notifier = push.PushNotifier(hass, manager)
    notifier.phone_incoming(Mock(), set())
    monkeypatch.setattr(push, "phone_targets", lambda hass: [])
    notifier.configure(["phone"], False, [push.PUSH_EVENT_INCOMING], ["OK"])
    assert notifier._phones_for(set()) == []
    notifier.phone_incoming(Mock(), set())
    notifier._active["desk"] = Mock(token="current")
    for action in [
        "other",
        *(push.PREFIX + kind + "|desk|current|bad" for kind in ("R", "T", "unknown")),
    ]:
        await notifier._async_on_action(Mock(data={"action": action}))
    assert not manager.mock_calls
    assert not notifier.answer("desk", "test")
    notifier.configure([], False, [], [])
    notifier.async_stop()
    hass.bus.async_listen.return_value.assert_called_once_with()


async def test_invalid_doorbell_profile_and_unavailable_camera(
    hass: HomeAssistant,
) -> None:
    profile = bell.DoorbellProfile.from_dict(
        {
            "adapter": "invalid",
            "trigger": {"entity_id": "binary_sensor.test"},
            "presentation": {"target_stations": "bad"},
            "push": {"targets": True},
            "live": {"camera_entity": "camera.test"},
        }
    )
    assert profile.adapter == bell.ADAPTER_GENERIC
    assert profile.trigger_kind == "binary_sensor"
    assert profile.target_stations == profile.notify_targets == []
    assert bell.migrate_legacy_doorbell({bell.CONF_DOORBELL_ENABLED: True}) == []
    assert not bell._is_eufy_streaming(hass, "sensor.missing")
    assert bell._eufy_config_entry_id(hass, "camera.test") is None
    assert bell.DoorbellAdapter().score(hass, "", "", []) == 0
    adapter = bell.EufyDoorbellAdapter()
    await adapter.async_prepare(hass, profile)
    start = AsyncMock()
    hass.services.async_register("eufy_security", "start_p2p_livestream", start)
    hass.states.async_set("camera.test", "streaming")
    await adapter.async_prepare(hass, profile)
    start.assert_not_called()


async def test_doorbell_prepare_script() -> None:
    hass = Mock()
    hass.services.async_call = AsyncMock()
    await bell.EufyDoorbellAdapter().async_prepare(
        hass, Mock(prepare_script="script.prepare")
    )
    hass.services.async_call.assert_awaited_once_with(
        "script",
        "turn_on",
        {"entity_id": "script.prepare"},
        blocking=True,
        context=None,
    )
