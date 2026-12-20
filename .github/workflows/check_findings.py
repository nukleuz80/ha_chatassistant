from __future__ import annotations

from collections import Counter
from collections.abc import Iterator
import hashlib
import json
from pathlib import Path
import sys
from urllib.parse import unquote, urlparse


def fingerprint(rule: str, path: str, start: int, end: int) -> str:
    """Match the reported source, independent of line shifts and indentation."""
    source = Path(path).read_text(encoding="utf-8").splitlines()
    if not 1 <= start <= end <= len(source):
        raise ValueError(f"Invalid source range for {rule} in {path}")
    snippet = "\n".join(line.strip() for line in source[start - 1 : end])
    digest = hashlib.sha256(snippet.encode()).hexdigest()[:20]
    return f"{rule} {path} {digest}"


def findings(report: Path) -> Iterator[tuple[str, str, int, int]]:
    data = json.loads(report.read_text(encoding="utf-8"))
    if report.suffix == ".json":
        if data["errors"] or not data["metrics"]["_totals"]["loc"]:
            raise ValueError("Bandit scan incomplete")
        for item in data["results"]:
            lines = item["line_range"] or [item["line_number"]]
            yield item["test_id"], item["filename"], min(lines), max(lines)
        return

    if not data["runs"]:
        raise ValueError("Missing CodeQL run")
    for run in data["runs"]:
        for item in run["results"]:
            location = item["locations"][0]["physicalLocation"]
            path = Path(unquote(urlparse(location["artifactLocation"]["uri"]).path))
            region = location["region"]
            start = region["startLine"]
            yield (
                item["ruleId"],
                str(path.resolve().relative_to(Path.cwd())),
                start,
                region.get("endLine", start),
            )


def main(
    reports: list[str],
    baseline: Path,
) -> int:
    allowed = Counter(
        line.split(" # ", 1)[0]
        for line in baseline.read_text(encoding="utf-8").splitlines()
        if line and not line.startswith("#")
    )
    new = known = 0
    for report in reports:
        for rule, path, start, end in findings(Path(report)):
            key = fingerprint(rule, path, start, end)
            if allowed[key]:
                allowed[key] -= 1
                known += 1
            else:
                print(f"{key} # L{start}")
                new += 1
    print(f"{known} bekannte Befunde, {new} neue Befunde")
    return int(bool(new) or not reports)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], Path(__file__).with_name("security-baseline.txt")))
