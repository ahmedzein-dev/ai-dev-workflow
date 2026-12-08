# Verification: Check execution integrity: shell syntax, analyzer fail-open, evidence references (TD-32, TD-33)

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 521 files: no findings. | `50a5260ac8` | 2026-12-08T10:12:35Z | claude-code |
| unit | passed | OK (skipped=7) | `50a5260ac8` | 2026-12-08T10:12:36Z | claude-code |
<!-- aidw:checks:end -->

## Acceptance matrix

One row for every AC and EC in the approved spec and every "Done when" item, numbered DW-1, DW-2, … in
order. Status is Passed, Failed, Blocked or Not Verified. Evidence names the test, command or inspection;
for Blocked and Not Verified it says why. A check that did not run is never Passed.

| Item | Status | Evidence |
|------|--------|----------|
| AC-1 | Passed | check:unit; CheckLifecycleTest init/add/run/check refuse shell-style definitions |
| AC-2 | Passed | check:unit; test_an_old_passed_result_cannot_satisfy_a_gate_for_an_invalid_definition |
| AC-3 | Passed | check:unit; test_legitimate_quoted_arguments_and_explicit_shells_are_accepted, test_silent_success_commands_still_pass, test_explicit_shell_runs_as_written |
| AC-4 | Passed | check:unit; CommandSyntaxTest table in both modes, messages do not echo the command |
| AC-5 | Passed | check:unit; RealSdkOutputTest over the 28 real fixtures |
| AC-6 | Passed | check:unit; VerdictRefusalTest (empty, banner, count mismatch, contradictory, ambiguous) |
| AC-7 | Passed | check:unit; test_severity_policy_still_decides_after_an_accepted_verdict and test_evidence_and_outcomes (fake outputs gained summary lines; assertions unchanged, see Behavioral checks) |
| AC-8 | Passed | check:unit; ExecuteTest, FailureKindTest, test_a_file_without_execute_permission_is_blocked_with_its_own_message |
| AC-9 | Passed | check:unit; ReferenceGateTest refusal cases |
| AC-10 | Passed | check:unit; test_a_current_required_reference_is_accepted_and_listed_as_validated, test_legacy_and_manual_rows_stay_accepted_but_are_labelled_unvalidated |
| AC-11 | Passed | check:unit; test_flutterops_fr50_is_flagged_with_its_nine_conditions_and_nothing_else_is and the other EnumeratedConditionsTest cases |
| AC-12 | Passed | manual: baseline-proof/SUMMARY.txt and baseline-run.txt (46 classified failures on the v1.0.3-modelled baseline, none ImportError or AttributeError) and check:unit on the fixed engine |
| AC-13 | Passed | check:unit and check:privacy; ruff, mypy (57 files), version consistency and roadmap data tests pass; goldens and pins unchanged except the spec-listed outcome.txt note |
| AC-14 | Passed | manual: this file (Bundle 2 reverification, bounded scan), TECHNICAL_DEBT.md TD-32/TD-33, PHASE_02/PHASE_05 and roadmap-data.js acceptance text, CHANGELOG, HANDOVER policy; report.md |
| AC-15 | Passed | manual: CI run 48037296343 on candidate d7f5a43 (all 7 jobs passed): WindowsExecutionTest (unquoted .cmd path, quoted path with a space, safe .cmd argument, unsafe-argument refusal, cmd /c, quoted .exe) ran and passed on windows-latest with Python 3.9 and 3.13 |
| AC-16 | Passed | manual: skills/ai-dev-workflow/references/testing-and-fixing.md and docs/usage.md (check:<id> required for new check-backed evidence, manual evidence allowed, unreferenced rows labelled unverified) |
| AC-17 | Passed | check:unit; test_signal_termination_fails_with_its_kind_and_refuses_a_baseline, test_info_output_with_an_unexpected_exit_code_fails_and_refuses_a_baseline |
| EC-1 | Passed | check:unit; test_init_refuses_a_shell_style_check_and_writes_nothing |
| EC-2 | Passed | check:unit; test_an_old_passed_result_cannot_satisfy_a_gate_for_an_invalid_definition |
| EC-3 | Passed | check:unit; test_legitimate_quoted_arguments_and_explicit_shells_are_accepted |
| EC-4 | Passed | check:unit; test_explicit_shell_runs_as_written_and_failures_are_classified |
| EC-5 | Passed | check:unit; test_attached_operators_are_refused_in_both_modes |
| EC-6 | Passed | check:unit; test_shell_syntax_and_builtins_are_refused_without_echoing_the_command |
| EC-7 | Passed | check:unit; test_windows_mode_tokenizes_backslashes_and_quotes_as_execution_does |
| EC-8 | Passed | check:unit; test_silent_success_commands_still_pass |
| EC-9 | Passed | check:unit; test_exit_zero_with_nothing_recognizable_fails |
| EC-10 | Passed | check:unit; test_clean_summary_with_a_failing_exit_code_fails, test_counts_without_matching_diagnostics_fail |
| EC-11 | Passed | check:unit; test_spaced_paths_are_kept_whole |
| EC-12 | Passed | check:unit; test_options_change_the_expected_exit_code |
| EC-13 | Passed | check:unit; test_info_output_with_an_unexpected_exit_code_fails_and_refuses_a_baseline |
| EC-14 | Passed | check:unit; ReferenceGateTest refusal cases |
| EC-15 | Passed | check:unit; test_legacy_and_manual_rows_stay_accepted_but_are_labelled_unvalidated |
| EC-16 | Passed | check:unit; test_malformed_references_are_refused |
| EC-17 | Passed | check:unit; test_a_closed_task_is_never_reevaluated |
| EC-18 | Passed | check:unit; test_inline_numbering_is_flagged_from_three_conditions, test_another_prefix_and_absence_of_the_detector |
| EC-19 | Passed | check:unit; test_missing_program_and_non_executable_file_have_different_messages |
| EC-20 | Passed | check:unit; FailureKindTest.test_kinds, test_signal_termination_is_labelled_without_changing_the_status |
| EC-21 | Passed | check:unit; test_severity_decides_which_exit_code_is_explained |
| EC-22 | Passed | check:unit; test_signal_termination_and_missing_exit_codes_never_pass |
| EC-23 | Passed | check:unit; test_ambiguous_options_fail, test_usage_errors_and_unsupported_formats_are_refused |
| EC-24 | Passed | manual: CI run 48037296343 on candidate d7f5a43 (all 7 jobs passed): test_unsafe_batch_argument_is_refused_and_nothing_runs passed on windows-latest (Python 3.9 and 3.13); the POSIX rule test passes under check:unit |
| EC-25 | Passed | check:unit; test_flutterops_fr50_is_flagged_with_its_nine_conditions_and_nothing_else_is |
| EC-26 | Passed | check:unit; test_legacy_and_manual_rows_stay_accepted_but_are_labelled_unvalidated |
| DW-1 | Passed | manual: all FR implemented, see report.md section 2 and the AC rows |
| DW-2 | Passed | manual: every EC row is Passed |
| DW-3 | Passed | check:unit and check:privacy passed on the current code (432 tests); CI run 48037296343 on candidate d7f5a43 (all 7 jobs passed) including both Windows jobs |
| DW-4 | Passed | manual: ruff "All checks passed", mypy "no issues found in 57 source files" on the current code |
| DW-5 | Passed | manual: audit.md: two independent review rounds; every Critical and Important finding is Fixed with a regression test; Minor items are listed as Fixed or Deferred |
| DW-6 | Passed | manual: plan and spec record depth L3 with the observed signals, resolved before spec approval (status output) |
| DW-7 | Passed | manual: CHANGELOG, docs, TD-32, TD-33 and roadmap updated; tests/test_roadmap_data.py passes |

## Behavioral checks

- **Shell-syntax refusal (TD-32).** `init`, `check`, `run` and the gates refuse `cd app && flutter test`, pipes, redirects, `$VAR`, a leading `NAME=value` and shell builtins, with a message that names the construct and the remedy and never echoes the command. Quoted operators (`python3 -c 'print(1 && 2)'`, `grep "a|b" f`) and explicit shells (`sh -c`, `cmd /c`) run as written. Silent success (`diff -r` on identical trees) still records `passed`. Covered by `test_check_integrity` (CommandSyntaxTest, CheckLifecycleTest, ExecuteTest).
- **Analyzer verdict (TD-33).** 28 real Dart 3.14.0 / Flutter 3.50.0 outputs (47 measured runs) are recognized with the right counts and exit codes; empty, banner-only, mismatched-count, contradictory, ambiguous-option, signal and timeout cases fail closed and `--baseline` records nothing from them. Covered by `test_analyzer_verdict`. A live-SDK test exists behind `AIDW_LIVE_ANALYZER=1` (skipped by default); the fixtures come from the recorded probe runs.
- **Evidence references.** Only the explicit token `check:<id>` is interpreted; unknown, optional, stale, blocked, supplemental-only and invalid-definition checks are named problems; legacy and manual rows stay accepted and are listed as unvalidated in a non-gating note. Covered by `test_evidence_references`.
- **Detector.** `enumerated-conditions` flags the verbatim FlutterOps FR-50 (nine conditions) and nothing else in the FR-48..FR-51 fixture. Covered by `test_enumerated_conditions`.
- **Regression tests detect the original behavior (AC-12).** On an export of baseline `3c7a12c` with shims that model v1.0.3, the four new modules produce 46 classified failures (35 AssertionError, 4 KeyError, 1 IndexError, 6 unsupported-detector) and no ImportError or AttributeError. See `baseline-proof/SUMMARY.txt` and `baseline-run.txt`.
- **Windows.** Process tests (real `.cmd` and `.exe`, safe arguments, unsafe-argument refusal with a sentinel file, `cmd /c`) run only on `windows-latest`; they passed on Python 3.9 and 3.13 in CI run 48037296343 (candidate `d7f5a43`).
- **CI on the exact final candidate.** `d7f5a43`: lint, ubuntu-24.04, macos-latest and windows-latest, each on Python 3.9 and 3.13: 7 of 7 passed (432 tests per job; 7 skipped on POSIX, 8 and 9 on Windows). An earlier candidate (`3ff919e`) failed one Windows job because of a test of mine that assumed an extensionless file is executable on Windows; the test was corrected and the exact final commit passed.
- **Existing behavior.** The full suite, goldens, public-name pin, signature pin, import-cycle test and the UXR-6 tests pass. Existing test edits: fake analyzer outputs in `test_evidence_and_outcomes.py` gained summary lines (assertions unchanged); `golden/outcome.txt` gained the spec-listed note; `test_version_consistency.py` copies the changelog with an empty Unreleased section so the release-gate test does not depend on the branch's pending entries.

## Bundle 2 reverification and bounded historical scan (separate evidence)

- **Reverification of FlutterOps Bundle 2** in an isolated clone at commit `5c1adb780829d2d9a3fa1806e9ea8f5f864b01d0` (fingerprint `0efd42f8…`), outside the FlutterOps records: `flutter analyze` exit 0 with "No issues found!"; `flutter test` exit 0 with 524 tests. Toolchain at reverification time: Flutter 3.50.0, Dart 3.14.0 (the historical toolchain was not recorded). This confirms the final code, not the historical runs. Details: `adoption-investigation/reverify-bundle2/REVERIFICATION.md`.
- **Bounded historical scan** of the inspected FlutterOps task records: 34 silent passes of shell-syntax checks (5 in Bundle 2, 29 in Bundle 3) and 11 `analyze` results recorded `passed` with exit code 1 (2 in Bundle 2, 9 in Bundle 3; stored output unavailable; the final-code results are exit 0). The scan is limited to the records and method inspected; it does not certify other projects or tasks.

## Limitations

- Windows execution is exercised only by the `windows-latest` CI jobs (passed), not on this macOS host.
- The second-round fixes (unquoted `-c` scripts, wrappers, falsy commands, oversized analyzer lines) were verified by regression tests and CI, not by a third independent review pass.
- The analyzer exit-code table was measured on Dart 3.14.0 and Flutter 3.50.0 in human format; other SDK versions, `--format=machine` and non-default analysis options that change severities are not verified and fail closed when the output is not recognized.
- The tokenizer covers the documented syntax only; it does not model shell expansion, globbing, environment prefixes or cmd.exe parsing beyond the batch-argument rule.
- `check:<id>` validation proves that a fresh required check passed, not that the check proves the criterion; unreferenced rows are not mechanically verified.
- Historical results and the 11 recorded exit-1 analyzer passes cannot be re-evaluated (no stored output); they are reported, not repaired.
