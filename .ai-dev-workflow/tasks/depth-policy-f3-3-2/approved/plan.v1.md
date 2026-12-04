# Implementation Plan: F3.3.2 — Depth Policy

> Spec: v1 · 6c6593af · 6c6593affb3166f954c745852df8d7463d71778d288606923e85c25ebc8da0a2

## 1. Goal

Enforce applicable approved artifacts by depth using existing gate policy.

## 2. Current Behavior

`skills/ai-dev-workflow/scripts/aidw/core/gates.py`, `skills/ai-dev-workflow/scripts/aidw/core/depth.py`, `skills/ai-dev-workflow/scripts/aidw/api.py` describes lifecycle checks and one recorded depth. Common approvals, preflight and checks already have predicates.

## 3. Proposed Solution

Attach depth artifact predicates to the current table in `skills/ai-dev-workflow/scripts/aidw/core/gates.py`, `skills/ai-dev-workflow/scripts/aidw/core/depth.py`, `skills/ai-dev-workflow/scripts/aidw/api.py`. Map only approved policy rows and reuse their existing artifact contracts. For a conditional artifact show its applicability and basis. Scope absent downstream facilities to their actual delivery and never count a placeholder as verified. Keep legacy behaviour for absent depth.

## 4. Affected Areas

`skills/ai-dev-workflow/scripts/aidw/core/gates.py`, `skills/ai-dev-workflow/scripts/aidw/core/depth.py`, `skills/ai-dev-workflow/scripts/aidw/api.py`, policy fixtures, existing gate tests and short documentation.

## 5. Implementation Steps

- **S1:** Pin existing gate outcomes. Map resolved levels to the approved artifact progression and common predicates (FR-1, EC-1).
- **S2:** Apply applicable requirements at the existing checks. Report missing required evidence and conditional rationale (FR-2).
- **S3:** Verify legacy behavior and fresh approval for modified artifacts (FR-3, EC-2).

## 6. Important Technical Decisions

Keep existing gate predicates first and use bounded policy data. Use existing reapproval when a changed policy materially changes the approved artifact.

## 7. Edge Cases

Test L0 without architecture documents, L2 conditional items, absent depth, changed approved content, and a missing required check at all four levels.

## 8. Testing Plan

Exercise the full policy and refusal matrix. Compare gate transcripts for unchanged behavior, including legacy and approval semantics. Run existing privacy, unit, lint and CI requirements.

## 9. Risks and Dependencies

Implementation requires integrated F3.3.1. If an artifact contract cannot be applied with available capabilities, report the concrete issue before introducing new requirements.

## 10. Expected Result

Enforce applicable approved artifacts by depth using existing gate policy.
