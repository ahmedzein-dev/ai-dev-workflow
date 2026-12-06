# Feature Spec: Practical MVP roadmap reconciliation

---

## 1. Requirements

This change adds no user-visible command, interaction or effort. It edits roadmap documents and data and adds one
recount test. A simpler alternative, only changing the `mvp` flags, was rejected because six MVP features would then
depend on deferred ones and the design capabilities the owner requires would have no acceptance criteria.

**Goal (one sentence):**
The roadmap states the owner-approved Practical MVP of 64 features consistently in every representation, with every
dependency conflict resolved, the deferred guarantees disclosed and history preserved.

**User story:**
As a project owner, I want the roadmap, its data file and its decisions to describe the same 64-feature MVP so that the next implementation specs start from verified prerequisites and no essential guarantee is silently lost.

**Functional requirements:**
- **FR-1:** In `docs/roadmap/roadmap-data.js` exactly 64 features carry `mvp: true`: the 24 completed MVP features, the 13 Bundle 1 features, the 12 Bundle 2 features, the 8 Bundle 3 features and the 7 Bundle 4 features listed in Appendix A, including F4.1.3. The 21 features listed in Appendix B carry no MVP flag. The total stays 239 and no feature status or priority changes.
- **FR-2:** Phase files `PHASE_01.md` to `PHASE_05.md` mark the same 64 features in an MVP column (added to Phases 1 and 2), and the phase MVP counts read 15, 14, 11, 13 and 11. `MASTER_ROADMAP.md`, `PROGRESS.md`, `roadmap.html` and `roadmap-data.js` (English and Arabic text) show MVP progress as 24 / 64 with the previous 84 recorded as superseded history.
- **FR-3:** `DECISIONS.md` gains D-047 (Practical MVP: 64 features, 21 deferrals, F4.1.3 advanced, design capabilities carried by existing features) and D-048 (Option A: expanded events, hash-chained event log and generalized corruption recovery deferred), both Accepted by the owner on 2026-12-06. D-030 and D-046 keep their text and receive a status line naming the decision that supersedes them in part. D-046's slices stay valid; its "Phase 4–5 engineering knowledge" slice is reconciled by the bundle order in D-047.
- **FR-4:** The six dependency conflicts are resolved exactly as Appendix C states, by editing `Depends on` values and acceptance text of F2.2.2, F2.5.1, F2.6.3, F1.6.1, F1.6.3 and F5.6.1. Each case dropped from an MVP feature is added as an acceptance criterion of the deferred feature that owns it (F2.4.1, F2.4.2, F1.1.3, F1.4.1, F1.2.3, F1.2.5, F5.3.3). Dependencies of later phases on deferred features, including the Phase 6 and Phase 9 citations of F2.4.1, stay unchanged.
- **FR-5:** The design and cross-disciplinary acceptance criteria in Appendix D are added to the named existing features and to their phase acceptance criteria. They require professional, visually coherent and usable UI when the user delegates design responsibility, and place rendered-interface verification in the existing TESTING and AUDIT stages, not only in an evaluation fixture. No new feature ID, mode, engine, command or approval stage is created.
- **FR-6:** The deferred guarantees are disclosed: `TECHNICAL_DEBT.md` gains TD-31, `RISK_REGISTER.md` gains R-29, `docs/security.md` gains a limitation row, and the `CHANGELOG.md` 1.0.3 entry gains its release date and the owner-accepted limitations of UXR-6. Each states that the MVP provides no event-log tampering detection and no generalized corruption recovery, and that approvals, approved snapshots, locks, state validation and revision-bound evidence stay in force.
- **FR-7:** `tests/test_roadmap_data.py` is a permanent consistency test that does not hard-code the number of completed features. It derives every count from the feature statuses and fails if the total is not 239, the flagged set differs from the 64 IDs of Appendix A, the Appendix B IDs are flagged, the documented counts in `PROGRESS.md`, `MASTER_ROADMAP.md`, `roadmap.html` and both languages of `roadmap-data.js` differ from the derived counts, an MVP feature depends, directly or through an epic range, on a feature that is neither MVP nor completed, or the dependency graph of MVP features has a cycle or a self-dependency. A feature completing later needs no test change. The reconciliation-time facts (24 completed MVP features, no status changed against `593b295`) are verified once by a recorded command in `verification.md`, not by the permanent test.
- **FR-8:** History is preserved. Earlier `PROGRESS.md` log entries, decision text and the 84-feature baseline remain readable, and every changed statement about MVP size is dated and names D-047.

**Out of scope (do NOT build):**
- [ ] Implementing any roadmap feature, including F2.7.2 integration and the Bundle 1 features
- [ ] New engine code, commands, workflow modes, approval stages or profiles
- [ ] Changing feature IDs, statuses, priorities, efforts or the 239-feature master list
- [ ] Rewriting or deleting earlier progress entries or decision text
- [ ] Tagging, publishing or installing a release
- [ ] Starting F2.7.2 integration rehearsal, Bundle 1 or any other MVP feature: this authorization covers planning and roadmap reconciliation only, and the task stops when it closes. A new owner instruction is required for any feature work

---

## 2. Edge Cases

| ID | Scenario | Expected Behavior |
|----|----------|-------------------|
| EC-1 | A dependency names an epic or a range such as `E2.3–E2.6` | The recount test expands it to every feature in the range and reports each non-MVP, non-completed member by ID |
| EC-2 | F4.1.3 is today a P1 feature outside the MVP | It keeps priority P1 and gains the MVP flag; the test accepts a P1 MVP feature |
| EC-3 | `roadmap.html` or the Arabic text in `roadmap-data.js` still shows 84 | The recount test fails on any remaining current-state occurrence of 84 outside dated history lines |
| EC-4 | A deferred feature keeps its planned status | It stays `planned` in the master list and gains the moved acceptance criteria; the one-time comparison with `593b295` fails if any status changed |
| EC-5 | A later edit adds an MVP feature that depends on a deferred one | The test fails and names both IDs |
| EC-6 | A history line says "84 MVP features" | It is left unchanged and a dated note names D-047 as the current definition |
| EC-7 | The `CHANGELOG.md` edit changes the heading of 1.0.3 | `tools/check_version_consistency.py --release --release-version 1.0.3` still passes |
| EC-8 | A feature completes after this task closes | The permanent test derives the new counts and passes without modification while the documented counts match |
| EC-9 | An edit makes F1.6.3 depend on itself or creates a loop between documentation and validation | The permanent test names the cycle and fails |

---

## 3. Constraints (must NOT change)

- **Protected files / modules:** everything under `skills/` and `.ai-dev-workflow/tasks/` of other tasks; approved snapshots; the `.ai-dev-workflow/config.json` and templates of the project.
- **Public contracts:** the layout of `roadmap-data.js` (`window.ROADMAP` fields, feature `id`, `st`, `pri`, `dep`, `mvp`) and the section structure of the phase files.
- **Allowed packages:** the Python standard library only. No new packages.
- **Architecture:** unchanged; the roadmap documents describe it, they do not alter it.
- **Scope:** files under `docs/roadmap/`, `docs/security.md`, `CHANGELOG.md` and `tests/test_roadmap_data.py` only.
- **If anything is unclear:** stop and ask. Do not guess.

---

## 4. Acceptance Criteria

- **AC-1:** Given the repository after the change, when the test parses `roadmap-data.js`, then it finds 239 features, exactly the 64 features of Appendix A flagged MVP, the 21 features of Appendix B unflagged, and counts derived from statuses equal to every documented count. When the recorded one-time command compares with `593b295`, then it reports 24 completed MVP features and no changed status.
- **AC-2:** Given every MVP feature, when the test expands its `dep` entries including epic ranges, then each dependency is MVP or completed, no cycle or self-dependency exists, and there are no waivers.
- **AC-3:** Given the six conflicts C-1 to C-6, when the phase files are read, then each MVP feature shows its new `Depends on` and acceptance text, and the deferred owner feature lists the criterion that moved to it.
- **AC-4:** Given the design requirements of the owner, when the phase files are read, then every Appendix D criterion appears under its named feature and in the phase acceptance list, and no feature ID is added. The F3.2.2 and F5.5.1 criteria state the delegated-design requirement and the rendered-verification rules of Appendix D.
- **AC-5:** Given the documents that state MVP size, when each is searched for the current MVP count, then `MASTER_ROADMAP.md`, `PROGRESS.md`, `roadmap.html` and both languages in `roadmap-data.js` show 64 and 24 / 64, and any 84 appears only in dated history or the D-047 supersession note.
- **AC-6:** Given the deferred guarantees, when `TECHNICAL_DEBT.md`, `RISK_REGISTER.md`, `docs/security.md` and `CHANGELOG.md` are read, then each states that the MVP provides no event-log tampering detection and no generalized corruption recovery, and the 1.0.3 entry lists the UXR-6 accepted limitations.
- **AC-7:** Given the final diff, when it is compared with `593b295`, then only the paths in Constraints changed, no file under `skills/` changed, and `check`, `unit` and `privacy` pass on the final code.

**Done when:**
- [ ] All requirements implemented
- [ ] All edge cases handled as specified
- [ ] Required tests pass
- [ ] The independent audit reports no open Critical or Important finding

---

## Appendix A — The 64 MVP features

Completed (24): F1.0.1, F1.0.2, F1.0.3, F1.0.4, F1.0.5, F1.0.6, F1.1.1, F1.2.1, F1.7.3, F2.1.1, F2.3.1, F2.6.1, F2.7.1, F3.1.1, F3.1.2, F3.2.1, F3.3.1, F3.3.2, F3.3.3, F3.3.4, F3.4.1, F4.1.1, F4.3.1, F4.3.3.

B1 Discovery (13): F2.7.2, F1.1.2, F1.7.1, F1.7.2, F3.1.3, F3.2.2, F4.1.2, F4.1.3, F4.1.4, F4.2.2, F4.4.1, F4.4.2, F5.5.1.

B2 Decisions (12): F2.7.3, F4.2.1, F4.3.2, F4.3.4, F5.1.1, F5.1.2, F5.2.1, F5.2.2, F5.2.3, F5.3.1, F5.3.2, F5.5.2.

B3 Trust (8): F2.3.2, F2.3.3, F2.5.1, F2.5.2, F2.5.3, F2.6.2, F2.6.3, F2.2.2.

B4 Release (7): F1.6.1, F1.6.3, F3.4.2, F1.7.4, F4.5.1, F5.6.1, F5.6.2.

Order: bundles run B1 to B4; a mandatory security or correctness prerequisite overrides the order; the supervised practical evaluation of B2 may start once its safety prerequisites (F2.3.2, F2.6.2, F2.5.1, F2.5.2) are in place.

## Appendix B — The 21 deferred features (kept in the master roadmap, status planned)

F1.1.3, F1.2.2, F1.2.3, F1.2.4, F1.2.5, F1.3.1, F1.3.2, F1.3.3, F1.4.1, F1.4.2, F1.5.1, F1.5.2, F1.5.3, F1.6.2, F2.1.2, F2.2.1, F2.2.3, F2.2.4, F2.4.1, F2.4.2, F5.4.1.

## Appendix C — Dependency changes and waivers

| # | Feature | Current `Depends on` | New `Depends on` and text change | Criterion moved to |
|---|---|---|---|---|
| C-1 | F2.2.2 CI recipe | F2.4.1 | F1.0.4. The recipe runs `check` and `outcome`, which verify task records today. Event-chain verification is not part of the MVP recipe | F2.4.1: the recipe also verifies the event chain |
| C-2 | F2.6.3 security suite | E2.3–E2.6 | F2.3.2, F2.3.3, F2.5.1, F2.5.2, F2.5.3, F2.6.1, F2.6.2. The suite lists forged approval, edited state, stale-evidence replay, unconfirmed command, path traversal and ReDoS limits; the broken-chain case is removed | F2.4.1 (broken chain), F2.4.2 (guided recovery) |
| C-3 | F2.5.1 Evidence v2 | E1.2 | F1.2.1. Tool versions come from the adapter registry's detected tools | F1.2.2–F1.2.5 add adapter-specific versions |
| C-4 | F1.6.1 fixtures | E1.1–E1.4 | F1.1.1, F1.1.2, F1.2.1. Verified subset: single-component fixtures for Flutter, Node/React, Python/FastAPI and Go CLI, each detected by existing adapters. One multi-component fixture (Flutter, React, Node) is used only to test detection reporting (F1.1.1, F1.1.2) and the existing behavior for duplicate check IDs across components (TD-03): the test asserts a refusal or the documented TD-03 limitation, never complete multi-component support. If the existing code shows neither, the finding goes to the owner and the MVP is not expanded. Terraform, Docker and project-local-adapter fixtures are removed | F1.1.3 (component-scoped check IDs, TD-03 fix), F1.4.1 (multi-component configuration), F1.2.3 (Terraform, Docker), F1.2.5 (project-local adapter) |
| C-5 | F5.6.1 Scenarios B, G, H | E5.1–E5.3 | F5.1.1, F5.1.2, F5.2.1, F5.2.2, F5.2.3, F5.3.1, F5.3.2. Scenario G uses staleness and the ADR lifecycle history; supersede chains are not required | F5.3.3: supersede chains keep full history in Scenario G |
| C-6 | F1.6.3 docs | all | Every Appendix A feature except F1.6.3 itself and F5.6.2. F5.6.2 (Gate A) gains F1.6.3 in its `Depends on`, so documentation precedes the final validation gate. Documentation of deferred features ships with them | each deferred feature's documentation criterion |

Waivers: none. Any edge from an MVP feature to a deferred feature, any cycle and any self-dependency fails the permanent test. Order check: F1.6.3 depends on F1.6.1, F3.4.2, F4.5.1, F5.6.1 and the other Appendix A features; F5.6.2 depends on F1.6.3; nothing depends back on F5.6.2.

## Appendix D — Design and cross-disciplinary acceptance criteria (added to existing features)

| Feature | Added acceptance criterion |
|---|---|
| F3.2.2 frontend and mobile profiles | Each profile lists topics, each with a question, a finding type and a verification method, for: review of the existing UI before changes; user flows and information architecture; visual design (hierarchy, spacing, typography, colour, consistency with the project's design system); interaction states (default, focus, pressed, disabled, loading, empty, error, offline, permission, success); accessibility (contrast, target size, text scaling, focus order, screen-reader labels, reduced motion, right-to-left layout and localization); responsive behaviour. Every topic cites established guidance by name (for example WCAG 2.2, Nielsen's usability heuristics, the platform's design guidelines). Instructions require reuse of the existing design system and components, and a new visual language only with approval. When the user delegates design responsibility, the instructions require a professional, visually coherent and usable interface that preserves the existing design system, accessibility, interaction states and responsive behavior, and stay inside the approval boundaries: no new visual language, dependency or scope without approval. Rendered-interface verification belongs to TESTING: screenshots at declared viewport sizes and an accessibility scan run as configured required checks; the matrix records visual verification separately from code tests, and unavailable visual evidence is recorded as Not Verified or Blocked with the reason, never Passed |
| F3.1.3 topic applicability | A task whose planned paths or recorded intent touch UI marks the design topics applied; marking one not applicable needs a recorded reason; Quick depth does not remove them |
| F4.2.2 discovery instructions | Discovery for UI work includes reviewing supplied designs or existing screens before implementation and a design interview (users, task, flows, states, content, constraints). Each problem found is recorded with the principle it breaks, its severity and a proposed fix, as a ledger question, assumption or finding |
| F4.4.1 discovery in the feature workflow | For UI work only questions that code, design files or records cannot answer are asked; derived answers cite the screen or file |
| F4.4.2 unknown-answer protocol | Missing information owned by a designer, backend developer, product owner, QA, DevOps or security is recorded as a ready-to-forward message with context, exact missing items, why they matter, options with effects and a recommendation, following the existing backend-message pattern |
| F5.5.1 partner behaviour | Recommendations on UI or engineering choices state alternatives, trade-offs, claim types and how each will be verified; the agent does not present its own UI output as verified until the rendered result has been checked. When design is delegated, the agent produces a coherent, usable interface, reports problems it finds with the principle broken and severity, and reports unavailable visual evidence honestly. AUDIT reviews the rendered evidence next to the code diff and records a finding when a UI change has none |
| F4.5.1 Scenario A | A UI variant of the fixture shows missing states found in a supplied design, a designer message and a backend message produced, and no derivable question asked |
| F5.6.1 evaluation fixtures | A UI fixture exercises the lifecycle rules of F3.2.2 and F5.5.1 end to end and records the rendered-result check (screenshots at declared viewport sizes and an accessibility scan, run as configured checks) as required checks with evidence, kept apart from code-test results; per the UXR-6 limitation, optional or supplemental checks alone never establish the criterion |
| F3.4.2 docs | The profile guide documents the design topics and how to write a designer message |
