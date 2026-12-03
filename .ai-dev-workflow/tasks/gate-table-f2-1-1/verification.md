# Verification: F2.1.1 — Declarative gate table

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 284 files: no findings. | `5f2460a668` | 2026-12-03T09:25:17Z | codex |
| unit | passed | OK (skipped=1) | `5f2460a668` | 2026-12-03T09:25:21Z | codex |
<!-- aidw:checks:end -->

## Acceptance matrix

One row for every AC and EC in the approved spec and every "Done when" item, numbered DW-1, DW-2, … in
order. Status is Passed, Failed, Blocked or Not Verified. Evidence names the test, command or inspection;
for Blocked and Not Verified it says why. A check that did not run is never Passed.

| Item | Status | Evidence |
|------|--------|----------|
| AC-1 | Passed | The approved pre-refactor routing transcript and existing scenario/refusal goldens match without edits to existing goldens. |
| AC-2 | Passed | 1,056 routing combinations preserve stage history, reason handling, outcomes and entry dispatch; the existing API lifecycle exercises actual gate passage. |
| AC-3 | Passed | Legacy task types validate under schema 1 without new fields or migration. |
| AC-4 | Passed | Ordered refusal harness exercises multiple missing approvals, steps, stale checks, matrix rows and audit findings; existing tests exercise actual workflow state. |
| AC-5 | Passed | Invalid mode rejects at task-load validation, and TD-25, invalid stage and hook tests passed. |
| AC-6 | Passed | Backward and early report transitions preserve recorded reasons and required gating under the existing procedure. |
| AC-7 | Passed | Exact candidate CI 7/7 on Ubuntu, macOS and Windows, each with Python 3.9 and 3.13, plus Ruff/Mypy. Official local unit: 277 discovered, one platform skip. Official privacy: 284 files, zero findings. |
| AC-8 | Passed | Independent scoped review GO on the exact candidate. |
| EC-1 | Passed | Legacy modes are represented by the absent field and use feature mode; preserved type fixtures and historical suite. |
| EC-2 | Passed | Unknown stage and explicit unknown mode refuse; stage validation test and transition transcript. |
| EC-3 | Passed | Approval-only stage messages and real approval lifecycle tests unchanged. |
| EC-4 | Passed | Required rechecks and approval/snapshot/freshness results preserved. |
| EC-5 | Passed | All special transitions were compared against the original engine with and without documented reasons. |
| EC-6 | Passed | TD-25 invalid session and credential-like identity regressions run in the full suite. |
| EC-7 | Passed | Mixed refusal statements kept the baseline order. |
| EC-8 | Passed | Early report reason and state effects match the existing engine; no approval or completed work is synthesized. |
| DW-1 | Passed | Single feature gate table plus the named predicate checks and legacy semantics verified. |
| DW-2 | Passed | Pre-refactor transcript, scenario goldens, TD-25 and historical input checks passed. |
| DW-3 | Passed | Exact candidate CI 7/7 on Ubuntu, macOS and Windows, each with Python 3.9 and 3.13, plus Ruff/Mypy. Official local unit: 277 discovered, one platform skip. Official privacy: 284 files, zero findings. |
| DW-4 | Passed | Independent audit covers authoritative gate behavior and scope. TD-19 and future modes remain separate. |

## Behavioral checks



## Limitations

[What could not be run or verified (device, service, credential, backend), and why. Write "None — <reason>" if there are none.]

## Exact final candidate evidence

Exact final source `8f3dd48940d962c9e7703584108d26fe7be5506b`, fingerprint `5f2460a66837f78ecae8269be4134e036bf50669809e325cf8edcd3263b8794d`. [GitHub CI](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47075859227) passed 7/7. Exact candidate CI 7/7 on Ubuntu, macOS and Windows, each with Python 3.9 and 3.13, plus Ruff/Mypy. Official local unit: 277 discovered, one platform skip. Official privacy: 284 files, zero findings. Audits are scoped to the recorded source; outcomes and records remain in the isolated workspace for integration review.

## Combined verification

Combined source `b9d12be245f2cb10dfa2a49e140438bc1f35f90a`, fingerprint `13b0fe4274fcbd8cf931be311261ba6285809b0528e531048d9bbb3e2f1fe14e`, passed [GitHub CI](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47138107989) 7/7. The focused independent integration review returned GO. The reviewed source was fast-forwarded into `phase-1/foundations` after verifying the unchanged expected base `44a980faa94ca894922c9977e6c9953a154b144e`.
