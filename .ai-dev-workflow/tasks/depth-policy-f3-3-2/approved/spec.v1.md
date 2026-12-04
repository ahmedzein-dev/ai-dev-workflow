# Feature Spec: F3.3.2 — Depth Policy

## 1. Requirements

**Goal (one sentence):** Apply depth-specific artifact requirements at existing feature gates.

**User story:** As a developer, I want to apply depth-specific artifact requirements at existing feature gates so that I can use the result in an existing project.

**Functional requirements:**
- **FR-1:** Use the one resolved F3.3.1 level and the existing feature gate table. For all levels preserve spec and plan approvals, security checks, testing, audit, report and traceability.
- **FR-2:** Use the approved artifact progression: L0 short spec and plan; L1 adds affected requirements, impact notes and relevant questions; L2 adds applicable NFRs, consequential decisions, failure cases and helpful diagrams; L3 adds design, capacity, failure, security and validation analysis as applicable. Report missing evidence at its relevant gate; record why any conditional artifact is inapplicable.
- **FR-3:** Legacy tasks with no resolved level keep existing behavior. If a depth change materially affects an approved artifact, require revision and fresh artifact approval through the existing procedure.

**Out of scope (do NOT build):** Exclude classification, profile minimums, new workflow modes and experience labels.

## 2. Edge Cases

| ID | Scenario | Expected Behavior |
|---|---|---|
| EC-1 | Localized L0 typo | Keep both approvals; require no HLD, LLD or ADR. |
| EC-2 | Previously approved document changes | Existing hash checks require reapproval. |

## 3. Constraints (must NOT change)

- **Protected files / modules:** Historical task and approval records and installed skill copies.
- **Public contracts:** Preserve existing project records, approval stages and verification behavior.
- **Allowed packages:** Python 3.9 standard library.
- **Architecture:** Use the existing contract in `skills/ai-dev-workflow/scripts/aidw/core/gates.py`.
- **Scope:** Exclude classification, profile minimums, new workflow modes and experience labels.
- **If anything is unclear:** Seek owner review for changes to authoritative storage, trust or approval semantics.

## 4. Acceptance Criteria

- **AC-1:** Given any recorded level, when an approval or required check is missing, then the existing gate refuses progression.
- **AC-2:** Given L0 through L3 cases, when assessing readiness, then report each applicable missing artifact and its reason through the shared gate table.
- **AC-3:** Given legacy state or changed approved content, when checking readiness, then preserve legacy behavior and refuse stale approvals.

**Done when:**
- [ ] Record focused tests covering all specified outcomes, legacy compatibility, privacy checks, required platform CI and independent audit.
