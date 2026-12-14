# Feature Spec: Recovery Bundle 1 baseline CI and item validation

## 1. Requirements

**Interaction and effort:** No routine user interaction. Baseline CI reports task record errors and ambiguity in one run. ID validation shows the corrected form when a required declaration would otherwise be missed.

**Affected requirements:** F2.2.2 and TD-42, plus isolated F2.6.3 TD-40. Preserve the other F2.6.3 commitments and the F2.5.3 ownership boundary.

**Impact notes:** One read-only CI recipe and a checked-in verifier. One bounded change to spec and plan ID validation with focused regressions. No task schema or public CLI help change.

**Relevant questions:** What source and base revisions were compared, what records diverged, which obligations are missing in the proposed result, and whether a malformed ID is a declaration or a mention.

**Applicable NFRs:** Read-only Git object access, least-privilege CI with no secrets, bounded data processing, Python 3.9+, and privacy-safe diagnostics. Existing engine results retain their meaning.

**Failure cases:** Missing or ambiguous merge base, changed inputs, malformed or missing state or snapshots, competing approval versions, discarded append entries, conflicting evidence generation, or malformed required ID declarations all produce actionable results. A comparison error fails CI. Ordinary prose about IDs is advisory only.

**Goal (one sentence):** Validate task records and parallel branch provenance in baseline CI, and prevent required specification or plan items from disappearing because of a malformed identifier.

**User story:** As a developer integrating parallel work, I want to detect lost approvals, evidence and malformed required item IDs so that integration cannot silently discard work.

**Functional requirements:**
- **FR-1:** A read-only GitHub Actions recipe validates the exact candidate with the existing `check` and `outcome` commands. Inconsistent records or a closed status above the engine cap fail. Honest in-progress or blocked work remains representable. CI binds the base, head and candidate to the event and checks the resulting commit.
- **FR-2:** TD-42 finds the merge base and compares tracked task records from both branches and the candidate. Report changed sections by task, side and digest. Detect lost versions and snapshots, changed payloads under the same approval version, dropped history, decision, checkpoint or check-result entries and approval-pair or generation conflicts. Confirm retained evidence against each source context and revalidate the final record through the engine. Never write, merge or bless ambiguous task records.
- **FR-3:** Reject malformed item-like IDs in actual required declarations, including a plan step such as S3b and a declared acceptance ID such as AC-1a. Emit an advisory for ambiguous mentions in prose, preserving currently accepted identifier forms and ignoring non-content examples such as fenced code.
- **FR-4:** CI and focused fixtures cover clean and one-sided changes, divergent and ambiguous changes and the read-only property. Diagnostics identify the next action without printing record values. Preserve existing CLI output contracts, approval and evidence behavior.

**Out of scope (do NOT build):**
- Automatic task-state merge, protected signature verification, shared engine gates or state updates, product UX implementation, and release.

## 2. Edge Cases

| ID | Scenario | Expected Behavior |
|---|---|---|
| EC-1 | One branch carries the old version and the other adds an approval | Accept only a candidate retaining the newer approval, snapshot and required provenance. |
| EC-2 | Both branches claim one document version with different hashes or different evidence contexts | Refuse with task, section, digests and reconciliation guidance. |
| EC-3 | A candidate omits an append entry or corrupts an approved snapshot | Refuse and name the missing category and its digest. |
| EC-4 | An input commit or comparison ancestor is missing or ambiguous | Fail before treating the records as checked. |
| EC-5 | An unsupported ID is a required item declaration, a prose mention or a fenced example | Declaration blocks with guidance, prose is advisory, and fenced examples are ignored. |
| EC-6 | Open work has a lower outcome cap or a closed record exceeds it | Report open progress honestly and refuse the inconsistent close. |

## 3. Constraints (must NOT change)

- **Protected files / modules:** Existing shared API, commands, state store, gates, evidence, outcome and environment implementations, existing workflows, other worktrees and installed engine.
- **Public contracts:** Existing CLI flags, formats, task schema and approval and freshness semantics.
- **Allowed packages:** Python 3.9+ standard library and Git. GitHub Actions dependencies pinned to reviewed full commits.
- **Architecture:** CI-only divergence detection uses Git object inputs and the existing workflow checks. Declaration checks build on the parser and spec check in skills/ai-dev-workflow/scripts/aidw/core/spec.py.
- **Scope:** F2.2.2 with TD-42 and isolated TD-40 only. Read-only CI and fixture regressions.
- **If anything is unclear:** Keep ambiguous provenance fail-closed and raise material decisions.

## 4. Acceptance Criteria

- **AC-1:** Given open and closed task records, when baseline CI checks the selected candidate, then the honest open state is reported and invalid closed records are refused.
- **AC-2:** Given branches with one-sided, disjoint or conflicting changes, when TD-42 validates the candidate, then the retained record passes only with complete provenance and every conflict or omission is refused with digest-only guidance.
- **AC-3:** Given malformed required declarations and ambiguous prose, when the spec and plan checks run, then declarations block and prose findings are advisory.
- **AC-4:** Given the existing command interface and EC-1 through EC-6 fixtures, when the targeted tests run, then all results match their expected outcomes, tracked state is unchanged and existing CLI contracts pass.

**Done when:**
- [ ] All acceptance items have evidence from the named CI provenance and declaration regression tests.
- [ ] Required unit and privacy checks, lint, typing and cross-platform CI pass on the reviewed candidate.
- [ ] Independent review verifies privacy, compatibility, provenance and the F2.5.3 boundary.
