"""A1 confirms reviewed content but cannot authenticate a human at the terminal."""
from __future__ import annotations

import argparse
from unittest.mock import patch

from helpers import FILLED_PLAN, FILLED_SPEC, WorkflowTestCase
from aidw import api
from aidw.cli.commands import cmd_approve
from aidw.errors import WorkflowError
from aidw.store.lock import locked_records


class ApprovalChannelTest(WorkflowTestCase):
    def setUp(self):
        super().setUp()
        self.init()
        self.new_task()
        self.to_specification()
        self.write(".ai-dev-workflow/tasks/favorites/spec.md", FILLED_SPEC)
        self.review_spec()
        self.wf("stage", "favorites", "SPEC_APPROVAL")
        self.args = argparse.Namespace(task="favorites", document="spec", repo=str(self.repo), agent="codex",
                                       interactive=True, by=None, evidence=None, check=False)

    def invoke(self, respond):
        with patch("sys.stdin.isatty", return_value=True), patch("sys.stdout.isatty", return_value=True), \
                patch("builtins.input", side_effect=respond), patch("builtins.print"):
            return cmd_approve(self.args)

    def review(self):
        return api._review_context(self.repo, "favorites", self.args.document)

    def test_agent_operated_terminal_is_unverified_and_plan_is_bound(self):
        def automated_response(prompt):
            with locked_records(self.repo, ["favorites"]):
                review = self.review()
                self.assertIn(review.confirmation, prompt)
                self.assertIn(review.digest, review.render())
                return review.confirmation
        self.assertIn("First approval", self.review().render())
        self.invoke(automated_response)
        spec = self.state()["approvals"]["spec"]
        self.assertEqual(("A1", "unverified operator"), (spec["channel"], spec["approved_by"]))
        self.write(".ai-dev-workflow/tasks/favorites/plan.md", FILLED_PLAN)
        self.wf("stage", "favorites", "PLAN_APPROVAL")
        self.args.document = "plan"
        self.invoke(automated_response)
        plan = self.state()["approvals"]["plan"]
        self.assertEqual(spec["sha256"], plan["spec_sha256"])
        self.assertIn("unverified operator", self.wf("check", "favorites"))

    def test_untrusted_quote_stays_a0(self):
        self.wf("approve", "favorites", "spec", "--by", "A1", "--evidence", "Synthetic unsent draft")
        self.assertEqual("A0", self.state()["approvals"]["spec"]["channel"])
        self.assertIn("A0 agent-recorded", self.wf("status", "favorites"))

    def test_cancel_and_stale_artifact(self):
        original = (self.task / "state.json").read_bytes()
        for reply in ("", "approve", "no"):
            with self.assertRaises(WorkflowError):
                self.invoke(lambda _: reply)
        def change(_):
            token = self.review().confirmation
            path = self.task / "spec.md"
            path.write_bytes(path.read_bytes() + b"\n")
            return token
        with self.assertRaises(WorkflowError):
            self.invoke(change)
        self.assertEqual(original, (self.task / "state.json").read_bytes())
        self.assertFalse(list((self.task / "approved").glob("*.md")))

    def test_unsafe_and_noninteractive_refusal(self):
        self.assertIn("terminal", self.wf("approve", "favorites", "spec", "--interactive", expect=1))
        for body in (b"x\x1b[2J", b"x\x00", b"x"*65537):
            (self.task / "spec.md").write_bytes(body)
            with self.assertRaises(WorkflowError):
                self.review()
        self.assertEqual("SPEC_APPROVAL", self.state()["stage"])

    def test_raw_only_and_state_only_changes_refuse(self):
        path = self.task / "spec.md"
        path.write_bytes(FILLED_SPEC.encode().replace(b"\r\n", b"\n"))
        reviewed = self.review()
        path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
        self.assertEqual(reviewed.digest, self.review().digest)
        with self.assertRaisesRegex(WorkflowError, "changed"):
            api._confirm_review(repo=self.repo, task="favorites", agent="codex", review=reviewed)
        reviewed = self.review()
        import json
        state = self.state()
        state["title"] += " revised"
        (self.task / "state.json").write_text(json.dumps(state), encoding="utf-8")
        with self.assertRaisesRegex(WorkflowError, "changed"):
            api._confirm_review(repo=self.repo, task="favorites", agent="codex", review=reviewed)

    def test_corrupt_prior_and_legacy_read(self):
        import json
        self.wf("approve", "favorites", "spec", "--evidence", "Approve this spec")
        state = self.state()
        record = state["approvals"]["spec"]
        del record["channel"]
        path = self.task / "state.json"
        path.write_text(json.dumps(state), encoding="utf-8")
        before = path.read_bytes()
        self.assertIn("A0 agent-recorded", self.wf("status", "favorites"))
        self.assertEqual(before, path.read_bytes())
        snapshot = self.task / record["snapshot"]
        snapshot.chmod(0o600)
        snapshot.write_text("changed", encoding="utf-8")
        with self.assertRaisesRegex(WorkflowError, "integrity"):
            self.review()

    def test_indeterminate_write_diagnostic(self):
        from aidw.store.state import save_state
        def fail_after_write(repo, state):
            save_state(repo, state)
            raise WorkflowError("synthetic private path")
        with patch.object(api, "save_state", side_effect=fail_after_write):
            with self.assertRaisesRegex(WorkflowError, "Inspect task status") as result:
                self.invoke(lambda _: self.review().confirmation)
        self.assertNotIn("private path", str(result.exception))
        self.assertEqual("PLANNING", self.state()["stage"])
