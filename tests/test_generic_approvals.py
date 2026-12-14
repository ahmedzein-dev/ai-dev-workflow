"""Exact-scope approvals share one verified receipt publication."""
import json
from unittest.mock import patch

from helpers import WorkflowTestCase, WorkspaceTestCase, eligible_adr
from aidw.core import generic_approvals as approvals
from aidw.errors import WorkflowError
from aidw.store.engineering import EngineeringStore


class ApprovalFixtures:
    def setUp(self):
        super().setUp()
        self.repo = self.repo.resolve()
        self.store = EngineeringStore.for_workspace(self.repo)
        # Decision approvals accept only complete, consequential, proposed ADRs (F5.2.2); the receipt assertions
        # below are unchanged from F2.7.2.
        self.first = eligible_adr(self.store, "first", "First", "How to structure it?")
        self.second = eligible_adr(self.store, "second", "Second", "How to verify it?")
        self.targets = ["decision:" + row["id"] for row in (self.first, self.second)]
        self.scope = "set:architecture"


class GenericApprovalTest(ApprovalFixtures, WorkspaceTestCase):
    def review(self, scope=None, targets=None):
        return approvals._prepare(self.store, scope or self.scope, self.targets if targets is None else targets)

    def approve(self, review):
        return approvals._confirm(self.store, review, review.token, evidence="Fixture approval for the exact scope", channel="A0")

    def test_exact_set_and_independent_single(self):
        single = "single:" + self.targets[0]
        self.approve(self.review(single, []))
        scope = self.review()
        self.assertEqual(scope, self.review(targets=self.targets[::-1]))
        self.approve(scope)
        self.assertEqual(self.targets, approvals.status_for_workspace(self.repo, self.scope)["coverage"])
        self.assertEqual(self.targets[:1], approvals.status_for_workspace(self.repo, single)["coverage"])
        self.assertEqual("stale", approvals.status_for_workspace(self.repo, self.scope, self.targets[:1])["status"])
        self.assertEqual("draft", approvals.status_for_workspace(self.repo, "single:" + self.targets[1])["status"])
        self.assertEqual(len(self.targets), len(approvals.status_for_workspace(self.repo, self.scope, history=True)["history"][0]["members"]))

    def test_stale_member_refusal_retains_prior_receipts(self):
        self.approve(self.review())
        old = self.review()
        self.store.update(self.second["id"], self.second["revision"],
                          {**self.second["fields"], "problem": "Changed validation concern"})
        with self.assertRaisesRegex(WorkflowError, "changed"):
            self.approve(old)
        saved = approvals.status_for_workspace(self.repo, self.scope, history=True)
        self.assertEqual(("stale", [], 1), (saved["status"], saved["coverage"], len(saved["history"])))
        self.approve(self.review())
        updated = approvals.status_for_workspace(self.repo, self.scope, history=True)
        self.assertEqual(saved["history"], updated["history"][:1])
        self.assertEqual(self.targets, updated["coverage"])

    def test_same_scope_writer_requires_new_review(self):
        earlier = self.review()
        self.approve(self.review())
        with self.assertRaisesRegex(WorkflowError, "changed"):
            self.approve(earlier)

    def test_publication_failure_and_indeterminate_result(self):
        scope = self.review()
        with patch.object(approvals, "replace", side_effect=OSError("Synthetic pre-publication failure")):
            with self.assertRaisesRegex(WorkflowError, "before effective publication"):
                self.approve(scope)
        self.assertEqual("draft", approvals.status_for_workspace(self.repo, self.scope)["status"])
        original = approvals.replace

        def uncertain(*args):
            original(*args)
            raise OSError("Synthetic post-publication failure")

        with patch.object(approvals, "replace", side_effect=uncertain):
            with self.assertRaisesRegex(WorkflowError, "indeterminate"):
                self.approve(scope)
        self.assertEqual(self.targets, approvals.status_for_workspace(self.repo, self.scope)["coverage"])

    def test_invalid_receipt_fails_closed(self):
        self.approve(self.review())
        doc = self.repo / approvals._relative(self.scope)
        record = json.loads(doc.read_bytes())
        record["history"][0]["members"][0]["sha256"] = "0" * 64
        doc.write_text(json.dumps(record), encoding="utf-8")
        self.assertEqual("unavailable", approvals.status_for_workspace(self.repo, self.scope)["status"])
        self.assertFalse(approvals.status_for_workspace(self.repo, self.scope)["coverage"])

    def test_lock_exit_uncertainty_preserves_published_receipt(self):
        from contextlib import contextmanager
        original = EngineeringStore._locked
        scope = self.review()

        @contextmanager
        def after_publish(store):
            with original(store):
                yield
            raise OSError("Synthetic lock cleanup interruption")

        with patch.object(EngineeringStore, "_locked", after_publish):
            with self.assertRaisesRegex(WorkflowError, "Inspect scope status"):
                self.approve(scope)
        self.assertEqual(self.targets, approvals.status_for_workspace(self.repo, self.scope)["coverage"])

    def test_coverage_snapshots_are_verified_while_store_guard_is_held(self):
        from contextlib import contextmanager
        self.approve(self.review())
        original_lock, original_snapshots = EngineeringStore._locked, approvals._snapshots
        held = []

        @contextmanager
        def mark(store):
            with original_lock(store):
                held.append(True)
                try:
                    yield
                finally:
                    held.pop()

        def observe(store, targets):
            self.assertTrue(held)
            return original_snapshots(store, targets)

        with patch.object(EngineeringStore, "_locked", mark), patch.object(approvals, "_snapshots", observe):
            self.assertEqual(self.targets, approvals.status_for_workspace(self.repo, self.scope)["coverage"])


class GenericApprovalCliTest(ApprovalFixtures, WorkflowTestCase):
    def test_baseline_cli_and_wrong_confirmation(self):
        self.write("requirements-baseline.md", "Proposed observable timing baseline.\n")
        scope = "single:baseline:requirements-baseline.md"
        review = json.loads(self.wf("engineering-approvals", "review", scope))
        self.assertIn("Exact confirmation", self.wf("engineering-approvals", "approve", scope,
                      "--confirm", "unused", "--evidence", "Fixture approval", expect=1))
        result = json.loads(self.wf("engineering-approvals", "approve", scope, "--confirm", review["confirmation"],
                                    "--evidence", "Fixture approval for the reviewed baseline"))
        self.assertEqual("A0", result["channel"])

    def test_interactive_wait_outside_lock_and_unverified_operator(self):
        self.write("design.md", "Current design notes.\n")
        scope = "single:design:design.md"
        review = approvals.prepare(self.repo, scope)

        def respond(_):
            # This can acquire the same store guard during the user prompt.
            with self.store._locked():
                return review.token

        with patch("aidw.cli.generic_approvals.sys") as terminal, patch("builtins.input", side_effect=respond):
            terminal.stdin.isatty.return_value = terminal.stdout.isatty.return_value = True
            output = self.wf("engineering-approvals", "approve", scope, "--interactive")
        self.assertIn("unverified operator", output)
        self.assertEqual("A1", approvals.status(self.repo, scope)["channel"])

    def test_cancelled_interactive_set_has_no_effective_coverage(self):
        args = [part for target in self.targets for part in ("--target", target)]
        with patch("aidw.cli.generic_approvals.sys") as terminal, patch("builtins.input", side_effect=EOFError):
            terminal.stdin.isatty.return_value = terminal.stdout.isatty.return_value = True
            self.wf("engineering-approvals", "approve", self.scope, "--interactive", *args, expect=1)
        result = approvals.status(self.repo, self.scope)
        self.assertEqual(("draft", []), (result["status"], result["coverage"]))
