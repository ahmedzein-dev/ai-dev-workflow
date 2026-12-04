# Feature Spec: F3.2.1 — Generic Engineering Profile

## 1. Requirements

**Goal (one sentence):** Provide concise domain-neutral guidance for an unfamiliar project.

**User story:** As a developer, I want to provide concise domain-neutral guidance for an unfamiliar project so that I can use the result in an existing project.

**Functional requirements:**
- **FR-1:** Ship one domain-neutral `generic` profile conforming to F3.1.1. Cover purpose, users and impact; contracts and dependencies; functional outcomes; reliability, privacy, safety and verification. Include short prompts to expose consequential unknowns and examples of failure cases.
- **FR-2:** Distinguish examples from requirements. Ask only about applicable unknowns that cannot be derived from records, code or the user's request. A low-impact fix may use the short technical and verification guidance without restating unrelated topics.
- **FR-3:** Give F3.1.2 a stable generic fallback ID. No domain-specialist profile, automatic activation or required-gate change.

**Out of scope (do NOT build):** Exclude specialist catalogs, automatic activation and gate changes.

## 2. Edge Cases

| ID | Scenario | Expected Behavior |
|---|---|---|
| EC-1 | Small localized correction | Offer only relevant technical and verification prompts. |
| EC-2 | Unknown domain | Expose business, functional, technical and non-functional topics through the generic profile. |

## 3. Constraints (must NOT change)

- **Protected files / modules:** Historical task and approval records and installed skill copies.
- **Public contracts:** Preserve existing project records, approval stages and verification behavior.
- **Allowed packages:** Python 3.9 standard library.
- **Architecture:** Use the existing contract in `skills/ai-dev-workflow/scripts/aidw/adapters/registry.py`.
- **Scope:** Exclude specialist catalogs, automatic activation and gate changes.
- **If anything is unclear:** Seek owner review for changes to authoritative storage, trust or approval semantics.

## 4. Acceptance Criteria

- **AC-1:** Given an unfamiliar project, when the bundled generic profile is loaded, then the registry accepts every topic and guide and all guide references remain inside its directory.
- **AC-2:** Given a localized copy correction, when consulting the guide, then applicable verification guidance is available without requiring architecture analysis or unrelated questions.
- **AC-3:** Given no selected profile, when inspecting generic content, then its ID is stable and project state and gates stay unchanged.

**Done when:**
- [ ] Record focused tests covering all specified outcomes, legacy compatibility, privacy checks, required platform CI and independent audit.
