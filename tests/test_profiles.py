"""Profile input validation, precedence and bounded, read-only inspection."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import helpers  # noqa: F401
from aidw import profiles


class ProfileRegistryTest(unittest.TestCase):
    def setUp(self):
        storage = tempfile.TemporaryDirectory()
        self.addCleanup(storage.cleanup)
        self.root = Path(storage.name).resolve()
        self.package = self.root / "package"
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.package.mkdir()
        for target in (self.package / "bundled", self.repo / ".ai-dev-workflow/profiles"):
            target.mkdir(parents=True)
        mock = patch.object(profiles, "PACKAGE", self.package)
        mock.start()
        self.addCleanup(mock.stop)

    def write(self, location="bundled", ident="service", **changes):
        parent = self.package / location if location == "bundled" else self.repo / ".ai-dev-workflow/profiles"
        folder = parent / ident
        folder.mkdir(exist_ok=True)
        data = dict(schema=1, id=ident, name="Services", applicability=[], topics={},
                    decision_triggers=[], minimum_depth=[], spec_suggestions=[], planning_suggestions=[],
                    diagrams=[], verification=[], failure_cases=[], guides=[])
        data.update(changes)
        (folder / "profile.json").write_text(json.dumps(data), encoding="utf-8")
        return folder

    def test_schema_and_duplicate_keys(self):
        root = self.write()
        self.assertEqual(1, len(profiles.inspect_profiles(self.repo).profiles))
        for value in ({"schema": True}, {"schema": 2}, {"command": "value"}, {"topics": {"Bad": {}}},
                      {"minimum_depth": [{"kind": "path", "value": "src", "level": "L4", "mandatory": True}]}):
            self.write(**value)
            self.assertEqual(1, len(profiles.inspect_profiles(self.repo).issues))
        self.write()
        path = root / "profile.json"
        path.write_text(path.read_text(encoding="utf-8").replace('"schema": 1', '"schema": 1, "schema": 1'),
                        encoding="utf-8")
        self.assertFalse(profiles.inspect_profiles(self.repo).profiles)

    def test_whole_override_and_raw_digest(self):
        self.write(verification=["bundled guidance"])
        self.write(ident="aardvark")
        local = self.write("project", guides=["guide.md"])
        guide = local / "guide.md"
        guide.write_bytes(b"Reference text.\n")
        report = profiles.inspect_profiles(self.repo)
        self.assertEqual(["aardvark", "service"], [entry.id for entry in report.profiles])
        entry = report.profiles[-1]
        self.assertEqual(("project", []), (entry.origin, entry.data["verification"]))
        self.assertEqual(report, profiles.inspect_profiles(self.repo))
        guide.write_bytes(b"Reference text.\r\n")
        self.assertNotEqual(entry.digest, profiles.inspect_profiles(self.repo).profiles[-1].digest)
        guide.unlink()
        report = profiles.inspect_profiles(self.repo)
        self.assertEqual(["aardvark"], [entry.id for entry in report.profiles])
        self.assertEqual(("service", "project"), (report.issues[0].id, report.issues[0].origin))

    def test_rejects_unsafe_or_invalid_guides(self):
        self.write(guides=["../outside.md"])
        self.assertFalse(profiles.inspect_profiles(self.repo).profiles)
        folder = self.write(guides=["guide.md"])
        guide = folder / "guide.md"
        for data in (b"\xff", b"a" * (profiles.GUIDE_LIMIT + 1)):
            guide.write_bytes(data)
            self.assertFalse(profiles.inspect_profiles(self.repo).profiles)
        guide.unlink()
        outside = self.root / "outside.md"
        outside.write_text("outside", encoding="utf-8")
        try:
            guide.symlink_to(outside)
        except OSError:
            self.skipTest("symlinks unavailable")
        self.assertFalse(profiles.inspect_profiles(self.repo).profiles)

    def test_empty_registry_does_not_create_records(self):
        before = sorted(self.repo.rglob("*"))
        self.assertEqual(profiles.Registry((), ()), profiles.inspect_profiles(self.repo))
        self.assertEqual(before, sorted(self.repo.rglob("*")))

    def test_invalid_nested_duplicate(self):
        folder = self.write(topics={"scope": {"question": "What changes?", "reason": "Control scope."}})
        path = folder / "profile.json"
        path.write_text(path.read_text(encoding="utf-8").replace('"reason":', '"question":'), encoding="utf-8")
        self.assertEqual(1, len(profiles.inspect_profiles(self.repo).issues))

    def test_linked_directory_does_not_fall_back(self):
        self.write()
        external = self.root / "external"
        external.mkdir()
        local = self.repo / ".ai-dev-workflow/profiles/service"
        try:
            local.symlink_to(external, target_is_directory=True)
        except OSError:
            self.skipTest("directory symlinks unavailable")
        report = profiles.inspect_profiles(self.repo)
        self.assertFalse(report.profiles)
        self.assertEqual(("service", "project"), (report.issues[0].id, report.issues[0].origin))

    def test_bounded_reader_handles_short_reads(self):
        import os
        folder = self.write(guides=["guide.md"])
        (folder / "guide.md").write_text("Read the entire guide.", encoding="utf-8")
        original = os.read
        with patch("aidw.adapters.safe_manifest.os.read", side_effect=lambda fd, n: original(fd, min(n, 3))):
            report = profiles.inspect_profiles(self.repo)
        self.assertEqual("Read the entire guide.", report.profiles[0].guides["guide.md"])
