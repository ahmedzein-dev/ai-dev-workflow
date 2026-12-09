# Verification: F1.7.2 One clear next action and progressive disclosure

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 695 files: no findings. | `18de021e9e` | 2026-12-09T15:25:36Z | claude-code |
| unit | passed | OK (skipped=7) | `18de021e9e` | 2026-12-09T15:25:38Z | claude-code |
<!-- aidw:checks:end -->

## Acceptance matrix

One row for every AC and EC in the approved spec and every "Done when" item, numbered DW-1, DW-2, … in
order. Status is Passed, Failed, Blocked or Not Verified. Evidence names the test, command or inspection;
for Blocked and Not Verified it says why. A check that did not run is never Passed.

| Item | Status | Evidence |
|------|--------|----------|
| AC-1 | Passed | check:unit — covered by tests/test_next_action_guidance.py, tests/test_preflight_and_hooks.py, tests/test_golden.py; the full suite passed at the final fingerprint. |
| AC-2 | Passed | check:unit — covered by tests/test_next_action_guidance.py, tests/test_preflight_and_hooks.py, tests/test_golden.py; the full suite passed at the final fingerprint. |
| AC-3 | Passed | check:unit — covered by tests/test_next_action_guidance.py, tests/test_preflight_and_hooks.py, tests/test_golden.py; the full suite passed at the final fingerprint. |
| AC-4 | Passed | check:unit — covered by tests/test_next_action_guidance.py, tests/test_preflight_and_hooks.py, tests/test_golden.py; the full suite passed at the final fingerprint. |
| AC-5 | Passed | check:unit — covered by tests/test_next_action_guidance.py, tests/test_preflight_and_hooks.py, tests/test_golden.py; the full suite passed at the final fingerprint. |
| AC-6 | Passed | check:unit — covered by tests/test_next_action_guidance.py, tests/test_preflight_and_hooks.py, tests/test_golden.py; the full suite passed at the final fingerprint. |
| AC-7 | Passed | check:unit — covered by tests/test_next_action_guidance.py, tests/test_preflight_and_hooks.py, tests/test_golden.py; the full suite passed at the final fingerprint. |
| AC-8 | Passed | check:unit — covered by tests/test_next_action_guidance.py, tests/test_preflight_and_hooks.py, tests/test_golden.py; the full suite passed at the final fingerprint. |
| AC-9 | Passed | check:unit — covered by tests/test_next_action_guidance.py, tests/test_preflight_and_hooks.py, tests/test_golden.py; the full suite passed at the final fingerprint. |
| EC-1 | Passed | check:unit — covered by tests/test_next_action_guidance.py, tests/test_preflight_and_hooks.py, tests/test_golden.py; the independent audit also compared 21 refusals byte for byte against the base engine. |
| EC-2 | Passed | check:unit — covered by tests/test_next_action_guidance.py, tests/test_preflight_and_hooks.py, tests/test_golden.py; the independent audit also compared 21 refusals byte for byte against the base engine. |
| EC-3 | Passed | check:unit — covered by tests/test_next_action_guidance.py, tests/test_preflight_and_hooks.py, tests/test_golden.py; the independent audit also compared 21 refusals byte for byte against the base engine. |
| EC-4 | Passed | check:unit — covered by tests/test_next_action_guidance.py, tests/test_preflight_and_hooks.py, tests/test_golden.py; the independent audit also compared 21 refusals byte for byte against the base engine. |
| EC-5 | Passed | check:unit — covered by tests/test_next_action_guidance.py, tests/test_preflight_and_hooks.py, tests/test_golden.py; the independent audit also compared 21 refusals byte for byte against the base engine. |
| EC-6 | Passed | check:unit — covered by tests/test_next_action_guidance.py, tests/test_preflight_and_hooks.py, tests/test_golden.py; the independent audit also compared 21 refusals byte for byte against the base engine. |
| EC-7 | Passed | check:unit — covered by tests/test_next_action_guidance.py, tests/test_preflight_and_hooks.py, tests/test_golden.py; the independent audit also compared 21 refusals byte for byte against the base engine. |
| EC-8 | Passed | check:unit — covered by tests/test_next_action_guidance.py, tests/test_preflight_and_hooks.py, tests/test_golden.py; the independent audit also compared 21 refusals byte for byte against the base engine. |
| EC-9 | Passed | check:unit — covered by tests/test_next_action_guidance.py, tests/test_preflight_and_hooks.py, tests/test_golden.py; the independent audit also compared 21 refusals byte for byte against the base engine. |
| DW-1 | Passed | check:unit — F1.7.1 baseline reference is recorded in evidence/f171-baseline-reference.md; spec v2 and plan v4 approvals and preflight were recorded before code edits. |
| DW-2 | Passed | check:unit — focused stage, refusal, hook, security and JSON compatibility tests, including the three regression tests added for the audit findings. |
| DW-3 | Passed | The golden changes (help, status-task, refusals) were approved by the owner on 2026-12-09 for candidate 63c4800e8336; the owner decision is recorded in this task. |
| DW-4 | Passed | check:unit and check:privacy passed at the consolidated candidate; CI run 48343949813 (https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/48343949813) on commit 92dd75d5bb61 (code identical to candidate 63c4800e8336, fingerprint 18de021e9e1c): lint (Ruff, Mypy) and Ubuntu, macOS and Windows on Python 3.9 and 3.13 all succeeded. |

## Behavioral checks

Disposable repositories across all eleven stages, paused and closed tasks, invalid approvals, hook denials, unknown refusals, and a base-engine comparison of 21 refusals (byte-identical except the lead that was then removed).

## Limitations

- No improvement in effort or outcome is claimed: only wording and ordering were compared, no fresh UX-A or UX-B run; the audit fixes were confirmed by a final-source delta review and regression tests.
- Supported-platform CI passed on the consolidated candidate (see the acceptance matrix).

<!-- aidw:evidence-revision 2 -->
