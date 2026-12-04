# Feature Spec: F4.3.1 — Requirements Records

## 1. Requirements

**Goal (one sentence):** Capture source and verification links for functional and non-functional requirements.

**User story:** As a developer, I want to capture source and verification links for functional and non-functional requirements so that I can use the result in an existing project.

**Functional requirements:**
- **FR-1:** Use the existing REQ family and requirements.md location. Record statement, functional or non-functional kind, priority and source; expose known verification references and explicitly missing evidence.
- **FR-2:** Support create, read, list and expected-revision update via the engineering store. Preserve existing IDs, source, body and unrelated records on edit. Read earlier minimal records without acquiring new facts.
- **FR-3:** Keep a verification reference distinct from a successful check, and a recorded statement distinct from an approved requirement baseline.

**Out of scope (do NOT build):** Exclude baseline approvals, NFR target computation and graph-wide validation.

## 2. Edge Cases

| ID | Scenario | Expected Behavior |
|---|---|---|
| EC-1 | Older requirement lacks priority | Display unspecified without writing defaults. |
| EC-2 | Review link exists without a passing check | Expose the reference without marking verification successful. |

## 3. Constraints (must NOT change)

- **Protected files / modules:** Historical task and approval records and installed skill copies.
- **Public contracts:** Preserve existing project records, approval stages and verification behavior.
- **Allowed packages:** Python 3.9 standard library.
- **Architecture:** Use the existing contract in `skills/ai-dev-workflow/scripts/aidw/store/engineering.py`.
- **Scope:** Exclude baseline approvals, NFR target computation and graph-wide validation.
- **If anything is unclear:** Seek owner review for changes to authoritative storage, trust or approval semantics.

## 4. Acceptance Criteria

- **AC-1:** Given a supplied requirement, when creating and reading it, then recover its typed statement, source, priority and verification references.
- **AC-2:** Given conflicting revisions, when updating a requirement, then preserve existing content and request a reload.
- **AC-3:** Given a reference with no verified result, when listing requirements, then show the available evidence without claiming a pass.

**Done when:**
- [ ] Record focused tests covering all specified outcomes, legacy compatibility, privacy checks, required platform CI and independent audit.
