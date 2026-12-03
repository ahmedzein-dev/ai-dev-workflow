# Dependencies: F2.7.1 — Project-level engineering record store

The approved Phase 2 roadmap gives E1.0 as the sole direct feature dependency. The record-model decision is accepted. No external answer is needed to draft this specification.

| ID | Type | Class | Gate | Owner | Summary |
|----|------|-------|------|-------|---------|
| DEP-1 | backend | Verified | — | Phase 1 | E1.0 and F1.0.5 provide the local-first state, locking and durable per-file persistence foundation. |
| DEP-2 | decision | Verified | — | Owner | D-021 selects labelled Markdown, engine-written JSON Lines for questions, generated human views and 11 ID families. |
| DEP-3 | data | Verified | — | Repository | Current `Doc` parser, store/lock/migration code, project record model and task APIs are inspectable. |
| DEP-4 | security | Verified | — | Repository | TD-25 input checks and approved-record preservation must remain; TD-29/TD-30 and TD-19 stay separate. |

## Details

### DEP-1 — Existing core

**Why it matters:** A project-level store must build on the approved local storage and concurrency behavior.  
**Evidence:** Phase 2 lists E1.0 directly; F1.0.5 is completed in development source commit `060b54b`. The installed stable manager is v1.0.1.  
**Resolution:** Verified for specification and planning. Revalidate the implementation baseline and never assume per-file writes create a multi-file transaction.

### DEP-2 — Record-model decision

**Why it matters:** Human-readable, agent-independent records and IDs are architectural contracts.  
**Evidence:** D-021 Accepted; `ENGINEERING_INTELLIGENCE.md` section 3 names `OBJ`, `REQ`, `CON`, `ASM`, `Q`, `ADR`, `CMP`, `DGM`, `EST`, `RES`, `MET`.  
**Resolution:** Specify the storage envelope, typed validation, ID and refs representation. Domain-specific authoring, approvals, question commands, graph index and semantic checks are later features.

### DEP-3 — Existing parsing and migration surfaces

**Why it matters:** New project records must coexist with task records and future schema changes.  
**Evidence:** Existing `aidw/records/markdown.py`, `aidw/store/state.py`, `aidw/store/lock.py` and `aidw/store/migrate.py` are part of development source.  
**Resolution:** Prefer existing utilities where suitable. Engineering-store schema/version is separate from task-state schema; no production task schema-2 converter or migration of real records is implied.

### DEP-4 — Security and technical debt

**Why it matters:** A record store could persist untrusted text or modify approval evidence.  
**Evidence:** TD-25, TD-19, TD-29 and TD-30 remain distinct documented boundaries.  
**Resolution:** Validate before writing, preserve approval snapshots and task history, refuse unsafe file paths, and report limits honestly. No approval-source authentication or cross-file atomicity claim.

## Downstream, nonblocking features

F2.7.2 adds generic and decision-set approvals; F2.7.3 adds the reference index, whole-graph/dangling-ID checks and trace links. F4.1.1 owns question commands and generated `questions.md`; F4.2.1/F4.3.x, F5.1.1, F7.2.x/F7.3.1 and later phases own domain semantics. F1.1.1 component inventory is not the `CMP` architectural-record lifecycle; F1.2.1 adapter registry remains separate. These are not prerequisites for creating a safe record-store foundation.
