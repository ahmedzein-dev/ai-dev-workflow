# Implementation Plan: UXR-6 release safety

> Spec: v1 · 58fa47c0 · 58fa47c03db792103292988bf534f2fb6e1a4a121b08d9f29d1c6d2a7c133592
> Development baseline: 82c5d79a41d456d5f724677ac1dd674b52717e8b

## 1. Goal

Preserve original implementation attribution and refuse obsolete evidence after a material approval or verification-input change.

## 2. Current Behavior

In `aidw/api.py`, plan approval replaces the implementation baseline. In `aidw/core/gates.py` and `aidw/core/outcome.py`, steps and matrix rows are looked up by ID. Checks compare code fingerprints, and audit and report files lack revision binding. The existing UXR-6 fixture demonstrates the resulting incorrect Completed outcome.

## 3. Proposed Solution

Extend the existing records in `aidw/store/state.py` and approvals in `aidw/api.py` with a monotonic evidence generation and approved spec and plan digests. Advance the generation on any changed approved digest, including a spec-only revision. Requiring a current pair prevents the old plan from becoming valid on A → B → A. Consecutive approval of identical content preserves the generation when its inputs are still valid. Use the original implementation baseline for `scope`, preflight and attribution. Archive prior progress, matrix, audit and report before resetting active records.

## 4. Affected Areas

Under `skills/ai-dev-workflow/scripts/aidw/`, change `api.py` and `store/state.py` for approval, scope and persistence. Use `core/gates.py`, `core/outcome.py`, `core/checks.py` and `records/parsers.py` for freshness, evidence parsing and gate results. Reuse `adapters/safe_manifest.py` for safe local input reads. Change `store/config.py` only for the bounded optional verification-input field. Update focused regression tests and task guidance for the new refusal and recovery paths.

## 5. Implementation Steps

- **S1:** Preserve the first valid implementation baseline and accumulate historical attribution separately from current Done state. Add validated optional schema-1 metadata for the active generation, approval pair and archive reference. Detect older replaced baselines without guessing their original contents.
- **S2:** Under the existing task lock, archive the prior records and saved progress once using the existing durable writers. Record a pending transition before replacing active records. Initialize an empty current matrix and fresh audit and report contexts for the new generation. Publish the valid pair only after archive and active markers agree, and clear the previous session preflight on a material revision. A retry for the same exact approval must verify the archive and complete idempotently through the existing approval path. Preserve historic findings and carry unresolved findings into the current audit.
- **S3:** Bind check results to the current generation and pair, effective check definition, actual invocation, source fingerprint and relevant verification inputs. Include config, template and rules where used, and bounded declared local inputs. Compare identity before execution and before committing success. Hold no task lock during external commands. Reuse the existing state-change guard and reject missing, changed or unverifiable inputs without exposing their contents.
- **S4:** Share current-evidence predicates across TESTING, AUDIT, status, outcome and close. Bind the audit start to current source, matrix and required checks, and the final report to the current audit and evidence context. Refuse obsolete audit or report evidence after relevant changes. Require re-entry at the existing stage when its context changed. Keep closed records readable, and require current evidence before advancing legacy active records.
- **S5:** Extend the existing disposable outcome control and evidence tests. Verify recovery after interrupted writes, then run mandatory regression, privacy, compatibility and release candidate checks. Obtain the required independent implementation audit.

## 6. Important Technical Decisions

Invalidate all current completion and verification evidence when approved content changes. Older records remain available as history. Reuse within the same generation requires matching inputs. Keep one active matrix and the existing commands. Use existing task locking and per-file durable writes. Mismatched markers or missing archives block advancement. The existing transition rules remain authoritative. Retain original task scope while separating each revision checkpoint.

## 7. Edge Cases

A → B → A must receive a new generation. Same-content renewal must not duplicate archives or reset otherwise valid evidence. Interrupted writes must retain the old records and refuse advancement until a supported retry. A legacy task with uncertain original scope must not claim Completed. Historical closed records stay byte-for-byte unchanged. Unknown external check inputs do not establish reuse. TD-19, TD-29 and TD-30 remain separate.

## 8. Testing Plan

| Approved requirement | Regression proof |
|---|---|
| Original baseline and attribution | In the disposable fixture, renew approval after both committed and uncommitted implementation. Verify full scope and attributable history remain visible. Cover a legacy replaced baseline. |
| Revision-bound progress and matrix | Reuse S1 and AC-1 with changed meanings and prove TESTING and AUDIT refuse old results. Add spec-only A → B → A and an identical-content control. Re-record current results and prove the normal path. |
| Check identity and inputs | Keep the check ID and change command, arguments, parser, failure policy, effective verification config, or local input. Verify stale evidence including an input change during execution. Control for unchanged checks, unrelated record writes and committing identical code. |
| Audit, report and closure | Reuse the existing outcome control. Prove old audit or report evidence cannot reach Completed or close after revision or evidence drift. Verify the new evidence path and historical findings. |
| Interruption and compatibility | Inject failure around archive, active record and state publication. Assert fail-closed behavior and successful safe retry. Load legacy active and closed tasks and verify snapshots and closed records remain unchanged. |

Add cases to `tests/test_evidence_and_outcomes.py`, `tests/test_gate_policy.py` and `tests/test_state_store.py`, and verify public API, CLI golden, hook and TD-25 regressions. Record each coverage row in the task verification matrix. Run the full matrix on the exact corrected candidate. Recheck release metadata, privacy and disposable installed copies. Verify upgrade from published v1.0.2 with legacy active and closed records, and rollback with backed-up original records. Retain earlier evidence on its original source.

## 9. Risks and Dependencies

The correction is required before publishing v1.0.3. Watch for lock ordering, valid check reuse and diagnosis of incomplete legacy history. No mandatory dependency, tag or installed-engine change is required for implementation. Publishing requires a separate owner decision after corrected candidate CI and audit.

## 10. Expected Result

The UXR-6 fixture cannot advance or close with obsolete evidence. Valid current work follows the existing workflow, with the original implementation scope and historic evidence available for review.
