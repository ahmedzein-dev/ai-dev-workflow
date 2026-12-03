# Feature Spec: F2.1.1 — Declarative Gate Table

---

## 1. Requirements

**Goal (one sentence):** Make the current feature workflow's stage order and entry requirements declarative so later modes can be added without changing today's observable behavior.

**User story:** As an engineer using AIDevWorkflow, I want the feature gates to be understandable and testable as data so that future workflows can reuse them while preserving today's approvals, checks and refusals.

**Functional requirements:**
- **FR-1:** Define an explicit, ordered table for the current `feature` lifecycle, including stage names, allowed forward transitions and the entry checks currently applied by `forward_problems`. The table is the single authoritative description for this mode. It may reference named, narrow predicates for state-dependent checks; it must not store executable expressions or accept repository-authored code.
- **FR-2:** Preserve the complete current feature-stage set and transition policy: DISCOVERY, DEPENDENCIES, SPECIFICATION, SPEC_APPROVAL, PLANNING, PLAN_APPROVAL, IMPLEMENTATION, TESTING, FIXING, AUDIT and FINAL_REPORT. Preserve backward moves with reason, early final report with reason, TESTING-to-AUDIT and FIXING behavior, and the special approval-only transitions to PLANNING and IMPLEMENTATION.
- **FR-3:** Evaluate entry predicates in the same order and with the same conditions and reported problems as the present feature behavior, including discovery, classified dependencies, spec/plan checks and judgments, approval snapshot/hash validity, completed plan steps, fresh checks, verification matrix and audit findings.
- **FR-4:** Existing task types and schema-1 records must continue to use the feature lifecycle without rewriting or migrating historical state. No required new field may break existing task records. Invalid or unknown future modes must fail clearly rather than silently falling back to a weaker policy.
- **FR-5:** Preserve public CLI/API outputs and gate effects covered by existing scenarios and golden files, including the refusal text and order where those are pinned. Keep existing approval, preflight, pause/resume, hook, task-lock and close/outcome semantics. Agent-initiated bypass and fabricated approvals remain prohibited; explicit owner overrides must remain acknowledged and recorded under existing rules, with skipped stages never presented as completed.
- **FR-6:** Keep the declarative policy local, deterministic and compatible with Python 3.9 and supported operating systems. Tests must compare existing behavior against the table-driven implementation across success and refusal paths, rather than merely asserting table contents.

**Out of scope (do NOT build):**
- Future `full`, `decision`, `system-design`, `architecture-review`, `business-discovery` and `fde` modes, or a new depth system.
- F2.1.2 event system, F2.3.x human-authorization channel/receipts, engineering records, schema migration or a general plugin/policy language.
- Relaxing approvals, freshness, security checks or hooks; changing stable v1.0.1 installations or real task records.

---

## 2. Edge Cases

| ID | Scenario | Expected Behavior |
|----|----------|-------------------|
| EC-1 | Legacy schema-1 task with a supported preexisting type and no mode field | It uses the feature table and retains its original state and stage history. |
| EC-2 | Unknown mode or stage supplied at the API/CLI boundary | The engine refuses with a clear error and makes no stage/state change. |
| EC-3 | A user asks to move directly into PLANNING or IMPLEMENTATION without the matching approved artifact | The existing approval-only gate refuses; a table entry cannot bypass it. |
| EC-4 | Current spec or plan differs from its approved snapshot, or a required check is stale | The same refusal and review/remediation path applies. |
| EC-5 | Backward transition, early report, TESTING-to-AUDIT, or FIXING with/without a reason | The existing exceptions and reason requirements remain exactly as tested. |
| EC-6 | An active workflow receives an invalid hook session or synthetic secret-like identity | The TD-25 protection still fails closed without recording rejected values. |
| EC-7 | Multiple entry problems exist simultaneously | All applicable problems are returned in the same stable order as the current engine. |
| EC-8 | A deliberate owner override under an existing supported mechanism | It is acknowledged and recorded; omitted work is not reported as passed or verified. |

---

## 3. Constraints (must NOT change)

- **Protected files / modules:** Existing approval snapshots, historical task records, installed stable v1.0.1 engine, published releases and completed TD-25 evidence.
- **Public contracts:** Current `workflow.py` commands, `aidw.api` behavior, schema-1 task records, feature-stage outcomes, approval hash checks and golden output.
- **Allowed packages:** Python 3.9 standard library and existing test/development tools; no new mandatory runtime dependency.
- **Architecture:** Keep one feature policy definition in the core gate module or a narrow adjacent module. Predicates may call existing checks and storage APIs; configuration or repository records must not execute arbitrary Python. Do not duplicate the gate policy in agents or CLI output code.
- **Security and evidence:** Preserve TD-25 early validation, hook fail-closed behavior, fresh evidence and explicit human approval. This refactor cannot solve TD-19 approval-source authenticity or TD-29/TD-30 persistence boundaries.
- **Scope:** Only code, tests and documentation needed for F2.1.1. Do not change future mode semantics or other features.
- **If anything is unclear:** Surface a material conflict with the approved feature behavior for owner review; do not guess or weaken a gate.

---

## 4. Acceptance Criteria

- **AC-1:** Given the current feature scenario corpus and refusal goldens, when run against the final source, then the existing expected stages, approvals, outcomes, problem text and ordering are unchanged; any intentional golden change requires separate review.
- **AC-2:** Given every existing stage and special transition, when tested through the public CLI/API, then the table makes the same allow/refuse decision and records the same required reason/history semantics as the pre-feature baseline.
- **AC-3:** Given legacy schema-1 task records with supported task types, when loaded and advanced, then no new mode field, migration or historical rewrite is required.
- **AC-4:** Given missing/changed approval, stale check, incomplete matrix, open audit finding or incomplete step, when the relevant entry is attempted, then the correct predicate refuses before stage mutation.
- **AC-5:** Given invalid mode/stage and TD-25 synthetic rejected identities, when invoked through supported entry points and hooks, then the engine fails closed and does not persist rejected values.
- **AC-6:** Given an explicit owner override using existing supported workflow controls, when reviewed, then its reason/history is visible and skipped stages are not marked completed; without owner instruction, an agent cannot use the table to skip a gate.
- **AC-7:** Given the final source on Python 3.9 and 3.13 across Linux, macOS and Windows, when the required unit/scenario/golden, TD-25, CLI/hook, Ruff, Mypy and privacy checks run, then all new and changed-code checks pass; exact results and any preexisting repository findings are reported honestly.
- **AC-8:** Given an independent read-only review of the final diff, when the review is completed, then the reviewer finds the table to be the authoritative feature policy, with no unapproved mode behavior or security regression.

**Done when:**
- [ ] The single feature gate table and narrow predicates satisfy FR-1 through FR-6 and EC-1 through EC-8.
- [ ] Existing behavior, scenario/golden coverage, TD-25, CLI/hooks, approval snapshots and schema-1 compatibility are verified against the exact final source.
- [ ] Python 3.9/3.13, supported-platform CI, Ruff, Mypy and privacy results are recorded with actual outcomes and no new diagnostics.
- [ ] Independent audit and acceptance evidence are complete; no claim is made that future modes or TD-19 have been implemented.
