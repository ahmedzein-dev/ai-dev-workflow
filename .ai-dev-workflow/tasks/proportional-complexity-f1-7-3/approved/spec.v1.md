# Feature Spec: F1.7.3 — Proportional complexity review and usability register

---

## 1. Requirements

**Goal (one sentence):**
Feature owners can document interaction impact in proportion to the change, and phase reviewers can use applicable UX evidence and the usability register to identify regressions.

**User story:**
As a feature owner, I want the spec template to ask for only the interaction analysis my change warrants so that the reviewer can assess user effort without adding paperwork to routine work.

**Functional requirements:**
- **FR-1:** The configured feature-spec template asks authors of feature specs started after rollout to state whether user-visible interaction or effort changes. When interaction is unchanged and no deeper evaluation is warranted, one concise statement suffices. For a small change, give a brief justification and relevant simpler alternatives. For a significant interaction or architectural change, evaluate more deeply when warranted, using the relevant factors from PRODUCT_EXPERIENCE §5: affected users and scenarios, defaults, alternatives, overlap and costs. The feature owner records the assessment and the reviewer checks it. Use qualitative judgment without a numerical quota or a mandatory checklist for trivial work.
- **FR-2:** Define how the existing phase-review process will rerun applicable UX scenarios at their roadmap timing and record outcome quality, user effort, evidence and limitations. Compare against the baseline where available and applicable. Label missing essential evidence as insufficient or blocked and identify unavailable scenarios without claiming a pass. Include open usability register entries and follow-ups for the product owner's phase decision. Verify this recording method with a clearly labelled test-only example; actual phase reviews and owner decisions occur at their approved gates.
- **FR-3:** Use the existing usability register in PRODUCT_EXPERIENCE §10 for evidenced usability problems and complexity regressions. Use its UXR identifier, problem, evidence, severity, status and follow-up fields. Cite measured evidence, a named real-task observation or the user's report. Record the materiality rationale against affected tasks, effort, outcome quality and risk. An open blocker stops release until corrected or explicitly accepted by the product owner with recorded rationale, risks and follow-up. Mandatory security, approvals and verification continue to apply.

**Out of scope (do NOT build):**
- F1.7.1 baseline execution, F1.7.2 output changes, F1.7.4 desk study and later evaluation tooling.
- New commands, gates, numerical scores, a second register, retroactive changes to existing specs or approvals, and changes to release automation.

---

## 2. Edge Cases

| ID | Scenario | Expected Behavior |
|----|----------|-------------------|
| EC-1 | A routine feature leaves interaction unchanged | One concise statement completes the interaction assessment. |
| EC-2 | A significant internal architectural change leaves interaction unchanged | State that interaction is unchanged and evaluate the architecture more deeply where warranted by its consequences. |
| EC-3 | A phase has no open usability entries or a scheduled scenario is unavailable | Record that there are no open entries where applicable. Identify unavailable evidence and its impact on the review, with essential gaps marked insufficient or blocked. |
| EC-4 | An open usability blocker remains at release | Hold release until correction or a recorded owner acceptance. Mandatory guarantees still apply. |
| EC-5 | The F1.7.1 baseline has yet to be captured | After normal approvals, candidate template and review-guidance changes may be implemented and verified only in the isolated F1.7.3 clone. Keep F1.7.1 measurement inputs intact; do not integrate, roll out or close F1.7.3 until baseline capture, preservation and verification are evidenced. |

---

## 3. Constraints (must NOT change)

- **Protected files / modules:** Preserve approved task records, the installed stable engine and F1.7.1 measurement inputs. Approved candidate changes may be made and tested in the isolated F1.7.3 clone. Before integration, rollout or closure, verify that F1.7.1 captured and preserved reproducible UX-A and UX-B runs with the pinned stable engine, pre-change template and configuration, scenario context, measurement method and evidence labels.
- **Public contracts:** Preserve engine interfaces, existing task records, explicit hash-bound approvals, mandatory security protections and verification.
- **Allowed packages:** No new packages are needed.
- **Architecture:** Reuse the template selection and validation flow in `aidw/api.py` and `aidw/core/spec.py` under the repository's skill scripts, the existing phase review in PROGRESS.md and the register in PRODUCT_EXPERIENCE §10. This is a template and review-process change.
- **Scope:** Apply the template guidance prospectively. Follow the standing PROJECT.md rule for roadmap records through the existing phase-review process.
- **If anything is unclear:** Escalate material decisions to the product owner and record the decision before relying on it.

---

## 4. Acceptance Criteria

- **AC-1:** Given feature specs started after rollout, when the reviewer examines examples with unchanged interaction, a small change and a significant change, then one statement suffices for the routine unchanged case, the small change has a brief justification and relevant alternatives, and significant changes receive deeper evaluation where warranted. The guidance imposes no numerical quota or trivial-work checklist.
- **AC-2:** Given a clearly labelled test-only phase-review example and register snapshot, when the recording method is applied, then it captures applicable outcome and effort evidence, limitations, and open entries and follow-ups or their absence; missing essential evidence is marked insufficient or blocked. The example is not reported as an actual phase review or owner decision.
- **AC-3:** Given an evidenced material regression, when the reviewer records it and the owner considers release, then the register contains its evidence, rationale, status and follow-up, and release is held while the blocker remains open unless the owner records acceptance with rationale, risks and follow-up. Security, approval and verification guarantees still apply.
- **AC-4:** Given F1.7.1 is measuring the existing workflow, when an approved F1.7.3 candidate is implemented and verified, then its changes stay in the isolated clone and leave the pinned baseline inputs and pre-existing specs and approvals intact. Before integration, rollout or closure, the reviewer cites verified baseline evidence captured before any change to those inputs; without it, the candidate remains isolated and completion is blocked.

**Done when:**
- [ ] Review the updated template with representative cases for the three assessment depths.
- [ ] Review a labelled test-only phase-review example and register snapshot for evidence, limitations, open entries and blocker disposition; leave the actual phase gate to its scheduled owner review.
- [ ] Verify baseline provenance and that existing task records and approvals remain intact; keep the candidate isolated until the baseline is captured, preserved and verified before integration, rollout or closure.
- [ ] Pass the configured `unit` and `privacy` checks (unit, scenario and documentation tests, and pre-publish privacy scan).
