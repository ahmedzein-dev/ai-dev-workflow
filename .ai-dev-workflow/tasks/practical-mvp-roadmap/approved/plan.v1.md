# Implementation Plan: Practical MVP roadmap reconciliation

> Spec: v1 · ce041fac
> Frozen once approved. Progress is recorded with `workflow.py step`, never by editing this plan.

## 1. Goal

Make every roadmap representation describe the approved 64-feature Practical MVP, resolve the six dependency conflicts, add the
design and cross-disciplinary acceptance criteria to existing features, disclose the deferred guarantees, and lock the result with
a recount test.

## 2. Current Behavior

`docs/roadmap/roadmap-data.js` is the single source of statuses and holds 239 features, 84 with `mvp: true`, 40 `done`
(24 of them MVP). Phase 3 to 5 tables carry an MVP column; Phase 1 and 2 tables do not. `DECISIONS.md` (D-030, D-046),
`MASTER_ROADMAP.md`, `PROGRESS.md`, `REQUIREMENTS_TRACEABILITY.md` and `roadmap.html` restate the 84. Epic-level dependencies
(`E1.1–E1.4`, `E2.3–E2.6`, `E5.1–E5.3`, `E1.2`) pull deferred features into six MVP features. No acceptance criterion mentions
UI/UX, accessibility or designer messages. The release documentation lacks the UXR-6 limitations.

## 3. Proposed Solution

Edit data and documents only, in one pass per file family, then add a standard-library test that recounts `roadmap-data.js`
(follows the test style of `tests/test_*.py`). The `mvp` flags change by a small script run once and checked by the test; the text
edits are made by hand. D-047 and D-048 are appended as new decision records, and D-030 and D-046 get one status line each. Rejected:
a generated roadmap pipeline (new infrastructure) and flag-only edits (leaves the conflicts and design gap).

## 4. Affected Areas

- `docs/roadmap/roadmap-data.js`, `roadmap.html` (counts and text, English and Arabic)
- `docs/roadmap/phases/PHASE_01.md` to `PHASE_05.md` (MVP column, `Depends on`, acceptance criteria), `PHASE_06.md` and `PHASE_09.md` are not edited: their dependencies on F2.4.1 stay
- `docs/roadmap/DECISIONS.md`, `MASTER_ROADMAP.md`, `PROGRESS.md`, `REQUIREMENTS_TRACEABILITY.md`, `TECHNICAL_DEBT.md`, `RISK_REGISTER.md`
- `docs/security.md`, `CHANGELOG.md`
- `tests/test_roadmap_data.py` (new)

## 5. Implementation Steps

- **S1:** Add `tests/test_roadmap_data.py`: permanent checks that derive counts from statuses (no hard-coded completed count), the Appendix A and B sets, documented-count consistency, dependency closure with epic expansion and cycle and self-dependency detection; run it and see it fail on the current data (FR-7, EC-1, EC-5, EC-8, EC-9).
- **S2:** Set the 64 MVP flags in `roadmap-data.js`, unflag the 21, keep all statuses; add the MVP column to the Phase 1 and 2 tables and update phase MVP counts (FR-1, FR-2, EC-2).
- **S3:** Apply Appendix C to `roadmap-data.js` `dep` values and to the phase tables, and add the moved criteria to the deferred features (FR-4).
- **S4:** Add the Appendix D criteria to the named features and phase acceptance lists (FR-5).
- **S5:** Write D-047 and D-048, status lines on D-030 and D-046, and update `MASTER_ROADMAP.md`, `PROGRESS.md`, `REQUIREMENTS_TRACEABILITY.md`, `roadmap.html` and the Arabic text; keep earlier history lines and add dated supersession notes (FR-2, FR-3, FR-8, EC-3, EC-6).
- **S6:** Add TD-31, R-29, the `docs/security.md` row and the `CHANGELOG.md` 1.0.3 date and limitations (FR-6, EC-7).
- **S7:** Record once in `verification.md` the command output showing 24 completed MVP features and no status change against `593b295`; run `unit`, `privacy` and `check`; verify the final diff touches only the allowed paths (AC-1, AC-7, EC-4). Then stop: no F2.7.2 rehearsal, Bundle 1 or other MVP work starts without a new owner instruction.

## 6. Important Technical Decisions

Keep `roadmap-data.js` as the single source and test it permanently without a hard-coded completed count, not generate documents from it: the recount test gives the proof at the
smallest cost. Epic dependencies are expanded by the test, not rewritten into feature lists elsewhere. F4.1.3 keeps P1 to avoid changing
priorities (EC-2). The waiver list is empty so any new edge to a deferred feature fails loudly. F1.6.3 excludes itself and F5.6.2, and F5.6.2 depends on it, so documentation precedes the validation gate. The monorepo fixture tests detection and the TD-03 behavior only; complete multi-component support stays with F1.1.3 and F1.4.1.

## 7. Edge Cases

EC-1 to EC-5 are enforced by the test. EC-6 is handled by dated notes beside untouched history. EC-7 is checked by running
`tools/check_version_consistency.py --release --release-version 1.0.3` after the changelog edit.

## 8. Testing Plan

AC-1, AC-2 and EC-1 to EC-5: `tests/test_roadmap_data.py`. AC-3 to AC-6: the same test searches the named files for the required
statements and counts, plus manual diff review. AC-7: `git diff --stat 593b295` limited to allowed paths, checks `unit` and `privacy`
current at the final code, the version check, and an independent audit of the diff.

## 9. Risks and Dependencies

Arabic and HTML duplicates drift from the data (mitigated by the test searching current-state counts). Editing history by mistake
(mitigated by additive notes and diff review). No dependency on code, installation or release. Implementation of any roadmap feature
starts only after this task closes and its own spec and plan are approved.

## 10. Expected Result

All roadmap representations state 64 MVP features and 24 / 64 progress; the six conflicts are resolved with the criteria moved to
their owners; the design capabilities have acceptance criteria in existing features; the missing event-log integrity and recovery
guarantees are disclosed; a test keeps the data consistent.
