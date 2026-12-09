# Verification: Bundle 2 P-C: decision-aware plan gates and staleness: F5.3.1, F5.3.2

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 715 files: no findings. | `5b06d332ba` | 2026-12-09T17:42:19Z | claude-code |
| unit | passed | OK (skipped=7) | `5b06d332ba` | 2026-12-09T17:30:15Z | claude-code |
<!-- aidw:checks:end -->

## Acceptance matrix

One row for every AC and EC in the approved spec and every "Done when" item, numbered DW-1, DW-2, … in
order. Status is Passed, Failed, Blocked or Not Verified. Evidence names the test, command or inspection;
for Blocked and Not Verified it says why. A check that did not run is never Passed.

| Item | Status | Evidence |
|------|--------|----------|
| AC-1 | Passed | check:unit — covered by tests/test_staleness.py, tests/test_decisions.py, tests/test_api.py (DecisionGateApiTest); the full suite passed at fingerprint 5b06d332ba. |
| AC-2 | Passed | check:unit — covered by tests/test_staleness.py, tests/test_decisions.py, tests/test_api.py (DecisionGateApiTest); the full suite passed at fingerprint 5b06d332ba. |
| AC-3 | Passed | check:unit — covered by tests/test_staleness.py, tests/test_decisions.py, tests/test_api.py (DecisionGateApiTest); the full suite passed at fingerprint 5b06d332ba. |
| AC-4 | Passed | check:unit — covered by tests/test_staleness.py, tests/test_decisions.py, tests/test_api.py (DecisionGateApiTest); the full suite passed at fingerprint 5b06d332ba. |
| AC-5 | Passed | check:unit — covered by tests/test_staleness.py, tests/test_decisions.py, tests/test_api.py (DecisionGateApiTest); the full suite passed at fingerprint 5b06d332ba. |
| AC-6 | Passed | check:unit — covered by tests/test_staleness.py, tests/test_decisions.py, tests/test_api.py (DecisionGateApiTest); the full suite passed at fingerprint 5b06d332ba. |
| AC-7 | Passed | check:unit — covered by tests/test_staleness.py, tests/test_decisions.py, tests/test_api.py (DecisionGateApiTest); the full suite passed at fingerprint 5b06d332ba. |
| AC-8 | Passed | check:unit — covered by tests/test_staleness.py, tests/test_decisions.py, tests/test_api.py (DecisionGateApiTest); the full suite passed at fingerprint 5b06d332ba. |
| AC-9 | Passed | check:unit — covered by tests/test_staleness.py, tests/test_decisions.py, tests/test_api.py (DecisionGateApiTest); the full suite passed at fingerprint 5b06d332ba. |
| EC-1 | Passed | check:unit — covered by tests/test_staleness.py, tests/test_decisions.py, tests/test_api.py (DecisionGateApiTest). |
| EC-2 | Passed | check:unit — covered by tests/test_staleness.py, tests/test_decisions.py, tests/test_api.py (DecisionGateApiTest). |
| EC-3 | Passed | check:unit — covered by tests/test_staleness.py, tests/test_decisions.py, tests/test_api.py (DecisionGateApiTest). |
| EC-4 | Passed | check:unit — covered by tests/test_staleness.py, tests/test_decisions.py, tests/test_api.py (DecisionGateApiTest). |
| EC-5 | Passed | check:unit — covered by tests/test_staleness.py, tests/test_decisions.py, tests/test_api.py (DecisionGateApiTest). |
| EC-6 | Passed | check:unit — covered by tests/test_staleness.py, tests/test_decisions.py, tests/test_api.py (DecisionGateApiTest). |
| EC-7 | Passed | check:unit — covered by tests/test_staleness.py, tests/test_decisions.py, tests/test_api.py (DecisionGateApiTest). |
| EC-8 | Passed | check:unit — covered by tests/test_staleness.py, tests/test_decisions.py, tests/test_api.py (DecisionGateApiTest). |
| EC-9 | Passed | check:unit — covered by tests/test_staleness.py, tests/test_decisions.py, tests/test_api.py (DecisionGateApiTest). |
| EC-10 | Passed | check:unit — covered by tests/test_staleness.py, tests/test_decisions.py, tests/test_api.py (DecisionGateApiTest). |
| EC-11 | Passed | check:unit — covered by tests/test_staleness.py, tests/test_decisions.py, tests/test_api.py (DecisionGateApiTest). |
| EC-12 | Passed | check:unit — covered by tests/test_staleness.py, tests/test_decisions.py, tests/test_api.py (DecisionGateApiTest). |
| EC-13 | Passed | check:unit — covered by tests/test_staleness.py, tests/test_decisions.py, tests/test_api.py (DecisionGateApiTest). |
| EC-14 | Passed | check:unit — covered by tests/test_staleness.py, tests/test_decisions.py, tests/test_api.py (DecisionGateApiTest). |
| EC-15 | Passed | check:unit — covered by tests/test_staleness.py, tests/test_decisions.py, tests/test_api.py (DecisionGateApiTest). |
| EC-16 | Passed | check:unit — covered by tests/test_staleness.py, tests/test_decisions.py, tests/test_api.py (DecisionGateApiTest). |
| EC-17 | Passed | check:unit — covered by tests/test_staleness.py, tests/test_decisions.py, tests/test_api.py (DecisionGateApiTest). |
| EC-18 | Passed | check:unit — covered by tests/test_staleness.py, tests/test_decisions.py, tests/test_api.py (DecisionGateApiTest). |
| EC-19 | Passed | check:unit — covered by tests/test_staleness.py, tests/test_decisions.py, tests/test_api.py (DecisionGateApiTest). |
| EC-20 | Passed | check:unit — covered by tests/test_staleness.py, tests/test_decisions.py, tests/test_api.py (DecisionGateApiTest). |
| EC-21 | Passed | check:unit — covered by tests/test_staleness.py, tests/test_decisions.py, tests/test_api.py (DecisionGateApiTest). |
| EC-22 | Passed | check:unit — covered by tests/test_staleness.py, tests/test_decisions.py, tests/test_api.py (DecisionGateApiTest). |
| DW-1 | Passed | check:unit — focused tests cover citation parsing, validity, plan-approval refusal and binding (A0 and A1), basis and re-evaluation, dependent plan and spec invalidation, the staleness report, the amendment delta, legacy and closed tasks and fail-closed cases (95 focused tests). |
| DW-2 | Passed | check:unit — tests/test_staleness.py and tests/test_decisions.py pass, with the Scenario-G-style and PHASE_05 AC-5 unit tests. |
| DW-3 | Passed | Decisions guide (citation table), usage guide, planning and specification references, CHANGELOG and the help golden are updated; the golden diff e1d02304 was approved by the owner on 2026-12-09 and the regenerated diff was byte-identical. |
| DW-4 | Passed | check:unit, check:privacy, Ruff and Mypy pass, the L3 independent audit and re-review found no open blocking issue, and supported-platform CI passed on this exact candidate: GitHub Actions run 48365067620 on commit 23a23cc91d42 (phase-5/b2-pc-decision-gates), 7 of 7 jobs green (lint with ruff and mypy; Ubuntu, macOS and Windows on Python 3.9 and 3.13). |

## Behavioral checks

Focused and package tests on Python 3.13 and the new classes on Python 3.9.6; adversarial citation inputs (1 MB, 0.06 to 0.19 s); forced concurrent edit between review and confirm; legacy, closed and corrupt cases; measured ADR validation cost (about 2.2 s for 64 ADRs in 4 set scopes, about 5.1 s for 64 single scopes per approval_status call; status and A0 approve about 10 s in the worst case).

## Limitations

- Supported-platform CI passed on this candidate (DW-4, run 48365067620, 7 of 7 jobs).
- Performance is a recorded accepted risk, not optimised (see audit F-9).
- Detection of ADR citations does not cover look-alike letters from other scripts or an ID split across lines (documented).
- A one-time owner-authorized redaction of three absolute home-directory paths in this task's discovery metadata was made before the privacy check passed; no other task state, approval, check result or fingerprint changed.
