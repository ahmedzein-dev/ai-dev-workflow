# Feature Spec: F2.7.2 — Generic Hash-Bound Approvals and Decision Sets

## 1. Requirements

**Goal (one sentence):** Record reviewable approvals against one exact engineering artifact or an exact set of proposed decisions.

**User story:** As an engineering decision owner, I want to review the precise artifact or decision set so that downstream work can tell which content my approval covers.

**Functional requirements:**
- **FR-1:** Support an explicit hash-bound approval for a scoped engineering artifact, including a decision, requirement baseline or design package. Resolve the repository-local target through its existing typed record or document contract. Freeze a bounded, reviewable snapshot and record the target identity, type, version or revision, and full SHA-256.
- **FR-2:** For a decision-set approval, show every member, its exact fingerprint and the aggregate fingerprint over a deterministic manifest. Require one explicit approval for that exact membership and content. Reject missing, duplicate, unsafe or unsupported members and changes discovered before completion. A refused set publishes no effective member approval.
- **FR-3:** Reuse the existing approval channel and snapshot machinery. Bind review to the bytes presented and revalidate under the appropriate engine locks after the interaction. Present channel provenance and keep A1 operators unverified. Cancellation leaves no effective approval.
- **FR-4:** Expose a read/status query suitable for later ADR and baseline features. Distinguish draft, current approval, stale approval, unavailable evidence and indeterminate writes. Changes to an artifact, set membership or any reviewed member require a fresh approval for the changed scope. Do not claim transactional guarantees for independent files.

**Out of scope (do NOT build):** ADR lifecycle automation, design workflow, automatic approval, policy changes to spec and plan gates, signed receipts, minimum trust levels and a permanent fix for TD-19.

## 2. Edge Cases

| ID | Scenario | Expected Behavior |
|---|---|---|
| EC-1 | One decision changes after the set is presented | Refuse the old request or show the recorded set as stale, depending on when the change was observed. |
| EC-2 | Set repeats a target or has an absent member | Reject the set with a scoped diagnostic. |
| EC-3 | User cancels, or a write reports uncertain durability | Keep cancellation distinct from indeterminate persistence. Offer an inspection path for the latter. |
| EC-4 | A terminal interaction is agent-operated | Report observed A1 with an unverified operator. Keep TD-19 open. |
| EC-5 | Earlier engineering records have no generic approval | Read them as draft or unverified, preserving their bytes and history. |

## 3. Constraints (must NOT change)

- **Protected files / modules:** Historical approvals, approved snapshots, task history and the installed managing engine.
- **Public contracts:** Preserve spec/plan approvals, preflight, F2.7.1 record IDs, revision guards and existing A0/A1 labels.
- **Allowed packages:** Python 3.9 standard library.
- **Architecture:** Reuse `skills/ai-dev-workflow/scripts/aidw/api.py`, `skills/ai-dev-workflow/scripts/aidw/core/approval_review.py`, and `skills/ai-dev-workflow/scripts/aidw/store/engineering.py` approval and persistence contracts. Use the one existing approval model.
- **Scope:** Generic single-target and decision-set approvals with read/status coverage.
- **If anything is unclear:** Seek owner review if a contract needs additional trust, cross-file consistency or a new authoritative store.

## 4. Acceptance Criteria

- **AC-1:** Given one supported artifact, when expressly approved, then its exact snapshot and hash can be retrieved through the approval query.
- **AC-2:** Given a decision set, when the owner reviews and confirms it, then membership and each exact fingerprint are visible and a changed or duplicate member cannot silently receive approval.
- **AC-3:** Given cancellation, stale input or uncertain persistence, when approval is attempted, then the CLI shows the correct outcome without fabricating a successful record or verified human identity.
- **AC-4:** Given older records or changed approved content, when queried, then legacy bytes remain intact and the result distinguishes current, stale and unavailable approval evidence.

**Done when:**
- [ ] Plan and tests cover single and set snapshots, stale members, strict review and source attribution, durability reporting, supported CI and independent security review.
