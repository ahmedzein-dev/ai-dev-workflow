"""Version checks use disposable source and installation copies."""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from helpers import ROOT, SKILL
import install
from aidw import __version__

CHECKER = ROOT / "tools" / "check_version_consistency.py"


class VersionConsistencyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="aidw-version-")
        self.root = Path(self.temp.name)
        self.skill = self.root / "skills" / "ai-dev-workflow"
        shutil.copytree(SKILL, self.skill, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        # The checker is exercised on a copy whose Unreleased section is empty: the repository's own
        # development branch may legitimately list unreleased changes, which the release gate refuses.
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        head, _, rest = changelog.partition("## Unreleased\n")
        _, marker, tail = rest.partition("\n## ")
        (self.root / "CHANGELOG.md").write_text(head + "## Unreleased\n" + marker + tail, encoding="utf-8")

    def tearDown(self) -> None:
        self.temp.cleanup()

    def check(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(CHECKER), "--root", str(self.root), *args],
                              capture_output=True, text=True, check=False)

    def test_development_unreleased_and_historical_heading_not_release_ready(self) -> None:
        self.assertEqual(self.check().returncode, 0)
        changelog = self.root / "CHANGELOG.md"
        original = changelog.read_text(encoding="utf-8")
        changelog.write_text(original.replace("## Unreleased\n", "## Unreleased\n\n- Pending change.\n", 1),
                             encoding="utf-8")
        self.assertIn("Unreleased changes remain", self.check("--release", "--release-version", __version__).stderr)
        self.assertIn("--release-version", self.check("--release").stderr)
        changelog.write_text(original, encoding="utf-8")
        self.assertEqual(self.check("--release", "--release-version", __version__).returncode, 0)
        self.assertIn("disagrees", self.check("--release", "--release-version", "1.0.1").stderr)

    def test_metadata_mismatch_is_named_and_non_writing(self) -> None:
        path = self.skill / "SKILL.md"
        changed = path.read_text(encoding="utf-8").replace(f'version: "{__version__}"', 'version: "1.0.9"', 1)
        path.write_text(changed, encoding="utf-8")
        result = self.check()
        self.assertEqual(result.returncode, 1)
        self.assertIn("SKILL.md metadata", result.stderr)
        self.assertEqual(path.read_text(encoding="utf-8"), changed)

    def test_malformed_version_is_not_echoed(self) -> None:
        path = self.skill / "scripts" / "aidw" / "__init__.py"
        path.write_text('__version__ = "secret\nvalue"\n', encoding="utf-8")
        result = self.check()
        self.assertEqual(result.returncode, 1)
        self.assertIn("aidw.__version__", result.stderr)
        self.assertNotIn("secret", result.stderr)

    def test_release_heading_missing_and_duplicate(self) -> None:
        path = self.root / "CHANGELOG.md"
        original = path.read_text(encoding="utf-8")
        path.write_text("# Changelog\n\n## Unreleased\n", encoding="utf-8")
        self.assertEqual(self.check().returncode, 0)
        self.assertIn("release heading", self.check("--release", "--release-version", __version__).stderr)
        path.write_text(original + f"\n## {__version__}\n", encoding="utf-8")
        self.assertIn("release heading", self.check("--release", "--release-version", __version__).stderr)

    def test_installed_manifest_drift(self) -> None:
        installed = self.root / "installed"
        install.copy_skill(self.skill, installed, False)
        self.assertEqual(self.check("--installed", str(installed)).returncode, 0)
        manifest = installed / ".aidw-install.json"
        manifest.write_text('{"skill":"ai-dev-workflow","version":"1.0.9","mode":"copy","files":{}}',
                            encoding="utf-8")
        result = self.check("--installed", str(installed))
        self.assertEqual(result.returncode, 1)
        self.assertIn(".aidw-install.json", result.stderr)


if __name__ == "__main__":
    unittest.main()
