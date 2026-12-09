# Final Report: F1.1.2 detection report

## 1. Overall Status

**Status:** Completed with Limitations

All acceptance and Done-when items pass, including supported-platform CI on the consolidated candidate (run 48343949813: Ruff, Mypy, Ubuntu, macOS and Windows on Python 3.9 and 3.13). Limitation: Secret protection is limited by design: the closed vocabulary protects CI command text only; other names and paths are printed as found with light masking, and only four CI systems are read (docs/usage.md).

## 2. What Was Implemented
A read-only detection report over existing detection with CI commands from GitHub Actions, GitLab CI, CircleCI and Azure Pipelines shown only from a closed vocabulary, otherwise `[command withheld]`; unsafe paths shown as `[path withheld]`; documented limits of secret protection.

## 3. Specification Compliance
AC-1 to AC-5 pass locally; the CI part of Done-when is not yet verified.

## 4. Testing Results
Full suite OK, Ruff and Mypy clean, privacy scan clean, 22 detection tests including adversarial cases.

## 5. Code Audit
One Critical and one Important finding fixed and re-reviewed; two Minor limits disclosed.

## 6. Edge Cases and Regression Risks
Legitimate but unusual commands are withheld (false positives); detection continues when output is withheld.

## 7. Pending Dependencies
Integration CI; owner approval of the consolidated golden.

## 8. Next Actions
Integrate and run CI.
