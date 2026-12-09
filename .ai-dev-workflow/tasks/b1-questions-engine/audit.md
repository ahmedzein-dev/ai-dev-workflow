# Audit: Bundle 1 questions engine: F4.1.2, F4.1.3, F4.1.4, F4.4.1, F4.4.2

**Review independence:** subagent
**Reviewer:** Claude subagent (general-purpose), separate from the implementing agent
**Reviewed scope:** core/questions.py, core/requirements.py, cli/questions.py, cli/requirements.py, docs, guidance, golden help and tests/test_questions_engine.py, with verification.md and the approved spec v1 and plan v1

## Dimensions

- **A. Specification compliance:** All five FRs, EC-1..EC-7 and AC-1..AC-5 are met and tested; the roadmap AC-3 gate wording is a recorded limitation.
- **B. Architecture compliance:** Pure functions in core, printing in cli, guarded store writers reused; no new record family, stage or gate.
- **C. Code quality:** Per-record digest replaces the fragile store revision (F-6); no dead code found.
- **D. Security and privacy:** Task slugs validated (F-2); unknown text is scanned for secrets; privacy scan clean.
- **E. Edge cases:** Re-ask cycle, repeats, legacy records and bad owners covered (F-1, F-4, F-5).
- **F. Regression risk:** Full suite and goldens pass; new fields are optional so legacy records read unchanged.
- **G. Test adequacy:** 33 tests cover success, refusal and regression paths; each finding has a regression test.
- **H. Scope compliance:** None added beyond the approved scope; the AC-3 gate-blocking wording is not built and is recorded.
- **I. Reliability and performance:** Read commands are lock-free and write nothing; no network or async use.

## Project standards checklist

Ruff and Mypy clean, Python 3.9 standard library only, golden help regenerated, docs updated.

## Findings

Severity is Critical, Important or Minor. Disposition is Open, Fixed (and re-verified), Accepted (quote the
user's words in Notes) or Deferred (Minor only). If the review found nothing, write the line
"No findings." instead of table rows.

| ID | Severity | Dimension | Finding | Location | Disposition | Notes |
|----|----------|-----------|---------|----------|-------------|-------|
| F-1 | Important | Correctness | After a sanctioned re-ask was answered, `check` kept flagging the old record. | core/questions.py | Fixed | Settled re-asks now supersede the exact records they replace; regression tests added. |
| F-2 | Important | Security | `requirements map --task` did not validate the task name and could read outside the repository. | core/requirements.py | Fixed | Names validated with the slug pattern in all task entry points; tests added. |
| F-3 | Important | Correctness | `discover --record` could stop after creating some records when a text collided with a settled question. | core/questions.py | Fixed | Proposals skip texts already asked. |
| F-4 | Minor | Correctness | A message for an older question printed "None" and unknown printed non-JSON text. | core/questions.py, cli/questions.py | Fixed | Defaults added; `--json` returns the record and message. |
| F-5 | Important | Correctness | A re-ask without `--ref` lost the old question's dependencies (reviewer R-1/R-2). | core/questions.py | Fixed | The re-ask inherits refs and records which questions it supersedes. |
| F-6 | Important | Correctness | Store revisions cover a shared file, so editing one record flagged questions depending on another; the first per-record digest also missed diagram source (reviewer G-1). | core/questions.py | Fixed | The basis is a digest of the record's own content including its diagram. |

## Remediation log

F-1..F-6 fixed with regression tests; privacy (565 files, no findings), full unit suite (467 tests, 7 skipped), Ruff and Mypy re-run on the final code and pass.
