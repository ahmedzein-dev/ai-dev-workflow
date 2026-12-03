# Dependencies: F1.1.1 — Component discovery

| ID | Type | Class | Gate | Owner | Summary |
|----|------|-------|------|-------|---------|
| DEP-1 | other | Verified | | Development | F1.0.4 engine API predecessor is completed; current `discover_setup` and `init --discover` contracts are inspected. |
| DEP-2 | data | Verified | | Development | `project_files()` already uses `git ls-files -co --exclude-standard -z`: tracked files plus eligible untracked files, excluding ignored untracked paths. |
| DEP-3 | decision | Verified | | Owner | Approved Phase 1 roadmap requires bounded, ignore-aware discovery with evidence and confidence, while preserving root single-tech recommendations and confirmation. |
| DEP-4 | decision | Verified | | Owner at spec review | Owner approved spec SHA-256 `b4471fc12d5616f9d52fbdaeaed56e4ade474215781b05604ab1469d5b9aca8f` and accepted additive component representation, deterministic grouping, eligible untracked files and the external root-symlink safety exception. |
| DEP-5 | other | Non-blocking | | Integration owner | F1.2.1 adapter registry is separately preparable; a shared component-root/evidence contract is needed before concurrent implementation in detector/setup files. It is not a predecessor of F1.1.1. |
| DEP-6 | platform | Verified | | Development | Python 3.9+ and standard-library-only installed skill, current Git inventory, and Linux/macOS/Windows compatibility are project constraints. |
| DEP-7 | backend | Not applicable | | | This is local repository inspection; it needs no remote API, service contract or network access. |

## Details

### DEP-1 — Existing engine contract

F1.0.4 is recorded complete. `aidw/api.py::discover_setup()` delegates to `core/setup.py::discover_project()`. Existing `suggested_checks`, CLI/API parity and root project fixtures are protected behavior. F1.1.1 must not silently change configured checks.

### DEP-2 — Eligible file policy

The current setup considers tracked files and untracked files that Git does not exclude. This matters for a first `init --discover` before a developer commits a manifest. The formal spec carries this policy forward: ignored **untracked** files remain excluded; a tracked file is not discarded merely because a later ignore rule matches it. Symlinks and paths outside the repository must not be followed. A documented finite traversal/read bound is proposed; if it limits coverage, the result must say so. No new user-facing tuning knob is assumed.

### DEP-3 — Roadmap scope

`docs/roadmap/phases/PHASE_01.md` E1.1/F1.1.1 and `TARGET_ARCHITECTURE.md` §4.2 define evidence-backed component discovery. TD-04 records the root-only blind spot. TD-03 (silent duplicate check-ID loss) remains a distinct later F1.1.3 fix. F1.1.2 owns the comprehensive detection report; F1.2.1/F1.2.2 own adapters; F1.4.1 owns schema-2 component configuration.

### DEP-4 — Proposed public representation and grouping

The target architecture sketches `{path, technologies, frameworks, package manager, evidence[], confidence}` but does not freeze a concrete API schema. The spec proposes deterministic repository-relative component records and a compatible presentation path. The actual owner message headed “AIDevWorkflow — Consolidated Approvals, MUR Acceleration & Continuous Execution” explicitly approved the exact spec fingerprint and accepted the representation and safety interpretation. The installed v1.0.1 engine recorded that approval and froze `approved/spec.v1.md`. The separate implementation plan still requires owner approval.

### DEP-5 — Integration coordination

F1.1.1 and F1.2.1 can be specified independently. Their future implementations may both touch `aidw/adapters/detect.py` and `aidw/core/setup.py`; the integration owner should freeze a narrow root/evidence interface before those edits are merged. This task does not approve or implement F1.2.1.

### DEP-6 and DEP-7 — Environment and external services

The existing project runs on Python 3.9 and 3.13 across Ubuntu, macOS and Windows. No runtime package, network call, cloud service or remote API is needed for component discovery. The final code will require the project's normal unit, compatibility, privacy and CI verification after implementation approval.
