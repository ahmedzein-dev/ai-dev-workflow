"""The engine API: every command as a function that writes the records and returns data.

Internal and unversioned: the CLI, the Claude Code hooks and later front ends (dashboard, orchestrator) call these
functions; nothing outside this repository should rely on them yet. Rules for every function here:

- keyword parameters only, with the repository and the agent name passed explicitly (no working-directory default,
  no `AI_DEV_WORKFLOW_AGENT` lookup, no `argparse.Namespace`); pass absolute paths: a relative path (repository,
  template, config, notes) is resolved against the process's working directory, as `pathlib` does;
- the result is a JSON-serialisable dict whose keys are named in the docstring;
- a refusal raises `WorkflowError` at the same point as before F1.0.4, which is before any write except where a
  function's docstring says otherwise (`new_task`, `update_setup`, `run_check`);
- nothing is printed, `sys.argv` is never read and the process never exits.

The only environment input is `AI_DEV_WORKFLOW_HOME` (the user's template library, through `store.config`), as before.
"""
from __future__ import annotations

import hashlib
import json
from contextlib import contextmanager
from functools import wraps
import os
import re
import time
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional, Sequence, Tuple, Union
from aidw.constants import CODE_STAGES, DEP_GATES, FEATURE_MODE, INVOCATION_RE, NEXT, RECORDS, RECORD_FILES, REFERENCE, SLUG_RE, STAGES, TASK_TYPES
from aidw.infra.workspace import Workspace
from aidw.core.decision import Decision, task_authority
from aidw.constants import COMMIT_MODES
from aidw.infra.evalmemo import read_only_evaluation
from aidw.infra.git_process import deadline as git_deadline
from aidw.infra.gitutil import read_snapshot, _read_changes
from aidw.infra import text as record_io
from aidw.core.approval_review import ApprovalReview, read_review_text
from aidw.core.gates import approval_metadata_problem, report_is_current
from aidw.core.checks import (TRUNCATED_ERROR, table_problems, timeout_advice, analyzer_key, analyzer_verdict, builtin_check, execute, last_line,
                              regenerate_check_block, write_check_block)
from aidw.core.command import command_problem, failure_kind, join_command
from aidw.core import trust as trust_core
from aidw.infra import process as process_runner
from aidw.core import depth as task_depth
from aidw.core import evidence as ev
from aidw.core import baseline as requirement_baseline
from aidw.core import minimum_depth
from aidw.core import staleness
from aidw.core import trace as engineering_trace
from aidw.adapters.safe_manifest import valid_relative_path
from aidw.infra.secrets import assert_record_privacy, redact_record_privacy
from aidw.store.config import validate_check_id, validate_check_name, validate_checks
from aidw.core.depth_policy import problems as depth_problems
from aidw.core import scope as scope_core
from aidw.core.eval_context import read_only
from aidw.core.gates import (AUDIT_HISTORY_LIMIT, NOT_ESTABLISHED, approval_status, approved_declaration, audit_checked, freshness_with, audit_context_and_components, audit_is_current, check_freshness,
                             METRICS_KEY, check_label, consumption_records, context_capture, context_components, metrics_lines, current_scope, current_steps,
                             definition_problem, freshness_problem, matrix_context, plan_steps, report_change_text, report_components, scope_notes,
                             transition)
from aidw.core.profile_activation import confirm as confirm_selection, project_config_lock, proposal as profile_proposal
from aidw.core.outcome import compute_outcome
from aidw.adapters.detect import detect_checks
from aidw.core.setup import (DISCOVERY_ONLY_KEYS, RECORDS_README, apply_commit_mode, apply_commit_mode_in_clone,
                            default_template_info, discover_project)
from aidw.core.spec import judgment_flags, spec_rules_and_template, verification_items
from aidw.core.spec import plan_check as _plan_check
from aidw.core.spec import plan_check_content, spec_check_content
from aidw.core import topics as topic_report
from aidw.core.spec import spec_check as _spec_check
from aidw.errors import BaselineRefused, DecisionsRefused, ReviewChanged, WorkflowError
from aidw.infra.gitutil import (bind_worktree, change_set, change_set_with_changes, code_snapshot, find_repo,
                                git_baseline, read_fingerprint, snapshot_fingerprint, snapshot_with_changes,
                                worktree_changes, worktree_operation)
from aidw.infra.secrets import assert_no_secrets, find_secrets, redact
from aidw.infra.text import bullet_list, clean_session, load_json, make_readonly, norm, now_iso, read_text, save_json, sha256_file, sha256_text, short, write_text
from aidw.records.depth import LEVELS, MAX_OBSERVATIONS, SIGNALS, TOPIC_ID, checked_text
from aidw.records.markdown import Doc
from aidw.records.parsers import proxy_warnings, blocking_deps, parse_audit, parse_dependencies, parse_matrix, parse_report
from aidw.store.logs import LogUnavailable, prepare_log
from aidw.store.engineering import EngineeringStore
from aidw.core.environment_observe import observe_environment
from aidw.store.config import config_path, library_dir, load_config, load_rules, record_template, records_dir, task_dir, template_path
from aidw.store.lock import locked_records
from aidw.store import trust as trust_store
from aidw.store.migrate import migrate_task as _migrate_task
from aidw.store.state import activate, active_path, add_checkpoint, add_history, clear_active, list_tasks, load_state, read_active, save_active, save_state, state_path

PathLike = Union[str, Path]


# ---------------------------------------------------------------------------------------------- shared builders

def status_line(repo: Path, state: Dict[str, Any]) -> str:
    """One-line status of a task: CLOSED/BLOCKED/PAUSED with the reason, or the stage name."""
    deps = blocking_deps(repo, state, DEP_GATES) if (task_dir(repo, state["id"]) / "dependencies.md").exists() else []
    gate_index = {"spec": STAGES.index("SPEC_APPROVAL"), "plan": STAGES.index("PLAN_APPROVAL"),
                  "implementation": STAGES.index("IMPLEMENTATION"), "completion": STAGES.index("FINAL_REPORT")}
    stage_i = STAGES.index(state["stage"])
    blocking_now = [d for d in deps if gate_index.get(d["gate"] or "", 99) <= stage_i + 1]
    if state["status"] == "closed":
        return f"CLOSED — {state.get('outcome')}"
    if blocking_now:
        first = blocking_now[0]
        return f"BLOCKED — Awaiting {first['summary'] or first['id']} ({first['owner'] or 'owner not set'})"
    if state["status"] == "paused":
        return f"PAUSED — {state['stage']}"
    return state["stage"]


def task_summary(repo: Path, cfg: Dict[str, Any], state: Dict[str, Any], detailed: bool) -> Dict[str, Any]:
    """Task summary. Returns `task`, `title`, `type`, `stage`, `stage_number`, `status`, `outcome`, `status_line`,
    `updated_at`; when detailed also `approvals`, `progress`, `active_here`, `warnings`, `next`, `read`."""
    slug = state["id"]
    summary: Dict[str, Any] = {
        "task": slug, "title": state.get("title"), "type": state.get("type"), "stage": state["stage"],
        "stage_number": STAGES.index(state["stage"]) + 1, "status": state["status"], "outcome": state.get("outcome"),
        "status_line": status_line(repo, state), "updated_at": state.get("updated_at"),
    }
    if not detailed:
        return summary
    approvals = {}
    for doc_name in ("spec", "plan"):
        record = state["approvals"].get(doc_name)
        ok, message = approval_status(repo, state, doc_name)
        current = task_dir(repo, slug) / f"{doc_name}.md"
        approvals[doc_name] = {"valid": ok, "message": message,
                               "channel": record.get("channel", "A0") if record else None,
                               "approved_version": record["version"] if record else None,
                               "current_sha256": short(sha256_file(current)) if current.exists() else None}
    summary["approvals"] = approvals
    if "depth" in state or state["stage"] == "SPEC_APPROVAL":
        summary["depth"] = _depth_report(repo, state)
    steps = plan_steps(repo, state)
    progress = current_steps(repo, state)
    summary["progress"] = {s: progress.get(s, {}).get("status", "todo") for s in steps}
    warnings: List[str] = []
    if state["baseline"].get("implementation"):
        problem = ev.pair_problem(repo, state)
        if problem:
            warnings.append(problem)
    stage_i = STAGES.index(state["stage"])
    if stage_i < STAGES.index("IMPLEMENTATION") and state["baseline"].get("start"):
        pre = change_set(repo, state["baseline"]["start"], state.get("excluded", []))["task"]
        if pre:
            warnings.append("Files changed since the task started, before any implementation was approved: " +
                            ", ".join(sorted(pre)[:10]) + (" …" if len(pre) > 10 else "") +
                            ". If you made them, revert them; otherwise ask the user and exclude them with `scope --exclude`.")
    if state["status"] != "closed" and stage_i >= STAGES.index("AUDIT") and not audit_is_current(repo, state, cfg):
        warnings.append("Audit evidence changed since review started. Return to TESTING, then re-enter AUDIT.")
    if stage_i >= STAGES.index("TESTING"):
        fingerprint = read_fingerprint(repo)
        for check, result, freshness in check_freshness(repo, state, cfg, fingerprint):
            if freshness != "fresh":
                warnings.append(freshness_problem(check, freshness, result) if freshness in ("invalid", NOT_ESTABLISHED)
                                else f"{check_label(check)} is {freshness}.")
    warnings.extend(topic_report.ui_advisories(repo, state))
    active = read_active(repo)
    summary["active_here"] = bool(active and active.get("task") == slug)
    warnings.extend(shared_run_notes(repo, state))
    summary["warnings"] = warnings
    summary["audit_history"] = [{"sha256": h["sha256"][:16], "code": h["code"][:10], "reviewer": h.get("reviewer", "")}
                                for h in (state.get("audit_history") or [])[-3:]]
    summary["metrics"] = metrics_lines(state) if state.get("checks") or state.get(METRICS_KEY) else []
    summary["scope_notes"] = scope_notes(repo, state, cfg) if stage_i >= STAGES.index("IMPLEMENTATION") else []
    summary["next"] = NEXT[state["stage"]] if state["status"] != "closed" else "The task is closed."
    if state["status"] == "paused":
        summary["next"] = f"Resume first: `workflow.py resume {slug} --agent <you>`. Then: {summary['next']}"
    summary["read"] = REFERENCE[state["stage"]]
    return summary


# ------------------------------------------------------------------------------------------------ setup helpers

def resolve_template(*, template: str, rules: Optional[str] = None,
                     no_rules: bool = False) -> Tuple[Path, Optional[Path], str, str]:
    """Locate a spec template (`user:<name>` or a path) and its rules file: (template, rules or None, name, label)."""
    if template.startswith("user:"):
        name = template[5:]
        source_dir = library_dir() / "templates" / name
        template_src = source_dir / "template.md"
        rules_src: Optional[Path] = source_dir / "rules.json"
        source_label = f"user:{name}"
    else:
        template_src = Path(template).expanduser()
        name = template_src.stem
        rules_src = Path(rules).expanduser() if rules else template_src.with_name(template_src.stem + ".rules.json")
        source_label = f"file:{template_src.name}"
    if not template_src.is_file():
        raise WorkflowError(f"Template not found: {template}. Ask the user for the right template.")
    if no_rules or not (rules_src and rules_src.is_file()):
        if rules and not no_rules:
            raise WorkflowError(f"Rules file not found: {rules}")
        rules_src = None
    name = re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-") or "spec-template"
    return template_src, rules_src, name, source_label


def install_template(repo: Path, cfg: Dict[str, Any], template_src: Path, rules_src: Optional[Path], name: str,
                     source_label: str) -> None:
    """Copy a template (and its rules) into the project records and point `cfg` at it (cfg is changed in place)."""
    rules = None
    if rules_src:
        rules = load_json(rules_src)
        if rules.get("schema") != 1:
            raise WorkflowError(f"{rules_src.name} has an unsupported schema; expected 1.")
    templates = records_dir(repo) / "templates"
    write_text(templates / f"{name}.md", read_text(template_src))
    if rules_src:
        write_text(templates / f"{name}.rules.json", read_text(rules_src))
    cfg["spec_template"] = f"{RECORDS}/templates/{name}.md"
    cfg["spec_rules"] = f"{RECORDS}/templates/{name}.rules.json" if rules_src else None
    cfg["template_source"] = source_label


def change_checks(checks: List[Dict[str, Any]], without: Sequence[str], add: Sequence[str]) -> List[Dict[str, Any]]:
    """The check list with `without` ids removed and `add` (`<id>=<command>`) added; the input is not changed."""
    result = [dict(c) for c in checks]
    for cid in without or []:
        validate_check_id(cid)
        if not any(c.get("id") == cid for c in result):
            raise WorkflowError("There is no check with that ID to remove. Inspect the configured check list.")
        result = [c for c in result if c.get("id") != cid]
    for spec in add or []:
        cid, sep, command = spec.partition("=")
        cid, command = cid.strip(), command.strip()
        if not sep or not command:
            raise WorkflowError("--add-check needs <id>=<command>, for example unit='python3 -m unittest'.")
        validate_check_id(cid)
        assert_record_privacy(command, "the check command")
        problem = command_problem(command)
        if problem:
            raise WorkflowError(f"Check was not added. {problem}")
        result = [c for c in result if c.get("id") != cid]
        result.append({"id": cid, "name": cid, "command": command, "required": True, "explain": "Added by the user."})
    validate_checks(result)
    return result


def open_tasks(repo: Path) -> List[str]:
    """Ids of the tasks that are not closed."""
    return [slug for slug in list_tasks(repo) if load_state(repo, slug).get("status") != "closed"]


# ---------------------------------------------------------------------------------------------- record checks

def scan_records(repo: Path, slug: str) -> List[str]:
    """Problems for task records (and approved snapshots) that look like they contain a secret."""
    tdir = task_dir(repo, slug)
    problems = []
    paths = [tdir / name for name in RECORD_FILES]
    approved = tdir / "approved"
    if approved.is_dir():
        paths += sorted(approved.glob("*.md"))
    for path in paths:
        if path.exists():
            for kind, line in find_secrets(read_text(path)):
                problems.append(f"{path.relative_to(tdir)}:{line} looks like it contains a {kind}.")
    return problems


def validate_task(repo: Path, cfg: Dict[str, Any], state: Dict[str, Any]) -> Tuple[List[str], List[str]]:
    """Consistency of one task's records for its stage: (errors, warnings)."""
    errors: List[str] = []
    warnings: List[str] = []
    slug = state["id"]
    tdir = task_dir(repo, slug)
    for name in RECORD_FILES:
        if not (tdir / name).exists():
            errors.append(f"{name} is missing.")
    if errors:
        return errors, warnings
    errors += scan_records(repo, slug)
    stage_i = STAGES.index(state["stage"])
    if stage_i > STAGES.index("DEPENDENCIES"):
        errors += [f"dependencies.md: {p}" for p in parse_dependencies(repo, slug)["problems"]]
    if stage_i >= STAGES.index("SPEC_APPROVAL"):
        result = _spec_check(repo, state, cfg)
        if stage_i == STAGES.index("SPEC_APPROVAL"):
            errors += [f"spec.md: {p['message']}" for p in result["mandatory"]]
        if result["template_changed"]:
            warnings.append("The project template changed after this task was created.")
    if stage_i > STAGES.index("SPEC_APPROVAL"):
        ok, message = approval_status(repo, state, "spec")
        if not ok:
            errors.append(message + " Move back to SPECIFICATION and get renewed approval.")
    if stage_i > STAGES.index("PLAN_APPROVAL"):
        ok, message = approval_status(repo, state, "plan")
        if not ok:
            errors.append(message + " Move back to PLANNING and get renewed approval.")
    if stage_i < STAGES.index("IMPLEMENTATION") and state["baseline"].get("start"):
        pre = change_set(repo, state["baseline"]["start"], state.get("excluded", []))["task"]
        if pre:
            warnings.append("Files changed before implementation was approved: " + ", ".join(sorted(pre)[:10]))
    if stage_i >= STAGES.index("AUDIT"):
        rows, problems = parse_matrix(repo, slug)
        errors += [f"verification.md: {p}" for p in problems]
        warnings += proxy_warnings(rows)
        for check, outcome, freshness in check_freshness(repo, state, cfg):
            if freshness != "fresh":
                warnings.append(freshness_problem(check, freshness, outcome) if freshness in ("invalid", NOT_ESTABLISHED)
                                else f"{check_label(check)} is {freshness}.")
    if stage_i >= STAGES.index("FINAL_REPORT") and state["status"] != "closed":
        audit = audit_checked(repo, state)
        if stage_i == STAGES.index("FINAL_REPORT") and state["history"] and \
                state["history"][-1].get("from") == "AUDIT":
            errors += [f"audit.md: {p}" for p in audit["problems"]]
    if state["status"] == "closed":
        report = parse_report(repo, slug)
        errors += [f"report.md: {p}" for p in report["problems"]]
    return errors, warnings


# ------------------------------------------------------------------------------------- identity values (TD-25)

def _assert_clean_value(value: str, where: str) -> None:
    """The secret check for one identity value, over the value itself and its JSON form. `state.json` is scanned as
    JSON, where a line break becomes `\\n`; scanning both forms means a value the later `state.json` check would refuse
    is refused here, before anything runs or is written (audit F-1). The message never contains the value."""
    assert_no_secrets(value, where)
    assert_no_secrets(json.dumps(value, ensure_ascii=False), where)


def _check_agent(agent: str) -> None:
    """Refuse a secret-like agent name before anything runs or is written. The message names the field, never the
    value. Pattern-based detection: a credential in a format the scanner does not know is not recognised."""
    _assert_clean_value(agent, "the agent name")


SESSION_FORMAT = "The session id must be 1–256 printable characters without spaces."


def session_problem(session: Optional[str]) -> Optional[str]:
    """Why a session id must be refused, or None when it passes or is a placeholder `clean_session` drops (empty,
    `${…}`, `none`, `null`). One rule for the CLI and the Claude Code hooks; the message never contains the value.

    The secret check is pattern-based detection; the format rule (1–256 printable characters without whitespace)
    bounds structure only and does not detect secrets."""
    value = clean_session(session)
    if value is None:
        return None
    if len(value) > 4096:  # far beyond any session id: refused before the regex scan, which is slow on huge input
        return SESSION_FORMAT
    try:
        _assert_clean_value(value, "the session id")
    except WorkflowError as exc:
        return str(exc)
    if not (len(value) <= 256 and value.isprintable() and not any(ch.isspace() for ch in value)):
        return SESSION_FORMAT
    return None


def _check_session(session: Optional[str]) -> None:
    """Refuse a secret-like or malformed session id before anything runs or is written."""
    problem = session_problem(session)
    if problem:
        raise WorkflowError(problem)


# ------------------------------------------------------------------------------------------- loading a task

def _root(repo: PathLike) -> Path:
    """The repository root for an explicit path; the API never falls back to the current directory.

    An empty path or a path of spaces is refused: `pathlib` would turn either into the current directory (on Windows
    also a path of spaces). The CLI resolves those values itself, exactly as before F1.0.4.
    """
    if not str(repo).strip():
        raise WorkflowError("The engine API needs an explicit repository path.")
    return find_repo(str(repo))


def _task(repo: PathLike, task: str) -> Tuple[Path, Dict[str, Any], Dict[str, Any]]:
    """Repository root, project config and task state, loaded in the same order as the CLI always did."""
    root = _root(repo)
    cfg = load_config(root)
    state = load_state(root, task)
    return root, cfg, state


def migrate_task(*, repo: PathLike, task: str, agent: str, apply: bool = False,
                 rollback: Optional[str] = None) -> Dict[str, Any]:
    """Preview, explicitly apply, or roll back one registered task-state migration.

    Returns an action, task, affected file/backup where applicable, schema details, and changed.
    No converter is registered in F1.0.5; schema-1 preview is a read-only no-op.
    """
    _check_agent(agent)
    return _migrate_task(_root(repo), task, apply=apply, rollback=rollback)


def _locked_task_change(*, active: bool = False) -> Any:
    """Guard one API read-modify-write call; ACTIVE is always acquired before task locks."""
    def decorate(func: Any) -> Any:
        @wraps(func)
        def wrapped(**kwargs: Any) -> Any:
            _check_agent(kwargs["agent"])
            if "session" in kwargs:
                _check_session(kwargs["session"])
            tasks = [kwargs["task"]]
            with worktree_operation(str(kwargs["repo"])) as root, locked_records(root, active=active):
                # An ACTIVE-changing call can also pause the previously active task.
                if active:
                    current = read_active(root)
                    if current and current["task"] != kwargs["task"]:
                        tasks.append(current["task"])
                with locked_records(root, tasks):
                    if active and current and current["task"] != kwargs["task"]:
                        load_state(root, current["task"])
                    return func(**kwargs)
        return wrapped
    return decorate


# ------------------------------------------------------------------------------------------ setup and tasks

def apply_clone_commit_mode(*, repo: PathLike, cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Apply the project's records commit mode in this clone if it is not applied yet. Returns `message` (the notice
    for the user, or None when nothing was applied). Used by the `ensure_commit_mode` compatibility wrapper.

    `repo` must be the repository root, as for the old `ensure_commit_mode`: it is used as given, not resolved.
    """
    if not str(repo).strip():
        raise WorkflowError("The engine API needs an explicit repository path.")
    return {"message": apply_commit_mode_in_clone(Path(repo), cfg)}


def discover_setup(*, repo: PathLike) -> Dict[str, Any]:
    """Setup proposal for a repository (nothing is written). Returns the discovery report: `repository`, `existing`,
    `instruction_files`, `template`, `template_candidates`, `user_templates`, `suggested_checks`, `ci_commands`,
    `records`."""
    return discover_project(_root(repo))


def _locked_project_config(func: Any) -> Any:
    @wraps(func)
    def locked(**kwargs: Any) -> Any:
        _check_agent(kwargs["agent"])
        with worktree_operation(str(kwargs["repo"])) as root, project_config_lock(root):
            return func(**kwargs)
    return locked


def inspect_profile_selection(*, repo: PathLike, ids: Sequence[str] = ()) -> Dict[str, Any]:
    return profile_proposal(_root(repo), ids)


def confirm_profile_selection(*, repo: PathLike, ids: Sequence[str], confirmation: str,
                              agent: str) -> Dict[str, Any]:
    _check_agent(agent)
    return confirm_selection(_root(repo), ids, confirmation)


@_locked_project_config
def init_project(*, repo: PathLike, template: Optional[str], commit: Optional[str], agent: str,
                 rules: Optional[str] = None, no_rules: bool = False, standards: Optional[str] = None,
                 config: Optional[str] = None, project: Optional[str] = None, project_notes: Optional[str] = None,
                 without_check: Sequence[str] = (), add_check: Sequence[str] = ()) -> Dict[str, Any]:
    """Set up AIDevWorkflow in a repository. Returns `source_label`, `has_rules`, `commit`, `checks` (ids) and
    `exclude` (the git exclude file written for `config-only`/`none`)."""
    _check_agent(agent)
    root = _root(repo)
    cfg_file = config_path(root)
    if cfg_file.exists():
        raise WorkflowError("AIDevWorkflow is already set up here; reuse its settings. To change them, use --update "
                            "with --commit, --standards, --template, --add-check or --without-check.")
    if not commit:
        raise WorkflowError("Choose how task records are saved in git with --commit all, config-only or none. Explain "
                            "the options (`init --discover`) and ask the user.")
    if not template:
        raise WorkflowError("Choose the specification template with --template <path> or --template user:<name>. "
                            "Ask the user; never invent one. `init --discover` lists the recommendation and candidates.")
    base: Dict[str, Any] = {}
    if config:
        try:
            base = load_json(Path(config).expanduser())
        except (OSError, ValueError) as exc:
            raise WorkflowError(f"Could not read --config {config}: {exc}") from exc
    template_src, rules_src, name, source_label = resolve_template(template=template, rules=rules, no_rules=no_rules)
    default_template = default_template_info()
    recommended_checks = [{k: v for k, v in c.items() if k not in DISCOVERY_ONLY_KEYS}
                          for c in detect_checks(root)]
    from aidw.core.setup import _recommend
    recommended_commit = _recommend(root, False)["mode"]
    for configured in base.get("checks") or []:
        problem = definition_problem(configured, root)
        if problem:
            raise WorkflowError(f"Check '{configured.get('id')}' in --config cannot run as written. {problem}")
    checks = change_checks(base["checks"] if "checks" in base else recommended_checks, without_check, add_check)
    chosen_standards = [s.strip() for s in (standards or "").split(",") if s.strip()] or base.get("standards") or \
        [p for p in ("CLAUDE.md", "AGENTS.md", "GEMINI.md") if (root / p).exists()]
    cfg: Dict[str, Any] = {
        "schema": 1,
        "project": project or base.get("project") or root.name,
        "standards": chosen_standards,
        "records": {"commit": commit},
        "checks": checks,
        "rules": base.get("rules", []),
        "setup": {
            "confirmed_at": now_iso(), "recorded_by": agent,
            "recommended": {"template": default_template["name"] if default_template and default_template["available"] else None,
                            "commit": recommended_commit,
                            "checks": [c["id"] for c in recommended_checks]},
            "chosen": {"template": source_label, "commit": commit, "checks": [c["id"] for c in checks]},
        },
    }
    exclude = apply_commit_mode(root, commit)
    from aidw.infra.visibility import initializing
    with initializing(root, commit):
        install_template(root, cfg, template_src, rules_src, name, source_label)
    cfg = {k: cfg[k] for k in ("schema", "project", "standards", "spec_template", "spec_rules", "template_source",
                               "records", "checks", "rules", "setup")}
    assert_no_secrets(json.dumps(cfg), "config.json")
    save_json(cfg_file, cfg)
    write_text(records_dir(root) / "README.md", RECORDS_README)
    if project_notes:
        notes = read_text(Path(project_notes).expanduser())
    else:
        notes = ("# Project notes for AIDevWorkflow\n\nEngineering standards: "
                 + (", ".join(chosen_standards) or "none listed")
                 + "\n\n## Standards conflicts and decisions\n\nNone recorded yet.\n\n## Audit checklist\n\n"
                 "List the sections of the standards files the audit must check.\n")
    assert_no_secrets(notes, "PROJECT.md")
    write_text(records_dir(root) / "PROJECT.md", notes)
    return {"source_label": source_label, "has_rules": bool(rules_src), "commit": commit,
            "checks": [c["id"] for c in checks], "exclude": str(exclude)}


@_locked_project_config
def update_setup(*, repo: PathLike, agent: str, commit: Optional[str] = None, standards: Optional[str] = None,
                 template: Optional[str] = None, rules: Optional[str] = None, no_rules: bool = False,
                 without_check: Sequence[str] = (), add_check: Sequence[str] = (),
                 depends_on: Sequence[str] = (), toolchain: Sequence[str] = (), env: Sequence[str] = (),
                 evidence: Optional[str] = None) -> Dict[str, Any]:
    """Change an existing setup. Returns `changed` (the list of changed settings) and `declared` (the checks whose
    approved scope declaration was written; each is recorded with the owner's words as an A0 attestation, which is
    not cryptographic proof of authorization, F2.5.3 FR-10)."""
    _check_agent(agent)
    root = _root(repo)
    cfg = load_config(root)
    chosen = cfg.setdefault("setup", {}).setdefault("chosen", {})
    changed: List[str] = []
    if commit:
        if commit not in COMMIT_MODES:
            raise WorkflowError("Unknown records commit policy.")
        cfg.setdefault("records", {})["commit"] = commit
        chosen["commit"] = commit
        changed.append(f"records.commit={commit}")
    if standards:
        cfg["standards"] = [s.strip() for s in standards.split(",") if s.strip()]
        changed.append("standards")
    if template:
        busy = open_tasks(root)
        if busy:
            raise WorkflowError("Finish or close these tasks before changing the template, so their specs keep the "
                                f"template they were written for: {', '.join(busy)}.")
        template_src, rules_src, name, source_label = resolve_template(template=template, rules=rules,
                                                                       no_rules=no_rules)
        install_template(root, cfg, template_src, rules_src, name, source_label)
        chosen["template"] = source_label
        changed.append(f"template={source_label}")
    if without_check or add_check:
        cfg["checks"] = change_checks(cfg.get("checks") or [], without_check, add_check)
        chosen["checks"] = [c["id"] for c in cfg["checks"]]
        changed.append("checks")
    declared: List[str] = []
    removed: List[str] = []
    if depends_on or toolchain or env:
        declared, removed = _declare_scopes(root, cfg, agent, depends_on, toolchain, env, evidence)
        changed += [f"scope:{check}" for check in declared] + [f"scope-removed:{check}" for check in removed]
    elif evidence:
        raise WorkflowError("--evidence belongs with --depends-on, --toolchain or --env (the owner's words for a scope).")
    if not changed:
        raise WorkflowError("Nothing to change: pass --commit, --standards, --template, --add-check or --without-check.")
    cfg["setup"].setdefault("changes", []).append({"at": now_iso(), "by": agent, "changed": changed})
    assert_no_secrets(json.dumps(cfg), "config.json")
    if commit:
        from aidw.core.setup import publish_policy
        publish_policy(root, commit, lambda: save_json(config_path(root), cfg))
    else:
        save_json(config_path(root), cfg)
    return {"changed": changed, "declared": declared, "removed": removed}


SCOPE_WORDS_LIMIT = scope_core.MAX_WORDS


def _split_declaration(option: str, values: Sequence[str]) -> Dict[str, List[str]]:
    """ID=ITEM[,ITEM...] per value. An empty value (`ID=`) asks to remove that part of the declaration and is
    returned as an empty list; it cannot be combined with items for the same check (corrections FR-2)."""
    found: Dict[str, List[str]] = {}
    removing: set = set()
    for value in values:
        check_id, sign, names = value.partition("=")
        items = [n.strip() for n in names.split(",") if n.strip()]
        check_id = check_id.strip()
        if not sign or not check_id:
            raise WorkflowError(f"{option} takes ID=ITEM[,ITEM…] (for example {option} unit=lib/**,pubspec.yaml); got '{value[:60]}'.")
        if names == "":  # exactly empty: only `ID=` removes; commas or blanks alone are a malformed value
            removing.add(check_id)
            found.setdefault(check_id, [])
            continue
        if not items:
            raise WorkflowError(f"{option} value '{value[:60]}' lists no items; write {option} {check_id}= (nothing after "
                                "the equals sign) to remove it.")
        found.setdefault(check_id, [])
        found[check_id] += [n for n in items if n not in found[check_id]]
    for check_id in removing:
        if found[check_id]:
            raise WorkflowError(f"{option} {check_id}= removes the declaration part and cannot be combined with items for "
                                f"'{check_id}' in the same command.")
    return found


def _declare_scopes(root: Path, cfg: Dict[str, Any], agent: str, depends_on: Sequence[str], toolchain: Sequence[str],
                    env: Sequence[str], evidence: Optional[str]) -> Tuple[List[str], List[str]]:
    """Write approved scope declarations into the named checks and record the owner's words (FR-10), or remove them
    (corrections FR-2). Returns (declared ids, removed ids). The record is an agent-recorded attestation with the
    channel label A0, not cryptographic proof; a declaration without a record whose digest and command binding match
    is ignored by freshness.

    Removal: `--depends-on ID=` drops the whole declaration and its approval record. That only widens file coverage, so
    it needs no owner words, unless the declaration also lists toolchain or env: those environment checks would be
    dropped too, which may weaken context verification, so the owner's words are required. `--toolchain ID=` and
    `--env ID=` remove one input under a new approval record and always need the owner's words."""
    requested = {"depends_on": _split_declaration("--depends-on", depends_on),
                 "toolchain": _split_declaration("--toolchain", toolchain), "env": _split_declaration("--env", env)}
    checks = {c["id"]: c for c in cfg.get("checks", [])}
    ids = sorted({i for part in requested.values() for i in part})
    unknown = [i for i in ids if i not in checks]
    if unknown:
        raise WorkflowError(f"Unknown check(s): {', '.join(unknown)}. Configured: {', '.join(checks) or 'none'}.")
    whole_removals = [i for i, items in requested["depends_on"].items() if not items]
    for check_id in whole_removals:
        if not scope_core.has_declaration(checks[check_id]):
            raise WorkflowError(f"Check '{check_id}' has no scope declaration to remove.")
        if any(check_id in requested[key] for key in ("toolchain", "env")):
            raise WorkflowError(f"--depends-on {check_id}= removes the whole declaration and cannot be combined with "
                                f"--toolchain or --env for '{check_id}'.")
    part_removals = {(key, i) for key in ("toolchain", "env") for i, items in requested[key].items() if not items}
    for key, check_id in sorted(part_removals):
        if not checks[check_id].get(key):
            raise WorkflowError(f"Check '{check_id}' declares no {key} to remove.")
    dropped = {i: [f"{key}: {', '.join(checks[i][key])}" for key in ("toolchain", "env") if checks[i].get(key)]
               for i in whole_removals}
    needs_words = (bool(part_removals) or any(dropped.values()) or
                   any(items for part in requested.values() for items in part.values()))
    words = (evidence or "").strip()
    if needs_words:
        if not words:
            if any(dropped.values()) and not part_removals and not any(
                    items for part in requested.values() for items in part.values()):
                lines = "; ".join(f"'{i}' would also lose {', '.join(d)}" for i, d in dropped.items() if d)
                raise WorkflowError("Removing this declaration also removes environment checks (" + lines + "), which may "
                                    "weaken context verification. Pass --evidence with the owner's exact words authorizing it.")
            raise WorkflowError("A scope declaration needs --evidence with the owner's exact words approving it.")
    if len(words) > SCOPE_WORDS_LIMIT:
        raise WorkflowError(f"--evidence is limited to {SCOPE_WORDS_LIMIT} characters.")
    if words:
        assert_record_privacy(words, "the owner's words")
    observed = observe_environment(root) or {}
    known = sorted(k for k in (observed.get("tools") or {}) if k != "environment")
    records = cfg["setup"].setdefault(scope_approvals_key(), {})
    prepared: Dict[str, Dict[str, Any]] = {}
    for check_id in ids:
        if check_id in whole_removals:
            continue
        candidate = dict(checks[check_id])
        for key, part in requested.items():
            if check_id in part:
                if part[check_id]:
                    candidate[key] = part[check_id]
                else:
                    candidate.pop(key, None)
        problems = scope_core.validate_declaration(candidate, known)
        if problems:
            raise WorkflowError(f"The declaration for '{check_id}' was refused: " + "; ".join(problems) + ".")
        prepared[check_id] = candidate
    for check_id, candidate in prepared.items():
        for key in ("depends_on", "toolchain", "env"):
            if key in candidate:
                checks[check_id][key] = candidate[key]
            else:
                checks[check_id].pop(key, None)
        declaration = scope_core.declaration_of(candidate)
        records[check_id] = {"digest": scope_core.declaration_digest(check_id, declaration), "declaration": declaration,
                             "command_digest": scope_core.command_digest(checks[check_id]),
                             "words": words, "agent": agent, "at": now_iso(), "channel": "A0"}
    log = cfg["setup"].setdefault("scope_removals", [])
    for check_id in whole_removals:
        for key in ("depends_on", "toolchain", "env"):
            checks[check_id].pop(key, None)
        records.pop(check_id, None)
        log.append({"check": check_id, "at": now_iso(), "agent": agent, "dropped": dropped[check_id], "words": words or None})
    if not log:
        cfg["setup"].pop("scope_removals", None)
    return [i for i in ids if i in prepared], whole_removals


def scope_approvals_key() -> str:
    from aidw.core.gates import SCOPE_APPROVALS
    return SCOPE_APPROVALS


@_locked_task_change(active=True)
def new_task(*, repo: PathLike, task: str, title: str, task_type: str, invocation: Optional[str], agent: str,
             session: Optional[str] = None) -> Dict[str, Any]:
    """Create a task. Returns `task`, `commit_mode_message` (or None), `paused` (task paused by this one, or None),
    `preexisting` (count of files with uncommitted changes), `next` and `read`.

    If the records commit mode was applied in this clone and anything later fails, the exception carries the
    message in its `notices` attribute, because it was already applied.
    """
    _check_agent(agent)
    _check_session(session)
    if not invocation or not INVOCATION_RE.search(invocation):
        raise WorkflowError(
            "Task files are created only when the user explicitly starts AIDevWorkflow. Pass the user's starting "
            "message with --invocation; it must name the skill (for example '/ai-dev-workflow …'). If the user did not "
            "ask for AIDevWorkflow, stop and work normally.")
    root = _root(repo)
    cfg = load_config(root)
    notice = apply_commit_mode_in_clone(root, cfg)
    try:
        return _create_task(root, cfg, task, title, task_type, invocation, agent, session, notice)
    except BaseException as exc:
        if notice:
            setattr(exc, "notices", [notice])
        raise


@contextmanager
def _reserve_task_destination(path: Path) -> Iterator[None]:
    if os.path.lexists(path):
        raise FileExistsError(path)
    # Reserve the shared writer's temp path exclusively so cleanup can prove ownership.
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    with record_io.anchored(temporary) as (name, fd), os.fdopen(os.open(name, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600, dir_fd=fd), 'wb') as handle:
        original = os.fstat(handle.fileno())
    try:
        yield
    finally:
        try:
            if os.path.samestat(temporary.lstat(), original):
                record_io.remove(temporary)
        except OSError:
            pass


def _remove_partial_task(tdir: Path, written: Sequence[Tuple[Path, os.stat_result]]) -> None:
    """Best-effort cleanup of records this call created and that have not changed since."""
    for path, original in written:
        try:
            current = path.lstat()
            if (os.path.samestat(current, original) and current.st_mtime_ns == original.st_mtime_ns
                    and current.st_ctime_ns == original.st_ctime_ns and current.st_size == original.st_size):
                record_io.remove(path)
        except OSError:
            pass
    try:
        record_io.remove(tdir, directory=True)
    except OSError:
        pass


def _same_record_bytes(path: Path, previous: Optional[bytes]) -> bool:
    if previous is None:
        return not path.exists() and not path.is_symlink()
    try:
        return record_io.read_bytes(path) == previous
    except OSError:
        return False


def _create_task(root: Path, cfg: Dict[str, Any], task: str, title: str, task_type: str, invocation: str,
                 agent: str, session: Optional[str], notice: Optional[str]) -> Dict[str, Any]:
    if not SLUG_RE.match(task) or len(task) > 60:
        raise WorkflowError("Task names use lowercase letters, digits and single hyphens (e.g. saved-places), at most 60 characters.")
    tdir = task_dir(root, task)
    if tdir.exists():
        raise WorkflowError(f"Task '{task}' already exists; resume it with `workflow.py resume {task}`.")
    if task_type not in TASK_TYPES:
        raise WorkflowError(f"--type must be one of {', '.join(TASK_TYPES)}.")
    tpl_path = template_path(root, cfg)
    load_rules(root, cfg)
    title = title.strip()
    assert_record_privacy(invocation, "the task invocation")
    invocation = redact(invocation.strip())[:500]
    assert_record_privacy(title, "the task title")
    prior_active = read_active(root)
    pointer = active_path(root)
    pointer_before = record_io.read_bytes(pointer) if prior_active else None
    prior_state = state_path(root, prior_active["task"]) if prior_active else None
    prior_state_before = record_io.read_bytes(prior_state) if prior_state else None
    record_io.mkdir(tdir)  # refuses if the folder appeared meanwhile; nothing is cleaned up then
    written: List[Tuple[Path, os.stat_result]] = []
    try:
        records = [("spec.md", read_text(tpl_path))]
        records += [(name, read_text(record_template(name)).replace("[Task title]", title))
                    for name in ("dependencies.md", "plan.md", "verification.md", "audit.md", "report.md")]
        for name, text in records:
            path = tdir / name
            with _reserve_task_destination(path):
                write_text(path, text)
                written.append((path, path.lstat()))
        state: Dict[str, Any] = {
            "schema": 1, "id": task, "title": title, "type": task_type,
            "created_at": now_iso(), "created_by": agent, "invocation": invocation,
            "stage": "DISCOVERY", "status": "active", "outcome": None,
            "template": {"path": cfg["spec_template"], "sha256": sha256_file(tpl_path), "rules": cfg.get("spec_rules")},
            "discovery": {"inspected": [], "summary": ""},
            "approvals": {}, "spec_review": {}, "progress": {}, "checks": [], "checkpoints": [],
            "decisions": [], "excluded": [], "history": [],
            "baseline": {"start": git_baseline(root)},
        }
        add_history(state, "created", agent, invocation=invocation)
        with _reserve_task_destination(state_path(root, task)):
            save_state(root, state)  # before activation, so failure leaves ACTIVE and other tasks untouched
            written.append((state_path(root, task), state_path(root, task).lstat()))
    except BaseException:
        _remove_partial_task(tdir, written)
        raise
    try:
        paused = activate(root, state, agent, session)
    except BaseException:
        # Clean owned records only when activation changed neither ACTIVE nor the previous task.
        # A partial multi-file update is left intact for inspection (TD-29).
        if (_same_record_bytes(pointer, pointer_before)
                and (prior_state is None or _same_record_bytes(prior_state, prior_state_before))):
            _remove_partial_task(tdir, written)
        raise
    return {"task": task, "commit_mode_message": notice, "paused": paused,
            "preexisting": len(state["baseline"]["start"]["dirty"]), "next": NEXT["DISCOVERY"],
            "read": REFERENCE["DISCOVERY"]}


@read_only
def status(*, repo: PathLike, task: Optional[str] = None) -> Dict[str, Any]:
    """Status. Without setup: `setup` (False) and `message`. With `task`: the detailed task summary (`task`, `title`,
    `type`, `stage`, `stage_number`, `status`, `outcome`, `status_line`, `updated_at`, `approvals`, `progress`,
    `active_here`, `warnings`, `next`, `read`). Otherwise `setup` (True), `active` and `tasks` (short summaries)."""
    root = _root(repo)
    if not config_path(root).exists():
        return {"setup": False, "message": "AIDevWorkflow is not set up in this repository (no .ai-dev-workflow/config.json)."}
    cfg = load_config(root)
    if task:
        return task_summary(root, cfg, load_state(root, task), detailed=True)
    tasks = [task_summary(root, cfg, load_state(root, slug), detailed=False) for slug in list_tasks(root)]
    active = read_active(root)
    return {"setup": True, "active": active.get("task") if active else None, "tasks": tasks}


def _discovery_path(root: Path, value: str) -> str:
    from pathlib import PureWindowsPath

    message = "An inspected path must stay inside the repository. Use a repository-relative path."
    text = value.strip().replace("\\", "/")
    if not text or not text.isprintable() or ".." in text.split("/"):
        raise WorkflowError(message)
    path = Path(text)
    if PureWindowsPath(text).drive and not path.is_absolute():
        raise WorkflowError(message)
    if path.anchor and not path.is_absolute():
        raise WorkflowError(message)
    try:
        local = path if path.is_absolute() else root / path
        resolved = local.resolve().relative_to(root.resolve())
        rel = resolved.as_posix() if path.is_absolute() else path.as_posix()
    except (OSError, RuntimeError, ValueError):
        raise WorkflowError(message) from None
    assert_record_privacy(rel, "an inspected path")
    return rel


def _discovery_record(state: Dict[str, Any]) -> Dict[str, Any]:
    discovery = state.get("discovery", {"inspected": [], "summary": ""})
    if (not isinstance(discovery, dict) or not isinstance(discovery.get("inspected"), list)
            or not all(isinstance(value, str) for value in discovery["inspected"])
            or not isinstance(discovery.get("summary"), str)):
        raise WorkflowError("The discovery record is malformed. Ask the owner to reconcile it.")
    return discovery


@_locked_task_change()
def repair_discovery(*, repo: PathLike, task: str, agent: str,
                     indexes: Sequence[int], replacements: Sequence[str] = ()) -> Dict[str, Any]:
    """Repair only invalid stored discovery paths, identified by one-based positions."""
    root, _, state = _task(repo, task)
    if state["status"] == "closed":
        raise WorkflowError("Discovery repair is available only for an open task.")
    entries = _discovery_record(state)["inspected"]
    if not indexes or len(indexes) != len(set(indexes)) or any(i < 1 or i > len(entries) for i in indexes):
        raise WorkflowError("Select distinct existing one-based discovery positions.")
    if replacements and len(replacements) != len(indexes):
        raise WorkflowError("Provide one replacement per selected position, or omit replacements to remove them.")
    for index in indexes:
        value = entries[index - 1]
        try:
            normalized = _discovery_path(root, value)
        except WorkflowError:
            continue
        if normalized == value:
            raise WorkflowError("Discovery repair may select only entries that violate the current path rules.")
    revised = dict(zip(indexes, (_discovery_path(root, value) for value in replacements)))
    original_kept = {value for i, value in enumerate(entries, 1) if i not in indexes}
    if len(set(revised.values())) != len(revised) or original_kept.intersection(revised.values()):
        raise WorkflowError("Discovery replacements must not duplicate retained entries.")
    selected = set(indexes)
    state["discovery"]["inspected"] = [
        revised.get(i, value) for i, value in enumerate(entries, 1) if i not in selected or i in revised]
    add_history(state, "discovery-repaired", agent, removed=len(indexes) - len(revised), replaced=len(revised))
    save_state(root, state)
    return {"removed": len(indexes) - len(revised), "replaced": len(revised)}


@_locked_task_change()
def record_discovery(*, repo: PathLike, task: str, agent: str, inspected: Sequence[str] = (),
                     summary: Optional[str] = None) -> Dict[str, Any]:
    """Record inspected paths and the discovery summary. Returns `inspected` (count), `summary_set` and `missing`
    (inspected paths that do not exist)."""
    _check_agent(agent)
    root, _, state = _task(repo, task)
    if state["status"] == "closed":
        raise WorkflowError("Closed task records are immutable.")
    discovery = _discovery_record(state)
    state["discovery"] = discovery
    missing = []
    for item in inspected or []:
        rel = _discovery_path(root, item)
        if rel and rel not in discovery["inspected"]:
            discovery["inspected"].append(rel)
            if not (root / rel).exists():
                missing.append(rel)
    if summary is not None:
        assert_record_privacy(summary, "the discovery summary")
        discovery["summary"] = summary.strip()
    add_history(state, "discovery", agent, inspected=len(discovery["inspected"]))
    save_state(root, state)
    return {"inspected": len(discovery["inspected"]), "summary_set": bool(discovery.get("summary")), "missing": missing}


# ------------------------------------------------------------------------------- specification and lifecycle

def spec_check(*, repo: PathLike, task: str) -> Dict[str, Any]:
    """Specification check (nothing is written). Returns `task`, `spec_sha256`, `template`, `rules`,
    `template_changed`, `mandatory`, `flags`, `judgment`, `advisory`, `prompts`, `ready`."""
    root, cfg, state = _task(repo, task)
    return _with_depth_readiness(root, state, "spec", _spec_check(root, state, cfg))


def plan_check(*, repo: PathLike, task: str) -> Dict[str, Any]:
    """Plan check (nothing is written). Returns `plan_sha256`, `steps`, `mandatory`, `advisory`, `ready`."""
    root, _, state = _task(repo, task)
    return _with_depth_readiness(root, state, "plan", _plan_check(root, state))


def _with_depth_readiness(root: Path, state: Dict[str, Any],
                          document: str, result: Dict[str, Any]) -> Dict[str, Any]:
    depth = minimum_depth.guard(minimum_depth.inspect(root, state), state.get("depth", {}).get("resolved"))
    depth += depth_problems(root, state, document)
    if depth:
        result["mandatory"] += [{"id": "M-depth", "message": message, "line": None} for message in depth]
        result["ready"] = False
    return result


def approval_readiness(*, repo: PathLike, task: str, document: str) -> Dict[str, Any]:
    root, cfg, state = _task(repo, task)
    if document not in ("spec", "plan"):
        raise WorkflowError("The approval document must be spec or plan.")
    problems = []
    try:
        content = norm(read_review_text(root, task_dir(root, task) / f"{document}.md"))
        _approval_ready(root, cfg, state, document, content)
    except WorkflowError as exc:
        problems.append(str(exc))
    except (OSError, ValueError):
        problems.append("The approval document could not be read.")
    return {"stage": state["stage"], "ready": not problems, "problems": problems}


def decision_readiness(*, repo: PathLike, task: str) -> Dict[str, Any]:
    _, _, state = _task(repo, task)
    problems = ["Closed task records are immutable."] if state["status"] == "closed" else []
    return {"stage": state["stage"], "ready": not problems, "problems": problems}


def staleness_report(*, repo: PathLike, task: Optional[str] = None) -> Dict[str, Any]:
    """Read-only staleness report (F5.3.2 FR-8; nothing is written and no task lock is taken). Returns `decisions`
    (ADRs that need re-evaluation), `tasks` (active tasks whose spec or plan approval lost validity), `baselines`
    (advanced requirement baselines without a mapped change), `unavailable`, `task` and `note`."""
    root = _root(repo)
    load_config(root)
    return staleness.report(root, task)


def amendment(*, repo: PathLike, task: str, document: str) -> Dict[str, Any]:
    """Preview the amendment delta of renewing the spec or plan with the current file (F5.3.2 FR-9; read-only).
    Returns `task`, `document`, `amendment` (None before a first approval) and `lines` (the rendered delta)."""
    if document not in ("spec", "plan"):
        raise WorkflowError("Use spec or plan.")
    root, _, state = _task(repo, task)
    content = read_text(task_dir(root, state["id"]) / f"{document}.md")
    delta = _amendment(root, state, document, content, preview=True)
    lines = staleness.render_delta(delta) if delta is not None else [
        f"No earlier approval of the {document}: the next approval is the first, so there is no amendment delta."]
    return {"task": state["id"], "document": document, "amendment": delta, "lines": lines}


@_locked_task_change()
def review(*, repo: PathLike, task: str, agent: str, maps: Sequence[str] = (), questions: Sequence[str] = (),
           dismiss: Sequence[Tuple[str, str]] = (), notes: Sequence[str] = (),
           passes: Sequence[str] = ()) -> Dict[str, Any]:
    """Record the agent's spec review (mappings, question answers, dismissed flags, passed judgment rules). Returns
    `spec_check`: the fresh spec check after recording."""
    _check_agent(agent)
    root, cfg, state = _task(repo, task)
    if state["stage"] not in ("SPECIFICATION", "SPEC_APPROVAL"):
        raise WorkflowError("The spec review is recorded in SPECIFICATION or SPEC_APPROVAL.")
    _, rules, _, _ = spec_rules_and_template(root, cfg)
    spec_file = task_dir(root, state["id"]) / "spec.md"
    spec_hash = sha256_file(spec_file)
    doc = Doc(read_text(spec_file))
    spec_review = state.setdefault("spec_review", {})
    if spec_review.get("spec_sha256") != spec_hash:
        spec_review["spec_sha256"] = spec_hash
        spec_review["rules"] = {}
    spec_review.setdefault("map", {})
    spec_review.setdefault("questions", {})
    spec_review.setdefault("dismissed", {})
    tpl, _, _, _ = spec_rules_and_template(root, cfg)
    known_targets = {ident for items in doc.items.values() for ident, _, _, _ in items}
    known_targets.update(i for i, _ in verification_items(doc, rules, tpl))
    for item in maps or []:
        source, _, targets = item.partition("=")
        source = source.strip()
        values = [t.strip() for t in targets.split(",") if t.strip()]
        if source not in known_targets or not values:
            raise WorkflowError("Use --map REQ=TARGET[,TARGET…] with IDs from the spec (e.g. FR-1=AC-2,DW-3) or test:<name>.")
        for value in values:
            if not value.startswith("test:") and value not in known_targets:
                raise WorkflowError("A --map target is not an ID in the spec (use AC-n, EC-n, DW-n or test:<name>).")
        for value in values:
            assert_record_privacy(value, "the coverage mapping target")
        spec_review["map"][source] = values
    question_keys = {k for adv in rules.get("advisory", []) if adv.get("type") == "questions" for k in adv.get("questions", {})}
    for item in questions or []:
        key, _, value = item.partition("=")
        key, value = key.strip(), value.strip()
        if key not in question_keys:
            raise WorkflowError(f"Unknown question key. Use one of: {', '.join(sorted(question_keys)) or 'none'}.")
        if not (value in known_targets or (value.lower().startswith("n/a:") and len(value) > 5)):
            raise WorkflowError(f"Use --question {key}=EC-n, or {key}=n/a:<reason>.")
        assert_record_privacy(value, "the review question answer")
        spec_review["questions"][key] = value
    current_flags = {f["id"]: f for f in judgment_flags(doc, rules, state)}
    for flag_id, reason in dismiss or []:
        flag = current_flags.get(flag_id)
        if not flag:
            raise WorkflowError("There is no matching current flag. Run spec-check to list flags.")
        if not flag["dismissable"]:
            raise WorkflowError(f"Flag '{flag_id}' cannot be dismissed; resolve it instead.")
        if len(reason.strip()) < 5:
            raise WorkflowError("Give a real reason when dismissing a flag.")
        assert_record_privacy(reason, "the dismissal reason")
        spec_review["dismissed"][flag_id] = {"reason": reason.strip(), "agent": agent, "at": now_iso()}
    rule_notes = {}
    for item in notes or []:
        rule_id, _, text = item.partition("=")
        rule_notes[rule_id.strip()] = text.strip()
    rule_defs = {r["id"]: r for r in rules.get("judgment", [])}
    remaining = {f["id"]: f for f in judgment_flags(doc, rules, state)
                 if not (f["dismissable"] and f["id"] in spec_review["dismissed"])}
    for rule_id in passes or []:
        rule = rule_defs.get(rule_id)
        if not rule:
            raise WorkflowError("Unknown judgment rule. Run spec-check to list the rules.")
        open_for_rule = [f["id"] for f in remaining.values() if f["rule"] == rule_id]
        if open_for_rule:
            raise WorkflowError(f"{rule_id} still has open flags: {', '.join(open_for_rule)}.")
        note = rule_notes.get(rule_id, "")
        if rule.get("requires_note") and len(note) < 10:
            raise WorkflowError(f"{rule_id} needs --note {rule_id}=\"…\" explaining the basis (for structures: the "
                                "existing files or patterns each proposal follows).")
        assert_record_privacy(note, "the review note")
        spec_review["rules"][rule_id] = {"status": "pass", "note": note, "agent": agent, "at": now_iso()}
    add_history(state, "spec-review", agent, spec_sha256=short(spec_hash))
    save_state(root, state)
    return {"spec_check": _spec_check(root, state, cfg)}


@_locked_task_change()
def approve(*, repo: PathLike, task: str, document: str, evidence: Optional[str], agent: str,
            by: Optional[str] = None) -> Dict[str, Any]:
    """Record the user's approval of the spec or the plan and freeze a snapshot. Returns `document`, `version`,
    `sha256`, `snapshot`, `stage` (after the approval) and `message`."""
    _check_agent(agent)
    root, cfg, state = _task(repo, task)
    doc_name = document
    evidence = (evidence or "").strip()
    if len(evidence) < 2:
        raise WorkflowError("--evidence must quote the user's explicit approval (their own words).")
    _assert_clean_value(evidence, "the approval evidence")
    assert_record_privacy(evidence, "the approval evidence")
    if document not in ("spec", "plan"):
        raise WorkflowError("The approval document must be spec or plan.")
    operator = (by or "user").strip()
    _assert_clean_value(operator, "the approver")
    assert_record_privacy(operator, "the approver")
    # Read once: the decisions are bound from exactly the bytes that are frozen as the snapshot.
    content = norm(read_review_text(root, task_dir(root, task) / f"{doc_name}.md"))
    bound = _approval_ready(root, cfg, state, doc_name, content)
    return _record_approval(root, state, doc_name, content, evidence, agent, operator, "A0", bound)


def _review_context(repo: PathLike, task: str, document: str) -> ApprovalReview:
    return _review_with_baseline(repo, task, document)[0]


def _review_with_baseline(repo: PathLike, task: str, document: str) -> Tuple[ApprovalReview, Optional[Dict[str, Any]]]:
    if document not in ("spec", "plan") or not SLUG_RE.fullmatch(task):
        raise WorkflowError("Invalid approval target.")
    assert_no_secrets(task, "the task ID")
    root, cfg, state = _task(repo, task)
    tdir = task_dir(root, task)
    if state.get("id") != task or state.get("status") != "active":
        raise WorkflowError("Interactive approval requires the selected active task.")
    snapshots = tdir / "approved"
    if snapshots.is_symlink() or snapshots.resolve() != snapshots:
        raise WorkflowError("Unsafe approval snapshot directory.")
    raw = read_review_text(root, tdir / (document + ".md"))
    prior = None
    context: List[Any] = [Workspace.capture(root).generation, state, cfg, load_rules(root, cfg), sha256_file(template_path(root, cfg)),
               sha256_file(tdir / "dependencies.md")]
    for name in (("spec", "plan") if document == "plan" else ("spec",)):
        previous = state["approvals"].get(name)
        if previous:
            version = previous["version"]
            if type(version) is not int or version < 1 or previous["snapshot"] != f"approved/{name}.v{version}.md":
                raise WorkflowError("Invalid prior approval reference.")
            old = read_review_text(root, tdir / previous["snapshot"])
            if sha256_text(old) != previous["sha256"]:
                raise WorkflowError("Prior approval snapshot failed integrity verification.")
            if name == document:
                prior = old
            else:
                context.extend([old, read_review_text(root, tdir / "spec.md")])
    bound = _approval_ready(root, cfg, state, document, norm(raw))
    # A baseline change (EC-16), or a cited decision that changes, is approved again or starts to need
    # re-evaluation (F5.3.1 EC-12), between review and confirmation changes the context.
    context.append(bound)
    delta = None
    if prior is not None:
        delta = "\n".join(staleness.render_delta(
            _amendment(root, state, document, norm(raw), bound if document == "plan" else None)))
    return ApprovalReview(task, document, _snapshot_version(tdir, state, document), raw, prior,
                          hashlib.sha256(json.dumps(context, sort_keys=True).encode()).hexdigest(), delta), bound


@_locked_task_change()
def _confirm_review(*, repo: PathLike, task: str, agent: str, review: ApprovalReview) -> Dict[str, Any]:
    try:
        fresh, bound = _review_with_baseline(repo, task, review.document)
    except BaselineRefused:
        raise
    except DecisionsRefused:
        raise ReviewChanged("Approval context changed. Review the current artifact again.") from None
    except (WorkflowError, OSError, ValueError, KeyError, TypeError):
        raise ReviewChanged("Approval context cannot be revalidated. Review the current artifact again.") from None
    if fresh != review:
        raise ReviewChanged("Approval context changed. Review the current artifact again.")
    root, _, state = _task(repo, task)
    return _record_approval(root, state, review.document, norm(review.raw),
                            review.confirmation, agent, "unverified operator", "A1", bound)


def _approval_ready(root: Path, cfg: Dict[str, Any], state: Dict[str, Any], doc_name: str,
                    content: Optional[str] = None) -> Any:
    """Refuse an approval that is not ready; for the spec, return the requirement baseline it binds (or None); for
    the plan, the decisions `content` (the text being approved) cites (a list, empty when it cites no ADR)."""
    if content is not None:
        assert_record_privacy(content, "the approval document")
    if doc_name == "spec":
        if state["stage"] != "SPEC_APPROVAL":
            raise WorkflowError(f"The spec can be approved only in SPEC_APPROVAL (current stage {state['stage']}).")
        result = spec_check_content(root, state, cfg, content) if content is not None else _spec_check(root, state, cfg)
        if not result["ready"]:
            problems = [p["message"] for p in result["mandatory"]] + [f["message"] for f in result["flags"]]
            problems += [f"{k} not reviewed" for k, v in result["judgment"].items() if v["status"] != "pass"]
            raise WorkflowError("The spec is not ready for approval:\n" + bullet_list(problems))
    else:
        if state["stage"] != "PLAN_APPROVAL":
            raise WorkflowError(f"The plan can be approved only in PLAN_APPROVAL (current stage {state['stage']}).")
        ok, message = approval_status(root, state, "spec")
        if not ok:
            raise WorkflowError(message)
        result = plan_check_content(root, state, content) if content is not None else _plan_check(root, state)
        if not result["ready"]:
            raise WorkflowError("The plan is not ready for approval:\n" + bullet_list([p["message"] for p in result["mandatory"]]))
    problems = minimum_depth.guard(minimum_depth.inspect(root, state), state.get("depth", {}).get("resolved"))
    problems += depth_problems(root, state, doc_name, content=content)
    if problems:
        raise WorkflowError(bullet_list(problems))
    if doc_name == "spec" and state.get("mode", FEATURE_MODE) == FEATURE_MODE:
        return requirement_baseline.binding(root)
    if doc_name == "plan":
        # F5.3.1: refused unless every cited ADR is approved and current; the checked revisions are bound (EC-13).
        text = content if content is not None else read_text(task_dir(root, state["id"]) / "plan.md")
        return staleness.plan_binding(root, text)
    return None


def _snapshot_version(tdir: Path, state: Dict[str, Any], doc_name: str) -> int:
    previous = state["approvals"].get(doc_name)
    version = (previous["version"] + 1) if previous else 1
    snapshot_rel = f"approved/{doc_name}.v{version}.md"
    while (tdir / snapshot_rel).exists():
        version += 1
        snapshot_rel = f"approved/{doc_name}.v{version}.md"
    return version


def _record_approval(root: Path, state: Dict[str, Any], doc_name: str, content: str, evidence: str,
                     agent: str, operator: str, channel: str, bound: Any = None) -> Dict[str, Any]:
    if doc_name == "plan":
        # The decisions checked by readiness are bound; a later change is caught by approval_status (EC-13).
        return _write_approval(root, state, doc_name, content, evidence, agent, operator, channel, None,
                               decisions=bound if isinstance(bound, list) else [])
    if doc_name != "spec" or state.get("mode", FEATURE_MODE) != FEATURE_MODE:
        return _write_approval(root, state, doc_name, content, evidence, agent, operator, channel, None)
    # Task lock (held by the caller), then the engineering lock for the whole write: the baseline that
    # readiness validated cannot change before the approval is recorded.
    with requirement_baseline.hold(root, bound) as current:
        return _write_approval(root, state, doc_name, content, evidence, agent, operator, channel, current)


def _write_approval(root: Path, state: Dict[str, Any], doc_name: str, content: str, evidence: str,
                    agent: str, operator: str, channel: str, bound: Optional[Dict[str, Any]],
                    decisions: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    tdir = task_dir(root, state["id"])
    snapshots = tdir / "approved"
    if snapshots.is_symlink() or snapshots.resolve() != snapshots:
        raise WorkflowError("Unsafe approval snapshot directory.")
    digest = sha256_text(content)
    bound_decisions: List[Dict[str, Any]] = list(decisions or [])
    # Computed before the renewal archives and resets the evidence it lists (F5.3.2 FR-9).
    delta = _amendment(root, state, doc_name, content, decisions)
    binding_changed = doc_name == "plan" and staleness.plan_problem(
        root, state, {"decisions": bound_decisions}, content)
    if binding_changed or sha256_file(tdir / (doc_name + ".md")) != digest or state != load_state(root, state["id"]):
        raise WorkflowError("Approval inputs changed. Review the current document again.")
    if ev.baseline_uncertain(state):
        state["baseline_scope_uncertain"] = True
    ev.new_revision(root, state, doc_name, digest)
    version = _snapshot_version(tdir, state, doc_name)
    snapshot_rel = f"approved/{doc_name}.v{version}.md"
    write_text(tdir / snapshot_rel, content)
    make_readonly(tdir / snapshot_rel)
    record = {"version": version, "sha256": digest, "snapshot": snapshot_rel, "approved_by": operator,
              "evidence": evidence, "channel": channel, "recorded_by": agent, "recorded_at": now_iso()}
    if bound is not None:
        record.update(baseline_scope=bound["scope"], baseline_version=bound["version"],
                      baseline_manifest_sha256=bound["manifest_sha256"])
    if doc_name == "plan":
        record["spec_sha256"] = state["approvals"]["spec"]["sha256"]
        record["spec_version"] = state["approvals"]["spec"]["version"]
        record["decisions"] = bound_decisions
    state["approvals"][doc_name] = record
    ev.bind_approval(state, doc_name, digest)
    carried = ev.carry_over(root, state, digest, scope_core.SEMANTICS) if doc_name == "plan" else None
    extra: Dict[str, Any] = {} if delta is None else {"amendment": delta}
    add_history(state, "approved", agent, document=doc_name, version=version, sha256=short(digest), channel=channel,
                **extra)
    if doc_name == "spec":
        add_history(state, "stage", agent, **{"from": "SPEC_APPROVAL", "to": "PLANNING", "reason": "spec approved"})
        state["stage"] = "PLANNING"
        message = f"Spec v{version} ({short(digest)}) approved; frozen as {snapshot_rel}. Stage: PLANNING."
        if bound is not None:
            message += f" Bound to requirement baseline v{bound['version']}."
    else:
        blockers = blocking_deps(root, state, ("spec", "plan", "implementation"))
        if blockers:
            message = (f"Plan v{version} ({short(digest)}) approved and frozen as {snapshot_rel}, but implementation is "
                       f"blocked by {', '.join(d['id'] for d in blockers)}. Stage stays PLAN_APPROVAL.")
        else:
            add_history(state, "stage", agent, **{"from": "PLAN_APPROVAL", "to": "IMPLEMENTATION", "reason": "plan approved"})
            state["stage"] = "IMPLEMENTATION"
            base = state["baseline"].get("implementation")
            if base is None:
                base = git_baseline(root)
                state["baseline"]["implementation"] = base
                current = base["dirty"]
            else:
                current = worktree_changes(root)
            changes = change_set_with_changes(root, base, state.get("excluded", []), current)["task"]
            fingerprint = snapshot_fingerprint(snapshot_with_changes(root, current))
            add_checkpoint(state, "implementation-start", agent, fingerprint, changes, True)
            message = (f"Plan v{version} ({short(digest)}) approved; frozen as {snapshot_rel}. Stage: IMPLEMENTATION. "
                       "Run `preflight` before editing code.")
        if bound_decisions:
            message += " Bound decisions: " + ", ".join(
                f"{entry['id']} ({entry['class']}, revision {short(entry['revision'])})"
                for entry in bound_decisions) + "."
    if carried:
        message += (f" Carried over {len(carried['steps'])} completed step mark(s) from evidence generation "
                    f"{carried['source_generation']} (identical plan, same evidence semantics, attribution verified): "
                    + ", ".join(carried["steps"]) + ". Check results, Passed rows and audit conclusions are never carried over.")
    save_state(root, state)
    result = {"document": doc_name, "version": version, "sha256": digest, "snapshot": snapshot_rel,
              "stage": state["stage"], "message": message}
    if carried:
        result["carry_over"] = carried
    if doc_name == "plan":
        result["decisions"] = bound_decisions
    if delta is not None:
        result["amendment"] = delta
    return result


def _amendment(root: Path, state: Dict[str, Any], document: str, content: str,
               decisions: Optional[List[Dict[str, Any]]] = None, *, preview: bool = False) -> Optional[Dict[str, Any]]:
    """The F5.3.2 amendment delta of renewing `document` with `content`, or None for a first approval. Read-only;
    `decisions` is the binding being recorded, or with `preview` the current revisions of the cited ADRs."""
    previous = state["approvals"].get(document)
    if not previous:
        return None
    tdir = task_dir(root, state["id"])
    try:
        version = previous["version"]
        if type(version) is not int or version < 1 or previous["snapshot"] != f"approved/{document}.v{version}.md":
            raise WorkflowError("Invalid prior approval reference.")
        prior = norm(read_review_text(root, tdir / previous["snapshot"]))
        if sha256_text(prior) != previous["sha256"]:
            raise WorkflowError("Prior approval snapshot failed integrity verification.")
    except (WorkflowError, OSError, ValueError, KeyError, TypeError):
        return {"document": document, "unavailable": staleness.UNAVAILABLE}
    content = norm(content)
    prior_items: List[Tuple[str, str]] = []
    current_items: List[Tuple[str, str]] = []
    prior_decisions: Optional[Dict[str, Optional[str]]] = None
    current_decisions: Optional[Dict[str, Optional[str]]] = None
    if document == "spec":
        tpl, rules, _, _ = spec_rules_and_template(root, load_config(root))
        prior_items = verification_items(Doc(prior), rules, tpl)
        current_items = verification_items(Doc(content), rules, tpl)
    else:
        bound = previous.get("decisions")
        if isinstance(bound, list):
            prior_decisions = {e["id"]: e.get("revision") for e in bound if isinstance(e, dict) and "id" in e}
        else:
            prior_decisions = {adr: None for adr in staleness.citations(prior)[0]}
        if preview:
            ctx = staleness.Context(root)
            current_decisions = {adr: staleness.validity(ctx, adr)["revision"]
                                 for adr in staleness.citations(content)[0][:staleness.MAX_CITED]}
        else:
            current_decisions = {e["id"]: e["revision"] for e in decisions or []}
    same = sha256_text(content) == previous["sha256"]
    return staleness.amendment_delta(document=document, version=version, prior_text=prior, current_text=content,
                                     same_bytes=same, prior_items=prior_items, current_items=current_items,
                                     prior_decisions=prior_decisions, current_decisions=current_decisions,
                                     evidence=None if same else _evidence_reset(root, state, document))


def _evidence_reset(root: Path, state: Dict[str, Any], document: str) -> Dict[str, List[str]]:
    """Step progress, check results and matrix rows (by ID and status) that the existing renewal would archive and
    reset; empty lists when it archives nothing (mirrors `evidence.new_revision`)."""
    empty: Dict[str, List[str]] = {"steps": [], "checks": [], "matrix": []}
    revision = state.get("evidence_revision")
    if not revision and not state["baseline"].get("implementation"):
        return empty
    if revision and document == "plan" and revision.get("pair", [None, None])[1] is None:
        return empty
    generation = ev.generation(state)
    steps = [f"{step}: {entry.get('status')}"
             for step, entry in sorted(state.get("progress", {}).items(), key=lambda item: staleness._order(item[0]))]
    latest: Dict[str, str] = {}
    for check in state.get("checks", []):
        if check.get("kind", "result") == "result" and check.get("generation") == generation:
            latest[check["id"]] = str(check.get("status"))
    try:
        rows = parse_matrix(root, state["id"])[0]
    except (WorkflowError, OSError, ValueError):
        rows = {}
    return {"steps": steps, "checks": [f"{cid}: {status}" for cid, status in sorted(latest.items())],
            "matrix": [f"{item}: {row.get('status')}" for item, row in rows.items()]}


def _depth_report(root: Path, state: Dict[str, Any]) -> Dict[str, Any]:
    result = minimum_depth.apply_status(minimum_depth.inspect(root, state), task_depth.status(state))
    result["topics_na"] = dict((state.get("depth") or {}).get("topics_na", {}))

    def safe(data: Any) -> Any:
        if isinstance(data, str):
            return redact_record_privacy(data)
        if isinstance(data, list):
            return [safe(value) for value in data]
        if isinstance(data, dict):
            return {key: safe(value) for key, value in data.items()}
        return data

    return safe(result)


def depth_status(*, repo: PathLike, task: str) -> Dict[str, Any]:
    """Return depth recommendation, confirmed policy and revision without writing records."""
    root, _, state = _task(repo, task)
    return _depth_report(root, state)


@_locked_task_change()
def update_depth(*, repo: PathLike, task: str, agent: str, expected: str,
                 observations: Optional[Sequence[Tuple[str, str]]] = None,
                 level: Optional[str] = None, reason: Optional[str] = None,
                 affected_paths: Sequence[str] = (), topics: Sequence[str] = (),
                 experience: Optional[str] = None,
                 topics_na: Sequence[Tuple[str, str]] = ()) -> Dict[str, Any]:
    """Validate current profile policy under the task and config locks before saving."""
    root, _, state = _task(repo, task)
    unfamiliar = 0
    with project_config_lock(root):
        policy = minimum_depth.inspect(root, state)
        current = minimum_depth.apply_status(policy, task_depth.status(state))
        if state["status"] != "active":
            raise WorkflowError("Depth updates require an active task.")
        if policy["problem"]:
            raise WorkflowError(policy["problem"])
        if current["revision"] != expected:
            raise WorkflowError(f"Depth review is stale. Current resolution: {current['resolved'] or 'unresolved'}. "
                                "Review the current recommendation and revision.")
        if experience is not None and (level is not None or observations is not None):
            raise WorkflowError("Supply one experience, observations or an explicit depth resolution.")
        if level is not None and observations is not None:
            raise WorkflowError("Supply observations or one explicit depth resolution.")
        if observations is None and level is None and experience is None \
                and not (affected_paths or topics or topics_na):
            raise WorkflowError("Supply observations, affected paths, topics or one explicit depth resolution.")
        metadata = state.setdefault("depth", {"observations": []})
        for field, inputs in (("affected_paths", affected_paths), ("topics", topics)):
            if inputs:
                values = [checked_text(value, "Depth scope evidence") for value in inputs]
                if field == "affected_paths" and any(not valid_relative_path(value) for value in values):
                    raise WorkflowError("Affected paths must be repository-relative observed paths.")
                combined = sorted(set(metadata.get(field, ())) | set(values))
                if len(combined) > 64:
                    raise WorkflowError("Depth scope evidence exceeds 64 entries.")
                metadata[field] = combined
        same_call = sorted(set(topics) & {topic for topic, _ in topics_na})
        if same_call:
            raise WorkflowError("A topic cannot be both applicable and not applicable in one command: "
                                + ", ".join(same_call) + ".")
        if topics_na:
            from aidw.core import topics as profile_topics
            known = {row["id"] for row in profile_topics.build(root, state)["topics"]}
            recorded = {}
            for topic, why in topics_na:
                if not TOPIC_ID.fullmatch(topic):
                    raise WorkflowError("Use a topic ID and reason with --topic-na ID=REASON.")
                assert_record_privacy(topic, "the topic ID")
                unfamiliar += int(topic not in known)
                recorded[topic] = checked_text(why, "The topic applicability reason")
            merged = {**metadata.get("topics_na", {}), **recorded}
            if len(merged) > 64:
                raise WorkflowError("Topic dispositions exceed 64 entries.")
            metadata["topics_na"] = dict(sorted(merged.items()))
            if metadata.get("topics"):
                # The latest disposition wins: a topic recorded as not applicable is no longer applicable.
                metadata["topics"] = [t for t in metadata["topics"] if t not in recorded]
        elif topics and metadata.get("topics_na"):
            # Recording a topic as applicable replaces an earlier not-applicable disposition.
            remaining = {t: why for t, why in metadata["topics_na"].items() if t not in topics}
            if remaining:
                metadata["topics_na"] = remaining
            else:
                metadata.pop("topics_na")
        if observations is not None:
            if reason is not None or len(observations) > MAX_OBSERVATIONS:
                raise WorkflowError("Supply at most 16 observations without a resolution reason.")
            rows = []
            for signal, evidence in observations:
                if signal not in SIGNALS:
                    raise WorkflowError("Unknown impact or risk signal.")
                rows.append({"signal": signal, "evidence": checked_text(evidence, "Observation evidence")})
            metadata["observations"] = rows
            add_history(state, "depth-observations", agent, count=len(rows))
        if level is not None or experience is not None:
            policy = minimum_depth.inspect(root, state) if affected_paths or topics else policy
            if experience is not None:
                updated = minimum_depth.apply_status(policy, task_depth.status(state))
                level = task_depth.resolve_experience(experience, updated["recommended"], policy["minimum"])
            if level not in LEVELS:
                raise WorkflowError("Resolve depth to L0, L1, L2 or L3.")
            failures = minimum_depth.guard(policy, level)
            if failures:
                raise WorkflowError(bullet_list(failures))
            rationale = checked_text(reason, "Resolution reason")
            metadata.update(resolved=level, reason=rationale)
            add_history(state, "depth-resolution", agent, previous=current["resolved"], level=level, reason=rationale)
        if affected_paths or topics or topics_na:
            extra = {"topics_na": len(topics_na)} if topics_na else {}
            add_history(state, "depth-scope", agent, paths=len(affected_paths), topics=len(topics), **extra)
        save_state(root, state)
    report = _depth_report(root, state)
    if unfamiliar:
        report["warnings"] = [f"{unfamiliar} recorded topic ID(s) are outside the current profiles. "
                              "Inspect the task topics if the disposition was unintended."]
    return report


@_locked_task_change()
def stage(*, repo: PathLike, task: str, stage: str, agent: str, reason: Optional[str] = None) -> Dict[str, Any]:
    """Move the task to another stage (the gates decide). Returns `task`, `stage`, `next`, `read`."""
    _check_agent(agent)
    root, cfg, state = _task(repo, task)
    if reason:
        assert_record_privacy(reason, "the reason")
    previous = state["stage"]
    bound = bool(state.get("evidence_revision"))
    with read_only_evaluation():
        needs_source = stage.upper() == "FINAL_REPORT" or bound and stage.upper() in ("TESTING", "AUDIT")
        stage_snapshot = read_snapshot(root) if needs_source else None
        current = _read_changes(root) if needs_source else None
        decision = Decision.collect(root, cfg, state, stage_snapshot)
        transition(root, state, cfg, stage.upper(), reason, agent)
    refreshed = False
    if bound and state["stage"] == "TESTING":
        if stage_snapshot is None:
            raise WorkflowError("Missing testing source observation.")
        snapshot = stage_snapshot
        fingerprint = snapshot_fingerprint(snapshot)
        context = matrix_context(root, state, cfg, fingerprint)
        components = context_components(root, state, cfg, fingerprint)
        if state.get("matrix_context") and state["matrix_context"] != context:
            decision.validate()
            refreshed = True
            old = state.get("matrix_components")
            differing = [n for n in ("binding", "definitions", "code") if isinstance(old, dict) and old.get(n) != components[n]]
            if differing == ["code"]:  # F2.5.3: only the code moved, so the matrix stays in place (FR-4)
                ev.keep_matrix(root, state, f"[Not Verified by the engine: the code changed ({str((old or {}).get('code'))[:10]} to "
                                            f"{fingerprint[:10]}); reconfirm this row against the current code. It was Passed before.]")
            else:
                ev.refresh_review(root, state, reset_matrix=True)
            fresh = [c["id"] for c, _, freshness in freshness_with(root, state, cfg, fingerprint, snapshot)
                     if freshness == "fresh"]
            write_check_block(root, state, fresh)  # the table shows exactly the results that are still fresh
        state["matrix_context"] = context
        state["matrix_components"] = components
        state["matrix_capture"] = context_capture(root, current)
    if bound and state["stage"] == "AUDIT" and previous != "FINAL_REPORT":
        if stage_snapshot is None:
            raise WorkflowError("Missing audit source observation.")
        context, components = audit_context_and_components(root, state, cfg, stage_snapshot)
        if state.get("audit_context") and state["audit_context"] != context:
            decision.validate()
            refreshed = True
            ev.refresh_review(root, state)
        state["audit_context"] = context
        state["audit_components"] = components
        state["audit_capture"] = context_capture(root, current)
    if state["stage"] == "FINAL_REPORT":
        state["report_components"] = report_components(root, state, cfg, snapshot=stage_snapshot)
        state["report_context"] = ev.digest(list(state["report_components"].values()))
    if state["stage"] in ("AUDIT", "FINAL_REPORT") and previous != state["stage"]:
        _write_consumption(root, cfg, state, state["stage"], stage_snapshot)
    if previous == "AUDIT" and state["stage"] == "FINAL_REPORT" and stage_snapshot is not None:
        _record_audit(root, state, snapshot_fingerprint(stage_snapshot))
    with locked_records(root, ("engineering/store",)):
        decision.validate(refreshed=refreshed)
        save_state(root, state)
    result: Dict[str, Any] = {"task": state["id"], "stage": state["stage"], "next": NEXT[state["stage"]],
              "read": REFERENCE[state["stage"]]}
    if state["stage"] == "SPEC_APPROVAL":
        result["depth"] = _depth_report(root, state)
    return result


def resume(*, repo: PathLike, task: str, agent: str, session: Optional[str] = None) -> Dict[str, Any]:
    """Make the task active in this checkout. Returns `paused` (the task paused by this one, or None), `summary`
    (the detailed task summary) and `code_stage` (True in IMPLEMENTATION or FIXING)."""
    result, _ = _resume_in_workspace(repo=repo, task=task, agent=agent, session=session)
    return result


@_locked_task_change(active=True)
def _resume_in_workspace(*, repo: PathLike, task: str, agent: str,
                         session: Optional[str] = None) -> Tuple[Dict[str, Any], Path]:
    root, cfg, state = _task(repo, task)
    if state["status"] == "closed":
        raise WorkflowError(f"Task '{state['id']}' is closed ({state.get('outcome')}).")
    was = state["status"]
    state["status"] = "active"
    paused = activate(root, state, agent, session)
    add_history(state, "resumed", agent, previous=was)
    save_state(root, state)
    return ({"paused": paused, "summary": task_summary(root, cfg, state, detailed=True),
             "code_stage": state["stage"] in CODE_STAGES}, root)


@_locked_task_change(active=True)
def pause(*, repo: PathLike, task: str, agent: str, reason: Optional[str] = None) -> Dict[str, Any]:
    """Pause the task. Returns `task`."""
    _check_agent(agent)
    root, _, state = _task(repo, task)
    if state["status"] == "closed":
        raise WorkflowError("The task is closed.")
    state["status"] = "paused"
    add_history(state, "paused", agent, reason=reason)
    pointer = read_active(root)
    clear_active(root, state["id"])
    try:
        save_state(root, state)
    except BaseException:
        # A failed write may already be durable. Restore only an unchanged, active
        # predecessor with a still-valid lock and an absent pointer.
        if (pointer and pointer.get("task") == task and not read_active(root) and
                load_state(root, task)["status"] == "active"):
            save_active(root, pointer)
        raise
    return {"task": state["id"]}


# --------------------------------------------------------------------------------- implementation and evidence

@_locked_task_change(active=True)
def preflight(*, repo: PathLike, task: str, agent: str, session: Optional[str] = None) -> Dict[str, Any]:
    """Revalidate the task before code edits and record a checkpoint. Returns `valid`, `problems`, `unattributed`
    (changes no recorded step explains), `task`, `stage` and `analyzer_hint` (the baseline reminder, or None).
    The CLI's `--json` output shows only `valid`, `problems` and `unattributed`."""
    _check_agent(agent)
    _check_session(session)
    root, _, state = _task(repo, task)
    session = clean_session(session)
    problems = []
    if state["status"] == "closed":
        problems.append("The task is closed.")
    elif state["status"] == "paused":
        problems.append(f"The task is paused; run `workflow.py resume {state['id']}` first.")
    if state["stage"] not in CODE_STAGES:
        problems.append(f"The stage is {state['stage']}; code may change only in IMPLEMENTATION or FIXING.")
    for doc_name in ("spec", "plan"):
        ok, message = approval_status(root, state, doc_name)
        if not ok:
            problems.append(message)
    for dep in blocking_deps(root, state, ("spec", "plan", "implementation")):
        problems.append(f"{dep['id']} ({dep['summary']}) still blocks implementation.")
    problems += scan_records(root, state["id"])
    base = state["baseline"].get("implementation")
    changes: Dict[str, str] = {}
    unattributed: List[str] = []
    current = worktree_changes(root)
    if base:
        cs = change_set_with_changes(root, base, state.get("excluded", []), current)
        changes = cs["task"]
        last = (state.get("last_checkpoint") or {}).get("changes") or {}
        unattributed = sorted({p for p, h in changes.items() if last.get(p) != h} | {p for p in last if p not in changes})
    valid = not problems
    fingerprint = snapshot_fingerprint(snapshot_with_changes(root, current))
    add_checkpoint(state, "preflight", agent, fingerprint, changes, valid,
                   session=session, unattributed=unattributed[:50] or None)
    if valid:
        active = read_active(root)
        if not active or active.get("task") != state["id"]:
            activate(root, state, agent, session)
            active = read_active(root) or {}
        active.update({"agent": agent, "session": session or active.get("session"),
                       "preflight_session": session, "preflight_at": now_iso(),
                       "preflight_generation": ev.generation(state)})
        save_active(root, active)
    add_history(state, "preflight", agent, valid=valid)
    save_state(root, state)
    analyzer_hint = None
    if valid and state["stage"] == "IMPLEMENTATION" and not any(e.get("kind") == "baseline" for e in state["checks"]):
        analyzers = [c["id"] for c in load_config(root).get("checks", []) if c.get("parser") == "dart-analyzer"]
        if analyzers and not changes:
            analyzer_hint = (f"Capture the analyzer baseline before your first edit: "
                             f"`workflow.py run {state['id']} {analyzers[0]} --baseline`.")
    return {"valid": valid, "problems": problems, "unattributed": unattributed, "task": state["id"],
            "stage": state["stage"], "analyzer_hint": analyzer_hint}


@_locked_task_change()
def step(*, repo: PathLike, task: str, step: str, status: str, agent: str, files: Optional[str] = None,
         note: Optional[str] = None) -> Dict[str, Any]:
    """Record progress on a step of the approved plan. Returns `step`, `status`, `files` (attributed), `done` and
    `total` (steps)."""
    _check_agent(agent)
    root, _, state = _task(repo, task)
    if state["stage"] not in CODE_STAGES or state["status"] != "active":
        raise WorkflowError("Steps are recorded during IMPLEMENTATION or FIXING on an active task.")
    for doc_name in ("spec", "plan"):
        ok, message = approval_status(root, state, doc_name)
        if not ok:
            raise WorkflowError(message)
    steps = plan_steps(root, state)
    if step not in steps:
        raise WorkflowError(f"{step} is not a step of the approved plan ({', '.join(steps)}).")
    if status not in ("done", "in-progress", "todo"):
        raise WorkflowError("Status must be done, in-progress or todo.")
    base = state["baseline"].get("implementation") or {}
    current = worktree_changes(root)
    changes = change_set_with_changes(root, base, state.get("excluded", []), current)["task"] if base else {}
    last = (state.get("last_checkpoint") or {}).get("changes") or {}
    changed = sorted({p for p, h in changes.items() if last.get(p) != h} | {p for p in last if p not in changes})
    explicit = [f.strip() for f in (files or "").split(",") if f.strip()]
    attributed = [_discovery_path(root, value) for value in explicit] if explicit else changed
    warning = None
    previous = (state.get("checkpoints") or [{}])[-1]
    if status == "done" and not explicit and not changed and previous.get("kind") == "step":
        warning = (f"{step} was credited with no files: nothing changed since the last checkpoint, which was itself a "
                   "step mark. Steps marked together after the work are not attributed separately, and attribution is "
                   "never reconstructed afterwards (the earlier step keeps the files it was credited with). Mark each "
                   "step as it finishes, or name its files with --files.")
    if note:
        assert_record_privacy(note, "the step note")
    state["progress"][step] = {"status": status, "files": attributed, "note": (note or "").strip(),
                               "agent": agent, "at": now_iso(), "generation": ev.generation(state),
                               "evidence_semantics": scope_core.SEMANTICS}
    fingerprint = snapshot_fingerprint(snapshot_with_changes(root, current))
    add_checkpoint(state, "step", agent, fingerprint, changes, True, step=step)
    # The mark and its checkpoint carry one timestamp: carry-over (FR-16) matches them, and two clock reads on either
    # side of a slow fingerprint could fall in different seconds.
    state["progress"][step]["at"] = state["checkpoints"][-1]["at"]
    add_history(state, "step", agent, step=step, status=status)
    save_state(root, state)
    done = sum(1 for s in steps if state["progress"].get(s, {}).get("status") == "done")
    result: Dict[str, Any] = {"step": step, "status": status, "files": attributed, "done": done, "total": len(steps)}
    if warning:
        result["warning"] = warning
    return result


def _observe_environment(root: Path) -> Optional[Dict[str, Any]]:
    """HEAD and project metadata as observed now (see `aidw.store.metadata.observe_environment`)."""
    return observe_environment(root)


def _records_process_evidence(started: bool, baseline: bool) -> bool:
    return started and not baseline


def _save_check_result(root: Path, state: Dict[str, Any], entry: Dict[str, Any], agent: str, run: Any,
                       publish: Optional[Callable[[], None]] = None) -> None:
    def save() -> None:
        if publish is not None:
            publish()
            return
        state["checks"].append(entry)
        del state["checks"][:-200]
        add_history(state, "check", agent, check=entry["id"], status=entry["status"])
        save_state(root, state)

    if run is None:
        save()
        return
    from contextlib import ExitStack

    with ExitStack() as cleanup:
        try:
            pending = cleanup.enter_context(prepare_log(root, state["id"], entry["id"], run.output,
                                                         run.output_truncated, run.output_sha256))
        except LogUnavailable as exc:
            entry["log"] = {"unavailable": str(exc)}
            save()
            return
        # An interrupted writer can leave only the durable pending reference and a private staging file.
        staged = {**pending.record, "pending": True}
        entry["log"] = staged
        save()
        try:
            try:
                pending.publish()
            except LogUnavailable as exc:
                entry["log"] = {"unavailable": str(exc)}
            else:
                entry["log"] = pending.record
            save_state(root, state)
        except (OSError, WorkflowError, KeyboardInterrupt):
            # The original verdict is durable. Never claim a finalized log on an ambiguous second save.
            entry["log"] = staged


def run_check(*, repo: PathLike, task: str, check: str, agent: str, extra: Sequence[str] = (),
              baseline: bool = False, force: bool = False, blocked: Optional[str] = None,
              not_applicable: Optional[str] = None, keep_log: bool = False,
              shared: Optional[Dict[str, Any]] = None,
              on_timeout_advice: Optional[Callable[[str], None]] = None) -> Dict[str, Any]:
    """Run a configured check (or an extra command) and record the evidence. Returns `entry` (the recorded result:
    `id`, `status`, `summary`, `reason`, `fingerprint`, …), `output_tail` (the last 120 output lines, redacted;
    empty when nothing ran) and `recorded_on_purpose` (True for --blocked or --not-applicable).

    `keep_log` (off by default) also writes the redacted output to a log file outside the project.
    `shared` is set only by `run_shared` (F2.5.3 FR-11): the run id, the participating tasks and a `capture` function
    with the context captured for this task before the run, which must still be equal when the run starts.

    If anything fails after the command ran, the exception carries the output in its `output_tail` attribute."""
    _check_agent(agent)
    _assert_clean_value(check, "the check name")
    validate_check_name(check)
    root = _root(repo)
    checkout = Workspace.capture(root)
    with locked_records(root, (task,)):
        cfg = load_config(root)
        state = load_state(root, task)
        original_digest = hashlib.sha256(record_io.read_bytes(state_path(root, task))).hexdigest()
        if state.get("evidence_pending"):
            raise WorkflowError(ev.PENDING)
    checks = {c["id"]: c for c in cfg.get("checks", [])}
    chosen = checks.get(check)
    configured = chosen is not None
    if chosen is None:
        if not extra:
            raise WorkflowError(f"Unknown check ID. Configured: {', '.join(checks) or 'none'}. "
                                "For an extra command use: run <task> <name> -- <command …>.")
        chosen = {"id": check, "name": check, "command": join_command(extra), "required": False}
        extra_args: List[str] = []
    else:
        extra_args = list(extra or [])
        if extra_args and not chosen.get("accepts_args"):
            raise WorkflowError(f"Check '{chosen['id']}' does not take extra arguments.")
    if keep_log and (chosen.get("builtin") or blocked or not_applicable or baseline):
        raise WorkflowError("--keep-log requires a command execution that records a result without --baseline, "
                            "--blocked or --not-applicable.")
    confirmed: Optional[trust_core.EffectiveCommand] = None
    if "command" in chosen and not chosen.get("builtin") and not (blocked or not_applicable):
        problem = command_problem(chosen["command"], extra=extra_args, repo=root)
        if problem:
            raise WorkflowError(f"Check '{chosen['id']}' was not run and nothing was recorded. {problem}")
        # F2.6.2 trust gate (contract C6): the only trust call in this function, before the command can start.
        confirmed = _trust_gate(root, chosen["id"] if configured else None, chosen["command"], extra_args)
    entry: Dict[str, Any] = {"id": chosen["id"], "name": chosen.get("name", chosen["id"]), "kind": "result",
                             "agent": agent, "at": now_iso(), "counts": None, "reason": None}
    advice: Optional[Dict[str, Any]] = None
    if "command" in chosen and not chosen.get("builtin"):
        entry["command_digest"] = scope_core.command_digest(chosen)  # identifies the command for comparable history (FR-7)
        if configured and not (extra_args or baseline or blocked or not_applicable):
            advice = timeout_advice(root, chosen["id"], entry["command_digest"], int(chosen.get("timeout_s", 1800)))
            if advice is not None and on_timeout_advice is not None:
                on_timeout_advice(advice["text"])
    baseline_changes = worktree_changes(root)
    snapshot = snapshot_with_changes(root, baseline_changes)
    before = snapshot_fingerprint(snapshot)
    lenient = bool(blocked or not_applicable)
    definition = ev.check_input_identity(root, cfg, chosen, lenient=lenient, snapshot=snapshot)
    execution = ev.invocation_identity(state, chosen, definition, extra_args)
    entry.update(source_version=3, generation=ev.generation(state), definition=definition, invocation=execution,
                 supplemental=bool(extra_args) or not configured, task=state["id"])
    # F2.5.3 (contract C6): the scope this result is recorded under. A listed tool needs one observation of the
    # environment, taken once and reused for the evidence record below.
    declared_scope = (scope_core.declaration_of(chosen) if configured and
                      approved_declaration(cfg, chosen)[0] else None)
    observed_early = _observe_environment(root) if declared_scope and declared_scope["toolchain"] else None
    scope_now = (current_scope(root, cfg, chosen, snapshot, before, observed_early) if configured
                 else scope_core.whole_scope(before))
    entry["scope"] = {"mode": scope_now["mode"], "identity": scope_now["identity"], "declaration": scope_now["declaration"],
                      "established": scope_now["established"], "unavailable": scope_now["unavailable"],
                      "evidence_semantics": scope_core.SEMANTICS}
    if configured and not extra_args and not lenient:
        previous = next((c for c, r, f in freshness_with(root, state, cfg, before, snapshot)
                         if c["id"] == chosen["id"] and f == "fresh" and (r or {}).get("status") == "passed"), None)
        if previous is not None:
            latest_full = next((e for e in reversed(state["checks"]) if e["id"] == chosen["id"] and
                                e.get("kind", "result") == "result" and not e.get("supplemental")), None)
            entry["_current_before"] = {"at": (latest_full or {}).get("at")}
    if shared is not None:
        if shared["capture"](root, cfg, state, chosen, snapshot, before) != shared["expect"]:
            raise WorkflowError(f"Task '{task}' changed between the validation of the shared run and its start; "
                                "nothing was run and nothing was recorded.")
        if confirmed is None:
            raise WorkflowError("Shared execution requires a confirmed command.")
        shared["identity"] = confirmed.identity
        entry["shared_execution"] = {"run": shared["run"], "tasks": list(shared["tasks"]), "origin": task}
    output_tail: List[str] = []
    pending_log = None
    try:
        if not_applicable:
            if chosen.get("required") and not chosen.get("when"):
                raise WorkflowError(f"'{chosen['id']}' is always required; if it cannot run, use --blocked \"<reason>\".")
            entry.update(status="not-applicable", summary="", reason=not_applicable.strip())
        elif blocked:
            entry.update(status="blocked", summary="", reason=blocked.strip())
        elif chosen.get("builtin"):
            builtin_status, summary, _ = builtin_check(root, state, cfg, chosen)
            entry.update(status=builtin_status, summary=redact(summary)[:500], command=f"built-in {chosen['builtin']}")
        else:
            if baseline and chosen.get("parser") != "dart-analyzer":
                raise WorkflowError("--baseline is only for analyzer checks (parser dart-analyzer).")
            if baseline:
                if ev.baseline_uncertain(state) or state["baseline"].get("analyzer", {}).get(chosen["id"]) is not None:
                    raise WorkflowError("The original analyzer baseline cannot be replaced.")
                if extra_args:
                    raise WorkflowError("An analyzer baseline requires the full configured invocation.")
                base = state["baseline"].get("implementation")
                if not base:
                    raise WorkflowError("Capture the baseline after the plan is approved (IMPLEMENTATION), before editing code.")
                if change_set_with_changes(root, base, state.get("excluded", []), baseline_changes)["task"] and not force:
                    raise WorkflowError("Code already changed since implementation started; a baseline now would hide new "
                                        "issues. Use --force only if the user agrees.")
            if confirmed is None:  # unreachable: the trust gate above ran for every command-bearing check
                raise WorkflowError("Check '%s' was not run: its command was not confirmed." % chosen["id"])
            # F2.5.1 (contract C6), part 1: observe HEAD and the project's metadata once, before the process starts.
            if observed_early is None:
                from aidw.infra.evalmemo import memoized
                with read_only_evaluation():
                    memoized("head", root, lambda: baseline_changes.head)
                    observed = _observe_environment(root)
            else:
                observed = observed_early
            timeout = int(chosen.get("timeout_s", 1800))
            checkout.validate()
            _revalidate_permission(root, confirmed, chosen["id"] if configured else None, chosen["command"], extra_args)
            ran = execute(root, chosen["command"], extra_args, timeout, expected=confirmed)
            code, output, duration, error = ran
            run = getattr(ran, "result", None)  # structured result; absent when `execute` is replaced by a test double
            truncated = bool(run and run.output_truncated)
            if run is not None and truncated and run.error is None:
                code, output, error = run.code, run.output, None  # complete verdict inputs are the exit code and the tail
            if chosen.get("parser") and not error and (truncated or (run is not None and run.cleanup_failed)):
                error = TRUNCATED_ERROR if truncated else "the process tree could not be stopped completely"
            command_text = redact(" ".join([chosen["command"], *extra_args]))
            entry.update(command=command_text, duration_s=round(duration, 1), exit_code=code)
            if error:
                if baseline:
                    raise WorkflowError(f"The analyzer could not run ({error}); no baseline was recorded.")
                entry.update(status="blocked", summary="", reason=f"Could not run: {error}.")
                if (run is not None and run.timed_out) or "timed out" in str(error):
                    entry["timeout_s"] = timeout
                    if advice is not None:
                        entry["reason"] += (f" Comparable recorded runs of this command took up to {advice['longest_s']} s "
                                            f"(timeout_s {advice['timeout_s']}; about {advice['suggested_s']} s would leave room).")
            else:
                output_tail = [redact(line) for line in output.splitlines()[-120:]]
                if chosen.get("parser") == "dart-analyzer":
                    fail_on = chosen.get("fail_on", ["error", "warning"])
                    verdict = analyzer_verdict(output, code, fail_on, " ".join([chosen["command"], *extra_args]))
                    issues, counts = verdict["issues"], verdict["counts"]
                    entry["counts"] = counts
                    if baseline:
                        if not verdict["accepted"]:
                            raise WorkflowError(f"The analyzer result was not accepted ({verdict['reason']}); no baseline "
                                                "was recorded. Fix the command or environment, then capture it again.")
                        state["baseline"].setdefault("analyzer", {})[chosen["id"]] = sorted({analyzer_key(i) for i in issues})
                        entry.update(kind="baseline", status="baseline",
                                     summary=f"{counts['error']} errors, {counts['warning']} warnings, {counts['info']} infos")
                    else:
                        baseline_keys = state["baseline"].get("analyzer", {}).get(chosen["id"])
                        captures = [e for e in state["history"] if e.get("event") == "check" and
                                    e.get("check") == chosen["id"] and e.get("status") == "baseline"]
                        replaced = len(captures) > 1  # an older engine allowed it; the original is unknown
                        if replaced:
                            baseline_keys = None
                        has_baseline = baseline_keys is not None
                        baseline_set = set(baseline_keys or [])
                        failing = [i for i in issues if i["severity"] in fail_on]
                        new = [i for i in issues if analyzer_key(i) not in baseline_set] if has_baseline else []
                        if has_baseline and "new" in fail_on:
                            failing += [i for i in new if i not in failing]
                        summary = f"{counts['error']} errors, {counts['warning']} warnings, {counts['info']} infos"
                        if has_baseline:
                            summary += f"; {len(new)} new since baseline"
                        elif replaced:
                            summary += "; baseline was replaced earlier and is not trusted"
                        else:
                            summary += "; no baseline captured"
                        uncomparable = "new" in fail_on and not has_baseline and bool(issues)
                        if not verdict["accepted"]:
                            entry.update(status="failed", summary=f"{verdict['reason']}; {last_line(output)}"[:500])
                        elif uncomparable:  # the policy asks for a comparison that cannot be made
                            entry.update(status="failed", summary=summary + "; new issues cannot be ruled out")
                        elif not failing:
                            entry.update(status="passed", summary=summary)
                        elif has_baseline and all(analyzer_key(i) in baseline_set for i in failing):
                            entry.update(status="preexisting", summary=summary)
                        else:
                            entry.update(status="failed", summary=summary)
                else:
                    note = (f"; output truncated at {run.output_bytes} bytes (sha256 {(run.output_sha256 or '')[:12]})"
                            if run is not None and truncated else "")
                    entry.update(status="passed" if code == 0 else "failed",
                                 summary=((f"exit {code}: " if code else "") + last_line(output))[:500 - len(note)] + note)
            status = entry.get("status")
            if (status == "failed" and (error or code != 0)) or (status == "blocked" and error):
                kind, hint = failure_kind(code, error, "" if error else output)
                entry["failure_kind"] = kind
                if hint:
                    entry["hint"] = hint
                if kind == "signal" and code is not None:
                    entry["signal"] = -code
            # F2.5.1 (contract C6), part 2: additive evidence for a run whose process started.
            started = ((run.code is not None or run.timed_out
                        or run.error in (process_runner.CONTAINMENT_ERROR, process_runner.READ_ERROR))
                       if run is not None else code is not None)
            if _records_process_evidence(started, baseline) and observed is not None:
                entry["environment"] = observed
            if _records_process_evidence(started, baseline) and run is not None:
                if run.output_sha256 is not None:  # never a made-up digest when the output could not be read
                    entry.update(output_sha256=run.output_sha256, output_bytes=run.output_bytes,
                                 output_truncated=run.output_truncated)
                if keep_log and run.output_sha256 is not None:
                    pending_log = run
        if entry.get("reason"):
            assert_record_privacy(entry["reason"], "the reason")
        with locked_records(root, (task,)):
            checkout.validate()
            current_digest = hashlib.sha256(record_io.read_bytes(state_path(root, task))).hexdigest()
            if current_digest != original_digest and shared is None:
                raise WorkflowError(
                    "Task state changed while the check ran; its output was shown but no result was recorded. "
                    "Inspect the current task and rerun the check if still needed."
                )
            current_cfg = load_config(root)
            current_check = next((c for c in current_cfg.get("checks", []) if c["id"] == check),
                                 None if configured else chosen)
            if not entry["supplemental"] or confirmed is not None:
                after_snapshot = code_snapshot(root)
                if (current_check is None or snapshot_fingerprint(after_snapshot) != before or
                        ev.check_input_identity(root, current_cfg, current_check, lenient=lenient, snapshot=after_snapshot) != definition):
                    named = ""
                    if entry["scope"]["mode"] == scope_core.SCOPED and current_check is not None:
                        named = f" The declared scope of check '{chosen['id']}' changed."
                    raise WorkflowError("Verification inputs changed while the check ran; no current result was recorded."
                                        + named + " If the check writes files, commit or ignore its output, then run it again.")
                if confirmed is not None:
                    _revalidate_permission(root, confirmed, chosen["id"] if configured else None, chosen["command"], extra_args)
                if declared_scope and shared is None:
                    live = _observe_environment(root) if declared_scope["toolchain"] else None
                    if (current_scope(root, current_cfg, current_check, after_snapshot, before, live) != scope_now or
                            any(scope_core.tool_entry(live, name) != scope_core.tool_entry(observed_early, name)
                                for name in declared_scope["toolchain"])):
                        raise WorkflowError("Verification scope or environment changed while the check ran.")
            entry["fingerprint"] = before
            participant = None
            if shared is not None:
                participant = Decision.collect(root, current_cfg, load_state(root, task), after_snapshot)
                actual = shared["capture"](root, current_cfg, load_state(root, task), current_check, after_snapshot, before, participant.graph)
                if current_digest != original_digest or not _participant_unchanged(shared["expect"], actual):
                    return {"entry": entry, "output_tail": output_tail, "recorded_on_purpose": False,
                            "current_before": None, "timeout_advice": advice,
                            "_refused": _shared_difference(shared["expect"], actual)}
            if entry["scope"]["mode"] == scope_core.SCOPED and declared_scope and declared_scope["toolchain"] and not entry.get("environment"):
                entry["scope"]["established"] = False  # the process did not start: no environment was recorded
                entry["scope"]["unavailable"] = sorted(set(entry["scope"]["unavailable"]) | {"environment"})
            current_before = entry.pop("_current_before", None)
            if current_before is not None:
                recorded_before = current_before
            else:
                recorded_before = None
            if participant is not None:
                def publish() -> None:
                    _publish_participant(root, participant, confirmed, chosen, state, entry, agent)
                try:
                    _save_check_result(root, state, entry, agent, pending_log, publish)
                except _ParticipantChanged as exc:
                    return {"entry": entry, "output_tail": output_tail, "recorded_on_purpose": False,
                            "current_before": None, "timeout_advice": advice, "_refused": str(exc)}
            else:
                _save_check_result(root, state, entry, agent, pending_log)
            # The check block is a view of state.json, written after it: a refused or failed save changes no record.
            # If it fails, state.json is ahead until the next run rewrites the block (TD-29).
            regenerate_check_block(root, state)
    except BaseException as exc:
        # The CLI printed the output before any later refusal; keep that by handing the tail to the caller.
        if output_tail:
            setattr(exc, "output_tail", output_tail)
        raise
    return {"entry": entry, "output_tail": output_tail, "recorded_on_purpose": bool(blocked or not_applicable),
            "current_before": recorded_before, "timeout_advice": advice}


# ------------------------------------------------------------------------------------------ shared run (F2.5.3 FR-11 to FR-13)

SHARED_DEADLINE_S = 30.0
SHARED_MAX_TASKS = 16


def _latest_for_capture(state: Dict[str, Any], check_id: str) -> Optional[Dict[str, Any]]:
    """The newest recorded result of the check whatever its kind (full, supplemental, blocked, not applicable)."""
    return next((e for e in reversed(state["checks"]) if e["id"] == check_id), None)


def _participant_unchanged(expected: Dict[str, Any], now: Dict[str, Any]) -> bool:
    """The context captured before the run still equals the one under the participant's lock (AC-18, participant
    revalidation)."""
    return now == expected


def _record_once(bucket: Dict[str, Any], key: str, value: Any) -> None:
    """Write a counter record only the first time its key is seen (AC-18, once-only count)."""
    bucket.setdefault(key, value)


def _shared_context(root: Path, cfg: Dict[str, Any], state: Dict[str, Any], chosen: Dict[str, Any],
                    snapshot: Dict[str, str], fingerprint: str, primary: str, graph: Optional[str] = None) -> Dict[str, Any]:
    """Everything that decides whether one execution may be recorded in this task (FR-12). Equal generation numbers
    are never taken as equal contexts: the approval pair, definition, invocation, scope and latest result are included."""
    approvals: Dict[str, Any] = {}
    for doc in ("spec", "plan"):
        valid, message = approval_status(root, state, doc)
        record = state["approvals"].get(doc) or {}
        approvals[doc] = {"sha256": record.get("sha256"), "version": record.get("version"),
                          "channel": record.get("channel"), "valid": valid, "message": None if valid else message}
    definition = ev.check_input_identity(root, cfg, chosen, lenient=True, snapshot=snapshot)
    declared = approved_declaration(cfg, chosen)[0]
    environment = _observe_environment(root) if declared and declared["toolchain"] else None
    scope_now = current_scope(root, cfg, chosen, snapshot, fingerprint, environment)
    # The newest recorded result of this check whatever its kind (full, supplemental, blocked, not applicable): a result
    # recorded after the capture, a supplemental failure included, must exclude the participant, never be superseded.
    latest = _latest_for_capture(state, chosen["id"])
    # Both writers append a check history event in the same state save as the result. Its position
    # distinguishes identical same-second results even after the bounded check list rotates.
    history = state["history"]
    latest_event = next((index for index in range(len(history) - 1, -1, -1)
                         if history[index].get("event") == "check" and history[index].get("check") == chosen["id"]),
                        None)
    active = read_active(root)
    return {"workspace": Workspace.capture(root).generation, "engineering": graph or task_authority(root, state),
            "tools": [scope_core.tool_entry(environment, name) for name in declared["toolchain"]] if declared else [],
            "status": state["status"], "stage": state["stage"], "pending": bool(state.get("evidence_pending")),
            "active_here": bool(active and active.get("task") == state["id"]),
            "approvals": approvals, "pair_problem": ev.pair_problem(root, state), "generation": ev.generation(state),
            "components": context_components(root, state, cfg, fingerprint), "definition": definition,
            "invocation": ev.invocation_identity(state, chosen, definition, []),
            "scope": {"mode": scope_now["mode"], "identity": scope_now["identity"],
                      "declaration": scope_now["declaration"], "established": scope_now["established"]},
            "latest": None if latest is None else (latest_event, scope_core.digest(latest))}


def _shared_ineligible(context: Dict[str, Any], primary_context: Dict[str, Any]) -> Optional[str]:
    """Why a participant cannot take part (None when it can). A different approval hash is not a reason (EC-9)."""
    # Owner amendment of 2026-12-10: an explicitly named paused task may receive shared evidence (it is not resumed and its
    # stage, status and the ACTIVE pointer are never changed). A closed task cannot; a task marked active must be the one the
    # ACTIVE pointer identifies, otherwise its execution ownership is unestablished.
    if context["status"] not in ("active", "paused"):
        return f"the task is {context['status']}"
    if context["status"] == "active" and not context["active_here"]:
        return "the task is marked active but the ACTIVE pointer does not identify it, so its execution ownership is unestablished"
    if context["pending"]:
        return "a new evidence generation is waiting for its plan approval"
    for doc, record in context["approvals"].items():
        if not record["valid"]:
            return f"its {doc} approval is not valid: {record['message']}"
    if context["pair_problem"]:
        return str(context["pair_problem"])
    if context["definition"] != primary_context["definition"]:
        return "its check definition differs"
    return None


def _shared_difference(captured: Dict[str, Any], now: Dict[str, Any]) -> str:
    changed = [k for k in captured if captured[k] != now.get(k)]
    if "latest" in changed:
        return "a newer result of this check was recorded in the task after the validation"
    names = {"approvals": "its approvals changed", "pair_problem": "its approvals changed",
             "generation": "its evidence generation changed", "definition": "its check definition changed",
             "invocation": "its invocation changed", "scope": "its scope changed", "components": "its context changed",
             "status": "its status changed", "stage": "its stage changed", "active_here": "it is no longer active here"}
    return "; ".join(dict.fromkeys(names.get(k, f"{k} changed") for k in changed)) or "its context changed"


def run_shared(*, repo: PathLike, task: str, check: str, also: Sequence[str], agent: str,
               keep_log: bool = False) -> Dict[str, Any]:
    """Run one check once and record the result in `task` and in every eligible task of `also` (FR-11). Returns
    `result` (the `run_check` result), `rows` (one {task, recorded, reason} per task), `incomplete` and `run`. Each
    participant is validated before the run (30 s in total, sorted locks, none held during the run) and again under
    its own lock immediately before its recording (a second 30 s in total); a context that is not equal to the
    captured one excludes the participant, so a shared entry never replaces a newer result. When the run fails or is
    interrupted the exception carries the rows in its `shared_rows` attribute."""
    _check_agent(agent)
    _assert_clean_value(check, "the check name")
    validate_check_id(check)
    root = _root(repo)
    names = sorted({task, *also})
    if len(names) > SHARED_MAX_TASKS:
        raise WorkflowError(f"A shared run takes at most {SHARED_MAX_TASKS} tasks.")
    for name in names:
        if not SLUG_RE.fullmatch(name):
            raise WorkflowError(f"'{name[:40]}' is not a task name.")
    cfg0 = load_config(root)
    chosen0 = next((c for c in cfg0.get("checks", []) if c["id"] == check), None)
    if chosen0 is None or chosen0.get("builtin") or "command" not in chosen0:
        raise WorkflowError(f"--also needs a configured command check; '{check[:40]}' is not one.")
    if chosen0.get("parser"):
        raise WorkflowError(f"--also does not take a check with a parser: '{check[:40]}' judges its output against each "
                            "task's own analyzer baseline, which one shared execution cannot do. Run it in each task.")
    run_id = hashlib.sha256(f"{task}|{check}|{now_iso()}|{os.getpid()}|{os.urandom(8).hex()}".encode()).hexdigest()[:16]
    rows: Dict[str, Dict[str, Any]] = {n: {"task": n, "recorded": False, "reason": "not started"} for n in names}

    def capture(root_: Path, cfg_: Dict[str, Any], state_: Dict[str, Any], chosen_: Dict[str, Any],
                snapshot_: Dict[str, str], fingerprint_: str, graph=None) -> Dict[str, Any]:
        return _shared_context(root_, cfg_, state_, chosen_, snapshot_, fingerprint_, task, graph)

    # Phase 1: validate every participant and capture its context. One deadline for the whole phase.
    deadline = time.monotonic() + SHARED_DEADLINE_S
    with git_deadline(deadline):
        snapshot = code_snapshot(root)
    before = snapshot_fingerprint(snapshot)
    captured: Dict[str, Dict[str, Any]] = {}
    for name in names:
        remaining = deadline - time.monotonic()
        try:
            if remaining <= 0:
                raise WorkflowError("the 30 second validation deadline was reached")
            with git_deadline(deadline), locked_records(root, (name,), timeout=remaining):
                cfg = load_config(root)
                state = load_state(root, name)
                chosen = next((c for c in cfg.get("checks", []) if c["id"] == check), None)
                if chosen is None:
                    raise WorkflowError(f"check '{check}' is not configured")
                captured[name] = capture(root, cfg, state, chosen, snapshot, before)
        except WorkflowError as exc:
            if name == task:
                raise
            rows[name]["reason"] = f"excluded: {str(exc).splitlines()[0][:160]}"
    primary_context = captured[task]
    eligible = [task]
    for name in names:
        if name == task or name not in captured:
            continue
        problem = _shared_ineligible(captured[name], primary_context)
        if problem:
            rows[name]["reason"] = f"excluded: {problem}"
        else:
            eligible.append(name)
    shared = {"run": run_id, "tasks": sorted(eligible), "capture": capture, "expect": primary_context, "snapshot": snapshot}

    # Phase 2: one execution, through the existing trust gate and process runner, recorded in the primary task.
    try:
        with bind_worktree(root):
            result = run_check(repo=root, task=task, check=check, agent=agent, keep_log=keep_log, shared=shared)
    except WorkflowError as exc:
        for name in eligible:
            rows[name]["reason"] = f"not recorded: {str(exc).splitlines()[0][:200]}"
        setattr(exc, "shared_rows", [rows[n] for n in names])
        raise
    refused = result.pop("_refused", None)
    rows[task] = {"task": task, "recorded": not refused, "reason": "not recorded: " + refused if refused else
                  f"recorded as {result['entry']['status']}"}

    # Phase 3: record in each other participant under its own lock, revalidated against the captured context.
    entry = result["entry"]
    deadline = time.monotonic() + SHARED_DEADLINE_S
    pending = [n for n in eligible if n != task]
    try:
        for name in pending:
            remaining = deadline - time.monotonic()
            try:
                if remaining <= 0:
                    raise WorkflowError("the 30 second recording deadline was reached; the lock was not tried")
                with git_deadline(deadline), locked_records(root, (name,), timeout=remaining):
                    rows[name] = _record_shared_entry(root, name, check, entry, captured[name], capture, before, shared, agent)
            except WorkflowError as exc:
                rows[name] = {"task": name, "recorded": False, "reason": f"not recorded: {str(exc).splitlines()[0][:200]}"}
    except BaseException as exc:  # an interruption: what was recorded stays valid, the rest has no entry
        for name in pending:
            if not rows[name]["recorded"]:
                rows[name] = {"task": name, "recorded": False, "reason": "not recorded: the run was interrupted"}
        setattr(exc, "shared_rows", [rows[n] for n in names])
        raise
    ordered = [rows[n] for n in names]
    return {"result": result, "rows": ordered, "run": run_id, "incomplete": not all(r["recorded"] for r in ordered)}


class _ParticipantChanged(WorkflowError):
    """A refusal before any state publication, local to one task."""


def _publish_participant(root, decision, permission, check, state, entry, agent):
    """The caller holds this task's lock. No staging or context assembly after the guard."""
    state["checks"].append(entry)
    del state["checks"][:-200]
    add_history(state, "check", agent, check=entry["id"], status=entry["status"],
                shared=entry["shared_execution"]["run"])
    with locked_records(root, ("engineering/store",)):
        try:
            decision.validate_records()
            decision.validate_source()
            _revalidate_permission(root, permission, check["id"], check["command"], [])
        except WorkflowError as exc:
            raise _ParticipantChanged(str(exc)) from exc
        save_state(root, state)


def _record_shared_entry(root: Path, name: str, check: str, entry: Dict[str, Any], expected: Dict[str, Any],
                         capture: Any, before: str, shared: Dict[str, Any], agent: str) -> Dict[str, Any]:
    """Revalidate one participant under its lock and append its own engine-produced entry (FR-12)."""
    cfg = load_config(root)
    state = load_state(root, name)
    chosen = next((c for c in cfg.get("checks", []) if c["id"] == check), None)
    if chosen is None:
        raise WorkflowError("the check is no longer configured")
    permitted = _trust_gate(root, check, chosen["command"], [])
    if permitted.identity != shared["identity"]:
        raise WorkflowError("the trusted command changed")
    snapshot = shared["snapshot"]
    decision = Decision.collect(root, cfg, state, snapshot)
    fingerprint = snapshot_fingerprint(snapshot)
    if fingerprint != before:
        raise WorkflowError("the content changed while the check ran")
    now = capture(root, cfg, state, chosen, snapshot, fingerprint, decision.graph)
    if not _participant_unchanged(expected, now):
        raise WorkflowError(_shared_difference(expected, now))
    if now["scope"]["identity"] != (entry.get("scope") or {}).get("identity"):
        raise WorkflowError("its scope differs from the executed one")
    mine = {k: v for k, v in entry.items() if not k.startswith("_")}
    mine.update(task=name, generation=now["generation"], definition=now["definition"], invocation=now["invocation"],
                shared_execution={"run": shared["run"], "tasks": list(shared["tasks"]), "origin": entry["task"]})
    metrics = state.setdefault(METRICS_KEY, {"consumed": {}, "eliminated": {}})
    _record_once(metrics["eliminated"], f"shared:{check}:{shared['run']}", {
        "check": check, "reason": "participant of a shared run that did not execute",
        "duration_s": entry.get("duration_s")})
    _publish_participant(root, decision, permitted, chosen, state, mine, agent)
    regenerate_check_block(root, state)
    return {"task": name, "recorded": True, "reason": f"recorded as {mine['status']}"}


def _record_audit(root: Path, state: Dict[str, Any], fingerprint: str) -> None:
    """Remember the audit the gate accepted: its hash, the whole-repository fingerprint it covered and who reviewed it, so
    a later delta review can name it (F2.5.3 FR-17). Only the engine writes this list."""
    text = read_text(task_dir(root, state["id"]) / "audit.md")
    audit = parse_audit(root, state["id"])
    history = state.setdefault("audit_history", [])
    entry = {"sha256": sha256_text(text), "code": fingerprint, "at": now_iso(),
             "reviewer": audit["reviewer"][:80], "independence": audit["independence"]}
    if not any(item["sha256"] == entry["sha256"] for item in history):
        history.append(entry)
    del history[:-AUDIT_HISTORY_LIMIT]


def _write_consumption(root: Path, cfg: Dict[str, Any], state: Dict[str, Any], operation: str,
                       snapshot: Optional[Dict[str, str]] = None) -> None:
    """Counters are written here and in `_record_shared_entry` only, by operations that already hold the task lock and
    mutate it (FR-18); every other command only displays them."""
    if snapshot is None:
        snapshot = code_snapshot(root)
    consumed, eliminated = consumption_records(root, state, cfg, operation, snapshot_fingerprint(snapshot), snapshot)
    metrics = state.setdefault(METRICS_KEY, {"consumed": {}, "eliminated": {}})
    for key, value in consumed.items():
        _record_once(metrics["consumed"], key, value)
    for key, value in eliminated.items():
        _record_once(metrics["eliminated"], key, value)


def shared_run_notes(root: Path, state: Dict[str, Any]) -> List[str]:
    """Warn about a shared run whose other participants have no entry (EC-11). Shown by `status`, by run id."""
    notes: List[str] = []
    latest: Dict[str, Dict[str, Any]] = {}
    for entry in state.get("checks", []):
        if entry.get("kind", "result") == "result" and not entry.get("supplemental"):
            latest[entry["id"]] = entry
    for entry in latest.values():
        shared = entry.get("shared_execution")
        if not isinstance(shared, dict):
            continue
        missing = []
        for other in list(shared.get("tasks") or [])[:SHARED_MAX_TASKS]:
            if other == state["id"] or not isinstance(other, str) or not SLUG_RE.fullmatch(other):
                continue
            try:
                theirs = load_state(root, other)
            except WorkflowError:
                missing.append(other)
                continue
            if not any((e.get("shared_execution") or {}).get("run") == shared.get("run") for e in theirs.get("checks", [])):
                missing.append(other)
        if missing:
            notes.append(f"Shared run {shared.get('run')} of check '{entry['id']}' is incomplete: no entry was recorded in "
                         f"{', '.join(missing)}; those tasks run the check themselves.")
    return notes


@_locked_task_change()
def scope(*, repo: PathLike, task: str, agent: str, exclude: Sequence[str] = (),
          reason: Optional[str] = None) -> Dict[str, Any]:
    """Changes in the task's scope, optionally excluding unrelated files first. Returns exactly `baseline`
    ("implementation" or "task start"), `task_changes`, `unattributed`, `preexisting_modified`,
    `preexisting_untouched`, `excluded` and `notes`."""
    _check_agent(agent)
    root, _, state = _task(repo, task)
    if exclude:
        if not reason:
            raise WorkflowError("Excluding a file from the task scope needs --reason (e.g. the user confirmed it is unrelated).")
        assert_record_privacy(reason, "the reason")
        for rel in exclude:
            if rel not in state["excluded"]:
                state["excluded"].append(rel)
        add_history(state, "scope-exclude", agent, files=list(exclude), reason=reason)
        save_state(root, state)
    base = state["baseline"].get("implementation") or state["baseline"].get("start") or {}
    cs = change_set(root, base, state.get("excluded", []))
    attributed = set(state.get("attributed_history", ())) | {
        f for p in state["progress"].values() for f in p.get("files", [])}
    if ev.baseline_uncertain(state):
        cs["notes"].append("The original implementation baseline cannot be established from this legacy task.")
    return {
        "baseline": "implementation" if state["baseline"].get("implementation") else "task start",
        "task_changes": sorted(cs["task"]), "unattributed": sorted(p for p in cs["task"] if p not in attributed),
        "preexisting_modified": cs["preexisting_modified"], "preexisting_untouched": cs["preexisting_untouched"],
        "excluded": cs["excluded"], "notes": cs["notes"],
    }


@_locked_task_change()
def decision(*, repo: PathLike, task: str, text: Optional[str], evidence: Optional[str], agent: str,
             by: Optional[str] = None) -> Dict[str, Any]:
    """Record a user decision with the user's own words. Returns `count` (decisions recorded in total)."""
    _check_agent(agent)
    root, _, state = _task(repo, task)
    if state["status"] == "closed":
        raise WorkflowError("Closed task records are immutable.")
    text, evidence = (text or "").strip(), (evidence or "").strip()
    if not text or not evidence:
        raise WorkflowError("A decision needs --text and --evidence (the user's own words).")
    assert_record_privacy(text + "\n" + evidence, "the decision")
    assert_record_privacy(by or "user", "the decision author")
    state["decisions"].append({"text": text, "evidence": evidence, "by": (by or "user").strip(),
                               "recorded_by": agent, "at": now_iso()})
    add_history(state, "decision", agent)
    save_state(root, state)
    return {"count": len(state["decisions"])}


# --- Local trust store (F2.6.2) -------------------------------------------------------------------------------

TRUST_EVIDENCE_LIMIT = 500


def _trust_refusal(check_id: Optional[str], reason: str) -> WorkflowError:
    label = f"Check '{check_id}'" if check_id else "The command"
    return WorkflowError(f"{label} was not run and nothing was recorded. {reason}")


def _revalidate_permission(root, confirmed, check_id, command, extra_args):
    try:
        effective = trust_core.effective_command(root, command, extra_args)
        if (effective.identity != confirmed.identity or
                trust_core.trust_state(effective, check_id, trust_store.load_entries(root)) != "confirmed"):
            raise WorkflowError("Execution trust changed. Review this checkout again.")
    except trust_core.UntrustedCommand:
        raise WorkflowError("The command can no longer be resolved safely.") from None


def _trust_gate(root: Path, check_id: Optional[str], command: str,
                extra_args: Sequence[str]) -> trust_core.EffectiveCommand:
    """The effective command if the owner confirmed exactly it on this machine, else a refusal with the next step."""
    try:
        effective = trust_core.effective_command(root, command, extra_args)
    except trust_core.UntrustedCommand as exc:
        raise _trust_refusal(check_id, str(exc)) from None
    try:
        entries = trust_store.load_entries(root)
    except trust_store.TrustStoreError as exc:
        raise _trust_refusal(check_id, str(exc)) from None
    state = trust_core.trust_state(effective, check_id, entries)
    if state == "confirmed":
        return effective
    if check_id is None:
        invocation = trust_core.review_invocation(check=None, args=(), supplemental=effective.tokens)
    else:
        runtime = list(effective.tokens[len(trust_core.split_command(command)):]) if extra_args else []
        invocation = trust_core.review_invocation(check=check_id, args=runtime)
    what = "has changed since it was confirmed" if state == "changed" else "has not been confirmed by the owner on this machine"
    raise _trust_refusal(check_id, f"The command {what}. Review exactly what would run with: {invocation} — then the "
                                   "owner confirms what the review prints. Nothing is wrong with a check that is only "
                                   "unconfirmed; confirmations are per machine and checkout generation.")


def _trust_items(root: Path, check: Optional[str], args: Sequence[str],
                 command: Optional[Sequence[str]]) -> List[Dict[str, Any]]:
    """What a review covers, as dicts with an `effective` command or a `problem`. One function builds the effective
    command for review, confirmation, gate and executor (trust_core.effective_command)."""
    cfg = load_config(root)
    entries = trust_store.load_entries(root)
    selection: List[Tuple[Optional[str], str, List[str]]] = []
    if command is not None:
        if not command:
            raise WorkflowError("Give the program and its arguments after --, for example: trust --command -- <program> <args>.")
        selection.append((None, join_command(list(command)), []))
    else:
        checks = [c for c in cfg.get("checks", []) if "command" in c and not c.get("builtin")]
        if check is not None:
            checks = [c for c in checks if c["id"] == check]
            if not checks:
                raise WorkflowError(f"There is no command-bearing check '{check}' to review.")
            if args and not checks[0].get("accepts_args"):
                raise WorkflowError(f"Check '{check}' does not take extra arguments.")
        elif args:
            raise WorkflowError("Arguments after -- need --check <id> or --command.")
        for configured in checks:
            selection.append((configured["id"], configured["command"], list(args) if check is not None else []))
    items: List[Dict[str, Any]] = []
    for check_id, text, extra in selection:
        item: Dict[str, Any] = {"check": check_id, "effective": None, "problem": None, "state": "invalid"}
        problem = command_problem(text, extra=extra, repo=root)
        if problem:
            item["problem"] = problem
        else:
            try:
                effective = trust_core.effective_command(root, text, extra)
            except trust_core.UntrustedCommand as exc:
                item["problem"] = str(exc)
            else:
                item["effective"] = effective
                item["state"] = trust_core.trust_state(effective, check_id, entries)
        items.append(item)
    return items


def _challenge(root: Path, commands: Sequence[trust_core.EffectiveCommand]) -> str:
    key = Workspace.capture(root).generation + trust_core.review_fingerprint(commands)
    return hashlib.sha256(key.encode()).hexdigest()[:trust_core.FINGERPRINT_LENGTH]


def trust_review(*, repo: PathLike, check: Optional[str] = None, args: Sequence[str] = (),
                 command: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    """Read-only review of the effective commands the owner would confirm. Returns `items` (check, state,
    redacted `command`, `executable`, `interpretation`, `legacy` text, short `identity`, `problem`), the
    `fingerprint` of the pending ones (None when nothing is pending) and `confirm` (the complete confirmation form
    with every option before `--`)."""
    root = _root(repo)
    items = _trust_items(root, check, args, command)
    pending = [i["effective"] for i in items if i["effective"] is not None and i["state"] != "confirmed"]
    fingerprint = _challenge(root, pending) if pending else None
    shown: List[Dict[str, Any]] = []
    for item in items:
        effective = item["effective"]
        row: Dict[str, Any] = {"check": item["check"], "state": item["state"], "problem": item["problem"],
                               "command": None, "executable": None, "identity": None, "interpretation": None,
                               "legacy": None}
        if effective is not None:
            row.update(command=effective.display(), executable=effective.executable, identity=effective.identity[:12],
                       interpretation=effective.interpretation,
                       legacy=redact(join_command(list(effective.legacy_tokens), True)) if effective.legacy_tokens else None)
        shown.append(row)
    confirm = None
    if fingerprint:
        reinterpreted = any(p.interpretation == "reinterpreted" for p in pending)
        options = (f"--confirm {fingerprint} --evidence \"<the owner's exact words>\""
                   + (" --accept-reinterpretation" if reinterpreted else ""))
        confirm = trust_core.review_invocation(check=check if command is None else None, args=args,
                                               supplemental=command or (), options=options)
        if command is None and check is None:
            confirm = "workflow.py trust " + options
    return {"items": shown, "fingerprint": fingerprint, "confirm": confirm,
            "pending": len(pending)}


def trust_confirm(*, repo: PathLike, fingerprint: str, evidence: str, channel: str, agent: str,
                  check: Optional[str] = None, args: Sequence[str] = (), command: Optional[Sequence[str]] = None,
                  accept_reinterpretation: bool = False) -> Dict[str, Any]:
    """Record the owner's confirmation of exactly the reviewed pending commands. Refused, with nothing written, unless
    the fingerprint still matches a fresh review, the owner's words are present and a reinterpreted command was
    explicitly accepted. Channel A0 is agent-recorded words, A1 a local interactive confirmation; neither proves
    who typed them."""
    _check_agent(agent)
    if channel not in ("A0", "A1"):
        raise WorkflowError("The confirmation channel must be A0 or A1.")
    words = (evidence or "").strip()
    if not words:
        raise WorkflowError("Confirming a command needs the owner's own words (--evidence) or --interactive.")
    if len(words) > TRUST_EVIDENCE_LIMIT:
        raise WorkflowError(f"The owner's words may be at most {TRUST_EVIDENCE_LIMIT} characters.")
    root = _root(repo)
    items = _trust_items(root, check, args, command)
    chosen = [i for i in items if i["effective"] is not None and i["state"] != "confirmed"]
    explicit = check is not None or command is not None
    if explicit and any(i["effective"] is None for i in items):
        raise WorkflowError("That command cannot be confirmed: " + str(items[0]["problem"]))
    if not chosen:
        raise WorkflowError("Nothing is pending: every reviewed command is already confirmed or cannot be confirmed.")
    expected = _challenge(root, [i["effective"] for i in chosen])
    if fingerprint != expected:
        raise WorkflowError("The confirmation fingerprint does not match a fresh review (the configuration, the "
                            "program or the arguments changed). Review again and confirm what it prints. Nothing was "
                            "written.")
    if any(i["effective"].interpretation == "reinterpreted" for i in chosen) and not accept_reinterpretation:
        raise WorkflowError("A command's meaning on Windows changed with the new quoting rules; the review shows both "
                            "readings. Confirm with --accept-reinterpretation only after the owner has read them. "
                            "Nothing was written.")
    stamp = now_iso()
    redacted_words = redact(words)

    def add(entries: Dict[str, Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
        if _challenge(root, [i["effective"] for i in chosen]) != fingerprint:
            raise WorkflowError("The checkout changed after review.")
        for item in chosen:
            effective = item["effective"]
            entry = entries.get(effective.identity) or {
                "command": effective.display(), "executable": effective.executable, "checks": [], "at": stamp,
                "channel": channel, "agent": agent, "evidence": redacted_words}
            if item["check"] and item["check"] not in entry["checks"]:
                entry["checks"] = sorted([*entry["checks"], item["check"]])
            entries[effective.identity] = entry
        return entries

    try:
        trust_store.update_entries(root, add)
    except trust_store.TrustStoreError as exc:
        raise WorkflowError(str(exc)) from None
    return {"confirmed": [i["effective"].identity[:12] for i in chosen], "channel": channel}


def trust_revoke(*, repo: PathLike, selector: str, agent: str) -> Dict[str, Any]:
    """Remove the confirmations that belong to a check id or start with an identity prefix. It only removes capability."""
    _check_agent(agent)
    selector = (selector or "").strip()
    if not selector:
        raise WorkflowError("Name a check id or an identity prefix to revoke.")
    root = _root(repo)
    removed: List[str] = []

    def drop(entries: Dict[str, Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
        for identity, entry in list(entries.items()):
            if selector in entry.get("checks", []) or (len(selector) >= 8 and identity.startswith(selector.lower())):
                removed.append(identity[:12])
                del entries[identity]
        return entries

    try:
        trust_store.update_entries(root, drop)
    except trust_store.TrustStoreError as exc:
        raise WorkflowError(str(exc)) from None
    if not removed:
        raise WorkflowError(f"No confirmation matches '{redact(selector)}'.")
    return {"revoked": removed}


@read_only
def timeout_advice_for(*, repo: PathLike, check: str) -> Optional[Dict[str, Any]]:
    """The timeout advisory for a configured command check (or None), before it runs; nothing is written."""
    root = _root(repo)
    chosen = next((c for c in load_config(root).get("checks", []) if c["id"] == check), None)
    if chosen is None or "command" not in chosen or chosen.get("builtin"):
        return None
    return timeout_advice(root, check, scope_core.command_digest(chosen), int(chosen.get("timeout_s", 1800)))


@read_only
def check_records(*, repo: PathLike, task: Optional[str] = None) -> Dict[str, Any]:
    """Consistency check of the records (nothing is written). Returns `ok`, `errors`, `warnings`."""
    root = _root(repo)
    cfg = load_config(root)
    errors: List[str] = []
    warnings: List[str] = []
    for name in ("config.json", "PROJECT.md"):
        path = records_dir(root) / name
        if path.exists():
            errors += [f"{name}:{line} looks like it contains a {kind}." for kind, line in find_secrets(read_text(path))]
    template_path(root, cfg)
    load_rules(root, cfg)
    for configured in cfg.get("checks", []):
        problem = definition_problem(configured, root)
        if problem:
            errors.append(f"config.json: check '{configured.get('id')}': {problem}")
    slugs = [task] if task else list_tasks(root)
    channels: List[str] = []
    for slug in slugs:
        state = load_state(root, slug)
        for doc, record in state["approvals"].items():
            if record:
                problem = approval_metadata_problem(record, doc)
                if problem:
                    errors.append(f"{slug}: {problem}")
                elif task:
                    channel = record.get("channel", "A0")
                    label = "A1 interactive CLI, unverified operator" if channel == "A1" else "A0 agent-recorded"
                    channels.append(f"{doc}: {label}")
        task_errors, task_warnings = validate_task(root, cfg, state)
        if state["status"] != "closed" and STAGES.index(state["stage"]) >= STAGES.index("TESTING"):
            rows = check_freshness(root, state, cfg, read_fingerprint(root))
            fresh_ids = [c["id"] for c, _, f in rows if f == "fresh"]
            path = task_dir(root, slug) / "verification.md"
            if path.exists():
                if state["stage"] == "TESTING":
                    task_warnings += proxy_warnings(parse_matrix(root, slug)[0])
                task_warnings += table_problems(state, fresh_ids, read_text(path), [c["id"] for c, _, _ in rows])
        errors += [f"{slug}: {e}" for e in task_errors]
        warnings += [f"{slug}: {w}" for w in task_warnings]
    if (root / ".ai-dev-workflow" / "engineering").is_dir():
        # Project-level references: dangling IDs, dangling spec citations, unreadable families.
        try:
            errors += engineering_trace.problems(EngineeringStore.for_workspace(root))
        except (WorkflowError, OSError, UnicodeError):
            errors.append("engineering: records cannot be read; reference check incomplete.")
    return {"ok": not errors, "errors": errors, "warnings": warnings, "approval_channels": channels}


@read_only
def outcome(*, repo: PathLike, task: str) -> Dict[str, Any]:
    """Highest final status the evidence allows (nothing is written). Returns `max`, `blocked`, `allowed`,
    `reasons` and the other keys of `compute_outcome`."""
    root, cfg, state = _task(repo, task)
    return compute_outcome(root, state, cfg)


def close(*, repo: PathLike, task: str, agent: str) -> Dict[str, Any]:
    return _close_with_metrics(repo=repo, task=task, agent=agent)[0]


@_locked_task_change(active=True)
def _close_with_metrics(*, repo: PathLike, task: str, agent: str):
    """Close the task with the status written in report.md, if the evidence allows it. Returns `task`, `outcome`."""
    _check_agent(agent)
    root, cfg, state = _task(repo, task)
    if state["status"] == "closed":
        raise WorkflowError("The task is already closed.")
    if state["stage"] != "FINAL_REPORT":
        raise WorkflowError(f"Close the task from FINAL_REPORT (current stage {state['stage']}).")
    if state.get("evidence_pending"):
        raise WorkflowError(ev.PENDING)
    if state.get("evidence_revision"):
        problem = ev.record_problem(root, state)
        if problem:
            raise WorkflowError(problem)
    with read_only_evaluation():
        snapshot = read_snapshot(root)
        decision = Decision.collect(root, cfg, state, snapshot)
        claimed = _evaluate_close(root, cfg, state)
        _write_consumption(root, cfg, state, "close", snapshot)
    with locked_records(root, ("engineering/store",)):
        decision.validate()
        state["status"] = "closed"
        state["outcome"] = claimed
        state["closed_at"] = now_iso()
        add_history(state, "closed", agent, outcome=claimed)
        save_state(root, state)
    clear_active(root, state["id"])
    return {"task": state["id"], "outcome": claimed}, metrics_lines(state)


def _evaluate_close(root, cfg, state):
    if not report_is_current(root, state, cfg):
        raise WorkflowError(report_change_text(root, state, cfg) + " Re-enter FINAL_REPORT through the existing workflow.")
    report = parse_report(root, state["id"])
    if report["problems"]:
        raise WorkflowError("report.md is not complete:\n" + bullet_list(report["problems"]))
    result = compute_outcome(root, state, cfg)
    claimed = report["status"]
    if claimed not in result["allowed"]:
        raise WorkflowError(f"report.md says '{claimed}', but the evidence allows at most '{result['max']}'"
                            + (" (or Blocked)" if result["blocked"] else "") + ":\n" + bullet_list(result["reasons"]))
    return claimed
