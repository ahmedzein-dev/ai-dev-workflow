"""F2.5.3 guard-removal checks (plan S13, AC-18, AC-19): each paired test must fail when the guard it protects is removed.

For every guard, the named regression test is run once with the guard replaced by a permissive version; the test must
fail. A test that still passes would not be protecting that guard."""
from __future__ import annotations

import io
import contextlib
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts the engine on the path when this module runs alone)
from aidw import api
from aidw.core import gates
from aidw.core import rows as rows_core


class WitnessResult(unittest.TextTestResult):
    """Inspect the actual assertion frame. Never infer the verdict from printed output."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.witnesses = []

    def capture(self, test, err):
        import linecache
        if err[0] is not AssertionError:
            return
        frame = err[2]
        while frame:
            code = frame.tb_frame.f_code
            if (code.co_name == test._testMethodName and frame.tb_frame.f_locals.get("self") is test
                    and "# mutation-witness" in linecache.getline(code.co_filename, frame.tb_lineno)):
                self.witnesses.append(test.id())
            frame = frame.tb_next

    def addFailure(self, test, err):
        self.capture(test, err)
        super().addFailure(test, err)

    def addSubTest(self, test, subtest, err):
        if err is not None:
            self.capture(test, err)
        super().addSubTest(test, subtest, err)


def survives(test_id: str, *patches) -> bool:
    """True when the named test still passes with every patch applied (that is, the guard is not protected)."""
    suite = unittest.defaultTestLoader.loadTestsFromName(test_id)
    import os
    with contextlib.ExitStack() as stack:
        stack.enter_context(mock.patch.dict(os.environ, AIDW_MUTATION_TEST="1"))
        for patch in patches:
            stack.enter_context(patch)
        result = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0, failfast=True,
                                         resultclass=WitnessResult).run(suite)
    if (result.testsRun != 1 or result.errors or result.skipped or result.expectedFailures or
            result.unexpectedSuccesses):
        raise AssertionError(f"Inconclusive mutation of {test_id}: {result.errors or result.skipped}")
    if result.wasSuccessful():
        return True
    if len(result.failures) != 1 or result.witnesses != [test_id]:
        raise AssertionError(f"Unexpected assertion for {test_id}: {result.failures}")
    case, trace = result.failures[0]
    if test_id.endswith(".test_each_failing_item_is_refused_by_name"):
        if case.id() != test_id + " [names no audit]" or "FINAL_REPORT exited 0" not in trace:
            raise AssertionError(f"Unexpected delta verdict: {case.id()} {trace}")
    elif case.id() != test_id or ("test_a_stale_wrong" in test_id and "AUDIT exited 0" not in trace):
        raise AssertionError(f"Wrong mutation target: {case.id()} {trace}")
    return False


class GuardRemovalTest(unittest.TestCase):
    def assertProtected(self, test_id: str, *patches) -> None:
        # The unpatched test passes ...
        baseline = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(unittest.defaultTestLoader.loadTestsFromName(test_id))
        self.assertTrue(baseline.testsRun == 1 and baseline.wasSuccessful() and not baseline.skipped and not baseline.expectedFailures, f"{test_id} must pass first")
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

    def test_a_declaration_must_match_the_digest_of_its_approval_record(self):
        self.assertProtected("test_scoped_freshness.ScopedFreshnessTest.test_a_declaration_changed_to_another_scope_after_approval_is_not_used",
                             mock.patch.object(gates, "record_matches", lambda *a, **k: True))

    def test_a_result_must_match_its_recorded_scope_identity(self):
        self.assertProtected("test_scoped_freshness.ScopedFreshnessTest.test_a_change_outside_the_declaration_keeps_the_result_fresh_and_a_change_inside_stales_it",
                             mock.patch.object(gates, "scope_identity_matches", lambda *a, **k: True))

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

    # --- corrections task (AC-18 complete): each guard removed alone must fail its paired test -----------------------

    def test_a_result_under_the_other_scope_mode_is_never_accepted(self):
        self.assertProtected("test_acceptance_corrections.ScopeModeTest.test_a_scoped_result_is_not_accepted_once_the_scope_is_whole_again",
                             mock.patch.object(gates, "mode_compatible", lambda *a, **k: True))

    def test_a_listed_tool_difference_stales_the_result(self):
        from aidw.core import scope as scope_core
        self.assertProtected("test_scoped_freshness.EnvironmentScopeTest.test_a_listed_tool_change_without_any_file_change_stales_the_result_and_an_unlisted_one_does_not",
                             mock.patch.object(scope_core, "environment_difference", lambda *a, **k: ("same", None)))

    def test_a_participant_is_revalidated_under_its_lock(self):
        self.assertProtected("test_shared_run.SharedRunTest.test_a_newer_independent_result_is_never_superseded_by_the_shared_entry",
                             mock.patch.object(api, "_participant_unchanged", lambda *a, **k: True))

    def test_a_counter_record_is_written_once_per_key(self):
        def every_time(bucket, key, value):
            bucket[f"{key}#{len(bucket)}"] = value
        self.assertProtected("test_acceptance_corrections.OnceOnlyCounterTest.test_writing_the_same_consumption_twice_adds_nothing",
                             mock.patch.object(api, "_record_once", every_time))

    def test_judgment_rows_are_downgraded_on_a_code_only_change(self):
        self.assertProtected("test_evidence_contexts.RetiredReentryTest.test_a_code_only_change_downgrades_judgment_rows_keeps_check_backed_rows_and_archives",
                             mock.patch.object(rows_core, "downgrade_rows", lambda lines, table, note: (list(lines), False)))

    def test_a_mutating_boundary_never_receives_a_memoized_snapshot(self):
        from aidw.store import lock
        self.assertProtected("test_acceptance_corrections.SnapshotMemoTest.test_a_mutating_boundary_inside_an_evaluation_never_receives_the_memo",
                             mock.patch.object(lock, "invalidate", lambda: None))

    def test_a_scope_approval_is_bound_to_the_command(self):
        self.assertProtected("test_acceptance_corrections.CommandBindingTest.test_a_command_change_drops_the_scope_and_changing_it_back_restores_it",
                             mock.patch.object(gates, "command_binding_holds", lambda *a, **k: True))

    def test_a_newer_supplemental_result_excludes_the_participant(self):
        def old_behaviour(state, check_id):
            return next((e for e in reversed(state["checks"]) if e["id"] == check_id and
                         e.get("kind", "result") == "result" and not e.get("supplemental")), None)
        self.assertProtected("test_acceptance_corrections.SupplementalSharedRunTest.test_a_newer_supplemental_failure_during_the_execution_excludes_the_participant",
                             mock.patch.object(api, "_latest_for_capture", old_behaviour))


if __name__ == "__main__":
    unittest.main()
