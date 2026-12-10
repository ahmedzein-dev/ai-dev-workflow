"""F2.5.3 guard-removal checks (plan S13, AC-18, AC-19): each paired test must fail when the guard it protects is removed.

For every guard, the named regression test is run once with the guard replaced by a permissive version; the test must
fail. A test that still passes would not be protecting that guard."""
from __future__ import annotations

import io
import unittest
from unittest import mock

from aidw import api
from aidw.core import gates
from aidw.core import rows as rows_core


def survives(test_id: str, *patches) -> bool:
    """True when the named test still passes with every patch applied (that is, the guard is not protected)."""
    suite = unittest.defaultTestLoader.loadTestsFromName(test_id)
    stack = [p.start() for p in patches]
    try:
        result = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)
    finally:
        mock.patch.stopall()
    assert stack is not None
    return result.wasSuccessful()


class GuardRemovalTest(unittest.TestCase):
    def assertProtected(self, test_id: str, *patches) -> None:
        # The unpatched test passes ...
        baseline = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(unittest.defaultTestLoader.loadTestsFromName(test_id))
        self.assertTrue(baseline.wasSuccessful(), f"{test_id} must pass first")
        # ... and fails once the guard is gone.
        self.assertFalse(survives(test_id, *patches), f"{test_id} still passes without its guard")

    def test_the_token_must_match_the_current_fingerprint(self):
        self.assertProtected("test_evidence_contexts.CodeOnlyChangeTest.test_a_stale_wrong_or_malformed_token_grants_nothing",
                             mock.patch.object(rows_core, "has_token", lambda *a, **k: True))

    def test_a_declaration_needs_its_approval_record(self):
        def permissive(cfg, check):
            from aidw.core import scope
            return (scope.declaration_of(check), None) if check.get("depends_on") else (None, None)
        self.assertProtected("test_scoped_freshness.ScopedFreshnessTest.test_a_hand_edited_declaration_without_a_matching_record_is_ignored",
                             mock.patch.object(gates, "approved_declaration", permissive),
                             mock.patch.object(api, "approved_declaration", permissive))

    def test_a_result_must_match_its_recorded_scope_identity(self):
        self.assertProtected("test_scoped_freshness.ScopedFreshnessTest.test_a_change_outside_the_declaration_keeps_the_result_fresh_and_a_change_inside_stales_it",
                             mock.patch.object(gates, "_scope_verdict", lambda *a, **k: "fresh"))

    def test_a_shared_entry_must_not_replace_a_newer_independent_result(self):
        real = api._shared_context

        def blind(*a, **k):
            context = real(*a, **k)
            context["latest"] = None
            context["invocation"] = None
            return context
        self.assertProtected("test_shared_run.SharedRunTest.test_a_newer_independent_result_is_never_superseded_by_the_shared_entry",
                             mock.patch.object(api, "_shared_context", blind))

    def test_a_delta_review_is_verified(self):
        self.assertProtected("test_delta_review.DeltaReviewTest.test_each_failing_item_is_refused_by_name",
                             mock.patch.object(gates, "delta_problems", lambda *a, **k: []))

    def test_only_the_two_baseline_cases_count_as_eliminations(self):
        real = gates.consumption_records

        def everything(*a, **k):
            consumed, _ = real(*a, **k)
            return consumed, {k_: {"check": v["check"], "reason": "x", "duration_s": 1.0} for k_, v in consumed.items()}
        self.assertProtected("test_evidence_counters.CounterTest.test_ordinary_consumption_of_a_fresh_result_is_not_an_elimination",
                             mock.patch.object(api, "consumption_records", everything))

    def test_a_write_boundary_ends_memoization(self):
        from aidw.infra import evalmemo
        self.assertProtected("test_eval_context.MemoTest.test_a_write_boundary_ends_memoization_for_the_rest_of_the_invocation",
                             mock.patch.object(evalmemo, "invalidate", lambda: None),
                             mock.patch("aidw.core.eval_context.invalidate", lambda: None))


if __name__ == "__main__":
    unittest.main()
