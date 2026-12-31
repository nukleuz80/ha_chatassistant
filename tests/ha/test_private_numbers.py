"""Phone numbers of strangers never reach attributes every user can read."""

from __future__ import annotations

import pytest

from custom_components.chatassistant.sensor import _caller_name
from custom_components.chatassistant.session_manager import _PHONE_NUMBER

BOOK = {"+4930111": "Oma"}


def _record(caller: str, name: str) -> dict[str, object]:
    return {"caller": caller, "participants": [{"id": caller, "name": name}]}


@pytest.mark.parametrize(
    ("caller", "name", "expected"),
    [
        ("tel:+4930111", "Oma", "Oma"),
        ("tel:+4930222", "+4930222", None),
        # A name sent by the network is not one from the phone book
        ("tel:+4930222", "Fremd +4930222", None),
        ("tel:unbekannt", "Unbekannt", None),
        ("station_a", "Flur", "Flur"),
    ],
)
def test_last_caller(caller: str, name: str, expected: str | None) -> None:
    lookup = lambda number: BOOK.get(number, "")
    assert _caller_name(_record(caller, name), lookup) == expected


def test_numbers_are_recognised_for_the_summary() -> None:
    for number in ("+49 30 222", "030/222-33", "**610", "(030) 222.333"):
        assert _PHONE_NUMBER.fullmatch(number), number
    for name in ("Flur", "Oma 2", "Besucher", "Echo-Test"):
        assert not _PHONE_NUMBER.fullmatch(name), name
