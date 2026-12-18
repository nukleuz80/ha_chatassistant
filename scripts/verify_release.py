"""Verify that a ChatAssistant release tag, card version, and ZIP match the same commit."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import zipfile

MANIFEST_REL = "custom_components/chatassistant/manifest.json"
CARD_JS_REL = "custom_components/chatassistant/cards/chatassistant-card.js"
CARDS_DIR_REL = "custom_components/chatassistant/cards"
_TAG_RE = re.compile(r"^v(\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?)$")
_CA_VERSION_RE = re.compile(r"""CA_VERSION\s*=\s*['"]([^'"]+)['"]""")


class ReleaseVerificationError(Exception):
    """Raised when a release tag, version, or ZIP asset does not match."""


def _expected_version_from_tag(tag: str) -> str:
    match = _TAG_RE.match(tag.strip())
    if not match:
        raise ReleaseVerificationError(
            f"Invalid release tag '{tag}': expected format 'vX.Y.Z', "
            "'vX.Y.Z-beta.N' or 'vX.Y.Z-rc.N'."
        )
    return match.group(1)


def _git_list_files(repo_root: Path, ref: str, prefix: str) -> list[str]:
    out = subprocess.check_output(
        ["git", "-C", str(repo_root), "ls-tree", "-r", "--name-only", ref, "--", prefix],
        text=True,
    )
    return sorted(line.strip() for line in out.splitlines() if line.strip())


def _git_read_bytes(repo_root: Path, ref: str, rel_path: str) -> bytes:
    try:
        return subprocess.check_output(
            ["git", "-C", str(repo_root), "show", f"{ref}:{rel_path}"],
            stderr=subprocess.PIPE,
        )
    except subprocess.CalledProcessError as err:
        raise ReleaseVerificationError(
            f"Missing '{rel_path}' at git ref '{ref}'."
        ) from err


def _load_expected_files(
    repo_root: Path, ref: str | None
) -> tuple[bytes, dict[str, bytes]]:
    """Load expected manifest bytes and card file bytes from git ref or working tree."""
    if ref:
        manifest_bytes = _git_read_bytes(repo_root, ref, MANIFEST_REL)
        card_paths = _git_list_files(repo_root, ref, CARDS_DIR_REL)
        cards: dict[str, bytes] = {}
        for rel in card_paths:
            if "/__pycache__/" in rel or rel.endswith(".pyc"):
                continue
            zip_rel = rel.removeprefix("custom_components/chatassistant/")
            cards[zip_rel] = _git_read_bytes(repo_root, ref, rel)
        return manifest_bytes, cards

    manifest_path = repo_root / MANIFEST_REL
    if not manifest_path.is_file():
        raise ReleaseVerificationError(f"Missing '{MANIFEST_REL}' in '{repo_root}'.")
    manifest_bytes = manifest_path.read_bytes()

    cards_dir = repo_root / CARDS_DIR_REL
    if not cards_dir.is_dir():
        raise ReleaseVerificationError(f"Missing '{CARDS_DIR_REL}' in '{repo_root}'.")
    cards = {}
    for path in sorted(cards_dir.rglob("*")):
        if not path.is_file():
            continue
        if "__pycache__" in path.parts or path.suffix == ".pyc":
            continue
        zip_rel = path.relative_to(repo_root / "custom_components/chatassistant").as_posix()
        cards[zip_rel] = path.read_bytes()
    return manifest_bytes, cards


def verify_release(
    repo_root: Path,
    tag: str,
    zip_path: Path,
    *,
    ref: str | None = None,
) -> None:
    """Validate tag, manifest.json, CA_VERSION, and chatassistant.zip contents.

    Raises ReleaseVerificationError on the first concrete mismatch.
    """
    expected_version = _expected_version_from_tag(tag)
    manifest_bytes, expected_cards = _load_expected_files(repo_root, ref)

    try:
        manifest_data = json.loads(manifest_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as err:
        raise ReleaseVerificationError(f"Invalid JSON in '{MANIFEST_REL}': {err}") from err

    manifest_version = str(manifest_data.get("version") or "")
    if manifest_version != expected_version:
        raise ReleaseVerificationError(
            f"Version mismatch: tag '{tag}' expects '{expected_version}', "
            f"but '{MANIFEST_REL}' has '{manifest_version}'."
        )

    card_bytes = expected_cards.get("cards/chatassistant-card.js")
    if card_bytes is None:
        raise ReleaseVerificationError(f"Missing '{CARD_JS_REL}' in source.")

    card_text = card_bytes.decode("utf-8", errors="replace")
    ca_match = _CA_VERSION_RE.search(card_text)
    if not ca_match:
        raise ReleaseVerificationError(
            f"Version mismatch: CA_VERSION not found in '{CARD_JS_REL}'."
        )
    ca_version = ca_match.group(1)
    if ca_version != expected_version:
        raise ReleaseVerificationError(
            f"Version mismatch: tag '{tag}' expects '{expected_version}', "
            f"but CA_VERSION in '{CARD_JS_REL}' is '{ca_version}'."
        )

    if not zip_path.is_file():
        raise ReleaseVerificationError(f"ZIP mismatch: archive '{zip_path}' does not exist.")

    with zipfile.ZipFile(zip_path, "r") as zf:
        names = set(zf.namelist())
        if "manifest.json" not in names:
            raise ReleaseVerificationError(
                f"ZIP mismatch: missing 'manifest.json' in '{zip_path.name}'."
            )
        if zf.read("manifest.json") != manifest_bytes:
            raise ReleaseVerificationError(
                f"ZIP mismatch: 'manifest.json' in '{zip_path.name}' differs from "
                f"{ref or 'repository'}."
            )

        zip_cards = {n for n in names if n.startswith("cards/") and not n.endswith("/")}
        for expected_rel in sorted(expected_cards):
            if expected_rel not in zip_cards:
                raise ReleaseVerificationError(
                    f"ZIP mismatch: missing '{expected_rel}' in '{zip_path.name}'."
                )
            if zf.read(expected_rel) != expected_cards[expected_rel]:
                raise ReleaseVerificationError(
                    f"ZIP mismatch: '{expected_rel}' in '{zip_path.name}' differs from "
                    f"{ref or 'repository'} (stale or mismatched archive)."
                )

        extra_cards = sorted(zip_cards - set(expected_cards))
        if extra_cards:
            raise ReleaseVerificationError(
                f"ZIP mismatch: unexpected card file '{extra_cards[0]}' in '{zip_path.name}'."
            )


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for local and CI release verification."""
    parser = argparse.ArgumentParser(
        description="Verify ChatAssistant release tag, card version, and ZIP contents."
    )
    parser.add_argument("--tag", required=True, help="Release tag (e.g. v2.65.12)")
    parser.add_argument("--zip", required=True, type=Path, help="Path to chatassistant.zip")
    parser.add_argument("--repo", default=".", type=Path, help="Repository root path")
    parser.add_argument(
        "--ref",
        default=None,
        help="Optional git ref (e.g. tag name) to compare ZIP against instead of working tree",
    )
    args = parser.parse_args(argv)
    try:
        verify_release(args.repo.resolve(), args.tag, args.zip.resolve(), ref=args.ref)
    except ReleaseVerificationError as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 1
    print(
        f"OK: tag '{args.tag}', manifest.json, CA_VERSION, and '{args.zip.name}' match."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
