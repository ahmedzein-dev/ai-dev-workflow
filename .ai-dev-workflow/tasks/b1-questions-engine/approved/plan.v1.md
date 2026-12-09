# Implementation Plan: Bundle 1 questions engine: F4.1.2, F4.1.3, F4.1.4, F4.4.1, F4.4.2

> Spec: v1 · f09d324f · f09d324f1952bac5a28e4069a5412664ada19174f5559c186d3c3177946bebf9
> Frozen once approved. Progress is recorded with `workflow.py step`, never by editing this plan.

## 1. Goal

Add selection, contradiction and repeat detection, depth-scaled budgeting, profile-based discovery proposals, requirement mapping and the unknown-answer protocol on top of the existing question ledger, in one task with five ordered steps.

## 2. Current Behavior

`skills/ai-dev-workflow/scripts/aidw/core/questions.py` supports `ask` and the four dispositions with needed-by gate, impact and a source. `cli/questions.py` exposes `list`, `rebuild`, `ask` and the dispositions. `store/engineering.py` stores `Q` records with fields, refs and revisions under guarded writers. `profiles/bundled/generic/profile.json` provides six topics. `core/depth_policy.py` and `core/depth.py` resolve L0–L3 and Quick, Standard and Deep. `core/requirements.py` edits `REQ` records with a `source` field.

## 3. Proposed Solution

Extend `core/questions.py` with pure functions over the list of `Q` records: `next_questions`, `check`, `budget` and `unknown_message`. Each takes records and returns data, so the CLI only prints. Resolve the next approval gate as the first of SPEC_APPROVAL and PLAN_APPROVAL at or after the task stage in `STAGES`; after both gates, all open questions count. When no task is named, all open questions count. Record referenced revisions in `disposition.basis` (`{record_id: revision}`) when a question with refs is disposed. A reference counts as changed when its current revision differs from the basis. Exclusion is by key: any non-open record with the same key excludes every open record with that key. Impact budget follows the task's resolved depth (L0 high; L1–L2 high and medium; L3 all), with high-impact questions needed by the next gate always visible. Discovery reads active profile topics through the existing profile registry, falls back to the generic profile, and proposes only topics whose key is absent from the ledger; `--record` calls the existing `ask`. `requirements map` parses `FR-n` items from the task spec and matches `REQ` sources of the form `spec:<task>#FR-n`. `questions unknown` stores `unknown` (owner, options with effects, recommendation) on the question through the existing guarded update and renders a message from that record. Instructions, the generic profile guidance and the usage guide describe the protocol. Alternative considered: a separate `unknown` record family; rejected because it adds a family and a contract the spec forbids.

## 4. Affected Areas

`skills/ai-dev-workflow/scripts/aidw/core/questions.py`, `cli/questions.py`, `cli/requirements.py`, `core/requirements.py`, `skills/ai-dev-workflow/scripts/aidw/profiles/bundled/generic/guidance.md`, `skills/ai-dev-workflow/references/` discovery guidance, `docs/usage.md`, `tests/test_questions_engine.py` (new), `tests/golden/workflow-help.txt`.

## 5. Implementation Steps

- **S1:** Implement `next` with next-gate resolution, key exclusion, ordering and grouping, and the read-only CLI action (FR-1, EC-1, EC-2).
- **S2:** Record disposition basis revisions, implement `check` for contradictions, re-ask triggers, repeats and derivable questions, and the `ask --because` guard (FR-2, FR-3, EC-3, EC-5).
- **S3:** Add the depth-scaled budget to `next --task`, hidden-count reporting and the no-depth fallback (FR-3, EC-4).
- **S4:** Add `discover` with profile topics scaled by depth, `--record`, and `requirements map` (FR-4, EC-4, EC-6).
- **S5:** Add `unknown` with owner validation and the message renderer, update instructions, guidance, usage guide and golden help, then run the full suite, privacy, Ruff, Mypy and CI (FR-5, EC-7).

## 6. Important Technical Decisions

Keep every new read command lock-free and write nothing. Store new data only as optional fields on existing `Q` records so older records and older engines read unchanged. Use qualitative impact budgets rather than numeric limits. Treat the next approval gate as the earlier of the two existing approval stages to avoid a new gate concept.

## 7. Edge Cases

EC-1 and EC-2 are covered by empty and duplicate-key fixtures in S1. EC-3 and EC-5 by a changed-reference fixture and a legacy record without optional fields in S2. EC-4 by tasks without resolved depth in S3 and S4. EC-6 by a missing or invalid profile in S4. EC-7 by closed-question and bad-owner refusals in S5. Write failures reuse the store's existing uncertain-write reporting.

## 8. Testing Plan

New `tests/test_questions_engine.py` uses disposable repositories and synthetic records: ordering and exclusion (AC-1); changed-reference re-ask and the refused repeat (AC-2); Quick, Standard and Deep budgets with the high-impact exception and hidden counts (AC-3); discovery proposals, `--record` and mapped and unmapped FR items (AC-4); and the unknown message and open-until-disposed status (AC-5). Roadmap criteria for these features are covered as follows: derived facts are recorded through the existing `derive` and never proposed again (AC-1); `next` returns only open next-gate questions (AC-2); assume and defer keep the task moving unless the question blocks the gate (AC-3); a second session sees closed keys excluded (AC-5); design-review messages use the designer owner of `unknown` (AC-7). NFR target status (AC-4) and the Scenario A evaluation (AC-6) belong to F4.3.2 and F4.5.1. Compare the golden help, run the full suite, privacy, Ruff and Mypy, and cross-platform CI.

## 9. Risks and Dependencies

Question overload or a hidden needed question if the budget is wrong, mitigated by always showing high-impact next-gate questions. F4.1.1, F3.1.2, F3.3.x, F2.7.1 and F4.3.1 are integrated. TD-19, TD-29 and TD-30 remain open and unrelated.

## 10. Expected Result

The agent asks few, high-impact questions, never repeats answered keys without changed evidence, discovers from profiles and records, and forwards unknowns as ready-to-send messages.
