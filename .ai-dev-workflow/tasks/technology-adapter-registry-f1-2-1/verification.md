# Verification: F1.2.1 — Declarative technology adapter registry

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 240 files: no findings. | `cdee412fe1` | 2026-12-02T09:40:24Z | codex |
| unit | passed | OK | `cdee412fe1` | 2026-12-02T09:37:29Z | codex |
<!-- aidw:checks:end -->

## Acceptance matrix

One row for every AC and EC in the approved spec and every "Done when" item, numbered DW-1, DW-2, … in
order. Status is Passed, Failed, Blocked or Not Verified. Evidence names the test, command or inspection;
for Blocked and Not Verified it says why. A check that did not run is never Passed.

| Item | Status | Evidence |
|------|--------|----------|
| AC-1 | Passed | Schema/runtime corpus validates required fields, version and five operators. |
| AC-2 | Passed | All five operators, safe evidence and distinct malformed/nonmatch paths tested. |
| AC-3 | Passed | Inventory, size and glob bounds, UTF-8 and external links tested and inspected. |
| AC-4 | Passed | Bundled loading test verifies sorting, immutability and whole-registry refusal. |
| AC-5 | Passed | Inert command metadata and read-only evidence tests. |
| AC-6 | Passed | Current setup parity, root setup tests and existing goldens. |
| AC-7 | Passed | Exact local unit/privacy and seven isolated CI jobs; independent audit of declarative, no-execution contract. |
| EC-1 | Passed | Bundled loading rejects duplicate IDs and invalid schema. |
| EC-2 | Passed | Schema/runtime corpus rejects invalid condition shape, operand and paths. |
| EC-3 | Passed | Removed tracked files, ineligible inventory, size and read-error handling are distinct. |
| EC-4 | Passed | Symlink regression confirms safely excluded or nonmatch without outside content. |
| EC-5 | Passed | JSON malformed, missing and non-object paths tested. |
| EC-6 | Passed | Supported TOML keys, comments, strings and unsupported syntax covered. |
| EC-7 | Passed | Glob inventory bound tests and stable eligible evidence. |
| EC-8 | Passed | Inert metadata test exposes a proposal without executing or changing configuration. |
| EC-9 | Passed | Setup output parity and root fixtures. |
| DW-1 | Passed | All specs and edge cases accounted for by tests and review. |
| DW-2 | Passed | Compatibility checked; adapter conversion and further configuration remain separate. |
| DW-3 | Passed | Exact isolated matrix plus official unit/privacy evidence; lint passed. |
| DW-4 | Passed | Independent candidate audit and recent integration review verify engine boundaries and read-only schema/runtime behavior. |

## Behavioral checks

[Happy paths, error scenarios and affected existing features you exercised, and how.]

## Limitations

[What could not be run or verified (device, service, credential, backend), and why. Write "None — <reason>" if there are none.]

## Isolated candidate CI

Commit `527577c6f95d9f4a515628b41a1d35b753112420` passed [all seven GitHub CI jobs](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/46925979573), covering Ubuntu, macOS and Windows with Python 3.9 and 3.13, plus Ruff and Mypy. This run applies to the isolated source commit. Combined source verification and integration authorization are tracked separately.

## Combined source and integration

Exact combined commit `5b32250f1174d801582d06b5e067ab6b4d365286` passed [CI 7/7](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47065472855) and independent scoped review. Fast-forward integration was verified on the foundation branch. The individual workflow check rows above remain evidence of their isolated source fingerprints.
