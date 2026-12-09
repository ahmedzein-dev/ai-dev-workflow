"""Requirement baseline: size bound, derived target status, report and spec-approval binding."""
from __future__ import annotations

import json

from helpers import FILLED_SPEC, WorkflowTestCase
from aidw.core import baseline
from aidw.core import generic_approvals as approvals
from aidw.core.approval_review import read_review_text
from aidw.errors import WorkflowError
from aidw.store.engineering import EngineeringStore

WORDS = "measured response budget "


def requirement(statement: str = "Respond within the budget", kind: str = "non-functional") -> dict:
    return {"statement": statement, "kind": kind, "source": "Owner request", "priority": "high"}


class BaselineLimitTest(WorkflowTestCase):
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

    def test_usage_warns_from_eighty_percent(self):
        self.assertFalse(baseline.usage(b"a\n" * 799)["warning"])
        self.assertTrue(baseline.usage(b"a\n" * 800)["warning"])
        self.assertEqual({"bytes": 0, "lines": 0}, {k: baseline.usage(None)[k] for k in ("bytes", "lines")})

    def test_guard_refuses_only_enlarging_writes_past_the_limit(self):
        big = b"a\n" * (baseline.MAX_LINES + 5)
        baseline.size_guard(b"a\n" * 10, None)
        with self.assertRaisesRegex(WorkflowError, "approval review limit"):
            baseline.size_guard(big, b"a\n" * 10)
        baseline.size_guard(big[:-2], big)
        baseline.size_guard(big, big)
        with self.assertRaisesRegex(WorkflowError, "requirements edit"):
            baseline.size_guard(big + b"a", big)

    def test_store_guard_leaves_file_unchanged_and_allows_shrinking(self):
        store = EngineeringStore(self.repo)
        first = store.create("REQ", requirement(WORDS * 1200))
        second = store.create("REQ", requirement(WORDS * 1200))
        path = self.repo / baseline.PATH
        before = path.read_bytes()
        with self.assertRaisesRegex(WorkflowError, "Nothing was written"):
            store.create("REQ", requirement(WORDS * 1000), guard=baseline.size_guard)
        self.assertEqual(before, path.read_bytes())
        self.assertTrue(baseline.usage(before)["within_limits"])
        current = store.read(first["id"])
        store.update(first["id"], current["revision"], requirement("Respond within 200 ms"),
                     guard=baseline.size_guard)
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
