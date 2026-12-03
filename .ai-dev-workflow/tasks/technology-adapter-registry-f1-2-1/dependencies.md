# Dependencies: F1.2.1 — Declarative technology adapter registry

Owner authorization provenance: the actual message headed `AIDevWorkflow — UX-B Plan Approval, MUR Review & Accelerated Execution`, section 3, says for F1.2.1: “Proceed with formal task preparation concurrently.” This permits discovery and specification preparation. It is **not** approval of this specification or any implementation plan.

A later actual owner message headed `AIDevWorkflow — Consolidated Approvals, MUR Acceleration & Continuous Execution` explicitly approved this specification's SHA-256 `a3919a6a43926a1d72dd3fa8bac4eebff43c97e9048e6c3d87c94ee8cd6d1763`. The installed v1.0.1 engine recorded that approval and froze `approved/spec.v1.md`. It did **not** approve the implementation plan.

| ID | Type | Class | Gate | Owner | Summary |
|----|------|-------|------|-------|---------|
| DEP-1 | other | Verified | | Project | F1.0.4 engine API is the sole formal predecessor and is completed in this development baseline. |
| DEP-2 | decision | Verified | | Owner | D-003 accepts declarative JSON adapters and defers executable plugins to Phase 7. |
| DEP-3 | platform | Verified | | Owner | D-012 keeps Python 3.9 for v1.x, so `toml_has` needs a small tested reader without `tomllib` as a minimum dependency. |
| DEP-4 | other | Verified | | Project | Root-level `init --discover` recommendations, IDs, commands and confirmation behavior are current compatibility inputs. |
| DEP-5 | other | Non-blocking | | F1.1.1 owner | Component roots and eligible-file/evidence interfaces should be coordinated with F1.1.1 before concurrent implementation; F1.1.1 is not a formal predecessor of F1.2.1. |
| DEP-6 | other | Non-blocking | | Integration owner | F1.2.2 conversion and F1.2.5 project-local adapters are downstream tasks, not current functionality. |
| DEP-7 | security | Verified | | Project | Current project guarantees forbid executing adapter-provided code or silently running proposed check commands. |
| DEP-8 | other | Non-blocking | | F1.2.2 owner | Exact conversion parity may expose expressiveness gaps in the five approved operators; do not add operators or weaken goldens silently. |

## Details

### DEP-1 — Engine API predecessor

Phase 1 lists F1.0.4 as F1.2.1's only feature dependency. F1.0.4 is closed with recorded limitations; its CLI/API and approval behavior must be preserved. This permits specification work without waiting for F1.1.1.

### DEP-2 — Declarative trust boundary

Accepted D-003 chooses reviewable JSON and a small condition language. Executable plugins belong to a later phase. The adapter registry must treat data as data; imported Python, shell evaluation, network fetches, and automatic check execution are outside this feature.

### DEP-3 — Python and TOML

Accepted D-012 retains Python 3.9. The standard library lacks `tomllib` there. A bounded, independently tested TOML key-presence reader is part of implementing the approved `toml_has` operator; no new mandatory package is assumed. The spec must say what input it recognizes and how unsupported or malformed input is reported.

### DEP-4 — Existing setup behavior

`aidw/adapters/detect.py` currently constructs root-level suggestions, and `aidw/core/setup.py` exposes them through `init --discover`. `tests/test_setup.py` pins Flutter, Node, Python, ordering, evidence and confirmation behavior. F1.2.1 introduces a registry without converting or altering those suggestions; F1.2.2 owns output equivalence after conversion.

### DEP-5 — Component interface coordination

F1.1.1 defines component discovery; F1.2.1 can define its loader independently. Before both are implemented concurrently, agree on repository/component root, eligible-file set, relative evidence and ordering contracts so the two implementations compose. This is an integration coordination item, not a new owner approval gate.

### DEP-6 — Downstream boundaries

F1.2.2 ports 11 existing ecosystems after both F1.1.1 and F1.2.1. F1.2.5 later adds project-local JSON adapters and their trust/precedence rules. F1.2.4 owns manifest-diff readers; F1.4.1 owns schema-2 config and `cwd`. None is silently delivered or required to approve this specification.

### DEP-7 — Safety and consent

The current setup path shows suggested commands before the user chooses checks. The registry may describe recommendations, but loading or evaluating an adapter must not install, run or persist any suggested command. Security, privacy and TD-25 protections remain in force.

### DEP-8 — Later conversion parity

Current `detect.py` includes conditional logic beyond simple file existence, including Flutter detection from a whitespace-tolerant `pubspec.yaml` pattern and package-manager choices. F1.2.1 supplies a bounded data language and proves its own semantics; F1.2.2 must separately demonstrate exact root-level parity. If a real parity case cannot be expressed with the approved format, the owner should review a targeted format revision rather than accept a weakened golden or silently add executable behavior.
