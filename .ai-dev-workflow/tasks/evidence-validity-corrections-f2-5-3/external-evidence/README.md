# External verification evidence (not engine-recorded)

These runs were executed directly with `python3 -m unittest`, NOT through `workflow.py run`, because the `unit` and
`privacy` check commands are not owner-confirmed on this machine (`workflow.py trust` shows both as `new`). They are
therefore NOT engine-recorded evidence, do not satisfy a required check, and are never counted as Passed in the
acceptance matrix. Formal, engine-recorded verification is deferred to Foundation Recovery consolidation.

Candidate: working tree on branch phase-2/f2-5-3-evidence-validity, HEAD 7248519 plus uncommitted corrections S1-S9.
Date: 2026-12-11.

| # | Command (cwd) | Result |
|---|---------------|--------|
| 1 | `python3 -m unittest discover -s tests -p test_acceptance_corrections.py` (repo root) | 30 tests, OK, 126.3 s (run1 log) |
| 2 | `python3 -m unittest test_evidence_mutations test_scoped_freshness test_shared_run test_eval_context test_evidence_counters` (tests/) | 74 tests, 1 FAILURE, 543.8 s (run2 log, local account path redacted during consolidation) |
| 3 | `python3 -m unittest test_eval_context test_acceptance_corrections` (tests/), after the fix below | 40 tests, OK, 137.2 s (output observed in session, no log file) |
| 4 | `mypy` (repo root) | "No issues found" (observed before the fix; not rerun after it) |
| 5 | `ruff check .` (ruff 0.17.6, from an existing venv) | "All checks passed!" (run after the fix) |

## Failure in run 2 and its fix

`test_eval_context.EvaluationCaseTest.test_approval_status_is_evaluated_once_per_scope_in_an_evaluation_and_returns_independent_copies`
failed (`1 != 2`). The same test passes on the 7248519 export. Cause: S1 made `store.lock.locked_records` call
`invalidate()` on every acquisition; `generic_approvals._status` takes that lock only to read, so the first status
call switched memoization off for the rest of the evaluation. Fix: `locked_records(..., reading=False)` skips the
invalidation when `reading=True`; `EngineeringStore._locked(reading=)` passes it through and `_status` uses
`reading=True`. Every mutating or confirming boundary keeps the default and still invalidates (the
`test_a_mutating_boundary_inside_an_evaluation_never_receives_the_memo` test is in run 3 and passes).

## Not run (deferred)

The full `unit` suite, the `privacy` check, the scenario script on the final candidate, the other modules after the
fix (test_evidence_mutations, test_scoped_freshness, test_shared_run, test_evidence_counters were not rerun because
the fix touches only the read-only lock option), hosted CI, and the engine-recorded S10 and S12 results.

## After the independent review (same day)

| # | Command (cwd tests/) | Result |
|---|----------------------|--------|
| 6 | `python3 -m unittest test_acceptance_corrections test_evidence_mutations test_scoped_freshness test_shared_run test_evidence_counters test_eval_context test_scope test_review_fixes test_golden test_behaviour_pins` | 157 tests, 156 OK, 1 FAILURE, 795 s: the new record-match mutant test did not distinguish its guard |
| 7 | `python3 -m unittest` on the replacement record-digest test, the mutant for it and the existing record-presence mutant | 3 tests, OK, 32.8 s |
| 8 | `mypy` (venv of another checkout) and `ruff check .`, after the last edit | no issues; all checks passed |

Not rerun after the last two edits (a one-line `assert isinstance(record, dict)` for mypy and the replacement test): the
other 154 tests of run 6. Those edits cannot change their outcome except through `approved_declaration`, whose
behavior is unchanged.

## Consolidated provenance

The approved local trust confirmation and consolidated verification are tracked in the active task records. These original targeted runs remain external evidence. The run 2 transcript was copied from the original commit with only its local account path redacted. Its test result, elapsed time, and failure message are unchanged.
