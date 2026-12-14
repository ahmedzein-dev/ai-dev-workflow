"""Requirement baseline: size bound, derived target status, report and spec-approval binding."""
from __future__ import annotations

import unittest
import argparse
import contextlib
import json
from unittest.mock import patch

from helpers import FILLED_SPEC, FilesystemTestCase, WorkflowTestCase, WorkspaceTestCase
from aidw import api
from aidw.cli.commands import cmd_approve
from aidw.core import baseline
from aidw.core import generic_approvals as approvals
from aidw.errors import ReviewChanged
from aidw.store import engineering as engineering_store
from aidw.store import lock
from aidw.core.approval_review import read_review_text
from aidw.errors import WorkflowError
from aidw.store.engineering import EngineeringStore

WORDS = "measured response budget "


def requirement(statement: str = "Respond within the budget", kind: str = "non-functional") -> dict:
    return {"statement": statement, "kind": kind, "source": "Owner request", "priority": "high"}


class BaselineLimitTest(WorkspaceTestCase):
    def test_limits_match_the_existing_review_limits(self):
        path = self.repo / "limit.md"
        for body, accepted in ((b"a" * baseline.MAX_BYTES, True), (b"a" * (baseline.MAX_BYTES + 1), False),
                               (b"a\n" * baseline.MAX_LINES, True), (b"a\n" * (baseline.MAX_LINES + 1), False)):
            path.write_bytes(body)
            if accepted:
                read_review_text(self.repo, path)
            else:
                with self.assertRaises(WorkflowError):
                    read_review_text(self.repo, path)
            self.assertEqual(accepted, baseline.usage(body)["within_limits"])

    def test_store_guard_leaves_file_unchanged_and_allows_shrinking(self):
        store = EngineeringStore.for_workspace(self.repo.resolve())
        first = store.create("REQ", requirement(WORDS * 1200))
        second = store.create("REQ", requirement(WORDS * 1200))
        path = self.repo / baseline.PATH
        before = path.read_bytes()
        with self.assertRaisesRegex(WorkflowError, "Nothing was written"):
            store.create("REQ", requirement(WORDS * 1000), guard=baseline.write_guard)
        self.assertEqual(before, path.read_bytes())
        self.assertTrue(baseline.usage(before)["within_limits"])
        current = store.read(first["id"])
        store.update(first["id"], current["revision"], requirement("Respond within 200 ms"),
                     guard=baseline.write_guard)
        self.assertLess(len(path.read_bytes()), len(before))
        self.assertEqual("Respond within 200 ms", store.read(first["id"])["fields"]["statement"])
        self.assertEqual(second["fields"], store.read(second["id"])["fields"])


def approve_baseline(repo) -> dict:
    review = approvals.prepare(repo, baseline.SCOPE)
    return approvals.confirm(repo, review, review.token, evidence="Owner approved the requirement baseline")


def engineering_files(repo) -> dict:
    root = repo / ".ai-dev-workflow/engineering"
    return {str(p): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


class DerivedTargetStatusTest(WorkflowTestCase):
    def setUp(self):
        super().setUp()
        self.target = json.loads(self.wf(
            "requirements", "create", "--statement", "Respond promptly", "--kind", "non-functional", "--priority",
            "high", "--source", "spec:favorites#FR-1", "--target", "<= 200 ms", "--target-basis", "Owner statement"))

    def show(self):
        return json.loads(self.wf("requirements", "show", self.target["id"]))

    def test_proposed_approved_and_changed_since(self):
        self.assertEqual(("proposed", "requirement baseline not approved"),
                         (self.show()["target_status"], self.show()["target_status_reason"]))
        approve_baseline(self.repo)
        shown = self.show()
        self.assertEqual(("approved", 1, "A0", "operator unverified"),
                         (shown["target_status"], shown["baseline_version"], shown["baseline_channel"],
                          shown["baseline_operator"]))
        self.assertNotIn("target_status", EngineeringStore(self.repo).read(self.target["id"])["fields"])
        self.wf("requirements", "create", "--statement", "Save items", "--kind", "functional", "--priority", "low",
                "--source", "Owner")
        self.assertEqual(("proposed", "requirement baseline changed since approval version 1"),
                         (self.show()["target_status"], self.show()["target_status_reason"]))
        listed = json.loads(self.wf("requirements", "list"))
        self.assertEqual(["proposed"], [row["target_status"] for row in listed if "target_status" in row])

    def test_unverifiable_receipt_reads_proposed(self):
        approve_baseline(self.repo)
        receipt = self.repo / approvals._relative(baseline.SCOPE)
        receipt.write_text("{broken", encoding="utf-8")
        self.assertEqual(("proposed", "baseline receipt could not be verified"),
                         (self.show()["target_status"], self.show()["target_status_reason"]))
        report = json.loads(self.wf("requirements", "baseline"))
        self.assertEqual(("unavailable", True), (report["status"], report["new_approval_needed"]))

    def test_report_counts_mapping_and_read_only(self):
        self.init()
        self.new_task()
        self.to_specification()
        self.write(".ai-dev-workflow/tasks/favorites/spec.md", FILLED_SPEC + "\n- **FR-1:** Saved items sync.\n")
        before = engineering_files(self.repo)
        report = json.loads(self.wf("requirements", "baseline", "--task", "favorites"))
        self.assertEqual(before, engineering_files(self.repo))
        self.assertEqual(("draft", True, {"proposed": 1, "approved": 0}), (
            report["status"], report["new_approval_needed"], report["targets"]))
        self.assertEqual("engineering-approvals review " + baseline.SCOPE, report["review_command"])
        self.assertEqual("refused until the baseline is approved", report["spec_approval"])
        self.assertEqual({"FR-1": [self.target["id"]]}, report["mapped_proposed_targets"])
        self.assertFalse(report["usage"]["warning"])
        approve_baseline(self.repo)
        report = json.loads(self.wf("requirements", "baseline", "--task", "favorites"))
        self.assertEqual(("current", False, "allowed", {}), (
            report["status"], report["new_approval_needed"], report["spec_approval"],
            report["mapped_proposed_targets"]))

    def test_oversized_file_reports_resolution(self):
        store = EngineeringStore(self.repo)
        for _ in range(3):
            store.create("REQ", requirement(WORDS * 1000))
        report = json.loads(self.wf("requirements", "baseline"))
        self.assertEqual("unavailable", report["status"])
        self.assertIn("exceeds the approval review limit", report["reason"])
        largest = report["resolution"]["largest"]
        self.assertEqual("REQ-2", largest[0]["id"])
        self.assertTrue(largest[0]["command"].startswith("requirements edit REQ-2 --expect-revision "))
        self.assertEqual(("proposed", "requirement baseline exceeds the approval review limit"),
                         (self.show()["target_status"], self.show()["target_status_reason"]))
        self.wf("requirements", "edit", "REQ-2", "--expect-revision", largest[0]["revision"], "--statement", "Short")


class SpecBindingTest(WorkflowTestCase):
    """FR-8: feature-mode spec approval binds a current requirement baseline (A0 and A1)."""

    def setUp(self):
        super().setUp()
        self.init()
        self.new_task()
        self.to_specification()
        self.write(".ai-dev-workflow/tasks/favorites/spec.md", FILLED_SPEC)
        self.review_spec()
        self.wf("stage", "favorites", "SPEC_APPROVAL")

    def add_requirement(self, statement="Respond within 200 ms"):
        return EngineeringStore(self.repo).create("REQ", requirement(statement))

    def approve_a0(self, expect=0):
        return self.wf("approve", "favorites", "spec", "--evidence", "Approve spec v1", expect=expect)

    def confirm_a1(self, review):
        return api._confirm_review(repo=self.repo, task="favorites", agent="codex", review=review)

    def assert_nothing_recorded(self):
        state = self.state()
        self.assertEqual(("SPEC_APPROVAL", {}), (state["stage"], state["approvals"]))
        self.assertFalse(list((self.task / "approved").glob("spec*.md")))

    def assert_refused(self, fragment):
        self.assertIn(fragment, self.approve_a0(expect=1))
        with self.assertRaisesRegex(WorkflowError, fragment):
            api._review_context(self.repo, "favorites", "spec")
        self.assert_nothing_recorded()

    def test_refused_unless_current(self):
        req = self.add_requirement()
        self.assert_refused("is draft: requirement baseline not approved")
        self.assertIn(baseline.REVIEW, self.approve_a0(expect=1))
        approve_baseline(self.repo)
        store = EngineeringStore(self.repo)
        store.update(req["id"], store.read(req["id"])["revision"], requirement("Respond within 300 ms"))
        self.assert_refused("is stale")
        approve_baseline(self.repo)
        path = self.repo / baseline.PATH
        saved = path.read_bytes()
        path.unlink()
        self.assert_refused("is unavailable")
        path.write_bytes(saved)
        receipt = self.repo / approvals._relative(baseline.SCOPE)
        good = receipt.read_bytes()
        receipt.write_text("{broken", encoding="utf-8")
        self.assert_refused("is unavailable")
        receipt.write_bytes(good)
        self.assertIn("Bound to requirement baseline v2", self.approve_a0())

    def test_oversized_baseline_refused_with_resolution(self):
        store = EngineeringStore(self.repo)
        for _ in range(3):
            store.create("REQ", requirement(WORDS * 1000))
        out = self.approve_a0(expect=1)
        self.assertIn("exceeds the approval review limit", out)
        self.assertIn("requirements edit <ID> --expect-revision", out)
        self.assert_nothing_recorded()

    def test_current_baseline_bound_a0(self):
        self.add_requirement()
        receipt = approve_baseline(self.repo)
        self.assertIn("Bound to requirement baseline v1", self.approve_a0())
        spec = self.state()["approvals"]["spec"]
        self.assertEqual((baseline.SCOPE, 1, receipt["manifest_sha256"]),
                         (spec["baseline_scope"], spec["baseline_version"], spec["baseline_manifest_sha256"]))

    def test_current_baseline_bound_a1(self):
        self.add_requirement()
        approve_baseline(self.repo)
        result = self.confirm_a1(api._review_context(self.repo, "favorites", "spec"))
        self.assertIn("Bound to requirement baseline v1", result["message"])
        self.assertEqual(("A1", 1), (self.state()["approvals"]["spec"]["channel"],
                                     self.state()["approvals"]["spec"]["baseline_version"]))

    def test_not_applicable_without_requirements(self):
        out = self.approve_a0()
        self.assertNotIn("requirement baseline", out)
        self.assertNotIn("baseline_scope", self.state()["approvals"]["spec"])

    def test_current_baseline_reused_for_l0_without_new_approval(self):
        revision = json.loads(self.wf("depth", "favorites", "--json"))["revision"]
        self.wf("depth", "favorites", "--expect-revision", revision, "--resolve", "L0", "--reason",
                "Localized fixture change")
        self.add_requirement()
        approve_baseline(self.repo)
        self.approve_a0()
        self.assertEqual(1, len(approvals.status(self.repo, baseline.SCOPE, history=True)["history"]))
        self.assertEqual(1, self.state()["approvals"]["spec"]["baseline_version"])

    def test_baseline_change_between_a1_review_and_confirmation(self):
        self.add_requirement()
        approve_baseline(self.repo)
        review = api._review_context(self.repo, "favorites", "spec")
        approve_baseline(self.repo)
        with self.assertRaisesRegex(ReviewChanged, "Approval context changed"):
            self.confirm_a1(review)
        self.assert_nothing_recorded()

    def mutations(self, req):
        store = EngineeringStore(self.repo)
        receipt = self.repo / approvals._relative(baseline.SCOPE)
        return (
            ("edit", lambda: store.update(req["id"], store.read(req["id"])["revision"],
                                          requirement("Respond within 400 ms"))),
            ("re-approve", lambda: approve_baseline(self.repo)),
            ("corrupt", lambda: receipt.write_text("{broken", encoding="utf-8")),
        )

    def inject(self, action):
        original = api._approval_ready

        def ready(*args, **kwargs):
            result = original(*args, **kwargs)
            if args[3] == "spec":
                action()
            return result
        return patch.object(api, "_approval_ready", side_effect=ready)

    def test_change_between_readiness_and_record_a0(self):
        req = self.add_requirement()
        for name, action in self.mutations(req):
            with self.subTest(name):
                approve_baseline(self.repo)
                with self.inject(action):
                    self.assertIn("changed after approval readiness was checked", self.approve_a0(expect=1))
                self.assert_nothing_recorded()

    def test_change_between_readiness_and_record_a1(self):
        req = self.add_requirement()
        for name, action in self.mutations(req):
            with self.subTest(name):
                approve_baseline(self.repo)
                review = api._review_context(self.repo, "favorites", "spec")
                with self.inject(action), self.assertRaisesRegex(ReviewChanged, "changed after approval readiness"):
                    self.confirm_a1(review)
                self.assert_nothing_recorded()

    def test_lock_order_task_then_engineering(self):
        self.add_requirement()
        held, events = [], []
        real = lock._acquire

        @contextlib.contextmanager
        def logged(path, timeout, label):
            events.append((label, tuple(held)))
            with real(path, timeout, label):
                held.append(label)
                try:
                    yield
                finally:
                    held.remove(label)
        engineering = "task 'engineering/store'"
        with patch.object(lock, "_acquire", logged):
            approve_baseline(self.repo)
            self.wf("requirements", "create", "--statement", "Save items", "--kind", "functional",
                    "--priority", "low", "--source", "Owner")
            self.assertEqual({engineering}, {label for label, _ in events})
            approve_baseline(self.repo)
            events.clear()
            self.approve_a0()
        labels = [label for label, _ in events]
        self.assertLess(labels.index("task 'favorites'"), labels.index(engineering))
        self.assertFalse([label for label, before in events if label != engineering and engineering in before])
        self.assertTrue(any(label == engineering and "task 'favorites'" in before for label, before in events))

    def test_lock_order_a1(self):
        self.add_requirement()
        approve_baseline(self.repo)
        events = []
        held = []
        real = lock._acquire

        @contextlib.contextmanager
        def logged(path, timeout, label):
            events.append((label, tuple(held)))
            with real(path, timeout, label):
                held.append(label)
                try:
                    yield
                finally:
                    held.remove(label)
        with patch.object(lock, "_acquire", logged):
            self.confirm_a1(api._review_context(self.repo, "favorites", "spec"))
        engineering = "task 'engineering/store'"
        self.assertFalse([label for label, before in events if label != engineering and engineering in before])
        self.assertTrue(any(label == engineering and "task 'favorites'" in before for label, before in events))

    def test_engineering_writers_excluded_while_approval_records(self):
        req = self.add_requirement()
        approve_baseline(self.repo)
        store = EngineeringStore(self.repo)
        pending = approvals.prepare(self.repo, baseline.SCOPE)
        outcomes = []
        real_save = api.save_state
        real_locked = engineering_store.locked_records

        def short(repo, tasks=(), **kwargs):
            return real_locked(repo, tasks, timeout=0.2)

        def saving(*args, **kwargs):
            with patch.object(engineering_store, "locked_records", short):
                for name, write in (
                        ("edit", lambda: store.update(req["id"], store.read(req["id"])["revision"],
                                                      requirement("Respond within 500 ms"))),
                        ("confirm", lambda: approvals.confirm(self.repo, pending, pending.token,
                                                              evidence="Concurrent approval attempt"))):
                    try:
                        write()
                        outcomes.append((name, "written"))
                    except WorkflowError as exc:
                        outcomes.append((name, "timed out" if "Timed out" in str(exc) or
                                         "interrupted" in str(exc) else str(exc)))
            return real_save(*args, **kwargs)
        with patch.object(api, "save_state", side_effect=saving):
            self.approve_a0()
        self.assertEqual([("edit", "timed out"), ("confirm", "timed out")], outcomes)
        self.assertEqual(1, self.state()["approvals"]["spec"]["baseline_version"])
        store.update(req["id"], store.read(req["id"])["revision"], requirement("Respond within 500 ms"))
        approve_baseline(self.repo)
        self.assertEqual("current", approvals.status(self.repo, baseline.SCOPE)["status"])

    def test_hold_matches_status_when_lock_is_free(self):
        store = EngineeringStore(self.repo)
        req = self.add_requirement()

        def locked():
            with store._locked():
                return baseline._locked_status(store)
        self.assertEqual(approvals.status(self.repo, baseline.SCOPE), locked())
        approve_baseline(self.repo)
        self.assertEqual(approvals.status(self.repo, baseline.SCOPE), locked())
        expected = baseline.binding(self.repo)
        with baseline.hold(self.repo, expected) as current:
            self.assertEqual(expected, current)
        store.update(req["id"], store.read(req["id"])["revision"], requirement("Respond within 250 ms"))
        self.assertEqual(approvals.status(self.repo, baseline.SCOPE), locked())
        with self.assertRaisesRegex(ReviewChanged, "changed after approval readiness"):
            with baseline.hold(self.repo, expected):
                pass


class ReviewTextFilesystemTest(FilesystemTestCase):
    SAMPLES = ("plain text", "café ≤ 200 ms", "tab\tand\nnewline", "non breaking", "zero​width",
               "line separator", "delete\x7f", "escape\x1b[2J", "bidi‮override")

    def test_character_rule_matches_read_review_text(self):
        path = self.repo / "sample.md"
        for text in self.SAMPLES:
            with self.subTest(text=repr(text)):
                path.write_bytes(text.encode("utf-8"))
                try:
                    read_review_text(self.repo, path)
                    accepted = True
                except WorkflowError:
                    accepted = False
                self.assertEqual(accepted, baseline.offending(text) == 0)
                self.assertEqual(accepted, baseline.issue(text.encode("utf-8")) is None)


class ReviewReadabilityTest(WorkflowTestCase):
    """The write guard and the report apply the same character rule as read_review_text."""

    def test_write_refused_before_storing_and_repair_allowed(self):
        self.wf("requirements", "create", "--statement", "Respond within 200 ms", "--kind", "functional",
                "--priority", "high", "--source", "Owner")
        path = self.repo / baseline.PATH
        before = path.read_bytes()
        out = self.wf("requirements", "create", "--statement", "Respond quickly", "--kind", "functional",
                      "--priority", "high", "--source", "Owner", expect=1)
        self.assertIn("invisible formatting characters", out)
        self.assertEqual(before, path.read_bytes())
        store = EngineeringStore(self.repo)
        bad = store.create("REQ", requirement("Respond quickly"))
        report = json.loads(self.wf("requirements", "baseline"))
        self.assertEqual("unavailable", report["status"])
        self.assertTrue(report["usage"]["within_limits"])
        self.assertIn("approval review refuses", report["reason"])
        listed = report["resolution"]["records"]
        self.assertEqual([(bad["id"], "statement")], [(row["id"], row["field"]) for row in listed])
        self.assertTrue(listed[0]["command"].startswith(f"requirements edit {bad['id']} --expect-revision "))
        self.assertIn("--statement", listed[0]["command"])
        other = store.read("REQ-1")
        self.assertIn("invisible formatting", self.wf("requirements", "edit", "REQ-1", "--revision",
                                                      other["revision"], "--statement", "Still​bad", expect=1))
        self.wf("requirements", "edit", "REQ-1", "--revision", other["revision"], "--priority", "low")
        current = store.read(bad["id"])
        self.wf("requirements", "edit", bad["id"], "--expect-revision", current["revision"], "--statement",
                "Respond quickly")
        self.assertNotEqual("unavailable", json.loads(self.wf("requirements", "baseline"))["status"])


class BindingCliAndScopeTest(WorkflowTestCase):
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

    def interactive(self, respond):
        with patch("sys.stdin.isatty", return_value=True), patch("sys.stdout.isatty", return_value=True), \
                patch("builtins.input", side_effect=respond), patch("builtins.print"):
            return cmd_approve(self.args)

    def test_cli_a1_shows_baseline_status_and_review_command(self):
        EngineeringStore(self.repo).create("REQ", requirement())
        with self.assertRaises(WorkflowError) as caught:
            self.interactive(lambda _: "")
        message = str(caught.exception)
        self.assertIn("is draft: requirement baseline not approved. Review it with", message)
        self.assertIn(baseline.REVIEW, message)
        self.assertNotIn("Interactive approval refused", message)
        self.assertEqual({}, self.state()["approvals"])

    def test_cli_a1_bound_when_current(self):
        EngineeringStore(self.repo).create("REQ", requirement())
        approve_baseline(self.repo)
        self.interactive(lambda _: api._review_context(self.repo, "favorites", "spec").confirmation)
        self.assertEqual(1, self.state()["approvals"]["spec"]["baseline_version"])

    def test_not_applicable_locks_empty_store_without_creating_records(self):
        labels = []
        real = lock._acquire

        @contextlib.contextmanager
        def logged(path, timeout, label):
            labels.append(label)
            with real(path, timeout, label):
                yield
        with patch.object(lock, "_acquire", logged):
            self.wf("approve", "favorites", "spec", "--evidence", "Approve spec v1")
        self.assertEqual(["task 'favorites'", "task 'engineering/store'"], labels)
        self.assertFalse((self.repo / ".ai-dev-workflow/engineering").exists())
        self.assertNotIn("baseline_scope", self.state()["approvals"]["spec"])


class BaselineUsageTest(unittest.TestCase):
    def test_usage_warns_from_eighty_percent(self):
        self.assertFalse(baseline.usage(b"a\n" * 799)["warning"])
        self.assertTrue(baseline.usage(b"a\n" * 800)["warning"])
        self.assertEqual({"bytes": 0, "lines": 0}, {k: baseline.usage(None)[k] for k in ("bytes", "lines")})

    def test_guard_refuses_only_enlarging_writes_past_the_limit(self):
        big = b"a\n" * (baseline.MAX_LINES + 5)
        baseline.write_guard(b"a\n" * 10, None)
        with self.assertRaisesRegex(WorkflowError, "approval review limit"):
            baseline.write_guard(big, b"a\n" * 10)
        baseline.write_guard(big[:-2], big)
        baseline.write_guard(big, big)
        with self.assertRaisesRegex(WorkflowError, "requirements edit"):
            baseline.write_guard(big + b"a", big)
