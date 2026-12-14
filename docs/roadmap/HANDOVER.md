# Handover — authoritative entry point for resuming development

Verified 2026-12-06 against `phase-1/foundations` at `de4d1ca97f25dbcaf5d7fb19b308a712cabddc36` and the local machine. Read this file first, then only the documents it links. Do not repeat completed research, reviews or implementation. Reply to the owner in Arabic (technical identifiers stay as they are).

## 1. Verified state

| Item | Value |
|---|---|
| Repository | https://github.com/ahmedzein-dev/ai-dev-workflow (MIT, Python standard library only) |
| Development branch | `phase-1/foundations` (v1.0.4 plus F2.7.2 and its records; see `git log`) |
| Release | `v1.0.4` (annotated tag on `0f1e8aa`, GitHub release published 2026-12-08). Earlier: `v1.0.3` on `7586112` |
| Installed managing engine | **v1.0.4**, user-level copy `~/.agents/skills/ai-dev-workflow`, symlinked from `~/.claude/skills/` and `~/.gemini/config/skills/`. Backup of v1.0.3: `~/.aidw-backups/ai-dev-workflow-v1.0.3-20261208` |
| Engine rule | The installed stable engine manages every task (self-hosting). Never replace it with a development copy without separate owner authorization |
| Roadmap | 20 phases, **239** features; **Practical MVP 62** (52 completed, 10 remaining); 23 deferred in the scope decisions; historical 52 / 64, recalculated 52 / 62. Verified by `tests/test_roadmap_data.py` |
| Closed tasks | UXR-6, `f1-7-1-completion`, `b2-pa-requirements-trace`, `b2-pb-decisions`, `ux-next-action-f1-7-2`, `f1-1-2-detection-report` (all Completed with Limitations), `practical-mvp-roadmap` (Completed) |
| Last CI | run 47623898099 on `de4d1ca`: success. Release candidate `7586112`: 7/7 |

Local root: `~/Documents/ChatGPT/AIDevWorkflow/`. Each sub-folder is a git worktree or clone; their `origin` is a local path, so **push to the GitHub URL**, not to `origin`.

| Folder | Purpose |
|---|---|
| `formal-mvp-roadmap` | Branch `docs/practical-mvp-reconciliation` = `de4d1ca`, clean. Use it or a fresh worktree from `phase-1/foundations` for new work |
| `formal-uxr6` | Branch `safety/uxr-6-release-safety`. Holds uncommitted task-only `.ai-dev-workflow/config.json` and `templates/uxr-6-approved-structure.*`. **Keep, never commit, never use as project config** |
| `formal-f272` | Separate clone with the F2.7.2 candidate (section 4) |
| `formal-f*`, `integration-*`, `release-candidate-*`, `pilot-*` | Earlier feature candidates and rehearsals; leave untouched |
| `MUR_Review/` | Review packages, proposals, evidence notes, `.venv-f173-checks` (ruff, mypy) and the v1.0.2 backup |

## 2. Approved decisions (do not reopen)

Authoritative texts: [DECISIONS.md](DECISIONS.md) D-030, D-046, D-047 (historical MVP), D-048 (Option A), **D-049** (Product Experience Recovery), [MASTER_ROADMAP.md](MASTER_ROADMAP.md), [PROGRESS.md](PROGRESS.md), [phases/](phases/). Summary:

1. The MVP is the smallest useful end-to-end engineering partner: engineering intelligence, adaptive questioning, requirements and dependency discovery, UI/UX, visual and interaction design intelligence, cross-disciplinary coordination, evidence-based decisions, delivery, and approval, security and evidence integrity. "Powerful Inside. Simple Outside. Value over complexity. Proof, not assumptions."
2. Reuse existing profiles, records, instructions and engine mechanisms. No new engines, modes or approval stages.
3. Design capabilities are acceptance criteria of existing features (F3.1.3, F3.2.2, F3.4.2, F4.2.2, F4.4.1, F4.4.2, F4.5.1, F5.5.1, F5.6.1): review of existing UI, usability and visual problems against named principles, professional coherent UI when design is delegated, accessibility, states, responsive behavior, rendered-result verification as required checks in TESTING (kept apart from code tests; unavailable visual evidence is Not Verified or Blocked), messages to designers, backend, product owners, QA, DevOps and security.
4. Option A: expanded events, hash-chained event log and generalized corruption recovery (F2.1.2, F2.4.1, F2.4.2) are deferred. The MVP does **not** detect tampering with the event history. Phase 6 and Phase 9 still depend on them.
5. A multi-component repository is detected and reported only; silently omitting a required check is never success (TD-03; F1.1.3 and F1.4.1 own the full fix).
6. UXR-6 limitation: a check needed for a mandatory criterion must be required, run with its full invocation and declare its inputs; optional or supplemental checks alone never establish it.

## 3. Bundles and mandatory dependencies

**D-049 recovery order.** Bundle 1 delivers F2.5.3, F2.6.3 and baseline F2.2.2. Bundle 2 delivers the continuous journey, internal simplification and the minimum versioned client contract. Bundle 3 delivers F1.6.1, F1.6.3, F1.7.4, F3.4.2, F4.5.1, F5.6.1 and F5.6.2. Bundle 2 and client-contract validation are mandatory acceptance conditions independent of the feature count. Trial evidence compares a native coding agent, the existing workflow and the simplified workflow.

## 4. Exact next action

**2026-12-14 closure checkpoint.** Use the pinned candidate skill for the recovery tasks. Keep the installed copy unchanged. The three implementations are present locally. See the [Bundle 1 evidence map](PROGRESS.md#bundle-1-qualification). Complete the outstanding platform and lifecycle checks once for the consolidated candidate. Preserve the original checks and failed attempts. Keep the configured serial command authoritative.

Before hosted execution obtain owner authorization for the exact history-safe refs and pull request. A push alone omits the task-record job. Do not expose the private path in earlier history. Keep migration, integration, installation and release decisions separate. After acceptance move directly to Bundle 2 under D-049. Reopen performance work only for a new material defect or measured regression.

Bundle 1 carries all applicable F2.6.3 assignments from `docs/bundle3-prep` at `57bf076`, including FEATURE_SPEC_ADDENDA, FINDINGS_REGISTER and TECHNICAL_DEBT. TD-34, TD-40, TD-41, TD-27, TD-28, AI-7, AI-8, CF-11/SD-4, R-1 through R-5, TD-48, TD-49, TD-50 and the audit-disposition fix stay in scope. TD-26 remains in R-4 and TD-52 through TD-54 in R-5. TD-51 and TD-55 stay with Claude's F2.5.3. TD-40 is the first isolated Codex correction. Separate advanced signed-approval qualification from baseline tests without removing baseline security cases. Advanced approval is outside the default MVP and remains unqualified for supported shipment.

## 5. Technical debt, limitations, guarantees

- Debt and risks: [TECHNICAL_DEBT.md](TECHNICAL_DEBT.md) (TD-19 approval authenticity, TD-29 multi-file persistence, TD-30 internal writers, **TD-31** event log and recovery), [RISK_REGISTER.md](RISK_REGISTER.md) (R-29), [docs/security.md](../security.md), [CHANGELOG.md](../../CHANGELOG.md) 1.0.3 entry for the owner-accepted UXR-6 limitations (F-9 to F-14, F-19 to F-21).
- Not provided by the MVP: event-log tamper detection and generalized recovery; pattern-based secret detection only; Windows directory durability; mixed-engine concurrency; upgrade and rollback exercised on macOS with Python 3.13 only.
- Guarantees that must never weaken: hash-bound approvals and frozen snapshots, approval channel provenance (A0/A1 labels), task and `ACTIVE` locks, state validation, durable per-file writes, revision-bound current evidence, profile minimum depth, no mandatory criterion from optional checks.

## 6. Policies and roles

- **Owner approval:** the owner approves specs, plans, integration into `phase-1/foundations`, tags, publication and installed-engine replacement, each separately and in their own words, quoted with `approve --evidence`. No agent, subagent report or notification counts as approval. Silence is not approval.
- **Claude Code / Codex:** implement under the installed engine (`new`, `discover`, spec, plan, `preflight`, `step`, `run`, `outcome`, `close`); both may resume each other's tasks through the records. Commit records separately from source, never force-push, never commit task-specific config or templates.
- **ChatGPT role:** independent, read-only access to the GitHub repository, commits, source code and CI results. No direct access to the local machine or to uncommitted files. Its reviews rely on committed artifacts, full SHA-256 fingerprints and zip review packages in `MUR_Review/`.
- **Independent audit:** a separate-context reviewer (subagent or other agent) before closing a task, with Critical and Important findings fixed or owner-accepted.
- **Model and effort policy (owner, 2026-12-06):**
  - Haiku 5.5: simple operations, file extraction and administrative tasks.
  - Sonnet 5.5 Medium: default for routine engineering, implementation and planning.
  - Sonnet 5.5 High: genuinely complex engineering tasks that need deeper reasoning.
  - Opus 5.5: complex architecture, security and critical engineering decisions, only when justified.
  - Ultracode: OFF by default.
  - One execution agent by default. Additional agents only for independent verification or when their benefit justifies the usage.
  - Before each execution task, recommend exactly one model, one fixed effort level, Ultracode status, agent count and a brief justification.
  - Optimize engineering quality, execution speed and usage consumption without compromising correctness, security or mandatory verification.
  - Independent audits must not be run by the agent that wrote the change.
- **Efficiency policy (owner):** deliver usable capabilities over infrastructure; group related work; reuse valid evidence; minimize rereading and reports; continue authorized work without avoidable interruptions; never trade correctness or security for usage; stop at each stated boundary.
- **Accelerated execution and tiered verification (owner, 2026-12-08, permanent):** finish the Practical MVP as fast as is safe (ambitious target: seven days from 2026-12-08; track elapsed time, delivered capabilities and genuine blockers). Continue authorized work until a genuine blocker or mandatory approval; group features into the largest coherent packages; batch approval requests and send one consolidated report (delivered capabilities, verification, progress, grouped approvals); use isolated worktrees and keep working while CI is pending; prepare the next package early; fix Critical and Important findings in scope and defer other improvements until after the MVP. Verification tiers: focused tests while implementing; relevant regression tests during development; full local suite, privacy, lint and type checks at package completion; the complete cross-platform CI matrix on the final reviewed candidate before integration; release-specific verification before release. Reuse earlier evidence only where valid under the current engine policy. If a hosted-runner outage is the only failure, do not retry endlessly: look for an equivalent runner or isolated local environment and keep the required OS, Python version, coverage and candidate identity. Never weaken mandatory gates, coverage, evidence freshness or security; no fabricated approvals, premature closure, unauthorized release or installed-engine replacement.
- **Approval readiness (owner, 2026-12-08, permanent):** before presenting any spec, plan or other artifact for owner approval, verify that it satisfies every mandatory approval-gate requirement, not only `spec-check` or `plan-check`: the depth-specific fields (`core/depth_policy.py` rules for the resolved level), required records, dependencies, review and validation rules, and the prerequisites that `approve` and `stage` enforce. Resolve every mandatory deficiency first. An artifact edited after approval gets a new hash and needs a new approval, so completeness must be checked before the request. This removes avoidable approval cycles and never weakens a governance or verification requirement. Applies to every task and every account.
- **Git:** author commits with the project identity (`git log -1 --format='%an <%ae>' 82c5d79`, a GitHub noreply address); end messages with the `Co-Authored-By` line the session specifies. Push to `https://github.com/ahmedzein-dev/ai-dev-workflow` by explicit URL. `gh` and pushes need network access outside the Bash sandbox.
- **Do not touch:** FlutterOps or any unrelated repository or session.

## 7. Recovering context efficiently

1. Read this file, then [PROGRESS.md](PROGRESS.md) "Now" and the newest log entries.
2. For a feature: its row and acceptance criteria in `phases/PHASE_0N.md`, its decisions in [DECISIONS.md](DECISIONS.md), then `roadmap-data.js` for status. Do not read the whole roadmap.
3. For an earlier task: `.ai-dev-workflow/tasks/<task>/report.md`, then `verification.md` and `audit.md` only if needed. Existing approvals and evidence stay valid; renew only what the engine reports stale.
4. For the engine: `python3 ~/.agents/skills/ai-dev-workflow/scripts/workflow.py status <task> --agent <name>` and its references under `~/.agents/skills/ai-dev-workflow/references/`.
5. Checks: `cd tests && python3 -m unittest`, `python3 tools/prepublish_check.py`, `python3 tools/check_version_consistency.py`; ruff and mypy via `MUR_Review/.venv-f173-checks/bin/`.
6. Memory outside the repository (per account) is a convenience only; this file and the linked documents are authoritative.

## 8. Never in this repository

No credentials, tokens, personal data or private notes. The privacy scan (`tools/prepublish_check.py`) runs in CI.
