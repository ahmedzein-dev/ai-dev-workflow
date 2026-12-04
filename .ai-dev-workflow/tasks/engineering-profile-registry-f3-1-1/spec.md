# Feature Spec: F3.1.1 — Engineering Profile Registry

## 1. Requirements

**Goal (one sentence):** Load and inspect domain profiles through a read-only API while preserving existing setup and task gate behavior.

**User story:** As a developer, I want to inspect domain profiles and their sources so that I can spot incorrect project overrides before choosing a profile.

**Functional requirements:**
- **FR-1:** Define a version-1 JSON Schema and matching standard-library validator for an ID, name, applicability signals, topic/question entries, decision triggers, minimum-depth declarations, spec and planning suggestions, diagrams, verification guidance, failure cases, and references to accompanying Markdown guides. These sections may be empty when irrelevant. Key topic data by stable topic IDs. At JSON decoding, reject duplicate keys before constructing the data to validate. No commands, executable expressions, or network reads.
- **FR-2:** Load shipped profiles and repository-local `.ai-dev-workflow/profiles/<id>/profile.json` with guides contained in the same folder. A valid project-local profile with the same ID replaces the shipped profile in full. Reject invalid overrides explicitly rather than falling back to the shipped profile. Report the effective source and a digest of the validated input files in deterministic order.
- **FR-3:** Reuse bounded reads and safe-path checks from the adapter/discovery foundation where suitable. Require safe ordinary files and bounded UTF-8 JSON and guide content. Reject traversal, links outside the profile roots, malformed versions and non-data fields. Guide text is untrusted reference material.
- **FR-4:** Expose available profiles and their effective data for later activation. Loading alone never activates a profile, writes project state, or enforces minimum depth.

**Out of scope (do NOT build):**
- Profile activation, generic profile content, depth enforcement, or executable profile extensions.

## 2. Edge Cases

| ID | Scenario | Expected Behavior |
|---|---|---|
| EC-1 | Valid local profile replaces a shipped ID | Select the local profile as a whole and show its origin and digest. |
| EC-2 | Broken local profile shadows a valid shipped profile | Name the invalid source safely; no silent fallback for that ID. |
| EC-3 | Guide is outside root, linked, oversized or invalid UTF-8 | Refuse the affected profile before making its data available. |
| EC-4 | No profile exists yet for a detected domain | Registry returns available profiles only. Fallback and selection are deferred to F3.2.1 and F3.1.2. |

## 3. Constraints (must NOT change)

- **Protected files / modules:** Existing task records, approval evidence, templates and gate behavior.
- **Public contracts:** Existing setup, project detection and adapter contracts. Add only the registry read surface needed by downstream work.
- **Allowed packages:** Standard library only. Keep Python 3.9 and supported platform compatibility.
- **Architecture:** Follow the schema and deterministic loading pattern in `aidw/adapters.py` and reuse safe reads from `aidw/safe_manifest.py` where suitable. Domain profiles stay separate from adapters and gate policy.
- **Scope:** Load and validate bounded data. Markdown is untrusted reference content, and profiles are replaced as complete units. Loading performs no selection, activation or depth enforcement.
- **If anything is unclear:** Raise consequential changes to trust boundaries, override semantics or compatibility before implementation.

## 4. Acceptance Criteria

- **AC-1:** Given valid and malformed profile fixtures, when checked against the schema contract and runtime validator, then both accept the same valid decoded structures and reject unsupported fields. The runtime decoder also rejects duplicate input keys before structural validation.
- **AC-2:** Given shipped and local profiles, when enumerated repeatedly, then precedence, errors, relative source paths and digests agree across runs.
- **AC-3:** Given unsafe paths and untrusted guide content, when loading runs, then it performs no outside-root reads, writes or execution and refuses affected profiles.
- **AC-4:** Given existing supported workflows, when verified alongside the new registry, then detection, setup, approvals and required checks behave as before. Evidence includes focused tests, final CI and a path-safety audit.

**Done when:**
- [ ] All four FRs and ECs have recorded evidence, and the final scoped tests, CI, privacy checks and independent audit pass.
