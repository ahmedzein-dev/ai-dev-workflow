"""Every shipped profile validates, activates for matching repositories and carries its required guidance."""
import json
import tempfile
import unittest
from pathlib import Path

from helpers import WorkflowTestCase
from aidw import api, profiles

from aidw.core import topics

BUNDLED = Path(profiles.PACKAGE) / "bundled"
SHIPPED = sorted(p.name for p in BUNDLED.iterdir() if p.is_dir())
SECTIONS = ("## Considerations", "## Trade-offs", "## Risks")


def load(ident):
    return json.loads((BUNDLED / ident / "profile.json").read_text(encoding="utf-8"))


class ShippedProfilesTest(unittest.TestCase):
    def registry(self):
        with tempfile.TemporaryDirectory() as workspace:
            return profiles.inspect_profiles(Path(workspace))

    def test_every_shipped_profile_is_valid_and_has_folder_identity(self):
        report = self.registry()
        self.assertEqual([], list(report.issues))
        self.assertEqual(SHIPPED, [p.id for p in report.profiles])
        self.assertLessEqual({"generic", "backend", "mobile", "frontend"}, set(SHIPPED))
        for profile in report.profiles:
            with self.subTest(profile=profile.id):
                self.assertEqual("shipped", profile.origin)
                self.assertEqual(profile.id, profile.data["id"])
                self.assertTrue(profile.data["guides"])
                self.assertTrue(profile.data["topics"])
                for topic, row in profile.data["topics"].items():
                    self.assertTrue(row["question"].endswith("?"), topic)
                    self.assertTrue(row["reason"].endswith("."), topic)

    def test_specialist_profiles_cover_the_profile_elements_with_declarative_content_only(self):
        for ident in SHIPPED:
            if ident == "generic":
                continue
            data = load(ident)
            with self.subTest(profile=ident):
                self.assertTrue(data["applicability"])
                for key in ("decision_triggers", "spec_suggestions", "planning_suggestions", "diagrams",
                            "verification", "failure_cases", "minimum_depth"):
                    self.assertTrue(data[key], key)
                self.assertTrue(all(not row["mandatory"] for row in data["minimum_depth"]))
                text = (BUNDLED / ident / "profile.json").read_text(encoding="utf-8")
                self.assertNotIn("```", text)
                for guide in data["guides"]:
                    body = (BUNDLED / ident / guide).read_text(encoding="utf-8")
                    for heading in SECTIONS:
                        self.assertIn(heading, body, f"{ident}/{guide}")
                    self.assertLess(len(body.encode("utf-8")), 8 * 1024)

    def test_specialist_applicability_never_matches_the_generic_profile(self):
        self.assertEqual([], load("generic")["applicability"])


class DesignProfilesTest(unittest.TestCase):
    def test_frontend_and_mobile_carry_the_design_topics_and_rules(self):
        for ident in ("frontend", "mobile"):
            data = load(ident)
            guide = (BUNDLED / ident / "guidance.md").read_text(encoding="utf-8")
            verification = " ".join(data["verification"])
            with self.subTest(profile=ident):
                self.assertLessEqual(set(topics.DESIGN_TOPICS), set(data["topics"]))
                self.assertIn("## Design work and delegated design", guide)
                for phrase in ("delegates design", "coherent, usable interface", "design system",
                               "approval boundaries"):
                    self.assertIn(phrase, guide)
                self.assertIn("## Rendered-result verification", guide)
                for phrase in ("required check recorded in TESTING", "kept apart from code tests", "Not Verified",
                               "Blocked", "before the rendered result has been checked"):
                    self.assertIn(phrase, guide)
                for phrase in ("required check recorded in TESTING", "kept apart from code tests", "Not Verified",
                               "Blocked", "before the rendered result is checked"):
                    self.assertIn(phrase, verification)
                for topic in topics.DESIGN_TOPICS:
                    self.assertIn(topic, data["topics"])

    def test_backend_does_not_carry_design_topics(self):
        self.assertFalse(set(topics.DESIGN_TOPICS) & set(load("backend")["topics"]))


class ActivationProposalTest(WorkflowTestCase):
    def propose(self, files):
        self.init()
        for rel, text in files.items():
            self.write(rel, text)
        return api.inspect_profile_selection(repo=self.repo)

    def test_backend_repository_proposes_backend(self):
        review = self.propose({"svc/go.mod": "module example.test/svc\n"})
        self.assertEqual(["backend"], review["suggested"])

    def test_backend_folder_proposes_backend(self):
        review = self.propose({"backend/pyproject.toml": "[project]\nname='b'\n"})
        self.assertEqual(["backend"], review["suggested"])

    def test_confirming_the_backend_profile_selects_shipped_content(self):
        review = self.propose({"svc/go.mod": "module example.test/svc\n"})
        api.confirm_profile_selection(repo=self.repo, ids=["backend"], confirmation=review["confirmation"],
                                      agent="codex")
        self.assertEqual("backend", json.loads((self.repo / ".ai-dev-workflow/config.json").read_text())
                         ["engineering_profiles"][0]["id"])

    def test_flutter_repository_proposes_mobile_only(self):
        review = self.propose({"app/pubspec.yaml": "name: app\ndependencies:\n  flutter:\n    sdk: flutter\n",
                               "app/android/build.gradle": "// gradle\n"})
        self.assertEqual(["mobile"], review["suggested"])

    def test_react_repository_proposes_frontend_only(self):
        review = self.propose({"web/package.json": '{"dependencies": {"react": "18.0.0"}}'})
        self.assertEqual(["frontend"], review["suggested"])

    def test_mixed_components_propose_each_profile_and_merge_topics_after_confirmation(self):
        review = self.propose({"svc/go.mod": "module example.test/svc\n",
                               "web/package.json": '{"dependencies": {"react": "18.0.0"}}',
                               "app/pubspec.yaml": "name: app\ndependencies:\n  flutter:\n    sdk: flutter\n"})
        self.assertEqual(["backend", "frontend", "mobile"], review["suggested"])
        api.confirm_profile_selection(repo=self.repo, ids=review["suggested"], confirmation=review["confirmation"],
                                      agent="codex")
        self.new_task()
        report = json.loads(self.wf("topics", "favorites", "--json"))
        rows = {row["id"]: row for row in report["topics"]}
        self.assertEqual(["backend", "frontend", "mobile"], [p["id"] for p in report["profiles"]])
        self.assertEqual(["frontend", "mobile"], rows["localization"]["profiles"])
        self.assertEqual(["frontend", "mobile"], rows["accessibility"]["profiles"])
        self.assertEqual(["backend"], rows["api-contract"]["profiles"])
        self.assertTrue(report["ui_work"]["active"])
        self.assertEqual(5, len(report["advisories"]))
        self.assertTrue(set(load("backend")["topics"]) <= set(rows))
        self.assertTrue(set(load("mobile")["topics"]) <= set(rows))
        self.assertTrue(set(load("frontend")["topics"]) <= set(rows))

    def test_unrelated_repository_still_falls_back_to_generic(self):
        review = self.propose({"tool/pyproject.toml": "[project]\nname='t'\n"})
        self.assertEqual(["generic"], review["suggested"])


class GenericContextTopicsTest(WorkflowTestCase):
    BUSINESS = ("problem", "users", "business-rules", "goals-metrics", "mvp-scope", "failure-impact")
    TECHNICAL = ("existing-system", "architecture", "team", "technologies", "integrations", "data", "environment",
                 "scale", "security-legal", "budget")

    def test_generic_profile_keeps_its_topics_and_adds_business_and_technical_context(self):
        topics_ = load("generic")["topics"]
        self.assertLessEqual({"purpose", "impact", "contracts", "behavior", "quality", "verification"}, set(topics_))
        for topic in self.BUSINESS + self.TECHNICAL:
            with self.subTest(topic=topic):
                self.assertTrue(topics_[topic]["question"].endswith("?"))
                self.assertTrue(topics_[topic]["reason"])
        self.assertIn("## Business and technical context", (BUNDLED / "generic/guidance.md").read_text("utf-8"))

    def test_topics_report_and_profiles_show_the_context_topics(self):
        self.init()
        self.new_task()
        rows = {r["id"]: r for r in json.loads(self.wf("topics", "favorites", "--json"))["topics"]}
        for topic in self.BUSINESS + self.TECHNICAL:
            self.assertEqual(["generic"], rows[topic]["profiles"])
        self.assertIn("problem [unrecorded]", self.wf("topics", "favorites"))

    def test_deep_discovery_proposes_the_context_topics_and_quick_proposes_none(self):
        self.init()
        self.new_task()
        self.wf("depth", "favorites", "--experience", "deep", "--reason", "Owner asked for depth",
                "--expect-revision", api.depth_status(repo=self.repo, task="favorites")["revision"])
        found = json.loads(self.wf("questions", "discover", "--task", "favorites"))
        keys = {row["key"] for row in found["proposals"]}
        self.assertLessEqual(set(self.BUSINESS + self.TECHNICAL), keys)
        self.wf("depth", "favorites", "--experience", "quick", "--reason", "Owner changed their mind",
                "--expect-revision", api.depth_status(repo=self.repo, task="favorites")["revision"])
        self.assertEqual([], json.loads(self.wf("questions", "discover", "--task", "favorites"))["proposals"])


class DiscoveryGuidanceTest(WorkflowTestCase):
    REFERENCE = Path(profiles.PACKAGE).parents[2] / "references/discovery-and-dependencies.md"

    def test_discovery_and_design_review_instructions_are_present(self):
        text = " ".join(self.REFERENCE.read_text(encoding="utf-8").split())
        for phrase in ("### Discovery interview", "### Design review (UI work)", "before implementation",
                       "design-<n>", "principle broken", "severity", "proposed fix", "questions unknown",
                       "only what those cannot answer", "business context", "technical context"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)

    def test_design_problems_are_recorded_as_questions_and_forwarded_to_the_designer(self):
        self.init()
        asked = json.loads(self.wf(
            "questions", "ask", "design-1", "The save button has no disabled or loading state.", "--type",
            "requirement", "--why", "Principle: visible system status. Severity: high. Fix: add disabled state.",
            "--impact", "high", "--needed-by", "SPEC_APPROVAL"))
        self.assertEqual("design-1", asked["fields"]["key"])
        message = self.wf("questions", "unknown", asked["id"], "--owner", "designer", "--option",
                          "Add states=Clear feedback, small design effort", "--recommendation", "Add both states",
                          "--revision", asked["revision"])
        self.assertIn("To: designer", message)
        self.assertIn("design-1", message)
        self.assertIn("Principle: visible system status", message)


class PartnerGuidanceTest(WorkflowTestCase):
    SKILL_DIR = Path(profiles.PACKAGE).parents[2]

    def text(self, rel):
        return " ".join((self.SKILL_DIR / rel).read_text(encoding="utf-8").split())

    def test_partner_behavior_sections_and_rules(self):
        text = self.text("references/engineering-partner.md")
        for phrase in ("## Partner behavior", "Recommendation first", "Challenge with evidence", "Expose risks",
                       "realistic alternatives", "future impact", "Avoid sycophancy", "Avoid ceremonial disagreement"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)

    def test_three_presentation_lengths_map_to_experiences_without_a_setting(self):
        text = self.text("references/engineering-partner.md")
        for row in ("| **Brief** | Quick (L0) |", "| **Standard** | Standard (L1, L2) |", "| **Deep** | Deep (L3) |"):
            self.assertIn(row, text)
        self.assertIn("not a setting, and nothing about it is stored", text)
        self.assertIn("material risks, uncertainty, and the approvals still required", text)

    def test_claim_types_verification_and_not_verified_before_rendered_rule(self):
        text = self.text("references/engineering-partner.md")
        for phrase in ("alternatives considered", "trade-offs", "claim type", "observed", "inferred", "assumed",
                       "how each claim will be verified",
                       "never presented as verified before the rendered result is checked", "Not Verified",
                       "Blocked", "kept apart from code tests"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)

    def test_skill_links_the_reference_and_the_documentation_describes_the_new_commands(self):
        skill = (self.SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("(references/engineering-partner.md)", skill)
        usage = (self.SKILL_DIR.parents[1] / "docs/usage.md").read_text(encoding="utf-8")
        for phrase in ("workflow.py topics TASK", "--topic-na ID=REASON", "topics_na", "design-<n>",
                       "Not Verified or Blocked"):
            self.assertIn(phrase, " ".join(usage.split()))
