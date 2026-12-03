# Dependencies: F2.1.1 — Declarative gate table

The approved Phase 2 roadmap gives E1.0 as the sole direct feature dependency. The following inputs are already available; no external answer is needed to draft this specification.

| ID | Type | Class | Gate | Owner | Summary |
|----|------|-------|------|-------|---------|
| DEP-1 | backend | Verified | — | Phase 1 | E1.0 core and F1.0.5 state reliability exist on the pinned development baseline. |
| DEP-2 | decision | Verified | — | Owner | D-024 accepts per-mode stage sets; only the existing feature lifecycle is implemented in F2.1.1. |
| DEP-3 | data | Verified | — | Repository | Current gate behavior, task-state schema, scenario tests, refusal goldens and public CLI/API provide the compatibility baseline. |
| DEP-4 | security | Verified | — | Repository | TD-25 approval, identity and hook protections remain mandatory; TD-19 source-authenticity limitation is separate. |

## Details

### DEP-1 — Core state and lifecycle

**Why it matters:** The table must reuse the existing lifecycle and store rather than introduce another persistence model.  
**Evidence:** Phase 2 lists E1.0 as the direct dependency; the F1.0.5 completed report and current core/store modules are present at source commit `060b54b`. This development source is unreleased and is not the installed v1.0.1 manager.  
**Resolution:** Verified for specification and planning; implementation must use the approved development baseline and revalidate if it changes.

### DEP-2 — Mode decision

**Why it matters:** D-024 defines the long-term direction but does not authorize implementing all future modes now.  
**Evidence:** D-024 is Accepted; F2.1.1 explicitly says only `feature` is defined here.  
**Resolution:** Define one table entry matching today's lifecycle. Full, decision, system-design, business-discovery, FDE and mentor/depth behavior remain later features.

### DEP-3 — Observable compatibility

**Why it matters:** The refactor is acceptable only if current gate behavior remains identical.  
**Evidence:** `aidw/core/gates.py`, `aidw/constants.py`, API/CLI, existing task records, scenario tests and golden refusals.  
**Resolution:** Treat existing valid records and public behavior as pinned inputs; use differential and scenario tests, including result ordering and refusal text where golden-covered.

### DEP-4 — Security and approval boundary

**Why it matters:** A structural gate refactor must not enable agent-initiated stage bypass, fictional approval or weakened hooks.  
**Evidence:** Existing TD-25 tests and current approval/preflight/hook behavior; TD-19 remains unresolved separately.  
**Resolution:** Preserve the current validation and explicit-owner approval gates; do not claim that a declarative table authenticates an approval source.

## Non-dependencies

F1.1.1 and F1.2.1 planning is parallel and has no direct roadmap dependency on F2.1.1. The table must not hard-code their future component or adapter interfaces. F2.1.2 events, F2.3.x trust/approval-source work, F2.7.x engineering records and later mode/depth features consume the resulting lifecycle but do not block this feature's specification.
