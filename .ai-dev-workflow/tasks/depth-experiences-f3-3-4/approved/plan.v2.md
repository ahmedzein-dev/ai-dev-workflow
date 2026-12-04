# Implementation Plan: F3.3.4 — Quick, Standard and Deep

> Spec: v1 · f9e1e76e · f9e1e76ea869523646bd653bb0732711a68c39583fc1aa0fb2e275d592629846

## 1. Goal

Expose approved experience labels over one resolved engineering depth.

## 2. Current Behavior

`skills/ai-dev-workflow/scripts/aidw/core/gates.py`, `skills/ai-dev-workflow/scripts/aidw/core/depth.py`, `skills/ai-dev-workflow/scripts/aidw/api.py` supplies resolved depth and its existing change mechanism. D-043 maps labels to the existing scale.

## 3. Proposed Solution

Present Quick for L0 and Deep for L3. Choose one eligible L1 or L2 from the existing recommendation and minima for Standard. Use `skills/ai-dev-workflow/scripts/aidw/core/gates.py`, `skills/ai-dev-workflow/scripts/aidw/core/depth.py`, `skills/ai-dev-workflow/scripts/aidw/api.py` for changes so preview and refusal remain consistent. Persist one level and a reason. Keep blockers and material uncertainty visible.

## 4. Affected Areas

`skills/ai-dev-workflow/scripts/aidw/api.py`, `skills/ai-dev-workflow/scripts/aidw/core/depth.py`, `skills/ai-dev-workflow/scripts/aidw/cli/helpers.py`, `skills/ai-dev-workflow/scripts/aidw/cli/main.py`, requested golden changes and focused tests.

## 5. Implementation Steps

- **S1:** Map approved labels to policy-compatible levels; explain resolved Standard in details (FR-1, EC-1).
- **S2:** Route one-command change requests through the guarded resolution and current minima (FR-2, EC-2–3).
- **S3:** Verify visible blockers, uncertainty, approval and check enforcement (FR-3).

## 6. Important Technical Decisions

Use labels as presentation over existing metadata. When no Standard level is permitted, show the requirement and permitted choices.

## 7. Edge Cases

Verify both Standard levels, forbidden Quick, no permitted Standard result, stale change and material uncertainty.

## 8. Testing Plan

Compare human and JSON outputs, review actual golden changes where required, and run policy, gate, privacy and CI checks.

## 9. Risks and Dependencies

Requires F3.3.2 and F3.3.3.

## 10. Expected Result

Expose approved experience labels over one resolved engineering depth.
