# Final Report: F1.7.1 — Reproducible UX-A and UX-B baseline

## 1. Overall Status

**Status:** Partially Completed

The bounded valid UX-A and replacement UX-B baseline satisfies the approved acceptance matrix and was independently accepted for baseline use. The final independent review found no remaining blocker to the owner's authorized local closure. The engine permits at most Partially Completed because the original 29-file seed composition is an owner-Accepted Important deviation (F-1) and the original unauthorized UX-B execution is an owner-Accepted historical Critical finding (F-4). This status does not retroactively authorize that execution or resolve TD-19.

## 2. What Was Implemented

This evidence task changed no production source. It preserved the completed UX-A small-fix fixture and its genuine approvals. It also preserved the first UX-B fixture, whose recorded plan approval came from an unsent draft and whose implementation and closure are nonqualifying historical evidence. A separate 28-file UX-B replacement used the pinned v1.0.1 installed engine, development source `060b54b6769509350a801bd9aa8434362b600c00`, and the approved configuration/template/rules. The owner genuinely approved its specification SHA-256 `5ba12f1b9488acda8755fa57f7c38fe0dc2eeccd6d6b17e49e819556dd2d249b` and plan SHA-256 `8738aed76b22193288283864c3ec8f25190ec59cd056248fa4fc51349b475e91` before preflight and code edits. That fixture reached an active FINAL_REPORT recorded stop with `outcome: null`; it was not formally closed.

The parent evidence links the seed provenance, approval chronology, historical context and six metric groups. See `verification.md`, `audit.md`, `evidence/metric-recount.md`, `evidence/ux-b-replacement-metric-recount.md`, and the preserved earlier report `evidence/report-before-final-disposition.md`.

## 3. Specification Compliance

AC-1 through AC-3, EC-1 through EC-6 and DW-1 through DW-4 are marked Passed with bounded evidence in `verification.md`. The independent parent reviewer accepted the replacement's recorded stop as an endpoint permitted by the revised plan and the six metric groups' measured, estimated or justified unavailable labels. It found no observed F1.7.3 contamination; shared-host read access was not technically denied, so complete isolation is not claimed. The original unauthorized UX-B is excluded from the qualifying pair. No productivity improvement, competitive superiority or production-mobile outcome is inferred.

## 4. Testing Results

The managing source fingerprint `1eead6dee6` passed the official full unit check: **243/243** tests in 188.221 seconds. The latest official parent privacy check scanned **255 files with zero findings** after preserving the earlier report as evidence. Record integrity and scope checks passed; no production source files were attributed to this task. UX-A passed 4/4 unit and 4/4 targeted runtime checks. The valid replacement UX-B passed 18/18 unit tests on Python 3.13.2 and its 37-file privacy scan found zero issues. The original unauthorized UX-B's 13/13 test result remains historical technical evidence only. Python 3.9 was not run for the replacement fixture, and no live mobile UI, backend or device was tested.

## 5. Code Audit

The independent replacement candidate audit was GO for its bounded implementation and evidence. The independent parent reassessment was GO for presenting the bounded valid baseline, with the historical finding and scope limits retained. F-1 is Important/Accepted by the owner as a disclosed original fixture-composition deviation. F-2 is Important/Fixed after an independent recount reassessment. F-3 is Minor/Deferred for the original bootstrap transcript and bytecode portability limit. F-4 is Critical/Accepted by the owner as the preserved original authorization failure; the valid replacement remediates its baseline-eligibility consequence only. The original approval snapshot and records remain unchanged. TD-19 remains open as a separate product-level approval-source authenticity risk.

## 6. Edge Cases and Regression Risks

Original seeds contained 29 selected files rather than the complete 225-file source tree; the replacement had 28 semantic tracked files without the accidental bytecode. These are controlled Python fixtures, not full-repository or real-project measurements. Complete replacement interaction, command and question totals are unavailable with explicit reasons; 32 state-history events are not treated as distinct commands. First useful UX-A result was measured at 53.334 seconds; the replacement UX-B first result has only an approximately 21-second estimated upper bound. Different agent runtimes and shared filesystem read permissions limit comparison and isolation claims. No new workflow engine behavior was introduced.

## 7. Pending Dependencies

The baseline evidence is ready for owner review. F1.7.3 DEP-3 is still Blocking until its integration owner cites and verifies this accepted baseline through the official dependency procedure; a separate production integration authorization remains required. TD-19's permanent approval-authenticity remedy is outside this task. No real-project adoption or release result is claimed here.

## 8. Next Actions

The independent final read-only check confirmed the owner-Accepted F-4 disposition, current records, privacy and engine-permitted `Partially Completed` outcome. Close this parent task locally under the owner's explicit authorization. Preserve the qualifying fixture endpoints and original unauthorized attempt. Then assess F1.7.3 and F1.7.2 dependencies against their actual approved wording; do not infer permission to merge, publish or implement either feature.
