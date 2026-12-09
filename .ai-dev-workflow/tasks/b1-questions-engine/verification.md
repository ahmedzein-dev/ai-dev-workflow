# Verification: Bundle 1 questions engine: F4.1.2, F4.1.3, F4.1.4, F4.4.1, F4.4.2

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 565 files: no findings. | `4b263e9515` | 2026-12-08T19:03:48Z | claude-code |
| unit | passed | OK (skipped=7) | `4b263e9515` | 2026-12-08T19:03:49Z | claude-code |
<!-- aidw:checks:end -->

## Acceptance matrix

One row for every AC and EC in the approved spec and every "Done when" item, numbered DW-1, DW-2, … in
order. Status is Passed, Failed, Blocked or Not Verified. Evidence names the test, command or inspection;
for Blocked and Not Verified it says why. A check that did not run is never Passed.

| Item | Status | Evidence |
|------|--------|----------|
| AC-1 | Passed | check:unit — NextQuestionsTest.test_order_exclusion_and_grouping, test_gate_advances_with_the_task_stage |
| AC-2 | Passed | check:unit — LedgerCommandsTest.test_changed_reference_triggers_reask_and_unexplained_repeat_is_refused; ReviewRegressionTest.test_unexplained_repeat_is_refused_on_the_command_line, test_sanctioned_reask_cycle_ends_clean |
| AC-3 | Passed | check:unit — NextQuestionsTest.test_budget_follows_depth_and_never_hides_high_impact; ReviewRegressionTest.test_next_with_a_task_applies_the_budget_and_notes_missing_depth |
| AC-4 | Passed | check:unit — DiscoveryTest.test_record_creates_questions_and_omits_asked_topics, test_requirements_map_reports_mapped_and_unmapped |
| AC-5 | Passed | check:unit — UnknownProtocolTest.test_message_is_complete_and_question_stays_open |
| EC-1 | Passed | check:unit — NextQuestionsTest.test_empty_and_closed_ledgers |
| EC-2 | Passed | check:unit — NextQuestionsTest.test_order_exclusion_and_grouping; LedgerCommandsTest.test_contradictions_repeats_and_derivable |
| EC-3 | Passed | check:unit — LedgerCommandsTest.test_changed_reference_triggers_reask_and_unexplained_repeat_is_refused; ReviewRegressionTest.test_reask_keeps_all_dependencies_and_supersedes_by_record, test_a_changed_diagram_source_triggers_a_reask |
| EC-4 | Passed | check:unit — DiscoveryTest.test_requires_depth_and_scales_with_it; ReviewRegressionTest.test_next_with_a_task_applies_the_budget_and_notes_missing_depth |
| EC-5 | Passed | check:unit — LedgerCommandsTest.test_legacy_record_without_new_fields_reads_unchanged, test_check_and_next_do_not_write |
| EC-6 | Passed | check:unit — ReviewRegressionTest.test_discover_falls_back_to_generic_when_the_selection_is_invalid |
| EC-7 | Passed | check:unit — UnknownProtocolTest.test_refusals_change_nothing; ReviewRegressionTest.test_unknown_on_a_closed_question_is_refused_on_the_command_line |
| DW-1 | Passed | check:unit — tests/test_questions_engine.py (33 tests) covers selection, ordering, exclusion, contradictions, re-ask, budget, repeats, discovery, mapping, unknown protocol and legacy records |
| DW-2 | Passed | Inspection — docs/usage.md section, references/discovery-and-dependencies.md, generic guidance.md and tests/golden/workflow-help.txt updated; the golden test passes inside check:unit |
| DW-3 | Passed | check:privacy and check:unit pass on the final code; ruff and mypy clean (run directly); cross-platform CI result is recorded in report.md once the candidate branch has run |

## Behavioral checks

- **Selection and budget.** `next` orders by impact, gate, key; excludes settled keys; applies the depth budget and always shows high-impact next-gate questions; reports hidden counts (unit tests above).
- **Re-ask cycle.** A changed referenced record (including a DGM diagram source) makes a settled question eligible; `ask --because` is accepted and the cycle ends clean; an unexplained repeat is refused on the command line.
- **Read-only guarantee.** `next`, `check`, `discover` without `--record`, and `requirements map` write nothing; legacy Q records without the new fields read unchanged.
- **Unknown protocol.** The message has no literal "None", `--json` output parses, closed questions and unsupported owners are refused without changing records.
- **Existing behavior.** The full suite (467 tests, 7 skipped) passes with the goldens; independent subagent review findings F-1..F-6 were fixed and covered by regression tests.

## Limitations

- Roadmap AC-3 wording "unless the question blocks the gate" is not implemented: the approved spec adds no gate that reads questions. Tracked, not counted.
- Roadmap AC-4 (NFR target status, F4.3.2) and AC-6 (Scenario A evaluation, F4.5.1) belong to other features and are tracked, not counted as completed.
- Windows and Linux runs are verified only by CI on the candidate branch, not on this macOS host.
