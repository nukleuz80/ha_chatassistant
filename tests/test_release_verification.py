"""Unit tests for release tag, CA_VERSION, and chatassistant.zip verification."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from verify_release import ReleaseVerificationError, main as verify_main, verify_release


def _make_synthetic_repo(
    root: Path,
    *,
    manifest_version: str,
    card_version: str,
    card_body: str = "// card body v1\n",
    extra_card: tuple[str, str] | None = ("xplora-chat.js", "// xplora\n"),
) -> Path:
    base = root / "custom_components" / "chatassistant"
    cards = base / "cards"
    cards.mkdir(parents=True, exist_ok=True)
    (base / "manifest.json").write_text(
        json.dumps({"domain": "chatassistant", "version": manifest_version}, indent=2),
        encoding="utf-8",
        newline="\n",
    )
    (cards / "chatassistant-card.js").write_text(
        f"const CA_VERSION = '{card_version}';\n{card_body}",
        encoding="utf-8",
        newline="\n",
    )
    if extra_card is not None:
        (cards / extra_card[0]).write_text(extra_card[1], encoding="utf-8", newline="\n")
    return base


def _build_zip(integration_dir: Path, zip_path: Path) -> None:
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(integration_dir.rglob("*")):
            if path.is_file():
                zf.write(path, path.relative_to(integration_dir).as_posix())


class ReleaseVerificationTests(unittest.TestCase):
    """Test valid, mismatched, and stale-ZIP release scenarios."""

    def test_valid_stable_release(self) -> None:
        """Valid stable tag matches manifest, CA_VERSION, and ZIP."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            integ = _make_synthetic_repo(
                root, manifest_version="2.65.12", card_version="2.65.12"
            )
            zip_path = root / "chatassistant.zip"
            _build_zip(integ, zip_path)

            verify_release(root, "v2.65.12", zip_path)
            self.assertEqual(
                verify_main(["--tag", "v2.65.12", "--zip", str(zip_path), "--repo", str(root)]),
                0,
            )

    def test_valid_prerelease(self) -> None:
        """Beta and RC tags match manifest, CA_VERSION, and ZIP."""
        for version in ("2.65.9-beta.10", "3.0.0-rc.1"):
            with self.subTest(version=version), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                integ = _make_synthetic_repo(
                    root, manifest_version=version, card_version=version
                )
                zip_path = root / "chatassistant.zip"
                _build_zip(integ, zip_path)

                verify_release(root, f"v{version}", zip_path)

    def test_version_mismatch_manifest_or_card(self) -> None:
        """Mismatched manifest version or CA_VERSION fails with concrete error."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            integ = _make_synthetic_repo(
                root, manifest_version="2.65.11", card_version="2.65.12"
            )
            zip_path = root / "chatassistant.zip"
            _build_zip(integ, zip_path)

            with self.assertRaises(ReleaseVerificationError) as ctx:
                verify_release(root, "v2.65.12", zip_path)
            self.assertIn("manifest.json", str(ctx.exception))

            # Now manifest matches tag, but CA_VERSION is wrong
            integ2 = _make_synthetic_repo(
                root / "case2", manifest_version="2.65.12", card_version="2.65.11"
            )
            zip2 = root / "case2.zip"
            _build_zip(integ2, zip2)

            with self.assertRaises(ReleaseVerificationError) as ctx2:
                verify_release(root / "case2", "v2.65.12", zip2)
            self.assertIn("CA_VERSION", str(ctx2.exception))

    def test_stale_zip_with_identical_version(self) -> None:
        """Stale ZIP built from different card content with same version fails."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old_integ = _make_synthetic_repo(
                root / "old",
                manifest_version="2.65.12",
                card_version="2.65.12",
                card_body="// old code\n",
            )
            stale_zip = root / "chatassistant.zip"
            _build_zip(old_integ, stale_zip)

            new_root = root / "new"
            _make_synthetic_repo(
                new_root,
                manifest_version="2.65.12",
                card_version="2.65.12",
                card_body="// newer code with same version\n",
            )

            with self.assertRaises(ReleaseVerificationError) as ctx:
                verify_release(new_root, "v2.65.12", stale_zip)
            self.assertIn("cards/chatassistant-card.js", str(ctx.exception))

    def test_git_ref_catches_dirty_zip_against_tag(self) -> None:
        """Comparing ZIP against a git tag catches files modified after tagging."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            integ = _make_synthetic_repo(
                repo, manifest_version="1.0.0", card_version="1.0.0", card_body="// tagged\n"
            )
            subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
            subprocess.run(["git", "-C", str(repo), "config", "user.email", "ci@example.com"], check=True)
            subprocess.run(["git", "-C", str(repo), "config", "user.name", "CI"], check=True)
            subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "v1.0.0"], check=True)
            subprocess.run(["git", "-C", str(repo), "tag", "v1.0.0"], check=True)

            # Mutate card file with the same version number after tagging
            (integ / "cards" / "chatassistant-card.js").write_text(
                "const CA_VERSION = '1.0.0';\n// modified after tag\n",
                encoding="utf-8",
                newline="\n",
            )
            dirty_zip = repo / "chatassistant.zip"
            _build_zip(integ, dirty_zip)

            with self.assertRaises(ReleaseVerificationError) as ctx:
                verify_release(repo, "v1.0.0", dirty_zip, ref="v1.0.0")
            self.assertIn("cards/chatassistant-card.js", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
