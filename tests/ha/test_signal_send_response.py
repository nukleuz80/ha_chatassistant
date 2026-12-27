"""Signal's /v2/send answers with a list of results (signal-cli-rest-api 0.102)."""

from __future__ import annotations

import logging
from unittest.mock import patch

import pytest

from custom_components.chatassistant.messenger.base import MessengerError
from custom_components.chatassistant.messenger.signal_cli import sent_timestamp


def test_list_answer_gives_the_real_timestamp() -> None:
    """HTTP 201 carries a list with string timestamps."""
    assert sent_timestamp([{"timestamp": "1700000000000"}], group=False) == 1700000000000


def test_old_object_answer_still_works() -> None:
    """Older gateways answered with one object."""
    assert sent_timestamp({"timestamp": 1700000000001}, group=False) == 1700000000001


@pytest.mark.parametrize(
    "answer", [None, [], [None, "x"], [{"timestamp": "bad"}], {"other": 1}]
)
def test_missing_timestamp_falls_back_to_now(answer: object) -> None:
    """Without a usable timestamp the local time is used, as before."""
    with patch(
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
    assert "2 members (NETWORK_FAILURE, unknown)" in caplog.text
