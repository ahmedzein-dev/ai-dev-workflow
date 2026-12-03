# Implementation Plan: F1.7.3 — Proportional complexity review and usability register

> Approved spec v1 · 4f15a358  
> Frozen once approved. Record progress with `workflow.py step`.

## 1. Goal

Give feature authors proportionate interaction-impact guidance and give phase reviewers a repeatable way to review UX evidence and the existing usability register. Preserve the independent F1.7.1 baseline and use it to control integration, rollout and closure.

## 2. Current Behavior

`.ai-dev-workflow/config.json` selects `.ai-dev-workflow/templates/spec-kit.md` and its companion rules. `skills/ai-dev-workflow/scripts/aidw/api.py` copies the configured template at task creation and records its hash. `skills/ai-dev-workflow/scripts/aidw/core/spec.py` validates against the currently configured template and rules. Adding a parsed heading or field label can therefore affect in-flight specs.

`docs/roadmap/phases/PHASE_01.md` AC-12 ties the feature-spec assessment to the existing owner-reviewed phase completion in `docs/roadmap/PROGRESS.md`. `docs/roadmap/PRODUCT_EXPERIENCE.md` §§1, 5–7 and 10 define ownership, assessment depth, evidence and scenario timing, and the usability register. The installed stable engine's `workflow.py` reads dependency classifications from task records and computes the allowed closure outcomes.

## 3. Proposed Solution

Add a short author prompt as plain prose under the existing Requirements section in `.ai-dev-workflow/templates/spec-kit.md`. Ask the feature owner to state whether user-visible interaction or effort changes. For routine unchanged interaction, one concise statement suffices. For a small change, ask for brief justification and relevant simpler alternatives. For significant interaction or architecture changes, ask for deeper evaluation where warranted, drawing on affected users and scenarios, defaults, alternatives, overlap and costs. The reviewer checks the assessment at the depth warranted by the change.

Add durable maintainer guidance to `docs/usage.md` for use at the scheduled phase gates. The phase reviewer reruns applicable scenarios at the timing in PRODUCT_EXPERIENCE §7 and records scenario applicability, outcome quality, user effort, evidence references and labels, and limitations. Compare against an available, applicable baseline and describe comparability limits. Identify unavailable scenarios and mark essential evidence gaps insufficient or blocked. Record open register entries and follow-ups, or explicitly record their absence. The product owner uses that evidence for the phase decision recorded through the existing PROGRESS.md process.

The guidance directs reviewers to the existing PRODUCT_EXPERIENCE §10 register for real findings. Use its UXR identifier, problem, evidence, severity, status and follow-up. Cite measured evidence, a named real-task observation or a user's report. Explain materiality in terms of affected tasks, effort, outcome quality and risk. Hold release on an open blocker until correction or explicit product-owner acceptance with recorded rationale, risks and follow-up. Mandatory security, approvals and verification still apply.

## 4. Affected Areas

- `.ai-dev-workflow/templates/spec-kit.md` receives the prospective author prompt. Keep its parsed headings, labels, placeholders and validation rules compatible with existing specs.
- `docs/usage.md` receives the standing phase-review and register guidance, pointing maintainers to the scheduled gates and the existing records.
- `.ai-dev-workflow/tasks/proportional-complexity-f1-7-3/verification.md` holds the clearly labelled **Test-only phase-review example** and illustrative register snapshot alongside the acceptance evidence. Existing task records carry verified baseline provenance and the completion decision when available.
- `docs/roadmap/` contains project-management records outside task scope under `.ai-dev-workflow/PROJECT.md`. Any later authorized roadmap update follows the existing project procedure alongside the task. Record each affected repo-relative roadmap file through the installed workflow's `scope --exclude` with reason `standing rule in PROJECT.md` and confirm its exclusion in scope review. Actual phase results and owner decisions belong in PROGRESS.md at the approved gate. Real usability entries belong in PRODUCT_EXPERIENCE §10 through that same out-of-task procedure.

## 5. Implementation Steps

- **S1:** After hash-bound plan approval and successful installed-engine preflight, confirm the candidate workspace is the isolated F1.7.3 clone. Confirm the independent baseline owner controls the pinned F1.7.1 inputs, and review the initial scope and approval hashes. Keep the managing installation and the baseline's clone, engine, pre-change template, configuration and scenario inputs isolated from candidate edits and checks (FR-1 through FR-3, EC-5).
- **S2:** Add the prospective prose prompt in the configured spec-kit template. Exercise the current creation and validation flow using disposable fixtures within the isolated clone. Check compatibility with pre-existing specs and preserve existing records and snapshots (FR-1, EC-1, EC-2, EC-5).
- **S3:** Add the maintainer guidance in docs/usage.md. Exercise the recording method in the task's verification record using a labelled test-only example and register snapshot, covering unavailable evidence, open entries or their absence, and blocker disposition. Keep actual phase results and product-owner decisions for their scheduled gates (FR-2, FR-3, EC-3, EC-4, EC-5).

Use normal step tracking for S1–S3. Run candidate verification and audit in the isolated clone even while DEP-3 is pending. Apply the evidence hold in §9 before integration, rollout or any closure.

## 6. Important Technical Decisions

- Use plain prose inside the existing template structure so new specs receive the prompt without a new required field on in-flight specs. Apply the guidance to feature specs started after rollout. Preserve current rules, existing task records and approved snapshots.
- Use the operational guide in docs/usage.md for the method, the existing PROGRESS.md process for actual phase decisions, and PRODUCT_EXPERIENCE §10 for real entries. Keep the exercise in the task verification record with synthetic data and an explicit test-only label.
- Use qualitative reviewer judgment and the existing dependency and approval machinery. The change is limited to guidance and evidence. Engine interfaces, commands, gates, numeric scoring and quotas, release automation and register ownership stay as defined in the approved spec and existing process.

## 7. Edge Cases

- **EC-1:** A routine feature with unchanged interaction completes the assessment in one sentence.
- **EC-2:** A significant internal architecture change can state unchanged interaction and still warrant deeper analysis of its consequences.
- **EC-3:** Record an empty open-entry list explicitly. Record an unavailable scenario and why it is unavailable, and mark essential gaps insufficient or blocked.
- **EC-4:** Hold release on an open blocker. Record any owner acceptance with rationale, risks and follow-up, with mandatory guarantees still enforced.
- **EC-5:** Pending, incomplete or unverifiable baseline evidence keeps DEP-3 Blocking at completion. Candidate implementation and verification can proceed after normal approvals inside the isolated clone while the integration, rollout and closure hold remains in effect.

## 8. Testing Plan

- **AC-1, EC-1, EC-2:** In disposable fixtures within the isolated clone, exercise the configured template and normal spec validation with routine unchanged interaction, a small change and significant change. Include a significant internal architectural change with unchanged interaction. Have the reviewer check proportionality and relevant alternatives, and confirm a representative pre-existing spec retains its validation behavior. Record the comparison in verification.md.
- **AC-2, EC-3:** Review the labelled test-only phase-review example for scheduled applicability, outcome quality, user effort, source and limitations, comparable baseline reference where applicable, an unavailable scenario with an essential gap, and open entries and follow-up or explicit absence. Mark synthetic evidence and any simulated disposition clearly.
- **AC-3, EC-4:** In the test-only snapshot, exercise all register fields and the materiality rationale for a blocker. Walk through the release hold, correction and explicit owner-acceptance paths, including mandatory guarantees. Cite the exercise as verification of the procedure.
- **AC-4, EC-5:** Compare candidate scope and hashes against the starting records, confirm existing specs and approval snapshots retain their hashes, and verify separation from the independent baseline inputs using the baseline owner's pin references. Record candidate isolation evidence promptly. Keep the baseline-dependent acceptance and Done-when evidence Blocked until the reviewer verifies the preserved baseline and cites it in the task records as described in §9.
- Run the configured `unit` and `privacy` checks via the installed workflow on the candidate, with fresh evidence for the reviewed source fingerprint. Record AC, EC and Done-when results in verification.md. Review the scope and evidence in audit.md and reflect any outstanding dependency in report.md.

## 9. Risks and Dependencies

DEP-1 supplies approved product scope and DEP-2 supplies the configured spec-kit and existing phase-review process. DEP-4 is inapplicable. The roadmap dependency on F1.0.5 stands. DEP-3 remains Blocking at completion until the following evidence review is complete.

- The F1.7.1 baseline owner supplies durable references to the captured and preserved UX-A and UX-B runs, including the pinned stable engine, the pre-change template and configuration, scenario and task context, measurement method, source evidence and measured, estimated, assumed or unavailable labels. The reviewer confirms the provenance and reproducibility of both runs, checks that capture preceded any change to those pinned inputs, and confirms preservation independently of the candidate clone.
- Once verified, cite the baseline references and reviewer findings in verification.md for AC-4, EC-5 and the relevant Done-when item, and in audit.md and report.md as applicable. Update the existing DEP-3 row in dependencies.md from Blocking to Verified with the durable evidence reference using the normal task-record procedure. Recheck the official outcome and verify all other approvals, evidence and check freshness before relying on it. If evidence is missing or fails review, keep the dependency Blocking and record the gap in the existing task records.
- The installed engine has no integration gate. Its completion dependency limits the allowed outcome and can still permit a closure such as Partially Completed or Blocked. F1.7.3 policy requires the controlled integrator to review the cited evidence, confirm the Verified dependency and record the integration decision against the reviewed candidate in the existing task records before any authorized merge or rollout. The task owner also holds every closure outcome until that evidence is verified. Candidate tests passing or an engine-permitted outcome alone cannot release the hold.

## 10. Expected Result

After the baseline hold is cleared and rollout is authorized, new feature specs carry a proportionate interaction-impact assessment. Phase reviewers have standing instructions for collecting and interpreting applicable UX evidence and bringing the existing register to the product owner. The test-only exercise establishes that the recording method works, and the task records retain provenance for the independently preserved baseline.
