# Audit: Bundle 2 P-C: decision-aware plan gates and staleness: F5.3.1, F5.3.2

**Review independence:** subagent
**Reviewer:** Claude subagent (Sonnet), focused delta review of 2026-12-09 directed by the owner (did not write the code and did not perform the original audit), traced to the original independent L3 audit by Claude subagents (Opus L3 audit; Sonnet narrow re-review of the fixes)
**Reviewed scope:** This is a delta review, not a repeat of the full audit. **Original audit:** the independent L3 audit committed in 23a23cc91d42 (`audit.md` sha256 `6553ed354436763083303ea4a9f5d9046c8830ec201b2a579df80bad3b64f92d`), preserved byte-identically in `evidence-history/` (archived by the engine on re-entry) and in git history. **Reviewed changes:** the original audit reviewed `git diff 603a486..HEAD` outside the records folder (20 files) at HEAD 23a23cc91d42; the delta since then is limited to the records folder (DW-4 row and report text in `verification.md` and `report.md`, plus workflow bookkeeping in `state.json`). No source file, approval, check result or fingerprint changed.

## Dimensions

Each dimension is carried over from the original audit; the delta review confirmed that nothing it assessed has changed.

- **A. Specification compliance:** Unchanged. The original audit's findings F-1 to F-13 and their dispositions are preserved below; no source change since.
- **B. Architecture compliance:** Unchanged; no source change.
- **C. Code quality:** Unchanged; no source change.
- **D. Security and privacy:** Unchanged; no source change. The one-time owner-authorized redaction of three absolute home-directory paths in discovery metadata (before the privacy check passed) is disclosed in the report; the privacy check passed afterwards on fingerprint 5b06d332ba.
- **E. Edge cases:** Unchanged.
- **F. Regression risk:** Unchanged.
- **G. Test adequacy:** Unchanged; the unit and privacy check results were not re-run because their evidence (fingerprint 5b06d332ba) remains valid.
- **H. Scope compliance:** Unchanged; the delta touches only records.
- **I. Reliability and performance:** Unchanged. Supported-platform CI is now verified (below).

## Project standards checklist

Ruff and Mypy pass in CI lint on the exact commit; the privacy scan is clean (check:privacy, fingerprint 5b06d332ba); the unit check passes (check:unit, fingerprint 5b06d332ba); the owner approved the help golden. No standards item changed.

## Delta-review checks (all verified by the reviewer with commands, read-only)

1. **Reviewed source unchanged:** HEAD equals 23a23cc91d42 and the remote branch tip; `git diff HEAD` outside the records folder is empty.
2. **CI:** GitHub Actions run 48365067620, conclusion success, head_sha 23a23cc91d42, 7 of 7 jobs green (lint with ruff and mypy; Ubuntu, macOS and Windows on Python 3.9 and 3.13). The CI-tested code is the audited code.
3. **DW-4 update:** `verification.md` differs from HEAD only in the DW-4 row (Not Verified to Passed, citing the run) and the matching limitation line; the check rows (unit, privacy) and fingerprint are unchanged.
4. **State and approvals:** approvals (spec v1, plan v2), checks, decisions, progress, evidence revision and matrix context equal HEAD; the differing keys are stage, history (two re-entry entries with the recorded reason), update time, audit context, report context (cleared by the engine on re-entry) and the unresolved-findings list.
5. **Findings carried over:** the 13 findings below are identical in IDs, severities, dispositions and notes to the original audit.
6. **Archive:** the archived original audit is byte-identical to the committed one (hash above).

## Findings

Severity is Critical, Important or Minor. Disposition is Open, Fixed (and re-verified), Accepted (quote the
user's words in Notes) or Deferred (Minor only). If the review found nothing, write the line
"No findings." instead of table rows.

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

## Remediation log

Original audit: F-1 and F-2 (Important) were fixed and re-reviewed by a separate independent reviewer with no new Critical or Important finding; F-3 to F-7 were fixed with regression tests; F-8 to F-13 are disclosed Minor limits. Delta review: no new finding, no finding re-opened or re-rated; no check was re-run because the evidence remains valid. The original audit's judgment of eight implementer interpretations (legacy ADRs without a basis read needs re-evaluation, owner option A, 2026-12-09) stands unchanged.
