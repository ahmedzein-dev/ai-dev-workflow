# Verification: F4.3.3 Constraints and Assumptions

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 359 files: no findings. | `6b6444c026` | 2026-12-04T07:26:28Z | codex |
| unit | passed | OK (skipped=1) | `6b6444c026` | 2026-12-04T07:21:38Z | codex |
<!-- aidw:checks:end -->

## Acceptance matrix

| Item | Status | Evidence |
|---|---|---|
| AC-1 | Passed | Commands preserve distinct CON and ASM record families and semantics. |
| AC-2 | Passed | Update preserves the basis and validation plan while evidence stays unspecified. |
| AC-3 | Passed | Minimal legacy record remains unchanged and stale revision is refused. |
| EC-1 | Passed | Missing legacy confidence remains unspecified. |
| EC-2 | Passed | Plan and review trigger cannot establish successful validation. |
| DW-1 | Passed | Focused record, privacy, full CI and independent review. |

## Exact candidate

Commit `26c9006f44b20e4f0ebd9135511575cfb88ffdfb`, fingerprint `6b6444c0260f89ba6348af89ea363fa59a21f66c0125fefdbe6299c6fad3908b`. [Isolated CI](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47288079777) passed 7/7. On the first attempt, an existing Windows 3.13 stale-lock test timed out. The failed job passed on attempt 2 against the same commit, without source or test changes. Local unit and privacy checks passed. [Combined CI](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47288347054) covers the separately reviewed combination.
