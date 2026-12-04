# Feature Spec: F3.1.2 — Confirmed Profile Activation

## 1. Requirements

**Goal (one sentence):** Recommend profiles from component evidence and persist the explicitly confirmed selection.

**User story:** As a developer, I want to recommend profiles from component evidence and persist the explicitly confirmed selection so that I can use the result in an existing project.

**Functional requirements:**
- **FR-1:** Use existing Component Discovery results and the profile registry's declarative applicability metadata to propose profiles with evidence, including multiple profiles where justified. Allow the user to correct the set. If evidence is insufficient to match a specialist, propose the bundled generic profile and explain the fallback.
- **FR-2:** Persist an explicitly confirmed project selection using stable profile IDs and validated input digests, with no activation from a preview. Revalidate changed or missing profiles before use and offer one review step, with no silent substitutions or silent widening.
- **FR-3:** Preserve read-only discovery, existing check suggestions, current gates and recorded confirmation. No automatic profile switching, new domain catalogs, or enforcement of minimum-depth rules.

**Out of scope (do NOT build):** Exclude domain catalogs, automatic switching and depth enforcement.

## 2. Edge Cases

| ID | Scenario | Expected Behavior |
|---|---|---|
| EC-1 | Unknown component | Propose generic and explain the fallback. |
| EC-2 | Inputs changed during review | Request fresh confirmation without saving stale digests. |
| EC-3 | Cancellation | Preserve the prior selection. |

## 3. Constraints (must NOT change)

- **Protected files / modules:** Historical task and approval records and installed skill copies.
- **Public contracts:** Preserve existing project records, approval stages and verification behavior.
- **Allowed packages:** Python 3.9 standard library.
- **Architecture:** Use the existing contract in `skills/ai-dev-workflow/scripts/aidw/adapters/components.py`.
- **Scope:** Exclude domain catalogs, automatic switching and depth enforcement.
- **If anything is unclear:** Seek owner review for changes to authoritative storage, trust or approval semantics.

## 4. Acceptance Criteria

- **AC-1:** Given mixed or unknown components, when proposing profiles, then show a deterministic deduplicated set with evidence or the generic fallback.
- **AC-2:** Given the reviewed set, when explicitly confirmed, then revalidate each effective profile and persist IDs and digests only for the confirmed current selection.
- **AC-3:** Given cancellation, missing input or changed input, when resuming setup, then preserve the prior selection and report any required re-review without modifying checks.

**Done when:**
- [ ] Record focused tests covering all specified outcomes, legacy compatibility, privacy checks, required platform CI and independent audit.
