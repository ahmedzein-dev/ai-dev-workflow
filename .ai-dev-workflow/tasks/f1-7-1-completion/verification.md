# Verification: F1.7.1 completion: verify AC-10 against the preserved baseline

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 589 files: no findings. | `309089226c` | 2026-12-09T06:28:32Z | claude-code |
| unit | passed | OK (skipped=7) | `309089226c` | 2026-12-09T06:28:36Z | claude-code |
<!-- aidw:checks:end -->

## Acceptance matrix

One row for every AC and EC in the approved spec and every "Done when" item, numbered DW-1, DW-2, … in
order. Status is Passed, Failed, Blocked or Not Verified. Evidence names the test, command or inspection;
for Blocked and Not Verified it says why. A check that did not run is never Passed.

| Item | Status | Evidence |
|------|--------|----------|
| AC-1 | Not Verified | `evidence/ac10-mapping.md`: every AC-10 element cited for UX-A and replacement UX-B with file and label or unavailable reason; UX-B-side check cited above; the UX-A reproducibility element (I-1) and the independent cell check are open |
| AC-2 | Passed | 28/28 manifest hashes match seed `2085ffae`; 18/18 fixture tests OK on Python 3.13.2 and Python 3.9.23 (LOCAL run on a scratchpad copy, not GitHub CI); no measurement repeated. `evidence/reproducibility-check.md`, `evidence/python39-verification.md` |
| AC-3 | Passed | `evidence/representativeness.md` names what is and is not represented; states no improvement claim |
| AC-4 | Not Verified | `evidence/parent-integrity.md`: before/after SHA-256 listings of all 30 parent files, diff empty; final comparison to be repeated at closure |
| AC-5 | Not Verified | Independent review (S7) not yet performed; it needs a separate reviewer |
| EC-1 | Passed | Unavailable elements carry the parent's recorded reason in `ac10-mapping.md` |
| EC-2 | Passed | No mismatch occurred (0 of 28); stop rule not triggered |
| EC-3 | Passed | Fixture tests ran and passed; none failed or blocked |
| EC-4 | Not Verified | Depends on the independent review (S7) |
| EC-5 | Passed | Python 3.9 was available temporarily and run, not claimed beyond local scope; live device/CI limits recorded in Limitations |
| DW-1 | Passed | Mapping, reproducibility and representativeness evidence files recorded |
| DW-2 | Not Verified | Independent review and audit not yet complete |
| DW-3 | Passed | Official `privacy` check passed (589 files, no findings); parent records byte-identical |

## Behavioral checks

Read-only re-verification only: manifest-hash comparison against the seed commit and the fixture's 18 tests on two interpreters in a copy of the preserved tree; parent hash comparison before and after. No code was changed, so no existing feature is affected. The repository unit check was run for the engine gate only.

## Limitations

Python 3.9 ran locally (conda-forge 3.9.23, macOS arm64), not on the GitHub CI matrix, so other operating systems are unverified. No live backend, UI or device. The parent's unavailable totals, runtime difference between UX-A and UX-B and read-isolation uncertainty remain (see `evidence/representativeness.md`). The independent review is pending.
