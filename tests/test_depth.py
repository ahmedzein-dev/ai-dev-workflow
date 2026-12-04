"""Observed impact, guarded depth resolution, and historical compatibility."""
from __future__ import annotations

from contextlib import contextmanager
import json
from unittest.mock import patch

from helpers import FILLED_SPEC, WorkflowTestCase
from aidw import api
from aidw.records import depth
from aidw.errors import WorkflowError


class DepthTest(WorkflowTestCase):
    def setUp(self):
        super().setUp()
        self.init()
        self.new_task()

    def revision(self):
        return api.depth_status(repo=self.repo, task="favorites")["revision"]

    def update(self, expected=None, **changes):
        return api.update_depth(repo=self.repo, task="favorites", agent="codex",
                                expected=expected or self.revision(), **changes)

    def test_depth_recommendation_uses_evidence(self):
        levels = {"localized": "L0", "bounded": "L1", "data": "L2", "irreversible": "L3"}
        for signal, level in levels.items():
            with self.subTest(signal=signal):
                self.assertEqual(level, self.update(observations=[(signal, "Observed in app.py")])["recommended"])
        value = self.update(observations=[("localized", "Typo in app.py"), ("unknown", "Confirm imported API usage")])
        self.assertEqual("L1", value["recommended"])
        self.assertIn("Confirm imported API usage", value["uncertainty"])
        value = self.update(observations=[("localized", "Small diff"), ("contract", "Changes a public response")])
        self.assertEqual("L2", value["recommended"])
        self.assertTrue(value["uncertainty"])
        self.assertEqual(value, api.depth_status(repo=self.repo, task="favorites"))
        signals = [("data", "Saved records"), ("contract", "API schema")]
        forward = self.update(observations=signals)
        backward = self.update(observations=list(reversed(signals)))
        for field in ("recommended", "rationale", "leading_evidence"):
            self.assertEqual(forward[field], backward[field])

    def test_first_gate_shows_recommendation_and_evidence(self):
        self.to_specification()
        self.write(".ai-dev-workflow/tasks/favorites/spec.md", FILLED_SPEC)
        self.review_spec()
        self.update(observations=[("localized", "Existing label in app.py")])
        gate = self.wf("stage", "favorites", "SPEC_APPROVAL")
        self.assertIn("Recommended depth L0", gate)
        self.assertIn("Evidence: Existing label in app.py", gate)
        shown = json.loads(self.wf("status", "favorites", "--json"))
        self.assertEqual("Existing label in app.py", shown["depth"]["observations"][0]["evidence"])
        self.assertIn("Existing label in app.py", self.wf("depth", "favorites"))

    def test_depth_change_preserves_mandatory_gates(self):
        before = self.state()
        revision = self.revision()
        value = json.loads(self.wf("depth", "favorites", "--resolve", "L1", "--expect-revision", revision,
                                   "--reason", "Owner selected limited impact", "--json"))
        self.assertEqual("L1", value["resolved"])
        after = self.state()
        for key in ("stage", "approvals", "checks", "baseline"):
            self.assertEqual(before[key], after[key])
        self.assertIn("not been approved", self.wf("preflight", "favorites", expect=1).lower())
        self.update(level="L2", reason="A changed contract")
        self.update(level="L1", reason="Reviewed the latest impact")
        with self.assertRaisesRegex(WorkflowError, "Current resolution: L1"):
            self.update(expected=value["revision"], level="L0", reason="Stale decision")
        self.wf("pause", "favorites")
        paused = self.state()
        with self.assertRaisesRegex(WorkflowError, "active task"):
            self.update(level="L0", reason="Disallowed while paused")
        self.assertEqual(paused, self.state())

    def test_legacy_state_without_depth_is_readable(self):
        path = self.task / "state.json"
        before = path.read_bytes()
        self.assertNotIn("depth", self.state())
        report = api.depth_status(repo=self.repo, task="favorites")
        self.assertEqual("L1", report["recommended"])
        self.assertTrue(report["uncertainty"])
        self.assertIsNone(report["resolved"])
        self.assertEqual(before, path.read_bytes())

    def test_refuses_unsafe_evidence_and_invalid_metadata(self):
        before = self.state()
        with self.assertRaisesRegex(WorkflowError, "printable"):
            self.update(observations=[("localized", "Invalid\nline")])
        self.assertEqual(before, self.state())
        self.assertFalse(depth.valid_metadata({"observations": [], "resolved": "L4", "reason": "Invalid"}))

    def test_update_reads_inside_the_standard_task_lock(self):
        held = []
        original_lock, original_save = api.locked_records, api.save_state

        @contextmanager
        def trace_lock(root, tasks=(), **kwargs):
            with original_lock(root, tasks, **kwargs):
                held.extend(tasks)
                try:
                    yield
                finally:
                    for task in tasks:
                        held.remove(task)

        def trace_save(root, state):
            self.assertIn("favorites", held)
            original_save(root, state)

        with patch.object(api, "locked_records", trace_lock), patch.object(api, "save_state", trace_save):
            self.update(level="L1", reason="Reviewed impact")
        self.assertEqual("depth-resolution", self.state()["history"][-1]["event"])

    def test_existing_approval_snapshot_is_preserved(self):
        self.to_specification()
        self.write(".ai-dev-workflow/tasks/favorites/spec.md", FILLED_SPEC)
        self.review_spec()
        self.wf("stage", "favorites", "SPEC_APPROVAL")
        self.wf("approve", "favorites", "spec", "--evidence", "Owner approved the example specification")
        approved = self.state()["approvals"]
        snapshot = self.task / approved["spec"]["snapshot"]
        before = snapshot.read_bytes()
        self.update(level="L2", reason="Owner reviewed the impact")
        self.assertEqual(approved, self.state()["approvals"])
        self.assertEqual(before, snapshot.read_bytes())
        self.assertEqual("PLANNING", self.state()["stage"])
