# Verification: F3.3.3 Minimum Depth Rules

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 430 files: no findings. | `3efb01da86` | 2026-12-04T11:37:28Z | codex |
| unit | passed | OK (skipped=1) | `3efb01da86` | 2026-12-04T11:33:24Z | codex |
<!-- aidw:checks:end -->

## Acceptance matrix

| Item | Status | Evidence |
|---|---|---|
| AC-1 | Passed | Path and topic fixtures identify stable rule IDs, their evidence and the two matched levels. |
| AC-2 | Passed | Requests below the highest mandatory level preserve state. Advisory-only rules allow otherwise valid changes. |
| AC-3 | Passed | Modified effective profile refuses updates and retains the existing resolution. |
| EC-1 | Passed | L1 and L3 simultaneously match and the recommendation is L3. |
| EC-2 | Passed | An advisory L3 match permits L0. |
| EC-3 | Passed | Stale profile bytes require a fresh confirmed selection. |
| DW-1 | Passed | Focused, legacy, hook, gate and final candidate checks passed. |

## Exact candidate

Commit `c63b96d6b6b1eb4591dfd46ff799ee3d73cddc1d`, source fingerprint `3efb01da8688d1ab4759fb27cd302edddbde022f3fb66541d5bc9e7449212bac`. [CI run](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47326208548) passed 7/7. Final local unit/privacy and focused independent review passed.

## Limitations

The rules use recorded topics and available affected-path evidence. The engine does not infer unreported domain topics. Quick, Standard and Deep stay in F3.3.4 and must route through the same guarded resolution.
