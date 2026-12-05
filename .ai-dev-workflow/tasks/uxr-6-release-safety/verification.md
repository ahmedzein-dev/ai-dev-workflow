# Verification: UXR-6 release safety

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 464 files: no findings. | `e72bf78457` | 2026-12-05T16:10:12Z | claude-code |
| unit | passed | OK (skipped=1) | `e72bf78457` | 2026-12-05T16:05:26Z | claude-code |
<!-- aidw:checks:end -->

## Acceptance matrix

One row for every AC and EC in the approved spec and every "Done when" item, numbered DW-1, DW-2, … in
order. Status is Passed, Failed, Blocked or Not Verified. Evidence names the test, command or inspection;
for Blocked and Not Verified it says why. A check that did not run is never Passed.

| Item | Status | Evidence |
|------|--------|----------|
| AC-1 (spec acceptance bullet 1: revision cannot reuse old results) | Passed | RevisionEvidenceTest A-B-A and renewal tests in check `unit`; independent repros |
| AC-2 (bullet 2: definition and input drift) | Passed | identity, during-execution, template and engine-change tests in check `unit` |
| AC-3 (bullet 3: immutability, legacy, interruption, regressions, audit) | Passed | check `unit` (352 run, 1 skipped), check `privacy`, interruption tests, independent audit GO. Release CI and installed-copy upgrade/rollback are recorded under Behavioral checks once run on the exact candidate commit |

## Behavioral checks

Full unittest discovery on Python 3.13.2 and 3.9.6 (352 tests, 1 skipped, both OK); ruff 0.17.6 and mypy 1.20.2 clean. Independent auditor ran disposable repros against old and new engines.

## Limitations

Windows and Linux are covered only by release CI. Concurrent writers were not exercised.
