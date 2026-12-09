# Final Report: F1.7.1 completion: verify AC-10 against the preserved baseline

## 1. Overall Status

**Status:** Completed with Limitations

Limitations: Python 3.9 ran locally only with no retained log; UX-A bytecode artifact F-1 cannot be rebuilt byte for byte; the engine does not recognise plan step S3b; interaction, command and question totals remain unavailable as recorded by the parent.

## 2. What Was Implemented
Evidence only: AC-10 mapping for UX-A and the 28-file replacement UX-B, reproducibility checks (28/28, 6/6), Python 3.9 local run, representativeness statement, parent integrity proof. No code.

## 3. Specification Compliance
FR-1 to FR-5 and AC-1 to AC-5 met within the limitations above; see verification.md.

## 4. Testing Results
Privacy scan: no findings (593 files). Repository suite: 442 tests OK (7 skipped). Fixture tests: 18/18 on 3.13.2; 18/18 on 3.9.23 (local, unretained log).

## 5. Code Audit
Independent subagent review: no Critical or Important findings; six Minor findings fixed, one accepted (see audit.md).

## 6. Edge Cases and Regression Risks
Parent byte-identical. Baselines are controlled small fixtures and make no improvement claim.

## 7. Pending Dependencies
None — nothing is pending.

## 8. Next Actions
F1.7.2 may cite this baseline.
