# Verification: F1.1.2 Detection report for missing capabilities

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 696 files: no findings. | `18de021e9e` | 2026-12-09T15:34:24Z | claude-code |
| unit | passed | OK (skipped=7) | `18de021e9e` | 2026-12-09T15:34:25Z | claude-code |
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
| DW-3 | Passed | check:unit and check:privacy passed at the consolidated candidate; CI run 48343949813 (https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/48343949813) on commit 92dd75d5bb61 (code identical to candidate 63c4800e8336, fingerprint 18de021e9e1c): lint (Ruff, Mypy) and Ubuntu, macOS and Windows on Python 3.9 and 3.13 all succeeded. |

## Behavioral checks

Disposable repositories per category, multi-line CI blocks, GitLab lists, and three adversarial review rounds over the command and path display rules.

## Limitations

- Secret protection is limited by design: the closed vocabulary protects CI command text only; other names and paths are printed as found with light masking, and only four CI systems are read (docs/usage.md).
- Supported-platform CI passed on the consolidated candidate (see the acceptance matrix).

<!-- aidw:evidence-revision 2 -->
