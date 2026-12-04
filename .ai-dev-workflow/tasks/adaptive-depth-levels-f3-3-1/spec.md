# Feature Spec: F3.3.1 — Adaptive Depth Proposal and Resolution

## 1. Requirements

**Goal (one sentence):** Propose one auditable engineering depth for each feature-mode task while preserving the current lifecycle gates.

**User story:** As a developer, I want to see the recommended depth and its reason at the first approval gate so that I can correct an unsupported recommendation before work proceeds.

**Functional requirements:**
- **FR-1:** Use one ordered depth scale, L0–L3. L0 covers known localized, low-risk work; L1 covers bounded behavior changes with limited impact; L2 covers significant contracts, persisted data or cross-component changes; L3 covers high-consequence, broad or difficult-to-reverse changes. Present a recommendation and its short reason by the first existing approval gate. Identify the observed signals used and surface material unknowns.
- **FR-2:** Record one resolved level with its rationale once available, and record explicitly requested permitted changes in task history. Apply the existing workflow and security rules throughout. A depth change cannot approve a document, satisfy a check, or skip a gate.
- **FR-3:** Keep existing schema-1 records readable when depth is absent, without rewriting records on read. Use the normal task-state write and lock path when changing this metadata.

**Out of scope (do NOT build):**
- Depth-specific artifact rules (F3.3.2), profile minimums (F3.3.3), Quick/Standard/Deep labels (F3.3.4), new workflow modes, or historical record migrations.

## 2. Edge Cases

| ID | Scenario | Expected Behavior |
|---|---|---|
| EC-1 | Evidence shows a reversible, localized text correction without a contract change | Propose L0 with a reason that identifies the limited impact. |
| EC-2 | A change includes sensitive persisted data or an external contract | Explain the consequential signal and propose the applicable deeper level even if the patch is small. |
| EC-3 | Signals are missing or disagree | Show the material uncertainty and what would resolve it. Uncertainty alone cannot justify L0. |
| EC-4 | An existing task has no depth metadata | Read it normally. Keep its stage and approvals. |
| EC-5 | A requested depth change conflicts with a mandatory policy in effect | Preserve the current level, explain the constraint, and keep the same next required gate. |
| EC-6 | The recorded depth changes while the user reviews a proposed change | Re-read the current depth under the task lock before saving. If the proposal was based on stale depth, surface the current value and request a fresh decision. |

## 3. Constraints (must NOT change)

- **Protected files / modules:** Historical records and snapshots, approval and verification evidence, existing hook protections.
- **Public contracts:** Changes to structured status output must be additive. Existing approvals, preflight, refusals and check semantics remain compatible.
- **Allowed packages:** Standard library only on Python 3.9 and 3.13.
- **Architecture:** Reuse the F2.1.1 declarative gate table and the normal task lock, validation, history and save paths in the modular engine. Depth metadata must not duplicate gate predicates.
- **Scope:** Task-level proposal, resolution, explanation and history only. Preserve D-043's single L0–L3 scale.
- **If anything is unclear:** Escalate material changes to approval semantics, legacy record compatibility or the depth policy.

## 4. Acceptance Criteria

- **AC-1:** Given equivalent known impact and risk signals, when depth is recommended repeatedly, then the same level and concise evidence-linked rationale appear by the first gate, with any material unknowns visible.
- **AC-2:** Given a proposed or resolved level, when a permitted change is requested or a forbidden or stale change is refused, then history and output reflect the result and all existing gate requirements still apply.
- **AC-3:** Given a legacy task or a task with depth metadata, when state is read and verification runs, then the legacy record remains compatible and updated records persist consistently through the normal guarded write path.

**Done when:**
- [ ] Record the proposed tests `test_depth_recommendation_uses_evidence`, `test_depth_change_preserves_mandatory_gates`, and `test_legacy_state_without_depth_is_readable`, plus the existing gate and golden regressions, privacy checks, and required final CI.
