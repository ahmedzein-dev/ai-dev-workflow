# Final Report: Process runner: F2.5.2

## 1. Overall Status

**Status:** Completed

Every AC, EC and Done-when item is Passed. The full unit suite (732 tests), the privacy scan, Ruff and Mypy pass locally, and CI run 48465459531 on the exact candidate (1e9bbd2) passed on lint, Ubuntu, macOS and Windows with Python 3.9 and 3.13. The independent review (subagent, with a narrow re-review of its fixes) found no blocking issues.

## 2. What Was Implemented

`aidw/infra/process.py` `run_process` (contract C5): each check runs in its own process group (a job object on Windows, started suspended and resumed only after assignment), a timeout stops the whole tree, standard input is closed, output goes to temporary files with a full SHA-256 and a bounded retained head and tail (32 MiB default), leftover background processes are terminated, and any containment, cleanup, temporary-file or read failure returns an error. `core/checks.py` keeps the four-value `execute()` and adds `execute_detailed()`; `run_check` records a parser-bearing check `blocked` for truncated, errored or unclean results. New `tests/test_process.py`, a layer test in `tests/test_package.py`, and updates to the usage guide, security reference, configuration reference and CHANGELOG. TD-11 and TD-12 are resolved by this work.

## 3. Specification Compliance

Matches the approved spec v1 (6981b39f) and plan v1 (b79ecd6d); no AC, EC or Done-when item is failed, blocked or unverified. Disclosed deviation from plan section 3: the Windows suspended start uses `Popen(CREATE_SUSPENDED)` plus a job object and `NtResumeProcess` instead of `CreateProcessW` plus `ResumeThread`; it fails closed if the API is unavailable and was proven on the Windows CI jobs.

## 4. Testing Results

Local: unit (732 tests, 8 skipped), privacy, Ruff and Mypy at the pinned versions, all passed on code fingerprint e8c33ea9c6. CI: the first run found a defect in the test's own Windows handle-count helper (fixed); a later run found an unstable timing assertion in the existing `test_staleness.test_one_megabyte_input_stays_fast`. That was root-caused (staleness.py unchanged; baseline and candidate time identically, 0.19 s for the slowest input, linear scaling) and corrected in its own commit 09d29a4 with machine-relative checks that still fail on a 10x constant slowdown and on a quadratic slowdown. Final CI run 48465459531 passed on every job. Measured on macOS with Python 3.13: median overhead 23.2 ms against 18.0 ms; 200 MB of output at the 32 MiB cap peaks at 65 MiB of Python memory against 401 MiB before; worst case across character kinds about 8 times the cap; the Windows full suite takes about 24 to 27 minutes. Coverage limit: forced Windows API failures are covered only by the platform-neutral fault injection, not by patched ctypes calls.

## 5. Code Audit

No Critical findings. Important F-1 to F-6 (invalid-argument crash, interrupt cleanup, execute seam, memory claim, vacuous tests, final read not timed) were fixed or documented and confirmed by the narrow re-review. Minor F-7, F-8 and F-11 were fixed. Minor F-9 (POSIX hosts that do not reap orphans can report zombies as group members; fails closed and is documented) and F-10 (forced Windows API failures not tested through patched ctypes calls; the 8x memory case only bounded by test) are Deferred and recorded in the findings register.

## 6. Edge Cases and Regression Risks

Edge cases covered: timeout with a grandchild, SIGTERM ignored, leftover processes, interrupts, large output on both streams, truncation at three caps, invalid UTF-8, large input, invalid parameters, containment and cleanup failures. Remaining risks: reading the finished output files for the digest is not counted in the timeout; detached processes (own session or job) are outside the cleanup guarantee; memory figures are for macOS and Python 3.13; the engine's recorded evidence of earlier checks is unchanged.

## 7. Pending Dependencies

None — nothing is pending.

## 8. Next Actions

Integrate: roadmap, PROGRESS and HANDOVER (F2.5.2 done, MVP 50 / 64); resolve TD-11 and TD-12 and record F-9, F-10 and F-11 in the findings register. Next Claude-lane feature: F2.6.2. No release, tag or installed-engine replacement.
