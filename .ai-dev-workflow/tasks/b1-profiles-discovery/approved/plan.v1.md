# Implementation Plan: Bundle 1 profiles and discovery content: F3.1.3, F3.2.2, F4.2.2, F5.5.1

> Spec: v1 · 585a3386 · 585a33862bb506763504846abf86e52590174e3d5c5209d8ba1dbf6022a086e9
> Frozen once approved. Progress is recorded with `workflow.py step`, never by editing this plan.

## 1. Goal

Add topic applicability records and a topics report, the backend, mobile and frontend profiles, business and technical context topics with discovery and design-review instructions, and engineering-partner instructions, in one task with five ordered steps.

## 2. Current Behavior

`skills/ai-dev-workflow/scripts/aidw/profiles/__init__.py` loads declarative `profile.json` plus guide files from the shipped `bundled/` folder and the project's `.ai-dev-workflow/profiles/`, validating against `profiles/profile.schema.json` (topics with a question and reason, decision triggers, minimum depth, suggestions, diagrams, verification, failure cases and guides). Only the generic profile ships. `records/depth.py` validates task depth metadata that already stores `topics` as applicable topic IDs, and `api.update_depth` plus `cli/main.py` expose `depth --topic ID`. `core/profile_activation.py` resolves the confirmed profile selection. `core/spec.py` produces advisory warnings and `api.py` builds status warnings.

## 3. Proposed Solution

Applicability: extend `valid_metadata` with an optional `topics_na` object of topic ID to reason (at most 64 entries, each reason one to 240 printable characters, secret scanned), add `--topic-na ID=REASON` to `depth`, and refuse a topic that is both applied and not applicable. A new `core/topics.py` builds a read-only report by merging the topics of the confirmed profiles (or the generic profile with the reason, as in `questions discover`) by stable ID, with the source profiles and each disposition: applied, not applicable with reason, or unrecorded. UI work means a confirmed frontend or mobile profile, or recorded affected paths that match their path applicability. For UI work the design topics default to applied, and an unrecorded design topic yields one advisory line in `status` and in `spec-check`; Quick does not change this. A new `topics TASK` command prints the report. Profiles: add `backend`, `mobile` and `frontend` folders with `profile.json` and a guide each, covering the ten profile elements from the Phase 3 requirements through the existing schema fields (topics with questions, decision triggers, spec and planning suggestions, diagrams, verification, failure cases) and guides for considerations, trade-offs and risks. Frontend and mobile add the design topics `ui-ux-design`, `visual-interaction-design`, `accessibility`, `interaction-states` and `responsive-behavior`, with a delegated-design rule and a rendered-result verification entry that is recorded as a required TESTING check separate from code tests, with Not Verified or Blocked when evidence is unavailable. Generic profile: add the business-context and technical-context topics. Discovery interview and design-review instructions go in `references/discovery-and-dependencies.md`: review supplied designs first, run a design interview, record each problem as a `Q` record with key `design-<n>` whose rationale states the principle, severity and fix, and ask only what code, designs and records cannot answer. Engineering-partner instructions go in a new `references/engineering-partner.md` linked from `SKILL.md`, with the three presentation lengths defaulting from the task's experience and no new setting. Alternative considered: a persisted mentor level; rejected because the spec forbids a new setting or state.

## 4. Affected Areas

`skills/ai-dev-workflow/scripts/aidw/records/depth.py`, `api.py`, `cli/main.py`, `cli/commands.py`, new `core/topics.py`, `core/spec.py` (advisory), `profiles/bundled/{backend,mobile,frontend,generic}/`, `skills/ai-dev-workflow/references/discovery-and-dependencies.md`, new `references/engineering-partner.md`, `skills/ai-dev-workflow/SKILL.md`, `docs/usage.md`, `docs/templates-and-rules.md`, `tests/test_topics.py` and `tests/test_bundled_profiles.py` (new), `tests/golden/workflow-help.txt`.

## 5. Implementation Steps

- **S1:** Add `topics_na` to the depth metadata, `depth --topic-na`, the `core/topics.py` report and the `topics` command with the UI-work advisory in `status` and `spec-check` (FR-1, EC-1, EC-2, EC-3, EC-4, EC-5, EC-7).
- **S2:** Add the bundled backend profile and the shared validation tests for all bundled profiles (FR-2, EC-5).
- **S3:** Add the mobile and frontend profiles with the design topics, delegated-design behavior and rendered-verification rule (FR-2, EC-4, EC-6).
- **S4:** Add business and technical context topics to the generic profile, the discovery-interview and design-review instructions, and the `design-<n>` recording convention (FR-3, EC-5, EC-6).
- **S5:** Add the engineering-partner reference, the `SKILL.md` link and guidance-structure tests, update the usage guide, rules documentation and golden help, then run the full suite, privacy, Ruff, Mypy and CI (FR-4, EC-6, EC-7).

## 6. Important Technical Decisions

Store dispositions only as an optional field of the existing depth metadata so older tasks read unchanged. Keep every report read-only and advisory-only; no gate or stage changes. Treat design topic IDs as a fixed list owned by the frontend and mobile profiles, so a project profile that overrides them takes effect without a core change. Keep profile content declarative and free of executable content, within the registry size limits.

## 7. Edge Cases

EC-1 and EC-3 by UI and Quick fixtures with unrecorded design topics in S1. EC-2 by empty and secret-like reasons in S1. EC-4 by a repository with backend and frontend components producing a merged, attributed report in S1 and S3. EC-5 by a missing, modified or invalid selected profile falling back to the generic topics with the reason. EC-6 by guidance structure tests for the Not Verified and Blocked wording and the not-verified-before-rendered rule. EC-7 by a task with older depth metadata that is read and not rewritten.

## 8. Testing Plan

`tests/test_topics.py` covers applicability recording, refusals, the merged report, UI detection, the advisory in `status` and `spec-check`, Quick behavior and legacy metadata (AC-1, AC-5). `tests/test_bundled_profiles.py` validates every shipped profile against the schema and folder identity, checks the design topics, delegated-design and rendered-verification wording and the generic context topics (AC-2, AC-3), checks that profile activation proposes backend, mobile and frontend for fixture repositories, and checks the discovery guidance and the engineering-partner structure, presentation lengths and claim-type wording (AC-3, AC-4). Roadmap criteria: ready-to-forward messages for owning disciplines use the `unknown` protocol delivered with the questions engine (AC-7 of Phase 4); rendered-result tooling and the Scenario A and H evaluations belong to F3.4.2, F4.5.1 and Phase 5 and are not claimed here. Run the golden help comparison, full suite, privacy, Ruff, Mypy and cross-platform CI.

## 9. Risks and Dependencies

Guidance quality is partly a human judgment and tests only check structure, so the independent review checks content against the approved criteria. A wrong UI-work detection only changes an advisory. Profile size limits can reject long guides, so keep each guide short. F3.1.1, F3.1.2, F3.2.1, F3.3.x and the questions engine package must be integrated first for the `unknown` and `discover` references. TD-19, TD-29 and TD-30 remain open and unrelated.

## 10. Expected Result

The agent applies the right backend, mobile or frontend topics, records why a topic does not apply, reviews existing designs, challenges risky choices, and reports unverified visual results honestly.
