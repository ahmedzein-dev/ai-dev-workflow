# Feature Spec: F4.3.3 — Constraints and Assumptions

## 1. Requirements

**Goal (one sentence):** Record constraints and assumptions with their basis and review triggers.

**User story:** As a developer, I want to record constraints and assumptions with their basis and review triggers so that I can use the result in an existing project.

**Functional requirements:**
- **FR-1:** Reuse CON and ASM at their D-021 paths. Preserve constraints as binding statements with source and kind, and assumptions as provisional statements with basis, confidence, validation plan and review trigger.
- **FR-2:** Allow explicit revisions through the guarded store operation. A change to an assumption or its confidence must retain the distinction between a proposed validation and recorded validation evidence.
- **FR-3:** Read existing minimal records without rewriting or inventing confidence. Preserve unrelated records and refuse stale expected revisions.

**Out of scope (do NOT build):** Exclude automated assumption validation, decision automation and a second store.

## 2. Edge Cases

| ID | Scenario | Expected Behavior |
|---|---|---|
| EC-1 | Source or confidence is unknown | Display unknown and retain any available basis. |
| EC-2 | Trigger reached without validation evidence | Surface the need to review; do not mark the assumption validated. |

## 3. Constraints (must NOT change)

- **Protected files / modules:** Historical task and approval records and installed skill copies.
- **Public contracts:** Preserve existing project records, approval stages and verification behavior.
- **Allowed packages:** Python 3.9 standard library.
- **Architecture:** Use the existing contract in `skills/ai-dev-workflow/scripts/aidw/store/engineering.py`.
- **Scope:** Exclude automated assumption validation, decision automation and a second store.
- **If anything is unclear:** Seek owner review for changes to authoritative storage, trust or approval semantics.

## 4. Acceptance Criteria

- **AC-1:** Given a constraint and an assumption, when retrieved, then their families, sources and differing force are visible.
- **AC-2:** Given a changed assumption, when reviewing it, then show the current basis, confidence, validation plan and review trigger.
- **AC-3:** Given missing metadata or a stale revision, when reading or editing, then preserve prior evidence and expose uncertainty or conflict.

**Done when:**
- [ ] Record focused tests covering all specified outcomes, legacy compatibility, privacy checks, required platform CI and independent audit.
