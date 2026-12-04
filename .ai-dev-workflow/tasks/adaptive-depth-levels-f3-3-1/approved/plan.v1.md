# Implementation Plan: F3.3.1 Adaptive Depth Levels

> Spec: v1 · be0f9244 · be0f9244a55466e8c8cbc61ee52602d52c95aefbf95de9abb1dba67dc0d3163b

## 1. Goal

Give feature tasks one L0–L3 recommendation with evidenced rationale, and preserve the resolved decision through the existing task lifecycle.

## 2. Current Behavior

F2.1.1 defines transitions in aidw/constants.py and aidw/core/gates.py. The task API reports state and records history through aidw/store/state.py and existing task locks. A pre-feature schema-1 record may contain no depth.

## 3. Proposed Solution

Add a bounded proposal/decision representation with a single optional resolved level. Base conclusions on recorded discovery observations and identified impacted components, contracts, data or operational scope. Keep the evidence reference, reason and unresolved material uncertainty. Rank substantiated signals deterministically by consequence and reversibility; size alone cannot establish L0. If evidence is insufficient, explain the uncertainty and request the missing observation. Keep the current approval path and surface a concise recommendation by the first gate. Guard resolution and change requests with the existing task lock and a comparison against the reviewed depth context.

## 4. Affected Areas

Task API, status/first-gate presentation, bounded optional metadata validation and history, focused tests and minimal usage guidance.

## 5. Implementation Steps

- **S1:** Define L0–L3 and deterministic proposal rules against supplied evidence. Test localized, high-impact, conflicting and missing evidence (FR-1, EC-1–3).
- **S2:** Present the proposed level and reasons at the first existing approval gate and in status. Preserve legacy read behavior and existing CLI/API contracts (FR-1, FR-3, EC-4).
- **S3:** Persist explicit resolution and permitted changes through existing task locking and validation. Compare reviewed state after lock acquisition; refuse stale or prohibited changes without writes (FR-2–3, EC-5–6).
- **S4:** Verify full compatibility and evidence integrity on the final source, including existing approvals, golden outputs and all required platform checks.

## 6. Important Technical Decisions

Depth is metadata about engineering effort. It grants no approval, skips no checks and changes no approved artifact. Retain one resolved value and auditable history. Include the relevant prior revision in a change request to detect a change away and back. Avoid schema migration or default writes on read.

## 7. Edge Cases

For unknown material signals expose the decision and missing evidence. Explain the highest consequential observed signal when signals differ. When concurrent changes invalidate the reviewed basis, show the current value and require a fresh decision. Preserve old records and previously approved document bytes.

## 8. Testing Plan

For AC-1 exercise deterministic proposal and first-gate output across L0–L3 and uncertainty. For AC-2 exercise successful, stale, concurrent and policy-conflicting changes and preflight/gate preservation. For AC-3 compare legacy state bytes before and after reads, reload updated state, and verify guarded persistence. Run historical goldens, approval/hook regressions, Ruff/Mypy, privacy and six platform configurations plus quality CI.

## 9. Risks and Dependencies

F2.1.1 is integrated. D-043 keeps one scale. This feature defers artifact matrices, profile minima and labels to F3.3.2–4. Future policy changes affecting approved artifacts must honor reapproval. Mixed-engine writers and general persistence limitations remain documented.

## 10. Expected Result

Users see one evidenced recommendation by the first gate and can review the resolved value and its change history.
