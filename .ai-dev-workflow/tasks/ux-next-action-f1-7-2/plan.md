# Implementation Plan: F1.7.2 — One clear next action and progressive disclosure

> Spec: v2 · 80b15355 (full SHA-256 `80b15355f9badd01e6f623aeef1c02125b2ccd7214a216b10c85612487280bf9`)
> Frozen once approved. Record progress with `workflow.py step`, never by editing this plan.

## 1. Goal

Make the next safe action and its reason immediately visible in task-specific status, resume, CLI refusals and Claude Code hook denials. Keep detailed evidence on demand and preserve every existing gate, security condition, public JSON/API contract and refusal side effect.

## 2. Current Behavior

`aidw.api.task_summary` builds a JSON-serializable summary from state, `status_line`, `approval_status`, `plan_steps`, `check_freshness` and `NEXT` (`skills/ai-dev-workflow/scripts/aidw/api.py`, `constants.py`). `aidw.cli.helpers.print_summary` prints stage, approvals, progress and warnings before its generic `Next:` line. `cmd_resume` then prints an additional preflight sentence in code stages; `cmd_status` has JSON and list modes but no details flag (`cli/commands.py`, `cli/main.py`). The CLI entry point prints `WorkflowError` text to stderr with its code. `claude_hooks.gate_decision` enforces editing gates, while `_deny` emits a JSON denial reason and `hook_claude_prompt` prints a stage reminder. Existing tests pin the status text, workflow help, refusal bytes/exit channels/no-write behavior and hook JSON (`tests/test_golden.py`, `test_behaviour_pins.py`, `test_preflight_and_hooks.py`). These are real compatibility constraints, not text to regenerate automatically.

## 3. Proposed Solution

Add a small, read-only guidance builder adjacent to engine state/gate interpretation (for example `aidw/core/guidance.py`). It consumes the existing task summary, approval and dependency results, stage, check freshness and the engine's existing `forward_problems` evaluation for a prospective non-approval successor. It returns a **presentation decision**, not a new gate decision or state mutation: one safe recommended action; verified done/attention/why/following-step text; material warnings; and a pointer to details. Never infer a stage move from a stage name alone. Where there is one successor and `forward_problems` is empty, suggest the explicit `workflow.py stage` command; SPEC_APPROVAL/PLAN_APPROVAL always require the actual hash-bound owner action. An invalid approval, blocking dependency, failed/stale required check, pause or missing code-stage preflight takes precedence. Preserve `NEXT` and the full existing summary for the opt-in details view.

The CLI renders a compact task-specific default and adds `status --details` for the prior diagnostic fields after the recommendation. `status --json` stays byte/meaning compatible, including when `--details` is also supplied; status-list output stays unchanged. `resume` renders the same current-state guidance after the engine resume call, but does **not** call preflight. In IMPLEMENTATION/FIXING the first action remains the separate required `preflight` command for that session.

For refusals, keep the original `WorkflowError` object, exit code, write/refusal order and material text intact. A narrow CLI formatter puts a safe next action before the original reason on stderr. It uses explicit known recovery data from the error/engine context only where a unique, safe and valid action exists; otherwise the refusal output is left exactly as before (no lead line, no generic guidance), never a guessed stage or approval. Do not print a sensitive input when identifying that blocker. The same presentation builder supplies a safe lead action for Claude hook `permissionDecisionReason` and prompt reminders, while `gate_decision`, session validation, fail-closed behavior and hook JSON keys remain authoritative and unchanged. The existing reason remains visible after the lead action.

This is presentation over established policy. A separate front-end stage map or automatically executed action would duplicate or weaken the engine and is excluded.

## 4. Affected Areas

- `skills/ai-dev-workflow/scripts/aidw/core/guidance.py` (new, small read-only presentation builder), `api.py` (only the necessary read-only summary exposure), and `cli/helpers.py`, `cli/commands.py`, `cli/main.py` (rendering and the optional task-status flag).
- `skills/ai-dev-workflow/scripts/aidw/agents/claude_hooks.py` for denial/reminder wording only; retain edit-gate decisions and session binding.
- Focused tests in `tests/test_lifecycle.py`, `test_preflight_and_hooks.py`, `test_behaviour_pins.py`, `test_golden.py` or a narrowly scoped new test file. Potential reviewed golden files: `tests/golden/status-task.txt`, `workflow-help.txt`, `refusals.json` and the historical `run-output-before-late-refusal.txt`; change other goldens only if a generated diff proves they are intentionally affected. The last file and its direct stderr assertion must still prove actual command execution, redacted stdout, ordering and exit code. No roadmap, installed stable skill, F1.7.1 record or approved snapshot edits.

## 5. Implementation Steps

- **S1:** (FR-1, FR-6–FR-8; EC-1–EC-5, EC-8–EC-9) After genuine plan approval, verify approved spec/plan snapshots, the accepted F1.7.1 baseline disposition and current dependency status; run official preflight before code edits. Capture the current status/resume/refusal/hook outputs and golden hashes on a clean copy, plus targeted baseline tests and source fingerprint. If DEP-1 evidence becomes invalid or stale, stop before implementation and resolve it through the workflow.
- **S2:** (FR-1, FR-3, FR-6–FR-8; EC-1–EC-5, EC-8–EC-9) Add the read-only recommendation builder and compact task-status renderer. Add `--details`; retain full detail/JSON/list contracts. Test all eleven stages, active/paused/blocked/closed, approvals, dependencies, check freshness and the explicit non-approval transition suggestion.
- **S3:** (FR-2, FR-6–FR-8; EC-1–EC-5) Use the same guidance for resume without calling preflight. Prove code-stage resume still requires a later explicit passing preflight and no code edit is authorized merely by wording.
- **S4:** (FR-4–FR-5, FR-7–FR-8; EC-6–EC-7) Add conservative refusal and hook presentation. Preserve complete original material reason, stderr/stdout ordering, exit code, no-write refusal bytes, synthetic secret redaction, invalid-session fail-closed behavior and hook JSON decisions. Add adversarial tests that unknown errors remain byte-identical.
- **S5:** (FR-9; AC-1–AC-9) Generate candidate golden outputs from the implementation into a **separate review artifact**; compare with current pinned bytes and present the exact diff and reason to the owner. Record explicit owner approval of the affected golden changes before editing their files, as Phase 1 requires. Keep unrelated historical goldens and no-write pins unchanged. Then update only approved fixtures and run focused plus full configured unit/privacy checks and TD-25 regressions. Obtain supported Python/OS CI against the exact final source only after a separately authorized branch push; local checks cannot be reported as CI.
- **S6:** (FR-1–FR-9; AC-1–AC-9) Recount baseline-comparable UX-A/UX-B effort and outcome quality with Measured/Estimated/Unavailable labels, conduct an independent code/security/compatibility audit, reconcile findings and verify the exact final fingerprint. An output change is not an improvement claim. Prepare the final report without closing or integrating without their separate authorizations.

## 6. Important Technical Decisions

**One engine-derived presentation.** Use the existing summary and `forward_problems` rather than a parallel stage policy in CLI/hooks. This adds one small shared module and avoids divergent advice. A hardcoded string table in each front end would be simpler to write but could recommend an illegal action when approvals or dependencies change. The guidance builder must remain read-only and must not call mutating `transition`.

**Details on demand.** Make the concise task view default and the full prior diagnostics opt-in. Retain JSON and task-list contracts, since automation and agents may depend on them. The changed human-readable task-status golden is intentional but separately reviewed.

**Refusal safety.** Preserve the original error as the authoritative reason; the lead action cannot mask it. Where no unique, safe and valid action exists, no lead is added and the output stays byte-identical. Do not derive command execution from refusal text or invent an authorization. Adding a generic lead to an unknown error is low value and is therefore not done.

**Golden integrity.** The roadmap explicitly requires owner approval of golden-output changes. Generate the candidate bytes after approved implementation work and review them before writing expected files; this is one existing approval boundary, not a new feature gate. Do not regenerate every fixture merely to make tests green.

**Consequential decisions:** Not applicable — no decision of consequence is recorded here: one engine-derived presentation reuses the existing summary and `forward_problems`, and no gate, approval, record family or stage is added or changed.

**Diagrams:** Not applicable — a presentation-only change over existing functions with no new component, data flow or state machine to draw.

## 7. Edge Cases

EC-1/EC-2: Approval stages and invalid hashes lead to exact owner/reapproval guidance, never `stage` or editing. EC-3: A blocking dependency and owner/ID stay visible. EC-4: Paused says resume; closed says no task action. EC-5: Required failed/stale/missing check is named before stage transition advice. EC-6: Invalid or secret-like session and malformed ACTIVE/task state retain fail-closed denial and redaction. EC-7: An unknown refusal is byte-identical to its prior output (no guidance line added). EC-8/EC-9: JSON and list outputs remain compatible and JSON wins over `--details`. A workflow with more than one valid next action, or a stage transition that becomes blocked between read and action, receives no automatic move; the existing engine remains the final authority when the user runs the command.

## 8. Testing Plan

- AC-1/AC-2/AC-4/AC-7/AC-8: table-driven disposable task states spanning all eleven stages, closed/paused/blocked states, invalid approvals, blocker IDs, check freshness, and `--details` content. Compare the existing API/JSON field shapes and status-list output byte-for-byte; probe a transition only where `forward_problems` permits it.
- AC-3: resume in IMPLEMENTATION and FIXING; assert no preflight history or ACTIVE preflight timestamp is created by resume; a later preflight remains required before an edit.
- AC-5: the historical refusal test compares exit code, stdout, stderr, original reason, and every task-record byte. New tests use synthetic secret-like input and unknown refusal to verify no leak or guessed action. The late-refusal test's exact stderr assertion and golden need deliberate review if the new lead action affects them; preserve actual command execution, redacted output, stdout/stderr order and exit code instead of weakening the regression.
- AC-6: Claude hooks for stage/approval/preflight/invalid-session/invalid-ACTIVE; assert denial decision and JSON keys unchanged, reason includes the security cause, and rejected input is absent from ACTIVE/logs. Prompt reminders only rephrase guidance.
- AC-9 and Done-when: exact candidate golden diffs reviewed with owner before any golden edit; focused stage/hook/security tests; configured full unit and privacy checks; TD-25, Python 3.9/3.13, Ruff/Mypy without new diagnostics; independent final-source audit. Ubuntu/macOS/Windows CI follows only an authorized push. Record actual counts and limitations, never a fabricated pass.
- UX evaluation: compare bounded valid UX-A/UX-B evidence from F1.7.1 with representative F1.7.2 runs using same outcome criteria. Capture user effort and wording clarity; do not claim measured improvement from a changed status string alone.

## 9. Risks and Dependencies

DEP-1 required valid F1.7.1 baseline evidence and formal disposition before this feature's implementation or improvement claims. The owner accepted the bounded valid pair, the original unauthorized attempt remains excluded, an independent final review confirmed the evidence, and the parent formally closed as Partially Completed; DEP-1 is now Verified as a data dependency with the complete archive in this task's evidence. This does not demonstrate improvement. DEP-2 is the separate hash-bound plan approval still pending. DEP-3 is conditional owner review of the **exact generated** golden diff before changing expected files. These decisions are not inferred from this plan. Altering CLI refusal text risks golden and human automation compatibility; retain exit/channel/record guarantees and review each changed fixture. Hook text risks masking a security denial; tests must assert the material cause remains visible. Gate checks can race with a later command; presentation is advisory and the engine revalidates on execution. The stable installed v1.0.1 manager remains unchanged; this feature is developed in the isolated clone, with integration controlled later.

## 10. Expected Result

The developer sees one safe action first and can open full details; existing approvals, checks, security refusals, hook decisions and JSON/API data remain trustworthy. Every intentional human-readable golden change is reviewable and owner-approved, and the outcome is evaluated against the accepted bounded baseline rather than assumed better.
