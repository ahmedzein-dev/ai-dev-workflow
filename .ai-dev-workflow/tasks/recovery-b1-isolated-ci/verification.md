# Verification: Recovery Bundle 1 isolated CI and validation

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 781 files: no findings. | `31e22ac056` | 2026-12-10T17:15:47Z | codex |
| unit | passed | OK (skipped=10) | `31e22ac056` | 2026-12-10T17:15:48Z | codex |
<!-- aidw:checks:end -->

## Acceptance matrix

| Item | Status | Evidence |
|------|--------|----------|
| AC-1 | Passed | check:unit CI orchestration fixture and clean disposable merge checkout running the actual engine on 43 tracked tasks. Hosted execution is tracked in DW-2. |
| AC-2 | Passed | check:unit Git fixtures accept one-sided approvals and disjoint state and document changes. They refuse lost records, mismatches and ambiguous provenance. |
| AC-3 | Passed | check:unit spec and plan declaration regressions cover required identifiers, advisory prose and ignored examples. |
| AC-4 | Passed | check:unit read-only Git fixtures, CLI regressions and independent review. |
| EC-1 | Passed | check:unit test_new_approval_survives_when_only_head_changed. |
| EC-2 | Passed | check:unit test_conflicting_approval_refusal_reports_digests_only and test_conflicting_generations_refuse. |
| EC-3 | Passed | check:unit test_historical_snapshot_cannot_disappear_when_unreferenced, test_bad_event_and_missing_snapshot_refuse and the disjoint history fixture. |
| EC-4 | Passed | check:unit fixture refuses mismatched event revision ordering. Code review checked unique ancestor and clean checkout guards. |
| EC-5 | Passed | check:unit malformed specification declarations, plan steps, advisory prose, comments and fenced examples. |
| EC-6 | Passed | check:unit CI orchestration fixture verifies closure on the originating source and refuses an inconsistent report. The disposable merge rehearsal accepted an open task. |
| DW-1 | Passed | check:unit focused fixtures plus the full local suite on fingerprint 31e22ac056. |
| DW-2 | Blocked | check:unit and check:privacy passed on 31e22ac056. Ruff, mypy and version consistency passed. Owner deferred standalone hosted CI to the consolidated Foundation Recovery candidate. Hosted cross-platform verification remains pending. |
| DW-3 | Passed | Independent review completed before final verification. Important findings were corrected and reviewed. See audit.md. |

## Behavioral checks

- A disposable local Git merge rehearsal ran the actual candidate workflow engine. It checked 43 tracked tasks and evaluated the one changed task's outcome. The final standalone bytecode fix was verified directly by the eight provenance fixtures.
- The first full run had one failure because direct invocation created parser bytecode in the checkout. Audit F-6 records the correction, independent follow-up and focused rerun. The engine retains both run records.
- The current local full suite reported success with 10 skips in 733.8 seconds. The privacy scan reported no findings across 781 files. The checked code fingerprint is 31e22ac05679fe64d44d4de5049e75925fc838073af58417e713784e85e3a14b.

## Limitations

- Hosted cross-platform verification is pending on the consolidated Foundation Recovery candidate. Local Git and engine results do not establish the GitHub job outcome.
- The earlier run emitted the existing subprocess ResourceWarning during the runner tests. Runner code is outside this task.
