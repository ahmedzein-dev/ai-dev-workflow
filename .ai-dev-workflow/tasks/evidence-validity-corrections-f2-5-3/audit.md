# Audit: F2.5.3 acceptance corrections and verification efficiency

**Review independence:** subagent
**Reviewer:** Claude general-purpose subagent started in a fresh context (it did not write the code); read-only review of every change since abf799d. It ran no lifecycle command.
**Reviewed scope:** `git diff abf799d HEAD`, the uncommitted working tree (`git diff HEAD` and `tests/test_acceptance_corrections.py`), the approved spec (f9ab8b22) and plan (c814393e).

## Dimensions

- **A. Specification compliance:** FR-1 snapshot memo complete; the clause "each scoped identity once per key" was missing (R-5, fixed). FR-2, FR-3 (legacy records not honored, not converted), FR-4, FR-7 arithmetic and bounds, FR-8 reviewed; FR-6b noisy (R-1, fixed); FR-5 record-match guard not extracted (R-2, fixed).
- **B. Architecture compliance:** store does not import core; pure logic stays in `core/scope.py`. Deviations noted: memo helpers live in `infra/gitutil.py` rather than `infra/evalmemo.py` (documented, harmless); one protected-file edit (R-3, reverted).
- **C. Code quality:** clear; a dead branch and an interleaved import in `api.py` (R-16, dead branch fixed) and the pipe-splitting bug (R-1, fixed).
- **D. Security and privacy:** no new secret exposure; scope removal that drops environment checks needs owner words; trust untouched. Glob matching time was not bounded (R-4, fixed with a linear matcher).
- **E. Edge cases:** `ID=,` ambiguity (R-6, fixed); same-second latest-result identity (R-12, deferred, theoretical).
- **F. Regression risk:** golden help, pinned signatures and refusal texts untouched; new keys are additive. Advisory printed before the trust gate (R-11, deferred).
- **G. Test adequacy:** guard-removal tests were mostly real; gaps R-2, R-7, R-8 fixed; R-9, R-10, R-13 (hook path) deferred.
- **H. Scope compliance:** within the five mandated corrections plus the advisory and table check; the protected `core/generic_approvals.py` edit and `store/engineering.py` edit were reverted (R-3).
- **I. Reliability and performance:** memo invalidation reviewed; no path found where a stale snapshot reaches a mutating or confirming boundary. Glob time (R-4) fixed; double history read (R-11) deferred.

## Project standards checklist

No project standards files are configured (`standards: []` in config.json). The Constraints of the approved spec were checked: protected files (trust gate, process runner, approval authenticity, `core/generic_approvals.py`) are unchanged from HEAD; the closed task's records are untouched; no push, tag, release or installed-engine replacement.

## Findings

The original findings table records 16 findings: 5 Important (R-1 through R-5) and 11 Minor (R-6 through R-16), with no Critical findings. These are the original severities. Consolidation uses the record parser’s F-prefix; the number is unchanged.

| ID | Severity | Dimension | Finding | Location | Disposition | Notes |
|----|----------|-----------|---------|----------|-------------|-------|
| F-1 | Important | C/E/A | `table_problems` split on escaped pipes and flagged optional and ad-hoc rows as stale | core/checks.py, api.py | Fixed (and re-verified) | Escaped-pipe split, `judged` ids; 3 tests |
| F-2 | Important | G | Record-match guard not a named function; its mutant removed more than that guard | core/gates.py, tests/test_evidence_mutations.py | Fixed (and re-verified) | `record_matches`; new test with a record that exists but approves another scope; mutant fails without the guard |
| F-3 | Important | H | Edits to protected `core/generic_approvals.py` and out-of-plan `store/engineering.py` | core/generic_approvals.py, store/engineering.py | Fixed (and re-verified) | Both reverted to HEAD. Reads are now recognized inside `evalmemo.memoized` (`computing()`), used by `store/lock.py` (declared in S1); no parameter, no protected file touched |
| F-4 | Important | D/I | 12-star glob could take seconds to minutes (backtracking regex) | core/scope.py | Fixed (and re-verified) | Linear state-set matcher behind the same `.match`; 60,000 random patterns agree with the old regex; worst case under 1 s tested |
| F-5 | Important | A | Scoped identity not memoized (FR-1) | core/gates.py | Fixed (and re-verified) | `current_scope` memoized per check, record, fingerprint and environment; copy on read; spy test |
| F-6 | Minor | E | `unit=,` or `unit= ` removed a declaration | api.py | Fixed (and re-verified) | Only an exactly empty value removes |
| F-7 | Minor | G | Participant mutant patched two guards | tests/test_evidence_mutations.py | Fixed (and re-verified) | Second patch dropped; still fails alone |
| F-8 | Minor | G | Shared-entry elimination write bypassed the once-only guard | api.py | Fixed (and re-verified) | Uses `_record_once` |
| F-13 | Minor | G | No test of the `reading`/lock semantics | tests | Fixed | The real prompt hook exercises the read-only path with one snapshot and unchanged records. |
| F-16 | Minor | C | Dead branch in `_declare_scopes` | api.py | Deferred | The dead branch was removed by the original correction. Remaining cosmetic cleanup is deferred. |
| F-9 | Minor | G | Trust independence tested by implementation | tests/test_acceptance_corrections.py | Fixed | Confirm and revoke use the real trust flow against an isolated account fixture. The scope approval stays current. |
| F-10 | Minor | G | Timeout-blocked message untested; blocked entries do not store `timeout_s` | api.py | Fixed | The timeout fixture confirms the blocked reason and configured threshold in the new record. |
| F-11 | Minor | I/F | Advisory read twice per run and printed before the trust gate | cli/commands.py, api.py | Fixed | One advisory read, after trust and before execution. The timeout fixture asserts the read count. |
| F-12 | Minor | E | Latest-result identity is second-granular | api.py | Fixed | Shared capture compares the complete result and its check history position. An identical same-second append excludes the participant. |
| F-14 | Minor | A/G | SC-6 lacks a stale-required assertion and reads a constant duration | tools/measure_evidence_scenarios.py | Fixed | SC-6 now asserts required freshness before and after the final full run and reads the estimate duration from the original recorded run. The focused synthetic replay passed. Final SC-1 to SC-6 reconciliation is pending. |
| F-15 | Minor | E | POSIX tokenization can collide on backslash-only path differences | core/scope.py | Fixed | The reproduction confirms equal POSIX tokens and different Windows arguments. Bind both supported tokenizations. Posix-only scope bindings require renewal. |

## Remediation log

Fixes made after the review, all in the working tree (nothing committed or pushed):
- R-1, R-2, R-4, R-5, R-6, R-7, R-8, R-13 (part), R-16 (part) as listed; R-3 reverted `core/generic_approvals.py` and `store/engineering.py` to HEAD and replaced the `reading` parameter with `evalmemo.computing()`.
- An earlier regression found by the targeted run (read-only approval status ended the memo) is fixed by the same `computing()` mechanism.

Re-verification, run directly with `python3 -m unittest` and NOT recorded by the engine (trust for `unit` and `privacy` is unconfirmed on this machine): the affected modules (test_acceptance_corrections, test_evidence_mutations, test_scoped_freshness, test_shared_run, test_evidence_counters, test_eval_context, test_scope, test_review_fixes, test_golden, test_behaviour_pins) ran 157 tests; 156 passed and one failed, the new record-match mutant (its paired test did not distinguish the guard). That test was replaced with one that does, and the three tests around it were rerun: OK. `ruff check .` and mypy (83 source files) are clean after the last edit. The full suite, the privacy check and hosted CI were not run (deferred to Foundation Recovery consolidation).
