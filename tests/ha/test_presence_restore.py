from __future__ import annotations

from unittest.mock import AsyncMock, Mock

import pytest

from custom_components.chatassistant.presence import PresenceStore
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util


async def test_restore_and_expire_presence(hass: HomeAssistant) -> None:
    store = PresenceStore(hass)
    end = dt_util.utcnow().timestamp() + 600
    store._store = Mock(
        async_load=AsyncMock(
            return_value={
                "hub_presence": "away",
                "hub_until": end,
                "stations": {
                    "bad": False,
                    "unknown": {"presence": "other"},
                    "desk": {"presence": "dnd", "until": end},
                    "room": {"presence": "invisible", "until": True},
                },
            }
        )
    )
    store.on_change = Mock()
    await store.async_load()
    assert set(store.stations) == {"room", "desk"}
    assert store.hub_until_ts() == store.station_until_ts("desk") == end
    assert store.station_until_ts("room") is None
    assert store.effective("desk") == "dnd"
    assert store.effective("desk", end) == "online"
    store.async_stop()
    store._expire(dt_util.utc_from_timestamp(end))
    store.on_change.assert_called_once_with()
    assert store._data()["stations"] == {
        "room": {"presence": "invisible", "until": None}
    }
    assert store.hub_until_ts() is None
    assert store.set_station("room", "away", 1) is not None
    store.set_hub("dnd", 2)
    store.set_station("room", "online")
    assert store.station_until_ts("room") is None
    assert store.effective("room") == "dnd"
    store.set_hub("online")
    with pytest.raises(ValueError):
        store.set_hub("invalid")
    with pytest.raises(ValueError):
        store.set_station("desk", "invalid")
