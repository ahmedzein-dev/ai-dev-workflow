# Dependencies: Bundle 2 P-C: decision-aware plan gates and staleness: F5.3.1, F5.3.2

| ID | Type | Class | Gate | Owner | Summary |
|----|------|-------|------|-------|---------|
| DEP-1 | data | Verified | — | Project | VERIFIED 2026-12-09: P-B closed (Completed with Limitations, CI 7/7 run 48343949813) and merged into phase-1/foundations at 9004b30. P-B (b2-pb-decisions, spec SHA-256 340c0ac28c4d7e28be50683ff5e5d488bb62a85dc1784200e39532963f573b96, plan approved) must be merged into phase-1/foundations: typed ADR records, the derived per-ADR approved display, the eligibility hook and delegated-decision fields that this task reads and extends. |
| DEP-2 | data | Verified | — | Project | VERIFIED 2026-12-09: P-A closed (Completed with Limitations, CI 7/7 run 48343949813) and merged into phase-1/foundations at 9004b30. P-A (b2-pa-requirements-trace, spec SHA-256 1d65682150287260bdd254cea159da9c559f3ce2b7e91f7f595b3c543070875c, spec approved) must be merged into phase-1/foundations: the trace index (F2.7.3) and the baseline fields recorded in the spec approval record (F4.3.4) that this task reads. |
| DEP-3 | security | Verified | — | Project | F2.7.2 hash-bound approvals (`set:` and `single:` scopes, versioned receipts with snapshots, A0 and A1 labels) are integrated on this branch base (5733bca); this task reads receipts only and does not change their schema. |
| DEP-4 | data | Verified | — | Project | The task approval path (`approval_status`, `_approval_ready`, `_review_context`, `_record_approval`), evidence revisions (`core/evidence.py` `new_revision`) and `requirements map` (`spec:<task>#FR-n` sources) exist on this branch base. |
| DEP-5 | decision | Verified | — | Owner | D-022, D-023, D-047 and D-048 are Accepted in DECISIONS.md; Phase 5 F5.3.1 and F5.3.2 are MVP features of Bundle 2; no event-history tamper detection is claimed. |
| DEP-6 | decision | Non-blocking | — | Owner | Owner decisions OD-1 to OD-8 in the spec have recommendations; planning proceeds on the recommendations unless the owner changes them at spec approval. |

## Details

### DEP-1 and DEP-2 — P-B and P-A integration

**Why it matters:** FR-2 reuses the P-B derived approval of an ADR, FR-4 extends the P-B eligibility check and ADR fields, FR-7 reads the P-A baseline fields of the spec approval record, and FR-8 reads the P-A trace index. The spec is written against the approved P-A and P-B specifications and states each assumption in "Dependency assumptions".
**Who provides it:** The P-A and P-B tasks, integrated by the owner in the order P-A, P-B, P-C.
**Resolution:** The plan may be drafted against the approved specs and the approved P-B plan; implementation starts only on a branch that contains both merged packages. If a merged interface differs in meaning from an assumption, this spec is amended and re-approved before implementation; a difference in names only is recorded in the plan.
