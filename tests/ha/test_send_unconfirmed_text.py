"""Unconfirmed sends show a translated hint, not the gateway's English text."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from test_view_errors import _upload

from custom_components.chatassistant import views
from custom_components.chatassistant.messenger import signal_cli
from custom_components.chatassistant.messenger.base import (
    MessengerError,
    MessengerSendUnconfirmedError,
)
from custom_components.chatassistant.websocket_messenger import _messenger_errors
from homeassistant.core import HomeAssistant

UNCONFIRMED_EN = (
    "The messenger did not confirm sending. The message may have arrived anyway: "
    "check the chat before sending it again."
)
NOT_DELIVERED_DE = (
    "Der Messenger konnte die Nachricht an diesen Empfänger nicht zustellen."
)


async def _ws_error(hass: HomeAssistant, err: Exception) -> tuple[str, str]:
    async def handler(
        hass: HomeAssistant, connection: Any, msg: dict[str, Any]
    ) -> None:
        raise err

    connection = MagicMock()
    await _messenger_errors(handler)(hass, connection, {"id": 7, "type": "x"})
    _, code, text = connection.send_error.call_args.args
    return code, text


@pytest.mark.parametrize(
    "err",
    [
        signal_cli.MessengerSendUnconfirmedError("Signal gateway did not answer"),
        MessengerSendUnconfirmedError("Signal was stopped"),
    ],
)
async def test_websocket_shows_the_translated_hint(
    hass: HomeAssistant, err: Exception
) -> None:
    """Every unconfirmed send reads the same, in the user's language."""
    code, text = await _ws_error(hass, err)
    assert (code, text) == ("messenger_error", UNCONFIRMED_EN)


async def test_undelivered_message_in_german(hass: HomeAssistant) -> None:
    """A refused recipient gets its own text, translated."""
    hass.config.language = "de"
    with pytest.raises(MessengerSendUnconfirmedError) as raised:
        signal_cli.sent_timestamp(
            [{"timestamp": "1", "errors": {"recipients": [{"reason": "UNREGISTERED_FAILURE"}]}}],
            group=False,
        )
    code, text = await _ws_error(hass, raised.value)
    assert (code, text) == ("messenger_error", NOT_DELIVERED_DE)
    assert "UNREGISTERED_FAILURE" not in text


async def test_other_messenger_errors_are_unchanged(hass: HomeAssistant) -> None:
    """Only unconfirmed sends change; other errors keep their text."""
    assert await _ws_error(hass, MessengerError("Unknown chat")) == (
        "messenger_error",
        "Unknown chat",
    )


async def test_upload_shows_the_translated_hint(hass: HomeAssistant) -> None:
    """Media upload: the card shows the hint instead of the gateway text."""
    view = views.ChatAssistantMessengerUploadView(hass)
    with patch.object(views, "get_runtime_data") as runtime:
        target = runtime.return_value.messenger_hub.get.return_value
        target.async_send_media = AsyncMock(
            side_effect=MessengerSendUnconfirmedError("Signal gateway connection lost: x")
        )
        response = await view.post(_upload(), "test", "chat")
    assert response.status == 400
    assert json.loads(response.body)["message"] == UNCONFIRMED_EN


@pytest.mark.parametrize("path", ["strings.json", "translations/en.json", "translations/de.json"])
def test_both_texts_exist_everywhere(path: str) -> None:
    """Both keys are in the source strings and in each translation."""
    root = Path(__file__).parents[2] / "custom_components" / "chatassistant"
    exceptions = json.loads((root / path).read_text(encoding="utf-8"))["exceptions"]
    for key in ("messenger_send_unconfirmed", "messenger_send_not_delivered"):
        assert exceptions[key]["message"]
