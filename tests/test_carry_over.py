"""F2.5.3 bounded carry-over of completed-step marks (FR-16, EC-15, AC-14)."""
from __future__ import annotations

import json

from helpers import FILLED_PLAN, FILLED_SPEC, WorkflowTestCase


class CarryOverTest(WorkflowTestCase):
    def change_spec(self, spec):
        self.wf("stage", "favorites", "SPECIFICATION", "--reason", "Owner revises whole-request behavior")
        self.write(".ai-dev-workflow/tasks/favorites/spec.md", spec)
        self.review_spec()
        self.wf("stage", "favorites", "SPEC_APPROVAL")
        self.wf("approve", "favorites", "spec", "--evidence", "Fixture owner approved the exact revised spec.")

    def review_plan(self, plan):
        self.write(".ai-dev-workflow/tasks/favorites/plan.md", plan)
        self.wf("stage", "favorites", "PLAN_APPROVAL")
        self.wf("approve", "favorites", "plan", "--evidence", "Fixture owner approved the exact revised plan.")

    def amended(self, mutate=None, plan=FILLED_PLAN):
        """A task with S1 done, then an amendment of the spec and a plan approval; `mutate(state)` runs first."""
        from helpers import use_seed
        use_seed(self, "carry-over-done", lambda: (self.to_implementation(), self.implement_and_test()))
        if mutate:
            path = self.task / "state.json"
            state = json.loads(path.read_text())
            mutate(state)
            path.write_text(json.dumps(state, indent=2))
        self.change_spec(FILLED_SPEC.replace("appears first", "appears last"))
        self.review_plan(plan)
        return self.state()

    def test_identical_plan_current_semantics_and_verified_attribution_carry_the_steps_with_provenance(self):
        state = self.amended()
        self.assertEqual(["S1"], state["carry_over"]["steps"])
        self.assertEqual(state["evidence_revision"]["number"], state["progress"]["S1"]["generation"])
        self.assertEqual(state["carry_over"]["generation"], state["evidence_revision"]["number"])
        self.assertEqual(state["approvals"]["plan"]["sha256"], state["carry_over"]["plan_sha256"])
        self.assertEqual(1, state["carry_over"]["evidence_semantics"])
        self.assertEqual(state["carry_over"]["source_generation"], state["progress"]["S1"]["carried_from"])
        self.assertIn("1/1 plan steps done", self.wf("status", "favorites"))

    def test_results_rows_and_audit_conclusions_are_never_carried(self):
        self.amended()
        self.wf("stage", "favorites", "TESTING")
        self.assertNotIn("| AC-1 | Passed", (self.task / "verification.md").read_text())
        out = self.wf("stage", "favorites", "AUDIT", expect=1)
        self.assertIn("is stale", out)                       # the earlier check result is of another generation

    def test_a_changed_plan_carries_nothing(self):
        state = self.amended(plan=FILLED_PLAN.replace("app.py", "app.py (and a note)"))
        self.assertNotIn("carry_over", state)
        self.assertEqual({}, state["progress"])

    def test_a_missing_or_different_semantics_marker_carries_nothing(self):  # EC-15
        for label, mutate in (("missing", lambda s: s["progress"]["S1"].pop("evidence_semantics")),
                              ("different", lambda s: s["progress"]["S1"].update(evidence_semantics=0))):
            with self.subTest(label):
                self.tearDown()
                self.setUp()
                state = self.amended(mutate)
                self.assertNotIn("carry_over", state)
                self.assertEqual({}, state["progress"])
                self.assertIn("S1", self.wf("stage", "favorites", "TESTING", expect=1))   # the step is marked again

    def test_a_mark_whose_checkpoint_does_not_verify_carries_nothing(self):
        def drop(state):
            state["checkpoints"] = [c for c in state["checkpoints"] if c.get("step") != "S1"]
        self.assertNotIn("carry_over", self.amended(drop))
        self.tearDown()
        self.setUp()

        def other_agent(state):
            state["progress"]["S1"]["agent"] = "someone-else"
        self.assertNotIn("carry_over", self.amended(other_agent))

    def test_a_step_that_was_not_done_is_not_carried(self):
        self.assertNotIn("carry_over", self.amended(lambda s: s["progress"]["S1"].update(status="in-progress")))


if __name__ == "__main__":
    import unittest
    unittest.main()


class StepTimestampTest(WorkflowTestCase):
    def test_a_step_mark_and_its_checkpoint_share_one_timestamp(self):  # carry-over matches them; no second boundary can split them
        from unittest import mock
        from aidw.infra import text as text_mod
        self.to_implementation()
        ticks = iter(["2026-12-10T10:00:00Z", "2026-12-10T10:00:01Z", "2026-12-10T10:00:02Z", "2026-12-10T10:00:03Z"] * 40)
        with mock.patch("aidw.api.now_iso", lambda: next(ticks)), mock.patch("aidw.store.state.now_iso", lambda: next(ticks)):
            self.write("app.py", "def favorites():\n    return []\n")
            self.wf("step", "favorites", "S1", "done")
        state = self.state()
        mark = state["progress"]["S1"]
        checkpoint = [c for c in state["checkpoints"] if c.get("kind") == "step" and c.get("step") == "S1"][-1]
        self.assertEqual(mark["at"], checkpoint["at"])
        del text_mod
