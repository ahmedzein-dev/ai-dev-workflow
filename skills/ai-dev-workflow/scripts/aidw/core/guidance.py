"""One safe next action for a task, derived from the engine's own state, approval and gate results.

Presentation only (F1.7.2): nothing here writes a record, mutates state or decides a gate. The recommendation reuses
`approval_status`, `forward_problems` and the task summary, so a front end never keeps a second stage policy. The
engine still revalidates everything when the recommended command actually runs.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional
from aidw.constants import CODE_STAGES, FEATURE_GATES, NEXT, STAGES
from aidw.core import evidence as ev
from aidw.core import baseline
from aidw.core.gates import forward_problems
from aidw.errors import BaselineRefused, WorkflowError

APPROVAL_STAGES = {"SPEC_APPROVAL": "spec", "PLAN_APPROVAL": "plan"}
SHOWN_PROBLEMS = 3
CHANNEL_LABELS = {"A0": " [A0 agent-recorded]", "A1": " [A1 interactive CLI, unverified operator]"}
AGENT = "--agent <you>"


def _first_line(text: str) -> str:
    return " ".join(str(text).split())


def _problems_for(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any], target: str) -> Optional[List[str]]:
    """The engine's reasons the move to `target` is not allowed now, or None when they cannot be evaluated."""
    try:
        problems: List[str] = []
        if state.get("evidence_pending"):
            problems.append(ev.PENDING)
        elif state.get("evidence_revision"):
            problem = ev.record_problem(repo, state)
            if problem:
                problems.append(problem)
        return problems + forward_problems(repo, state, cfg, target)
    except Exception:  # noqa: BLE001 - guidance must never hide the task; an unreadable record is reported instead
        return None


def _attention(summary: Dict[str, Any]) -> List[str]:
    items: List[str] = []
    status_line = str(summary.get("status_line", ""))
    if status_line.startswith("BLOCKED"):
        items.append(f"Blocking dependency: {status_line.split('—', 1)[-1].strip()}")
    for doc_name, data in summary.get("approvals", {}).items():
        if data.get("approved_version") is not None and not data["valid"]:
            items.append(f"Invalid {doc_name} approval: {_first_line(data['message'])}")
    depth = summary.get("depth") or {}
    for problem in depth.get("depth_blockers", []):
        items.append(f"Depth blocker: {_first_line(problem)}")
    for unknown in depth.get("uncertainty", []):
        items.append(f"Uncertainty: {_first_line(unknown)}")
    for warning in summary.get("warnings", []):
        items.append(_first_line(warning))
    return items


def _done(summary: Dict[str, Any]) -> str:
    parts: List[str] = []
    for doc_name, data in summary.get("approvals", {}).items():
        if data["valid"]:
            label = CHANNEL_LABELS.get(data.get("channel") or "", "")
            parts.append(f"{doc_name} approval valid{label}")
    progress = summary.get("progress") or {}
    if progress:
        finished = sum(1 for s in progress.values() if s == "done")
        parts.append(f"{finished}/{len(progress)} plan steps done")
    return "; ".join(parts) if parts else "nothing verified yet"


def _listing(problems: List[str], target: str, slug: str) -> List[str]:
    shown = [_first_line(p) for p in problems[:SHOWN_PROBLEMS]]
    if len(problems) > SHOWN_PROBLEMS:
        shown.append(f"(+{len(problems) - SHOWN_PROBLEMS} more; `workflow.py stage {slug} {target}` lists them all)")
    return shown


def build(repo: Path, cfg: Dict[str, Any], state: Dict[str, Any], summary: Dict[str, Any]) -> Dict[str, Any]:
    """Return `action`, `done`, `attention` (list), `why`, `then` and `ready_to_edit` for the task.

    `summary` is the detailed result of `task_summary`. `ready_to_edit` is always False here: only a passing
    `preflight` in the current session authorises a code edit, never this wording."""
    slug, stage = state["id"], state["stage"]
    attention = _attention(summary)
    out: Dict[str, Any] = {"action": "", "done": _done(summary), "attention": attention, "why": "", "then": "",
                           "ready_to_edit": False}
    if state["status"] == "closed":
        out.update(action="No task action is required; the task is closed.",
                   why=f"The task finished as {state.get('outcome') or 'closed'}.",
                   then="Start a new task only if the user asks for more work.", done=out["done"])
        return out
    if state["status"] == "paused":
        out.update(action=f"Resume the task with `workflow.py resume {slug} {AGENT}`.",
                   why="While paused the task's gates do not apply and no stage move or code edit is ready.",
                   then=f"After resuming, continue in {stage}.")
        return out
    if str(summary.get("status_line", "")).startswith("BLOCKED"):
        out.update(action="Resolve the blocking dependency (or ask its owner): " + attention[0].split(": ", 1)[-1] + ".",
                   why="Approvals and the next gates stay closed until the dependency is resolved.",
                   then=f"Then continue in {stage}.")
        return out
    approvals = summary.get("approvals", {})
    stage_i = STAGES.index(stage)
    for doc_name, gate_stage in (("spec", "SPEC_APPROVAL"), ("plan", "PLAN_APPROVAL")):
        data = approvals.get(doc_name)
        if data and not data["valid"] and stage_i > STAGES.index(gate_stage) and data["approved_version"] is not None:
            earlier = "SPECIFICATION" if doc_name == "spec" else "PLANNING"
            out.update(action=f"Obtain renewed owner approval of {doc_name}.md: {_first_line(data['message'])} "
                              f"Move back with `workflow.py stage {slug} {earlier} --reason \"<why>\"`.",
                       why="An approval that no longer matches the document authorises nothing.",
                       then="Do not edit code or move forward until the exact current version is approved.")
            return out
    if stage in CODE_STAGES:
        successor = FEATURE_GATES[stage][0][0]
        problems = _problems_for(repo, state, cfg, successor)
        out.update(action=f"Run `workflow.py preflight {slug} {AGENT}` in this session before editing any code.",
                   why="Only a passing preflight authorises code edits; this status does not.")
        if problems:
            out["then"] = (f"Work through the open items, then move to {successor}: "
                           + "; ".join(_listing(problems, successor, slug)))
        else:
            out["then"] = f"Nothing else blocks moving on: `workflow.py stage {slug} {successor}` when the work is complete."
        return out
    if stage in APPROVAL_STAGES:
        doc_name = APPROVAL_STAGES[stage]
        data = approvals.get(doc_name) or {}
        successor = FEATURE_GATES[stage][0][0]
        if data.get("valid"):
            problems = _problems_for(repo, state, cfg, successor)
            if problems == []:
                out.update(action=f"Move on explicitly with `workflow.py stage {slug} {successor}`.",
                           why=f"The {doc_name} approval is recorded and valid; the engine rechecks it when the move runs.",
                           then=f"Continue in {successor}.")
                return out
        if doc_name == "spec":
            try:
                baseline.binding(repo)
            except (WorkflowError, OSError) as exc:
                why = _first_line(str(exc)) if isinstance(exc, BaselineRefused) else "Requirement baseline could not be read."
                out.update(action="Resolve the requirement baseline before asking for spec approval.",
                           why=why, then="Review spec approval readiness again.")
                return out
        version = data.get("approved_version")
        out.update(action=f"Ask the owner to approve the exact {doc_name}.md (current file {data.get('current_sha256') or 'missing'}), "
                          f"then record it with `approve {slug} {doc_name} --evidence \"<their words>\"`.",
                   why=f"The {doc_name} gate stays closed until the owner approves this exact version"
                       + (f" (last approval v{version} is not valid)." if version is not None else "."),
                   then=f"After approval: `workflow.py stage {slug} {successor}`; no stage move or code edit is available before.")
        return out
    successors = FEATURE_GATES[stage][0]
    if not successors:
        out.update(action=NEXT[stage], why="This is the final stage.", then="No further stage follows the close.")
        return out
    if len(successors) == 1:
        target = successors[0]
        problems = _problems_for(repo, state, cfg, target)
        if problems is None:
            out.update(action=f"Inspect the task records for {stage}: the engine could not evaluate the next step.",
                       why="A record could not be read, so no stage move is recommended.", then="")
        elif problems:
            out.update(action=f"Resolve before moving to {target}: " + _first_line(problems[0]),
                       why=f"The engine refuses the move to {target} until these are resolved.",
                       then=f"`workflow.py stage {slug} {target}` once clear. Stage guidance: {NEXT[stage]}")
        else:
            out.update(action=f"Move on explicitly with `workflow.py stage {slug} {target}`.",
                       why=f"Every entry check for {target} passes now; the engine rechecks when the move runs.",
                       then=f"Continue in {target}.")
        return out
    # TESTING has two successors (AUDIT or FIXING): no unique transition is recommended unless AUDIT is open.
    audit_problems = _problems_for(repo, state, cfg, successors[-1])
    if audit_problems is None:
        out.update(action=f"Inspect the task records for {stage}: the engine could not evaluate the next step.",
                   why="A record could not be read, so no stage move is recommended.", then="")
    elif audit_problems:
        out.update(action="Run the required checks and fix what is open: " + "; ".join(_listing(audit_problems, successors[-1], slug)),
                   why=f"The engine refuses the move to {successors[-1]} until these are resolved.",
                   then=f"`workflow.py stage {slug} {successors[-1]}` once clear, or `workflow.py stage {slug} FIXING --reason \"<what failed>\"` if a check failed.")
    else:
        out.update(action=f"Move on explicitly with `workflow.py stage {slug} {successors[-1]}`.",
                   why=f"Every entry check for {successors[-1]} passes now; the engine rechecks when the move runs.",
                   then=f"Continue in {successors[-1]}.")
    return out


def render(guide: Dict[str, Any], summary: Dict[str, Any]) -> List[str]:
    """The compact plain-text view; the first line is always the single recommended action."""
    lines = [f"Next: {guide['action']}",
             f"Task: '{summary['task']}' ({summary.get('type')}) {summary.get('title')} — {summary['status_line']} · "
             f"stage {summary['stage_number']}/11",
             f"Done: {guide['done']}"]
    if guide["attention"]:
        lines.append("Attention: " + guide["attention"][0])
        lines.extend("           " + item for item in guide["attention"][1:])
    else:
        lines.append("Attention: nothing needs attention beyond the next action.")
    lines.append(f"Why: {guide['why']}")
    if guide["then"]:
        lines.append(f"Then: {guide['then']}")
    lines.append(f"More: `workflow.py status {summary['task']} --details` (approvals, progress, warnings); "
                 f"records in .ai-dev-workflow/tasks/{summary['task']}/")
    return lines


def refusal_text(exc: Exception) -> str:
    """The stderr text for a refused command: the unchanged `AIDevWorkflow: <reason>` line, led by a safe next action
    only when the engine attached a specific one to the error.

    Without a specific action the output is exactly the original refusal (no generic guidance). The reason text is
    never parsed or altered, so a refusal cannot be turned into a guessed stage move or approval."""
    action = getattr(exc, "action", None)
    reason = f"AIDevWorkflow: {exc}"
    return f"AIDevWorkflow next action: {action}\n{reason}" if action else reason
