# Final Report: Bundle 1 questions engine: F4.1.2, F4.1.3, F4.1.4, F4.4.1, F4.4.2

## 1. Overall Status

**Status:** Completed

The engine allows Completed: spec v1 and plan v1 are approved, all matrix rows (AC-1..AC-5, EC-1..EC-7, DW-1..DW-3) are Passed with `check:unit` evidence, and the audit is complete with every finding Fixed. Cross-platform CI on the candidate commit `3d010dc` is recorded in section 4.

## 2. What Was Implemented

- `questions next [--task] [--all]`: open questions for the next approval gate, ordered by impact, gate and key, grouped by gate, settled keys excluded, depth-scaled budget with high-impact next-gate questions always shown and hidden counts reported (F4.1.2, F4.1.4).
- `questions check`: contradictions, re-ask triggers from changed references (per-record digest including diagram source), repeats and derivable questions; `ask --because` guard and supersession of re-asked records (F4.1.3, F4.1.4).
- `questions discover --task [--record]`: profile-topic proposals scaled by depth with generic fallback; `requirements map --task`: mapped and unmapped FR items (F4.4.1).
- `questions unknown ID --owner`: owner validation, options with effects, recommendation and a ready-to-forward message, `--json` output (F4.4.2).
- Docs: usage guide, discovery reference, generic profile guidance, golden help, CHANGELOG (Unreleased). No new record family, stage or gate.

## 3. Specification Compliance

All FR-1..FR-5, EC-1..EC-7 and AC-1..AC-5 pass; Done-when items DW-1 and DW-2 pass. DW-3 passes for privacy, unit, Ruff and Mypy locally and for CI as recorded below. Roadmap criteria not completed here and tracked explicitly: AC-3 wording "unless the question blocks the gate" is not built because the approved spec adds no gate that reads questions; AC-4 (NFR target status) belongs to F4.3.2 and AC-6 (Scenario A evaluation) to F4.5.1. They are not counted as completed.

## 4. Testing Results

Final code fingerprint `4b263e9515`: privacy scan 565 files, no findings; full suite 467 tests, OK with 7 skipped; Ruff and Mypy clean. New `tests/test_questions_engine.py` has 33 tests. CI on candidate `3d010dc` (run 48138975420): all 7 jobs passed (lint; Ubuntu, macOS and Windows on Python 3.9 and 3.13). The macOS Python 3.9 job first failed three times with "job was not acquired by Runner" (hosted-runner capacity, no test executed) and passed on the fourth attempt on the same commit; no coverage was removed.

## 5. Code Audit

A subagent review found F-1..F-6 (five Important, one Minor): re-ask never cleaned, task-slug path traversal in `requirements map`, partial `discover --record`, "None" text and non-JSON output, lost dependencies on re-ask, and per-file store revisions causing false re-asks plus a digest that missed diagram source. All Fixed with regression tests and re-verified.

## 6. Edge Cases and Regression Risks

Legacy Q records without new fields read unchanged and read commands never write. Residual risk: the qualitative impact budget could hide a medium-impact question at Quick depth; hidden counts are always shown and `--all` lists them.

## 7. Pending Dependencies

None — nothing is pending beyond the integration step.

## 8. Next Actions

Integrate into `phase-1/foundations` after CI, update the roadmap to 30/64, then start Profiles and Discovery Content.
