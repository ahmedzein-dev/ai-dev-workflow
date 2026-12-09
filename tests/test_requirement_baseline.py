"""Requirement baseline: size bound, derived target status, report and spec-approval binding."""
from __future__ import annotations

from helpers import WorkflowTestCase
from aidw.core import baseline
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
