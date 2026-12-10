# Verification: Trust store: F2.6.2

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
_No checks recorded yet. Run `workflow.py run <task> <check>`._
<!-- aidw:checks:end -->

## Acceptance matrix

One row for every AC and EC in the approved spec and every "Done when" item, numbered DW-1, DW-2, … in
order. Status is Passed, Failed, Blocked or Not Verified. Evidence names the test, command or inspection;
for Blocked and Not Verified it says why. A check that did not run is never Passed.

| Item | Status | Evidence |
|------|--------|----------|
| AC-1 | Passed | check:unit — tests/test_trust.py GateTest.test_unconfirmed_command_does_not_run_and_records_nothing_then_runs_after_confirmation (marker absent then present, state bytes unchanged), test_runtime_arguments_are_part_of_what_is_confirmed |
| AC-2 | Passed | check:unit — tests/test_trust.py IdentityTest.test_review_confirm_gate_and_executor_use_the_same_effective_command, test_the_guard_refuses_when_one_argument_differs_even_with_the_same_program, test_the_guard_refuses_when_the_program_resolves_elsewhere; ReviewFindingsTest.test_a_relative_program_is_resolved_against_the_project_not_the_current_directory |
| AC-3 | Passed | check:unit — tests/test_trust.py GateTest changed-command, accepts_args and tokenization-neutral tests, revoke test; IdentityTest unresolvable-program and identity-covers-every-token tests |
| AC-4 | Passed | check:unit — tests/test_trust.py GateTest.test_one_confirmation_serves_other_tasks_check_ids_and_supplemental_runs (one entry, zero further prompts) |
| AC-5 | Passed | check:unit — tests/test_trust.py StoreLocationTest (environment variables, prepared directory, undeterminable or in-project home, repository file, symlinked directory, permissions, damaged stores, symlinked checkout key) and WindowsAccountHomeTest; the Windows job ran the USERPROFILE test for real |
| AC-6 | Passed | check:unit — tests/test_trust.py ConfirmationTest refusal tests, channel tests (A0 and A1 interactive), attribution text assertion; GateTest.test_no_environment_variable_or_flag_bypasses_the_gate |
| AC-7 | Passed | check:unit — tests/test_trust.py GateTest.test_supplemental_command_workflow_end_to_end; ConfirmationTest options-after-delimiter and secret-argument tests; ReviewFindingsTest delimiter and secret-word tests |
| AC-8 | Passed | check:unit — tests/test_trust.py StoreLocationTest.test_concurrent_confirmations_lose_no_entry, test_unsafe_permissions_and_ownership_fail_closed (0600), secret tests (store contains no secret-like text) |
| AC-9 | Passed | check:unit — tests/test_trust.py GateTest.test_there_is_exactly_one_trust_call_in_run_check_and_it_precedes_execute, built-in/blocked test; a mutation run removing the gate fails the tests |
| AC-10 | Passed | check:unit — tests/test_command_identity.py (round trip over 19 adversarial lists, classification unchanged/reinterpreted/ambiguous, overlapping forms, rewrite hint without secrets), test_trust.ReinterpretationTest; real-program argument test ran on the Windows CI job; reviewer fuzzed 100k random argument lists |
| AC-11 | Passed | check:unit — tests/test_command_identity.py BuiltinListTest (export, exit, source, set and . also after a wrapper) |
| AC-12 | Passed | check:unit, check:privacy — full suite, golden diffs (help golden and the execute signature only), Ruff and Mypy pass locally; CI run 48500430624 on the exact candidate (48880a9): lint, Ubuntu, macOS and Windows with Python 3.9 and 3.13 all passed |
| AC-13 | Passed | Inspection of docs/security.md (S-04, S-05, test table), docs/usage.md (Confirm check commands), docs/configuration.md, CHANGELOG; test_docs passes; limits stated |
| EC-1 | Passed | check:unit — tests/test_trust.py GateTest unconfirmed refusal (text states per machine and path); symlinked checkout key test |
| EC-2 | Passed | check:unit — tests/test_trust.py GateTest changed-command and runtime-argument tests |
| EC-3 | Passed | check:unit — tests/test_trust.py GateTest one-confirmation reuse test |
| EC-4 | Passed | check:unit — tests/test_trust.py GateTest tokenization-neutral test; IdentityTest identity test |
| EC-5 | Passed | check:unit — tests/test_trust.py GateTest.test_accepts_args_never_authorizes_an_unconfirmed_command |
| EC-6 | Passed | check:unit — tests/test_trust.py StoreLocationTest damaged stores (schema) |
| EC-7 | Passed | check:unit — tests/test_trust.py StoreLocationTest concurrent test; ConfirmationTest stale-fingerprint refusal |
| EC-8 | Passed | check:unit — tests/test_trust.py StoreLocationTest undeterminable-home and in-project tests (store unusable, run refuses) |
| EC-9 | Passed | check:unit — tests/test_trust.py GateTest refusal of a required check (existing required-check gates unchanged) |
| EC-10 | Passed | check:unit — tests/test_trust.py tests/test_command_identity.py migration tests; Windows real-program test on the Windows job |
| EC-11 | Passed | check:unit — tests/test_trust.py BuiltinListTest |
| EC-12 | Passed | check:unit — tests/test_trust.py IdentityTest unresolvable program listed as cannot be confirmed; review of checks with no confirmable command |
| EC-13 | Passed | check:unit — tests/test_trust.py StoreLocationTest environment, prepared-directory, repository-file, symlink and relocated-link tests; ReviewFindingsTest search-path test |
| EC-14 | Passed | check:unit — tests/test_trust.py IdentityTest.test_an_unresolvable_program_is_refused_and_not_confirmable |
| EC-15 | Passed | check:unit — tests/test_trust.py ConfirmationTest configuration-change-between-review-and-confirm test |
| EC-16 | Passed | check:unit — tests/test_trust.py StoreLocationTest environment tests and WindowsAccountHomeTest |
| EC-17 | Passed | check:unit — tests/test_trust.py ConfirmationTest and ReviewFindingsTest secret tests |
| EC-18 | Passed | check:unit — tests/test_trust.py ConfirmationTest.test_options_after_the_delimiter_are_data_and_confirm_nothing |
| EC-19 | Passed | check:unit — tests/test_trust.py IdentityTest guard tests; docs state the downstream wrapper limit |
| EC-20 | Passed | check:unit — tests/test_trust.py tests/test_command_identity.py WindowsMigrationTest and test_trust.ReinterpretationTest |
| DW-1 | Passed | check:unit — all requirements implemented (S1 to S8 recorded done); review findings fixed |
| DW-2 | Passed | check:unit — tests/test_trust.py, tests/test_command_identity.py and the existing check tests with only the shared confirmation fixture; golden diff submitted for approval (F2.6.2_GOLDEN_DIFF-2026-12-10.diff) |
| DW-3 | Passed | Usage guide, security reference, configuration reference and CHANGELOG updated |
| DW-4 | Passed | check:unit, check:privacy — full suite, privacy, Ruff and Mypy pass; CI run 48500430624 on the exact candidate (48880a9): lint, Ubuntu, macOS and Windows with Python 3.9 and 3.13; independent review found no unresolved blocking issue |

## Behavioral checks

Exercised against real programs and a real store (account home redirected to a temporary directory): refusal before any process starts with a marker-file proof, review then confirmation then run, runtime-argument and supplemental-command workflows through the CLI, revoke, reuse across tasks and check ids, A0 and A1 recording, store damage and unsafe-permission cases, environment-variable and symlink attacks on the store location, secret-like arguments (pattern and option-word heuristics) hidden in guidance, review output and store, options after `--`, the execution guard with a changed argument and a retargeted symlink, relative-path resolution with a decoy in the current directory, and the Windows quoting migration (round trip, classification, real-program argument passing on the Windows job). Mutation checks removing the gate, the argument binding, the environment independence of the home lookup, the reinterpretation requirement, the placeholder and the confirmed-state test each failed the tests. Existing run, check, evidence and analyzer tests ran unchanged except for the shared confirmation fixture and two intended behavior changes (a program that cannot be found or is not executable is now refused before any record instead of recorded blocked).

## Limitations

Windows account-home lookup (SHGetKnownFolderPath) and the Windows tokenizer migration are proven only by the Windows CI jobs. POSIX ownership and permission checks are not exercised on Windows. Not pinned and stated in docs/security.md: executable and script contents, programs started downstream by a confirmed program (a wrapper's inner program, anything a script runs), virtual-environment files, and a small window between resolution and start. A0 and A1 are local attributions, not proof of human authority. Two behavior changes disclosed: unresolvable programs are refused before any record (previously recorded blocked), and the Windows tokenizer implements full C-runtime backslash rules (even runs before a quote are halved too), not only the odd-run escape named in FR-7, because the round trip of arguments with a backslash before a quote is impossible otherwise; every command whose reading changes is classified reinterpreted or ambiguous and needs review or rewrite.

