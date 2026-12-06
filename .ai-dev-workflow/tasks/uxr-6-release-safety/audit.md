# Audit: UXR-6 release safety

**Review independence:** subagent
**Reviewer:** Claude Code general-purpose subagent (three rounds: NO-GO, NO-GO, GO); an earlier Codex subagent audit preceded it; an external ChatGPT review of aff899b raised F-15 and F-16, followed by two more subagent rounds (NO-GO, GO)
**Reviewed scope:** task changes from `scope`, approved spec v1 and plan v1, recorded checks

## Dimensions

- **A. Specification compliance:** Spec behaviors covered; see findings.
- **B. Architecture compliance:** New core/evidence.py uses existing locking, writers and safe reads.
- **C. Code quality:** No open defect beyond the listed Minor items.
- **D. Security and privacy:** Inputs read through bounded safe reads; archives pass the secret check; privacy scan clean.
- **E. Edge cases:** A-B-A, interruption, legacy and CRLF cases exercised.
- **F. Regression risk:** Behaviour change: code fixes now require the acceptance matrix again (scenario test updated).
- **G. Test adequacy:** Gaps listed in F-14.
- **H. Scope compliance:** Within the approved scope; task config excluded from the candidate commit.
- **I. Reliability and performance:** No task lock held during external commands; interrupted renewal is retryable.

## Project standards checklist

No project standards files are configured; privacy scan and lint passed.

## Findings

| ID | Severity | Dimension | Finding | Location | Disposition | Notes |
|----|----------|-----------|---------|----------|-------------|-------|
| F-1 | Critical | A | Analyzer baseline permanently unusable after upgrade or definition change | api.py | Fixed | re-audited and re-tested |
| F-2 | Important | A | Blocked result not recordable with unreadable or large input | evidence.py | Fixed | re-audited and re-tested |
| F-3 | Important | A | KeyError for unbound legacy task on TESTING re-entry | api.py | Fixed | re-audited and re-tested |
| F-4 | Important | A | Interruption before pending marker left a dead end | evidence.py | Fixed | re-audited and re-tested |
| F-5 | Important | A | Changing check output discarded a completed audit | gates.py | Fixed | re-audited and re-tested |
| F-6 | Important | A | Unrelated decision discarded the acceptance matrix | gates.py | Fixed | re-audited and re-tested |
| F-7 | Important | A | Failing supplemental run ignored by gates | gates.py | Fixed | re-audited and re-tested |
| F-8 | Important | A | Failed analyzer baseline run stored as an unreplaceable empty baseline | api.py | Fixed | re-audited and re-tested |
| F-15 | Important | A | `new` analyzer policy passed without a trusted baseline (IR-1) | api.py | Fixed | reproduced, fixed, re-tested |
| F-16 | Important | A | Obsolete optional-check evidence could support acceptance after its input changed (IR-2) | gates.py | Fixed | reproduced, fixed, re-tested |
| F-17 | Important | E | A partial run refreshed an outdated optional full run | gates.py | Fixed | re-audited and re-tested |
| F-18 | Important | F | Pinned gate-policy transcript failed after a message change | tests | Fixed | full suite passed |
| F-19 | Minor | A | A current optional result that is failed, blocked or not applicable does not limit the outcome | gates.py | Accepted | owner: "I accept deferred findings F-9 through F-14 and F-19 through F-21" (2026-12-06), with the limitations in the report |
| F-20 | Minor | E | With only partial runs, a different subset refreshes optional evidence | gates.py | Accepted | owner: "I accept deferred findings F-9 through F-14 and F-19 through F-21" (2026-12-06), with the limitations in the report |
| F-21 | Minor | C | Invalid input list on a previously run optional check gives an unclear message | evidence.py | Accepted | owner: "I accept deferred findings F-9 through F-14 and F-19 through F-21" (2026-12-06), with the limitations in the report |
| F-22 | Important | G | Release CI failed on Windows: a regression test assumed LF endings | tests | Fixed | reproduced with CRLF, fixed, re-tested |
| F-9 | Minor | G | Decision during AUDIT with required manifest-diff resets the audit record | gates.py | Accepted | owner: "I accept deferred findings F-9 through F-14 and F-19 through F-21" (2026-12-06), with the limitations in the report |
| F-10 | Minor | G | Engine change requires the matrix again for built-in/parser projects (documented) | evidence.py | Accepted | owner: "I accept deferred findings F-9 through F-14 and F-19 through F-21" (2026-12-06), with the limitations in the report |
| F-11 | Minor | G | Distrusted legacy analyzer baseline cannot be re-established; it now fails closed under `new` and says why | api.py | Accepted | owner: "I accept deferred findings F-9 through F-14 and F-19 through F-21" (2026-12-06), with the limitations in the report |
| F-12 | Minor | G | Plain command checks are not bound to engine code | evidence.py | Accepted | owner: "I accept deferred findings F-9 through F-14 and F-19 through F-21" (2026-12-06), with the limitations in the report |
| F-13 | Minor | G | Checks writing non-ignored files are never recorded | api.py | Accepted | owner: "I accept deferred findings F-9 through F-14 and F-19 through F-21" (2026-12-06), with the limitations in the report |
| F-14 | Minor | G | Remaining test limits: the legacy closed task is simulated by stripping fields (real old engines were probed) | tests | Accepted | owner: "I accept deferred findings F-9 through F-14 and F-19 through F-21" (2026-12-06), with the limitations in the report |

## Remediation log

Inherited from the Codex audit: five findings and two follow-ups (built-in input binding, legacy provenance, final-report revalidation, same-revision matrix, archived checks, template binding, CRLF); re-verified by the Claude auditor. Findings above were fixed, then `unit` and `privacy` re-run on the final code and both passed.
