# Feature Spec: F3.4.1 — Practical Depth and Generic Profile Evaluation

## 1. Requirements

**Goal (one sentence):** Evaluate whether a small fix stays proportionate and an unknown domain receives useful generic guidance.

**User story:** As an engineering owner, I want to observe the real workflow on two controlled fixtures so that I can decide whether the release is ready for supervised adoption.

**Functional requirements:**
- **FR-1:** Run Scenario F on a disposable installed-skill candidate using a small reversible bug fix comparable to valid UX-A. Record the proposed and resolved depth and reason. L0 or L1 remains proportionate, and the Quick path resolves to L0. The user sees no unnecessary HLD or ADR requirements. Verify the actual fix, both approval gates and required checks.
- **FR-2:** Run Scenario I on a disposable repository with no matching domain specialist. Observe the effective generic recommendation, why it was proposed, and its verified source and digest. Confirm the selected profile explicitly for the run and capture which guidance helped discovery or verification. Observe that preview changes no selection.
- **FR-3:** Compare the Scenario F outcome and observable user effort with the accepted F1.7.1 UX-A evidence. Measure user-visible interactions, genuine approvals, clarifying questions, useful outputs, first useful result and record overhead where comparable. Record scope, unavailable observations and confounds. Log confirmed complexity regressions in the existing usability register.

**Out of scope (do NOT build):** Production deployment, permanent installation changes, broad evaluation infrastructure, usability claims without measured evidence, and reuse of the unauthorized original UX-B run as qualifying evidence.

## 2. Edge Cases

| ID | Scenario | Expected Behavior |
|---|---|---|
| EC-1 | Runner or agent logs lack comparable interaction counts | Mark the affected observation unavailable and state why. Keep directly observed outcomes and gate results. |
| EC-2 | Unknown domain offers no safe valid generic profile | Report the blocked recommendation and its evidence. Keep selection unchanged. |
| EC-3 | The small fix requires an unexpected artifact or extra interaction | Record the step and its cause. Distinguish justified engineering work from confirmed complexity regression. |

## 3. Constraints (must NOT change)

- **Protected files / modules:** Accepted baseline evidence, historical approvals, published release and the managing installation.
- **Public contracts:** Preserve explicit task approvals, profile confirmation, minimum-depth checks, verification and privacy.
- **Allowed packages:** Existing fixture and verification tooling.
- **Architecture:** Use the existing Scenario F and I definitions in `docs/roadmap/phases/PHASE_03.md` and the disposable installer approach in `tests/test_generic_profile.py`.
- **Scope:** Two controlled fixtures with reproducible evidence and the existing usability register.
- **If anything is unclear:** Report noncomparable metrics or require owner review for changes to the approved baseline interpretation.

## 4. Acceptance Criteria

- **AC-1:** Given the small-fix fixture, when using the verified candidate, then the workflow recommends proportionate depth, verifies the actual fix and retains both explicit approvals and required checks.
- **AC-2:** Given an unknown-domain fixture, when reviewing profiles, then the workflow presents appropriate generic guidance with its source, requires explicit confirmation and exposes what engineering output used the guidance.
- **AC-3:** Given results and the accepted bounded baseline, when comparing them, then each measurement states collection scope and evidence, confirmed complexity regressions are recorded and any claim of improvement cites comparable observations.

**Done when:**
- [ ] Record both scenario outcomes, immutable candidate and fixture IDs, approval/gate evidence, bounded baseline comparison and independent review.
