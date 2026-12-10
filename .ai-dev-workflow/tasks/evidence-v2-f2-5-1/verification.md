# Verification: Evidence v2 (F2.5.1)

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 768 files: no findings. | `b826e0fb33` | 2026-12-10T13:27:24Z | claude-code |
| unit | passed | OK (skipped=10) | `b826e0fb33` | 2026-12-10T13:27:26Z | claude-code |
<!-- aidw:checks:end -->

## Acceptance matrix

One row for every AC and EC in the approved spec and every "Done when" item, numbered DW-1, DW-2, … in
order. Status is Passed, Failed, Blocked or Not Verified. Evidence names the test, command or inspection;
for Blocked and Not Verified it says why. A check that did not run is never Passed.

| Item | Status | Evidence |
|------|--------|----------|
| AC-1 | Passed | check:unit — tests/test_evidence_v2.py RecordedEvidenceTest (environment present, before-execution, clean of paths; blocked, not-applicable and not-started runs carry none) |
| AC-2 | Passed | check:unit — tests/test_evidence_v2.py EnvironmentPureTest, MetadataReaderTest (exact 64 KiB limit, link, directory, non-UTF-8), secret-like value and tool-name tests, test_no_process_other_than_the_check_and_git_is_started |
| AC-3 | Passed | check:unit — tests/test_evidence_v2.py test_the_digest_is_the_runners_for_complete_output, test_the_digest_of_empty_output_is_recorded, test_truncated_output_keeps_the_runners_digest_and_is_never_recomputed_from_the_excerpt, test_an_unreadable_output_never_records_a_made_up_digest |
| AC-4 | Passed | check:unit — tests/test_evidence_v2.py LogTest (no log without the option; one redacted file outside the project, 0700/0600, file name only, two different digests) |
| AC-5 | Passed | check:unit — tests/test_evidence_v2.py LogTest and RetentionTest (final-bytes validation fails closed, truncation-boundary secret, unsafe directory, link, home variables ignored, collision never overwrites, concurrent writers) |
| AC-6 | Passed | check:unit — tests/test_evidence_v2.py RetentionTest (25 successive runs across tasks keep the newest 20; late lock holder never makes 21; link, foreign file and directory untouched; 25 concurrent writers leave at most 20 complete unique files) |
| AC-7 | Passed | check:unit — tests/test_evidence_v2.py test_freshness_and_fingerprints_are_the_same_without_the_new_fields; the existing freshness and older-state tests ran unchanged |
| AC-8 | Passed | check:unit — tests/test_evidence_v2.py StepWarningTest (three steps marked together warn for S2 and S3, state unchanged; per-step marking and explicit files do not warn) |
| AC-9 | Passed | check:unit — git diff: core/trust.py, store/trust.py, infra/process.py, core/evidence.py and core/gates.py are unmodified; no probe exists; the no-extra-process test |
| AC-10 | Passed | Inspection — docs/security.md, docs/usage.md, docs/configuration.md and CHANGELOG.md updated with the declared/constraint/unavailable limits, the before-execution timing, the log bounds and retention, and the Windows platform difference |
| AC-11 | Passed | check:unit, check:privacy — full suite, golden, Ruff, Mypy and privacy pass on the final code; CI run 48550569135 on 77a0719 (the candidate), 7/7; the owner approved the golden diff before verification (only `run --keep-log` differs). Deviation: tests/test_api.py `normalized` ignores `environment.head`, because the two compared repositories have different commit ids by construction; no behavior or other test changed |
| AC-12 | Passed | check:unit — tests/test_evidence_v2.py test_the_environment_is_observed_before_the_process_and_never_re_read (order observe then execute; the recorded value is the pre-run one although the check rewrites the file) |
| AC-13 | Passed | check:unit — tests/test_evidence_v2.py WindowsPermissionTest — POSIX modes 0700/0600 asserted; on Windows the per-principal rights of the log directory, its ancestors and the log file are compared with the profile directory and a broader principal or right fails; passed on windows-latest 3.9 and 3.13 in CI run 48550569135 on 77a0719 (the candidate), 7/7 |
| EC-1 | Passed | check:unit — tests/test_evidence_v2.py EnvironmentPureTest, MetadataReaderTest (absent files are simply absent; the run is unaffected) |
| EC-2 | Passed | check:unit — tests/test_evidence_v2.py MetadataReaderTest, EnvironmentPureTest (oversized, malformed: unavailable with a reason) |
| EC-3 | Passed | check:unit — tests/test_evidence_v2.py EnvironmentPureTest.test_the_record_holds_no_path_user_or_host_and_marks_when_it_was_captured (head null) |
| EC-4 | Passed | check:unit — tests/test_evidence_v2.py truncated-output and LogTest.test_runner_truncated_output_marks_the_log_incomplete |
| EC-5 | Passed | check:unit — tests/test_evidence_v2.py test_the_digest_of_empty_output_is_recorded |
| EC-6 | Passed | check:unit — tests/test_evidence_v2.py LogTest.test_a_kept_log_is_redacted_outside_the_project_private_and_named_without_a_directory; bytes that fail validation write nothing |
| EC-7 | Passed | check:unit — tests/test_evidence_v2.py LogTest (project-inside, linked, writable-by-others directories: unavailable, no path in the reason) |
| EC-8 | Passed | check:unit — tests/test_evidence_v2.py RetentionTest.test_twenty_five_runs_keep_the_newest_twenty_across_tasks_and_spare_foreign_entries |
| EC-9 | Passed | check:unit — tests/test_evidence_v2.py RetentionTest concurrent writers; collision test |
| EC-10 | Passed | check:unit — tests/test_evidence_v2.py LogTest.test_output_over_the_cap_is_kept_as_head_and_tail_marked_incomplete |
| EC-11 | Passed | check:unit — tests/test_evidence_v2.py LogTest.test_the_location_does_not_follow_environment_variables |
| EC-12 | Passed | check:unit — tests/test_evidence_v2.py freshness test without the new fields; existing older-state tests |
| EC-13 | Passed | check:unit — tests/test_evidence_v2.py StepWarningTest first test |
| EC-14 | Passed | check:unit — tests/test_evidence_v2.py StepWarningTest second and third tests |
| EC-15 | Passed | check:unit — tests/test_evidence_v2.py test_blocked_and_not_applicable_runs_carry_no_new_fields, test_a_run_that_could_not_start_carries_no_new_fields |
| EC-16 | Passed | check:unit — tests/test_evidence_v2.py EnvironmentPureTest (os holds only system, release, machine; loose text is not a constraint) |
| EC-17 | Passed | check:unit — tests/test_evidence_v2.py test_the_environment_is_observed_before_the_process_and_never_re_read |
| EC-18 | Passed | check:unit — tests/test_evidence_v2.py MetadataReaderTest.test_a_link_a_directory_and_non_utf8_are_unavailable_and_never_followed |
| EC-19 | Passed | check:unit — tests/test_evidence_v2.py secret-like value and tool-name tests |
| EC-20 | Passed | check:unit — tests/test_evidence_v2.py LogTest.test_bytes_that_fail_the_final_validation_are_never_written |
| EC-21 | Passed | check:unit — tests/test_evidence_v2.py RetentionTest concurrent writers and late-lock-holder tests |
| DW-1 | Passed | check:unit — all FR implemented (S1 to S6, review fixes) |
| DW-2 | Passed | check:unit — EC-1 to EC-21 above |
| DW-3 | Passed | check:unit, check:privacy — passed on the final code (fingerprint b826e0fb33) |
| DW-4 | Passed | Inspection — docs and CHANGELOG updated; the golden diff was submitted and approved by the owner before verification and closure |
| DW-5 | Passed | Inspection — CI run 48550569135 on 77a0719 (the candidate), 7/7 (lint, Ubuntu, macOS, Windows with Python 3.9 and 3.13) |

## Behavioral checks

Real runs through the CLI with real programs: environment and digest recording, an optional redacted log with permissions checked, retention with 25 successive and 25 concurrent writers, the step warning, and the unchanged freshness and older-state paths. Five mutation checks (redaction skipped, retention unlimited, capture removed, warning removed, log not written) were each caught; after the independent review the observation order, collision, secret-like tool-name, containment and read-error cases gained tests. The first CI run (48acb88) failed two Windows tests, a CRLF assumption and the `OWNER RIGHTS` principal in the permission test; both were test faults, fixed in 77a0719.

## Limitations

No end-to-end test of a `--baseline` run (it needs a real analyzer); that path is covered by the code guard only. `--keep-log` is silently ignored for built-in, blocked, not-applicable and baseline runs, and a log can remain unreferenced when the run is refused afterwards because task state or verification inputs changed (Minor, see the audit). Production code does not itself check Windows ACLs; the test does.
