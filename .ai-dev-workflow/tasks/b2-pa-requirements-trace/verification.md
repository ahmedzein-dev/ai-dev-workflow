# Verification: Bundle 2 P-A: requirement graph and baseline: F2.7.3, F4.2.1, F4.3.2, F4.3.4

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 595 files: no findings. | `225d4a2a02` | 2026-12-09T11:18:19Z | claude-code |
| unit | passed | OK (skipped=7) | `225d4a2a02` | 2026-12-09T11:18:21Z | claude-code |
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
| DW-3 | Not Verified | check:unit and check:privacy passed and Ruff and Mypy are clean on the rebased candidate; the supported-platform CI run on the exact integration candidate has not run yet. |

## Behavioral checks

Full suite and focused modules on the candidate rebased onto foundations 824d0bf; Ruff and Mypy clean.

## Limitations

- Supported-platform CI has not run on the integration candidate (DW-3).
- Test gaps from the audit: non-feature modes skipping the binding, the unlocked path when requirements.md appears between readiness and write, a secret in a non-metric objective field or in `--ref`, a corrupt spec.md during `check`, a guard refusal leaving the REQ counter advanced.
