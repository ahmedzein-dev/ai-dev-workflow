# Verification: F3.3.2 Depth Policy

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 358 files: no findings. | `b62bc7e55f` | 2026-12-04T07:26:30Z | codex |
| unit | passed | OK (skipped=1) | `b62bc7e55f` | 2026-12-04T07:21:36Z | codex |
<!-- aidw:checks:end -->

## Acceptance matrix

| Item | Status | Evidence |
|---|---|---|
| AC-1 | Passed | Gate tests preserve approvals and preflight refusal, including a missing plan. |
| AC-2 | Passed | L0–L3 matrix and existing approval-stage refusal test exercise available depth evidence. |
| AC-3 | Passed | Depth elevation shows invalid approval until document revision and approval; legacy gate transcript passes. |
| EC-1 | Passed | L0 approval accepts the unmodified short spec with no design or ADR fields. |
| EC-2 | Passed | Approval status and preflight refuse incomplete depth evidence on prior approved bytes. |
| DW-1 | Passed | Verified policy, placeholders, gate and historical checks plus independent review. |

## Exact candidate

Commit `97ecf57706b57235f894ff08eed9a0cf09f88e92`, fingerprint `b62bc7e55f74ed799566358b54589ca8dd4ed17ee4d7ef1ad230ef34da519fef`. [Isolated CI](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47288331022) passed 7/7. Local unit and privacy checks passed. [Combined CI](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47288347054) covers the separately reviewed combination.
