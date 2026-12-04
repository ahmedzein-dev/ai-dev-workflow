# Verification: F3.1.1 Engineering Profile Registry

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 335 files: no findings. | `13549e3cab` | 2026-12-04T06:54:34Z | codex |
| unit | passed | OK (skipped=1) | `13549e3cab` | 2026-12-04T06:50:48Z | codex |
<!-- aidw:checks:end -->

## Acceptance matrix

| Item | Status | Evidence |
|---|---|---|
| AC-1 | Passed | Closed schema and nested/root duplicate fixtures; decoder refuses duplicate keys. |
| AC-2 | Passed | Whole local replacement, deterministic order, relative provenance and line-ending-sensitive raw digest. |
| AC-3 | Passed | Unsafe guide and linked-directory fixtures, strict UTF-8 and bounded EOF tests; independent path review. |
| AC-4 | Passed | Isolated CI, existing setup/detection/approval regressions and focused independent review. |
| EC-1 | Passed | Valid local profile replaces the whole shipped entry. |
| EC-2 | Passed | Broken shadow produces a project/scoped issue and no shipped fallback. |
| EC-3 | Passed | Traversal, linked directory/guide, large guide and invalid UTF-8 remain outside available results. |
| EC-4 | Passed | Empty roots produce an empty read-only result with no writes. |
| DW-1 | Passed | The evidence above covers each requirement and edge case. Required CI and independent audit passed. |

## Exact candidate

Commit `5c4f258af2cf85bdc9696c8da81aee8c7fe6bff3`, fingerprint `13549e3cab2338270471732fe778d477b711d67b1fc8b1e39a3904f1e7337d8d`. [CI](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47284405551) 7/7 on Python 3.9 and 3.13 across Linux, macOS and Windows, plus Ruff and Mypy. The required local unit and privacy checks passed.

## Limitations

Directory inspection assumes the caller’s repository root and ancestors are trusted and stable. File edits remain possible between reads. Markdown is untrusted reference data. Generic content and activation follow separately.

## Combined verification

Commit `a04f6cc5e5fe62ca23893865ead9ca32e3c546cb`, source fingerprint `0641ff10640c345b3f1ec07cf89d69ee5372a7d1224e80acbfc208ac3d7ed6a9`. [Combined CI](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47284451393) passed all seven jobs. The focused independent integration reviewer confirmed that all 18 changed paths match their isolated candidates byte for byte and returned GO. Awaiting explicit owner integration authorization.
