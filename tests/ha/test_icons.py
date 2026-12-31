"""Every icon named in the integration must exist in the bundled icon set."""

from __future__ import annotations

import json
from pathlib import Path
import re

import hass_frontend

SOURCE = Path(__file__).parents[2] / "custom_components" / "chatassistant"
# Drawn as nothing on purpose.
BLANK = {"blank"}


def test_icons_exist() -> None:
    """A removed icon leaves an empty gap, for example a tab without a symbol."""
    known: set[str] = set()
    for file in (Path(hass_frontend.where()) / "static" / "mdi").glob("*.json"):
        if isinstance(data := json.loads(file.read_text("utf-8")), dict):
            known |= data.keys()
    assert len(known) > 5000
    used = {
        name
        for pattern in ("*.py", "*.js", "*.mjs", "*.json")
        for file in SOURCE.rglob(pattern)
        for name in re.findall(r"\bmdi:([a-z0-9-]*[a-z0-9])(?![-$a-z0-9])", file.read_text("utf-8"))
    }
    assert used
    assert not used - known - BLANK
