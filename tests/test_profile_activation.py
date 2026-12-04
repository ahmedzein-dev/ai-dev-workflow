"""Profile activation is explicit and bound to reviewed inputs."""
import json
from pathlib import Path

from helpers import WorkflowTestCase
from aidw.core.profile_activation import confirmed_profiles
from aidw.errors import WorkflowError


class ActivationTest(WorkflowTestCase):
    def setUp(self):
        super().setUp()
        self.init()
        self.cfg = self.repo / ".ai-dev-workflow/config.json"

    def review(self, *args):
        return json.loads(self.wf("profiles", *args))

    def activate(self, review, expect=0):
        args = [part for row in review["selection"] for part in ("--profile", row["id"])]
        return self.wf("profiles", *args, "--confirm", review["confirmation"], expect=expect)

    def project_profile(self, ident, applicability):
        source = Path(__file__).resolve().parents[1] / (
            "skills/ai-dev-workflow/scripts/aidw/profiles/bundled/generic/profile.json")
        data = json.loads(source.read_bytes())
        data.update(id=ident, applicability=applicability, guides=[])
        manifest = self.repo / ".ai-dev-workflow/profiles" / ident / "profile.json"
        manifest.parent.mkdir(parents=True, exist_ok=True)
        manifest.write_text(json.dumps(data), encoding="utf-8")
        return manifest

    def test_fallback_preview_and_explicit_confirmation(self):
        before = self.cfg.read_bytes()
        review = self.review()
        self.assertEqual(["generic"], review["suggested"])
        self.assertEqual(before, self.cfg.read_bytes())
        self.assertEqual((), confirmed_profiles(self.repo.resolve()))
        self.activate(review)
        after = json.loads(self.cfg.read_bytes())
        self.assertEqual(json.loads(before)["checks"], after["checks"])
        self.assertEqual(review["selection"], after["engineering_profiles"])
        self.assertEqual(review["confirmation"], after["engineering_profile_confirmation"])
        self.assertEqual("generic", confirmed_profiles(self.repo.resolve())[0].id)

    def test_mixed_matches_selection_and_stale_manifests(self):
        self.write("web/package.json", '{"name":"web"}')
        self.write("tool/pyproject.toml", "[project]\nname = 'tool'\n")
        p = self.project_profile("frontend", [{"kind": "path", "value": "web/*"}])
        self.project_profile("tooling", [{"kind": "path", "value": "tool/*"}])
        self.assertEqual(["frontend", "tooling"], self.review()["suggested"])
        review = self.review("--profile", "frontend")
        self.write("web/package.json", '{"name":"web","version":"2.0.0"}')
        self.assertIn("changed", self.activate(review, expect=1))
        self.activate(self.review("--profile", "frontend"))
        self.assertEqual(["frontend"], [r.id for r in confirmed_profiles(self.repo.resolve())])
        p.write_bytes(p.read_bytes() + b"\n")
        with self.assertRaisesRegex(WorkflowError, "Review profiles again"):
            confirmed_profiles(self.repo.resolve())
        self.assertEqual("review required", self.review()["current_status"])

    def test_configuration_revision_changes_before_confirmation(self):
        review = self.review()
        self.wf("init", "--update", "--standards", "AGENTS.md")
        after = self.cfg.read_bytes()
        self.assertIn("changed", self.activate(review, expect=1))
        self.assertEqual(after, self.cfg.read_bytes())

    def test_effective_generic_override_requires_explicit_confirmation(self):
        manifest = self.project_profile("generic", [])
        review = self.review()
        self.assertEqual([("generic", "project")], [(r["id"], r["origin"]) for r in review["selection"]])
        self.activate(review)
        manifest.write_text("invalid", encoding="utf-8")
        review = self.review()
        self.assertFalse(review["suggested"])
        self.assertTrue(review["issues"])
        self.assertIn("fallback is unavailable", review["fallback_reason"])
        self.assertEqual("review required", review["current_status"])
