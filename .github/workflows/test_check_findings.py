from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from check_findings import fingerprint, main


class FindingsTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = TemporaryDirectory(dir=".")
        self.addCleanup(directory.cleanup)
        root = Path(directory.name).resolve().relative_to(Path.cwd())
        self.source = root / "example.py"
        self.source.write_text("assert value\n", encoding="utf-8")
        self.baseline = root / "baseline.txt"
        key = fingerprint("B101", str(self.source), 1, 1)
        self.baseline.write_text(f"{key} # L1 fixture\n", encoding="utf-8")
        self.item = {"test_id": "B101", "filename": str(self.source), "line_range": [2]}

    def check(self, data: dict, suffix: str = ".json") -> int:
        report = self.source.with_suffix(suffix)
        report.write_text(json.dumps(data), encoding="utf-8")
        return main([str(report)], self.baseline)

    def test_shift_duplicate_and_changed_source(self) -> None:
        self.source.write_text("\nassert value\nassert value\n", encoding="utf-8")
        data = {
            "metrics": {"_totals": {"loc": 2}},
            "errors": [],
            "results": [self.item],
        }
        self.assertEqual(self.check(data), 0)
        duplicate = dict(self.item, line_range=[3])
        self.assertEqual(self.check(dict(data, results=[self.item, duplicate])), 1)
        self.source.write_text("\nassert other\n", encoding="utf-8")
        self.assertEqual(self.check(data), 1)

    def test_incomplete_scans(self) -> None:
        with self.assertRaises(ValueError):
            self.check({"errors": ["parse failure"], "results": []})
        with self.assertRaises(ValueError):
            self.check({"runs": []}, ".sarif")

    def test_new_codeql_rule_at_known_location(self) -> None:
        location = {
            "artifactLocation": {"uri": str(self.source)},
            "region": {"startLine": 1},
        }
        item = {"ruleId": "py/example", "locations": [{"physicalLocation": location}]}
        self.assertEqual(self.check({"runs": [{"results": [item]}]}, ".sarif"), 1)
        self.assertEqual(self.check({"runs": [{"results": []}]}, ".sarif"), 0)


if __name__ == "__main__":
    unittest.main()
