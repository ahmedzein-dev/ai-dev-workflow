# Verification: Bundle 2 P-A: requirement graph and baseline: F2.7.3, F4.2.1, F4.3.2, F4.3.4

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 697 files: no findings. | `18de021e9e` | 2026-12-09T15:44:18Z | claude-code |
| unit | passed | OK (skipped=7) | `18de021e9e` | 2026-12-09T15:44:19Z | claude-code |
<!-- aidw:checks:end -->

## Acceptance matrix

One row for every AC and EC in the approved spec and every "Done when" item, numbered DW-1, DW-2, … in
order. Status is Passed, Failed, Blocked or Not Verified. Evidence names the test, command or inspection;
for Blocked and Not Verified it says why. A check that did not run is never Passed.

| Item | Status | Evidence |
|------|--------|----------|
| AC-1 | Passed | check:unit — covered by tests/test_objectives.py, test_trace.py, test_requirement_baseline.py and test_requirements_records.py; the full suite (549 tests) passed on the rebased candidate; independent audit found no open Critical or Important finding. |
| AC-2 | Passed | check:unit — covered by tests/test_objectives.py, test_trace.py, test_requirement_baseline.py and test_requirements_records.py; the full suite (549 tests) passed on the rebased candidate; independent audit found no open Critical or Important finding. |
| AC-3 | Passed | check:unit — covered by tests/test_objectives.py, test_trace.py, test_requirement_baseline.py and test_requirements_records.py; the full suite (549 tests) passed on the rebased candidate; independent audit found no open Critical or Important finding. |
| AC-4 | Passed | check:unit — covered by tests/test_objectives.py, test_trace.py, test_requirement_baseline.py and test_requirements_records.py; the full suite (549 tests) passed on the rebased candidate; independent audit found no open Critical or Important finding. |
| AC-5 | Passed | check:unit — covered by tests/test_objectives.py, test_trace.py, test_requirement_baseline.py and test_requirements_records.py; the full suite (549 tests) passed on the rebased candidate; independent audit found no open Critical or Important finding. |
| AC-6 | Passed | check:unit — covered by tests/test_objectives.py, test_trace.py, test_requirement_baseline.py and test_requirements_records.py; the full suite (549 tests) passed on the rebased candidate; independent audit found no open Critical or Important finding. |
| AC-7 | Passed | check:unit — covered by tests/test_objectives.py, test_trace.py, test_requirement_baseline.py and test_requirements_records.py; the full suite (549 tests) passed on the rebased candidate; independent audit found no open Critical or Important finding. |
| AC-8 | Passed | check:unit — covered by tests/test_objectives.py, test_trace.py, test_requirement_baseline.py and test_requirements_records.py; the full suite (549 tests) passed on the rebased candidate; independent audit found no open Critical or Important finding. |
| AC-9 | Passed | check:unit — covered by tests/test_objectives.py, test_trace.py, test_requirement_baseline.py and test_requirements_records.py; the full suite (549 tests) passed on the rebased candidate; independent audit found no open Critical or Important finding. |
| EC-1 | Passed | check:unit — covered by tests/test_objectives.py, test_trace.py, test_requirement_baseline.py and test_requirements_records.py; see audit.md for the cases without a dedicated test. |
| EC-2 | Passed | check:unit — covered by tests/test_objectives.py, test_trace.py, test_requirement_baseline.py and test_requirements_records.py; see audit.md for the cases without a dedicated test. |
| EC-3 | Passed | check:unit — covered by tests/test_objectives.py, test_trace.py, test_requirement_baseline.py and test_requirements_records.py; see audit.md for the cases without a dedicated test. |
| EC-4 | Passed | check:unit — covered by tests/test_objectives.py, test_trace.py, test_requirement_baseline.py and test_requirements_records.py; see audit.md for the cases without a dedicated test. |
| EC-5 | Passed | check:unit — covered by tests/test_objectives.py, test_trace.py, test_requirement_baseline.py and test_requirements_records.py; see audit.md for the cases without a dedicated test. |
| EC-6 | Passed | check:unit — covered by tests/test_objectives.py, test_trace.py, test_requirement_baseline.py and test_requirements_records.py; see audit.md for the cases without a dedicated test. |
| EC-7 | Passed | check:unit — covered by tests/test_objectives.py, test_trace.py, test_requirement_baseline.py and test_requirements_records.py; see audit.md for the cases without a dedicated test. |
| EC-8 | Passed | check:unit — covered by tests/test_objectives.py, test_trace.py, test_requirement_baseline.py and test_requirements_records.py; see audit.md for the cases without a dedicated test. |
| EC-9 | Passed | check:unit — covered by tests/test_objectives.py, test_trace.py, test_requirement_baseline.py and test_requirements_records.py; see audit.md for the cases without a dedicated test. |
| EC-10 | Passed | check:unit — covered by tests/test_objectives.py, test_trace.py, test_requirement_baseline.py and test_requirements_records.py; see audit.md for the cases without a dedicated test. |
| EC-11 | Passed | check:unit — covered by tests/test_objectives.py, test_trace.py, test_requirement_baseline.py and test_requirements_records.py; see audit.md for the cases without a dedicated test. |
| EC-12 | Passed | check:unit — covered by tests/test_objectives.py, test_trace.py, test_requirement_baseline.py and test_requirements_records.py; see audit.md for the cases without a dedicated test. |
| EC-13 | Passed | check:unit — covered by tests/test_objectives.py, test_trace.py, test_requirement_baseline.py and test_requirements_records.py; see audit.md for the cases without a dedicated test. |
| EC-14 | Passed | check:unit — covered by tests/test_objectives.py, test_trace.py, test_requirement_baseline.py and test_requirements_records.py; see audit.md for the cases without a dedicated test. |
| EC-15 | Passed | check:unit — covered by tests/test_objectives.py, test_trace.py, test_requirement_baseline.py and test_requirements_records.py; see audit.md for the cases without a dedicated test. |
| EC-16 | Passed | check:unit — covered by tests/test_objectives.py, test_trace.py, test_requirement_baseline.py and test_requirements_records.py; see audit.md for the cases without a dedicated test. |
| EC-17 | Passed | check:unit — covered by tests/test_objectives.py, test_trace.py, test_requirement_baseline.py and test_requirements_records.py; see audit.md for the cases without a dedicated test. |
| EC-18 | Passed | check:unit — covered by tests/test_objectives.py, test_trace.py, test_requirement_baseline.py and test_requirements_records.py; see audit.md for the cases without a dedicated test. |
| DW-1 | Passed | Focused tests cover indexing, check reference errors, reference writes, objectives, target validation, derived status, the baseline report, the spec-approval binding (A0, A1) and fail-closed cases; check:unit passed. |
| DW-2 | Passed | Instructions, references, usage guide, engineering-records guide, CHANGELOG and the approved help golden are updated. |
| DW-3 | Passed | check:unit and check:privacy passed at the consolidated candidate; CI run 48343949813 (https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/48343949813) on commit 92dd75d5bb61 (code identical to candidate 63c4800e8336, fingerprint 18de021e9e1c): lint (Ruff, Mypy) and Ubuntu, macOS and Windows on Python 3.9 and 3.13 all succeeded. |

## Behavioral checks

Full suite and focused modules on the candidate rebased onto foundations 824d0bf; Ruff and Mypy clean.

## Limitations

- P-A's independent audit was performed on its code before consolidation; a final-source delta review covered only the integration interfaces (F1.7.2 delta review). Minor audit findings F-2 to F-6 remain deferred as recorded.
- Supported-platform CI passed on the consolidated candidate (see the acceptance matrix).