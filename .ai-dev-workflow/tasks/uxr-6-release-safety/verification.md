# Verification: UXR-6 release safety

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 464 files: no findings. | `a7a9cefc23` | 2026-12-05T19:43:52Z | claude-code |
| unit | passed | OK (skipped=1) | `a7a9cefc23` | 2026-12-05T19:37:11Z | claude-code |
<!-- aidw:checks:end -->

## Acceptance matrix

One row for every AC and EC in the approved spec and every "Done when" item, numbered DW-1, DW-2, … in
order. Status is Passed, Failed, Blocked or Not Verified. Evidence names the test, command or inspection;
for Blocked and Not Verified it says why. A check that did not run is never Passed.

| Item | Status | Evidence |
|------|--------|----------|
| AC-1 (spec acceptance bullet 1: revision cannot reuse old results) | Passed | RevisionEvidenceTest A-B-A and renewal tests in check `unit`; independent repros |
| AC-2 (bullet 2: definition and input drift) | Passed | identity, during-execution, template and engine-change tests in check `unit` |
| AC-3 (bullet 3: immutability, legacy, interruption, regressions, audit) | Passed | check `unit` (357 run, 1 skipped), check `privacy`, interruption tests, independent audit GO. Release CI and installed-copy upgrade/rollback are recorded per candidate commit under Behavioral checks |

## Behavioral checks

Full unittest discovery on Python 3.13.2 and 3.9.6 (352 tests, 1 skipped, both OK); ruff 0.17.6 and mypy 1.20.2 clean. Independent auditor ran disposable repros against old and new engines.

Exact candidate aff899b78a37a1a9018a31836f58a01badde1b03 (code fingerprint e72bf78457446ab99ac5365933efab0b36d06a09892c511b323dced32ab9421f),
branch phase-1/v1.0.3-uxr6-ci-candidate:
- Release CI run 47540625532: lint and all six OS/Python test jobs succeeded.
- On an archive of that commit: privacy scan 462 files, no findings; version check 1.0.3 passed.
- Disposable macOS project: install of the v1.0.2 tag (815bc0b9), upgrade dry-run, upgrade to 1.0.3 (77 files per copy identical to
  source, doctor clean), legacy closed task readable and byte-identical, legacy active task fails closed then recovers through
  supported commands with its analyzer baseline kept, rollback to 1.0.2 with 25 record files byte-identical to the backup.

The block above is the evidence of the earlier candidate aff899b and stays attributed to it. After the external review of
aff899b (IR-1, IR-2), both were reproduced with fixtures on that commit, fixed, and verified: 357 tests (1 skipped) on
Python 3.13.2 and 3.9.6, ruff and mypy clean, focused independent re-verification GO. Evidence for the corrected commit
is appended after its CI run.
The first corrected commit 31b4def failed release CI run 47546715811 on both Windows jobs (one test assumed LF endings in
an archived record; the other five jobs passed). The failure was reproduced on macOS with a CRLF record and the test was
fixed to compare the preserved bytes. Engine code is unchanged from 31b4def.

Exact corrected candidate 7586112250955600cb6440e91ca771d2c78a3c58 (code fingerprint a7a9cefc236d8719f7b79a4b0c5c6ade365791ea35c16357decd40ee5e3a87d5),
branch phase-1/v1.0.3-uxr6-ci-candidate:
- Release CI run 47561844139 (attempt 1): lint and all six OS/Python test jobs succeeded.
- On an archive of that commit: privacy scan 462 files, no findings; version check 1.0.3 passed.
- Disposable macOS project: install of v1.0.2, upgrade dry-run, upgrade to 1.0.3 (77 files per copy identical to source,
  doctor clean), legacy closed task outcome Completed and byte-identical, legacy active task fails closed then recovers through
  supported commands with its analyzer baseline kept, rollback to 1.0.2 with 25 record files byte-identical to the backup.
- The test-only commit 7586112 was verified by the local suites and release CI; it did not get a separate independent review.

## Limitations

Windows and Linux are covered only by release CI; installation, upgrade and rollback were exercised on macOS with Python 3.13 only. Rollback of records newly written by 1.0.3 relies on restoring the backup. Concurrent writers were not exercised.
