# Verification: F3.3.4 Quick, Standard and Deep

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 440 files: no findings. | `92a094370a` | 2026-12-04T12:45:08Z | codex |
| unit | passed | OK (skipped=1) | `92a094370a` | 2026-12-04T12:41:27Z | codex |
<!-- aidw:checks:end -->

## Acceptance matrix

| Item | Status | Evidence |
|---|---|---|
| AC-1 | Passed | test_standard_resolves_one_level_and_keeps_evidence checks L1/L2 and the visible contract rationale and uncertainty. |
| AC-2 | Passed | test_experience_requests_enforce_minimum_and_revision checks CLI resolution, refusal and stale revisions. Experience uses the existing recorded depth-resolution event. |
| AC-3 | Passed | Focused tests assert visible blockers and uncertainty, and compare stage and approvals before and after Quick. Existing gate regressions passed. |
| EC-1 | Passed | Shared caller contract resolved Standard to L2. |
| EC-2 | Passed | Mandatory L2 rejected Quick and preserved state. |
| EC-3 | Passed | Mandatory L3 rejected Standard and offered Deep. |
| DW-1 | Passed | Local required tests and privacy passed. [CI 7/7](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47380238884) on 44b3b9d790605001084ddb4eca371de8fd27db9c. Independent review GO on the same source. |

## Behavioral checks

Eight focused depth and minimum tests passed. CLI help golden changes are confined to the depth subcommand. Ruff and Mypy passed.

## Limitations

The local suite reported one skip. Independent review completed on retry. Workflow locks coordinate participating engine writers.
