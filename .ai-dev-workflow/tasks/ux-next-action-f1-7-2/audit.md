# Audit: F1.7.2 One clear next action and progressive disclosure

**Review independence:** subagent
**Reviewer:** Claude subagent (Sonnet 5.5), 2026-12-09
**Reviewed scope:** `core/guidance.py`, `agents/claude_hooks.py`, `cli/commands.py` and `cli/helpers.py` output paths, `core/gates.py` refusal action, tests, goldens, approved spec v2 and plan v4.

## Dimensions

- **A. Specification compliance:** FR-1 to FR-8 and EC-1 to EC-9 reviewed; gaps found and fixed (F-1 to F-3).
- **B. Architecture compliance:** Guidance logic lives in one core module; the hook and CLI only format.
- **C. Code quality:** No dead code found.
- **D. Security and privacy:** No way found for a lead to suggest a gate bypass, a wrong stage or an unsupported approval; hook fail-closed behavior, redaction and the secret-like session handling intact.
- **E. Edge cases:** Closed, paused, malformed state and secret-like input probed.
- **F. Regression risk:** 21 refusals compared byte for byte against the base engine.
- **G. Test adequacy:** Missing tests identified and added for F-1 to F-3.
- **H. Scope compliance:** No unrelated changes.
- **I. Reliability and performance:** Prompt hook now evaluates gates on every prompt (about 0.2 s).

## Project standards checklist
Ruff and Mypy clean; privacy scan clean; full suite OK.

## Findings

| ID | Severity | Dimension | Finding | Location | Disposition | Notes |
|----|----------|-----------|---------|----------|-------------|-------|
| F-1 | Important | A | Hook preflight lead omitted the required --session | agents/claude_hooks.py | Fixed | Lead now carries --agent claude-code --session; regression test added |
| F-2 | Important | A | The Done line listed stages as passed in FIXING | core/guidance.py | Fixed | Only verified approvals and steps are reported; regression test added |
| F-3 | Important | A | Generic forward-refusal lead without a unique corrective action | core/gates.py | Fixed | Lead removed per the owner decision; refusals golden restored to base |
| F-4 | Minor | C | Up to three problems are joined with a semicolon in the compact Next line | core/guidance.py | Deferred | Cosmetic; the one action remains first |
| F-5 | Minor | I | The prompt hook runs full gate evaluation on every prompt | agents/claude_hooks.py | Accepted | About 0.2 s; no guard test |
| F-6 | Minor | G | Depth warnings in the compact view have no redaction test | tests | Deferred | Redaction itself is unchanged |

## Remediation log
F-1 to F-3 fixed in commit 77a8bae and verified by regression tests and the full suite at the consolidated candidate; not re-reviewed by the original reviewer. F-4 to F-6 are Minor and disclosed.
