# Feature Spec: F2.3.1 — Approval Channel and Identity

---

## 1. Requirements

**Goal (one sentence):** Provide an interactive local CLI for reviewing an exact specification or plan before recording a decision, while making the channel and its operator-authenticity limits explicit.

**User story:** As an owner approving an engineering artifact, I want to see its version, full hash and changes before deciding so that I can authorize the exact document I reviewed and distinguish my action from an agent-recorded quote.

**Functional requirements:**
- **FR-1:** Add bounded `channel` and only the minimal optional identity/provenance fields needed to describe the observed interaction. Validate and privacy-limit those fields before persistence. Preserve A0 agent-recorded behavior and interpret legacy missing channels as A0 without rewriting history. Free-text identity, Git identity, timestamps and channel names are not independently verified human authorization.
- **FR-2:** Offer an A1 interactive local CLI review at the existing approval gate. Show task, document, version, complete SHA-256, current snapshot status, concise changes and a readable diff against the prior approved snapshot. If no earlier snapshot exists, say so and show the full document. Full changes must remain accessible; material risks cannot be hidden.
- **FR-3:** Require an affirmative, artifact-specific confirmation before A1 approval. Empty, cancelled, ambiguous or noninteractive input refuses. Do not hold a task lock while waiting for human interaction. After review, acquire the task lock and recheck document bytes, task state and existing readiness/stage/dependency gates before writing; refuse if the reviewed artifact or relevant state changed. Preserve the approved snapshot, spec-to-plan linkage and history.
- **FR-4:** Make A0 and A1 distinguishable in status, check and task history. Label A1 as an interactive CLI record with an **unverified operator**, not cryptographic or independent human-source proof. An agent with the same local permissions may invoke the CLI; a TTY, command name, environment variable or Git user cannot alone raise trust. No status or check output may imply that A1 authenticated a person.
- **FR-5:** Preserve existing approval, preflight, refresh, security and explicit owner-override semantics. A changed artifact invalidates prior approval. An unsent draft is not genuine owner authorization, but this feature cannot determine that solely from text or CLI interaction. Genuine owner-message provenance must still be checked at the existing review gate; the residual engine limitation remains TD-19. Skipped stages remain visibly skipped, and agents must not fabricate an approval or silently bypass a gate.
- **FR-6:** Keep the core agent-independent, local-first, standard-library-only and compatible with Python 3.9 and Linux/macOS/Windows. Render diffs safely and bound output. If adequate review cannot be shown because of unreadable, binary or unsafe content, refuse A1. Do not leak rejected secrets or private paths in metadata or diagnostics.
- **FR-7:** Test legacy A0, A1 review/cancellation, byte changes between display and confirmation and wrong task/document/stage using synthetic isolated fixtures. Include a synthetic unsent-draft attempt to **demonstrate the residual source-authenticity limitation**, not to claim automatic detection or refusal. Keep TD-19 unresolved.

**Out of scope (do NOT build):**
- Signed or hardware receipts (F2.3.2), minimum trust policy (F2.3.3), a new authentication service or a claim of verified human presence.
- Generic engineering-record approvals (F2.7.2), dashboard, global launcher, gate-table or event-log redesign.
- Historical approval rewriting, real-project migration, stable v1.0.1 replacement, release publication or broad secret-scanner changes.

---

## 2. Edge Cases

| ID | Scenario | Expected Behavior |
|----|----------|-------------------|
| EC-1 | Legacy approval lacks channel fields | Existing hash validity is preserved and reported as A0 without rewriting bytes. |
| EC-2 | First A1 approval has no prior snapshot | CLI says so, shows full artifact and exact hash, then asks for a specific decision. |
| EC-3 | Cancel, empty input or noninteractive terminal | No approval/snapshot is written; gate stays closed. |
| EC-4 | Artifact changes after display | Recompute hash, refuse and require fresh review. |
| EC-5 | Agent runs A1 command or supplies owner-like identity | No independently authenticated human claim; TD-19 remains open. |
| EC-6 | Prior snapshot is missing or corrupted | Existing integrity check refuses; no misleading diff or approval. |
| EC-7 | Unsent draft or copied approval text appears | It is not valid owner authorization; A1 alone cannot detect its source, so review/audit must verify provenance and report the residual TD-19 limit. |
| EC-8 | Wrong task/stage or plan tied to older spec | Existing gate refuses before writing new approval metadata. |
| EC-9 | Binary, control-heavy or excessive diff | Safe bounded rendering with explicit limits or refusal; never silent approval. |
| EC-10 | Owner explicitly overrides a stage | Actual instruction and skipped stages are recorded; skipped work is not reported as completed. |

---

## 3. Constraints (must NOT change)

- **Protected files / modules:** Installed v1.0.1 engine, published release, closed task evidence, historical approval snapshots and unrelated roadmap files.
- **Public contracts:** Existing `approve` API/CLI, snapshot/hash checks, spec-plan binding, preflight and stage gates remain compatible.
- **Allowed packages:** Python 3.9 standard library and existing test tools only; no mandatory network service.
- **Architecture:** A1 is a local front end over the existing approval engine, not a second store. Later receipts and trust policy are separate.
- **Security and evidence:** Preserve TD-25 checks and documented F-9 scanner limits. TD-19 remains open until a separately reviewed, genuinely independent authorization boundary exists.
- **Proportional complexity (D-045):** Concise decision context first, full details on demand, material risks and trust limits visible; no new mandatory prompt for A0 projects.
- **Scope:** Only approval-channel metadata, the A1 local review interaction, focused compatibility/security tests and necessary usage documentation. No other approval mechanism or roadmap feature is implemented.
- **If anything is unclear:** Raise a material trust or usability conflict for review instead of silently claiming stronger authorization.

---

## 4. Acceptance Criteria

- **AC-1:** Given legacy schema-1 approvals and A0 callers, when status, check and preflight run, then existing hash-bound behavior remains valid and the channel is labelled A0 without rewriting history.
- **AC-2:** Given a ready spec or plan at its actual gate, when A1 review starts, then exact task, document, version, full hash and prior-snapshot status are shown with a safe diff or first-version full review.
- **AC-3:** Given cancellation, noninteractive input, unsafe review content or an intervening artifact change, when A1 approval is attempted, then no approval is recorded and the gate stays closed with an actionable reason.
- **AC-4:** Given an affirmative artifact-specific A1 interaction, when approval is recorded, then the engine revalidates current bytes and gates and preserves exact snapshot, hash, spec-plan link and history.
- **AC-5:** Given an agent-callable CLI, free-text identity or synthetic unsent draft, when its record is evaluated, then status/check report only observed channel metadata, make no independent human-authenticity claim and leave TD-19 open; synthetic tests demonstrate rather than conceal the residual risk.
- **AC-6:** Given changed approved bytes or an explicit owner override, when the workflow resumes, then stale approval is invalid, skipped work stays labelled skipped and no fabricated pass or silent bypass appears.
- **AC-7:** Given final code on Python 3.9 and 3.13 across Ubuntu, macOS and Windows, when CLI/API, security, golden, privacy, Ruff and Mypy checks run, then exact results show no new regression and independent audit confirms truthful trust claims.

**Done when:**
- [ ] FR-1–FR-7 and EC-1–EC-10 have direct test or documented evidence.
- [ ] Legacy snapshot tests, A1 interaction/cancel/race tests, TD-25 security tests and golden behavior are checked on exact final source.
- [ ] Python 3.9/3.13 and supported-platform CI, Ruff, Mypy and privacy results are reported accurately.
- [ ] Independent audit confirms A1's source-authenticity limit and that historical approval evidence is unchanged.
- [ ] TD-19, F2.3.2 and F2.3.3 remain separate; stable release and real records remain untouched.
