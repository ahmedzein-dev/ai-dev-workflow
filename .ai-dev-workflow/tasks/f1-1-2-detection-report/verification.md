# Verification: F1.1.2 Detection report for missing capabilities

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 556 files: no findings. | `a2c42befef` | 2026-12-09T09:57:32Z | claude-code |
| unit | passed | OK (skipped=7) | `a2c42befef` | 2026-12-09T09:57:33Z | claude-code |
<!-- aidw:checks:end -->

## Acceptance matrix

One row for every AC and EC in the approved spec and every "Done when" item, numbered DW-1, DW-2, … in
order. Status is Passed, Failed, Blocked or Not Verified. Evidence names the test, command or inspection;
for Blocked and Not Verified it says why. A check that did not run is never Passed.

| Item | Status | Evidence |
|------|--------|----------|
| AC-1 | Passed | `tests/test_detection_report.py` test_categories_evidence_and_confidence; check `unit` |
| AC-2 | Not Verified | Allowlisted commands are listed with file and line; all others are withheld with the line kept, so the spec wording "every command is listed with its file and line" is not met as written and needs an owner decision. Tests that pass: `tests/test_detection_report.py` test_ci_multiline_commands_with_lines, test_scan_commands_edge_shapes, test_blocks_and_continuations_are_withheld_as_a_whole |
| AC-3 | Passed | `tests/test_detection_report.py` test_discover_and_recommended_checks_unchanged; unchanged golden `init-discover.json` in check `unit` |
| AC-4 | Passed | test_no_writes_and_no_secret_values, test_credential_commands_are_withheld (65 leaking forms), test_each_shape_rule_is_load_bearing, test_multiline_leaks_are_withheld_as_a_whole, test_user_information_and_key_like_tags_are_removed_from_images, test_withholding_is_applied_before_truncation, test_clean_commands_print_and_unknown_ones_are_withheld |
| AC-5 | Passed | test_tools_found_missing_and_never_executed (fake executables; marker file proves nothing ran) |
| EC-1 | Passed | test_empty_repository |
| EC-2 | Passed | test_symlink_and_large_files_are_skipped_with_reasons, test_deleted_tracked_file_is_listed_as_skipped, test_generic_yaml_skips_are_listed_and_capped, test_unreadable_file_is_skipped_with_reason |
| EC-3 | Passed | test_malformed_files_are_low_confidence_with_a_note, test_kustomize_ansible_cfg_and_other_malformed_yaml |
| EC-4 | Passed | test_no_writes_and_no_secret_values (compose, .env, Secret, tfvars sentinels never printed) |
| EC-5 | Passed | test_tools_found_missing_and_never_executed (non-executable terraform reported missing) |
| EC-6 | Passed | test_ci_multiline_commands_with_lines (comments, blanks, duplicates) |
| DW-1 | Passed | tests cover each category, evidence, confidence, multi-line CI and every edge case (21 tests) |
| DW-2 | Passed | docs/usage.md "Detection report" section; golden help diff (sha256 995659cf...) approved by the owner and applied unchanged; check `unit` includes test_golden |
| DW-3 | Not Verified | check `unit` (463 tests) and check `privacy` passed; Ruff and Mypy clean (run outside the engine); supported-platform CI not run because nothing is pushed |

## Behavioral checks

Ran `workflow.py detect` and `detect --json` on this repository (GitHub Actions commands and an instruction file reported, nothing written). Existing commands, `init --discover` output and all other goldens are unchanged (full suite).

## Limitations

Supported-platform CI (Windows, other Python versions) has not run: the branch is not pushed. Symlink, permission and PATH tests skip where the platform cannot support them. CI commands are printed only through a closed-shape allowlist, so many ordinary commands are withheld (documented); this conflicts with the FR-5 and AC-2 wording "every command" and awaits an owner decision. Detection is line-based, not a YAML parser, so unusual structure can be missed (documented in the usage guide).
