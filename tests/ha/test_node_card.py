"""Run the Node tests of the card with the Home Assistant tests (D1b, 06.12.2026)."""
from __future__ import annotations

from pathlib import Path
import shutil
import subprocess

import pytest

TESTS = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    "script", sorted(p.name for p in TESTS.glob("test_*.js")), ids=str
)
def test_node_card_script(script: str) -> None:
    """Each tests/test_*.js passes under node --test."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node not installed")
    result = subprocess.run(
        [node, "--test", str(TESTS / script)],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert result.returncode == 0, result.stdout[-3000:] + result.stderr[-2000:]
