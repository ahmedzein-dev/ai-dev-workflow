# Feature Spec: F1.7.1 — Reproducible UX-A and UX-B baseline

---

## 1. Requirements

**Goal (one sentence):**
Establish a reproducible reference for the effort and observable outcomes of a small fix and a standard feature managed by stable AIDevWorkflow.

**User story:**
As a workflow maintainer, I want to reconstruct how the stable workflow behaved on UX-A and UX-B so that later usability evaluations have a documented baseline.

**Functional requirements:**
- **FR-1:** Pin the installed managing engine to AIDevWorkflow `1.0.1`, release commit `6a7cba0da146421e51988edf386fbfb3adda5f20`, baseline source commit `060b54b6769509350a801bd9aa8434362b600c00`, and project spec template SHA256 `574d3677a6a4f773352e6ffadf959e794bd9c985e25dea0556c53f37b5296ffc`. Record the tag, installed-file, source and template verification in the baseline report. Use the verified installed stable engine for all baseline workflow commands.
- **FR-2:** Use reliable existing task evidence and one representative fresh run each for UX-A (small fix, Scenario F profile) and UX-B (standard feature, Scenario A profile). Use historical records such as TD-25 for recorded workflow events and saved-favorites for standard-feature context, subject to field-level provenance. Document why each fresh fixture is representative, its starting state, prompt, expected outcome, actual outcome, engine version, agent/model and environment where available, and the evidence needed to repeat the run. Record deviations, approval gates and check outcomes. Keep historical context distinct from fresh-run results.
- **FR-3:** Apply the measurement method below to interactions, commands, approvals, questions, time to first useful result and record overhead. Attach a value, evidence label and source or reason to each field for both scenarios. Publish a reproducible baseline report with the evidence references and limitations.

  Measurement method for FR-3:
  - **Interactions:** Count user turns and assistant turns separately from task invocation through closure or the recorded stop. Exclude tool-only events. Identify approval and clarification turns within the same totals.
  - **Commands:** Count executed stable workflow CLI invocations, including failures and retries, separately from other task commands. Use one row per invocation, with purpose and outcome. For historical evidence, distinguish recorded events from complete command totals.
  - **Approvals:** Count successful recorded approvals per gate, including re-approvals. Track requests and approval responses in the interaction record, including a pending request if a run stops there. Tie each recorded approval to its artifact version and hash.
  - **Questions:** Count distinct questions directed to the user, including each question in a grouped turn. Identify repeated or derivable questions using the evidence available when they were asked. Track approval requests separately.
  - **Time to first useful result:** Use elapsed wall time from recorded task invocation to the first user-visible artifact or finding that advances the fixture's goal. Define the minimum qualifying result for each fixture before starting. Cite the timestamped invocation and delivery and state that elapsed time includes waiting. Record a run with no observed qualifying result as unavailable.
  - **Record overhead:** Count task-record files and their bytes at the run endpoint, including snapshots and state. State whether generated or unchanged scaffolding is included. Report words in Markdown records using a whitespace token count and list any per-task setup steps separately.
  - **Evidence labels:** Measured means directly observable or reproducibly counted from evidence with stated coverage. Estimated requires a documented derivation and uncertainty. Assumed identifies an input or interpretation without direct evidence. Unavailable requires the reason and the missing evidence. Record a zero only when the source covers the full interval and confirms zero for that field.

**Out of scope (do NOT build):**
- F1.7.2 workflow output changes, F1.7.3 complexity review, template or usability register changes, and F1.7.4 desk study.
- Usability targets, performance comparisons, and improvement claims.
- Source, template, configuration or installed engine changes; baseline runs observe these pinned inputs without modifying them.

---

## 2. Edge Cases

| ID | Scenario | Expected Behavior |
|----|----------|-------------------|
| EC-1 | The manager, release, source or template fails its pin check | Stop the affected run, record the discrepancy, and withhold its result from the baseline. |
| EC-2 | A historical log is partial or the managing version is unclear or mixed | Cite the record and its limits. Keep directly observed fields as historical evidence and mark unsupported totals or timings unavailable. |
| EC-3 | A fresh run is interrupted, a command fails, or a required approval is missing | Preserve the attempt and its endpoint, count observed events, record the actual gate or failure, and report incomplete evidence if the representative run cannot finish. |
| EC-4 | A timestamp or qualifying first result is missing | Record unavailable with the missing evidence. Use an estimate only when a documented proxy supports it. |
| EC-5 | A command or interaction is retried or an event appears in multiple sources | Count each actual attempt once. Correlate overlapping records before aggregating and disclose unresolved ambiguity. |
| EC-6 | F1.7.3 material or newer workflow behavior enters a run | Withhold the affected result and preserve the reason. A replacement must use the pinned setup and its own evidence log. |

---

## 3. Constraints (must NOT change)

- **Protected files / modules:** Source, roadmap, project template and rules, workflow config, historical records, and installed skill files. Baseline work may add new task evidence and isolated fixture records after the ordinary approvals and preflight; it must preserve the pinned inputs.
- **Public contracts:** Stable CLI commands, approval gates, task record schema and verification semantics.
- **Allowed packages:** Installed AIDevWorkflow v1.0.1 and existing local tools. No new packages without approval.
- **Architecture:** Use the installed stable manager and its existing task records, with a baseline report that references the evidence. The project template's application-layer guidance has no applicable code in an evidence study.
- **Scope:** F1.7.1 baseline evidence only. Fresh runs must isolate their inputs and outputs from F1.7.3 and preserve stable workflow behavior. Exclude `docs/roadmap/` per project policy. Baseline execution follows the ordinary approvals and preflight.
- **If anything is unclear:** stop and ask. Do not guess.

---

## 4. Acceptance Criteria

- **AC-1:** Given the pinned setup, when the report's input verification is repeated, then the local release tag resolves to the pinned commit, installed files match the tagged skill, and the source revision and template hash match FR-1.
- **AC-2:** Given the UX-A and UX-B records, when a reviewer traces the evidence, then each scenario identifies one representative fresh stable-engine run with fixture provenance, reproducibility details and actual gates and outcomes, alongside traceable historical context. Incomplete or contaminated runs are called out and cannot satisfy this criterion.
- **AC-3:** Given the baseline report, when a reviewer recomputes recorded values using the cited evidence and metric definitions, then each of the six metric groups per scenario has a value and justified evidence label or an unavailable reason, all limitations are visible, and the report contains neither targets nor improvement claims.

**Done when:**
- [ ] All requirements are verified against the cited run and historical evidence.
- [ ] All edge cases are verified through evidence review or documented inspection of the measurement method.
- [ ] Required project tests and privacy scan pass for the eventual task closure.
- [ ] Pin verification and metric recount checks pass for the recorded baseline evidence.
