# Implementation Plan: F4.3.1 — Requirements Records

> Spec: v1 · ff836844 · ff836844898e523dc31bca93aa973e08652f9ea4a96d6b236a780b78edaa4ecd

## 1. Goal

Record requirements with traceable source and verification references.

## 2. Current Behavior

`skills/ai-dev-workflow/scripts/aidw/store/engineering.py`, `skills/ai-dev-workflow/scripts/aidw/records/engineering.py` supports canonical REQ records, existing requirement location and expected revisions.

## 3. Proposed Solution

Add a typed REQ input and projection over `skills/ai-dev-workflow/scripts/aidw/store/engineering.py`, `skills/ai-dev-workflow/scripts/aidw/records/engineering.py`. Preserve the statement and kind, priority, provenance and verification refs. Represent unspecified legacy fields honestly. Keep references as links and preserve independent verification status.

## 4. Affected Areas

`skills/ai-dev-workflow/scripts/aidw/store/engineering.py`, `skills/ai-dev-workflow/scripts/aidw/records/engineering.py`, the requirements commands and focused record tests.

## 5. Implementation Steps

- **S1:** Expose typed read/list and create with source and verification references (FR-1, EC-1).
- **S2:** Use expected revisions for updates and preserve unrelated records (FR-2).
- **S3:** Test separate verification evidence and approval state (FR-3, EC-2).

## 6. Important Technical Decisions

Keep the existing REQ family and authoritative file. Historical fields remain absent when evidence is unavailable.

## 7. Edge Cases

Cover minimal legacy data, unknown priority, revision conflicts, valid references and references lacking verification.

## 8. Testing Plan

Use exact round trips through the store, stale-revision tests, privacy, existing scenario checks and required CI.

## 9. Risks and Dependencies

F2.7.1 is integrated. Requirement baseline approval and graph validation remain separate.

## 10. Expected Result

Record requirements with traceable source and verification references.
