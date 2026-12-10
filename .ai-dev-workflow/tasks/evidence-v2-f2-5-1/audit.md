# Audit: Evidence v2 (F2.5.1)

**Review independence:** independent agent
**Reviewer:** a separate general-purpose subagent (claude-sonnet-5-5) given only the diff, the approved spec and plan, and no conclusions; the implementing agent then fixed and re-tested every finding it accepted
**Reviewed scope:** api.py, cli/main.py, cli/commands.py, core/environment.py, store/logs.py, store/metadata.py, tests/test_evidence_v2.py, tests/test_api.py, the docs and CHANGELOG, the recorded evidence, approved spec v1 and plan v1

## Dimensions

- **A. Specification compliance:** FR-1 to FR-9, EC-1 to EC-21 and AC-1 to AC-13 are met. Deviation: tests/test_api.py `normalized` now ignores `environment.head` (AC-11 said existing tests need no change); the compared repositories have different commit ids by construction.
- **B. Architecture compliance:** `core/environment.py` is pure; file-system code is in `store/metadata.py` and `store/logs.py`; the layer test passes. The trust gate, store, runner, fingerprints and freshness are unmodified.
- **C. Code quality:** Ruff and Mypy clean; no duplicated rules (the secret screen, account-home rule and lock are reused).
- **D. Security and privacy:** Redact, truncate, then validate the exact final bytes before writing; owner-only modes verified; no path, user, host or secret in the record; secret-like values and tool names are dropped; metadata reads are bounded, ordinary-file-only and non-blocking.
- **E. Edge cases:** Covered by tests (see the matrix); the review's collision, late-lock-holder, containment-error and read-error cases were fixed.
- **F. Regression risk:** All fields are additive; freshness and fingerprints are tested identical with and without them; older state is read as before; baseline entries are unchanged.
- **G. Test adequacy:** 39 tests in the new module plus five mutation checks; the weak observation-order test found by the review was replaced.
- **H. Scope compliance:** Nothing beyond the approved spec; the three planned test files were consolidated into one, accepted by the owner.
- **I. Reliability and performance:** Retention and publication happen under one project-wide lock; abandoned temporary files are cleaned; a log failure never stops a result being recorded.

## Project standards checklist

No area-specific standards; the PROJECT.md checklist items on tests, documentation and records are met.

## Findings

Severity is Critical, Important or Minor. Disposition is Open, Fixed (and re-verified), Accepted (quote the
user's words in Notes) or Deferred (Minor only). If the review found nothing, write the line
"No findings." instead of table rows.

| ID | Severity | Dimension | Finding | Location | Disposition | Notes |
|----|----------|-----------|---------|----------|-------------|-------|
| F-1 | Important | I | A writer that waited for the lock could leave 21 logs (mtime taken before the lock) | store/logs.py write_log, apply_retention | Fixed | mtime set under the lock; the file just written counts first; test added; module run repeatedly |
| F-2 | Minor | D | A name collision could fall through to a rename that overwrites | store/logs.py | Fixed | FileExistsError is refused; test added |
| F-3 | Important | D | A secret-like tool name from a metadata file was stored unscreened | core/environment.py | Fixed | names screened like values; test added |
| F-4 | Minor | A | A process that started but could not be contained, or whose output could not be read, was recorded without the environment or with a made-up empty digest | api.py run_check | Fixed | environment recorded, no digest or log without a runner digest; tests added |
| F-5 | Minor | F | Baseline entries received the new fields | api.py run_check | Fixed | guarded; covered by the guard only, no end-to-end test (needs a real analyzer) |
| F-6 | Minor | D | A metadata file swapped for a FIFO could block the read | store/metadata.py | Fixed | O_NONBLOCK added |
| F-7 | Minor | E | Loose text such as `john smith 3` was accepted as a constraint | core/environment.py | Fixed | terms must be operator plus version; test added |
| F-8 | Important | G | The pre-execution test counted calls only and could not fail on a late capture | tests/test_evidence_v2.py | Fixed | asserts order and the pre-run value |
| F-9 | Minor | E | `--keep-log` is silently ignored for built-in, blocked, not-applicable and baseline runs | api.py | Deferred | the spec says the option does not exist for built-ins; no result is affected |
| F-10 | Minor | I | A log can remain unreferenced when the run is refused afterwards (state changed, inputs changed) | api.py | Deferred | not a leak; counted by retention |
| F-11 | Minor | D | Production code does not check Windows ACLs itself | store/logs.py | Deferred | per the approved plan the test is the control; it passed on both Windows jobs |
| F-12 | Minor | E | Deeply nested package.json within the size limit loses the environment object silently | api.py | Deferred | the run is still recorded |

## Remediation log

F-1 to F-8 fixed in the working tree after the review and re-tested: the new module passes (39 tests, repeated), ruff and mypy are clean. The engine `privacy` and `unit` checks passed on the final code (fingerprint b826e0fb33), after one failing test (`test_api` head normalization) was corrected. The first CI run (48acb88) failed two Windows tests (a CRLF assumption and the `OWNER RIGHTS` principal in the permission test); both were test faults, fixed in 77a0719, and run 48550569135 on 77a0719 passed 7/7.
