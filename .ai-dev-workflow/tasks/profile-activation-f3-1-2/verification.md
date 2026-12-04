# Verification: F3.1.2 Confirmed Profile Activation

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 418 files: no findings. | `6374c793ff` | 2026-12-04T11:08:40Z | codex |
| unit | passed | OK (skipped=1) | `6374c793ff` | 2026-12-04T11:04:03Z | codex |
<!-- aidw:checks:end -->

## Acceptance matrix

| Item | Status | Evidence |
|---|---|---|
| AC-1 | Passed | Mixed Python/web fixtures yield deterministic matching profiles. The installed copy recommends generic when no specialist matches. |
| AC-2 | Passed | The CLI confirms an exact selection and validates current profile digests, component manifests and configuration. The installed fixture persisted its exact reviewed generic selection. |
| AC-3 | Passed | Read-only preview leaves config bytes unchanged. Stale config and profile inputs require fresh review while existing checks and selection are preserved. |
| EC-1 | Passed | The generic fallback includes origin and reason. An invalid local override surfaces an issue instead of silently using shipped content. |
| EC-2 | Passed | Changed manifest bytes or configuration cause confirmation refusal. The resolver rechecks config after reading profiles. |
| EC-3 | Passed | Preview without confirmation never writes the configured selection. |
| DW-1 | Passed | Exact candidate CI, local unit/privacy, disposable installed test and independent source review passed. |

## Exact candidate

Commit `38856ba49cf9636293448767c024dff31efc4ad8`, source fingerprint `6374c793ff82f167e58b165d7b9f2843bba0fd1b486859b39e3b92e34f3eae53`. [CI](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47321615849) passed all seven jobs, including the six platform check sets and Ruff/Mypy. Required local checks and disposable installed activation passed. The first candidate had a Git exclude regression and its run was superseded. The managing engine labeled a failing intermediate local run with the later fingerprint after the checkout changed while it was running. The separate exact-source final run supersedes that attribution.

## Limitations

Configuration updates cooperate through one lock. Profile edits and external writers outside the guard remain outside its transaction boundary.
