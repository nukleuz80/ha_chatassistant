"""Signal's /v2/send answers with a list of results (signal-cli-rest-api 0.102)."""

from __future__ import annotations

import logging
import time
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from test_messenger_signal import UUID_BOB, _make_module, _signal_sync_sent

from custom_components.chatassistant.messenger import signal_cli
from custom_components.chatassistant.messenger.base import MessengerError
from custom_components.chatassistant.messenger.signal_cli import sent_timestamp


def test_list_answer_gives_the_real_timestamp() -> None:
    """HTTP 201 carries a list with string timestamps."""
    assert sent_timestamp([{"timestamp": "1700000000000"}], group=False) == 1700000000000


def test_old_object_answer_still_works() -> None:
    """Older gateways answered with one object."""
    assert sent_timestamp({"timestamp": 1700000000001}, group=False) == 1700000000001


@pytest.mark.parametrize(
    "answer",
    [
        None,
        [],
        [None, "x"],
        [{"timestamp": "bad"}],
        {"other": 1},
        [{"timestamp": "0"}],
        [{"timestamp": 0}],
        [{"timestamp": -5}],
        [{"timestamp": True}],
        [{"timestamp": 1.5}],
        [{"timestamp": "-5"}],
        [{"timestamp": 10**15}],
    ],
)
def test_missing_timestamp_falls_back_to_now(answer: object) -> None:
    """Without a usable timestamp the local time is used, as before."""
    with patch.object(signal_cli, "_last_fallback", [0]), patch(
        "custom_components.chatassistant.messenger.signal_cli.time.time",
        return_value=1700000000.5,
    ):
        assert sent_timestamp(answer, group=False) == 1700000000500


def test_failed_recipient_of_a_direct_message_raises() -> None:
    """A message that reached nobody is not shown as sent."""
    answer = [
        {
            "timestamp": "1700000000000",
            "errors": {"recipients": [{"uuid": "x", "reason": "UNREGISTERED_FAILURE"}]},
        }
    ]
    with pytest.raises(MessengerError, match="UNREGISTERED_FAILURE"):
        sent_timestamp(answer, group=False)


def test_failed_group_members_are_logged(caplog: pytest.LogCaptureFixture) -> None:
    """Others in the group got the message: keep it and log who did not."""
    answer = [
        {
            "timestamp": "1700000000002",
            "errors": {
                "recipients": [
                    {"uuid": "a", "reason": "NETWORK_FAILURE"},
                    {"uuid": "b"},
                    "broken",
                ]
            },
        }
    ]
    with caplog.at_level(logging.WARNING):
        assert sent_timestamp(answer, group=True) == 1700000000002
    assert "2 members (NETWORK_FAILURE, UNKNOWN)" in caplog.text


def test_unknown_reasons_are_not_passed_on(caplog: pytest.LogCaptureFixture) -> None:
    """Only signal-cli's own codes reach the log or the error message."""
    odd = {"reason": "see https://gateway.invalid/x\nline"}
    with pytest.raises(MessengerError) as err:
        sent_timestamp([{"errors": {"recipients": [odd]}}], group=False)
    assert "gateway.invalid" not in str(err.value)
    assert "UNKNOWN" in str(err.value)
    with caplog.at_level(logging.WARNING):
        sent_timestamp([{"errors": {"recipients": [odd]}}], group=True)
    assert "gateway.invalid" not in caplog.text


@pytest.mark.parametrize("answer", ["<html>login</html>", 5])
def test_other_answers_are_no_proof(answer: object) -> None:
    """A proxy page is not a sent message."""
    with pytest.raises(MessengerError):
        sent_timestamp(answer, group=False)


async def test_late_answer_after_stop_changes_nothing() -> None:
    """A reloaded module owns the history: the old one neither saves nor emits."""
    mod, hub = _make_module()
    chat_id = f"u:{UUID_BOB}"
    stamp = int(time.time() * 1000)
    mod._client.request = AsyncMock(return_value=None)
    await _signal_sync_sent(mod, destinationUuid=UUID_BOB, timestamp=stamp, message="Hi")
    count = len(mod._chats[chat_id]["messages"])
    mod._save.reset_mock()  # type: ignore[attr-defined]
    hub.reset_mock()

    async def stop_meanwhile(*_args: Any, **_kwargs: Any) -> list[dict[str, str]]:
        mod._stopping = True
        return [{"timestamp": str(stamp + 100)}]

    mod.status = "connected"
    mod._client.request = AsyncMock(side_effect=stop_meanwhile)
    with pytest.raises(MessengerError):
        await mod.async_edit_message(chat_id, str(stamp), "Changed")
    with pytest.raises(MessengerError):
        await mod.async_send_text(chat_id, "Late")
    assert mod._chats[chat_id]["messages"][-1]["text"] == "Hi"
    assert len(mod._chats[chat_id]["messages"]) == count
    mod._save.assert_not_called()  # type: ignore[attr-defined]
    hub.emit.assert_not_called()
    hub.emit_edit.assert_not_called()


def test_stopped_module_does_not_save() -> None:
    """The delayed save of a stopped module would overwrite the new one."""
    mod, _ = _make_module()
    del mod._save
    mod._store = MagicMock()
    mod._stopping = True
    mod._save()
    mod._store.async_delay_save.assert_not_called()
