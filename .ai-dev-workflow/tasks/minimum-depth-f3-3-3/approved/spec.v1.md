# Feature Spec: F3.3.3 — Minimum Depth Rules

## 1. Requirements

**Goal (one sentence):** Apply mandatory and advisory path and topic signals from the effective profile.

**User story:** As a developer, I want to apply mandatory and advisory path and topic signals from the effective profile so that I can use the result in an existing project.

**Functional requirements:**
- **FR-1:** Apply declarative minimum levels only from validated, confirmed profile inputs. Evaluate them against observed affected paths and applicable topics. Return the rule ID, matched evidence and required level.
- **FR-2:** When several mandatory rules apply, enforce the highest minimum on the single L0–L3 scale. Refuse a proposed lower level with the reason. Present advisory signals as warnings without turning them into hard minima.
- **FR-3:** Revalidate the applicable profile and evidence before saving a requested change. If the profile is stale or unreadable, report the unresolved input and preserve the existing resolution until review.

**Out of scope (do NOT build):** Exclude arbitrary expressions, new trust rules and experience labels.

## 2. Edge Cases

| ID | Scenario | Expected Behavior |
|---|---|---|
| EC-1 | Two rules prescribe L1 and L3 | Use L3 and explain both contributing rules. |
| EC-2 | Advisory signal only | Warn and permit an otherwise valid change. |
| EC-3 | Selected profile changed on disk | Request profile revalidation before relying on the rule. |

## 3. Constraints (must NOT change)

- **Protected files / modules:** Historical task and approval records and installed skill copies.
- **Public contracts:** Preserve existing project records, approval stages and verification behavior.
- **Allowed packages:** Python 3.9 standard library.
- **Architecture:** Use the existing contract in `skills/ai-dev-workflow/scripts/aidw/core/gates.py`.
- **Scope:** Exclude arbitrary expressions, new trust rules and experience labels.
- **If anything is unclear:** Seek owner review for changes to authoritative storage, trust or approval semantics.

## 4. Acceptance Criteria

- **AC-1:** Given validated profile rules, when paths or topics match, then return stable rule IDs, matched evidence and levels.
- **AC-2:** Given a requested level below a mandatory minimum, when resolving depth, then refuse without altering the recorded level and distinguish advisory warnings.
- **AC-3:** Given a changed effective profile, when applying a rule, then preserve the current decision and identify the required review.

**Done when:**
- [ ] Record focused tests covering all specified outcomes, legacy compatibility, privacy checks, required platform CI and independent audit.
