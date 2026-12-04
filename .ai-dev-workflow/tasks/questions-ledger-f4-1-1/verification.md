# Verification: F4.1.1 Questions Ledger

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 359 files: no findings. | `baf45742f3` | 2026-12-04T07:26:28Z | codex |
| unit | passed | OK (skipped=1) | `baf45742f3` | 2026-12-04T07:21:37Z | codex |
<!-- aidw:checks:end -->

## Acceptance matrix

| Item | Status | Evidence |
|---|---|---|
| AC-1 | Passed | Question CLI creates canonical Q-1 through the existing store and generated view. |
| AC-2 | Passed | Disposition test records answer, source-line derivation, assumption and deferral on one ID. |
| AC-3 | Passed | Fault injection proves a saved Q mutation survives view error and recovery does not replay it. |
| EC-1 | Passed | Stale revision is rejected after another disposition is saved. |
| EC-2 | Passed | Unavailable repository-relative source line is refused. |
| EC-3 | Passed | Rebuild uses the authoritative Q log. |
| DW-1 | Passed | Scenario tests, privacy, final CI and independent review. |

## Exact candidate

Commit `09731e67546d060c61e6fcf7018f3ef63faa2a4b`, fingerprint `baf45742f3965016c1c0bb3f37ad108e97ee425d851eb028e571d52d31aeacfc`. [Isolated CI](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47288065458) passed 7/7. Local unit and privacy checks passed. [Combined CI](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47288347054) covers the separately reviewed combination.
