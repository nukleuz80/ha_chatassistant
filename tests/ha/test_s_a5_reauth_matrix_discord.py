"""Tests for S-A5: reauthentication for Matrix and Discord."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.chatassistant.const import (
    CONF_MATRIX_HOMESERVER,
    CONF_MATRIX_USER,
    CONF_MSG_DISCORD_ENABLED,
    CONF_MSG_MATRIX_ENABLED,
    DOMAIN,
)
from custom_components.chatassistant.messenger import MessengerHub
from custom_components.chatassistant.messenger.base import STATUS_UNAUTHORIZED
from custom_components.chatassistant.messenger.discord import (
    DiscordApiError,
    DiscordModule,
)
from custom_components.chatassistant.messenger.matrix import (
    MatrixApiError,
    MatrixModule,
)
from homeassistant.config_entries import SOURCE_REAUTH
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType


async def test_matrix_reauth_flow(hass: HomeAssistant) -> None:
    """Matrix token_invalid triggers reauth; invalid login keeps old session; success updates it."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={
            CONF_MSG_MATRIX_ENABLED: True,
            CONF_MATRIX_HOMESERVER: "https://matrix.example.org",
            CONF_MATRIX_USER: "@alice:example.org",
        },
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    original_entry_id = entry.entry_id

    hub = MessengerHub(hass)
    hub._entry = entry
    mx = MatrixModule(
        hass,
        hub,
        {"homeserver": "https://matrix.example.org", "access_token": "old", "user_id": "@alice:example.org"},
    )
    hub.modules["matrix"] = mx

    hub.emit(
        {
            "type": "status",
            "key": "matrix",
            "status": STATUS_UNAUTHORIZED,
            "error": "token_invalid",
        }
    )
    hub.emit(
        {
            "type": "status",
            "key": "matrix",
            "status": STATUS_UNAUTHORIZED,
            "error": "token_invalid",
        }
    )
    await hass.async_block_till_done()

    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert len(flows) == 1
    assert flows[0]["context"]["module"] == "matrix"
    flow_id = flows[0]["flow_id"]

    save_mock = AsyncMock()
    remove_mock = AsyncMock()
    new_session = {
        "homeserver": "https://matrix.example.org",
        "access_token": "new-mx-tok",
        "user_id": "@alice:example.org",
    }
    with (
        patch(
            "custom_components.chatassistant.config_flow.async_matrix_login",
            AsyncMock(side_effect=[MatrixApiError(401, "M_UNKNOWN_TOKEN", "bad"), new_session]),
        ),
        patch(
            "custom_components.chatassistant.config_flow.async_load_matrix_session",
            AsyncMock(return_value={"access_token": "old"}),
        ),
        patch(
            "custom_components.chatassistant.config_flow.async_remove_matrix_session",
            remove_mock,
        ),
        patch(
            "custom_components.chatassistant.config_flow.async_save_matrix_session",
            save_mock,
        ),
        patch.object(hass.config_entries, "async_reload", AsyncMock(return_value=True)),
    ):
        bad = await hass.config_entries.flow.async_configure(
            flow_id,
            {
                CONF_MATRIX_HOMESERVER: "https://matrix.example.org",
                CONF_MATRIX_USER: "@alice:example.org",
                "matrix_token": "wrong",
            },
        )
        assert bad["type"] == FlowResultType.FORM
        assert bad["step_id"] == "reauth_matrix"
        assert bad["errors"]["base"] == "matrix_invalid_login"
        save_mock.assert_not_awaited()

        ok = await hass.config_entries.flow.async_configure(
            flow_id,
            {
                CONF_MATRIX_HOMESERVER: "https://matrix.example.org",
                CONF_MATRIX_USER: "@alice:example.org",
                "matrix_token": "new-mx-tok",
            },
        )
        assert ok["type"] == FlowResultType.ABORT
        assert ok["reason"] == "reauth_successful"
        remove_mock.assert_awaited_once_with(hass)
        save_mock.assert_awaited_once_with(hass, new_session)
        assert entry.entry_id == original_entry_id


async def test_discord_reauth_flow(hass: HomeAssistant) -> None:
    """Discord 401 token_invalid triggers reauth; invalid token keeps old session; success updates it."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={CONF_MSG_DISCORD_ENABLED: True},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    original_entry_id = entry.entry_id

    hub = MessengerHub(hass)
    hub._entry = entry
    dc = DiscordModule(hass, hub, {"token": "old-bot-token"})
    hub.modules["discord"] = dc

    hub.emit(
        {
            "type": "status",
            "key": "discord",
            "status": STATUS_UNAUTHORIZED,
            "error": "token_invalid",
        }
    )
    await hass.async_block_till_done()

    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert len(flows) == 1
    assert flows[0]["context"]["source"] == SOURCE_REAUTH
    assert flows[0]["context"]["module"] == "discord"
    flow_id = flows[0]["flow_id"]

    save_mock = AsyncMock()
    new_session = {"token": "new-bot-token", "user": {"id": "1"}}
    with (
        patch(
            "custom_components.chatassistant.config_flow.async_discord_check",
            AsyncMock(side_effect=[DiscordApiError(401, 0, "401 Unauthorized"), new_session]),
        ),
        patch(
            "custom_components.chatassistant.config_flow.async_save_discord_session",
            save_mock,
        ),
        patch.object(hass.config_entries, "async_reload", AsyncMock(return_value=True)),
    ):
        bad = await hass.config_entries.flow.async_configure(
            flow_id, {"discord_token": "bad-token"}
        )
        assert bad["type"] == FlowResultType.FORM
        assert bad["step_id"] == "reauth_discord"
        assert bad["errors"]["base"] == "discord_invalid_token"
        save_mock.assert_not_awaited()

        ok = await hass.config_entries.flow.async_configure(
            flow_id, {"discord_token": "new-bot-token"}
        )
        assert ok["type"] == FlowResultType.ABORT
        assert ok["reason"] == "reauth_successful"
        save_mock.assert_awaited_once_with(hass, new_session)
        assert entry.entry_id == original_entry_id
