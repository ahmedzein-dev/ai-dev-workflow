# Implementation Plan: F3.1.1 Engineering Profile Registry

> Spec: v1 · a49d55ae · a49d55ae7340352287819e460ee1ca01d2bbfc47a5688d0b1edd2278d6a320b3

## 1. Goal

Expose deterministic read-only discovery of valid shipped and local engineering profiles, including their origins and input digests.

## 2. Current Behavior

Technology adapters in aidw/adapters/registry.py load bounded declarative input. The shared reader is aidw/adapters/safe_manifest.py. The existing adapter schema describes technology detection. Domain profiles require their own closed schema and do not participate in adapter evaluation.

## 3. Proposed Solution

Define schema version 1 with explicit required keys, types and closed nested objects. Key topics by stable ID. Decode strict UTF-8 with a duplicate-key hook recursively before validating structure, types, IDs, allowed fields and references. Keep a separate domain-profile loader while sharing safe reads. Enumerate shipped and local profile IDs in deterministic order. A local directory shadows a shipped ID as one unit even when invalid. Return a scoped error for an invalid effective profile. Read its declared Markdown guides as inert data. Hash an ordered sequence of relative paths and exact validated input bytes with length framing.

## 4. Affected Areas

The existing aidw adapters safe reader, a domain-profile registry and schema, registry-specific tests, and documentation of the read-only API.

## 5. Implementation Steps

- **S1:** Pin input examples and negative cases. Define the versioned schema, closed data structures and runtime validator, including duplicate JSON keys (FR-1, EC-2).
- **S2:** Add deterministic discovery, whole-profile selection, bounded regular-file reads and content digests (FR-2, FR-3, EC-1–3). Set and document limits per file, per profile and for enumeration; refuse excess explicitly.
- **S3:** Expose read-only inspection, source and validation errors. Verify absence of writes, network, execution and activation; preserve existing setup and discovery (FR-4, EC-4).

## 6. Important Technical Decisions

Keep technology adapters and domain profiles separate. Derive digests from the bytes already read through verified file handles. Use lexical relative paths and refuse symlink traversal rather than reopening a resolved path. Treat guide contents solely as untrusted reference text.

## 7. Edge Cases

Exercise shipped-only, whole local override, malformed shadow, unsafe intermediate directory, missing or oversized guide, duplicate nested key, working tree without any profiles, and stable iteration under directory reordering.

## 8. Testing Plan

Use shared valid and invalid fixtures to compare schema expectations and runtime results (AC-1). Assert precedence, stable digest and provenance including a changed guide (AC-2). Test hostile paths, invalid UTF-8 and resource bounds (AC-3). Run existing setup/discovery/approval scenarios, privacy, Ruff/Mypy, supported CI and independent path-safety review on the candidate (AC-4).

## 9. Risks and Dependencies

F1.2.1 supplies the loader pattern. Development paths in the approved spec are descriptive; use the integrated adapters package named above. Windows reparse behavior requires the existing handle checks. A file edited during inspection can yield a different subsequent digest; report the bytes actually inspected. Activation and profile-driven depth are downstream.

## 10. Expected Result

Callers can inspect available valid profiles, origins, digests and explicit per-profile errors without changing project state.
