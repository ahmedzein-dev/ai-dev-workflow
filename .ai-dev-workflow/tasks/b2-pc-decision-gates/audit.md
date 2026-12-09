# Audit: Bundle 2 P-C: decision-aware plan gates and staleness

**Review independence:** subagent
**Reviewer:** Claude subagents (Opus L3 audit; Sonnet narrow re-review of the fixes), 2026-12-09
**Reviewed scope:** `git diff 603a486..HEAD` outside the records folder: core/staleness.py (new), core/decisions.py, core/gates.py, core/spec.py, core/approval_review.py, core/requirements.py, api.py, errors.py, cli, tests, docs, approved spec v1 and plan v1.

## Dimensions

- **A. Specification compliance:** FR-1 to FR-10 and EC-1 to EC-22 reviewed; two Important gaps found and fixed.
- **B. Architecture compliance:** One leaf module composes P-A and P-B; `decisions.py` still does not import `generic_approvals.py`; receipt schema untouched.
- **C. Code quality:** No dead code found.
- **D. Security and privacy:** No approval, snapshot or stage change on refusal; engine-owned fields not client-suppliable; delegation never substitutes for a mandatory approval; replay of an old receipt cannot validate a changed ADR.
- **E. Edge cases:** Unreadable and corrupt records fail closed; closed tasks never re-evaluated.
- **F. Regression risk:** Legacy approvals unchanged except the specified legacy-plan rule; owner decision A for legacy ADRs without a basis.
- **G. Test adequacy:** Missing race and citation-variant tests added.
- **H. Scope compliance:** No unrelated changes.
- **I. Reliability and performance:** ADR validation cost is linear and bounded; measured and accepted (F-9).

## Project standards checklist
Ruff and Mypy clean; privacy scan clean; full suite OK; golden approved by the owner.

## Findings

| ID | Severity | Dimension | Finding | Location | Disposition | Notes |
|----|----------|-----------|---------|----------|-------------|-------|
| F-1 | Important | A | An A0 plan approval could bind fewer ADRs than its snapshot cites | api.py, core/staleness.py plan_problem | Fixed | plan.md read once; binding must equal snapshot citations; race test added; re-reviewed independently |
| F-2 | Important | A | Some ADR citations escaped the gate (italic, special dashes and spaces, non-ASCII digits) | core/staleness.py ADR_LIKE | Fixed | Widened; re-reviewed independently |
| F-3 | Minor | A | Hidden-character and full-width forms of a citation escaped detection | core/staleness.py | Fixed | NFKC view with invisible characters stripped; such forms are non-canonical problems and never citations; tests and 1 MB timing |
| F-4 | Minor | I | The staleness report and the gate could disagree about receipts | core/staleness.py report | Fixed | Same receipt filtering; test added |
| F-5 | Minor | A | Wrong next step for stale delegated ADRs | core/staleness.py next_step | Fixed | Re-evaluate then present; test added |
| F-6 | Minor | E | A task-list failure could fail the report | core/staleness.py report | Fixed | Reported as unavailable; test added |
| F-7 | Minor | A | CHANGELOG omitted two behavior changes | CHANGELOG.md | Fixed | Added |
| F-8 | Minor | A | Look-alike letters from other scripts and IDs split across lines are not detected | core/staleness.py | Accepted | Documented limit; owner scoped homoglyph detection out |
| F-9 | Minor | I | approval_status evaluates cited ADRs on every call (about 2.2 s for 64 ADRs in 4 set scopes, about 5.1 s for 64 single scopes; status and A0 approve about 10 s worst case) | core/staleness.py | Accepted | Bounded, dominated by P-B status re-verification; recorded for the engine-efficiency work |
| F-10 | Minor | A | Receipt choice uses the first covering scope, so a later set-scope re-approval leaves the binding unchanged | core/staleness.py _covering | Deferred | Effect harmless |
| F-11 | Minor | A | Plan text says a review-to-confirm change is caught under the engineering lock; the plan path uses the task lock | plan.md failure analysis | Deferred | Plan is frozen; the behavior is covered by the fresh review under the task lock and EC-13 |
| F-12 | Minor | E | Delegated validity is not tied to the revision listed at a gate, so a direct file edit keeps the ADR valid until bound | P-B behavior | Deferred | Not introduced here; relied on from P-B |
| F-13 | Minor | A | Mapped requirement count accepts any FR-n citation, not only existing FR items | core/staleness.py _mapped | Accepted | Fails closed; documented |

## Interpretations reviewed
Eight implementer interpretations were judged: seven acceptable. Legacy ADRs that name records but have no `basis` read "needs re-evaluation" until `decisions reevaluate` (frozen spec FR-5 versus FR-10): the owner chose option A, fail-closed, on 2026-12-09 and it is recorded in this task.

## Remediation log
F-1 and F-2 fixed and re-reviewed by a separate independent reviewer (no new Critical or Important). F-3 to F-7 fixed with regression tests. F-8 to F-13 are disclosed Minor limits.
