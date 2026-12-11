# Audit: Evidence validity: F2.5.3

**Review independence:** subagent
**Reviewer:** Claude general-purpose subagent (model claude-sonnet-5-5), read-only, started with the diff and the approved spec and plan only, never shown the implementer's conclusions
**Reviewed scope:** `git diff f98221e..abf799d` of skills/, tests/, tools/, docs/ and CHANGELOG.md (the complete diff at the time of review), the approved spec and plan, and the recorded owner amendment of FR-12, FR-13, AC-11 and EC-10. Commits after the review (review fixes, Ruff and Mypy fixes, restoring pinned signatures and refusal text, the step-timestamp fix) were verified by their own paired tests, Ruff, Mypy, the full suite and CI, not by a second review; this is stated as a limitation in the report.

## Dimensions

- **A. Specification compliance:** The reviewer mapped FR and AC items and found one fail-open path (I1) and four semantic mismatches (I2 to I4 and the secret-name gap I5); all are fixed. FR-14 memoization covers records, approval status, the lock probe and the repository root but not the file snapshot (M4, deferred with measured figures).
- **B. Architecture compliance:** `store` does not import `core` (test_package passes); the memo lives in `infra/evalmemo.py`. No violation found.
- **C. Code quality:** Minor items only (M3, M7 fixed; the unreachable `invalidate()` before a docstring is recorded as a Minor note).
- **D. Security and privacy:** I5 (secret-like environment names) fixed; M1 and M2 (glob cost and newline names) fixed; no secret stored, no value stored for declared variables.
- **E. Edge cases:** I2, I3 and M6 fixed.
- **F. Regression risk:** No behavior change with nothing declared other than the listed CHANGELOG items; the CHANGELOG omissions the reviewer found were added.
- **G. Test adequacy:** The reviewer found three untested behaviors (parser baselines in shared runs, supplemental failure plus an unrelated edit, not-applicable under scope); tests were added in test_review_fixes. The no-op `rows_confirmed` helper was removed. A guard test for AC-18's named guards (environment difference, mode check, once-only count, row downgrade) remains partly indirect and is deferred.
- **H. Scope compliance:** No unapproved additions found.
- **I. Reliability and performance:** Lock ordering and the two 30 second deadlines verified; no lock is held while the check runs; no record-over-newer-result path found except I1. Performance figures are measured separately in the report.

## Project standards checklist

Ruff and Mypy (pinned 0.17.6 and 1.20.2) pass; the privacy scan reports no findings; the version check passes; no Python 3.10-only syntax in engine code (Mypy runs with python_version 3.9 and the Python 3.9 CI jobs pass).

## Findings

| ID | Severity | Dimension | Finding | Location | Disposition | Notes |
|----|----------|-----------|---------|----------|-------------|-------|
| F-1 | Important | A | A shared run records the primary's analyzer verdict in participants with a different analyzer baseline | api.py run_shared | Fixed | (reviewer id I1) `--also` now refuses a check with a parser; test_review_fixes |
| F-2 | Important | E | A later failed supplemental run on the same scoped inputs is forgotten after an unrelated edit | core/gates.py _later_failure | Fixed | (reviewer id I2) Compared by scoped identity in scoped mode; test_review_fixes |
| F-3 | Important | E | A not-applicable or blocked result can never be fresh for a scoped check | api.py run_check | Fixed | (reviewer id I3) Lenient entries record the current scope; test_review_fixes |
| F-4 | Important | A | The eliminated-executions counter over-counts per consuming operation | core/gates.py consumption_records | Fixed | (reviewer id I4) Keyed per check, scoped identity and fingerprint; test_evidence_counters updated |
| F-5 | Important | D | Secret-like environment variable names are accepted | core/scope.py | Fixed | (reviewer id I5) Names matching pass, secret, token, key, cred, auth, private, cert, session or cookie are refused; test_review_fixes |
| F-6 | Minor | I | A pathological accepted glob can make matching very slow | core/scope.py | Fixed | (reviewer id M1) Consecutive `**/` collapsed; at most 4 `**` and 12 `*` per pattern |
| F-7 | Minor | D | A file name with a newline escapes the `**` pattern | core/scope.py | Fixed | (reviewer id M2) DOTALL and end-of-string anchor |
| F-8 | Minor | E | `check` skips the delta-review verification the gates apply | api.py validate_task | Fixed | (reviewer id M3) Uses `audit_checked` |
| F-9 | Minor | I | The file snapshot is not memoized; status with declared scopes lists files about three times | api.py, core/gates.py | Deferred | (reviewer id M4) Measured warm `status` for 64 ADRs is 0.128 to 0.175 s; the 1 s objective is met; revisit when scopes are declared in large trees |
| F-10 | Minor | E | A toolchain or env declaration cannot be removed through the CLI | api.py _declare_scopes | Deferred | (reviewer id M5) Remove the declaration to return to whole-repository scope; documented remedy needs the owner to re-approve a smaller declaration |
| F-11 | Minor | E | A shared entry without a task field is accepted | core/gates.py _scope_verdict | Fixed | (reviewer id M6) Treated as stale; test_review_fixes |
| F-12 | Minor | C | The downgrade note is appended again on every code-only re-entry | core/rows.py | Fixed | (reviewer id M7) Not appended when already present |
| F-13 | Minor | D | The declaration approval record is not bound to the check command | core/scope.py | Deferred | (reviewer id M8) A rewritten command still goes through the F2.6.2 trust gate; an A0 attestation is not proof (documented) |
| F-14 | Minor | E | The shared-run capture of the latest result ignores supplemental runs | api.py _shared_context | Deferred | (reviewer id M9) A failing supplemental run in a participant during the run is not detected; the shared entry is still bound to its own task and generation |

## Remediation log

I1 to I5, M1 to M3, M6 and M7 were fixed in the commits after abf799d and covered by tests/test_review_fixes.py (6 cases) and the updated counters test. The targeted suites passed (125 tests), the full suite then found three pin failures that were intentional additive changes (public signatures of `check_freshness` and `regenerate_check_block`, the `init --update` refusal text, and `metrics` in the `close` result) and one test normalization (the new capture `head` fields); the signatures, text and `close` result were restored and the normalization added. GitHub CI then found a real defect on Windows Python 3.13 that the reviewer did not raise: a step mark and its checkpoint read the clock separately, so carry-over could fail across a second boundary on a slow runner. It was fixed with one timestamp and a paired test that fails without the fix. The final candidate commit 4ccc446 passed Ruff, Mypy and the full unit check, and CI 7 of 7.
