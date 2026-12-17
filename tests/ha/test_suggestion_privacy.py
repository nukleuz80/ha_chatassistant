from __future__ import annotations

from unittest.mock import AsyncMock, Mock

import pytest

from custom_components.chatassistant import (
    brainstorm_bridge as bridge,
    weekly_review as review,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError


def test_private_categories_reject_synced_lists() -> None:
    store = Mock(privacy_enabled=True)
    assert bridge._private_categories(store, None) == []
    store.get_overview_attributes.return_value = {}
    assert bridge._private_categories(store, "user") == []
    store.get_overview_attributes.return_value = {
        "categories": ["private", "calendar", "shopping"],
        "category_shares": {},
        "linked_lists": {},
        "bring": {"category": "shopping"},
    }
    store.calendar_sync.options = {"calendar_categories": {"calendar": "test"}}
    assert bridge._private_categories(store, "user") == ["private"]
    store.calendar_sync.options = {"calendar_entity": "calendar.test"}
    assert bridge._private_categories(store, "user") == []


async def test_unavailable_private_import(monkeypatch: pytest.MonkeyPatch) -> None:
    hass = Mock()
    hass.services.async_call = AsyncMock(side_effect=HomeAssistantError)
    assert await bridge.async_open_ideas(hass) == []
    assert bridge._active_item_keys(Mock(), None) == set()
    for store, key in [
        (None, "brainstorm_missing"),
        (object(), "brainstorm_private_import_unavailable"),
    ]:
        monkeypatch.setattr(bridge, "_store", Mock(return_value=store))
        with pytest.raises(HomeAssistantError) as err:
            await bridge.async_add_items(hass, [], "test", Mock())
        assert err.value.translation_key == key


def test_malformed_ai_results() -> None:
    with pytest.raises(HomeAssistantError) as err:
        bridge._json_list("[invalid]")
    assert err.value.translation_key == "ai_no_list"
    for answer in ("invalid", '{"summary":"ok","open_points":[5]}'):
        with pytest.raises(HomeAssistantError) as err:
            review._parse_answer(answer)
        assert err.value.translation_key == "weekly_review_failed"


def test_invalid_schedule(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    entry = Mock(
        data={},
        options={
            review.CONF_WEEKLY_REVIEW_ENABLED: True,
            review.CONF_WEEKLY_REVIEW_DAY: "invalid",
        },
    )
    weekly = review.WeeklyReview(hass, entry, Mock())
    weekly.async_start()
    assert weekly._cancel_schedule is None
    assert "Invalid weekly review schedule" in caplog.text
