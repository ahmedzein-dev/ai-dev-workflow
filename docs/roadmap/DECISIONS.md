# Decisions Log

Architecture and process decisions for the AIDevWorkflow roadmap, in ADR form. A decision is **Proposed** until
the project owner approves it in their own words; the approval is then quoted here with the date. Agent proposals
never become Accepted on their own (INV-01).

Status: Proposed · Accepted · Rejected · Superseded.

## Needed before Phase 1 starts

**Approved by the owner on 2026-11-22:** «موافق على كله و قالب المواصفات الخاص بيا» ("I approve all of it, and my own spec template"). The approval covers every recommendation in this table; for D-007 the owner chose their private template `user:spec-kit`. The decisions under "Needed later" stay Proposed and are confirmed at the start of their phase.

| ID | Decision | Recommendation | Main trade-off | Status |
|---|---|---|---|---|
| D-001 | Execution order | Keep the phase numbers, but start Phase 1 with a **foundations epic (E1.0)** pulled from Phase 2: module split, schema migration, locking, engine API skeleton | Phase 1 features arrive a little later; in return they land on a structure that can hold them | **Accepted** |
| D-002 | Engine structure | Stdlib package `aidw/` inside the skill folder; `workflow.py` stays as the entry point | More files; same install and CLI | **Accepted** |
| D-003 | Adapter model | Declarative JSON adapters first; executable plugins only in Phase 7 behind explicit trust | A small condition language instead of arbitrary code | **Accepted** |
| D-004 | Output parsing | Exit code + JUnit XML + SARIF + declared regex; keep the Dart parser | Tools without these formats need a regex or a wrapper | **Accepted** |
| D-005 | Self-hosting | Manage this repository's development with a **pinned install of the latest release** (now verified `v1.0.1`), never `--link-source`; upgrade the managing install only after a release passes its checklist | New engine features are used for our own work one release late | **Accepted** |
| D-006 | Records mode for this repository | `all`: commit task records, so the development history is visible, reviewable and resumable on any machine (the repository is public; records contain no private data, and the privacy scan runs on them) | Specs, plans and approval quotes become public | **Accepted** |
| D-007 | Spec template for our own tasks | Ask the owner: their private `user:spec-kit` template, or a new project template committed to this repository so contributors can use it | Private template keeps one personal standard; a committed one lets others follow the same process | **Accepted** — `user:spec-kit` |
| D-012 | Minimum Python version | Keep **3.9** for v1.x (stock macOS `python3` is 3.9), use a minimal TOML reader for detection; revisit at v2 | 3.9 and 3.10 are past end of life; no `tomllib` until 3.11 | **Accepted** |
| D-014 | Versioning plan (mapping superseded by D-029 on 2026-11-22) | v1.1 foundations + universal detection; v1.2 hardening; v1.3 CLI; v2.0 dashboard + approval channels + parallel work; v3 intelligence + orchestration; v4 plugins + analytics; v5 team (see MASTER_ROADMAP §5) | Major versions follow record compatibility, not marketing | **Accepted** |
| D-015 | Language of roadmap documents | English (the repository's language); the roadmap HTML has an Arabic/English switch for its interface and phase summaries; reviews with the owner happen in Arabic | Detailed task text is English only | **Accepted** |
| D-016 | Planning granularity | Phase = Epic container; each **Feature** is one AIDevWorkflow task (one spec + one plan approval); progress is counted in features done, never in estimated percentages | More approval rounds; each is small and reviewable | **Accepted** |
| D-018 | Dev tooling for the engine | ruff + mypy in CI and for contributors only; nothing added to the shipped skill | CI gains two dev dependencies | **Accepted** |

## Strategic integration (brief 2, 2026-11-22)

**Approved by the owner on 2026-11-22:** «Approved», in reply to the presentation of the merged roadmap and
decisions D-020–D-030. All eleven are Accepted.

| ID | Decision | Recommendation | Main trade-off | Status |
|---|---|---|---|---|
| D-020 | Integrated phase order | 18 phases (0–17): foundations and **core hardening stay early (P1–P2)**, then the engineering-intelligence phases (P3 profiles & depth, P4 discovery, P5 decisions, P6 modes & design, P7 specs/plans/traceability, P8 audit & evals), then CLI/dashboard (P9), git (P10), project intelligence (P11), multi-agent (P12), plugins (P13), FDE delivery (P14), analytics (P15), team (P16); release readiness (P17) applies to every release. Unstarted phases are renumbered (old P3→P9, P4→P10, P5→P11, P6→P12, P7→P13, P8→P15, P9→P16, P10→P17; feature IDs follow) | The dashboard arrives later (v3) than in the first plan; in return it shows decisions and designs from day one | **Accepted** |
| D-021 | Engineering record model | Project-level store in `.ai-dev-workflow/engineering/`: Markdown documents with labelled fields for anything people read or approve, JSON Lines written only by the engine for logs (questions), generated Markdown views; IDs `OBJ, REQ, CON, ASM, Q, ADR, CMP, DGM, EST, RES, MET` | More files in the repository; no database and no new dependency | **Accepted** |
| D-022 | Approval types | Gate · decision set · requirement baseline · delegated decision · assumption · override (ENGINEERING_INTELLIGENCE §5) | Six kinds to learn; far fewer approval interruptions | **Accepted** |
| D-023 | Delegation policy | Consequential = hard to reverse, crosses components, touches data/security/cost/public contracts, conflicts with a requirement, or marked by a profile; everything else may be delegated under a written policy the owner approves, and is listed at the next gate | The agent decides small things without asking; the owner can veto them at the next gate | **Accepted** |
| D-024 | Workflow modes | Per-mode stage sets on the declarative gate table: feature (default), full, decision, system-design, architecture-review, business-discovery, fde; mentor as an overlay (brief / standard / deep) | A bigger state machine; each mode keeps its own completion criteria | **Accepted** |
| D-025 | Adaptive depth | L0 trivial · L1 standard · L2 significant · L3 critical; proposed with reasons, shown at the first gate, user can change, enforced as required artifacts; never removes core gates | Classification can be argued; signals and warnings keep it honest | **Accepted** |
| D-026 | Domain profiles | Data only (`profile.json` + Markdown guides), built-in plus project-local overrides, `generic` as fallback; agents record applicability per topic | Content maintenance; no code execution | **Accepted** |
| D-027 | Diagrams | Mermaid first (text in git, renders on GitHub); diagrams have states, versions and hashes; PlantUML/Structurizr/SVG/PNG/HTML as optional renderers | Mermaid's C4 support is less rich than Structurizr; good enough to start | **Accepted** |
| D-028 | Measuring question and decision quality | Scenario evals A–I: deterministic record checks in CI, human rubric per release, optional model-graded rubric only with cost consent | Deterministic checks catch structure, not insight; the human rubric covers insight | **Accepted** |
| D-029 | Revised versioning | v1.1 P1 · v1.2 P2 · v1.3 P3 · v1.4 P4 · **v1.5 P5 = engineering-intelligence MVP** · v2.0 P6 (modes change records → major) · v2.1 P7 · v2.2 P8 · v3.x P9–P11 · v4.x P12–P14 · v5.x P15–P16 · P17 every release (replaces D-014's mapping) | Later items move one or two majors out | **Accepted** |
| D-030 | MVP scope | The usable first version of the new vision is **v1.5**: P1–P2 complete, plus the MVP-flagged features of P3–P5 (profiles generic/backend/mobile/frontend, depth L0–L3, question ledger, objectives and measurable requirements, ADRs with decision sets, conflict and staleness rules, decision mode, partner behaviour, Scenarios B, F, G, H, I). Deferred: other modes, HLD/LLD and diagrams (v2.0), traceability queries (v2.1), eval harness (v2.2), dashboard (v3), orchestration, plugins, FDE delivery, analytics, team | The MVP has no diagrams or dashboard; it proves the business → requirement → decision → spec → plan → evidence loop first | **Accepted** (MVP membership superseded in part by D-047) |

## ORE integration (brief 3, 2026-11-22)

**Owner's words, 2026-11-22:** «Approved all and you do the commit», in reply to the summary of the ORE integration.
Recorded as approval of the integration as presented (phase structure, design documents, the three key design
choices). **D-037 is not approved yet**: its recommendation depends on the solver research, which had not been
presented; it will be presented separately.

| ID | Decision | Recommendation | Main trade-off | Status |
|---|---|---|---|---|
| D-031 | Phase order with ORE | 20 phases (0–19): ORE foundations as **Phase 6** (v1.6, after the MVP decisions phase), ORE advanced as **Phase 10** (v2.3, after audit/evals), ORE epics in phases 9, 11, 14, 15, 16, 19; unstarted phases renumbered (6→7, 7→8, 8→9, 9→11, 10→12, 11→13, 12→14, 13→15, 14→16, 15→17, 16→18, 17→19) | Another renumbering of unstarted phases; history kept in MASTER_ROADMAP §9 | **Accepted** |
| D-032 | ORE packaging | Optional isolated package (`aidw_ore`); core and skill stay standard library; built-in exact enumerator also standard library | Two packages to maintain; the skill never gets heavier | **Accepted** |
| D-033 | Model schema `ore/1` | Declarative JSON, allow-listed expression AST, exact decimal strings as fractions, units, provenance; v1 limited to bounded integer/Boolean variables, linear and logical constraints | Narrow first version; everything in it can be proven | **Accepted** |
| D-034 | Strict optimality default | Guarantee levels G0–G3; default requirement `exact` (G2 or G3); tolerance-only results classified `FEASIBLE_NOT_PROVEN` | Fewer results called optimal; every such claim is defensible | **Accepted** |
| D-035 | Result status model | Four recorded dimensions (model, termination, solution, verification) and a verifier-computed classification | More fields; no information lost (for example timeout plus feasible solution) | **Accepted** |
| D-036 | Resource defaults | 60 s, 1 GB, 1 thread, 1 parallel run; exact search-space pre-check for enumeration; never raised automatically | Some problems need explicit higher limits | **Accepted** |
| D-037 | First optional solver | **OR-Tools CP-SAT** for integer models (G2 under stated conditions), confirmed by the spike F6.0.2; Z3 as the independent exact cross-checker and HiGHS for LP with exact certificates later (Phase 10) — ore/SOLVER_COMPARISON.md §3 | Heavy optional dependencies (numpy, pandas, protobuf); no optimality certificate; memory limited at process level | **Accepted** (final, 2026-11-22) — within `ore/1` v1 only; conditions FA-1–FA-8 in the record below |
| D-038 | Model approval | Approved model as a new approval type (hash-bound), extending D-022 | One more approval for consequential optimization decisions | **Accepted** |
| D-039 | ORE documents | Six design documents in `docs/roadmap/ore/` now (instead of 16 files); user docs in `docs/ore/` when features ship | Fewer, denser files | **Accepted** |
| D-040 | Versions with ORE | v1.6 ORE v1; v2.0 modes and design, v2.1 specs/plans/traceability, v2.2 audit/evals/registry, v2.3 ORE advanced; v3.x, v4.x, v5.x as in MASTER_ROADMAP §5; MVP stays v1.5 without ORE | ORE arrives right after the MVP, not inside it | **Accepted** |

## Product simplicity, usability & competitive validation (brief 4, 2026-11-22)

**Owner's words, 2026-11-22:** «I approve adding Competitive Validation & Product-Market Fit to the AIDevWorkflow
Master Roadmap. I also want to establish a permanent, non-negotiable product principle: Powerful Inside. Simple
Outside.» The brief also asks for usability as a first-class capability and for Quick/Standard/Deep mapped onto
L0–L3, and it states that it is "a strategic roadmap and product-design update, not authorization to implement new
software features". Initially this accepted the principle and the three validation gates; the ownership, depth
presentation and complexity-budget mechanisms were proposed for later review. Design:
[PRODUCT_EXPERIENCE.md](PRODUCT_EXPERIENCE.md).

**Owner decision, 2026-11-23:** D-042, D-043 and D-045 are approved with the conditions recorded below. The owner
also approved the five feature consolidations and the 13 net-new features (239 across 20 phases). This approval
does not finalize the Master Roadmap or authorize a commit, push or software implementation.

**Owner decision, 2026-11-23 (D-044):** The owner subsequently approved the scoped metric and scenario framework
below. The earlier approval covered only Gates A–C; this decision adds their proportional minimum evidence, the
F1.7.1 baseline and UX-A–UX-E timing. Approval of the evaluation plan is not evidence that product improvement,
product-market fit or competitive superiority has been demonstrated. The full Master Roadmap still needs separate
final approval, and no commit or push is authorized by this decision.

**Owner decision, 2026-11-23 (final roadmap):** The owner explicitly approved this revised Master Roadmap with
20 phases, 239 features, 84 MVP features and 20 completed features, accepted the documented partial Arabic
localization, and authorized a roadmap-only commit and push to `phase-1/foundations`. This does not approve
implementation, a merge into `main`, or any claim of measured product improvement.

| ID | Decision | Recommendation | Main trade-off | Status |
|---|---|---|---|---|
| D-041 | Product principle | **Powerful Inside. Simple Outside.**, permanent and non-negotiable: the system absorbs complexity; simplify interactions, not guarantees; new invariant INV-23 | Some engine work is spent on interaction instead of capability | **Accepted** |
| D-042 | Usability ownership | Usability is a first-class capability from Phase 1. The product owner is accountable for phase and release decisions; each feature owner records whether user effort changes and a qualitative complexity budget after F1.7.3; the reviewer checks it. Phase reviews run applicable UX scenarios and examine the usability register (`UXR-n`). A material complexity regression blocks release until corrected or explicitly accepted by the owner. Acceptance records rationale, risks and appropriate follow-up; it never waives mandatory security, approvals, verification or other non-negotiable guarantees (E1.7, F19.1.1) | Distributed accountability adds brief review work; no-interaction features need only one statement. Owner judgement remains necessary for materiality and accepted risks | **Accepted** (owner, 2026-11-23) |
| D-043 | Quick / Standard / Deep | Quick, Standard and Deep are user-facing names for the existing recorded L0–L3 depth policy, not a second state machine: Quick = L0, Standard = L1–L2, Deep = L3. For Standard, the engine resolves and records L1 or L2 using the existing policy; the reason and exact level remain accessible without burdening ordinary users. The user may change depth only within permitted policy boundaries, and permitted changes are recorded. Selecting a label cannot bypass profile minimums, security requirements, approval gates or required checks; an impermissible change is refused with an explanation (F3.3.4) | Two vocabularies need clear display, but one enforced level and one policy remain. Refusals must explain the controlling minimum or gate | **Accepted** (owner, 2026-11-23) |
| D-044 | Validation gates and proportional evidence | Gate A before v1.5 (F5.6.2), Gate B before v1.6 (F6.6.3), Gate C before dashboard and automatic-orchestration expansion (F11.0.1), with UX-E later in Phase 14 before F14.3.3. Establish reproducible UX-A/UX-B baselines first (F1.7.1); reuse existing evaluation infrastructure and require only decision-relevant evidence at each gate (PRODUCT_EXPERIENCE §§6–8). Label measured, estimated, assumed and unavailable values. Missing essential evidence is insufficient or blocked, never a silent pass; owner-approved exceptions record rationale, consequences and follow-up without claiming completed validation. Each gate records the owner's decision and limitations | Gates add about 3–5 weeks over the roadmap; paid tools, additional costs or participant recruitment beyond approved scope need owner decisions. Proportional evidence avoids imposing all metrics on every gate; it does not establish improvement or product-market fit | **Accepted** (owner, 2026-11-23; evaluation framework, not results) |
| D-045 | Complexity budget | Each feature spec started after F1.7.3 states whether it adds user-visible interaction. None needs one concise statement; a small change needs brief justification and relevant alternatives; significant interaction or architectural change receives deeper evaluation when warranted. This qualitative review has no arbitrary numerical quota or lengthy checklist for trivial work, and never reduces engineering quality or verification. ORE uses its fit gate; automatic multi-agent use requires comparison with a single-agent baseline (F14.7.1), with any owner-accepted case lacking measured benefit reported honestly. Evidence may justify simplifying or resequencing work only through a recorded owner decision, never silent removal | Review effort scales with impact; judgement remains necessary without turning the budget into another source of unnecessary work | **Accepted** (owner, 2026-11-23) |
| D-046 | Engineering Intelligence sequencing exception | Advance the named Phase 2–5 slices as their dependencies are verified. See the accepted scope below. | Earlier engineering value with explicit dependency and gate checks | **Accepted** (owner, 2026-12-03; bundle order refined by D-047) |
| D-047 | Practical MVP | MVP of 64 features (24 completed, 40 in four bundles); 21 features deferred, F4.1.3 advanced; master roadmap keeps 239; design, accessibility and cross-disciplinary capabilities are acceptance criteria of existing features | Smallest useful end-to-end MVP; no new engines, modes or approval stages | **Accepted** (owner, 2026-12-06) |
| D-048 | Event-log integrity and generalized recovery deferred (Option A) | Expanded events, hash-chained event log and generalized corruption recovery (F2.1.2, F2.4.1, F2.4.2) leave the MVP and are disclosed | Approvals, locks, state validation and revision-bound evidence stay in force; tamper detection of the event history is absent from the MVP | **Accepted** (owner, 2026-12-06) |

### D-046 — Engineering Intelligence sequencing exception

On 2026-12-03 the owner approved the proposed exception to whole-phase execution order, limited to these slices and their verified dependencies. Implementation plans and future specifications still require explicit approval. Existing feature IDs, scope, accepted decisions, phase acceptance criteria, milestone meanings and mandatory gates apply.

1. **Phase 2 foundations.** Take F2.7.1 first for typed, persistent engineering records; take F2.1.1 for behavior-preserving gates and F2.6.1 for the evidence-linked threat model. These rely on the completed E1.0 foundation or have no direct predecessor. Sequence F2.6.1 before F2.3.1 as a review dependency. F2.3.1 adds bounded provenance metadata and honest A0/A1 labels. Keep TD-19 open and retain direct owner verification. Signed receipts, trust thresholds and their security tests retain their later dependencies.
2. **Phase 3 profiles and depth.** After verified integration of F1.1.1 and F1.2.1, take F3.1.1 and the generic fallback F3.2.1, then confirmed activation F3.1.2. After F2.1.1, take F3.3.1 and F3.3.2, then F3.3.3 once the profile representation is available, followed by F3.3.4. Use the existing L0–L3 policy and show one resolved depth. Preserve approvals and verification at all depths. Use F3.4.1 and the accepted bounded UX baseline for evaluation.
3. **Phase 4–5 engineering knowledge.** After F2.7.1, permit the early record slices F4.1.1 and F4.3.1/3. Take F5.1.1/2 after their required record inputs are available. Keep ADRs as drafts until the applicable approval mechanism is in scope; approved ADRs require F2.7.2 and its F2.3.1 dependency. Preserve Phase 4–5 dependencies for adaptive questioning and formal decision modes. F4.1.2/4 follow activated profiles and depth. Consider F5.5.1 with the existing depth policy once its mentor behavior can be specified without duplicating it.

This moves work with a verified interface forward. Whole-phase sign-off, releases, automated orchestration, dashboards, ORE and full domain coverage stay outside this decision. Existing installed software remains the managing engine until separately authorized.

### D-047 — Practical MVP

On 2026-12-06 the owner approved reducing the MVP from 84 to 64 features without removing any feature from the 239-feature master roadmap. D-030 is superseded in part: the v1.5 MVP now contains the 24 completed MVP features plus bundles B1 Discovery (F2.7.2, F1.1.2, F1.7.1, F1.7.2, F3.1.3, F3.2.2, F4.1.2, F4.1.3, F4.1.4, F4.2.2, F4.4.1, F4.4.2, F5.5.1), B2 Decisions (F2.7.3, F4.2.1, F4.3.2, F4.3.4, F5.1.1, F5.1.2, F5.2.1, F5.2.2, F5.2.3, F5.3.1, F5.3.2, F5.5.2), B3 Trust (F2.3.2, F2.3.3, F2.5.1, F2.5.2, F2.5.3, F2.6.2, F2.6.3, F2.2.2) and B4 Release (F1.6.1, F1.6.3, F3.4.2, F1.7.4, F4.5.1, F5.6.1, F5.6.2). Deferred, status planned: F1.1.3, F1.2.2–F1.2.5, F1.3.1–F1.3.3, F1.4.1, F1.4.2, F1.5.1–F1.5.3, F1.6.2, F2.1.2, F2.2.1, F2.2.3, F2.2.4, F2.4.1, F2.4.2, F5.4.1. D-046 slices stay valid; bundle order refines their sequencing. Security and correctness prerequisites override bundle order.

Six dependency conflicts were resolved: F2.2.2 depends on F1.0.4 (chain verification moves to F2.4.1); F2.6.3 depends on F2.3.2, F2.3.3, F2.5.1–F2.5.3, F2.6.1 and F2.6.2 (broken-chain and recovery cases move to F2.4.1 and F2.4.2); F2.5.1 depends on F1.2.1; F1.6.1 uses single-component fixtures plus one multi-component fixture that tests detection and the TD-03 behavior only, with complete multi-component support left to F1.1.3 and F1.4.1 (silent omission of a required check is never success); F5.6.1 depends on F5.1.1–F5.3.2 (supersede chains stay with F5.3.3); F1.6.3 covers every MVP feature except itself and F5.6.2, and F5.6.2 now depends on F1.6.3. Dependencies of Phase 6 and Phase 9 on deferred features are unchanged.

UI/UX, visual and interaction design, accessibility, rendered-result verification and messages to designers, backend developers, product owners, QA, DevOps and security are carried by acceptance criteria of existing features (F3.1.3, F3.2.2, F3.4.2, F4.2.2, F4.4.1, F4.4.2, F4.5.1, F5.5.1, F5.6.1). Rendered verification runs in TESTING as required checks, apart from code tests; unavailable visual evidence is recorded as Not Verified or Blocked. Optional or supplemental checks alone never establish a mandatory criterion (UXR-6 limitation). This decision authorizes planning and roadmap reconciliation only; each feature needs its own spec, plan and approvals. The earlier 84-feature statements elsewhere are history.

### D-048 — Event-log integrity and generalized recovery deferred (Option A)

On 2026-12-06 the owner deferred the expanded event system, the hash-chained event log and generalized corruption recovery (F2.1.2, F2.4.1, F2.4.2). The MVP does **not** detect tampering with an event history and does **not** provide generalized corruption recovery. These guarantees stay in force: hash-bound approvals and frozen approved snapshots, approval channel provenance, task and ACTIVE locks, state validation, per-file durable writes and revision-bound current evidence. Disclosed in TD-31, R-29 and docs/security.md. Phase 6 and Phase 9 keep their dependency on F2.4.1.

## D-049 — Product Experience Recovery (owner-approved, 2026-12-10)

The owner approved the Product Experience Recovery proposal, the revised decisions and invariants, the three recovery bundles and the A/B/C acceptance criteria. The four owner briefs remain the strategic pillars. The product is a Verifiable Engineering Intelligence Platform with a standalone desktop GUI as its destination and one engine shared by GUI, CLI and Skill. Its principles are Powerful Inside. Simple Outside. · Maximum Engineering Intelligence. Minimum Necessary Complexity. · Maximum Quality with Minimum Necessary Resource Consumption. · Automation First. · Human Intervention by Exception.

- **D-016:** one coherent work package may cover several feature IDs with one scoped authorization. Each feature retains its own acceptance result and evidence. Existing artifact approval and execution safeguards apply until their replacement is implemented and validated.
- **D-021, D-022, D-025, D-043, INV-18:** Quick and Standard normally present one execution proposal for natural-language approval. The owner may read the summary or open the full details. One human authorization may populate both existing internal approvals when it explicitly covers the presented artifacts. The final design may consolidate gates and records by depth if it preserves prior authorization, frozen version binding, required depth, evidence and compatibility. Deep keeps separate decision points where justified. Extra intervention requires a consequential decision, material scope change, new authorization or blocker.
- **D-041, D-042, D-045, INV-23:** remove unnecessary internal work as well as interaction. The engine automates deterministic progression, readiness, accounting, evidence presentation and reporting. Engineering reasoning, judgment and approval retain their actual source. Apply the interaction and resource complexity budget to the coherent package.
- **D-047:** the default Practical MVP has **62 features**. Preserve **52/64** as accepted historical progress and record **52/62** at the same baseline. F2.3.2 and F2.3.3 are deferred from the mandatory scope. Preserve both sets of existing artifacts and actual states. F2.3.2 remains Blocked, with DEP-4 postponed. Its verified source candidate remains isolated. Advanced signed approval stays unqualified for supported integration or shipment until its actual assurance conditions are met. Natural-language A0 is default with its provenance limitations. F2.6.3 retains all baseline and assigned correction obligations, but no longer depends on F2.3.2 or F2.3.3. F2.2.2 retains F1.0.4 and TD-42 as baseline scope.
- **D-044 and F5.6.2:** compare A (native coding agent), B (existing workflow), and C (simplified workflow) on equivalent work. Measure engineering quality, requirement coverage, defects, rework, verification reliability, developer interventions and attention, actual internal work, elapsed time and AI consumption where available. Product Experience Recovery and validation of the minimum versioned client contract are mandatory MVP acceptance conditions regardless of the feature count.
- **Execution split:** Recovery Bundle 1 delivers evidence, baseline CI and security corrections. Claude owns F2.5.3 Revision 3. Codex owns F2.2.2 and isolated F2.6.3 work. Shared implementation and integration wait for the F2.5.3 handover and authorization. Bundle 2 delivers the continuous journey and client-contract validation, separating durable task state from live sessions. Bundle 3 delivers documentation, practical evaluation and Gate A. A0 default, the existing version and evidence safeguards, and D-048 remain in force. This decision confers no release, tag, DEP-4, integration or installed-engine replacement authorization.

## Needed later (decide at the start of the named phase)

| ID | Decision | Recommendation | Phase | Status |
|---|---|---|---|---|
| D-008 | Approval trust levels | A0 agent-recorded (default, unchanged) · A1 user CLI · A2 signed receipt · A3 hardware-confirmed (optional); minimum level configurable per gate; CI can require one | 2 | Proposed |
| D-009 | Dashboard technology | Python `http.server` + vanilla JS (ES modules, no build), 127.0.0.1 only, per-launch token | 3 | Proposed |
| D-010 | Human CLI | `aidev` launcher installed by `install.py` (shell script / `.cmd`) that calls the same engine with human-oriented output | 3 | Proposed |
| D-011 | Automatic orchestration | Research spike on each vendor's official headless mode, terms and costs before any build; opt-in, budget-limited, never default | 6 | Proposed |
| D-013 | Licensing and contributions | Core stays MIT; any commercial part lives in separate repositories under its own licence; adopt DCO sign-off for contributions now (lighter than a CLA, keeps future options open for MIT code) | 9 (DCO now) | Proposed |
| D-017 | Git host integration | Through the user's own `gh` CLI (and later `glab`), never storing tokens; provider interface for GitLab/Bitbucket | 4 | Proposed |
| D-019 | Release discipline | A per-release checklist (tests on 3 OSes, privacy scan, docs consistency, compatibility re-check, changelog, migration test) from v1.1 on, instead of a final hardening phase only | 1 → 10 | Proposed |

## Decision records

### D-001 — Start Phase 1 with an engine foundations epic

- **Problem.** Phase 1 adds detection, adapters, parsers and templates. Today all logic is one 3,458-line file,
  `state.json` has no schema check or migration path, and nothing locks concurrent writes.
- **Options.** (a) Phase 1 as written, restructure in Phase 2. (b) Full Phase 2 first. (c) Pull only the minimal
  foundations (split, migration, locking, API skeleton) into Phase 1.
- **Recommendation.** (c). (a) grows the debt Phase 2 must later untangle; (b) delays visible value for weeks.
- **Consequences.** Phase 1 gets one extra epic (≈ M effort); Phase 2 shrinks accordingly.

### D-005 — Self-hosting with a pinned stable engine

- **Problem.** The brief asks to develop AIDevWorkflow with AIDevWorkflow. If the managing engine were the working
  copy, an unapproved change could weaken the gates that govern its own approval (R-03).
- **Recommendation.** Install the latest release from its tag into the user-level skills folder (a copy, not a link
  to the clone). Use it for every task in this repository. After each release passes its checklist, upgrade the
  managing install with `install.py update` from the new tag.
- **Note.** The skill was not installed on the owner's Mac (`install.py doctor`: no canonical copy). Installing
  it is F1.0.1, approved with this decision on 2026-11-22.

### D-006 — Records mode for this repository

- **Problem.** `recommend_commit` would suggest `config-only` because the repository has an MIT licence (it is
  public). For this repository, the records are the product's own showcase and the owner wants to resume from any
  machine without chat history.
- **Recommendation.** `all`. The records contain specs and plans for the product itself and quotes of approvals;
  the pre-publish scan already runs over every tracked file.
- **Alternative.** `config-only` keeps tasks private but loses cross-machine resume and the public process history.

### D-012 — Python 3.9 floor

- **Problem.** Detection wants to read TOML (`pyproject.toml`, `Cargo.toml`); `tomllib` exists only from 3.11.
  Python 3.9 and 3.10 are past end of life.
- **Recommendation.** Keep 3.9 in v1.x because macOS ships `python3` 3.9 with the Command Line Tools, and the skill
  must work there out of the box. Read only the TOML keys detection needs with a small, tested reader. Revisit for
  v2.0.

### D-016 — One AIDevWorkflow task per feature

- **Problem.** A phase is too large for one spec and one plan; a single task would mean a huge spec that cannot be
  reviewed.
- **Recommendation.** Each feature (F-ID in the phase files) is one task with its own spec and plan approvals. The
  phase is closed by a phase review (summary, evidence, roadmap update) that the owner approves before the next phase.

### D-037 — First optional solver: OR-Tools CP-SAT (accepted)

**Conditionally approved by the owner on 2026-11-22:** «موافق مبدئيًا على D-037 واستخدام Google OR-Tools CP-SAT كأول
Optional Solver داخل ORE، وموافق على تحميله وتجربته عمليًا في F6.0.2 داخل بيئة Python معزولة.» ("I approve D-037 in
principle, using Google OR-Tools CP-SAT as the first optional solver in ORE, and I approve downloading it and trying it
in practice in F6.0.2 inside an isolated Python environment.") Final adoption depends on the trial meeting every
condition below; if it does not, alternatives are studied. The owner restated the principle: «No proof of optimality,
no claim of optimality.» The proof standard is never lowered to fit the solver.

| ID | Condition set by the owner |
|---|---|
| C1 | ORE is not tied to any solver: an extensible solver adapter architecture |
| C2 | The core stays light; OR-Tools dependencies are never forced on users |
| C3 | Version and dependencies compatible with Python 3.9 on macOS, Windows and Linux |
| C4 | First version limited to integer models that can be verified exactly; no silent rounding |
| C5 | Strict Optimality Mode: verify every constraint, the objective value, the best bound and the optimality gap |
| C6 | Never rely on the `OPTIMAL` status alone (CP-SAT can return it when a gap limit is reached) |
| C7 | Absolute and relative gap limits set to match the strict proof policy; numerical precision and integer overflow checked |
| C8 | Solver-reported optimality and independently verified optimality are kept distinct |
| C9 | Results compared with exhaustive enumeration on small problems with known solutions, to prove the adapter correct |
| C10 | Cases tested: infeasible, feasible but not proven optimal, timeout, resource limit, invalid model, cancellation |
| C11 | Real limits on time, memory and threads, not only solver settings where these give no sufficient guarantee |
| C12 | CP-SAT limits, unsupported problem types and the proof level it can give are documented |
| C13 | The agreed proof criteria are not relaxed because the solver cannot meet them |

Trial results and evidence: [ore/CPSAT_TRIAL.md](ore/CPSAT_TRIAL.md).

**Owner's answers after part 1 of the trial (2026-11-22), quoted:**

- «Push: Yes. Push the current branch and run the CI tests and CP-SAT trials on Linux and Windows.»
- «P-1: Yes. Add CANCELLED as a distinct termination reason. Preserve any feasible solution found before
  cancellation separately, without claiming optimality.»
- «P-2: Yes. Accept CP-SAT’s infeasibility result at G2, provided it is explicitly labelled as proven by the solver
  under the approved model, but not independently certified. Do not classify the reported conflict set as minimal
  unless minimality has been proven.»
- «P-3: Yes. Pin the tested OR-Tools version and compatible dependencies for each supported Python version. Future
  upgrades must pass compatibility, mathematical correctness, optimality and regression tests before approval.»

Additional requirements from the owner (R1–R6):

| ID | Requirement |
|---|---|
| R1 | Verify that resource limits and external watchdog enforcement work correctly on Linux and Windows |
| R2 | Keep the 46-second cold-start import documented and investigate whether it is reproducible |
| R3 | Keep OR-Tools completely optional and isolated from the Core Engine |
| R4 | Preserve the distinction between solver-proven results (G2) and independently certified results |
| R5 | Never downgrade the required proof level automatically to obtain a successful result |
| R6 | Do not mark untested platforms or unsupported mathematical models as verified |

«D-037 remains approved in principle until the cross-platform validation is complete and the final evidence is
presented for review.»

**Final approval by the owner on 2026-11-22**, after the cross-platform evidence
([ore/CPSAT_TRIAL.md](ore/CPSAT_TRIAL.md); CI `ore-cpsat-trial` and `tests` green at `3837bb2` and `6188b29`):

> «Final approval granted for D-037. Google OR-Tools CP-SAT is officially approved as the first optional ORE solver,
> strictly within the supported ore/1 v1 scope and subject to all documented verification, security, resource-control
> and optimality requirements.»

| ID | Condition of the final approval (owner's words, condensed) | Where it is enforced |
|---|---|---|
| FA-1 | Keep G2 solver-proven and G3 independently certified results distinct; never downgrade the required level automatically | STRICT_OPTIMALITY_POLICY §3 labels; verifier (F6.3.2) |
| FA-2 | macOS memory enforcement is documented as watchdog-based, not a guaranteed hard limit; a problem that requires strict OS-level memory enforcement where it is unavailable is refused | STRICT_OPTIMALITY_POLICY §5; execution controller (F6.4.1) |
| FA-3 | Both Windows controller fixes stay as permanent regression tests | `ore-cpsat-trial` workflow (also on `main` and pull requests); acceptance criteria of F2.5.2 and F6.4.1 |
| FA-4 | The tested solver version stays pinned; any upgrade is revalidated before approval | `cpsat_trial/requirements-py*.txt`; F6.2.3 |
| FA-5 | Verified platforms, Python versions and problem classes are clearly separated from untested or unsupported ones | CPSAT_TRIAL §6 support matrix |
| FA-6 | OR-Tools stays optional and isolated from the core engine | D-032; CI check in `ore-cpsat-trial` |
| FA-7 | The cold-start delay is a known observation; its suspected cause is not presented as fact | CPSAT_TRIAL §3.4 |
| FA-8 | The latest CI run is verified before closing validation tasks | Done for F6.0.2 (run of `6188b29`) |

The supported mathematical scope is **not** expanded without new validation and approval: bounded integer/Boolean
variables, linear and enforced linear constraints, one integer objective (after exact scaling).
