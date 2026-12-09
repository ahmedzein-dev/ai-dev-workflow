# Verification: F1.1.2 Detection report for missing capabilities

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 559 files: no findings. | `1a359293d6` | 2026-12-09T12:09:31Z | claude-code |
| unit | passed | OK (skipped=7) | `1a359293d6` | 2026-12-09T12:09:32Z | claude-code |
<!-- aidw:checks:end -->

## Acceptance matrix

One row for every AC and EC in the approved spec and every "Done when" item, numbered DW-1, DW-2, … in
order. Status is Passed, Failed, Blocked or Not Verified. Evidence names the test, command or inspection;
for Blocked and Not Verified it says why. A check that did not run is never Passed.

| Item | Status | Evidence |
|------|--------|----------|
| AC-1 | Passed | check:unit — covered by tests/test_detection_report.py (22 tests incl. adversarial command and path cases); full suite passed on this code. |
| AC-2 | Passed | check:unit — covered by tests/test_detection_report.py (22 tests incl. adversarial command and path cases); full suite passed on this code. |
| AC-3 | Passed | check:unit — covered by tests/test_detection_report.py (22 tests incl. adversarial command and path cases); full suite passed on this code. |
| AC-4 | Passed | check:unit — covered by tests/test_detection_report.py (22 tests incl. adversarial command and path cases); full suite passed on this code. |
| AC-5 | Passed | check:unit — covered by tests/test_detection_report.py (22 tests incl. adversarial command and path cases); full suite passed on this code. |
| EC-1 | Passed | check:unit — covered by tests/test_detection_report.py (22 tests incl. adversarial command and path cases). |
| EC-2 | Passed | check:unit — covered by tests/test_detection_report.py (22 tests incl. adversarial command and path cases). |
| EC-3 | Passed | check:unit — covered by tests/test_detection_report.py (22 tests incl. adversarial command and path cases). |
| EC-4 | Passed | check:unit — covered by tests/test_detection_report.py (22 tests incl. adversarial command and path cases). |
| EC-5 | Passed | check:unit — covered by tests/test_detection_report.py (22 tests incl. adversarial command and path cases). |
| EC-6 | Passed | check:unit — covered by tests/test_detection_report.py (22 tests incl. adversarial command and path cases). |
| DW-1 | Passed | check:unit — tests cover each category, evidence, confidence, multi-line CI, edge cases and the adversarial redaction cases. |
| DW-2 | Passed | Usage guide updated (display rule, closed vocabulary, limits of secret protection); the help golden diff was approved by the owner earlier and is applied. |
| DW-3 | Not Verified | check:unit and check:privacy passed and Ruff and Mypy are clean; supported-platform CI has not run on the exact integration candidate. |

## Behavioral checks

Disposable repositories per category, multi-line CI blocks, GitLab lists, and three adversarial review rounds over the command and path display rules.

## Limitations

- Supported-platform CI has not run on the integration candidate (DW-3).
- Secret protection is limited: the closed vocabulary protects CI command text only; other names and paths are printed as found with light masking (see docs/usage.md).

<!-- aidw:evidence-revision 2 -->
