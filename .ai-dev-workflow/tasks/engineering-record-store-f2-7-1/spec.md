# Feature Spec: F2.7.1 — Project-Level Engineering Record Store

---

## 1. Requirements

**Goal (one sentence):** Give projects a durable, local, typed home for engineering records that outlive individual tasks and can be referenced by stable IDs.

**User story:** As an engineer working across tasks and coding agents, I want project objectives, requirements, decisions and other engineering records to remain readable, identifiable and safely stored so that later features can build trustworthy decisions and traceability without duplicating task evidence.

**Functional requirements:**
- **FR-1:** Create a project-level store rooted only at `.ai-dev-workflow/engineering/`, separate from `.ai-dev-workflow/tasks/`. Define an initial engineering-store schema version and an explicit, deterministic typed record contract for all 11 approved families: `OBJ`, `REQ`, `CON`, `ASM`, `Q`, `ADR`, `CMP`, `DGM`, `EST`, `RES`, `MET`. Each stored record has its canonical ID, family, version/schema identification, human-readable content or data, and optional `refs` of canonical IDs.
- **FR-2:** Follow D-021 storage choices and exact family paths: labelled Markdown for records people read or later approve; engine-written JSON Lines for question log entries with generated Markdown views; and `.mmd` diagram source files plus a labelled Markdown index for DGM metadata. ADR documents begin as unapproved drafts in the documented decisions path; F2.7.1 creates no frozen `approved/` snapshot or trusted approval state. EST records may store labelled inputs and an explicit `uncomputed` output status; no numeric output is presented as engine-recomputed until a separately approved computation capability exists. Generated views are reconstructible and never the authoritative log. Do not add a database, YAML parser or mandatory runtime dependency.
- **FR-3:** Provide a bounded engine API for initializing, reading, listing, creating and updating supported engineering records. Validate family, ID syntax, type-specific required structural fields, `refs` syntax, schema version, encoding and safe relative paths before persistence; reject malformed, unsupported or secret-like inputs with field-specific messages that do not echo sensitive values. Preserve readable hand-edited Markdown where safe; do not require a production UI or broad authoring commands for every family.
- **FR-4:** Assign project-wide unique IDs within each family under a project-level lock. Concurrent processes must not allocate duplicate IDs or silently overwrite a record. Monotonic IDs may have gaps after a failed operation; do not recycle a committed ID. Reads and writes must avoid following links outside the repository, including intermediate symlink directories. The API must expose a clear conflict/error when a record changes between read and update.
- **FR-5:** Reuse F1.0.5's per-file durable replacement, crash-safe temporary-file handling and lock principles as applicable. Validate before replacement; on a pre-replacement failure preserve the previous bytes, and on an indeterminate post-replacement durability failure report uncertainty and preserve recovery artifacts. Never claim a multi-file transaction. For JSONL, a torn or invalid tail must be detected and reported or recovered only through an explicit, inspectable procedure; never silently discard accepted entries.
- **FR-6:** Implement an explicit engineering-store migration interface with read-only preview as default, exact affected-file list, schema and compatibility checks, private backup before apply, verified rollback and clear failure reporting. No conversion is applied merely by reading or opening a project. Do not invent an unapproved production schema-2 converter or migrate real project records in this task. Unsupported future schemas fail read-only with an upgrade message; an empty/new store uses the initial schema.
- **FR-7:** Preserve preexisting task records, approval snapshots, histories and evidence. No current task gate becomes dependent on the new store. Existing projects without `engineering/` continue to work unchanged until the feature is explicitly used. A manually written `Approved` label on an ADR, CMP or DGM is untrusted data, not an engine approval; the supported API must not create a falsely approved record. The store supplies basic ID and `refs` data for later F2.7.2 approvals and F2.7.3 reference-index checks; it does not enforce full graph integrity or decision semantics yet.
- **FR-8:** Keep the implementation deterministic, local-first, agent-independent, Python 3.9-compatible and usable on Linux, macOS and Windows. Use synthetic fixtures and isolated temporary repositories for corruption, migration and fault-injection tests.

**Out of scope (do NOT build):**
- Generic/decision-set approvals, frozen ADR approval snapshots or authenticity proof (F2.7.2, F2.3.x, TD-19); no new approval gate for these records.
- Reference index, whole-graph dangling-ID checks and traceability rules (F2.7.3), requirement discovery and question-answer commands (Phase 4), ADR lifecycle (Phase 5), diagram generation, estimate recomputation, research verification or outcomes analytics.
- A production schema-2 converter, real-project migration, complete persistence redesign, cross-file atomic transactions (TD-29), direct-writer trust-boundary redesign (TD-30), dashboard or remote service.
- Converting F1.1.1 source-component inventory into `CMP` architecture records or coupling the store to F1.2.1 technology adapters.

---

## 2. Edge Cases

| ID | Scenario | Expected Behavior |
|----|----------|-------------------|
| EC-1 | Existing project has tasks but no engineering store | Existing tasks and commands behave as before; no implicit migration or new required records. |
| EC-2 | Two agents allocate or update the same family concurrently | IDs remain unique; one conflicting update is refused or retried after re-reading, never silently lost. |
| EC-3 | Write fails before replacement or after replacement before durability is certain | Previous bytes remain on pre-replacement failure; indeterminate result is reported honestly with inspectable recovery evidence. |
| EC-4 | A project record or an intermediate path component is a symlink outside the repository | Refuse the read/write before escaping the repository; do not modify the target. |
| EC-5 | Unknown family, malformed ID/ref, unsupported schema, malformed Markdown or invalid JSONL tail | Refuse with actionable, non-secret-leaking diagnostics; do not guess a conversion or discard historical data. |
| EC-6 | An existing reference points to a record that is absent or later removed | The canonical reference is retained; whole-graph/dangling-ID validation waits for F2.7.3 and no false claim of validation is made. |
| EC-7 | A question log write succeeds but its generated Markdown view update fails | The log remains authoritative; the view is reported stale and can be safely regenerated without losing entries. |
| EC-8 | A migration preview is requested with no registered converter | Show no available conversion and no changes; apply refuses. A chosen rollback refuses if current bytes differ from the expected migrated result. |
| EC-9 | A person edits a labelled Markdown document between read and update | Detect the content change and refuse stale replacement; preserve the person's edit. |
| EC-10 | The record contains a synthetic secret-like value in an ID, ref or persisted field | Reject before persistence according to existing scanner limits; do not claim universal credential detection. |
| EC-11 | An ADR, CMP or DGM draft carries an `Approved` label without verifiable approval | Preserve readable data when safe, but report the status as unverified and do not create an approved snapshot or satisfy a gate. |
| EC-12 | An EST draft asserts a numeric engine output, or a DGM source uses a path other than the documented `.mmd` location | Reject an asserted computed-output write through the supported API; if a safe hand-edited EST is read, label its output unverified rather than engine-recomputed. Refuse a wrong DGM path before persistence; preserve valid `.mmd` source and index as distinct surfaces. |

---

## 3. Constraints (must NOT change)

- **Protected files / modules:** Historical task records, approved snapshots, TD-25 evidence, stable v1.0.1 installation, published release and unrelated roadmap files.
- **Public contracts:** Existing task-state schema-1 and CLI/API behavior, F1.0.5 locking/migration guarantees and D-021's project path, record families and storage choices.
- **Allowed packages:** Python 3.9 standard library and existing development/test tools; no new mandatory runtime dependency.
- **Architecture:** A separate `engineering/` store with a small typed API that uses existing safe IO primitives where suitable. Human-readable Markdown is authoritative for its record families; `questions.jsonl` is authoritative for Q entries, and generated views are derived. Avoid duplicating task persistence or approval engines.
- **Security and evidence:** Apply TD-25-style validation at supported API boundaries, constrain every path within the repository, protect concurrent updates and disclose F-9 pattern-scanner limits. Direct internal writes remain TD-30; approval-source authenticity remains TD-19; per-file durability does not settle TD-29.
- **Scope:** Only minimal store foundation and tests/docs needed for F2.7.1. Domain workflows belong to the named downstream features.
- **If anything is unclear:** Present a material storage or migration conflict for approval instead of applying an undocumented conversion to real records.

---

## 4. Acceptance Criteria

- **AC-1:** Given a fresh isolated project, when each of the 11 families is created, read and listed through the supported API, then its canonical ID, type, structural fields and `refs` round-trip deterministically in the D-021 location/format, including DGM `.mmd` plus index, draft ADR and uncomputed EST.
- **AC-2:** Given an existing schema-1 task project without `engineering/`, when ordinary task commands run, then existing task behavior and records remain unchanged; the new store is created only by explicit use.
- **AC-3:** Given invalid family, ID, refs, field shape, schema, unsafe path, or synthetic secret-like input, when the API is invoked, then no affected record is persisted and the error identifies the field without exposing the rejected value.
- **AC-4:** Given simultaneous processes and an intervening manual edit, when IDs are allocated or records updated, then no duplicate ID, lost update or silent overwrite occurs; failure/uncertainty is explicit.
- **AC-5:** Given injected write failures, crashes, invalid JSONL and stale generated views in isolated repositories, when recovery is attempted, then accepted records are preserved, uncertain outcomes are reported and views can be rebuilt from the authoritative log.
- **AC-6:** Given migration preview, unsupported schema, apply without registered converter and verified rollback scenarios, when run in isolated fixtures, then preview changes nothing, unsafe apply refuses, backups and fingerprints are checked, and a changed-current rollback never overwrites newer evidence.
- **AC-7:** Given current task approval records and TD-25 regression cases, when the final source is tested, then approval snapshots and task histories are unchanged, identity validation remains early, and no new engineering record is silently treated as approved.
- **AC-8:** Given Python 3.9 and 3.13 on Ubuntu, macOS and Windows, when unit, concurrency, fault-injection, compatibility, Ruff, Mypy and privacy checks run against the final source, then exact results are reported and no new changed-code diagnostics are introduced.
- **AC-9:** Given an independent read-only audit, when the final store diff is reviewed, then the reviewer confirms the approved D-021 layout, no false ADR/diagram approval or recomputed estimate claim, local-first/safe-write behavior, honest migration limits and separation from F2.7.2/F2.7.3/TD-19/TD-29/TD-30.

**Done when:**
- [ ] All 11 record families have an initial typed schema, safe storage and deterministic API behavior satisfying FR-1 through FR-8 and EC-1 through EC-12.
- [ ] Backward compatibility, concurrency, crashes, explicit migration/rollback, TD-25 and security boundaries are covered with actual evidence on the exact final source.
- [ ] Python 3.9/3.13, supported-platform CI, Ruff, Mypy and privacy results are recorded with their actual outcomes and no new diagnostics.
- [ ] Independent audit and acceptance matrix are complete; no generic approval, trace-graph, production schema-2 conversion or multi-file transaction is claimed.
