# Verification: F1.0.6 — Single version source and consistency tests

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 236 files: no findings. | `c92c9828fb` | 2026-12-02T15:40:32Z | codex |
| unit | passed | OK | `c92c9828fb` | 2026-12-02T15:36:59Z | codex |
<!-- aidw:checks:end -->

## Acceptance matrix

One row for every AC and EC in the approved spec and every "Done when" item, numbered DW-1, DW-2, … in
order. Status is Passed, Failed, Blocked or Not Verified. Evidence names the test, command or inspection;
for Blocked and Not Verified it says why. A check that did not run is never Passed.

| Item | Status | Evidence |
|------|--------|----------|
| AC-1 | Passed | Canonical import, CLI and frontmatter parity; docs, package and version tests. |
| AC-2 | Passed | Disposable mismatch and malformed-version tests produce named, non-writing failures. |
| AC-3 | Passed | Development and explicit release modes tested; `--release --release-version 1.0.2` passed on the release candidate. |
| AC-4 | Passed | Disposable user and project installation, upgrade from v1.0.1, doctor, manifest parity and rollback passed. |
| AC-5 | Passed | Official unit check passed 251/251; existing CLI, installer, compatibility and golden tests included. |
| AC-6 | Passed | Exact source commit `4007ef7`: GitHub CI 7/7, Ubuntu/macOS/Windows × Python 3.9/3.13 plus Ruff/Mypy; privacy in each platform job. Focused independent audit GO. |
| EC-1 | Passed | Metadata mismatch test names both surfaces. |
| EC-2 | Passed | Disposable manifest drift makes checker and doctor fail. |
| EC-3 | Passed | Development mode permits Unreleased; release mode requires selected version and empty Unreleased section. |
| EC-4 | Passed | Missing/duplicate heading and wrong selected version fail. |
| EC-5 | Passed | Malformed source and unsafe metadata rejected without printing untrusted value. |
| EC-6 | Passed | Exact release-candidate CI passed Python 3.9 and Windows jobs. |
| EC-7 | Passed | Source and disposable installs checked independently; installed stable v1.0.1 unchanged. |
| DW-1 | Passed | FR/EC coverage in focused tests, full suite and CI as listed above. |
| DW-2 | Passed | Approved plan fixes canonical version and release heading rules without auto-selecting a version. Owner separately selected v1.0.2. |
| DW-3 | Passed | Mismatch, malformed, Unreleased, heading and disposable install tests passed. |
| DW-4 | Passed | 251/251 local, exact source CI 7/7, privacy, Ruff/Mypy and independent focused reviews passed. |
| DW-5 | Passed | Published releases, real installed skills and project records unchanged. |

## Behavioral checks

Reviewed F1.0.6 development candidate: commit `be78edd9f34a5f50089d331198710df6412afbc9`, source fingerprint `5769361bb77e4ee008323eab23d79a339b87979eac101aa1797774a7437b273e` (version 1.0.0 at that snapshot).

Separately approved v1.0.2 release candidate: commit `4007ef7f32f40c5c85a1de6e164bb13d8f8e59c7`, source fingerprint `c92c9828fbbc001e41fca179474b42df582b8622a4e8d4ec82b25984a80a4637`.

- macOS Python 3.13: `python3 -m unittest -q` from `tests` passed 251/251 after the final code changes.
- Ruff 0.17.6: `ruff check .` passed with zero diagnostics. Mypy 1.20.2: `mypy` passed with zero diagnostics in 34 files.
- Privacy: `python3 tools/prepublish_check.py` scanned 236 files with zero findings. `git diff --check` passed.
- Independent local candidate audit: initial NO-GO findings F-1–F-3 fixed and independently re-verified; focused verdict GO. A separate focused review of the v1.0.2 version/changelog diff gave GO for the candidate, subject to CI.
- [Exact release-candidate CI](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/46915752562) passed all seven jobs. The release check passed for owner-selected 1.0.2 and rejected the historical 1.0.0 development snapshot as release-ready.
- Disposable user and project installs were upgraded from the verified v1.0.1 tag to this candidate, checked with doctor and the release checker, then rolled back to v1.0.1. A disposable project task-record byte hash remained unchanged.

## Limitations

Publication, production merge and real installation remain separate owner approvals. The focused review is not a publication decision. Known TD-19 authorization-source, TD-29/TD-30 persistence and platform durability limitations remain open and are stated in the release candidate changelog.
