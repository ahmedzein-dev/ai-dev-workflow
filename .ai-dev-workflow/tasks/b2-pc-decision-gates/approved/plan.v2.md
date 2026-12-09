# Implementation Plan: Bundle 2 P-C: decision-aware plan gates and staleness: F5.3.1, F5.3.2

> Spec: v1 · 0ffa1e85 (full SHA-256 `0ffa1e85fe7f45325f4eda4cb6ca7f72a58948103eb8cd88f869a4f1851f9e08`)
> Frozen once approved. Progress is recorded with `workflow.py step`, never by editing this plan.

## 1. Goal

Make an approved plan depend on the decisions it cites and an approved spec depend on the requirements mapped to it: a plan that cites ADRs can be approved only while each cited decision is valid, and the approved spec or plan of an active task stops being valid, with a named reason and renewal path, when a cited decision or a mapped requirement changes. Add a read-only staleness report and an amendment delta. No new stage, gate, approval type, record family or receipt field (D-047).

## 2. Current Behavior

Inspected on the integrated P-A and P-B code: `core/spec.py` `plan_check` (plan structure only, no ADR awareness); `core/gates.py` `approval_status` (hash validity of an approved spec or plan); `api.py` `_approval_ready` (readiness for A0 and A1 approval, already extended by P-A for the spec baseline) and `approve`; `core/decisions.py` `eligibility`, `display_status`, `view` and `write`; `core/generic_approvals.py` `prepare`, `confirm`, `status` (receipt coverage, locks, snapshot comparison); P-A `core/trace.py` and the requirement baseline binding (`baseline_scope`, `baseline_version`, `baseline_manifest_sha256` in the spec approval record). Today a plan can cite any text, an ADR change after plan approval is invisible to the plan, and a mapped requirement change after spec approval is invisible to the spec.

## 3. Proposed Solution

One new read-only leaf module, `core/staleness.py`, composes the existing P-B derived display and the P-A baseline binding; the existing approval readiness check and `approval_status` call it, so no parallel gate exists.

- **Citation parsing** in `core/spec.py` `plan_check` (FR-1): canonical `ADR-` plus at least four digits anywhere in plan.md is a citation; non-canonical ADR-like tokens, missing records and more than 64 distinct IDs are mandatory problems; the `decisions` list in the JSON carries each cited ID with its FR-2 status as advisory.
- **Validity predicate** `staleness.adr_validity(store, repo, adr_id)` (FR-2): approved consequential ADR with verified receipt and current basis, or a delegated ADR meeting the OD-5 safeguards (current approved policy, delegation record stating why no D-023 test applies, no open conflict, listed at a gate, not vetoed, current basis). Returns one status and one reason, never writes, any error yields invalid.
- **Basis and re-evaluation** (FR-4, FR-5) in `records` and `core/decisions.py`: engine-owned `basis` (record ID to content digest of its canonical JSON) and `reevaluations`; `decisions reevaluate`; one added eligibility rule; derived "needs re-evaluation" on read, never stored.
- **Plan approval binding** (FR-3) in `_approval_ready` and the A1 review context: refuse on an invalid cited ADR, record an additive `decisions` entry per ADR (id, revision, class, receipt scope and version).
- **Dependent approvals** (FR-6, FR-7) inside `approval_status`: an approved plan with a `decisions` binding is not valid when a bound ADR changed or is invalid; a legacy approved plan with an ADR ID in its snapshot needs one renewal (OD-7, active tasks only); an approved spec carrying P-A baseline fields is not valid when a mapped REQ digest differs in the bound receipt version snapshot (OD-6).
- **Reports** (FR-8, FR-9): read-only `staleness` and `amendment` commands, the delta printed in the A1 review and the approval result.

## 4. Affected Areas

`skills/ai-dev-workflow/scripts/aidw/`: new `core/staleness.py`; `core/spec.py` (`plan_check`); `core/gates.py` (`approval_status`); `api.py` (`_approval_ready`, `approve`, approval record); `core/decisions.py`, `records/` ADR schema, `cli/decisions.py` (`reevaluate`, derived display); `cli/commands.py` and the CLI parser (`staleness`, `amendment`); P-A `core/trace.py` read-only reuse. Tests: new `tests/test_staleness.py`, updated `tests/test_decisions.py`, `tests/test_api.py`, golden help. Docs: `docs/decisions.md`, `docs/usage.md`, planning and specification references, CHANGELOG. Protected and untouched: receipt schema and publication code, closed tasks, historical records, `core/evidence.py` renewal semantics.

## 5. Implementation Steps

- **S1:** Citation parsing and `plan-check` ADR problems and `decisions` advisory list (FR-1; EC-1, EC-2, EC-3, EC-4); document the conservative citation syntax with examples.
- **S2:** ADR `basis` and `reevaluations` fields, digest helper, `decisions create|edit` refusal of supplied engine fields, `decisions reevaluate`, the added eligibility rule and the derived needs-re-evaluation display (FR-4, FR-5; EC-8, EC-9, EC-10, EC-16, EC-17).
- **S3:** `core/staleness.py` validity predicate including the delegated-ADR rules and unreadable-receipt handling (FR-2; EC-5, EC-6, EC-11, EC-18).
- **S4:** Plan approval refusal and `decisions` binding in `_approval_ready` for A0 and A1, including the review-context entries and race refusal (FR-3; EC-7, EC-12, EC-13).
- **S5:** Dependent plan validity and the legacy-plan renewal rule in `approval_status`, closed tasks unaffected (FR-6; EC-14, EC-15).
- **S6:** Spec re-check for mapped requirements against the bound baseline version, with relevance limiting and unverifiable-binding refusal (FR-7; EC-19, EC-20, EC-21).
- **S7:** Read-only `staleness` command, text and JSON (FR-8).
- **S8:** Amendment delta, `amendment` command, A1 review and approval-result output (FR-9; EC-22).
- **S9:** Documentation, CHANGELOG, planning and specification references, golden help regenerated and presented for owner approval, with the exact new fingerprint and delta (FR-10).
- **S10:** Package verification: focused tests per step during development, then the full suite, privacy scan, Ruff and Mypy once, independent L3 audit, and CI on the consolidated candidate.

## 6. Important Technical Decisions

**Consequential decisions:** (1) Reuse `approval_status` and `_approval_ready` rather than add a gate: the existing consumers (`status`, `check`, stage gates, `preflight`, `step`, `outcome`, the edit hook) inherit the behavior, at the price of making those paths call a read-only module, mitigated by bounding the work (at most 64 ADRs). (2) Per-record content digests, not whole-file revisions (OD-3), so an unrelated requirement edit flags nothing. (3) Basis stored in the ADR as an engine-owned field but the staleness shown is derived on read and not stored, avoiding multi-file side-effect writes that can tear. (4) Fail closed: any unreadable input is invalid. Alternatives and rejected options are recorded in the spec (OD-1 to OD-8).

**Diagrams:** Applicable — the ADR validity decision, shown as a table and implemented in S3:

| Cited ADR state | Valid for a plan? |
|---|---|
| consequential, receipt verified, revision current, basis current | yes |
| delegated, policy current and approved, reason recorded, no D-023 test or open conflict, listed, not vetoed, basis current | yes (class delegated bound) |
| draft, proposed, rejected, deferred, superseded, legacy | no, "status <s>" or "not approved" |
| edited after approval | no, "changed since approval" |
| basis differs or record missing | no, "needs re-evaluation: <IDs> changed" |
| receipt or record unreadable | no, "receipt could not be verified" or "record missing or unreadable" |

## 7. Edge Cases

EC-1 to EC-4 citation parsing (S1); EC-5, EC-6, EC-11, EC-18 validity (S3); EC-7, EC-12, EC-13 approval binding and races (S4); EC-8 to EC-10, EC-16, EC-17 basis and re-evaluation (S2); EC-14, EC-15 closed and legacy tasks (S5); EC-19 to EC-21 spec re-check (S6); EC-22 amendment delta (S8). All refusals are named and partial writes do not occur.

## 8. Testing Plan

Focused tests per step in `tests/test_staleness.py` and updated `tests/test_decisions.py`, `tests/test_api.py`: one test per FR and per EC row, A0 and A1 paths for plan approval, forced concurrent edit between review and confirm, a Scenario-G-style unit test and the PHASE_05 AC-5 unit test, legacy and closed tasks, unreadable receipt and record families, delegated-ADR cases (listed, unlisted, vetoed, policy edited, ADR edited after delegation), golden help, public-name output. The full suite, privacy scan, Ruff and Mypy run once at S10 on the candidate, not after each step.

## 9. Risks and Dependencies

Depends on P-A and P-B being integrated (interfaces: P-A baseline binding and trace index; P-B eligibility, display, delegation policy, `decisions` store). Risks: approval-path regression (mitigated by unchanged receipts and existing approval tests staying green), performance of status calls (bounded to 64 ADRs and one receipt scan per scope), false invalidation (mitigated by per-record digests and mapped-REQ relevance limiting). The help golden changes once and needs owner approval of the exact diff.

**Design analysis:** The design adds one leaf module and touches the approval path at two existing call sites, `_approval_ready` (refusal and binding) and `approval_status` (dependent validity); it does not alter the receipt schema, snapshot comparison or locks, so existing guarantees (hash-bound approvals, frozen snapshots, channel provenance, task and `ACTIVE` locks, revision-bound evidence) are extended, never weakened. `core/decisions.py` keeps its rule of not importing `core/generic_approvals.py`; `core/staleness.py` composes them.

**Capacity analysis:** Applicable and bounded — at most 64 cited ADRs per plan, at most the records their basis names per ADR (existing 16-ADR and requirement limits of P-B), and one read of each receipt scope file per status call (existing 32 KiB-class limits); the staleness report scans the ADR family once, the task list once and each receipt file once. No unbounded loop or new storage.

**Failure analysis:** Every failure direction is closed: an unreadable ADR, requirement, receipt or snapshot makes the decision or approval invalid or reports "unavailable", never current; a change between review and confirmation is refused by the existing context comparison and again under the engineering lock; a stale expected revision on `decisions reevaluate` writes nothing; a torn or partial write is avoided because the engine-owned fields change in a single ADR record write.

**Security review:** No new trust input: `basis` and `reevaluations` cannot be supplied by a client, delegation never substitutes for a mandatory consequential approval, a delegated ADR edited after delegation is invalid until re-delegated or approved, text fields pass the existing secret guard, errors name IDs and reasons and never values, and approvals still require the owner's words with A0 and A1 labels unchanged. Replay of an old receipt does not validate a changed ADR because validity is bound to the revision and the basis digest.

**Validation strategy:** Each FR has unit tests written in the step that implements it; approval guarantees are proven end to end through the public `prepare`, `confirm`, `status` and CLI paths, including a forced concurrent change; fixtures cover legacy, closed and corrupt cases; the full suite, privacy scan, Ruff, Mypy and the cross-platform CI matrix run on the exact reviewed candidate, and an independent audit at L3 precedes closure.

## 10. Expected Result

A plan citing ADRs is refused until the decisions are valid, an approved plan or spec of an active task visibly loses validity with a reason and renewal path when a cited decision or mapped requirement changes, `staleness` and `amendment` show exactly what a renewal affects, and nothing outside the stated scope changes.
