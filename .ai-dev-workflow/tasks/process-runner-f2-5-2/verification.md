# Verification: Process runner: F2.5.2

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 728 files: no findings. | `71cb414f81` | 2026-12-10T02:00:40Z | claude-code |
| unit | passed | OK (skipped=8) | `71cb414f81` | 2026-12-10T01:50:22Z | claude-code |
<!-- aidw:checks:end -->

## Acceptance matrix

One row for every AC and EC in the approved spec and every "Done when" item, numbered DW-1, DW-2, … in
order. Status is Passed, Failed, Blocked or Not Verified. Evidence names the test, command or inspection;
for Blocked and Not Verified it says why. A check that did not run is never Passed.

| Item | Status | Evidence |
|------|--------|----------|
| AC-1 | Passed | check:unit — TimeoutAndContainmentTest.test_a_timeout_stops_the_whole_tree (grandchild gone, timed_out) |
| AC-2 | Passed | check:unit — OutputTest.test_megabytes_on_both_streams_do_not_block_and_the_digest_is_correct |
| AC-3 | Passed | check:unit — OutputTest truncation tests at caps 4096/100000/32 MiB and the tracemalloc tests (ASCII about 2x cap, worst case about 8x, stated in docs/security.md); measured, macOS Python 3.13 |
| AC-4 | Passed | check:unit — InputTest.test_standard_input_is_closed_by_default, test_input_text_is_delivered_exactly |
| AC-5 | Passed | check:unit — ValidationTest, StartFailureTest, test_temporary_files_are_gone_after_every_kind_of_result, test_no_descriptor_is_leaked_by_any_kind_of_run |
| AC-6 | Passed | check:unit — test_a_program_that_ignores_sigterm_is_killed_after_the_grace_period (POSIX; Windows not applicable) |
| AC-7 | Passed | check:unit — test_a_leftover_background_process_is_terminated_after_a_normal_exit |
| AC-8 | Passed | check:unit — existing check tests unchanged (test_check_integrity, test_analyzer_verdict, test_evidence_and_outcomes, test_state_store), ExecuteContractTest, help golden test |
| AC-9 | Passed | check:unit — RunCheckEvidenceTest and RealRunnerThroughRunCheckTest (truncated, unclean tree and containment failure blocked; marker text is not truncation; no-parser checks keep the exit-code verdict) |
| AC-10 | Not Verified | Windows and Python 3.9/3.13 CI matrix not yet run; recorded after the candidate is pushed. Local run: macOS, Python 3.13 only |
| AC-11 | Passed | check:unit — test_package.test_the_process_runner_imports_no_engine_module_and_is_the_check_path_entry_point and the existing layer test |
| AC-12 | Not Verified | POSIX fault injection (attach failure, unconfirmed cleanup, failed stop) and the 50x test pass locally (FailClosedTest); the Windows job-object, suspended-start and NtResumeProcess branches could not be run here and are proven only by the Windows CI job |
| AC-13 | Passed | check:unit — ExecuteContractTest.test_execute_detailed_carries_structured_truncation; RealRunnerThroughRunCheckTest |
| AC-14 | Passed | check:unit — temp-file create/read failure tests and the descriptor-leak test; disk use is documented as the program's own output (no disk limit claimed) |
| AC-15 | Passed | check:unit — InputTest.test_large_input_that_is_never_read_does_not_bypass_the_timeout; echo test with input_text |
| AC-16 | Passed | check:unit — ValidationTest invalid and boundary tests; truncation tests at 4096, 100000 and 32 MiB |
| AC-17 | Passed | check:unit — ValidationTest message-leak and layer tests; check:privacy |
| EC-1 | Passed | check:unit — AC-1 test |
| EC-2 | Passed | check:unit — AC-6 test (POSIX) |
| EC-3 | Passed | check:unit — AC-2 test |
| EC-4 | Passed | check:unit — truncation tests at the minimum, 100000 and default caps |
| EC-5 | Passed | check:unit — invalid UTF-8 test and the character-boundary test |
| EC-6 | Passed | check:unit — StartFailureTest and ExecuteContractTest.test_existing_error_texts_are_kept |
| EC-7 | Passed | check:unit — AC-4 test |
| EC-8 | Passed | check:unit — StartFailureTest.test_a_signal_death_reports_the_signal (POSIX) |
| EC-9 | Passed | check:unit — AC-7 test; detached processes documented in docs/security.md |
| EC-10 | Not Verified | Windows only: the platform-neutral injection of an attach failure passes; the real job-object failures are provable only on the Windows CI job |
| EC-11 | Passed | check:unit — ValidationTest; ExecuteContractTest.test_an_out_of_range_timeout_is_an_error_result_never_an_exception |
| EC-12 | Passed | check:unit — interruption tests (while waiting; during the grace period) |
| EC-13 | Passed | check:unit — RealRunnerThroughRunCheckTest.test_truncated_analyzer_output_is_blocked |
| EC-14 | Passed | check:unit — AC-17 tests; docs/security.md states the temporary-file exposure and that no secure erasure is claimed |
| EC-15 | Passed | check:unit — empty-output digest test; measured overhead 23.2 ms against 18.0 ms median (macOS, 30 runs) |
| EC-16 | Passed | check:unit — AC-14 tests |
| EC-17 | Passed | check:unit — FailClosedTest and the unconfirmed-cleanup test through run_check |
| EC-18 | Passed | check:unit — AC-15 test |
| DW-1 | Passed | All requirements implemented (S1 to S8 recorded done); review findings fixed |
| DW-2 | Passed | check:unit — tests/test_process.py and the existing check tests |
| DW-3 | Passed | Usage guide, security reference, configuration reference and CHANGELOG updated; help golden byte-identical (check:unit golden test) |
| DW-4 | Not Verified | Full suite, privacy and static analysis pass locally; supported-platform CI (Ubuntu, macOS, Windows; Python 3.9 and 3.13) not yet run on the exact candidate |

## Behavioral checks

Happy paths and error scenarios are exercised by `tests/test_process.py` against real programs (normal exit, signal death, timeout with a grandchild, SIGTERM ignored, leftover background process, 2 MiB on both streams, truncation at three caps, large input, missing program, interrupts). The real runner was exercised end to end through the real `execute` into `run_check` for truncation, containment failure and unconfirmed cleanup. The existing check, analyzer, evidence, state-store, package and documentation tests pass unchanged. Measured on macOS with Python 3.13: median overhead 23.2 ms against 18.0 ms for a trivial program (30 runs); 200 MB of output at the 32 MiB cap peaks at 65 MiB of Python memory (the old path peaked at 401 MiB); the worst case across character kinds is about 8 times the cap. Full unit run: 732 tests in about 600 seconds.

## Limitations

The Windows branches (job object, suspended start through `NtResumeProcess`, handle release) and Python 3.9 could not be run in this environment; they are covered by the Windows and Python 3.9 CI jobs, which have not run yet (AC-10, AC-12, EC-10 and DW-4 are Not Verified until then). Disclosed deviation from the plan: the Windows suspended start uses `Popen(CREATE_SUSPENDED)` plus a job object and `NtResumeProcess`, not `CreateProcessW` plus `ResumeThread`; it fails closed if the API is unavailable. Known POSIX caveat: a host whose init does not reap orphans can report zombies as group members, which is reported as an unconfirmed cleanup (fail closed). Reading the output files for the digest is not counted in the timeout. Memory figures are for macOS and Python 3.13 only.
