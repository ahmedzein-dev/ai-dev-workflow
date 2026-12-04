# Implementation Plan: F3.1.2 — Confirmed Profile Activation

> Spec: v1 · 3c012ce0 · 3c012ce086e3f6205a34a27b936fbc25f1be6e8a89830d1bd3bf628ddbe16b79

## 1. Goal

Recommend and persist an explicitly confirmed set of engineering profiles.

## 2. Current Behavior

Component discovery and project config use `skills/ai-dev-workflow/scripts/aidw/adapters/components.py`, `skills/ai-dev-workflow/scripts/aidw/store/config.py`. The registry resolves effective source and digest independently of setup.

## 3. Proposed Solution

Use existing component evidence with the registry at `skills/ai-dev-workflow/scripts/aidw/profiles/__init__.py`, `skills/ai-dev-workflow/scripts/aidw/profiles/profile.schema.json`. Make a read-only proposal of applicable profiles and reasons. Use generic when no specialist matches. Confirm the exact sorted IDs and their current digests. Re-read the proposal and configuration under the existing project-level guard before replacing only the selection fields.

## 4. Affected Areas

Extend the setup path in `skills/ai-dev-workflow/scripts/aidw/core/setup.py`, `skills/ai-dev-workflow/scripts/aidw/api.py`, `skills/ai-dev-workflow/scripts/aidw/cli/commands.py`, `skills/ai-dev-workflow/scripts/aidw/store/config.py`. Add activation fixtures.

## 5. Implementation Steps

- **S1:** Implement deterministic read-only matching and fallback on observed components (FR-1, EC-1).
- **S2:** Add explicit confirmation and guarded persistence. Re-check selection and digests and report invalid current inputs (FR-2, EC-2–3).
- **S3:** Test setup and checks compatibility for existing projects and no selection (FR-3).

## 6. Important Technical Decisions

Keep profile data read-only. Use an exact set bound to inspected content, with explicit operator confirmation, including for later refresh.

## 7. Edge Cases

Cover mixed components, generic fallback, cancellation, changed local override, missing profile, and stale confirmation.

## 8. Testing Plan

Check deterministic deduplication, no preview/cancel writes, confirmation and revalidation, unchanged checks and supported CI. Independently review locking and input churn.

## 9. Risks and Dependencies

Requires integrated F3.1.1, shipped F3.2.1 generic fallback and already integrated F1.1.1.

## 10. Expected Result

Recommend and persist an explicitly confirmed set of engineering profiles.
