# Audit: F1.7.1 completion: verify AC-10 against the preserved baseline

**Review independence:** subagent
**Reviewer:** Claude subagent (Sonnet 5.5), 2026-12-09
**Reviewed scope:** every file in `evidence/`, `verification.md`, approved spec v2 and plan v2, the parent task directory (read-only) and the preserved UX-A and replacement fixtures. No source, test or golden file changed in this task.

## Dimensions

- **A. Specification compliance:** FR-1 to FR-5 met. The AC-10 mapping was checked cell by cell against the parent files; no invented value and no label upgraded.
- **B. Architecture compliance:** Not applicable (records only).
- **C. Code quality:** Not applicable.
- **D. Security and privacy:** Official privacy scan: 593 files, no findings. No secret or personal data added.
- **E. Edge cases:** EC-1 to EC-5 handled; no hash mismatch (28/28, 6/6; reviewer also matched 26 of 28 other UX-A blobs, the 2 differences being intended).
- **F. Regression risk:** None: parent 30-file listing byte-identical before and after (re-hashed independently).
- **G. Test adequacy:** The 18 fixture tests ran on Python 3.13.2 and (locally, no retained log) 3.9.23; repository suite 442 tests OK.
- **H. Scope compliance:** No new measurement, fixture or claim of improvement.
- **I. Reliability and performance:** Not applicable.

## Project standards checklist
Privacy scan passed; no code files changed.

## Findings

| ID | Severity | Dimension | Finding | Location | Disposition | Notes |
|----|----------|-----------|---------|----------|-------------|-------|
| F-1 | Minor | A | Python 3.9 result rests on a contemporaneous note; no log retained | verification.md | Fixed | Stated in AC-2 row and Limitations |
| F-2 | Minor | A | Non-standard status text in AC-2 | verification.md | Fixed | Now Passed with the limit in Evidence |
| F-3 | Minor | A | Only 6 UX-A files hash-recorded | ux-a-reproducibility.md | Fixed | Reviewer cross-check (26 of 28) added |
| F-4 | Minor | A | Record-overhead values not like-for-like | ac10-mapping.md | Fixed | Note added |
| F-5 | Minor | A | No Python version cell for replacement | ac10-mapping.md | Fixed | Cross-reference added |
| F-6 | Minor | A | Rows AC-5, EC-4, DW-2 pending review | verification.md | Fixed | Updated |
| F-7 | Minor | H | Engine does not recognise plan step S3b | plan.md | Deferred | Evidenced in ux-a-reproducibility.md; not markable in the engine |

## Remediation log
Minors F-1 to F-6 applied as record edits; privacy and unit results (fingerprint 309089226c) remain valid because no code changed. Parent listing to be re-taken once more at close.
