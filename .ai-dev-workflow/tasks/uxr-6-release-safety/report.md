# Final Report: UXR-6 release safety

## 1. Overall Status

**Status:** Completed with Limitations

Corrected candidate 7586112250955600cb6440e91ca771d2c78a3c58 passed local checks, focused independent re-verification of the
engine changes and release CI. Minor findings are deferred, and integration, tag, publication and installation await the owner.

## 2. What Was Implemented

The original implementation baseline is preserved. Progress, acceptance, check, audit and report evidence are bound to a monotonic
revision, the approved pair and verification inputs. Interrupted or unbound evidence fails closed.
External review corrections: a `new` analyzer policy without a trusted baseline no longer passes when issues exist (IR-1);
outdated optional-check evidence is retired and cannot support acceptance, including after a partial run (IR-2).

## 3. Specification Compliance

The three acceptance areas of spec v1 are Passed in verification.md. Built-in and parser checks are also bound to the engine code.

## 4. Testing Results

357 tests (1 skipped) on Python 3.13.2 and 3.9.6, ruff, mypy, privacy and version checks. Release CI run 47561844139 succeeded
in all seven jobs on the exact candidate. Disposable upgrade from v1.0.2 and rollback verified on that commit.
Earlier run 47546715811 on 31b4def failed both Windows jobs because of a test line-ending assumption; the fix changed tests only.

## 5. Code Audit

Critical and Important findings F-1 to F-8, F-15 to F-18 and F-22 are Fixed. The independent verdict on the engine changes was GO.
The later test-only Windows fix had no separate independent review. Minor findings F-9 to F-14 and F-19 to F-21 are Accepted by the owner (2026-12-06), with the limitations in section 6.

## 6. Edge Cases and Regression Risks

Code or verification-input changes now require the acceptance matrix again. Active legacy tasks need renewed plan approval and new
evidence. A distrusted legacy analyzer baseline cannot be re-established and fails closed under `new`. A current optional result that
is failed, blocked or not applicable does not limit the outcome. Windows and Linux are covered by release CI only; upgrade and
rollback were exercised on macOS with Python 3.13. Concurrent writers were not exercised.

Owner-accepted limitations (2026-12-06): any check needed to establish a mandatory acceptance criterion must be required, run with its
full invocation, and have its known inputs declared; optional or supplemental checks alone must not establish mandatory acceptance.
The analyzer baseline, external input, concurrency and platform-specific installation limits stay disclosed. The automatic evidence
guarantees are those the implementation provides, no stronger.

## 7. Pending Dependencies

Integration into phase-1/foundations was authorized by the owner for the exact candidate. Still separate owner decisions: v1.0.3 tag
and publication, and installed-engine update.

## 8. Next Actions

Fast-forward the exact candidate into phase-1/foundations and commit these closure records separately. Tag, publication and installed-engine update await separate owner decisions.
