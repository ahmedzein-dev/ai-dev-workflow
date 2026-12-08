# Audit: F2.7.2 Generic Hash-Bound Approvals and Decision-Set Approvals

**Review independence:** independent agent
**Reviewer:** Dedicated Codex reviewer with focused recheck (original candidate); the replay was confirmed by a second pass comparing it with the reviewed commit
**Reviewed scope:** Approved changes at original commit 9bfc84a5af76c9bff9ee332e9359a0e01cddc2ef, replayed on v1.0.4 as 3218238. The replay was diffed file by file against the reviewed commit: implementation, tests and documentation are identical.

## Dimensions

- **A. Specification compliance:** Every FR, EC and AC is recorded Passed in verification.md.
- **B. Architecture compliance:** Core and CLI layers follow the existing record-store boundaries.
- **C. Code quality:** No change from the independently reviewed code.
- **D. Security and privacy:** A0 and A1 labelling stays separate; the public helper records A0 only (F-1 Fixed). Privacy scan is clean.
- **E. Edge cases:** Cancellation, stale members, legacy records and write failures are covered (EC-1 to EC-5).
- **F. Regression risk:** Full suite of 442 tests passed on the replay.
- **G. Test adequacy:** tests/test_generic_approvals.py covers approval, set and failure paths.
- **H. Scope compliance:** Only the six approved files changed; nothing was added.
- **I. Reliability and performance:** Cooperative lock and guarded single-file publication (F-2, F-3 Fixed).

## Project standards checklist

Checked compatibility, guarded changes and evidence scope.

## Findings

| ID | Severity | Dimension | Finding | Location | Disposition | Notes |
|----|----------|-----------|---------|----------|-------------|-------|
| F-1 | Important | Correctness | A public recording helper could label A1 outside the CLI. | Scoped implementation | Fixed | Public confirmation only records A0. The interactive CLI checks the local terminal and exact review confirmation. |
| F-2 | Important | Correctness | Current coverage could be computed across cooperative mutations. | Scoped implementation | Fixed | Verify the receipt and its live inputs under the same engineering-store guard. |
| F-3 | Minor | Correctness | Lock cleanup after publication could obscure the actual outcome. | Scoped implementation | Fixed | Give a safe inspection instruction whenever lock/persistence exit is uncertain. Label the manifest hash accurately. |

## Remediation log

F-1 to F-3 were corrected and independently rechecked (GO) on the original candidate. After the replay, unit (442 tests OK) and privacy were re-run on the exact tree.
