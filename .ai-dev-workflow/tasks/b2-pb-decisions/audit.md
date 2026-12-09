# Audit: Bundle 2 P-B: decision records and approvals: F5.1.1, F5.1.2, F5.2.1, F5.2.2, F5.2.3, F5.5.2

**Review independence:** subagent
**Reviewer:** Claude subagent (Sonnet 5.5), 2026-12-09; an earlier independent review (2 Important findings fixed in 70cf52e) preceded it
**Reviewed scope:** `git diff 3d010dc..HEAD` (P-B branch before rebase), approved spec and plan, with focus on eligibility, must-conflict blocking, delegation and the approval path.

## Dimensions

- **A. Specification compliance:** FR-1 to FR-11 and AC-1 to AC-8 met.
- **B. Architecture compliance:** No new approval type, gate or engine; reuses engineering-approvals and the existing lock.
- **C. Code quality:** No dead code found.
- **D. Security and privacy:** `approved` is never storable; eligibility runs at review and again under the lock; receipts stay hash-bound; error messages name fields and ids, not values.
- **E. Edge cases:** EC-1 to EC-18 handled; minor robustness notes below.
- **F. Regression risk:** Existing approval behaviour unchanged; one documented behaviour change for `decision:` targets.
- **G. Test adequacy:** Failure paths covered; gaps listed in verification.md.
- **H. Scope compliance:** No unapproved additions.
- **I. Reliability and performance:** Fail-closed on unreadable records.

## Project standards checklist
Ruff and Mypy clean (68 source files); privacy scan clean (609 files); full suite 583 tests OK (7 skipped) on the rebased candidate.

## Findings

| ID | Severity | Dimension | Finding | Location | Disposition | Notes |
|----|----------|-----------|---------|----------|-------------|-------|
| F-1 | Important | D | Editing a delegated ADR kept its class and veto listing, bypassing the delegation checks and the owner's veto view | core/decisions.py write() | Fixed | An edit now withdraws class, class reason and listing; regression test added; suite re-run |
| F-2 | Minor | D | Approved status and policy "current" ignore the A0/A1 channel | core/decisions.py:213 | Deferred | Show the channel in list/show |
| F-3 | Minor | E | `requirement-changed` resolution accepts any REQ byte change (spec EC-7) | _merge_conflicts | Deferred | Show current priority |
| F-4 | Minor | D | `listed_at_gate` is set by the agent's own `present` call | cli/decisions.py | Deferred | Document or record only in A1 review |
| F-5 | Minor | C | Review summary rebuilt from a second store read | cli/generic_approvals.py:25 | Deferred | Build from review.members |
| F-6 | Minor | E | An approved ADR whose bytes return to the approved bytes shows approved again | display_status | Deferred | Document (hash-bound, consistent) |
| F-7 | Minor | E | A superseded ADR can move to needs-re-evaluation and then proposed | allowed() | Deferred | Matches spec literally |
| F-8 | Minor | I | Policy state read outside the store lock in classify/delegate | cli/decisions.py | Deferred | Take the lock |
| F-9 | Minor | I | `presentation()` fails on one corrupt unrelated ADR | cli/decisions.py | Deferred | Fail-closed, robustness only |

## Remediation log
F-1: fixed in 59d0c0a with a test; Ruff, Mypy, the privacy scan and the full suite re-run on the rebased candidate (583 tests OK). Minors F-2 to F-9 are deferred until after the Practical MVP under the owner's accelerated policy.
