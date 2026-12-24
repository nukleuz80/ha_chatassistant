from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
import voluptuous as vol

from custom_components.chatassistant.const import DOMAIN
from custom_components.chatassistant.runtime_data import require_runtime_data
from custom_components.chatassistant.transcripts import read_transcript, save_transcript
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.setup import async_setup_component


async def test_search_transcripts(
    hass: HomeAssistant,
    hass_admin_user: Any,
    hass_read_only_user: Any,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Check the response-only action against indexed files and real HA users."""
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(domain=DOMAIN, unique_id=DOMAIN, minor_version=2)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    index = require_runtime_data(hass).session_manager.transcript_index
    member = hass_read_only_user.id
    admin = hass_admin_user.id

    async def search(caller: str | None, **data: Any) -> Any:
        return await hass.services.async_call(
            DOMAIN,
            "search_transcripts",
            {"query": " STRASSE ", **data},
            context=Context(user_id=caller),
            blocking=True,
            return_response=True,
        )

    async def add(content: str, users: list[str], started: int) -> str:
        filename = await hass.async_add_executor_job(save_transcript, hass, content)
        await index.async_add(
            {
                "filename": filename,
                "started": started,
                "title": "Test",
                "user_ids": users,
                "station_ids": ["shared"],
            }
        )
        return filename

    with patch(
        "custom_components.chatassistant.transcripts.transcript_dir",
        return_value=tmp_path,
    ):
        own = await add("Titel\n1\n2\n3\n" + "ß" * 200 + "Straße\nStraße", [member], 1)
        other = await add("Straße geheim", [], 2)
        await add("Anderes Gespräch", [member], 3)
        missing = await add("Straße gelöscht", [member], 4)
        await hass.async_add_executor_job((tmp_path / missing).unlink)
        broken = await add("Straße defekt", [member], 5)
        await hass.async_add_executor_job((tmp_path / broken).write_bytes, b"\xff")
        with patch(
            "custom_components.chatassistant.transcripts.read_transcript",
            wraps=read_transcript,
        ) as read:
            result = await search(member)
            read.assert_any_call(hass, own)
            assert all(call.args[1] != other for call in read.call_args_list)
        assert result == {
            "matches": [
                {
                    "title": "Test",
                    "started": 1,
                    "link_id": own.removesuffix(".txt").rsplit("_", 1)[1],
                    "excerpt": "ß" * 30 + "Straße",
                }
            ]
        }
        assert (await search(admin, limit=1))["matches"][0]["started"] == 2
        assert await search(member, query=".*") == {"matches": []}
        assert "Straße" not in caplog.text

    for user in (None, "unknown"):
        with pytest.raises(ServiceValidationError) as error:
            await search(user)
        assert error.value.translation_key == "search_user_required"

    for data in (
        {"query": " "},
        {"query": "x" * 101},
        {"limit": 31},
        {"user_id": admin},
    ):
        with pytest.raises(vol.Invalid):
            await search(member, **data)

    with patch.object(index, "async_list", side_effect=OSError("private")):
        with pytest.raises(HomeAssistantError) as failure:
            await search(member)
        assert failure.value.translation_key == "search_index_failed"
        assert "private" not in str(failure.value)
