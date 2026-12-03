# Feature Spec: F2.6.1 — Workflow and approval threat model

---

## 1. Requirements

**Goal (one sentence):** Engineers can review a dated, evidence-backed threat model that distinguishes what AIDevWorkflow currently prevents, detects, merely reduces and cannot guarantee.

**User story:** As a security reviewer, I want explicit assets, actors, trust boundaries and control limits so that I can prioritize effective protections without mistaking a workflow record for human authorization.

**Functional requirements:**
- **FR-1:** Produce a versioned local-first threat-model document covering the current stable v1.0.1 engine and the named unreleased development snapshot separately. Identify protected assets, trusted and untrusted actors, entry points, data flows and trust boundaries for approval, state/ACTIVE, checks, hooks, adapters, installation and publication. Cite actual code, tests or task evidence for existing controls; label planned controls separately.
- **FR-2:** Analyze every existing S-01–S-12 risk-register threat plus the demonstrated TD-19 unsent-draft approval failure. For each, state attacker or error capability, preconditions, affected asset, plausible consequence, current control, residual gap and whether the control prevents, detects or only reduces the event within the specified boundary. Do not claim universal protection against an agent that has the same user permissions.
- **FR-3:** Distinguish document hash/snapshot integrity, approval-source authenticity and human authorization. A matching hash, chronological approval entry, free-text `--by` value, source-reference string or agent-accessible credential does not itself prove the owner approved. Preserve the historical UX-B unauthorized run as an incident even though its valid replacement qualifies for the bounded baseline.
- **FR-4:** Treat an explicit owner-requested workflow override as a genuine decision only when its source and exact skipped stages are recorded; never present skipped stages as completed or verified. Contrast this with AI-initiated or silent bypass, which remains a violation. Describe what the current stable engine can and cannot enforce without changing it.
- **FR-5:** Define a small, reproducible synthetic validation set for absent/forged/replayed approval, edited artifact/state, secret-like identity, stale evidence, unconfirmed check command, path traversal and interrupted or unavailable trusted channel. For each scenario say whether current stable behavior is known by test, requires a new test, or is a proposed future control. Use no real credentials or production task records in fault injection.
- **FR-6:** Compare proportionate remedy paths using existing roadmap features F2.3.1, F2.3.2, F2.3.3 and F2.6.3: immediate independent owner-source review, channel metadata, verifiable human-controlled receipts and gate trust policy. Explain security, privacy, recovery, offline use, cross-agent compatibility and owner-effort trade-offs. Recommend sequencing without silently changing roadmap priorities or implementing any mechanism.
- **FR-7:** Publish only sanitized source references, synthetic examples and explicit uncertainty. Preserve TD-25's pattern-based scanner limitation (including documented Unicode cases), TD-29 multi-file transaction limit and TD-30 direct-writer boundary as separate debts. Review source changes and maintain a dated refresh note when a control later ships.

**Out of scope (do NOT build):**
- [ ] Approval channel/identity fields, signed receipts, trust-level policy, security suite implementation or new engine gate.
- [ ] Secrets scanner expansion, record-store redesign, migration of real task records, installed-skill replacement, release or security advisory.
- [ ] A claim that a local CLI command or signature key reachable by the agent proves an independent human action.

---

## 2. Edge Cases

| ID | Scenario | Expected Behavior |
|----|----------|-------------------|
| EC-1 | An unsent owner-review draft matches the spec/plan hash | The model identifies a source-authenticity failure despite valid artifact integrity and chronological state entries. |
| EC-2 | Owner directly approves an exact document through a channel whose provenance can be checked | The model distinguishes observed human source evidence from a free-text engine field and states the remaining limits. |
| EC-3 | An agent invokes the same approval CLI or can read the signer key | No A1/A2 human-authenticity claim is made solely from command name or signature shape. |
| EC-4 | User explicitly requests a workflow-stage override | Model records the actual request, skipped stages and limits; no skipped stage is marked completed or verified. |
| EC-5 | A known secret pattern is refused but an unknown format or Unicode edge case passes | State only pattern-based protection and the specific documented residual gap; do not claim every secret is caught. |
| EC-6 | The event log, receipt, dashboard or trust store is planned but absent in stable v1.0.1 | Classify as future mitigation, not a tested current prevention. |
| EC-7 | A task has locally edited records or an interrupted multi-file update | Distinguish detected inconsistency, recoverable backup and unresolved multi-file atomicity without conflating them. |
| EC-8 | A source or fixture is unavailable, private or cannot be independently reproduced | Mark evidence unavailable or qualified and do not convert absence of proof into a pass. |

---

## 3. Constraints (must NOT change)

- **Protected files / modules:** Approved task records/snapshots, published v1.0.1 release, installed stable skill, roadmap and risk decisions, private templates and real-project data remain unchanged.
- **Public contracts:** Current approval, preflight, hook, check and task-record behavior is described accurately, not changed. Separate current stable, development and proposed future states.
- **Allowed packages:** Existing local documentation and standard tools; no runtime package or external service required.
- **Architecture:** The deliverable is the Phase 2 `docs/security.md` threat model and bounded test-design appendix after normal approvals. It reuses the risk register, TD-19 analysis and existing engine architecture; it does not create another security subsystem.
- **Scope:** F2.6.1 document and its validation only. F2.3.1–F2.3.3 and F2.6.3 are separate tasks. Roadmap file changes remain outside ordinary task scope under PROJECT.md.
- **Proportional complexity and interaction impact (D-045):** Lead with the recommended controls and material residual risk; provide detailed threat tables on demand. Do not create mandatory user prompts or numeric security scores from the document alone.
- **If anything is unclear:** Record the unknown trust boundary or decision explicitly; do not invent a verified source or protection.

---

## 4. Acceptance Criteria

- **AC-1:** Given stable v1.0.1 and a named development snapshot, when the threat model is reviewed, then their controls, actors, assets, trust boundaries and source evidence are distinguishable from future plans.
- **AC-2:** Given S-01–S-12 and TD-19, when each row is inspected, then the abuse path, preconditions, control classification, residual gap and cited evidence are present without a universal prevention claim.
- **AC-3:** Given the original unauthorized UX-B incident and a valid replacement, when approval integrity is discussed, then the original remains unauthorized, hash/snapshot correctness is not equated with human authorization, and the replacement's bounded baseline result is not erased.
- **AC-4:** Given an explicit owner override and an AI-initiated bypass, when the model classifies them, then the first is transparent and recorded while skipped stages remain skipped, and the second is a violation; no fabricated approval appears.
- **AC-5:** Given the synthetic validation set, when a reviewer maps each scenario to actual current tests or future planned tests, then unavailable coverage and prevention-versus-detection limits are explicit and no live credential is used.
- **AC-6:** Given remedy options under F2.3.1–F2.3.3, when the recommendation is reviewed, then it preserves local-first use, cross-agent operation, privacy and recovery, and does not treat an agent-accessible A1 CLI or key as proof of human control.
- **AC-7:** Given final document and task records, when source-reference, risk-table, privacy and diff checks run, then claims are directly supported, current and proposed mechanisms are separated, no private material is exposed, and an independent read-only security review finds no unaddressed Important error.

**Done when:**
- [ ] All FR-1–FR-7 and EC-1–EC-8 are addressed with cited evidence and honest classifications.
- [ ] The document covers S-01–S-12 and TD-19 without changing accepted roadmap decisions or closed task records.
- [ ] Stable-versus-development versions, approval authenticity, user override and known scanner/persistence limits are explicit.
- [ ] Required documentation, privacy, record-consistency and independent security reviews pass on exact final bytes; code tests not run for a documentation-only change are labelled not applicable.
- [ ] No engine, installed skill, published release or production task record is changed.
