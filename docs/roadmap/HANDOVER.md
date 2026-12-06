# Handover — resume without reconstructing decisions

Last updated 2026-12-06 (D-047, D-048). Written for Claude Code or Codex taking over the project.

## State

- Roadmap: 20 phases, 239 features in the master roadmap, **Practical MVP of 64 features** (24 completed, 40 planned). Source of statuses: [roadmap-data.js](roadmap-data.js); history: [PROGRESS.md](PROGRESS.md); decisions: [DECISIONS.md](DECISIONS.md) (D-047 MVP, D-048 deferred event-log integrity).
- Release: v1.0.3 published (tag `v1.0.3` on `7586112`), installed managing engine v1.0.3. UXR-6 closed Completed with Limitations; its accepted limitations are in the 1.0.3 release notes and CHANGELOG.
- The installed stable engine manages the project (self-hosting). Never replace it with the development copy without separate owner authorization. Tags, publication and engine replacement each need their own owner authorization.

## What the owner decided

1. The MVP is the smallest useful end-to-end engineering partner: engineering intelligence, adaptive questioning, requirements and dependency discovery, UI/UX, visual and interaction design intelligence, cross-disciplinary coordination (designers, backend, product owners, QA, DevOps, security), evidence-based decisions, delivery, and approval, security and evidence integrity.
2. Order: B1 Discovery (13), B2 Decisions (12), B3 Trust (8), B4 Release (7). A mandatory security or correctness prerequisite overrides the order. The supervised practical evaluation may start in B2 once F2.3.2, F2.6.2, F2.5.1 and F2.5.2 are in place.
3. F2.7.2 already has a reviewed candidate: rehearse its integration, do not rebuild it.
4. Option A: the MVP has **no event-log tampering detection and no generalized corruption recovery** (F2.1.2, F2.4.1, F2.4.2 deferred). Phase 6 and Phase 9 still depend on them.
5. Design and accessibility are acceptance criteria of existing features, not new engines, modes or approval stages (see D-047). Rendered-interface checks are required checks in TESTING, kept apart from code tests; unavailable visual evidence is Not Verified or Blocked, never Passed. Optional or supplemental checks alone never establish a mandatory criterion.
6. A multi-component repository is detected and reported only; silently omitting a required check is never success (TD-03; F1.1.3 and F1.4.1 own the full fix).

## Working rules

- Every feature needs its own specification and plan, each approved by the owner in their own words, recorded with `approve --evidence`. Never self-approve.
- Preserve existing approvals, completed work and other agents' uncommitted changes. Do not touch FlutterOps or unrelated repositories.
- Reuse valid evidence; avoid repeated research, reports and infrastructure. Value over complexity; proof, not assumptions.
- Commit records separately from source. Use the project identity from `git log -1 --format=%an` of `82c5d79`, and never commit task-specific config or templates.
- Reply to the owner in Arabic (technical identifiers stay as they are).
- Run `python3 -m unittest discover -s tests` (includes `test_roadmap_data.py`), `python3 tools/prepublish_check.py` and `tools/check_version_consistency.py`. Lint: ruff and mypy from `requirements-dev.txt`.

## Next action

**None is authorized.** The owner must explicitly instruct the start of F2.7.2 integration rehearsal and Bundle 1. Then follow the engine's own stages (`new`, `discover`, spec, plan, approvals, `preflight`, `step`, `run`, `outcome`, `close`) under the installed engine.
