from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from custom_components.chatassistant import dashboard_setup as dashboard
from homeassistant.exceptions import HomeAssistantError


def _dashboard(config, mode="storage"):
    return SimpleNamespace(
        mode=mode, async_load=AsyncMock(return_value=config), async_save=AsyncMock()
    )


async def test_dashboard_filter_and_card_path(hass):
    dashboards = {
        "yaml": _dashboard(None, "yaml"),
        "missing": _dashboard(None),
        "unreadable": _dashboard(None),
        "automatic": _dashboard({"strategy": {}}),
        "my board": _dashboard(
            {
                "views": [
                    None,
                    {"strategy": {}},
                    {"path": "room/1", "cards": [{"type": dashboard.CARD_TYPE}]},
                ]
            }
        ),
    }
    dashboards["missing"].async_load.side_effect = dashboard.ConfigNotFound
    dashboards["unreadable"].async_load.side_effect = HomeAssistantError
    hass.data[dashboard.LOVELACE_DATA] = SimpleNamespace(dashboards=dashboards)
    assert await dashboard.async_list_dashboards(hass) == {"my board": "my board"}
    assert await dashboard.async_list_views(hass, "my board") == {"2": "room/1"}
    assert await dashboard.async_card_path(hass) == "/my%20board/room%2F1"


@pytest.mark.parametrize(
    ("key", "index", "reason"),
    [
        ("absent", 0, "dashboard_gone"),
        ("missing", 0, "dashboard_gone"),
        ("invalid", 0, "dashboard_gone"),
        ("panel", -1, "view_gone"),
        ("panel", 0, "panel_full"),
    ],
)
async def test_card_addition_rechecks_target(hass, key, index, reason):
    dashboards = {
        "missing": _dashboard(None),
        "invalid": _dashboard({"views": "bad"}),
        "panel": _dashboard(
            {"views": [{"type": "panel", "cards": [{"type": "button"}]}]}
        ),
    }
    dashboards["missing"].async_load.side_effect = dashboard.ConfigNotFound
    hass.data[dashboard.LOVELACE_DATA] = SimpleNamespace(dashboards=dashboards)
    with pytest.raises(HomeAssistantError) as err:
        await dashboard.async_add_card(hass, key, index)
    assert err.value.translation_key == reason
    for item in dashboards.values():
        item.async_save.assert_not_awaited()
