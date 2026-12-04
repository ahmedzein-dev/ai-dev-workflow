# Verification: F4.3.1 Requirements Records

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 359 files: no findings. | `54a345e8eb` | 2026-12-04T07:26:28Z | codex |
| unit | passed | OK (skipped=1) | `54a345e8eb` | 2026-12-04T07:21:37Z | codex |
<!-- aidw:checks:end -->

## Acceptance matrix

| Item | Status | Evidence |
|---|---|---|
| AC-1 | Passed | Command round-trip exposes type, source, priority and verification references. |
| AC-2 | Passed | Stale edit and established source replacement are refused. |
| AC-3 | Passed | Projection reports unverified even when reference links exist. |
| EC-1 | Passed | Legacy record remains unchanged and missing priority is explicit. |
| EC-2 | Passed | Reference presence never reports a passing check. |
| DW-1 | Passed | Record and CLI tests, final CI, privacy and independent review. |

## Exact candidate

Commit `b5e97666b954e00cff12c15d8d1d0fe45b008351`, fingerprint `54a345e8ebdf663fbf246be0133e18093736d62953acf9c855994a0821027925`. [Isolated CI](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47288338404) passed 7/7. Local unit and privacy checks passed. [Combined CI](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47288347054) covers the separately reviewed combination.
