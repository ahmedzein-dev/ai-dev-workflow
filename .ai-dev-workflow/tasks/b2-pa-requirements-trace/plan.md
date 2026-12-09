# Implementation Plan: Bundle 2 P-A: requirement graph and baseline: F2.7.3, F4.2.1, F4.3.2, F4.3.4

> Spec: v1 · 1d656821
> Frozen once approved. Progress is recorded with `workflow.py step`, never by editing this plan.

## 1. Goal

Add the one-hop reference index and dangling-ID errors in `check` (F2.7.3), typed `OBJ` objectives (F4.2.1), NFR target fields with a derived proposed/approved status (F4.3.2), and the requirement-baseline report plus the binding of feature-mode spec approval to a current baseline receipt (F4.3.4), reusing the existing store, approval receipts and approval limits.

## 2. Current Behavior

- `store/engineering.py` stores `REQ` records in one bucket file, `.ai-dev-workflow/engineering/requirements.md`, rendered by `_save` as `"\n\n".join(markdown(r)) + "\n"` under `_locked()`; `create` and `update` check the expected revision. No CLI writes record bodies.
- `core/requirements.py` (`FIELDS`, `REQUIRED`, `view`, `write`, `spec_map`) and `cli/requirements.py` (`list|show|create|edit|map`, edit takes `--revision`) follow the same typed-edit pattern as `core/constraints.py`. Edits keep `refs` and `body` unchanged; there is no way to set `refs`.
- `core/questions.py` (`revisions`, line 46) already reads `Q` refs, `supersedes`, `because` and disposition `basis` keys.
- `core/generic_approvals.py` `status(repo, scope)` returns draft, current, stale or unavailable for `single:baseline:<file>`, with version, manifest, channel and operator; it takes the engineering lock. Snapshots are read by `core/approval_review.py` `read_review_text`, which refuses files over 65,536 bytes or 1000 lines, and receipt validation (`_entries`) refuses snapshots over 65,536 bytes.
- `api.py` `approve` and the interactive `_review_context`/`_confirm_review` both call `_approval_ready`; `_record_approval` writes the approval record. `check_records` validates task records only.

## 3. Proposed Solution

Small modules over existing APIs; no new layer.

- `core/baseline.py` (new): `SCOPE`, the review limits `MAX_BYTES = 65536` and `MAX_LINES = 1000` (pinned by a test against `read_review_text`), `usage(data)`, `scope_status(repo)` (wraps `generic_approvals.status`), `target_status(record, status)`, `report(repo, task=None)` and `binding(repo)` (returns `None` when not applicable, else the status). It follows `core/requirements.py` read helpers and calls `generic_approvals.status` only.
- `store/engineering.py`: `create` and `update` accept an optional `guard(new_bytes, old_bytes)` callback that `_save` runs on the rendered file inside the existing lock before `replace`, so the size bound cannot race a concurrent write.
- `core/requirements.py`: add `target` and `target_basis` to `FIELDS['REQ']`, target validation, `target_status` refusal, `--ref`/`--unref` handling and the size guard; `view(record, status=None)` adds `target_status` only when a target exists and leaves `baseline_status` unchanged. `cli/requirements.py` adds `--ref`, `--unref`, `--target`, `--target-basis`, `--expect-revision` (alias of `--revision`, so the EC-10 command is exact) and the `baseline [--task T]` action.
- `core/objectives.py` and `cli/objectives.py` (new): `OBJ` typed edits built like `core/constraints.py`, with metric validation; registered in `cli/main.py` next to `register_constraints`.
- `core/trace.py` and `cli/trace.py` (new): build edges from every family through `EngineeringStore.list_records`, catch each family's `WorkflowError` as unreadable, mark dangling edges, and check `spec:<task>#FR-n` citations through an FR-extraction helper split out of `requirements.spec_map`. `problems(repo)` feeds `check`.
- `api.py`: `check_records` appends `engineering: …` errors from `trace.problems` when the engineering directory exists; `_approval_ready` calls `baseline.binding` for the spec and raises with status, reason and the review command (or the EC-10 resolution); `_review_context` adds the baseline version and manifest to its context; `_record_approval` stores `baseline_scope`, `baseline_version` and `baseline_manifest_sha256` for the spec and names the version in its message.

## 4. Affected Areas

- New: `skills/ai-dev-workflow/scripts/aidw/core/baseline.py`, `core/trace.py`, `core/objectives.py`, `cli/trace.py`, `cli/objectives.py`.
- Changed: `skills/ai-dev-workflow/scripts/aidw/store/engineering.py` (guard hook), `core/requirements.py`, `cli/requirements.py`, `cli/main.py` (two registrations), `api.py` (`check_records`, `_approval_ready`, `_review_context`, `_record_approval`).
- Not edited: `core/generic_approvals.py`, `core/approval_review.py`, `core/gates.py`, receipts and approved snapshots.
- Tests: new `tests/test_trace.py`, `tests/test_objectives.py`, `tests/test_requirement_baseline.py`; extended `tests/test_requirements_records.py`; goldens `tests/golden/workflow-help.txt`, `tests/golden/workflow-public-names.txt`, `tests/golden/workflow-public-signatures.txt` as needed.
- Docs: `docs/engineering-records.md`, `docs/usage.md`, `skills/ai-dev-workflow/SKILL.md`, `skills/ai-dev-workflow/references/specification.md`, `skills/ai-dev-workflow/references/discovery-and-dependencies.md`, `CHANGELOG.md`.

## 5. Implementation Steps

- **S1:** Size bound foundation: `core/baseline.py` limits and `usage`, and the `guard` hook in `store/engineering.py` `create`/`update`/`_save` run under the existing lock (FR-5 size rule, EC-10 write side). Tests: limits equal `read_review_text` behavior at 65,536/65,537 bytes and 1000/1001 lines; guard refuses an enlarging write over the limit and leaves the file byte-identical; guard allows a shrinking write on an oversized file; existing `tests/test_engineering_store.py` passes.
- **S2:** `REQ` target fields, references and size guard: `target`, `target_basis`, target and basis rules, `target_status` refusal, `--ref`/`--unref` with existence checks, `--expect-revision` alias, guard wired into `requirements create|edit` (FR-3, FR-5; EC-5, EC-6, EC-7, EC-10, EC-14). Tests in `tests/test_requirements_records.py`: valid and invalid targets, refs add/remove/keep, malformed and missing IDs, stale revision, oversize create refused with usage, shortening edit accepted.
- **S3:** Objectives: `core/objectives.py`, `cli/objectives.py`, registration in `cli/main.py`, shared ref helper (FR-3, FR-4; EC-5, EC-12, EC-13, EC-14). Tests in `tests/test_objectives.py`: full round trip, not-recorded display, incomplete metric marking, basis and measured-source rules, unknown metric key, legacy `OBJ` read unchanged, stale revision.
- **S4:** Trace index: `core/trace.py` edges, dangling marking, spec-citation checks, unreadable-family handling; `cli/trace.py` `index` and `refs ID` with `--json` (FR-1; EC-1, EC-2). Tests in `tests/test_trace.py`: stable ordering, both directions, `Q` basis/supersedes/because edges, JSON equals text data, unknown and malformed IDs refused, empty store.
- **S5:** `check` integration: `api.check_records` adds `engineering:` errors for dangling IDs, missing spec FRs and unreadable families, only when the engineering directory exists (FR-2; EC-1, EC-2, EC-3, EC-4). Tests in `tests/test_trace.py`: each problem with and without a task argument, exit 1, unreadable family marked "reference check incomplete", clean store and no-directory output identical to the pre-change output, no file written.
- **S6:** Derived status and baseline report: `baseline.scope_status`, `target_status` in REQ views, `requirements baseline [--task T]` with need-approval flag, usage and 80 percent warning, and the oversize resolution listing records largest first with ID, revision and the exact edit command (FR-6, FR-7; EC-8, EC-9, EC-10, EC-11, EC-12). Tests in `tests/test_requirement_baseline.py`: proposed, approved after `engineering-approvals confirm`, proposed after editing the same and another requirement, corrupted receipt, oversized file reported unavailable with resolution, mapped proposed targets for `--task`, no file written by the report.
- **S7:** Spec-approval binding in `api.py` (`_approval_ready`, `_review_context`, `_record_approval`) (FR-8; EC-8, EC-9, EC-10, EC-11, EC-15, EC-16, EC-17, EC-18). `_approval_ready` returns the baseline it validated (applicability, status, version, manifest). For the spec, `_record_approval` runs its whole write sequence, from before the snapshot write through `save_state`, inside `baseline.hold(root, expected)`: a context manager that takes the engineering lock (`EngineeringStore._locked()`), re-reads the receipt and current inputs with the same lock-free sequence `generic_approvals.status` runs under that lock (`read` of `_relative(scope)`, `_entries`, `_status_locked`, called and not edited), and refuses with "Requirement baseline changed after approval readiness was checked; nothing was recorded. Review the baseline and the spec again." before any write unless applicability, status `current`, version and manifest equal the validated values. A0 and A1 both reach this path, so the window between validation and recording is closed for both: every engine writer of requirements.md and the receipt (`store._save`, `generic_approvals._confirm`) needs the same lock, and nothing inside `hold` calls `status` or a store writer, because the file lock is not re-entrant. Order stays task lock (held by `_locked_task_change`) then engineering lock; no code path takes a task lock while holding the engineering lock. Tests in `tests/test_requirement_baseline.py`: A0 and A1 refused for draft, stale, unavailable, deleted file with receipt and oversize, with stage and approvals unchanged; success when current with recorded fields; reuse of a current baseline for an L0 task without a new approval; baseline re-approved between A1 review and confirmation refused with "Approval context changed"; project without requirements.md approves as before with no baseline fields; for A0 and for A1, deterministic injection by patching `_approval_ready` to run the original and then (a) edit a requirement, (b) confirm a new baseline receipt version, (c) corrupt the receipt, each refused with the changed-baseline error, no snapshot written, approvals and stage unchanged; a lock-order test that logs lock acquisitions during A0 and A1 approval (task before engineering) and during baseline confirmation and requirement writes (engineering only); an exclusion test that patches `save_state` to attempt a `requirements edit` and an `engineering-approvals confirm` with a short lock timeout and asserts both time out while the approval holds the lock and succeed afterwards; and a pin test that `hold` yields the same status as `generic_approvals.status` when the lock is free. Then run the full suite and adjust only fixtures that create `REQ` records before approving a spec, by approving their baseline.
- **S8:** Documentation and goldens: describe trace, objectives, targets, derived status, the binding and its reuse rule, presenting the baseline with the spec, and the existing 64 KiB and 1000-line approval limit with its rationale and trimming command (no record is discarded and approval integrity is unchanged); CHANGELOG names the `check` and `approve` behavior changes; regenerate help and public-name goldens (FR-9; EC-12). Tests: `tests/test_golden.py`, `tests/test_docs.py`, `tests/test_package.py`.

## 6. Important Technical Decisions

**Consequential decisions:** Five plan-level choices, none needing a new ADR: (1) the size bound runs as a guard inside the store's existing write lock rather than as a pre-check, so concurrent writes cannot cross it; (2) the binding lives in the existing `_approval_ready`, shared by A0 and A1, not in `core/gates.py`, so no gate or stage changes; (3) target status uses `generic_approvals.status` file-level currency instead of parsing snapshots, matching the owner's conservative rule; (4) `--expect-revision` is added as an alias so the EC-10 guidance is an exact working command, while `--revision` keeps working; (5) the limits are mirrored as constants in `core/baseline.py` with a pin test, because `core/approval_review.py` is protected and holds them as literals.

**Diagrams:** Not applicable — the change is one readiness check, one report and a one-hop index; the ordered steps and the call list in Proposed Solution describe the flow completely.

Alternatives rejected: a separate `trace check` (owner decision OD-3); raising the approval limits or a multi-part baseline (receipt-format change, out of scope per OD-6); storing `approved` on records (not an approval).

## 7. Edge Cases

- EC-1: empty store or no engineering directory gives zero edges and no new `check` lines (S4, S5).
- EC-2, EC-3, EC-4: dangling ID, missing spec FR and unreadable family become named `check` errors; other families are still checked (S4, S5).
- EC-5, EC-6, EC-7, EC-13: invalid refs, targets, `target_status` input and metric rules are refused before any store call (S2, S3).
- EC-8, EC-9: any edit to requirements.md makes the scope stale, so every target reads proposed and spec approval is refused (S6, S7).
- EC-10: enlarging writes past the limit are refused under the lock; an existing oversized file reports usage and the largest records with the exact shortening command, which the guard accepts because it does not enlarge the file (S1, S2, S6, S7).
- EC-11, EC-17: `status` unavailable (corrupt receipt, deleted file with receipt) reads proposed and refuses spec approval; read commands catch the error (S6, S7).
- EC-12: legacy `OBJ` and `REQ` records read with null fields and are never rewritten by reads (S2, S3, S6).
- EC-14: the existing expected-revision guard refuses stale edits (S2, S3).
- EC-15, EC-18: no requirements.md and no receipt means not applicable; a current scope is reused with no new approval at any depth (S7).
- EC-16: the baseline version and manifest are in the A1 review context, so any change refuses confirmation (S7).

## 8. Testing Plan

Each step's focused tests run with `run b2-pa-requirements-trace unit -- tests/test_<name>.py` (or `python3 -m unittest`), then the full `unit` and `privacy` checks, `ruff check .` and `mypy` from `requirements-dev.txt`, and supported-platform CI on the final candidate.

| Item | Step | Proof |
|------|------|-------|
| FR-1, AC-1, EC-1 | S4 | `tests/test_trace.py` index and refs tests |
| FR-2, AC-2, EC-2, EC-3, EC-4 | S5 | `tests/test_trace.py` check integration tests |
| FR-3, AC-3, EC-5 | S2, S3 | `tests/test_requirements_records.py`, `tests/test_objectives.py` ref tests |
| FR-4, AC-4, EC-13 | S3 | `tests/test_objectives.py` |
| FR-5, AC-5, EC-6, EC-7 | S1, S2 | `tests/test_requirements_records.py` target and guard tests |
| FR-6, AC-6, EC-8, EC-9, EC-11 | S6 | `tests/test_requirement_baseline.py` status transitions |
| FR-7, AC-7, EC-10 | S1, S6 | `tests/test_requirement_baseline.py` report, usage and resolution tests |
| FR-8, AC-8, EC-15, EC-16, EC-17, EC-18 | S7 | `tests/test_requirement_baseline.py` A0/A1 binding tests, A0/A1 change-between-readiness-and-record injection tests, lock-order, exclusion and `hold` pin tests |
| EC-8, EC-9, EC-11 (during approval) | S7 | the A0/A1 injection tests: requirement edited, receipt re-approved, receipt corrupted |
| FR-9, AC-9, EC-12 | S2, S3, S8 | legacy-record tests, `tests/test_golden.py`, `tests/test_docs.py`, full suite |
| EC-14 | S2, S3 | stale-revision tests in both record test files |
| DW-1 | S1–S7 | the focused tests above |
| DW-2 | S8 | doc, golden and CHANGELOG review plus `tests/test_docs.py` |
| DW-3 | after S8 | full `unit` and `privacy` runs, Ruff, Mypy, CI on the exact candidate, independent audit |

## 9. Risks and Dependencies

- Merge conflicts with P-B: P-B owns `core/generic_approvals.py` and `core/approval_review.py`; P-A does not edit them and depends only on `status(repo, scope)` and the 65,536/1000 limits, both pinned by tests so a P-B change fails loudly. Shared append-only files are `docs/engineering-records.md`, `cli/main.py` registrations, `tests/golden/workflow-help.txt`, public-name goldens and `CHANGELOG.md`: keep P-A edits in separate sections, merge P-A first, and on rebase regenerate goldens instead of hand-merging.
- Compatibility: `approve <task> spec` and `check` gain refusals and errors only where the spec says; existing tests that create `REQ` records and then approve a spec may need their baseline approved (fixture change, never a weaker check). Projects without requirements.md are unaffected.
- Size ceiling: about 140 requirements fit in 1000 lines because each record takes about seven lines; this existing limit is documented with its rationale, no requirement is discarded to satisfy it, and lifting it is a separate receipt-format change.
- Locking: spec approval holds the task lock, then takes the engineering lock in `baseline.hold` from re-verification through `save_state`; requirement writes and baseline confirmation take only the engineering lock and never a task lock, so the order is never reversed and no deadlock is possible. Holding the engineering lock across the record is safe because the record writes only task files and a bounded snapshot, so other engineering writers wait at most one approval write and time out with the existing lock message otherwise. The lock is not re-entrant, so `hold` uses the lock-free internals of `generic_approvals` (called, not edited); a P-B change to them fails the `hold` pin test. Edits made outside the engine cannot be locked out; they surface as a stale baseline after approval (P-C). S7 lock-order and exclusion tests cover this.
- Security: values pass the existing secret guard; approval status fails closed; A1 stays "operator unverified".
- Dependencies: none open; F2.7.1, F2.7.2, F4.3.1 and the questions engine are integrated on this branch.

## 10. Expected Result

The agent can index and check references, record objectives and measurable NFR targets, and see each target as proposed or approved from the current baseline receipt. In feature mode a spec is approved only against a current requirement baseline, which is reused without re-approval while unchanged, and requirements.md always stays within the existing approval limits or comes with an exact trimming command.
