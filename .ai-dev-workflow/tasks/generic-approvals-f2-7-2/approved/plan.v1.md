# Implementation Plan: F2.7.2 — Generic Hash-Bound Approvals and Decision Sets

> Spec: v1 · c22620d7 · c22620d78a6a2a35ed44999fef86c0ec298fc904b87986909f2945f6085e59ce

## 1. Goal

Record current approval evidence for one typed artifact or an exact decision set, with one publication point per approved scope.

## 2. Current Behavior

`skills/ai-dev-workflow/scripts/aidw/api.py` and `skills/ai-dev-workflow/scripts/aidw/core/approval_review.py` bind existing task approvals to reviewed snapshots and distinguish A0 from A1. `skills/ai-dev-workflow/scripts/aidw/store/engineering.py` provides canonical record IDs and cooperative, revision-guarded writers.

## 3. Proposed Solution

Reuse the bounded review and canonical hashing contracts in `skills/ai-dev-workflow/scripts/aidw/core/approval_review.py` and the store guard in `skills/ai-dev-workflow/scripts/aidw/store/engineering.py`. Resolve scoped, repository-local targets using their supported type and canonical identity. Capture exact source bytes, artifact revision, scope identity and SHA-256. Sort unique members by canonical identity and hash a versioned, unambiguously framed manifest containing every identity, revision and fingerprint. Present the full set, aggregate hash and bounded per-member review before explicit confirmation.

Publish one authoritative approval receipt for the scope, including its captured snapshot bytes for each member, canonical manifest and provenance. The successful per-file replacement of this receipt is the single effective-approval commit point. The reader derives member coverage from the current set receipt and validates the complete set. A set writes no independent member receipts. Existing independent scope approvals retain their own evidence and status.

## 4. Affected Areas

`skills/ai-dev-workflow/scripts/aidw/api.py`, the existing approval renderer and guarded engineering store paths, CLI entry points, workflow tests and user guidance.

## 5. Implementation Steps

- **S1:** Define supported typed targets, canonical scope IDs, bounded snapshots, deterministic manifest framing and digest validation (FR-1–2, EC-2).
- **S2:** Reuse the A0/A1 provenance model and bounded review flow. Keep rendering and interaction outside locks. Re-read targets and current revisions, membership and bytes under the store guard before publishing (FR-2–3, EC-1, EC-3–4).
- **S3:** Publish a single scoped receipt and add a read/status query that reports current, stale, draft, unavailable or indeterminate evidence (FR-4, EC-1, EC-3, EC-5).
- **S4:** Verify exact snapshots, lock release and revalidation, failed and uncertain writes, compatibility and required CI. Obtain independent security review.

## 6. Important Technical Decisions

Use the engineering-store lock for artifact revalidation and receipt publication. If a task-scoped operation also needs task locks, define the order as ACTIVE when applicable, then task locks in stable slug order, then the engineering-store lock. Avoid acquiring any task lock while the store lock is held. Use existing guarded per-file persistence and repository confinement. Coordinated writers follow these guards. Manual writes and older engines remain outside them. A durable record can prove which content was reviewed and which channel was observed. A1 still labels the operator unverified.

## 7. Edge Cases

Reject unavailable, unsafe or duplicate targets, changed members and changed membership before publication. On reads, verify snapshot bytes and the aggregate fingerprint. Any stale member makes coverage of the exact set stale. Report an indeterminate post-replacement error with inspection guidance and show only evidence that can be read back and validated. Cancellation and pre-publication refusal leave existing receipts in their prior state. Preserve legacy records on reads.

## 8. Testing Plan

Use disposable repositories and synthetic records. Pin the deterministic aggregate across input order permutations and test revisions, missing members, altered bytes and dual-writer conflicts. Test that callbacks run outside locks, and then change a member before confirmation to prove revalidation. Inject failure before replacement and uncertainty after replacement. Verify no partial set coverage and no falsely successful result. Compare historical spec/plan approvals, guarded state and A0/A1 behavior, then run privacy, Ruff/Mypy and supported-platform CI.

## 9. Risks and Dependencies

F2.7.1 and F2.3.1 are integrated. TD-19, TD-29 and TD-30 remain open. Snapshot sizes and supported artifact representations must fit the single scoped receipt. Refuse unsupported targets or sizes with accurate diagnostics. ADR lifecycle, new trust levels and claims about source authenticity remain separate.

## 10. Expected Result

Downstream consumers can inspect exact historical approval evidence and query whether it still covers the current artifact or the complete current decision set.
