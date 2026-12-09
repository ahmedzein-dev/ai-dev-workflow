# Audit: Bundle 2 P-A: requirement graph and baseline: F2.7.3, F4.2.1, F4.3.2, F4.3.4

**Review independence:** subagent
**Reviewer:** Claude subagent (Sonnet 5.5), 2026-12-09; an earlier independent review (4 Important findings, fixed in fae9028, 09a4a40, 2ce46a4, 3e5eaab) preceded it
**Reviewed scope:** `git diff 3d010dc..HEAD` non-test files (18 files), tests, approved spec and plan, with focus on the four earlier fixes and the spec-approval baseline binding in `api.py`.

## Dimensions

- **A. Specification compliance:** FR-1 to FR-9 and AC-1 to AC-9 met; no new approval type, receipt or gate.
- **B. Architecture compliance:** Reuses the existing readiness check, `engineering-approvals` status and engineering lock; lock order task then engineering.
- **C. Code quality:** Typing-only mypy fixes; no dead code found.
- **D. Security and privacy:** Secret guard runs before objective validation and values are never echoed; citations are slug-validated and printed through a printable filter; the baseline binds only when the scope is current and fails closed on unreadable, missing, oversized or non-printable files; A0 and A1 both re-verify under the lock.
- **E. Edge cases:** Draft, stale, missing, corrupt, oversize and character cases covered; five hand-edited-record robustness minors below.
- **F. Regression risk:** Existing receipts and `engineering-approvals` output unchanged; legacy records read with null fields.
- **G. Test adequacy:** Failure paths covered; gaps are listed in verification.md.
- **H. Scope compliance:** No unapproved additions.
- **I. Reliability and performance:** Bounded writes and size guard.

## Project standards checklist
Ruff and Mypy clean (66 source files); privacy scan clean (595 files); full suite 549 tests OK (7 skipped) on the rebased candidate.

## Findings

| ID | Severity | Dimension | Finding | Location | Disposition | Notes |
|----|----------|-----------|---------|----------|-------------|-------|
| F-1 | Important | G | Branch was 8 commits behind foundations 824d0bf; the earlier 508-test pass was on the old base | integration | Fixed | Rebased onto 824d0bf, usage.md and help golden conflicts resolved, full suite re-run (549 OK) |
| F-2 | Minor | I | No engineering lock when no requirements.md or receipt exists at record time | api.py:900-903 | Deferred | Use `hold()` always |
| F-3 | Minor | E | `create` writes the META counter before the guard, leaving a numbering gap on refusal | store/engineering.py:237-239 | Deferred | Run the guard before writing META |
| F-4 | Minor | E | `spec_items` can raise for a corrupt spec.md and hides other check findings | core/trace.py:121 | Deferred | Catch per task |
| F-5 | Minor | D | `_printable` can echo up to 64 characters of a hand-edited REQ source | core/trace.py:117 | Deferred | Redact via find_secrets |
| F-6 | Minor | E | Non-dict disposition in a hand-edited Q record raises AttributeError | core/trace.py:46 | Deferred | isinstance guard |

## Remediation log
F-1: rebased onto 824d0bf; Ruff, Mypy, the privacy scan and the full suite re-run (549 tests OK). Minors F-2 to F-6 are deferred until after the Practical MVP under the owner's accelerated policy; none affects approval integrity.
