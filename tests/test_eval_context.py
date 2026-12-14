"""F2.5.3 one evaluation per read-only invocation (FR-14, FR-15, EC-21, AC-13)."""
from __future__ import annotations

import threading
import unittest
from unittest import mock

from helpers import WorkflowTestCase, eligible_adr
from aidw.core import eval_context as ctx
from aidw.core import generic_approvals as approvals
from aidw.errors import WorkflowError
from aidw.infra import evalmemo, gitutil
from aidw.store import engineering as engineering_store
from aidw.store.engineering import EngineeringStore


class MemoTest(unittest.TestCase):
    def test_outside_a_read_only_evaluation_nothing_is_memoized(self):
        calls = []
        for _ in range(3):
            evalmemo.memoized("n", "k", lambda: calls.append(1))
        self.assertEqual(3, len(calls))

    def test_inside_one_evaluation_a_key_is_computed_once_and_nothing_survives_it(self):
        calls = []
        with ctx.read_only_evaluation():
            for _ in range(3):
                evalmemo.memoized("n", "k", lambda: calls.append(1) or 7)
            with ctx.read_only_evaluation():                  # nested: shares the outer evaluation
                evalmemo.memoized("n", "k", lambda: calls.append(1))
            self.assertEqual(1, len(calls))
            self.assertTrue(ctx.active())
        self.assertFalse(ctx.active())
        evalmemo.memoized("n", "k", lambda: calls.append(1))
        with ctx.read_only_evaluation():
            evalmemo.memoized("n", "k", lambda: calls.append(1))
        self.assertEqual(3, len(calls))                        # a new invocation starts empty

    def test_keys_and_namespaces_are_independent_and_exceptions_are_not_cached(self):
        with ctx.read_only_evaluation():
            self.assertEqual(1, evalmemo.memoized("a", 1, lambda: 1))
            self.assertEqual(2, evalmemo.memoized("a", 2, lambda: 2))
            self.assertEqual(3, evalmemo.memoized("b", 1, lambda: 3))
            attempts = []

            def flaky():
                attempts.append(1)
                if len(attempts) == 1:
                    raise ValueError("first time")
                return "ok"
            with self.assertRaises(ValueError):
                evalmemo.memoized("c", 1, flaky)
            self.assertEqual("ok", evalmemo.memoized("c", 1, flaky))

    def test_a_write_boundary_ends_memoization_for_the_rest_of_the_invocation(self):
        calls = []
        with ctx.read_only_evaluation():
            evalmemo.memoized("n", "k", lambda: calls.append(1))
            ctx.invalidate()
            self.assertFalse(ctx.active())  # mutation-witness
            evalmemo.memoized("n", "k", lambda: calls.append(1))
            evalmemo.memoized("n", "k", lambda: calls.append(1))
        self.assertEqual(3, len(calls))

    def test_evaluations_in_other_threads_are_separate(self):
        seen = []
        with ctx.read_only_evaluation():
            thread = threading.Thread(target=lambda: seen.append(ctx.active()))
            thread.start()
            thread.join()
        self.assertEqual([False], seen)

    def test_the_decorator_opens_an_evaluation_for_the_call_only(self):
        @ctx.read_only
        def probe():
            return ctx.active()
        self.assertTrue(probe())
        self.assertFalse(ctx.active())


class SourceObservationTest(WorkflowTestCase):
    def test_one_workspace_binding_per_evaluation_for_equivalent_paths(self):
        with mock.patch.object(gitutil, "_find_repo", wraps=gitutil._find_repo) as resolve:
            with ctx.read_only_evaluation():
                self.assertEqual(gitutil.find_repo(str(self.repo)), gitutil.find_repo(str(self.repo / ".." / "repo")))
                self.assertEqual(1, resolve.call_count)
            gitutil.find_repo(str(self.repo))
            self.assertEqual(2, resolve.call_count)

    def test_attribution_and_snapshot_share_dirty_reads_only_until_invalidation(self):
        baseline = gitutil.git_baseline(self.repo)
        self.write("app.py", "print('observed')\n")
        with mock.patch.object(gitutil, "worktree_changes", wraps=gitutil.worktree_changes) as changes:
            with ctx.read_only_evaluation():
                attribution = gitutil.change_set(self.repo, baseline)["task"]
                snapshot = gitutil.read_snapshot(self.repo)
                self.assertEqual(attribution["app.py"], snapshot["app.py"])
                self.assertEqual(1, changes.call_count)
                self.write("app.py", "print('changed before confirmation')\n")
                ctx.invalidate()
                self.assertNotEqual(snapshot, gitutil.code_snapshot(self.repo))
                self.assertEqual(2, changes.call_count)


class EvaluationCaseTest(WorkflowTestCase):
    def setUp(self):
        super().setUp()
        self.repo = self.repo.resolve()
        self.store = EngineeringStore(self.repo)
        self.first = eligible_adr(self.store, "first", "First", "How to structure it?")
        self.second = eligible_adr(self.store, "second", "Second", "How to verify it?")
        self.targets = ["decision:" + row["id"] for row in (self.first, self.second)]
        self.scope = "set:architecture"

    def approve(self):
        review = approvals.prepare(self.repo, self.scope, self.targets)
        return approvals.confirm(self.repo, review, review.token, evidence="Fixture approval for the exact scope")

    def test_records_are_read_once_per_evaluation_and_every_time_outside_one(self):
        with mock.patch.object(EngineeringStore, "_load_files", autospec=True,
                               side_effect=EngineeringStore._load_files) as loaded:
            for _ in range(3):
                self.store.list_records("ADR")
            self.assertEqual(3, loaded.call_count)
            loaded.reset_mock()
            with ctx.read_only_evaluation():
                for _ in range(3):
                    self.store.list_records("ADR")
                    self.store.read(self.first["id"])
            self.assertEqual(1, loaded.call_count)

    def test_approval_status_is_evaluated_once_per_scope_in_an_evaluation_and_returns_independent_copies(self):
        self.approve()
        with mock.patch.object(approvals, "_status_locked", wraps=approvals._status_locked) as locked:
            with ctx.read_only_evaluation():
                first = approvals.status(self.repo, self.scope)
                first["status"] = "tampered"
                second = approvals.status(self.repo, self.scope)
                approvals.status(self.repo, "single:" + self.targets[0])
            self.assertEqual("current", second["status"])
            self.assertEqual(1, locked.call_count)

    def test_a_change_during_an_evaluation_is_seen_by_the_next_invocation_not_this_one(self):
        self.approve()
        with ctx.read_only_evaluation():
            self.assertEqual("current", approvals.status(self.repo, self.scope)["status"])
            self.store.update(self.second["id"], self.second["revision"], {**self.second["fields"], "problem": "Changed"})
            # The store write is a write boundary: nothing is served from memory after it, in this or any evaluation.
            self.assertFalse(ctx.active())
            self.assertEqual("stale", approvals.status(self.repo, self.scope)["status"])
        self.assertEqual("stale", approvals.status(self.repo, self.scope)["status"])

    def test_a_confirmation_after_a_memoized_status_still_evaluates_fresh_and_refuses_a_changed_scope(self):  # EC-21
        review = approvals.prepare(self.repo, self.scope, self.targets)
        with ctx.read_only_evaluation():
            approvals.status(self.repo, self.scope)
            self.store.read(self.second["id"])                 # memoized record snapshot
            row = self.store.read(self.second["id"])
            # A change lands after the review. The confirmation must not reuse the memoized snapshot.
            with mock.patch.object(engineering_store.EngineeringStore, "_view", wraps=self.store._view):
                self.store.update(self.second["id"], row["revision"], {**row["fields"], "problem": "Changed after review"})
            with self.assertRaisesRegex(WorkflowError, "changed"):
                approvals.confirm(self.repo, review, review.token, evidence="Fixture approval for the exact scope")
        self.assertEqual("draft", approvals.status(self.repo, self.scope)["status"])


if __name__ == "__main__":
    unittest.main()
