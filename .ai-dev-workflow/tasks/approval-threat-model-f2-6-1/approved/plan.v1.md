# Implementation Plan: F2.6.1 — Approval and workflow threat model

> Spec: v1 · 30e9e8e1
> Frozen once approved. Progress is recorded with `workflow.py step`.

## 1. Goal

Document current trust boundaries and proportionate remediations for approval and workflow risks.

## 2. Current Behavior

`docs/roadmap/RISK_REGISTER.md` lists S-01–S-12. TD-19 and the authorized replacement of the UX-B baseline establish the difference between artifact verification and owner authorization. The stable v1.0.1 comparison required by the spec is a historical release snapshot. v1.0.2 is now published and provides the present-day comparison point.

## 3. Proposed Solution

Build one evidence-linked threat model. Separate the required v1.0.1 and named development baseline from a short v1.0.2 status note. Classify current controls, unavailable evidence and planned mitigations by boundary and attacker capability.

Use `docs/roadmap/RISK_REGISTER.md` and `docs/roadmap/TECHNICAL_DEBT.md` as the source index for the evidence table.

## 4. Affected Areas

`docs/security.md` and official task evidence. Engine, hooks, policies and installed settings are reference inputs.

## 5. Implementation Steps

- **S1:** Pin source baselines, assets, actors, boundaries and existing evidence (FR-1–3, FR-7).
- **S2:** Document the thirteen risks, explicit-authority override policy, synthetic validation matrix and remedy ordering (FR-2–6).
- **S3:** Verify all citations, capability labels and privacy. Obtain independent read-only security review and record its disposition (FR-7, AC-7).

## 6. Important Technical Decisions

Reuse the existing risk register and sanitized historical incident. Use synthetic examples and report what is already covered or still planned. Preserve local-first recovery and make human-channel assumptions explicit.

## 7. Edge Cases

Cover unsent drafts, legitimate documented overrides, unverified A1 operators, historical evidence limits, unavailable channels and the existing TD-25, TD-29 and TD-30 boundaries.

## 8. Testing Plan

Trace all FRs and ACs to risk rows, source references, or existing tests. Classify the spec's synthetic scenarios by proven or planned evidence without executing attack scenarios. Run privacy and diff checks and independent read-only audit.

## 9. Risks and Dependencies

Implementation requires phase resequencing and approval of this exact plan. Preserve TD-19 and avoid assigning human authenticity to local caller metadata.

## 10. Expected Result

A versioned document explains current protections, unresolved risks, and why channel metadata precedes future receipts and trust policy.
