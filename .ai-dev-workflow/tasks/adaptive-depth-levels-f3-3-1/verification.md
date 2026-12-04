# Verification: F3.3.1 Adaptive Depth Levels

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 332 files: no findings. | `cb6a3db4be` | 2026-12-04T06:54:40Z | codex |
| unit | passed | OK (skipped=1) | `cb6a3db4be` | 2026-12-04T06:50:49Z | codex |
<!-- aidw:checks:end -->

## Acceptance matrix

| Item | Status | Evidence |
|---|---|---|
| AC-1 | Passed | Deterministic ranking including equal-level signals; first gate displays concise supporting evidence. |
| AC-2 | Passed | Resolution, late and ABA revision conflicts, paused-state refusal, untouched approval and preflight behavior. |
| AC-3 | Passed | Legacy bytes preserved by reads. Successful updates observed under the normal lock. |
| EC-1 | Passed | Localized correction yields L0 with evidence at the first gate. |
| EC-2 | Passed | Contract and persisted-data signals recommend L2; difficult-to-reverse work L3. |
| EC-3 | Passed | Unknown or conflicting signals remain visible with a next action. |
| EC-4 | Passed | Read rev-less legacy state without migration or changes. |
| EC-5 | Passed | Paused state cannot be changed. Existing preflight and approvals remain independent of depth. |
| EC-6 | Passed | Rejected stale resolution displays the latest level. ABA regression preserves revision checks. |
| DW-1 | Passed | Named depth tests, gate, golden, regression, privacy and platform CI cover the approved scope. |

## Exact candidate

Commit `eea093c530bbcbd7605f5c1e5095e677771dede3`, fingerprint `cb6a3db4becffaf905913e991c1a0ae527d45dbaabb448b1dfdd2cef4a50a3d8`. [CI](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47284412978) 7/7 on Python 3.9 and 3.13 across Linux, macOS and Windows, plus Ruff and Mypy. The required local unit and privacy checks passed.

## Limitations

The recommendation relies on supplied observed signals. Unknown impact remains visible. Artifact requirements, profile minima, and user experience labels are later features.

## Combined verification

Commit `a04f6cc5e5fe62ca23893865ead9ca32e3c546cb`, source fingerprint `0641ff10640c345b3f1ec07cf89d69ee5372a7d1224e80acbfc208ac3d7ed6a9`. [Combined CI](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47284451393) passed all seven jobs. The focused independent integration reviewer confirmed that all 18 changed paths match their isolated candidates byte for byte and returned GO. Awaiting explicit owner integration authorization.
