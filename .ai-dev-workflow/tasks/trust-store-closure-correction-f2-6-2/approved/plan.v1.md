# Implementation Plan: F2.6.2 closure correction

> Spec: v1 · 9a5beb92
> Frozen once approved. Progress is recorded with `workflow.py step`, never by editing this plan.

## 1. Goal

Keep a literal `--` as the first runtime argument through review, confirmation and execution, and record the deviation explanation and the actual chronology (FR-1 to FR-4).

## 2. Current Behavior

Before commit 61380fb, `cli/main.py` `main` removed the first `--` from `args.extra` after the parser had already dropped one, so a literal leading `--` was lost and the confirmed effective command differed from the reviewed one. Files inspected: `cli/main.py`, `api.py` (`run_check`, `_trust_gate`), `core/checks.py`, `tests/test_trust.py`.

## 3. Proposed Solution

Already implemented at the owner's direction (commit 61380fb, before this plan's approval): after parsing, `main` sets `args.extra` to the raw command-line tokens after the first `--`, for every command that has an `extra` argument. This follows the existing `parse_args`/`main` pattern and is independent of the Python version. Alternative rejected: patching the parser per Python version, which is fragile.

## 4. Affected Areas

`skills/ai-dev-workflow/scripts/aidw/cli/main.py`; `tests/test_trust.py` (new `LiteralDelimiterTest`); the final report of this task (execute deviation, chronology).

## 5. Implementation Steps

- **S1:** Take the arguments after the first `--` verbatim from the command line in `main` (FR-1, EC-1, EC-4). Done in 61380fb.
- **S2:** Add regression tests for a leading literal `--`, the different-identity refusal and a supplemental command containing `--` (FR-2, EC-1, EC-2, EC-3). Done in 61380fb.
- **S3:** Run the checks on the final code; use the CI result of the corrected candidate; record verification and audit (AC-4).
- **S4:** Write the report: the `execute` seam explanation, every deviation, the chronology, and the golden approval (FR-3, FR-4, AC-5).

## 6. Important Technical Decisions

None — one small change; the alternative is rejected in section 3.

## 7. Edge Cases

EC-1 and EC-3 are covered by tests that run the real program and read what it received; EC-2 by a run that must be refused; EC-4 by the existing tests, which pass unchanged.

## 8. Testing Plan

`test_trust.LiteralDelimiterTest` proves AC-1 to AC-3 and a mutation (restoring the old code) fails it. The full suite, Ruff, Mypy, the privacy scan and the seven-job CI on the exact candidate prove AC-4. Reading the report proves AC-5.

## 9. Risks and Dependencies

None — argument handling only; no golden file changes. One earlier CI run failed because of a separate roadmap-count mismatch in a records commit (fixed in fd068a6); its CI result is the corrected candidate's evidence.

## 10. Expected Result

A literal `--` among runtime arguments is preserved everywhere, and the closure record is accurate and ordered.
