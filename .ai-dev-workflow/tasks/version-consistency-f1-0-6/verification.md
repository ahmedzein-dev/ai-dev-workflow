# Verification: F1.0.6 — Single version source and consistency tests

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
_No checks recorded yet. Run `workflow.py run <task> <check>`._
<!-- aidw:checks:end -->

## Acceptance matrix

One row for every AC and EC in the approved spec and every "Done when" item, numbered DW-1, DW-2, … in
order. Status is Passed, Failed, Blocked or Not Verified. Evidence names the test, command or inspection;
for Blocked and Not Verified it says why. A check that did not run is never Passed.

| Item | Status | Evidence |
|------|--------|----------|
| AC-1 | Passed locally | Canonical import, CLI and frontmatter parity; docs, package and version tests. |
| AC-2 | Passed locally | Disposable mismatch and malformed-version tests produce named, non-writing failures. |
| AC-3 | Passed locally | Development Unreleased permitted; release requires an explicit selected version, empty Unreleased section and one matching heading. |
| AC-4 | Passed locally | Real disposable installer copy, manifest and doctor parity; drift and unsafe-metadata tests. |
| AC-5 | Passed locally | Full local suite includes CLI, installer, compatibility and golden tests. |
| AC-6 | Blocked | Exact-candidate six-platform/Python matrix has not run. Local Mac Python 3.13, Ruff, Mypy and privacy passed. |
| EC-1–EC-5 | Passed locally | Focused checker and installer tests. |
| EC-6 | Blocked | Python 3.9 and Windows require candidate CI. |
| EC-7 | Passed locally | Source and disposable installs checked independently; stable v1.0.1 unchanged. |
| DW-1–DW-3 | Passed locally | Direct tests and approved plan cover the stated behavior. |
| DW-4 | Blocked | Cross-platform CI and any resulting final-source audit are pending. |
| DW-5 | Passed locally | No published release, installed skill or real project record changed. |

## Behavioral checks

Final local source fingerprint: `5769361bb77e4ee008323eab23d79a339b87979eac101aa1797774a7437b273e`.

- macOS Python 3.13: `python3 -m unittest -q` from `tests` passed 251/251 after the final code changes.
- Ruff 0.17.6: `ruff check .` passed with zero diagnostics. Mypy 1.20.2: `mypy` passed with zero diagnostics in 34 files.
- Privacy: `python3 tools/prepublish_check.py` scanned 236 files with zero findings. `git diff --check` passed.
- Independent local candidate audit: initial NO-GO findings F-1–F-3 fixed and independently re-verified; focused verdict GO.
- Development version check passed. Release mode correctly refuses the current nonempty Unreleased section.

## Limitations

This isolated candidate is uncommitted and has no exact-commit CI or Python 3.9 result yet. The current source version remains 1.0.0 by design; no new release number has been selected.
