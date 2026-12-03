# Verification: F1.1.1 — Component discovery

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 236 files: no findings. | `bdfbb549b3` | 2026-12-02T09:19:58Z | codex |
| unit | passed | OK (skipped=1) | `bdfbb549b3` | 2026-12-02T09:16:51Z | codex |
<!-- aidw:checks:end -->

## Acceptance matrix

One row for every AC and EC in the approved spec and every "Done when" item, numbered DW-1, DW-2, … in
order. Status is Passed, Failed, Blocked or Not Verified. Evidence names the test, command or inspection;
for Blocked and Not Verified it says why. A check that did not run is never Passed.

| Item | Status | Evidence |
|------|--------|----------|
| AC-1 | Passed | Stable root/nested grouping and evidence in test_setup.ComponentDiscoveryTest. |
| AC-2 | Passed | Git inventory test covers tracked, untracked and ignored candidates. |
| AC-3 | Passed | Grouping, malformed and credential-like path tests verify evidence and uncertainty. |
| AC-4 | Passed | External symlink, traversal, size and both platform-specific path-swap regressions. |
| AC-5 | Passed | Root setup tests, reviewed additive init-discover JSON golden and existing consent tests. |
| AC-6 | Passed | Empty inventory regression, mixed grouping and read-only discover_setup inspection. |
| AC-7 | Passed | Exact local unit/privacy and seven isolated CI jobs, including Ruff and Mypy. |
| EC-1 | Passed | Existing root Flutter recommendation tests. |
| EC-2 | Passed | Nested Flutter, Node and Python grouping test. |
| EC-3 | Passed | Tracked and eligible untracked inventory test. |
| EC-4 | Passed | Same-directory grouping and nested paths tested. |
| EC-5 | Passed | Outside paths and symlink swap cases tested; Windows regression ran and passed. |
| EC-6 | Passed | Malformed/oversized and coverage-bound tests; unsupported details remain uncertain. |
| EC-7 | Passed | Empty inventory test and clear human discovery summary. |
| EC-8 | Passed | Grouped components are visibility only; the CLI explains that nested checks are not configured. Duplicate IDs remain TD-03. |
| DW-1 | Passed | Requirements and edge cases mapped here; approved scope verified. |
| DW-2 | Passed | Root checks, CLI/API and pinning of additive golden verified. |
| DW-3 | Passed | ComponentDiscoveryTest exercises the named discovery and safety cases. |
| DW-4 | Passed | Local evidence above and exact isolated CI; lint diagnostics zero. |
| DW-5 | Passed | Independent candidate audit and recent integration review cover the shared path-safety and compatibility boundary. |

## Behavioral checks

[Happy paths, error scenarios and affected existing features you exercised, and how.]

## Limitations

[What could not be run or verified (device, service, credential, backend), and why. Write "None — <reason>" if there are none.]

## Isolated candidate CI

Commit `024d826f97eac68e46f0bfce34fb5a3ec982f07d` passed [all seven GitHub CI jobs](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/46925976192), covering Ubuntu, macOS and Windows with Python 3.9 and 3.13, plus Ruff and Mypy. The Windows Python 3.13 job also shows the Windows root-swap regression executed and passed. This run applies to the isolated source commit. Combined source verification and integration authorization are tracked separately.

## Combined source and integration

Exact combined commit `5b32250f1174d801582d06b5e067ab6b4d365286` passed [CI 7/7](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47065472855) and independent scoped review. Fast-forward integration was verified on the foundation branch. The individual workflow check rows above remain evidence of their isolated source fingerprints.
