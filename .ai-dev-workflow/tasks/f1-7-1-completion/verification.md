# Verification: F1.7.1 completion: verify AC-10 against the preserved baseline

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 593 files: no findings. | `309089226c` | 2026-12-09T10:27:25Z | claude-code |
| unit | passed | OK (skipped=7) | `309089226c` | 2026-12-09T10:27:26Z | claude-code |
<!-- aidw:checks:end -->

## Acceptance matrix

One row for every AC and EC in the approved spec and every "Done when" item, numbered DW-1, DW-2, … in
order. Status is Passed, Failed, Blocked or Not Verified. Evidence names the test, command or inspection;
for Blocked and Not Verified it says why. A check that did not run is never Passed.

| Item | Status | Evidence |
|------|--------|----------|
| AC-1 | Passed | `evidence/ac10-mapping.md`: every AC-10 element for UX-A and the 28-file replacement UX-B cited with a label or stated unavailable reason; reviewer cell check in S7. |
| AC-2 | Passed | 28 of 28 replacement hashes + 18 fixture tests on 3.13.2 and 3.9.23 (`reproducibility-check.md`, `python39-verification.md`); 6 of 6 recorded UX-A portable-file hashes match (`ux-a-reproducibility.md`); F-1 bytecode artifact stated as limitation; no measurement repeated. Python 3.9 ran locally only, not on the CI matrix; its 18/18 result rests on a contemporaneous note (no log retained, interpreter deleted). Independent reviewer cross-check: the other 26 UX-A seed blobs match the replacement manifest hashes, the 2 differences being the intended README and typo seed. |
| AC-3 | Passed | `representativeness.md`: bounds stated; no improvement or productivity claim. |
| AC-4 | Passed | Parent 30-file SHA-256 listing re-taken 2026-12-09 after the work: diff against the before-listing is empty (`parent-integrity.md`). |
| AC-5 | Passed | Independent review S7 (fresh reviewer): no Critical or Important finding; mapping checked cell by cell, hashes re-run; see audit.md. Outcome per the engine. |
| EC-1 | Passed | Unavailable labels keep the parent's reason (`ac10-mapping.md`). |
| EC-2 | Passed | No mismatch found (28/28 and 6/6). |
| EC-3 | Passed | Fixture tests passed; none failed or blocked. |
| EC-4 | Passed | S7 found no Critical or Important finding; Minor findings applied. |
| EC-5 | Passed | Python 3.9 recorded as a local run, not the CI matrix. |
| DW-1 | Passed | Evidence files present in `evidence/`. |
| DW-2 | Passed | S7 independent review complete. |
| DW-3 | Passed | check:privacy (593 files, no findings) and check:unit (442 tests OK, 7 skipped) passed; no source change in this task. |

## Behavioral checks

Read-only hash comparisons and the two recorded fixture test runs; the repository unit suite (442 tests) and the privacy scan were run once at the end because they are required checks.

## Limitations

- Python 3.9 was exercised locally only, not on the GitHub CI matrix; no log was kept and the interpreter was deleted, so the 18/18 result rests on a contemporaneous note.
- UX-A: the unintended bytecode artifact (F-1) cannot be rebuilt byte for byte; reproducibility is claimed for the 6 hash-recorded portable files only. Other portable files are recorded only as equal to the pinned source or tag and were not individually re-hashed.
- The engine does not recognise plan step `S3b` (step IDs must be S1..S8), so S3b is evidenced by `ux-a-reproducibility.md` but cannot be marked done in the engine.

<!-- aidw:evidence-revision 2 -->
