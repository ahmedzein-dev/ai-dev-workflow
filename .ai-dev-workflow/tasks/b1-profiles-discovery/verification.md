# Verification: Bundle 1 profiles and discovery content: F3.1.3, F3.2.2, F4.2.2, F5.5.1

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 577 files: no findings. | `5f1f811932` | 2026-12-09T09:16:43Z | claude-code |
| unit | passed | OK (skipped=7) | `5f1f811932` | 2026-12-09T09:16:44Z | claude-code |
<!-- aidw:checks:end -->

## Acceptance matrix

One row for every AC and EC in the approved spec and every "Done when" item, numbered DW-1, DW-2, … in
order. Status is Passed, Failed, Blocked or Not Verified. Evidence names the test, command or inspection;
for Blocked and Not Verified it says why. A check that did not run is never Passed.

| Item | Status | Evidence |
|------|--------|----------|
| AC-1 | Passed | tests/test_topics.py UiAdvisoryTest (advisory in topics, status and spec-check; recording applied or not applicable clears it; stage unchanged); check:unit |
| AC-2 | Passed | tests/test_bundled_profiles.py ShippedProfilesTest, DesignProfilesTest, ActivationProposalTest (schema validation, design topics, delegated-design and rendered-verification wording, proposals for backend, mobile and frontend fixtures); check:unit |
| AC-3 | Passed | tests/test_bundled_profiles.py GenericContextTopicsTest and DiscoveryGuidanceTest (context topics in profile and topics report, design-<n> recording and `questions unknown` forwarding); check:unit |
| AC-4 | Passed | tests/test_bundled_profiles.py PartnerGuidanceTest (partner sections, three lengths mapped to experiences, claim types, verification wording, not-verified-before-rendered rule). Structure only; content quality is for the independent review |
| AC-5 | Passed | tests/test_topics.py LegacyTest (older depth metadata read, bytes unchanged after topics, status, depth); existing test_depth, test_minimum_depth, test_profiles, test_profile_activation pass; check:unit |
| EC-1 | Passed | test_topics UiAdvisoryTest.test_unrecorded_design_topics_are_advisory_in_topics_status_and_spec_check |
| EC-2 | Passed | test_topics ApplicabilityRecordTest.test_refusals_record_nothing (empty, blank, over-long, secret-like, non-printable reasons, bad ID, missing reason via CLI) |
| EC-3 | Passed | test_topics UiAdvisoryTest.test_quick_never_removes_design_topics |
| EC-4 | Passed | test_topics ReportTest.test_mixed_components_merge_topics_by_id_with_sources; test_bundled_profiles ActivationProposalTest mixed-components test |
| EC-5 | Passed | test_topics ReportTest.test_modified_profile_falls_back_to_generic_and_names_the_profile (modified and invalid profile named, generic fallback) |
| EC-6 | Passed | Guidance-structure tests for Not Verified, Blocked and not-verified-before-rendered wording (DesignProfilesTest, PartnerGuidanceTest). No rendered-result tooling is built here (F3.4.2) |
| EC-7 | Passed | test_topics LegacyTest.test_older_depth_metadata_reads_unchanged_and_is_not_rewritten |
| DW-1 | Passed | tests/test_topics.py (19) and tests/test_bundled_profiles.py cover applicability, report and advisory, profile validation and activation, generic topics, guidance structure and legacy reads |
| DW-2 | Passed | references/discovery-and-dependencies.md, references/engineering-partner.md, SKILL.md, docs/usage.md, docs/templates-and-rules.md updated; tests/golden/workflow-help.txt regenerated (only the new topics command and --topic-na) |
| DW-3 | Passed | check:unit passed (507 tests, 7 skipped) and check:privacy passed at code fingerprint 5f1f811932 (engine runs); Ruff and Mypy clean (run directly); supported-platform CI run 48243440427 on candidate 121437b: all seven jobs succeeded (lint; Ubuntu, macOS and Windows on Python 3.9 and 3.13) |

## Behavioral checks

Exercised through the in-process CLI in tests: `depth --topic-na`, `topics` (text and --json), `status`, `spec-check`, `questions discover` and `questions ask/unknown` with design-<n> keys, `profiles` proposal and confirmation for Go, Flutter, React and mixed repositories. Existing suites for depth, minimum depth, profiles, activation, questions, golden output, package layering and docs pass.

## Limitations

Cross-platform CI was not run. Guidance quality is checked for structure only. Existing tests that assumed one shipped profile or six generic topics were updated (test_generic_profile, test_questions_engine). At L2 and L3 `questions discover` now proposes all 22 generic topics.
