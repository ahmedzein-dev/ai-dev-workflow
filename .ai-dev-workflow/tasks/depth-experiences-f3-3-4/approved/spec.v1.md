# Feature Spec: F3.3.4 — Quick, Standard and Deep

## 1. Requirements

**Goal (one sentence):** Expose one permitted depth through the approved experience labels.

**User story:** As a developer, I want to expose one permitted depth through the approved experience labels so that I can use the result in an existing project.

**Functional requirements:**
- **FR-1:** Map Quick to L0 and Deep to L3. Resolve Standard deterministically to exactly one L1 or L2 using the existing recommendation and minimum rules. Show a concise reason and provide its evidence on demand.
- **FR-2:** Support one-command requests to change the experience, using the same depth policy and guarded change path. Persist one level; record the reason and retain decision history.
- **FR-3:** Keep material risk, uncertainty, mandatory approvals, security, blockers and verification visible. A label cannot clear a refusal or approve a modified artifact.

**Out of scope (do NOT build):** Exclude a second scoring system, new gates, or productivity claims.

## 2. Edge Cases

| ID | Scenario | Expected Behavior |
|---|---|---|
| EC-1 | Standard with significant shared-contract change | Display Standard and resolve the policy result to one L1 or L2 with the corresponding reason. |
| EC-2 | Quick below profile minimum | Explain the rule and preserve the current resolution. |
| EC-3 | No Standard level is permitted | Explain the restriction and offer the permitted next action. |

## 3. Constraints (must NOT change)

- **Protected files / modules:** Historical task and approval records and installed skill copies.
- **Public contracts:** Preserve existing project records, approval stages and verification behavior.
- **Allowed packages:** Python 3.9 standard library.
- **Architecture:** Use the existing contract in `skills/ai-dev-workflow/scripts/aidw/core/gates.py`.
- **Scope:** Exclude a second scoring system, new gates, or productivity claims.
- **If anything is unclear:** Seek owner review for changes to authoritative storage, trust or approval semantics.

## 4. Acceptance Criteria

- **AC-1:** Given one Standard recommendation, when details are requested, then show its single L1 or L2 resolution with evidence.
- **AC-2:** Given a permitted or refused change, when the user requests it, then the guarded resolution and history match the underlying policy.
- **AC-3:** Given an unresolved approval or material risk, when concise output is shown, then the blocker and needed action remain visible.

**Done when:**
- [ ] Record focused tests covering all specified outcomes, legacy compatibility, privacy checks, required platform CI and independent audit.
