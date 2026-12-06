# Verification: Practical MVP roadmap reconciliation

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 474 files: no findings. | `b5acd913b5` | 2026-12-06T07:34:33Z | claude-code |
| unit | passed | OK (skipped=1) | `b5acd913b5` | 2026-12-06T07:29:36Z | claude-code |
<!-- aidw:checks:end -->

## Acceptance matrix

One row for every AC and EC in the approved spec and every "Done when" item, numbered DW-1, DW-2, … in
order. Status is Passed, Failed, Blocked or Not Verified. Evidence names the test, command or inspection;
for Blocked and Not Verified it says why. A check that did not run is never Passed.

| Item | Status | Evidence |
|------|--------|----------|
| AC-1 | Passed | `tests/test_roadmap_data.py` (239 features, 64 flagged = Appendix A, 21 unflagged, derived counts equal documented counts); one-time comparison with `593b295`: 84 -> 64 flags, only F4.1.3 added, 21 removed, 24 completed MVP features, 0 status, priority or effort changes |
| AC-2 | Passed | `test_mvp_dependencies_are_mvp_or_completed`, `test_no_cycles_or_self_dependencies`, `test_documentation_precedes_the_validation_gate` (epic ranges included; no waivers) |
| AC-3 | Passed | PHASE_01, PHASE_02 and PHASE_05 rows for F2.2.2, F2.5.1, F2.6.3, F1.6.1, F1.6.3, F5.6.1, F5.6.2 and the moved criteria on F2.4.1, F2.4.2, F1.1.3, F1.4.1, F1.2.3, F1.2.5, F5.3.3; independent audit confirmed |
| AC-4 | Passed | PHASE_03 AC-8 and AC-9, PHASE_04 AC-7, PHASE_05 AC-7 and the row texts of the named features, mirrored in roadmap-data.js; no feature ID added |
| AC-5 | Passed | `test_documented_counts_match_derived_counts`, `test_current_next_action_names_the_practical_mvp`, `test_current_state_does_not_claim_the_old_size`; remaining 84 references are dated history or D-047 notes |
| AC-6 | Passed | TD-31, R-29, `docs/security.md` section "Event history and recovery (D-048)", CHANGELOG 1.0.3 entry (date, limitations) |
| AC-7 | Passed | `git diff --name-only` limited to CHANGELOG.md, docs/roadmap/**, docs/security.md, tests/test_roadmap_data.py; nothing under `skills/`; checks `unit` and `privacy` passed at code `b5acd913b5`; `check` OK; ruff and mypy clean; version check passed |
| EC-1 | Passed | `members()` and the two-end epic range expansion in `graph()` |
| EC-2 | Passed | F4.1.3 keeps P1 and is flagged MVP |
| EC-3 | Passed | `test_current_state_does_not_claim_the_old_size`; roadmap.html derives counts from the data |
| EC-4 | Passed | One-time comparison: no status changed; deferred features still planned |
| EC-5 | Passed | Dependency test names both IDs; independent audit mutated the data and confirmed detection |
| EC-6 | Passed | Earlier history unchanged; dated D-047 notes added |
| EC-7 | Passed | `tools/check_version_consistency.py --release --release-version 1.0.3` passed |
| EC-8 | Passed | No completed count hard-coded; audit confirmed an MVP feature turning done fails only the documented-count test, as intended |
| EC-9 | Passed | `test_cycle_detection_finds_a_loop`; audit mutation confirmed cycle and self-dependency detection |
| DW-1 | Passed | S1-S7 done |
| DW-2 | Passed | EC-1 to EC-9 Passed |
| DW-3 | Passed | `unit` and `privacy` passed; the new test also passes on Python 3.9.6 |
| DW-4 | Passed | Independent subagent audit: GO, ten Minor findings; five fixed and re-verified, the rest dispositioned in audit.md |

## Behavioral checks

The recount test failed on the pre-change data (five failures) and passes after S2 to S5. One-time comparison against `593b295` printed: features 239 / 239, status changes [], priority and effort changes [], MVP 84 -> 64, completed MVP 24, completed overall 40, added F4.1.3, removed 21. REQUIREMENTS_TRACEABILITY.md needed no change (no MVP counts). After the audit fixes the unit check ran again (366 tests incl. 9 roadmap tests).

## Limitations

Roadmap wording of the design criteria is reviewed, not executable; the first implementation features will exercise them. Windows and Linux are covered by release CI after integration. roadmap.html carries no MVP count to assert; it derives counts from the data.
