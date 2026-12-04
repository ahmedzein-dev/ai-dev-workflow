"""Confirmed mandatory minima apply to path and topic evidence."""
import json
from pathlib import Path

from helpers import WorkflowTestCase
from aidw import api
from aidw.errors import WorkflowError


class MinimumDepthTest(WorkflowTestCase):
    def setUp(self):
        super().setUp()
        self.init()
        self.new_task()

    def confirm(self, rules):
        source = Path(__file__).resolve().parents[1] / (
            "skills/ai-dev-workflow/scripts/aidw/profiles/bundled/generic/profile.json")
        profile = json.loads(source.read_bytes())
        profile.update(id="service", minimum_depth=rules, guides=[])
        self.write(".ai-dev-workflow/profiles/service/profile.json", json.dumps(profile))
        view = api.inspect_profile_selection(repo=self.repo, ids=["service"])
        return api.confirm_profile_selection(repo=self.repo, ids=["service"], confirmation=view["confirmation"],
                                             agent="codex")

    def status_report(self):
        return api.depth_status(repo=self.repo, task="favorites")

    def update(self, *, expected=None, **kwargs):
        return api.update_depth(repo=self.repo, task="favorites", agent="codex",
                                expected=expected or self.status_report()["revision"], **kwargs)

    def test_highest_rule_and_refusal_preserve_record(self):
        self.confirm([dict(kind="path", value="payments/*", level="L1", mandatory=True),
                      dict(kind="topic", value="risk", level="L3", mandatory=True)])
        view = self.update(affected_paths=["payments/api.py"], topics=["risk"])
        self.assertEqual("L3", view["recommended"])
        self.assertEqual(["L1", "L3"], [r["level"] for r in view["minimum_depth"]["matches"]])
        before = self.state()
        with self.assertRaisesRegex(WorkflowError, "mandatory minimum L3"):
            self.update(level="L0", reason="Requested lower depth")
        self.assertEqual(before, self.state())
        self.assertEqual("L3", self.update(level="L3", reason="Reviewed mandatory scope")["resolved"])

    def test_advisory_does_not_block(self):
        self.confirm([dict(kind="path", value="app.py", level="L2", mandatory=False)])
        self.update(affected_paths=["app.py"])
        self.assertEqual("L0", self.update(level="L0", reason="Advisory reviewed")["resolved"])
        self.assertIn("Advisory depth L2", self.wf("depth", "favorites"))

    def test_stale_profile_refuses_to_save(self):
        self.confirm([dict(kind="path", value="app.py", level="L2", mandatory=True)])
        review = self.update(affected_paths=["app.py"])
        self.write(".ai-dev-workflow/profiles/service/profile.json", "{}")
        before = self.state()
        with self.assertRaisesRegex(WorkflowError, "confirm profiles again"):
            self.update(expected=review["revision"], level="L2", reason="Old review")
        self.assertEqual(before, self.state())

    def test_new_scope_revalidates_gates_without_mutating_approval(self):
        self.confirm([dict(kind="topic", value="privacy", level="L2", mandatory=True)])
        self.to_specification()
        from helpers import FILLED_SPEC
        self.write(".ai-dev-workflow/tasks/favorites/spec.md", FILLED_SPEC)
        self.review_spec()
        self.wf("stage", "favorites", "SPEC_APPROVAL")
        self.wf("approve", "favorites", "spec", "--evidence", "Approved by the test owner")
        approved = self.state()["approvals"]
        self.update(level="L0", reason="Small fix")
        self.update(topics=["privacy"])
        self.assertIn("below mandatory minimum L2", self.wf("status", "favorites"))
        self.assertEqual(approved, self.state()["approvals"])

    def test_prospective_edit_scope_and_closed_history(self):
        from aidw.agents.claude_hooks import gate_decision
        from aidw.core import minimum_depth

        from helpers import FILLED_PLAN, FILLED_SPEC
        self.confirm([dict(kind="path", value="payments/*", level="L2", mandatory=True)])
        self.to_specification()
        self.write(".ai-dev-workflow/tasks/favorites/spec.md", FILLED_SPEC)
        self.review_spec()
        self.wf("stage", "favorites", "SPEC_APPROVAL")
        self.wf("approve", "favorites", "spec", "--evidence", "Approved exact specification")
        self.write(".ai-dev-workflow/tasks/favorites/plan.md", FILLED_PLAN)
        self.wf("stage", "favorites", "PLAN_APPROVAL")
        self.wf("approve", "favorites", "plan", "--evidence", "Approved exact plan")
        active = {"task": "favorites", "preflight_at": "fixture", "preflight_session": "fixture"}
        before = self.state()
        denial = gate_decision(self.repo.resolve(), active, self.repo / "payments/api.py", "fixture")
        self.assertIn("mandatory minimum L2", denial)
        self.assertEqual(before, self.state())
        self.write(".ai-dev-workflow/profiles/service/profile.json", "{}")
        historical = dict(before, status="closed")
        self.assertIsNone(minimum_depth.inspect(self.repo.resolve(), historical)["problem"])

    def test_standard_resolves_one_level_and_keeps_evidence(self):
        view = self.update(observations=[("localized", "Spelling correction")])
        self.assertEqual("L1", self.update(expected=view["revision"], experience="standard",
                                           reason="Reviewed scope")["resolved"])
        view = self.update(observations=[("contract", "Shared caller contract"), ("unknown", "Rollout impact")])
        result = self.update(expected=view["revision"], experience="standard", reason="Shared contract")
        self.assertEqual("L2", result["resolved"])
        self.assertEqual("Shared caller contract", result["leading_evidence"])
        output = self.wf("depth", "favorites")
        self.assertIn("Resolved depth L2 (Standard)", output)
        self.assertIn("Uncertainty: Rollout impact", output)
        self.assertIn("Shared caller contract", output)
        self.assertEqual(result, json.loads(self.wf("depth", "favorites", "--json")))

    def test_experience_requests_enforce_minimum_and_revision(self):
        self.confirm([dict(kind="topic", value="risk", level="L2", mandatory=True),
                      dict(kind="topic", value="critical", level="L3", mandatory=True)])
        view = self.update(topics=["risk"])
        original = self.state()
        with self.assertRaisesRegex(WorkflowError, "mandatory minimum L2"):
            self.update(experience="quick", reason="Requested Quick")
        self.assertEqual(original, self.state())
        self.assertIn("Depth blocker:", self.wf("status", "favorites"))
        self.assertEqual("L2", self.update(experience="standard", reason="Profile minimum")["resolved"])
        with self.assertRaisesRegex(WorkflowError, "stale"):
            self.update(expected=view["revision"], experience="deep", reason="Stale review")
        self.update(topics=["critical"])
        original = self.state()
        with self.assertRaisesRegex(WorkflowError, "Choose Deep"):
            self.update(experience="standard", reason="Requested Standard")
        self.assertEqual(original, self.state())
        revision = self.status_report()["revision"]
        output = self.wf("depth", "favorites", "--experience", "deep", "--expect-revision", revision,
                         "--reason", "Confirmed minimum")
        self.assertIn("Resolved depth L3 (Deep)", output)
        self.assertIn("Confirmed minimum", output)

    def test_quick_does_not_clear_approval_or_change_the_state_schema(self):
        original = self.state()
        self.update(observations=[("localized", "Spelling correction")])
        result = self.update(experience="quick", reason="Local wording correction")
        self.assertEqual("L0", result["resolved"])
        updated = self.state()
        self.assertEqual(original["stage"], updated["stage"])
        self.assertEqual(original["approvals"], updated["approvals"])
        self.assertEqual({"observations", "resolved", "reason"}, set(updated["depth"]))
