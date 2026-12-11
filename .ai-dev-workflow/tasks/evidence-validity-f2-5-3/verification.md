# Verification: Evidence validity: F2.5.3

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
| AC-1 | Passed | check:unit; test_evidence_v2 NestedMetadataTest |
| AC-2 | Passed | check:unit; test_evidence_contexts (component refusals) |
| AC-3 | Passed | check:unit; test_evidence_contexts, test_evidence_and_outcomes (regenerated check table) |
| AC-4 | Passed | check:unit; test_evidence_contexts (row classes, code-only keep and downgrade) |
| AC-5 | Passed | check:unit; test_evidence_contexts (check-backed rows, token) |
| AC-6 | Passed | check:unit; test_scoped_freshness AuditSeparationTest |
| AC-7 | Passed | check:unit; test_scoped_freshness, test_scope |
| AC-8 | Passed | check:unit; test_scoped_freshness EnvironmentScopeTest |
| AC-9 | Passed | check:unit; tools/measure_evidence_scenarios.py SC-1 and SC-2 (candidate run), test_scoped_freshness |
| AC-10 | Passed | check:unit; test_scoped_freshness (copied, edited and replayed results) |
| AC-11 | Passed | check:unit; test_shared_run (supported operations only, paused recipients stay paused) |
| AC-12 | Passed | check:unit; test_shared_run (interruption, held and stale locks) |
| AC-13 | Passed | check:unit; test_eval_context |
| AC-14 | Passed | check:unit; test_carry_over |
| AC-15 | Passed | check:unit; test_delta_review |
| AC-16 | Passed | check:unit; test_evidence_counters |
| AC-17 | Passed | check:unit; measurements/before-base-f98221e.json and after-candidate-*.json; tools/measure_evidence_scenarios.py |
| AC-18 | Passed | check:unit; test_evidence_mutations (guard-removal), test_review_fixes |
| AC-19 | Passed | check:unit; test_evidence_compat, test_behaviour_pins |
| AC-20 | Passed | The golden help diff (run --also, init --update scope options) was submitted to the owner as a file and approved in chat on 2026-12-10 before final verification; no other golden changed; CI and unit check ran after |
| EC-1 | Passed | check:unit; test_scoped_freshness |
| EC-2 | Passed | check:unit; test_scoped_freshness |
| EC-3 | Passed | check:unit; test_scoped_freshness |
| EC-4 | Passed | check:unit; test_scoped_freshness (declared ignored input) |
| EC-5 | Passed | check:unit; existing run-integrity tests in test_check_integrity (unchanged behavior) |
| EC-6 | Passed | check:unit; test_scoped_freshness |
| EC-7 | Passed | check:unit; test_scoped_freshness |
| EC-8 | Passed | check:unit; test_scoped_freshness, test_review_fixes (supplemental failure on the same scoped inputs) |
| EC-9 | Passed | check:unit; test_shared_run |
| EC-10 | Passed | check:unit; test_shared_run (amended: paused recipients) |
| EC-11 | Passed | check:unit; test_shared_run |
| EC-12 | Passed | check:unit; test_shared_run |
| EC-13 | Passed | check:unit; test_shared_run |
| EC-14 | Passed | check:unit; test_scoped_freshness |
| EC-15 | Passed | check:unit; test_carry_over |
| EC-16 | Passed | check:unit; test_scoped_freshness |
| EC-17 | Passed | check:unit; test_scoped_freshness EnvironmentScopeTest |
| EC-18 | Passed | check:unit; test_scoped_freshness |
| EC-19 | Passed | check:unit; test_shared_run |
| EC-20 | Passed | check:unit; test_evidence_and_outcomes, test_evidence_contexts |
| EC-21 | Passed | check:unit; test_eval_context |
| EC-22 | Passed | check:unit; test_scoped_freshness |
| EC-23 | Passed | check:unit; test_shared_run |
| EC-24 | Passed | check:unit; test_evidence_contexts |
| EC-25 | Passed | check:unit; test_evidence_counters |
| EC-26 | Passed | check:unit; test_evidence_v2 NestedMetadataTest |
| EC-27 | Passed | check:unit; test_evidence_contexts |
| EC-28 | Passed | check:unit; test_evidence_contexts |
| EC-29 | Passed | check:unit; test_evidence_contexts, SC-4 candidate scenario (merge changes only the code component) |
| EC-30 | Passed | check:unit; test_evidence_contexts |
| EC-31 | Passed | check:unit; test_delta_review |
| EC-32 | Passed | check:unit; test_scoped_freshness |
| EC-33 | Passed | check:unit; test_evidence_contexts |
| EC-34 | Passed | check:unit; test_scoped_freshness |
| EC-35 | Passed | check:unit; test_scoped_freshness, test_review_fixes (secret-like names) |
| EC-36 | Passed | check:unit; test_scoped_freshness |
| EC-37 | Passed | check:unit; test_shared_run |
| EC-38 | Passed | check:unit; test_scoped_freshness, test_delta_review |
| EC-39 | Passed | check:unit; test_scoped_freshness |
| EC-40 | Passed | check:unit; test_shared_run |
| EC-41 | Passed | check:unit; test_shared_run |
| EC-42 | Passed | check:unit; test_evidence_contexts |
| DW-1 | Passed | check:unit; every FR of the approved spec has paired tests, with one independent read-only review of the complete diff (audit.md) |
| DW-2 | Passed | check:unit; EC-1 to EC-42 rows above |
| DW-3 | Passed | check:unit; check:privacy; before and after scenario measurements saved under measurements/ |
| DW-4 | Passed | docs/usage.md, security.md, configuration.md and CHANGELOG.md updated; golden help diff submitted and approved by the owner in chat before final verification (2026-12-10) |
| DW-5 | Passed | GitHub CI run 48667770233 on commit 4ccc446afdbc: 7 of 7 jobs (lint, Ubuntu, macOS and Windows on Python 3.9 and 3.13); the macOS Python 3.13 job was rerun once after the runner was not acquired |

## Behavioral checks

- **Unit check** (engine run, code identity 12847e0230): 972 tests, 10 skipped, passed. The privacy check passed (796 files, no findings). Ruff and Mypy (pinned 0.17.6 and 1.20.2) passed and the version check passed.
- **Supported-operations shared run:** three tasks created with `new` only; `run --also` from the active task recorded the two paused tasks, which stayed paused with unchanged stage, approvals and progress, and the ACTIVE pointer file was byte-identical; after `resume` the roles swapped (test_shared_run). Direct state edits appear only in negative cases (a closed task, a task marked active that the pointer does not name).
- **Candidate scenarios** (tools/measure_evidence_scenarios.py, Python 3.13.2, macOS arm64), saved under measurements/. Measured: SC-1 3 unit executions on the candidate against 4 on the base, 0 stage cycles, 1 row re-authored, and the first refusal names the exact token; SC-3 one unit execution for three tasks; SC-4 the merge changes only the code component and the refusal names the token; SC-5 with 64 ADRs, warm `approval_status` 0.105 s (4 set scopes) and 0.144 s (64 single scopes) against 2.087 s and 4.678 s on the base, and warm `status` 0.128 s and 0.175 s against 4.208 s and 9.395 s. Estimated, not measured: the 731.3 s projected unit-check time that the scenario multiplies by avoided executions. No AI usage saving is claimed.
- **CI:** run 48667770233 on 4ccc446 passed 7 of 7 jobs. The first run on c84b47a found the Windows carry-over timing defect (fixed) and a macOS 3.13 job that never acquired a runner, so the passing macOS 3.13 job is a rerun on the same commit.

## Deviations from existing tests and settings

- D-1: test_evidence_and_outcomes replaced the test that pinned a whole-matrix reset on a code-only change (new behavior, FR-4).
- D-2: test_scenarios test_10_audit_findings now expects Not Verified judgment rows after a FIXING code change before the rows are flipped to Passed.
- D-3: golden tests/golden/workflow-help.txt gained `run --also` and the `init --update` scope options; submitted and approved by the owner before final verification.
- D-4: test_api normalizes the new `matrix_capture` and `audit_capture` commit ids as it already did for `environment.head`.
- D-5: the project's `unit` check `timeout_s` was raised from 900 to 1800 (the documented default) because the suite, grown by this task to 972 tests, takes about 987 s; the first engine run recorded `blocked` after 900 s. This changed the check definition and cost one FIXING and TESTING cycle.
- Owner amendment of FR-12, FR-13, AC-11 and EC-10 (paused tasks may receive shared evidence) is recorded as a task decision; the approved spec text still says paused tasks are excluded and is superseded on that point only.

## Interpretation notes

Privacy, security, secret and scan checks are scoped only with the exact pattern `**` (owner-approved). A participant marked active that the ACTIVE pointer does not identify is excluded because its execution ownership is unestablished (owner clarification). A participant check definition is task-independent, so a differing definition cannot arise from the shared configuration. Carry-over covers an amendment, not a bare engine upgrade. `preflight` is the existing recording command and not a read-only view.

## Limitations

- The independent review covered the diff up to abf799d. The review fixes, lint fixes, restored pins and the step-timestamp fix were verified by paired tests, the full suite, Ruff, Mypy and CI, not by a second review.
- Review items deferred as Minor: M4 (the file snapshot is not memoized; measured warm `status` for 64 ADRs is within the 1 s objective), M5 (a toolchain or env declaration cannot be removed through the CLI), M8 (a declaration approval record is not bound to the check command, which still passes the trust gate) and M9 (a failing supplemental run in a participant during a shared run is not detected).
- A declaration is an A0 attestation, not cryptographic proof; a process running as the same account can edit both the declaration and its record (D-048 is outside this task).
- AC-18 names guards (environment difference, mode check, once-only count, row downgrade) that are covered by tests but only partly by guard-removal checks; the seven guard-removal checks in test_evidence_mutations cover the others.
- Python 3.9 compatibility was checked by Mypy with python_version 3.9 and by the Python 3.9 CI jobs, not locally.
