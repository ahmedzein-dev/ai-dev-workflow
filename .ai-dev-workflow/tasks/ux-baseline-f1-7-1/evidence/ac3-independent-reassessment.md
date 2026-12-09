# Independent read-only reassessment of AC-3

The owner requested a fresh assessment against the **exact approved F1.7.1 specification and plan**, without pressure to preserve the prior verdict. A separate Codex read-only reviewer inspected `spec.md`, `plan.md`, the six-group recount, the sanitized interaction and command ledgers, and the corrected verification matrix. The reviewer did not edit files or workflow state. The initial generated invocation table had five truncated `SPEC`/`PLAN` stage arguments; those were corrected to `SPEC_APPROVAL`/`PLAN_APPROVAL` and rechecked before the final judgement.

**Independent judgement:** AC-3 and DW-4 may be **Passed**. FR-3 and AC-3 expressly allow a justified `Unavailable` label when a metric lacks evidence. The plan also calls for coverage-gap disclosure. The missing *whole-run* coordinator and bundled-command totals therefore do **not by themselves** block AC-3. The observed subsets are recountable: 22 counted CLI messages across UX-A/B, 75 agent shell events and 64 stable CLI subinvocations; safe arguments and parent-shell outcome limits are recorded. The remaining whole-run totals are explicitly Unavailable, not zero and not estimated.

The reviewer separately identified the UX-B approval metric as initially wrong. The corrected value is **one valid specification approval plus one recorded but unauthorized plan entry**. This correction makes the metric honest; it does not validate the plan gate. AC-2 remains Failed independently because UX-B implementation lacked genuine prospective owner approval. The reviewer found no further AC-3 defect in the revised evidence.

This is a measurement-method verdict, **not** approval of the UX-B implementation, fixture composition, task closure or F1.7.3 integration.
