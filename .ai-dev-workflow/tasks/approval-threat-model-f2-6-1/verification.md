# Verification: F2.6.1 — Approval and workflow threat model

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 284 files: no findings. | `fa1ba8c965` | 2026-12-03T09:30:10Z | codex |
| unit | passed | OK (skipped=1) | `fa1ba8c965` | 2026-12-03T09:30:14Z | codex |
<!-- aidw:checks:end -->

## Acceptance matrix

One row for every AC and EC in the approved spec and every "Done when" item, numbered DW-1, DW-2, … in
order. Status is Passed, Failed, Blocked or Not Verified. Evidence names the test, command or inspection;
for Blocked and Not Verified it says why. A check that did not run is never Passed.

| Item | Status | Evidence |
|------|--------|----------|
| AC-1 | Passed | Evidence separates the historical tag, installed stable engine, and named development snapshot and identifies assets and boundaries. |
| AC-2 | Passed | All twelve risks plus TD-19 have actors, conditions, consequence, residual gap, category and source anchors. |
| AC-3 | Passed | Sanitized original and qualifying UX-B history distinguished from approval artifact integrity. |
| AC-4 | Passed | Explicit override rule records actual instructions and preserves skipped work; silent bypass remains a violation. |
| AC-5 | Passed | Synthetic validation design classifies existing, future and unsupported scenarios without running attack experiments. |
| AC-6 | Passed | Remedy comparison covers security, privacy, recovery, offline use, cross-agent behavior and owner effort. |
| AC-7 | Passed | Citations, privacy and record checks passed; independent focused review GO after both issues were addressed. Exact candidate CI 7/7 on Ubuntu, macOS and Windows, each with Python 3.9 and 3.13, plus Ruff/Mypy. Official local unit: 275 discovered, one platform skip. Official privacy: 284 files, zero findings. |
| EC-1 | Passed | Unsent draft remains an authorization failure even with the correct snapshot hash. |
| EC-2 | Passed | Owner source and caller-supplied metadata are distinct. |
| EC-3 | Passed | Local caller and reachable signer cannot establish human authenticity. |
| EC-4 | Passed | Explicit overrides and their skipped stages remain visible. |
| EC-5 | Passed | TD-25 limits and F-9 pattern gaps stated. |
| EC-6 | Passed | Future dashboard, trust store and receipts separated from current protection. |
| EC-7 | Passed | Per-file durability and multipath transaction gaps stated separately. |
| EC-8 | Passed | Unavailable/private evidence is labelled and excluded from unsupported claims. |
| DW-1 | Passed | Approved requirements and edge cases are covered in the document and audit. |
| DW-2 | Passed | All S-01–S-12 and TD-19 are cross-referenced; decisions and historic records are untouched. |
| DW-3 | Passed | Version, source, override and known-limit distinctions are explicit. |
| DW-4 | Passed | Documentation, official privacy, official unit and audit checks complete. Exact candidate CI 7/7 on Ubuntu, macOS and Windows, each with Python 3.9 and 3.13, plus Ruff/Mypy. Official local unit: 275 discovered, one platform skip. Official privacy: 284 files, zero findings. |
| DW-5 | Passed | Source diff is only docs/security.md; installed engine and release were not changed. |

## Behavioral checks



## Limitations

[What could not be run or verified (device, service, credential, backend), and why. Write "None — <reason>" if there are none.]

## Exact final candidate evidence

Exact final source `df308d5df0182f13daa481b2e26327191451b6ff`, fingerprint `fa1ba8c96599826252d2e1b81ebe86f8c828e56d561d43298533774958054865`. [GitHub CI](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47076663531) passed 7/7. Exact candidate CI 7/7 on Ubuntu, macOS and Windows, each with Python 3.9 and 3.13, plus Ruff/Mypy. Official local unit: 275 discovered, one platform skip. Official privacy: 284 files, zero findings. Audits are scoped to the recorded source; outcomes and records remain in the isolated workspace for integration review.

## Combined verification

Combined source `b9d12be245f2cb10dfa2a49e140438bc1f35f90a`, fingerprint `13b0fe4274fcbd8cf931be311261ba6285809b0528e531048d9bbb3e2f1fe14e`, passed [GitHub CI](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47138107989) 7/7. The focused independent integration review returned GO. The reviewed source was fast-forwarded into `phase-1/foundations` after verifying the unchanged expected base `44a980faa94ca894922c9977e6c9953a154b144e`.
