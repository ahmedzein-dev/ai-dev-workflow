# Implementation Plan: F4.3.3 — Constraints and Assumptions

> Spec: v1 · 1575ac24 · 1575ac24a3d0086fdd11c083f067362196fb3846e0e00694839cf8bd5e452fc7

## 1. Goal

Record binding constraints and provisional assumptions with traceable basis.

## 2. Current Behavior

`skills/ai-dev-workflow/scripts/aidw/store/engineering.py`, `skills/ai-dev-workflow/scripts/aidw/records/engineering.py` already defines CON and ASM families and canonical locations.

## 3. Proposed Solution

Use `skills/ai-dev-workflow/scripts/aidw/store/engineering.py`, `skills/ai-dev-workflow/scripts/aidw/records/engineering.py` to store explicit CON kind and provenance and ASM basis, confidence, validation plan and review trigger. Expose present evidence and unknown fields. Preserve expected-revision conflict behavior.

## 4. Affected Areas

`skills/ai-dev-workflow/scripts/aidw/store/engineering.py`, `skills/ai-dev-workflow/scripts/aidw/records/engineering.py`, engineering record commands and compatibility tests.

## 5. Implementation Steps

- **S1:** Add typed CON and ASM creation and read views (FR-1, EC-1).
- **S2:** Implement revision-guarded updates and distinguish planned validation from evidence (FR-2, EC-2).
- **S3:** Verify minimal legacy records, metadata absence and unrelated record preservation (FR-3).

## 6. Important Technical Decisions

Existing store fields remain authoritative. Show missing confidence or evidence explicitly and do not infer validation from a trigger.

## 7. Edge Cases

Cover missing metadata, a triggered assumption without evidence, conflicting writes and existing minimal records.

## 8. Testing Plan

Verify both record families, source references, guarded updates, read byte preservation, privacy and required CI.

## 9. Risks and Dependencies

F2.7.1 is integrated. Automatic assumption validation and decision automation remain separate.

## 10. Expected Result

Record binding constraints and provisional assumptions with traceable basis.
