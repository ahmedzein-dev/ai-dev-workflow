# Audit: Process runner: F2.5.2

**Review independence:** subagent
**Reviewer:** general-purpose subagent of the Claude Code session (claude-sonnet-5-5), read-only; first review then a narrow re-review of the fixes
**Reviewed scope:** aidw/infra/process.py (new), aidw/core/checks.py, aidw/api.py (run_check), tests/test_process.py (new), tests/test_package.py, docs/security.md, docs/usage.md, docs/configuration.md, CHANGELOG.md; verification.md; approved spec v1 (6981b39f) and plan v1 (b79ecd6d)

## Dimensions

- **A. Specification compliance:** FR-1 to FR-13 and AC-1 to AC-17 are implemented and tested; the Windows paths ran on the Windows CI jobs. The disclosed plan deviation (Popen CREATE_SUSPENDED plus job object plus NtResumeProcess) was judged safe: it fails closed.
- **B. Architecture compliance:** infra/process.py imports only the standard library (asserted by test_package); checks.py is the only caller; no layer violation.
- **C. Code quality:** Linear control flow with one validation rule and one emergency-stop path; Ruff and Mypy at the pinned versions are clean.
- **D. Security and privacy:** No shell; messages name parameters, never env or input; no key handling; temporary output files are anonymous and closed on every path (documented in docs/security.md, no secure erasure claimed).
- **E. Edge cases:** Interrupts, attach failures, unconfirmed cleanup, invalid parameters and UTF-8 head/tail boundaries (2000 randomized cases by the reviewer) are handled; final read time is excluded from the timeout and documented.
- **F. Regression risk:** execute keeps its four-value contract and error texts; all existing check, analyzer, evidence, state-store, package and docs tests pass unchanged; help golden unchanged.
- **G. Test adequacy:** Real-program tests for each AC plus fault injection and end-to-end run_check tests. Gaps: forced Windows API failures are only covered by the platform-neutral injection; the 8x memory worst case is documented but only bounded (under 10x) by test.
- **H. Scope compliance:** No unapproved additions; no new command, option or help text.
- **I. Reliability and performance:** Every stop path is bounded by the grace period plus 2 seconds; measured overhead 23.2 ms against 18.0 ms median; 200 MB output peaks at 65 MiB against 401 MiB before (macOS, Python 3.13).

## Project standards checklist

The project has no standards files for this area; PROJECT.md audit checklist items on tests, documentation and records are met (tests, usage guide, security reference, CHANGELOG, verification matrix).

## Findings

Severity is Critical, Important or Minor. Disposition is Open, Fixed (and re-verified), Accepted (quote the
user's words in Notes) or Deferred (Minor only). If the review found nothing, write the line
"No findings." instead of table rows.

| ID | Severity | Dimension | Finding | Location | Disposition | Notes |
|----|----------|-----------|---------|----------|-------------|-------|
| F-1 | Important | C | Empty argument or out-of-range timeout_s raised out of run_check | core/checks.py execute_detailed | Fixed | Caught and recorded as an error; empty later arguments allowed; tests added |
| F-2 | Important | I | Interrupt during the grace period or attach left the tree running | infra/process.py run_process | Fixed | One BaseException path with emergency stop; two interrupt tests |
| F-3 | Important | A | run_check keeps the execute seam (fail-open only with a test double) | api.py run_check | Fixed | Seam kept because AC-8 requires the existing doubles; the real runner is now tested through run_check end to end; reviewer accepted |
| F-4 | Important | G | Memory claim inaccurate (worst case about 8x the cap) | docs/security.md | Fixed | Docs state the measured worst case; non-ASCII memory test added |
| F-5 | Important | G | Interruption and containment tests vacuous or timing-fragile | tests/test_process.py | Fixed | Rewritten with unconditional assertions and longer timeouts |
| F-6 | Important | I | Final output read not covered by the timeout | infra/process.py | Fixed | Documented in docs/security.md; the read is bounded by what the program wrote within its timeout |
| F-7 | Minor | C | Start-error wording, Windows handle release after a failed stop, zombie after emergency stop | infra/process.py | Fixed | Wording restored to the system text; handle closed only after exit; leader reaped after an emergency stop |
| F-8 | Minor | G | Windows handle-count test helper used ctypes without argtypes (found by the first Windows CI run) | tests/test_process.py | Fixed | argtypes and restype set; re-run locally and in CI |
| F-11 | Minor | G | test_staleness.test_one_megabyte_input_stays_fast used a fixed 0.5 s wall-clock limit and failed twice on macOS CI (0.57 s) with staleness.py unchanged; baseline and candidate time identically (0.19 s for the slowest input, linear scaling 8.0 to 8.2) | tests/test_staleness.py | Fixed | Separate commit 09d29a4: machine-relative checks (super-linear and constant-factor, best of three); a 10x constant slowdown and a quadratic slowdown both fail it |
| F-9 | Minor | I | POSIX hosts whose init does not reap orphans may show zombies as group members | infra/process.py | Deferred | Fails closed (cleanup_failed); documented in docs/security.md; recorded in the findings register at integration |
| F-10 | Minor | G | Forced Windows API failures are not tested through patched ctypes calls; the 8x memory case is only bounded by test | tests/test_process.py | Deferred | Recorded in the findings register at integration |
| F-1 | Important | C | Empty argument or out-of-range timeout_s raised out of run_check | core/checks.py execute_detailed | Fixed | Caught and recorded as an error; empty later arguments allowed; tests added |
| F-2 | Important | I | Interrupt during the grace period or attach left the tree running | infra/process.py run_process | Fixed | One BaseException path with emergency stop; two interrupt tests |
| F-3 | Important | A | run_check keeps the execute seam (fail-open only with a test double) | api.py run_check | Fixed | Seam kept because AC-8 requires the existing doubles; the real runner is now tested through run_check end to end; reviewer accepted |
| F-4 | Important | G | Memory claim inaccurate (worst case about 8x the cap) | docs/security.md | Fixed | Docs state the measured worst case; non-ASCII memory test added |
| F-5 | Important | G | Interruption and containment tests vacuous or timing-fragile | tests/test_process.py | Fixed | Rewritten with unconditional assertions and longer timeouts |
| F-6 | Important | I | Final output read not covered by the timeout | infra/process.py | Fixed | Documented in docs/security.md; the read is bounded by what the program wrote within its timeout |
| F-7 | Minor | C | Start-error wording, Windows handle release after a failed stop, zombie after emergency stop | infra/process.py | Fixed | Wording restored to the system text; handle closed only after exit; leader reaped after an emergency stop |
| F-8 | Minor | G | Windows handle-count test helper used ctypes without argtypes (found by the first Windows CI run) | tests/test_process.py | Fixed | argtypes and restype set; re-run locally and in CI |
| F-11 | Minor | G | test_staleness.test_one_megabyte_input_stays_fast used a fixed 0.5 s wall-clock limit and failed twice on macOS CI (0.57 s) with staleness.py unchanged; baseline and candidate time identically (0.19 s for the slowest input, linear scaling 8.0 to 8.2) | tests/test_staleness.py | Fixed | Separate commit 09d29a4: machine-relative checks (super-linear and constant-factor, best of three); a 10x constant slowdown and a quadratic slowdown both fail it |
| F-9 | Minor | I | POSIX hosts whose init does not reap orphans may show zombies as group members | infra/process.py | Deferred | Fails closed (cleanup_failed); documented in docs/security.md; recorded in the findings register at integration |
| F-10 | Minor | G | Forced Windows API failures are not tested through patched ctypes calls; the 8x memory case is only bounded by test | tests/test_process.py | Deferred | Recorded in the findings register at integration |
| F-1 | Important | C | Empty argument or out-of-range timeout_s raised out of run_check | core/checks.py execute_detailed | Fixed | Caught and recorded as an error; empty later arguments allowed; tests added |
| F-2 | Important | I | Interrupt during the grace period or attach left the tree running | infra/process.py run_process | Fixed | One BaseException path with emergency stop; two interrupt tests |
| F-3 | Important | A | run_check keeps the execute seam (fail-open only with a test double) | api.py run_check | Fixed | Seam kept because AC-8 requires the existing doubles; the real runner is now tested through run_check end to end; reviewer accepted |
| F-4 | Important | G | Memory claim inaccurate (worst case about 8x the cap) | docs/security.md | Fixed | Docs state the measured worst case; non-ASCII memory test added |
| F-5 | Important | G | Interruption and containment tests vacuous or timing-fragile | tests/test_process.py | Fixed | Rewritten with unconditional assertions and longer timeouts |
| F-6 | Important | I | Final output read not covered by the timeout | infra/process.py | Fixed | Documented in docs/security.md; the read is bounded by what the program wrote within its timeout |
| F-7 | Minor | C | Start-error wording, Windows handle release after a failed stop, zombie after emergency stop | infra/process.py | Fixed | Wording restored to the system text; handle closed only after exit; leader reaped after an emergency stop |
| F-8 | Minor | G | Windows handle-count test helper used ctypes without argtypes (found by the first Windows CI run) | tests/test_process.py | Fixed | argtypes and restype set; re-run locally and in CI |
| F-9 | Minor | I | POSIX hosts whose init does not reap orphans may show zombies as group members | infra/process.py | Deferred | Fails closed (cleanup_failed); documented in docs/security.md; recorded in the findings register at integration |
| F-10 | Minor | G | Forced Windows API failures are not tested through patched ctypes calls; the 8x memory case is only bounded by test | tests/test_process.py | Deferred | Recorded in the findings register at integration |
| F-1 | Important | C | Empty argument or out-of-range timeout_s raised out of run_check | core/checks.py execute_detailed | Fixed | Caught and recorded as an error; empty later arguments allowed; tests added |
| F-2 | Important | I | Interrupt during the grace period or attach left the tree running | infra/process.py run_process | Fixed | One BaseException path with emergency stop; two interrupt tests |
| F-3 | Important | A | run_check keeps the execute seam (fail-open only with a test double) | api.py run_check | Fixed | Seam kept because AC-8 requires the existing doubles; the real runner is now tested through run_check end to end; reviewer accepted |
| F-4 | Important | G | Memory claim inaccurate (worst case about 8x the cap) | docs/security.md | Fixed | Docs state the measured worst case; non-ASCII memory test added |
| F-5 | Important | G | Interruption and containment tests vacuous or timing-fragile | tests/test_process.py | Fixed | Rewritten with unconditional assertions and longer timeouts |
| F-6 | Important | I | Final output read not covered by the timeout | infra/process.py | Fixed | Documented in docs/security.md; the read is bounded by what the program wrote within its timeout |
| F-7 | Minor | C | Start-error wording, Windows handle release after a failed stop, zombie after emergency stop | infra/process.py | Fixed | Wording restored to the system text; handle closed only after exit; leader reaped after an emergency stop |
| F-8 | Minor | I | POSIX hosts whose init does not reap orphans may show zombies as group members | infra/process.py | Deferred | Fails closed (cleanup_failed); documented in docs/security.md; recorded in the findings register at integration |
| F-9 | Minor | G | Windows containment branches and the 8x case not exercised by tests | tests/test_process.py | Deferred | Windows branches are proven only by the Windows CI job (AC-10, AC-12 Not Verified until then); recorded in the findings register at integration |
| F-1 | Important | C | Empty argument or out-of-range timeout_s raised out of run_check | core/checks.py execute_detailed | Fixed | Caught and recorded as an error; empty later arguments allowed; tests added |
| F-2 | Important | I | Interrupt during the grace period or attach left the tree running | infra/process.py run_process | Fixed | One BaseException path with emergency stop; two interrupt tests |
| F-3 | Important | A | run_check keeps the execute seam (fail-open only with a test double) | api.py run_check | Fixed | Seam kept because AC-8 requires existing doubles; real runner now tested through run_check end to end; reviewer accepted |
| F-4 | Important | G | Memory claim inaccurate (worst case about 8x the cap) | docs/security.md | Fixed | Docs state the measured worst case; non-ASCII memory test added |
| F-5 | Important | G | Interruption and containment tests vacuous or timing-fragile | tests/test_process.py | Fixed | Rewritten with unconditional assertions and longer timeouts |
| F-6 | Important | I | Final output read not covered by the timeout | infra/process.py | Fixed | Documented in docs/security.md; the read is bounded by what the program wrote within its timeout |
| F-7 | Minor | C | Start-error wording and Windows handle release after a failed stop | infra/process.py | Fixed | Wording restored to the system text; handle closed only after exit; zombie reaped after an emergency stop |
| F-8 | Minor | I | POSIX hosts whose init does not reap orphans may show zombies as group members | infra/process.py | Deferred | Fails closed (cleanup_failed); documented in docs/security.md; recorded in the findings register at integration |
| F-9 | Minor | G | Windows containment branches and the 8x case not exercised by tests | tests/test_process.py | Deferred | Windows branches are proven only by the Windows CI job (AC-10, AC-12 Not Verified until then); recorded in the findings register at integration |

## Remediation log

F-1 to F-7 were fixed after the first review and confirmed by a narrow re-review (no blocking findings). F-8 was found by the first Windows CI run and fixed. F-11 (an unstable timing assertion in an existing test, outside the F2.5.2 code) was root-caused, corrected in its own commit and re-verified. After the fixes the full unit suite (732 tests) and the privacy scan were re-run on the final source and passed (code fingerprint e8c33ea9c6); Ruff and Mypy are clean.
