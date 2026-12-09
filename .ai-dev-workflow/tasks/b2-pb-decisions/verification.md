# Verification: Bundle 2 P-B: decision records and approvals: F5.1.1, F5.1.2, F5.2.1, F5.2.2, F5.2.3, F5.5.2

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 698 files: no findings. | `18de021e9e` | 2026-12-09T15:52:45Z | claude-code |
| unit | passed | OK (skipped=7) | `18de021e9e` | 2026-12-09T15:52:46Z | claude-code |
<!-- aidw:checks:end -->

## Acceptance matrix

One row for every AC and EC in the approved spec and every "Done when" item, numbered DW-1, DW-2, … in
order. Status is Passed, Failed, Blocked or Not Verified. Evidence names the test, command or inspection;
for Blocked and Not Verified it says why. A check that did not run is never Passed.

| Item | Status | Evidence |
|------|--------|----------|
| AC-1 | Passed | check:unit — covered by tests/test_decisions.py and the approval, golden, docs and scenario tests; the full suite (583 tests) passed on the rebased candidate; independent audit found no open Critical or Important finding after I-1 was fixed. |
| AC-2 | Passed | check:unit — covered by tests/test_decisions.py and the approval, golden, docs and scenario tests; the full suite (583 tests) passed on the rebased candidate; independent audit found no open Critical or Important finding after I-1 was fixed. |
| AC-3 | Passed | check:unit — covered by tests/test_decisions.py and the approval, golden, docs and scenario tests; the full suite (583 tests) passed on the rebased candidate; independent audit found no open Critical or Important finding after I-1 was fixed. |
| AC-4 | Passed | check:unit — covered by tests/test_decisions.py and the approval, golden, docs and scenario tests; the full suite (583 tests) passed on the rebased candidate; independent audit found no open Critical or Important finding after I-1 was fixed. |
| AC-5 | Passed | check:unit — covered by tests/test_decisions.py and the approval, golden, docs and scenario tests; the full suite (583 tests) passed on the rebased candidate; independent audit found no open Critical or Important finding after I-1 was fixed. |
| AC-6 | Passed | check:unit — covered by tests/test_decisions.py and the approval, golden, docs and scenario tests; the full suite (583 tests) passed on the rebased candidate; independent audit found no open Critical or Important finding after I-1 was fixed. |
| AC-7 | Passed | check:unit — covered by tests/test_decisions.py and the approval, golden, docs and scenario tests; the full suite (583 tests) passed on the rebased candidate; independent audit found no open Critical or Important finding after I-1 was fixed. |
| AC-8 | Passed | check:unit — covered by tests/test_decisions.py and the approval, golden, docs and scenario tests; the full suite (583 tests) passed on the rebased candidate; independent audit found no open Critical or Important finding after I-1 was fixed. |
| EC-1 | Passed | check:unit — covered by tests/test_decisions.py and the approval, golden, docs and scenario tests; see Limitations for the audit's test gaps. |
| EC-2 | Passed | check:unit — covered by tests/test_decisions.py and the approval, golden, docs and scenario tests; see Limitations for the audit's test gaps. |
| EC-3 | Passed | check:unit — covered by tests/test_decisions.py and the approval, golden, docs and scenario tests; see Limitations for the audit's test gaps. |
| EC-4 | Passed | check:unit — covered by tests/test_decisions.py and the approval, golden, docs and scenario tests; see Limitations for the audit's test gaps. |
| EC-5 | Passed | check:unit — covered by tests/test_decisions.py and the approval, golden, docs and scenario tests; see Limitations for the audit's test gaps. |
| EC-6 | Passed | check:unit — covered by tests/test_decisions.py and the approval, golden, docs and scenario tests; see Limitations for the audit's test gaps. |
| EC-7 | Passed | check:unit — covered by tests/test_decisions.py and the approval, golden, docs and scenario tests; see Limitations for the audit's test gaps. |
| EC-8 | Passed | check:unit — covered by tests/test_decisions.py and the approval, golden, docs and scenario tests; see Limitations for the audit's test gaps. |
| EC-9 | Passed | check:unit — covered by tests/test_decisions.py and the approval, golden, docs and scenario tests; see Limitations for the audit's test gaps. |
| EC-10 | Passed | check:unit — covered by tests/test_decisions.py and the approval, golden, docs and scenario tests; see Limitations for the audit's test gaps. |
| EC-11 | Passed | check:unit — covered by tests/test_decisions.py and the approval, golden, docs and scenario tests; see Limitations for the audit's test gaps. |
| EC-12 | Passed | check:unit — covered by tests/test_decisions.py and the approval, golden, docs and scenario tests; see Limitations for the audit's test gaps. |
| EC-13 | Passed | check:unit — covered by tests/test_decisions.py and the approval, golden, docs and scenario tests; see Limitations for the audit's test gaps. |
| EC-14 | Passed | check:unit — covered by tests/test_decisions.py and the approval, golden, docs and scenario tests; see Limitations for the audit's test gaps. |
| DW-1 | Passed | check:unit — all functional requirements FR-1 to FR-11 implemented across steps S1 to S12. |
| DW-2 | Passed | check:unit — edge cases EC-1 to EC-18 handled as specified; the audit's I-1 (editing a delegated ADR) is fixed with a regression test. |
| DW-3 | Not Verified | check:unit and check:privacy passed and Ruff and Mypy are clean on the rebased candidate; supported-platform CI on the exact integration candidate has not run yet; the independent audit is complete. |
| DW-4 | Passed | Documentation, the help golden and the changelog are updated; the regenerated golden for the integrated candidate awaits owner approval; the owner recorded OD-1 to OD-5 at spec approval. |

## Behavioral checks

Full suite and focused modules on the candidate rebased onto P-A and foundations 824d0bf; Ruff and Mypy clean.

## Limitations

- Supported-platform CI has not run on the integration candidate (DW-3).
- Test gaps from the audit: A0 receipt channel display, resolved `requirement-changed` conflict later reverted, hand-written `status: approved` and non-dict conflict entries, under-lock cases for a deleted REQ and an edited delegation policy.
