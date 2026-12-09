# Feature Spec: F1.7.2 — One clear next action and progressive disclosure

---

## 1. Requirements

**Goal (one sentence):**
A developer can identify the one safe next action and its reason from a task status, resume result, refusal or edit-hook denial, and request the supporting detail without losing approval or security information.

**User story:**
As a developer using AIDevWorkflow, I want a concise recommendation before the workflow detail so that I can act safely without reconstructing the next step from records and stage names.

**Functional requirements:**
- **FR-1:** For task-specific plain-text `status` in each of the eleven stages, including active, paused, blocked and closed states, put a single actionable `Next:` recommendation first. The following compact lines identify verified work done, the item needing attention, why it matters and what follows the action. If no action is needed, say that explicitly. Do not claim an incomplete check or approval is done.
- **FR-2:** Plain-text `resume` uses the same recommendation and compact context based on the state after resume; it names preflight before any code edit in IMPLEMENTATION or FIXING. Resuming does not itself run preflight or change the gate rules.
- **FR-3:** A task-specific `status --details` shows the existing full status information, including approval validity, progress, warnings and reference path, after the concise recommendation. The default output points to this on-demand view and to task records. Existing `status --json` keys and value meanings remain compatible; detailed data is not removed from the engine API.
- **FR-4:** For CLI `WorkflowError` refusals, show a concise safe next action first, followed by the unabridged material reason and any original recovery command. Preserve the exit code, stderr/stdout channel behavior, refusal timing, no-write guarantee and secret redaction. If the engine cannot determine a unique, safe and valid corrective action, the refusal is left exactly as before: no next-action line is added and no generic guidance is generated.
- **FR-5:** Claude pre-edit hook denials lead with a concise safe next action in the existing `permissionDecisionReason` text and retain the specific blocking reason, security information and recovery instruction. Keep the hook's JSON shape, allow/deny decision, session binding, fail-closed behavior and optional logging unchanged. The prompt reminder gives the same safe next action before stage detail.
- **FR-6:** Recommend an explicit `stage` command when the current stage has one valid non-approval successor and its prerequisites are satisfied. Never recommend or perform a stage transition across SPEC_APPROVAL or PLAN_APPROVAL without the exact human approval; never auto-advance a stage in this feature. Blockers, invalid approvals and required preflight take priority over administrative transitions.
- **FR-7:** The compact view keeps material risks, uncertainty, blocking dependencies, stale or failed required checks, missing or invalid hash-bound approvals, and security-relevant denials visible. Details may elaborate them but cannot be the only place they appear. A paused, malformed or unavailable task must not be described as ready to edit.
- **FR-8:** Derive presentation from the existing engine summary, state, dependency and gate results; keep workflow decisions in the engine rather than duplicating stage policy in the CLI or hooks. Preserve local-only operation, manual invocation, approval records and current public command/API behavior except the reviewed human-readable presentation and the opt-in details flag.
- **FR-9:** Review all changed status, resume, refusal and hook golden outputs against the prior fixtures, with explicit owner approval before editing any golden fixture. Add focused stage, gate, security and compatibility tests that pin the underlying behavior; pass the full configured unit and privacy checks on the final code.

**Out of scope (do NOT build):**
- [ ] Automated stage transitions, new approval mechanisms, trusted-identity work under TD-19, or a new workflow stage.
- [ ] Dashboard, mobile UI, adaptive Quick/Standard/Deep policy, question-ledger work or broader Phase 2 gate-table changes.
- [ ] Changes to F1.7.1 baseline evidence, numerical usability targets, or an improvement claim from this specification alone.
- [ ] Rewriting existing refusal/security pins merely to make new wording pass; changed golden bytes require separate reviewed authorization.

---

**Affected requirements:** F1.7.2 in PHASE_01.md and AC-10 of F1.7.1 (the baseline this task is measured against); FR-1 to FR-8 below.

**Impact notes:** Output wording and ordering of `status`, `resume`, CLI refusals and Claude Code hook reasons change; the exit code, stdout and stderr channels, refusal timing, redaction, JSON output, task-file bytes and every gate decision stay as they are. The `workflow-help` golden output changes only as the owner approved (diff c1294535).

**Relevant questions:** Not applicable — no question remains open; the owner decided the FR-4, EC-7 and AC-5 amendment of this version.

**Applicable NFRs:** Python 3.9 standard library only; output deterministic for the same task state; no write is added to any task file by a read or refusal path; synthetic secrets in input are never printed (existing redaction unchanged); JSON and task-list output stay compatible with their preserved contracts.

**Failure cases:** An unknown or unsafe refusal, an invalid session or ACTIVE pointer, a malformed task state, a blocked stage transition and an unreadable record each leave the existing output and fail-closed behavior unchanged and add no guidance line (see EC-1 to EC-9).

## 2. Edge Cases

| ID | Scenario | Expected Behavior |
|----|----------|-------------------|
| EC-1 | A task is waiting for spec or plan approval | The recommendation requests approval of the exact document version; it does not suggest `stage` or code editing; the hash and gate remain visible. |
| EC-2 | An approval snapshot or current document hash is invalid | The compact view names the invalid approval and renewed-approval need; no ready-to-edit or stage-transition advice appears. |
| EC-3 | A dependency blocks the current or next gate | The first recommendation names the dependency or its owner and directs resolution; the detailed view retains its identifier and gate. |
| EC-4 | A task is paused, closed or has no current action | Paused recommends resume; closed says no task action is required; neither claims a stage move or implementation is available. |
| EC-5 | A required test is missing, stale or failed | The compact view names the affected check and necessary run or fix; the details retain full warning/evidence status. |
| EC-6 | A pre-edit hook denies a secret-like or invalid session, or cannot validate ACTIVE/state | The JSON remains a denial; the reason states the security or validation failure without echoing sensitive input, and gives the safe recovery step. |
| EC-7 | A CLI refusal has no uniquely safe corrective command | The output is byte-identical to the output before this change (original first line and reason unchanged); no guidance line is added and no unsupported stage or approval is suggested. |
| EC-8 | `status --json` or status list is used by an existing caller | JSON data and short list behavior retain their existing contract; the new plain-text task detail is opt-in for callers that request it. |
| EC-9 | `status --json --details` is requested together | JSON takes precedence and retains the existing structured result; the detail flag adds no JSON fields or duplicate text. |

---

## 3. Constraints (must NOT change)

- **Protected files / modules:** Do not edit approved task snapshots, state files by hand, F1.7.1 records, roadmap files, installed v1.0.1 engine, or unrelated project code. The isolated clone is the only preparation workspace.
- **Public contracts:** Preserve existing command names, arguments and exit codes; `status --json` data fields; engine API semantics; Claude hook JSON and decision contract; approval, preflight and refusal enforcement. The optional `--details` flag extends only task-specific plain-text status.
- **Allowed packages:** Python standard library and existing project dependencies only; no new package is needed or approved.
- **Architecture:** `aidw.api.task_summary` already derives task state, `aidw.core.gates` owns transitions, `aidw.cli.commands` and `aidw.cli.helpers` print CLI results, and `aidw.agents.claude_hooks` formats hook messages. Reuse these boundaries; any shared recommendation logic belongs beside engine state/gate interpretation, not as a second policy in the front ends. The exact structures are reviewed in the plan after inspecting the affected code.
- **Scope:** Human-readable `status`, `resume`, CLI refusal and Claude-hook denial/reminder presentation, their tests and approved golden fixtures. No broad refactor.
- **Interaction impact (D-045):** This is a small change to existing output plus one optional `status --details` flag. The current `Next:` and `--json` surfaces already expose state, but the current default prints approval and stage details before a long generic action; `--json` is structured data rather than a concise human explanation. Reordering the existing information and making the old detail explicit should reduce scanning without adding a new prompt, record, gate or mandatory step. Validate with representative UX-A and UX-B cases against the verified F1.7.1 baseline; report outcome quality and user effort with availability labels, and do not infer benefit from output changes alone.
- **If anything is unclear:** Resolve it from inspected code and approved records, or bring a concrete decision to the owner; do not guess a gate, risk, approval or success state.

---

## 4. Acceptance Criteria

- **AC-1:** Given each of the eleven active task stages, when plain-text task `status` runs, then its first line is one safe `Next:` action and the compact view states verified done work, attention, reason and following step without a false completion claim.
- **AC-2:** Given paused, blocked and closed tasks, when task `status` runs, then the recommendation matches that state and no unavailable code edit or approval bypass is suggested.
- **AC-3:** Given a task resume in IMPLEMENTATION or FIXING, when `resume` prints, then it leads with a preflight recommendation and leaves preflight and all gates unenforced until the existing command runs.
- **AC-4:** Given a task with approvals, progress and warnings, when `status --details` runs, then its full prior diagnostic fields follow the recommendation; when `status --json` runs, then its existing keys and meanings remain compatible.
- **AC-5:** Given representative `WorkflowError` refusals, when the CLI returns, then (a) where a unique, safe and valid corrective action exists the first diagnostic line gives it, and (b) otherwise the output is unchanged; in both cases the material original reason remains available, and exit code, channels, timing, redaction and task-file bytes match their preserved contracts.
- **AC-6:** Given pre-edit hook denials for stage, approval, preflight, invalid session and malformed active-state cases, when the hook responds, then the existing JSON decision remains deny, the reason leads with a safe action and retains the security/gate cause without leaking input.
- **AC-7:** Given a stage with one valid non-approval successor, when status or a reminder is shown, then it suggests the explicit stage command; given an approval gate or blocker, it does not suggest a bypass or auto-advance.
- **AC-8:** Given material risk, uncertainty, invalid approval, blocking dependency or stale/failed required check, when the compact view renders, then the specific attention item remains visible before the on-demand details.
- **AC-9:** Given reviewed candidate output changes, when golden fixtures are updated, then an exact owner approval of those fixture changes is recorded and focused behavior, compatibility, full unit and privacy checks pass on the final code.

**Done when:**
- [ ] F1.7.1 eligible baseline and its limits are verified, and normal spec/plan approvals and preflight are recorded before code edits.
- [ ] All FR and EC behaviors are exercised by focused stage, refusal, hook, security and JSON compatibility tests.
- [ ] Any golden fixture diff has explicit owner authorization before its file changes; unchanged behavior pins still pass.
- [ ] Configured full unit and privacy checks pass on the final source; an independent audit reviews the behavior and evidence.
