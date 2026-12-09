# Audit: Bundle 1 profiles and discovery content: F3.1.3, F3.2.2, F4.2.2, F5.5.1

**Review independence:** subagent
**Reviewer:** Claude (independent subagent sessions, different from the implementing session; first review of commit 409c526, second of the F-1 fix 7c3216e)
**Reviewed scope:** the files from `workflow.py scope`, the recorded evidence, and the approved spec and plan.

## Dimensions

- **A. Specification compliance:** Every FR, EC and AC is implemented and each has a test that fails if the behavior is removed (first review). The owner directed a narrower F-1 outcome: discovered topics are candidates, not automatic questions.
- **B. Architecture compliance:** Reuses depth metadata (optional `topics_na`), profile schema v1 and the question ledger. No new stage, gate or record family.
- **C. Code quality:** Small helpers; Minor items F-7 and F-9 recorded below.
- **D. Security and privacy:** Reasons go through the existing text and secret guard, IDs are validated, reasons are stored only in state.json. No findings.
- **E. Edge cases:** Missing, modified or invalid profiles fall back to generic and are named; both-dispositions conflict refused; legacy depth metadata read unchanged.
- **F. Regression risk:** Existing question-engine tests were updated for core-only `discover --record`; the full suite passes (507 tests, 7 skipped).
- **G. Test adequacy:** Good. The second review found no test for the not-applicable skip in discover; added and passing.
- **H. Scope compliance:** Nothing unapproved found; no rendered-result tooling, no ADR logic.
- **I. Reliability and performance:** Minor item F-7 (advisory rebuilds the profile report on each task summary) deferred.

## Project standards checklist

Privacy scan clean; Ruff and Mypy clean; docs and golden help updated; no release, no installed-engine change.

## Findings

| ID | Severity | Dimension | Finding | Location | Disposition | Notes |
|----|----------|-----------|---------|----------|-------------|-------|
| F-1 | Important | F | `questions discover --record` at L2/L3 recorded all topics as open questions | core/questions.py, cli/questions.py | Fixed | Owner decision 2026-12-09: topics are internal candidates, not automatic questions. `--record` now records only the core topics and skips topics recorded not applicable; the others stay candidates for `questions ask`. Re-verified: unit, privacy, CI run 48243440427 (7 jobs). |
| F-2 | Important | E | A topic disposition could not be corrected | api.py depth update | Fixed | Latest disposition wins; same-call conflict refused; test added. Re-verified in the same runs. |
| F-3 | Important | G/A | Second review: no test for the not-applicable skip; docs still said `--record` records all topics | tests/test_questions_engine.py, docs/usage.md, references/discovery-and-dependencies.md | Fixed | Test added; docs and guidance updated in 121437b; verified by the same CI run. |
| F-4 | Minor | E | Path-glob UI false positives (android/*, ios/*, web/*) | core/topics.py | Deferred | Advisory only; silenced by recording topics not applicable. |
| F-5 | Minor | A | Unconfirmed profile matched by path is merged into the report | core/topics.py | Deferred | The report flags it as not confirmed. |
| F-6 | Minor | D | `--topic-na` accepts unknown topic IDs | api.py | Deferred | Typo gives no warning. |
| F-7 | Minor | I | Advisory rebuilds the report on every task summary | api.py, core/topics.py | Deferred | Performance only. |
| F-8 | Minor | A | `depth` output hides `topics_na` | api.py | Deferred | Visible through `topics`. |
| F-9 | Minor | H | Generic and backend topics overlap in meaning | profiles | Deferred | Near-duplicate candidates. |
| F-10 | Minor | H | Guidance omits `--expect-revision` in one example | guidance.md | Deferred | usage.md has it. |

## Remediation log

F-2 fixed in a935780, F-1 in 7c3216e, F-3 in 121437b. Re-run after the final change: engine `privacy` (577 files, no findings) and `unit` (OK, 7 skipped) at code fingerprint 5f1f811932; full local suite 507 tests; Ruff and Mypy clean; supported-platform CI run 48243440427 on 121437b succeeded for all seven jobs.
