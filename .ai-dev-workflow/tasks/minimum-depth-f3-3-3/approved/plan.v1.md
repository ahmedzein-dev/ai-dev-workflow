# Implementation Plan: F3.3.3 — Minimum Depth Rules

> Spec: v1 · a9706832 · a97068329911c7765dca3f4274141237c350406d73540bf1cd85d3bad2dcbf8c

## 1. Goal

Apply applicable mandatory minima and present advisory profile signals.

## 2. Current Behavior

`skills/ai-dev-workflow/scripts/aidw/core/gates.py`, `skills/ai-dev-workflow/scripts/aidw/core/depth.py`, `skills/ai-dev-workflow/scripts/aidw/api.py` owns depth updates. `skills/ai-dev-workflow/scripts/aidw/profiles/__init__.py`, `skills/ai-dev-workflow/scripts/aidw/profiles/profile.schema.json` validates declarative profile rules and stable IDs.

## 3. Proposed Solution

Reuse verified confirmed profiles and observed paths/topics with `skills/ai-dev-workflow/scripts/aidw/core/gates.py`, `skills/ai-dev-workflow/scripts/aidw/core/depth.py`, `skills/ai-dev-workflow/scripts/aidw/api.py`. Compare declared minimum levels, select the highest mandatory requirement and report its matching rule and evidence. Keep advisory indications as warnings. Revalidate applicable profile digests and evidence before guarded resolution.

## 4. Affected Areas

`skills/ai-dev-workflow/scripts/aidw/core/gates.py`, `skills/ai-dev-workflow/scripts/aidw/core/depth.py`, `skills/ai-dev-workflow/scripts/aidw/api.py`, confirmed profile selection, rule-focused tests and usage guidance.

## 5. Implementation Steps

- **S1:** Read verified profile minimum rules and compute deterministic matches for observed paths and topics (FR-1, EC-1).
- **S2:** Report advisory signals or block depth below the strictest mandatory rule with its evidence (FR-2, EC-2).
- **S3:** Revalidate changed profiles and stale observations under the existing guarded update (FR-3, EC-3).

## 6. Important Technical Decisions

Rules remain declarative. Keep the strongest minimum and show its origin. A stale input requires a fresh review.

## 7. Edge Cases

Cover conflicting minima, advisory-only signals, changed or missing profiles, no matches, and minimum ties.

## 8. Testing Plan

Run scoped rule and stale-input tests, gate regressions, privacy, required CI and focused independent security review.

## 9. Risks and Dependencies

Requires F3.3.2, profile registry and confirmed project profile inputs for rules depending on a selected profile.

## 10. Expected Result

Apply applicable mandatory minima and present advisory profile signals.
