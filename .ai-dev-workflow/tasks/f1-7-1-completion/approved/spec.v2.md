# Feature Spec: F1.7.1 completion — verify AC-10 against the preserved baseline

---

## 1. Requirements

**Interaction and effort:** No product interaction changes. This is an evidence task: it adds no code, command, gate or record family.

**Goal (one sentence):**
Demonstrate, from the preserved records and fixtures, that the valid UX-A and replacement UX-B baselines meet roadmap criterion AC-10, so F1.7.1 can be judged on its own evidence.

**User story:**
As a product owner, I want to judge the baseline against its acceptance requirement without repeating valid measurements so that F1.7.2 and later usability work rest on a verified baseline.

**Functional requirements:**
- **FR-1:** Map every element of AC-10 (engine version, task context, measurement method, and a measured, estimated, assumed or unavailable label for each of interactions, commands, approvals, questions, time to first useful result and record overhead) to the preserved evidence for both UX-A and the replacement UX-B, naming the file and the label. A missing element is reported as unavailable with its reason, never invented.
- **FR-2:** Demonstrate reproducibility: verify that the 28-file replacement seed matches its recorded manifest hashes and seed commit, and that the fixture's tests pass in the preserved working tree. Also compare the UX-A fixture's portable files read-only with the hashes recorded in `seed-manifest.md` and `seed-provenance.md`, and report the unintended bytecode artifact (F-1), which cannot be rebuilt byte for byte, as an explicit limitation. Do not repeat any recorded measurement or modify either fixture.
- **FR-3:** Demonstrate representativeness within stated bounds: state what the controlled fixtures represent (a small fix and a standard feature with approvals) and what they do not (a full repository, a live backend, UI or device), with no improvement or productivity claim.
- **FR-4:** Preserve the parent task and its records unchanged, including the owner-Accepted historical findings F-1 and F-4, and record in this task how the replacement pair supersedes the original attempts for baseline use.
- **FR-5:** Obtain an independent review of the AC-10 mapping and the limitations before closure. The outcome follows the engine's allowed status; nothing is marked Completed because a limitation was previously accepted.

**Out of scope (do NOT build):**
- [ ] New measurements, new fixtures, changes to F1.7.1 evidence or approvals, F1.7.3 integration, TD-19 remedies, any usability target or improvement claim.

**Affected requirements:** AC-10 and the F1.7.1 row of PHASE_01.md; F1.7.2 uses this baseline as its dependency.

**Impact notes:** Only task records and evidence files are added under `.ai-dev-workflow/tasks/`; no source, test or golden file changes.

**Relevant questions:** Not applicable — the owner decision on fixture size is recorded as DEP-2 and no other question blocks this evidence task.

---

## 2. Edge Cases

| ID | Scenario | Expected Behavior |
|----|----------|-------------------|
| EC-1 | An AC-10 element has no measured value | It is labelled unavailable with the recorded reason. |
| EC-2 | A manifest hash of the replacement seed or a recorded hash of a UX-A portable file does not match | The task stops, reports the mismatch and does not claim reproducibility for that fixture. |
| EC-3 | The fixture tests fail or cannot run | The result is recorded as failed or blocked; the status is lowered accordingly. |
| EC-4 | The independent review finds an Important gap | It is fixed within this task or the status stays Partially Completed. |
| EC-5 | Python 3.9 or a live device is unavailable | The limitation is recorded; it is not claimed as passed. |

---

## 3. Constraints (must NOT change)

- **Protected files / modules:** The parent task `ux-baseline-f1-7-1`, its approvals, evidence and audit; all source code; the installed engine.
- **Public contracts:** Roadmap AC-10 wording and the approved F1.7.1 spec and plan.
- **Allowed packages:** None; no code is added.
- **Architecture:** Records and evidence only.
- **Scope:** Only the minimum work to judge AC-10 from existing evidence.
- **If anything is unclear:** Seek owner review; do not infer a pass.

---

## 4. Acceptance Criteria

- **AC-1:** Given the preserved evidence, when the AC-10 mapping is read, then every element is cited for UX-A and the replacement UX-B with its label or a stated unavailable reason.
- **AC-2:** Given the replacement seed and the UX-A fixture, when their recorded hashes are compared and the replacement tests are run, then all 28 replacement hashes match, the fixture tests pass, every UX-A portable file matches or its difference is reported, the bytecode artifact is stated as a limitation, and no measurement is repeated.
- **AC-3:** Given the representativeness statement, when it is read, then it names what the fixtures do and do not represent and makes no improvement claim.
- **AC-4:** Given the parent task, when this task closes, then its records are byte-identical to the preserved copy.
- **AC-5:** Given the independent review, when it finishes, then no Critical or Important finding is open and the report status equals the engine's allowed outcome.

**Done when:**
- [ ] AC-10 mapping, reproducibility check and representativeness statement are recorded as evidence
- [ ] Independent review is complete and the audit has no accepted Important or Critical deviation of its own
- [ ] Privacy scan passes and the parent task records are unchanged
