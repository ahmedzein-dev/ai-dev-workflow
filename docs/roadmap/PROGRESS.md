# Progress

The log of where the roadmap stands, updated only from recorded evidence (task reports, test runs, CI). Newest
entries first. Feature statuses live in [roadmap-data.js](roadmap-data.js); this file explains them.
Regenerate current counts with `python3 tools/sync_roadmap_counts.py --write`. Enable the repository’s
local staged count check with `git config core.hooksPath .githooks` if no other hook path is configured,
or call `python3 tools/sync_roadmap_counts.py --staged` from the existing hook.

## Now

| | |
|---|---|
| Phase | 1 — Foundations & universal technology support (in progress) |
| Done in Phase 1 | F1.0.1 self-hosting setup · F1.0.2 dev tooling · F1.0.3 engine package · F1.0.4 engine API (Completed with Limitations) · F1.0.5 state store reliability (Completed; CI 7/7 at `e08a0fa`) · F1.0.6 version consistency (Completed) · F1.1.1 component discovery · F1.2.1 adapter registry · F1.7.3 complexity review (all Completed) |
| Security status | TD-25 closed — Completed with Limitations; v1.0.1 published and verified, user-level installation verified, fix integrated into `main`. F-9 remains Deferred; TD-29 and TD-30 remain open |
| Roadmap status | Final revised Master Roadmap approved by the owner on 2026-11-23; D-041–D-045 accepted with their recorded clarifications. Evaluation outcomes remain unproven |
| Current release | v1.0.2 published and verified in the user-level installation. Early supervised use for owner-controlled Flutter and Python projects |
| Phase 2 work under D-046 | F2.7.1 engineering record store · F2.1.1 declarative gate table · F2.6.1 threat model · F2.3.1 approval channel and identity (all Completed) |
| MVP progress | **52 / 62** (D-049 recalculation at the historical accepted **52 / 64** baseline) |
| Release | v1.0.4 published 2026-12-08 (tag on `0f1e8aa`); installed managing engine v1.0.4. v1.0.3 was published 2026-12-06 |
| Authorization boundary | Bundle 1 is authorized by the owner (2026-12-08); each feature still needs its own approved specification and plan. No release after v1.0.4 is authorized. See [HANDOVER.md](HANDOVER.md) |
| Blockers | TD-19 remains open |

## Phase progress

Counted in features (F-IDs); `done` only with recorded evidence. Numbering after the ORE integration (D-031);
history in MASTER_ROADMAP §9.

| Phase | Features done / total | MVP done / total | Status |
|---|---|---|---|
| 0 | 15 / 15 | — | Done |
| 1 | 12 / 29 | 12 / 15 | In progress |
| 2 | 9 / 20 | 9 / 12 | In progress under D-046 |
| 3 | 10 / 13 | 10 / 11 | In progress under D-046 |
| 4 | 12 / 13 | 12 / 13 | In progress under D-046 |
| 5 | 9 / 14 | 9 / 11 | In progress under D-049 |
| 6 | 1 / 20 | — | Planned (ORE v1); F6.0.2 done early for D-037 |
| 7 | 0 / 15 | — | Planned |
| 8 | 0 / 8 | — | Planned |
| 9 | 0 / 8 | — | Planned |
| 10 | 0 / 11 | — | Planned (ORE advanced) |
| 11 | 0 / 18 | — | Planned |
| 12 | 0 / 10 | — | Planned |
| 13 | 0 / 6 | — | Planned |
| 14 | 0 / 10 | — | Planned |
| 15 | 0 / 5 | — | Planned |
| 16 | 0 / 7 | — | Planned |
| 17 | 0 / 6 | — | Planned |
| 18 | 0 / 3 | — | Future (study) |
| 19 | 0 / 8 | — | Planned (checklist from v1.1) |

## Log
<!-- current-roadmap-count --> Current Practical MVP: 52 / 62.

### Bundle 1 qualification

On 2026-12-14 the tracker advances three features from planned to in progress. No new completion is counted. The local verification of source `138d3cf` is recorded in `a195885`. Keep that result bound to its original source.

| Feature | Open task | Remaining acceptance work |
|---|---|---|
| F2.5.3 | [Evidence corrections](../../.ai-dev-workflow/tasks/evidence-validity-corrections-f2-5-3/verification.md) | Finish the correction matrix, hosted AC-11 and lifecycle. The earlier task remains closed with limitations. |
| F2.2.2 | [Record CI](../../.ai-dev-workflow/tasks/recovery-b1-isolated-ci/verification.md) | Exercise the actual pull request event and record DW-2. |
| F2.6.3 | [Security](../../.ai-dev-workflow/tasks/recovery-b1-f263/verification.md) | Verify native Windows access controls and hosted results, then finish S5, audit and closure. |

### 2026-12-10 — Product Experience Recovery scope approved

- D-049 removes F2.3.2 and F2.3.3 from the default scope. The historical accepted 52/64 recalculates to 52/62 without a new completion. Product Experience Recovery and minimum client-contract validation remain release acceptance conditions.
- Remaining: F2.5.3, F2.6.3, F2.2.2, F1.6.1, F1.6.3, F1.7.4, F3.4.2, F4.5.1, F5.6.1 and F5.6.2. F2.3.2 stays Blocked and DEP-4 postponed. The advanced candidate remains isolated and unqualified for supported shipment.

### 2026-12-10 — F2.5.1 evidence v2 closed (MVP 52 / 64)

- F2.5.1 (task `evidence-v2-f2-5-1`, Completed; CI 7/7 on `77a0719`, run 48550569135): `environment` recorded before execution (HEAD, OS, engine Python, tool versions the project declares, never probed), the runner's output digest, optional `run --keep-log` redacted logs outside the project (20 kept per project), and the TD-39 step-attribution warning. Golden diff approved by the owner before verification (only `run --keep-log`). Independent review: 12 findings, 8 fixed, 4 Minor deferred.
- Remaining MVP features: 12 (F2.5.3, F2.6.3, F2.3.2, F2.3.3, F2.2.2, F1.6.1, F1.6.3, F1.7.4, F3.4.2, F4.5.1, F5.6.1, F5.6.2). TD-48, TD-49 and the audit-disposition improvement stay mandatory under F2.6.3. No release, tag or installed-engine replacement.

### 2026-12-10 — F2.6.2 trust store closed (MVP 51 / 64)

- F2.6.2 (local trust store for check commands: `trust` command, effective-command identity shared by review, confirm, gate and executor, execution guard, store under the OS account home, Windows quoting migration, shell builtin list) closed as **Completed** (`trust-store-f2-6-2`, L3; branch `phase-2/f2-6-2-trust-store`, not merged). Cross-platform CI 7/7 on the exact candidate (run 48500430624, commit `48880a9`). An earlier run failed three Windows tests (quoting assumptions in new tests); fixed.
- Independent review found one Important defect (a relative program was resolved against the current directory but started from the project); fixed with regression tests. Disclosed deviations: full C-runtime backslash rules in the Windows tokenizer; an unresolvable program is now refused before any record; existing projects confirm once. Golden help diff submitted for approval. TD-48 (approval-readiness records) is assigned to F2.6.3.
- Correction (same day, follow-up task `trust-store-closure-correction-f2-6-2`, Completed): a literal `--` as the first runtime argument was dropped by the CLI and is now preserved (commit `61380fb`); the public `execute` gained the optional keyword-only `expected` (owner accepted); the golden diff was approved by the owner. The spec and plan approvals are retrospective for the fix, which was implemented first at the owner's direction. CI run 48510003080 failed one roadmap-count test (records commit; TD-49), fixed in `fd068a6`; run 48515056222 passed 7/7.
- Remaining MVP features: 13 (F2.5.1, F2.5.3, F2.6.3, F2.3.2, F2.3.3, F2.2.2, F1.6.1, F1.6.3, F1.7.4, F3.4.2, F4.5.1, F5.6.1, F5.6.2). No release, tag or installed-engine replacement.

### 2026-12-10 — F2.5.2 process runner closed (MVP 50 / 64)

- F2.5.2 (`aidw/infra/process.py` `run_process`, contract C5; `execute_detailed`; `run_check` fail-closed for truncated, errored or unclean parser checks) closed as **Completed** (`process-runner-f2-5-2`, L3; branch `phase-2/f2-5-2-process-runner`). Cross-platform CI 7/7 on the exact candidate (run 48465459531, commit `1e9bbd2`); the Windows jobs ran the job-object and suspended-start paths for real. Independent review (subagent plus a narrow re-review) found no blocking issues. TD-11 and TD-12 are resolved.
- Measured (macOS, Python 3.13): median overhead 23.2 ms against 18.0 ms; 200 MB of output at the 32 MiB cap peaks at 65 MiB of Python memory against 401 MiB before (worst case about 8 times the cap); the Windows suite takes 24 to 27 minutes. Disclosed deviation: the Windows suspended start uses `Popen(CREATE_SUSPENDED)` plus a job object and `NtResumeProcess`.
- CI also exposed an unstable timing assertion in the existing `test_staleness.test_one_megabyte_input_stays_fast` (fixed 0.5 s limit; failed at 0.57 s with `staleness.py` unchanged); corrected in its own commit with machine-relative checks that keep the regression protection. Deferred minor findings: zombies on hosts that do not reap orphans (fail closed); forced Windows API failures not tested through patched calls.
- Remaining MVP features: 14 (F2.5.1, F2.5.3, F2.6.2, F2.6.3, F2.3.2, F2.3.3, F2.2.2, F1.6.1, F1.6.3, F1.7.4, F3.4.2, F4.5.1, F5.6.1, F5.6.2). No release, tag or installed-engine replacement.

### 2026-12-09 — P-C closed (MVP 49 / 64)

- P-C (F5.3.1 plan approval requires approved and current decisions; F5.3.2 staleness, re-evaluation, `staleness` and `amendment`) closed as **Completed with Limitations** (`b2-pc-decision-gates`, L3). Cross-platform CI 7/7 on the exact candidate (run 48365067620, commit `23a23cc91d42`). Mandatory `unit` run once (544 s).
- Limitations: citation detection does not cover look-alike letters from other scripts or IDs split across lines; ADR validation costs about 2.2 to 5.1 s per `approval_status` call at 64 cited ADRs (TD-38); one owner-authorized redaction of three absolute home paths in discovery metadata (TD-34). Re-entering the stage machine to record CI archived the audit and report; the audit was re-established by a focused independent delta review traced to the original audit (recorded under TD-36, TD-37, CF-04).
- Remaining MVP features: 15 (F2.5.1, F2.5.2, F2.5.3, F2.6.2, F2.6.3, F2.3.2, F2.3.3, F2.2.2, F1.6.1, F1.6.3, F1.7.4, F3.4.2, F4.5.1, F5.6.1, F5.6.2). Preparation records: `docs/roadmap/` on `docs/bundle3-prep` (findings register, inventory, technical debt, split, specification drafts). No release, tag or installed-engine replacement is authorized.

### 2026-12-09 — Bundle 1 and Bundle 2 integrated (MVP 47 / 64)

- P-A (F2.7.3, F4.2.1, F4.3.2, F4.3.4), P-B (F5.1.1, F5.1.2, F5.2.1, F5.2.2, F5.2.3, F5.5.2), F1.7.2 and F1.1.2 closed as **Completed with Limitations**; F1.7.1 closed earlier on the same basis (`f1-7-1-completion`). They were integrated as one candidate (`integration/bundle-1-2`, code fingerprint `18de021e9e1c`) with one cross-platform CI run (7/7, run 48343949813 on `92dd75d5bb61`).
- Mandatory per-task `unit` runs on the same fingerprint: 526, 592, 506 and 484 s (about 35 min for four identical executions; the engine has no cross-task reuse). Recorded as F2.5.3 evidence with the earlier three avoidable reruns (about 25 min, estimated).
- Owner approved the consolidated goldens (help `4b30cb9c`, status-task `7e278c2b`, refusals `e67eaa67`). Limitations: P-A and P-B audits predate consolidation (a delta review covered the integration interfaces); F1.1.2 secret protection is a documented limit; F1.7.2 claims no usability improvement; F1.7.1 keeps its disclosed limitations (Python 3.9 local evidence without retained log; the CI matrix now also ran Python 3.9 on this candidate).
- P-C (F5.3.1, F5.3.2) was closed later the same day (see above); F2.5.3 (check-specific staleness, L3, Bundle 3) has an approved design direction.

### 2026-12-09 — Profiles and discovery content completed (MVP 34 / 64)

- F3.1.3, F3.2.2, F4.2.2 and F5.5.1 were delivered as one task (`b1-profiles-discovery`, Completed): `depth --topic-na`, the `topics` report, the UI-work design advisory, bundled `backend`, `mobile` and `frontend` profiles, the generic context topics and the engineering-partner guidance. Full suite (507 tests), privacy, Ruff, Mypy, independent reviews (three Important findings fixed, seven Minor deferred) and cross-platform CI (7/7 on `121437b`) passed.
- Owner decision on R-1: discovered topics are internal candidates; `questions discover --record` records only the core topics.

### 2026-12-09 — Questions Engine completed (MVP 30 / 64)

- F4.1.2, F4.1.3, F4.1.4, F4.4.1 and F4.4.2 were delivered as one task (`b1-questions-engine`, Completed): `questions next`, `check`, `discover`, `unknown`, `ask --because` and `requirements map`. Full suite (467 tests), privacy, Ruff, Mypy, an independent review (findings F-1 to F-6 fixed) and cross-platform CI (7/7 on `3d010dc`) passed. The macOS Python 3.9 job needed four attempts because hosted runners did not acquire it (infrastructure only; no coverage removed).
- Tracked, not counted: the roadmap wording "unless the question blocks the gate" (no gate reads questions; approved spec adds none); NFR target status (F4.3.2) and the Scenario A evaluation (F4.5.1).
- Policy recorded: accelerated continuous execution and tiered verification (owner, 2026-12-08); see HANDOVER.md §6.

### 2026-12-08 — v1.0.4 released; F2.7.2 completed (MVP 25 / 64)

- v1.0.4 (TD-32 and TD-33 correctness fixes) was published from `0f1e8aa` and installed as the managing engine; the v1.0.3 installation is backed up outside the skills directory.
- F2.7.2 (generic hash-bound approvals and decision-set approvals) was replayed unchanged onto v1.0.4, passed the full suite (442 tests), privacy and cross-platform CI (7/7), and its task `generic-approvals-f2-7-2` closed as Completed. MVP progress moved from 24 to 25 of 64.
- **Observation for F2.5.3 (freshness):** a task whose records were written by an older engine can read as "unbound" under a newer engine (plan evidence, audit and check freshness), and then needs the plan approval renewed with the owner's quoted approval and the checks re-run. The F2.7.2 plan was renewed once (v2, unchanged SHA-256) for this reason. Consider an explicit compatibility path under F2.5.3. No separate task was opened.

### 2026-12-06 — Practical MVP reconciled (D-047, D-048)

- The owner approved a **Practical MVP of 64 features** (24 completed, 40 planned in four bundles), the deferral of 21 features, F4.1.3 into the MVP and Option A for events. The master roadmap keeps all **239** features; no status or priority changed. Earlier entries below that say 84 MVP features are history and stay as written.
- Six dependency conflicts were resolved by narrowing MVP features to verified prerequisites and moving the dropped cases to the deferred features that own them. The Phase 6 and Phase 9 dependencies on deferred features are unchanged.
- UI/UX, visual and interaction design, accessibility, rendered-result verification and cross-disciplinary messages became acceptance criteria of existing features (F3.1.3, F3.2.2, F3.4.2, F4.2.2, F4.4.1, F4.4.2, F4.5.1, F5.5.1, F5.6.1); no new feature, engine, mode or approval stage.
- Not provided by the MVP: event-log tampering detection and generalized corruption recovery (D-048, TD-31, R-29).
- `tests/test_roadmap_data.py` derives the counts and dependency order from the feature statuses. v1.0.3 is published and installed. No feature implementation is authorized yet; see [HANDOVER.md](HANDOVER.md).

### 2026-12-04 — Practical depth and generic profile evaluation completed

- F3.4.1 closed as **Completed** after both controlled fixtures and independent review. The evaluation source was `fa3618e40675f3a8a099828b4e80dd4ca21d70ca`. The [v1.0.3 candidate CI](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47392048854) passed 7/7. Publication awaits UXR-6 release safety review and separate authorization. Progress is **40 / 239** overall, **24 / 84** toward MVP and **8 / 13** in Phase 3.

### 2026-12-04 — Quick, Standard and Deep integrated

- F3.3.4 closed as **Completed** after fast-forward to `44b3b9d790605001084ddb4eca371de8fd27db9c` with [CI 7/7](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47380238884) and independent GO. Progress is **39 / 239** overall, **23 / 84** toward MVP and **7 / 13** in Phase 3.

### 2026-12-04 — Profile minimum depth integrated

- F3.3.3 closed as **Completed** after fast-forwarding to `c63b96d6b6b1eb4591dfd46ff799ee3d73cddc1d` with [CI 7/7](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47326208548) and independent GO. Progress is **38 / 239** overall, **22 / 84** toward MVP and **6 / 13** in Phase 3.

### 2026-12-04 — Confirmed Profile Activation integrated

- F3.1.2 closed as **Completed** after integrating `38856ba49cf9636293448767c024dff31efc4ad8` with [CI 7/7](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47321615849) and independent GO. Progress is **37 / 239** overall, **21 / 84** toward MVP and **5 / 13** in Phase 3.

### 2026-12-04 — Practical Engineering Intelligence foundations

- Fast-forwarded to `b0324fc6f81e441be141e1f75999be3a2042cbb8` with [combined CI](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47288347054) 7/7 and independent GO. F3.2.1, F3.3.2, F4.1.1, F4.3.1 and F4.3.3 closed as **Completed**. Progress is **36 / 239** overall, **20 / 84** for the MVP, **4 / 13** in Phase 3 and **3 / 13** in Phase 4.

### 2026-12-04 — Profile registry and adaptive depth integrated

- Fast-forwarded to `a04f6cc5e5fe62ca23893865ead9ca32e3c546cb`. [Combined CI](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47284451393) passed 7/7 with independent GO. F3.1.1 and F3.3.1 closed as **Completed**. Progress is **31 / 239** overall, **15 / 84** for the MVP, and **2 / 13** in Phase 3.

### 2026-12-04 — F2.3.1 integrated and closed

- Fast-forwarded to `bd72b6a15e9d8fe830564a9d7d3282d2972b91ac`. [Exact-source CI](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47171428987) passed 7/7 and the independent security recheck returned GO.
- F2.3.1 closed as **Completed**. Progress is **29 / 239** overall, **13 / 84** for the MVP and **4 / 20** in Phase 2. A1 records the local interactive channel and an unverified operator. TD-19 remains open.

### 2026-12-03 — Engineering Intelligence foundations integrated

- Fast-forwarded `phase-1/foundations` to `b9d12be245f2cb10dfa2a49e140438bc1f35f90a`. [Combined CI](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47138107989) passed 7/7, and the focused independent integration review returned GO.
- F2.7.1, F2.1.1 and F2.6.1 closed as **Completed**. Progress is **28 / 239** overall, **12 / 84** for the MVP, **9 / 29** in Phase 1 and **3 / 20** in Phase 2.
- F2.3.1 is at plan approval. TD-19 remains open.

### 2026-12-03 — Combined integration and Engineering Intelligence sequencing

- Fast-forwarded `phase-1/foundations` to `5b32250f1174d801582d06b5e067ab6b4d365286`. [Combined CI](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47065472855) passed 7/7. An independent reviewer verified all 14 changed paths against the isolated candidates, including the shared manifest reader and F1.7.3 baseline gate.
- F1.1.1, F1.2.1 and F1.7.3 closed as **Completed**. Progress is **25 / 239** overall, **9 / 29** in Phase 1 and **9 / 84** for the MVP.
- The owner approved [D-046](DECISIONS.md#d-046--engineering-intelligence-sequencing-exception) for bounded early Phase 2–5 work. Existing feature scopes, dependencies, phase acceptance criteria and milestone meanings still apply. TD-19 remains open.

### 2026-12-02 — v1.0.2 published and F1.0.6 closed

- Published [v1.0.2](https://github.com/ahmedzein-dev/ai-dev-workflow/releases/tag/v1.0.2) at `815bc0b9bb8e59db808fe6736068ae668fabe9c1` after fast-forward integration into `phase-1/foundations`. [Exact commit CI](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/46918215296) passed 7/7.
- Verified the user-level installation against the tagged files. Doctor passed and configured agent links resolved to the verified copy. The installed v1.0.2 engine closed F1.0.6 as **Completed**.
- Progress is **22 / 239** completed overall, **6 / 29** in Phase 1 and **6 / 84** for the MVP. The v1.1 milestone and deferred F1.1.1, F1.2.1 and F1.7.3 retain their existing scope.
- TD-19, TD-29 and TD-30 remain open. F-9 remains Deferred. The persistence and mixed-engine limits are documented in the release notes.

### 2026-11-25 — F1.0.5 closed as Completed

- The owner explicitly approved closure after reviewing the final report, 31/31 acceptance items, independent audit
  GO and CI. The installed stable v1.0.1 engine closed `state-store-f1-0-5` as **Completed**; record integrity and
  approval snapshots remained valid, and `ACTIVE` was removed. Source commit `dd88e731` has fingerprint
  `b04a1b47d182…`; final branch commit before closure `e08a0fa` passed [7/7 CI jobs](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/45396463475)
  across Ubuntu 24.04, macOS and Windows with Python 3.9/3.13 plus lint. Each matrix job discovered 243 tests;
  Windows had 2/3 documented platform-conditional skips. Privacy scan found no issue in 225 files.
- Progress is now **21 / 239 completed features** (Phase 1 **5 / 29**; MVP **5 / 84**). The approved 20 phases,
  239 features and 84 MVP features have not changed. E1.7 remains planned in Phase 1; no new feature has started.
- F1.0.5 remediates TD-08, TD-09 and TD-10 in unreleased development. The official stable installation remains
  v1.0.1; F-9 stays Deferred, and TD-29/TD-30 remain open. Config schema 2 has no approved production converter.
- The owner requested read-only analysis of dependency-aware, two/three-track MVP acceleration. No worktree or
  parallel implementation has been authorized by this progress update.

### 2026-11-23 — Final Master Roadmap approved

- Owner explicitly approved the revised roadmap baseline: **20 phases**, **239 features**, **84 MVP features** and
  **20 completed features**, together with D-041–D-045 and their recorded limits. The D-044 evaluation framework is
  approved; product-market fit, competitive superiority and usability improvement remain unproven.
- Owner accepted partial Arabic localization for this version and authorized a roadmap-only commit and push to
  `phase-1/foundations`. Remaining English roadmap descriptions are identified in the Arabic interface and tracked
  for scoping under the existing documentation refresh F19.5.1, without a new feature or count change.
- No implementation, merge into `main` or change to the stable v1.0.1 release is authorized by this approval.

### 2026-11-23 — D-044 framework approved; visual roadmap corrections authorized

- Owner approved D-044's proportional minimum evidence per gate, baseline and UX scenario timing, while preserving
  the earlier gates-only approval history. This approves an evaluation framework, not measured improvement,
  product-market fit or competitive superiority. Missing essential evidence is insufficient or blocked; exceptions
  record rationale, consequences and follow-up without claiming validation was completed.
- Owner authorized corrections to undefined decision dates, D-044 presentation, Arabic fixed labels and release
  descriptions, and RTL progress values. Full translation of authored feature descriptions remains outside this
  focused correction and is labelled as original English in the Arabic view.
- The full Master Roadmap still awaits final approval; commit, push and F1.0.5 implementation are not authorized.

### 2026-11-23 — Product experience decisions approved with conditions

- Owner approved D-042, D-043 and D-045 with the wording and limits in DECISIONS.md. Acceptance of a material
  usability regression records rationale, risks and follow-up, and cannot waive mandatory engineering guarantees.
  Standard resolves to one recorded L1 or L2 level under the existing policy; depth changes below mandatory profile
  minimums or around required gates/checks are refused with an explanation. Complexity review scales with impact
  and has no invented numeric quota.
- Owner approved retaining 13 net-new feature IDs and the five consolidations from the previous draft: **239**
  features across **20** phases. F11.5.3 versus F11.5.2 and F17.6.1 versus F17.1.1 are flagged for review when their
  detailed specifications are prepared; neither pair is consolidated now. F3.3.3 (an existing feature) is made P0
  and MVP-required so the Quick/Standard/Deep presentation cannot precede mandatory profile-minimum enforcement.
- This is approval of these decisions and the strategic direction, not final approval of the Master Roadmap, a
  commit/push authorization or permission to start F1.0.5.

### 2026-11-23 — TD-25 closed; brief-4 roadmap draft revised for owner review

- TD-25 closed through the official workflow as **Completed with Limitations** (`eb49f62` on
  `phase-1/foundations`). The v1.0.1 tag/release is published at `6a7cba0`, the security fix is integrated into
  remote `main` (`a964cad`), and the accessible user-level v1.0.1 installation was verified. F-9 stays Deferred;
  TD-29 and TD-30 stay open. Unreleased development on `main` and `phase-1/foundations` is distinct from the
  stable installed release.
- Owner approved five corrections to the uncommitted brief-4 draft, **not** final roadmap approval or D-042,
  D-043 and D-045. Consolidated five proposed IDs into existing work: F3.4.3→F3.4.1,
  F4.5.2→F4.5.1, F9.2.4→F9.2.1, F16.8.1→F16.4.1 and F19.8.1→F19.1.1. The measurable
  acceptance criteria and evidence remain. Net addition: **13** feature IDs, from 226 to **239** total;
  no new phase. UX-E starts in Phase 14, and the Gate A scope is limited to shipped v1.5 capabilities.
- No software feature was started by this roadmap revision. F1.0.5 remains planned.

### 2026-11-22 — Brief 4 integrated: Powerful Inside. Simple Outside.; competitive validation

- Owner: «I approve adding Competitive Validation & Product-Market Fit to the AIDevWorkflow Master Roadmap … a
  permanent, non-negotiable product principle: Powerful Inside. Simple Outside.» This is a roadmap and design update
  only; no software feature was implemented.
- Initial uncommitted draft integrated the brief into the existing roadmap, with no new phase or parallel plan:
  - new design document PRODUCT_EXPERIENCE.md (capability design, like ENGINEERING_INTELLIGENCE.md);
  - INV-23; decisions D-041–D-045 (D-041 and the D-044 gates Accepted, the rest Proposed);
  - risks R-27 and R-28; RTM section B4;
  - 18 proposed IDs initially; five were consolidated in the 2026-11-23 revision above. The current draft has
    13 net new IDs: E1.7 (F1.7.1–F1.7.4), F3.3.4, F4.1.4, F5.5.2, F5.6.2 (Gate A), F6.6.3 (Gate B),
    F11.0.1 (Gate C), F11.5.3, F14.7.1 and F17.6.1;
  - usability register UXR-1–UXR-4, seeded from observed friction in tasks `security-td-25` and
    `engine-api-f1-0-4`.
- Initial effort estimate: about +5–7 weeks over the whole roadmap (Phase 1 +1–1.5 weeks), to be revisited at
  feature planning and each validation gate. Consolidating IDs does not remove their evaluation work or justify
  reducing this estimate mechanically. TD-25 was paused only for these document edits; its scope was unchanged.

### 2026-11-22 — F1.0.4 closed (Completed with Limitations); TD-25 task opened

- Owner: «Approved. Close F1.0.4 with the status Completed with Limitations.» Closed with the engine's `close`
  after `outcome` allowed at most Completed with Limitations. The only reason it is not Completed is the accepted
  Important finding F-7, recorded as **TD-25** (pre-existing, security-sensitive).
- Evidence (tested commit `fa6a676`, code fingerprint `23f78e988f`):
  - CI run 45005422565: lint + Linux, Windows, macOS × Python 3.9/3.13, 7/7 passed;
  - the records-only commit `4bb3cd9` passed too (run 45006054918, 7/7);
  - independent audit in three rounds (cea2e9f, b2f5b8e, fa6a676), final verdict GO;
  - 27 refusal scenarios, the late-refusal output and the public signatures pinned from the pre-refactor engine
    `5a7576a`, passing on both engines with Python 3.13 and 3.9;
  - the 9 pre-existing golden files are byte-identical; 173 tests.
- Records: `.ai-dev-workflow/tasks/engine-api-f1-0-4/` (spec v1 `303f07fe`, plan v1 `4e4b2a66`, verification,
  audit F-1–F-19, report).
- Owner's next priority: TD-25 before F1.0.5, through Discovery → Specification → Approval → Planning → Approval,
  with no implementation before approval. TD-24 and TD-26 stay separate tracked defects.

### 2026-11-22 — F1.0.4 spec and plan revised after the owner's review

- Owner approved the three technical decisions in principle (single `aidw/api.py`, keyword parameters, plain
  dictionaries) and asked for seven points before final approval. Addressed in spec `303f07fe` and plan `4e4b2a66`:
  scope JSON projection, `preflight --json` behaviour pinned (TD-24 recorded, not fixed), no hidden state with a
  two-repository test, refusal golden file, signature-preserving wrappers for three names, internal API only, closed
  F1.0.2/F1.0.3 reports untouched.

### 2026-11-22 — D-037 accepted; F6.0.2 closed; F1.0.4 started

- Owner: «Final approval granted for D-037» with conditions FA-1–FA-8 (DECISIONS.md). Recorded: policy rule refusing
  runs that require a hard memory limit where none exists (macOS), support matrix, cold start as an observation, the
  two Windows controller fixes as a named permanent regression test (trial workflow now also on `main` and pull
  requests).
- CI at `7e35018`: `tests` 7/7 and `ore-cpsat-trial` 6/6 (with the FA-3 regression test) passed, so F6.0.2 is closed
  (FA-8). Z3 and HiGHS hands-on checks stay with Phase 10.
- Next feature in the agreed order: F1.0.4 engine API, as task `engine-api-f1-0-4`; spec v1 (`f4dd4068`) and plan v1
  (`6d7e2c07`) await the owner's approval.

### 2026-11-22 — Pushed; CI green; CP-SAT trial complete on three operating systems

- Owner approved the push and P-1–P-3, and added R1–R6 (quoted in DECISIONS.md).
- Branch `phase-1/foundations` pushed (the active GitHub CLI account had no access, so the push used the owner's
  `ahmedzein-dev` credential for that command only). CI now also runs on `phase-*` branches.
- `tests` at `3837bb2`: 6 jobs (Linux, Windows, macOS × Python 3.9, 3.13) and lint passed. F1.0.2 and F1.0.3 verified
  by CI.
- `ore-cpsat-trial` at `3837bb2`: 6 of 6 jobs passed after two controller fixes found by the first runs on Windows
  (memory over the whole process tree; pipes drained while running). 0 mismatches against enumeration in 1,650 models
  per run; the gap trap reproduced on every platform; OS memory limits enforced on Linux and Windows, unavailable on
  macOS; cold start of 38–42 s reproduced only on the owner's Mac.
- D-037 stays approved in principle until the owner's final review.

### 2026-11-22 — F1.0.3 committed; D-037 conditionally approved; CP-SAT trial (F6.0.2, part 1)

- Owner: «Commit» — F1.0.3 committed (`7925fed`) with the roadmap updates (`97a63bd`); not pushed.
- Owner conditionally approved D-037 and the download and trial of OR-Tools in an isolated environment, with
  conditions C1–C13 (quoted in DECISIONS.md).
- Trial on macOS, Python 3.13.2 and 3.9.6, `ortools` 9.15.6755: 0 mismatches against exhaustive enumeration in 1,650
  models; the gap trap was reproduced (`OPTIMAL` with objective 50, bound 0 → `FEASIBLE_NOT_PROVEN`); doubles lose
  precision above 2^53 (the exact path does not); `max_memory_in_mb` is not enforced and macOS `setrlimit` fails, while
  the external RSS watchdog works; one worker uses one core; runs are identical under a deterministic time limit.
- Verdict: conditions met on macOS with the ORE controls in CPSAT_TRIAL §4. Open: Linux/Windows runs, P-1–P-3,
  final D-037.

### 2026-11-22 — F1.0.3 closed: Completed with Limitations; solver comparison done

- `workflow.py` (3,458 lines) moved verbatim into `scripts/aidw/` (19 modules, 7 subpackages, 5 layer levels); the entry
  point has no engine logic. Independent AST comparison: identical except `SKILL_DIR`.
- Audit: one Important finding (bytecode written into installed copies) fixed with `sys.dont_write_bytecode` and a
  project-install test; four Minor findings fixed. Checks on code 9b5f860b53: 156 tests on Python 3.13 and 3.9, privacy,
  ruff, mypy, golden byte-identical, startup +3 to +5 ms. CI after push.
- ORE solver comparison written from official sources (ore/SOLVER_COMPARISON.md); D-037 recommends OR-Tools CP-SAT.

### 2026-11-22 — Approvals and first commit

- Owner: «Approved all and you do the commit». Recorded: F1.0.3 spec v1 and plan v1 approved; DEP-1 (commit
  F1.0.2 first) and DEP-2 (roadmap files always out of task scope, written to PROJECT.md) resolved; ORE integration
  D-031–D-040 accepted except D-037 (not yet presented; depends on the solver research).
- Work committed on branch `phase-1/foundations` (not pushed).

### 2026-11-22 — ORE integration (brief 3)

- New design set [ore/](ore/): ORE design (responsibilities, fit gate, lifecycle, architecture, applications, AI model
  selection, agent allocation, evidence), mathematical model schema, strict optimality policy (status model, guarantee
  levels G0–G3, verification, precision, resource limits, multi-objective, uncertainty), solver comparison (from
  official sources), security and threat model, validation strategy and known limitations.
- Phases renumbered to 0–19 (D-031): new Phase 6 (ORE foundations, v1.6) and Phase 10 (ORE advanced, v2.3); ORE epics in
  phases 9 (performance registry), 11 (ORE views), 14 (agent/model allocation), 15 (solver adapters), 16 (ORE for FDE),
  19 (validation matrix). RTM extended with brief 3 (34 rows); risks R-22–R-26; invariants INV-19–INV-22.
- F1.0.3 stays at SPEC_APPROVAL; nothing of brief 3 is implemented before approval.

### 2026-11-22 — Strategic integration of brief 2 (engineering intelligence) — approved

- Owner's approval: «Approved». D-020–D-030 Accepted; D-014's version mapping superseded by D-029. Phase 0 done.

- New: [ENGINEERING_INTELLIGENCE.md](ENGINEERING_INTELLIGENCE.md) (layers, record model, approval types, modes, depth,
  questioning, profiles, diagrams, evals, change classification) and
  [REQUIREMENTS_TRACEABILITY.md](REQUIREMENTS_TRACEABILITY.md) (every requirement of both briefs mapped; 0 unmapped,
  4 reconsidered with reasons).
- Phases restructured to 0–17 (D-020): new phases 3–8 and 14; Phase 2 extended with the engineering record store,
  generic and decision-set approvals and a mode-ready gate table; unstarted phases renumbered (old 3→9, 4→10, 5→11,
  6→12, 7→13, 8→15, 9→16, 10→17). Phases 1 and 2 keep their numbers.
- MVP defined as v1.5 (D-030); versions revised (D-029); new risks R-17–R-21; new invariants INV-17, INV-18.
- Decisions D-020–D-030 proposed; nothing of brief 2 is implemented before approval.

### 2026-11-22 — F1.0.2 closed: Completed with Limitations

- First feature run through AIDevWorkflow v1.0.0 itself (task `dev-tooling-f1-0-2`): spec v1 (6415e7ce) and plan v1
  (e0647c97) approved with the owner's words; DEP-1 (tool download) and DEP-3 (roadmap files out of scope) resolved.
- Implemented: `pyproject.toml`, `requirements-dev.txt` (ruff 0.17.6, mypy 1.20.2), CI `lint` job, golden CLI tests
  (8 golden files) and a script-entry smoke test, lint-only fixes (2 unused imports, 18 mypy findings), README.
- FIXING twice: once for EC-5 (not exercised), once for the independent audit's 8 Minor findings (no Critical or
  Important). Final checks on code 1705ed3d78: 147 tests on Python 3.13 and 3.9, privacy, ruff, mypy all passed.
- Not verified until the owner pushes: CI lint job, Ubuntu and Windows runs. Deviation: mypy pinned to 1.20.2
  (2.4.1 refused `python_version = 3.9`). The owner allowed publishing the spec-kit template copy (decision recorded).

### 2026-11-22 — Phase 0 approved; Phase 1 started (F1.0.1 in progress)

- Owner's approval, in their words: «موافق على كله و قالب المواصفات الخاص بيا». All recommendations needed before
  Phase 1 are Accepted ([DECISIONS.md](DECISIONS.md)); D-007 = the owner's private template `user:spec-kit` (it has a
  rules file and is their registered default). Decisions for later phases stay Proposed until their phase starts.
- F1.0.1 step 1 done: AIDevWorkflow **v1.0.0** extracted from the `v1.0.0` tag (`git archive`, working copy
  untouched) and installed at user level: canonical copy in `~/.agents/skills/ai-dev-workflow` (mode: copy), Claude
  Code and Antigravity linked to it. `install.py doctor`: no problems. `workflow.py --version`: 1.0.0.
- F1.0.1 step 2 waiting: `init --discover` (v1.0.0) found no instruction files and **no checks** for this repository
  (the detection gap Phase 1 fixes). Proposed checks from the CI workflow, both verified from the repository root:
  `python3 -m unittest discover -s tests` (141 tests OK, 44 s) and `python3 tools/prepublish_check.py` (no findings).

### 2026-11-22 — Phase 0 deliverables written

- Read the whole repository: SKILL.md, all references, the engine (3,458 lines), installer, record templates, rules
  schema, examples, docs, structure of the bilingual guide, all tests, CI.
- Reproduced two findings in a scratch repository: detected checks are de-duplicated across ecosystems (TD-03) and
  detection ignores sub-folders (TD-04).
- Wrote: CURRENT_ARCHITECTURE, GAP_ANALYSIS, TECHNICAL_DEBT, RISK_REGISTER, TARGET_ARCHITECTURE, DECISIONS,
  MASTER_ROADMAP, PROGRESS, phases 0–10, roadmap.html with roadmap-data.js.
- No production code, test, skill or guide file changed. Nothing committed.
- This Phase 0 work was done as a planning session, not as an AIDevWorkflow task: the skill is not installed on
  this machine yet and setting it up in this repository needs the owner's decisions (D-005–D-007).

### Baseline (2026-11-22)

Environment: macOS, Python 3.13.2, git 2.50.1, commit `6849eca` on `main` (clean, up to date with `origin/main`).

| Check | Command | Result |
|---|---|---|
| Unit, scenario and doc tests | `cd tests && python3 -m unittest` | **141 tests, OK** (44.2 s) |
| Privacy scan | `python3 tools/prepublish_check.py` | 65 files, no findings |
| CI | GitHub Actions `tests` (last 3 runs on `main`) | All passed |
| Install state on this machine | `install.py doctor` | No canonical copy installed |
| Tags | `git tag` | `v1.0.0` |

After the roadmap files were added (same day): `python3 -m unittest` → 141 tests OK (43.8 s); privacy scan → 86
files, no findings; `git status` shows only the new `docs/roadmap/` folder.
