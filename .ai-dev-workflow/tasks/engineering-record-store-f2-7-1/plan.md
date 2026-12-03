# Implementation Plan: F2.7.1 — Project-level engineering record store

> Spec: v1 · 00a6387c
> Frozen once approved. Progress is recorded with `workflow.py step`.

## 1. Goal

Add the project engineering record store and an explicit migration entry point for its own schema.

## 2. Current Behavior

Task records use `aidw/store/state.py`; `aidw/store/lock.py` serializes task and ACTIVE writes. `aidw/infra/text.py` supplies durable replacement, and `aidw/records/markdown.py` parses labelled Markdown. These contracts remain in place.

## 3. Proposed Solution

Add a project-scoped engineering store and a narrow API for init, read, list, create and update. Derive paths from an allowlisted family and canonical ID. Keep Q JSON Lines authoritative, regenerate its Markdown view on demand, and use a diagram source plus metadata index under D-021. Use one engineering-store lock for IDs and read/compare/write cycles. Carry an expected revision into updates.

Use `aidw/infra/text.py` for durable byte replacement, `aidw/store/lock.py` as the lock model, and `aidw/store/migrate.py` as the reference for rollback checks.

## 4. Affected Areas

Add engineering storage and migration modules under `aidw/store`, structural codecs under `aidw/records`, a narrow API surface and isolated tests. Reuse safe primitives where suitable.

## 5. Implementation Steps

- **S1:** Pin the D-021 paths, all 11 family codecs, read-only schema behavior and absence of side effects on existing task commands (FR-1–3, FR-7).
- **S2:** Implement project locking, safe paths, ID allocation, compare-and-update, durable writes and reconstructible views (FR-3–5, FR-7).
- **S3:** Implement explicit migration preview, converter registry, private backup and guarded rollback. Test with isolated converters only (FR-6).
- **S4:** Verify acceptance, concurrency, error handling and compatibility. Obtain the approved independent audit (FR-7–8).

## 6. Important Technical Decisions

Reuse the lock and durable-write concepts without storing engineering metadata in task state. Protect path resolution through intermediate directories and validate handles or fail closed where a safe platform primitive is unavailable. Treat partial diagram/index and generated-view changes as recoverable per-file outcomes.

## 7. Edge Cases

Use locked allocation and explicit gaps after reservation failures. Reject stale revision, bad schema and invalid link paths. Treat torn JSON Lines as detectable corruption and allow recovery only through a separately applied procedure. Imported approval labels remain untrusted.

## 8. Testing Plan

Map family round trips and historic task isolation to AC-1/2; reject unsafe paths, malformed records and unsafe fields before write for AC-3; multiprocess allocation and edit conflicts for AC-4; inject write faults, torn logs and stale views for AC-5; verify preview, apply refusal, backup and guarded rollback for AC-6. Run TD-25, goldens, full matrix, lint and privacy for AC-7/8 and audit AC-9.

## 9. Risks and Dependencies

The roadmap phase order and exact plan require approval. Per-file writes leave TD-29 open. ADR approval, computed estimates, verified diagrams and reference-graph enforcement are later capabilities.

## 10. Expected Result

Projects can explicitly use typed local records while existing task records, approvals and evidence retain their current behavior.
