"""Approvals, check freshness and stage transitions."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from aidw.constants import FEATURE_GATES, FEATURE_MODE, STAGES
from aidw.core import evidence as ev
from aidw.core import minimum_depth
from aidw.core import staleness
from aidw.core.command import command_problem
from aidw.core.approval_trust import signed_review, signed_snapshot
from aidw.core.depth_policy import problems as depth_problems
from aidw.core.spec import plan_check, spec_check, spec_rules_and_template, verification_items
from aidw.errors import WorkflowError
from aidw.infra.gitutil import code_fingerprint
from aidw.infra.text import bullet_list, read_text, sha256_file, short
from aidw.records.approval_receipts import has_signed_claim
from aidw.records.markdown import Doc
from aidw.records.parsers import parse_audit, parse_dependencies, parse_matrix
from aidw.store.config import task_dir
from aidw.store.state import add_history


def approval_status(repo: Path, state: Dict[str, Any], doc_name: str) -> Tuple[bool, str]:
    if doc_name == "plan" and state.get("evidence_pending"):
        return False, ev.PENDING
    record = state["approvals"].get(doc_name)
    if not record:
        return False, f"The {doc_name} has not been approved."
    issue, signed_content = signed_review(repo, state, doc_name)
    if issue:
        return False, issue
    if signed_content is None:
        tdir = task_dir(repo, state["id"])
        snapshot = tdir / record["snapshot"]
        if not snapshot.exists():
            return False, f"The approved {doc_name} snapshot {record['snapshot']} is missing."
        if sha256_file(snapshot) != record["sha256"]:
            return False, f"The approved {doc_name} snapshot {record['snapshot']} was modified."
        current = tdir / f"{doc_name}.md"
        if not current.exists() or sha256_file(current) != record["sha256"]:
            return False, (f"{doc_name}.md changed after v{record['version']} was approved; the change needs the "
                           "user's renewed approval.")
    if state["status"] != "closed":
        # F5.3.1/F5.3.2: an approved spec or plan of an active task depends on its bound requirement baseline and
        # cited decisions; closed tasks and their history are never re-evaluated.
        problem = (staleness.spec_problem(repo, state, record) if doc_name == "spec" else
                   staleness.plan_problem(repo, state, record, signed_content if signed_content is not None
                                          else read_text(snapshot)))
        if problem:
            return False, problem
    if doc_name == "plan":
        spec_record = state["approvals"].get("spec")
        if not spec_record or record.get("spec_sha256") != spec_record.get("sha256"):
            return False, "The plan approval belongs to an older spec version; the plan needs renewed approval."
        ok, message = approval_status(repo, state, "spec")
        if not ok:
            return False, message
    if doc_name == "plan" and state["status"] != "closed":
        problem = ev.pair_problem(repo, state)
        if problem:
            return False, problem
    minimum_issues = minimum_depth.guard(minimum_depth.inspect(repo, state), state.get("depth", {}).get("resolved"))
    if minimum_issues:
        return False, " ".join(minimum_issues)
    missing_depth = depth_problems(repo, state, doc_name, content=signed_content)
    if missing_depth:
        return False, " ".join(missing_depth) + " Revise the artifact and renew approval."
    return True, f"v{record['version']} approved ({short(record['sha256'])})"


def approved_doc(repo: Path, state: Dict[str, Any], doc_name: str) -> Optional[Doc]:
    record = state["approvals"].get(doc_name)
    if not record:
        return None
    if has_signed_claim(record):
        # Evidence still uses artifact hashes. Signature/enrollment changes cannot change its expected items.
        try:
            return Doc(signed_snapshot(repo, state["id"], doc_name, record))
        except WorkflowError:
            return None
    path = task_dir(repo, state["id"]) / record["snapshot"]
    return Doc(read_text(path)) if path.exists() else None


def plan_steps(repo: Path, state: Dict[str, Any]) -> List[str]:
    doc = approved_doc(repo, state, "plan")
    return [ident for ident, _, _, _ in doc.items.get("S", [])] if doc else []


def current_steps(repo: Path, state: Dict[str, Any]) -> Dict[str, Any]:
    if state["status"] == "closed":
        return state["progress"]
    if ev.pair_problem(repo, state):
        return {}
    return {step: entry for step, entry in state["progress"].items()
            if entry.get("generation") == ev.generation(state)}


def _latest_results(state: Dict[str, Any], *, full_only: bool) -> Dict[str, Dict[str, Any]]:
    latest: Dict[str, Dict[str, Any]] = {}
    for entry in state.get("checks", []):
        if entry.get("kind", "result") == "result" and not (full_only and entry.get("supplemental")):
            latest[entry["id"]] = entry
    return latest


def latest_results(state: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    return _latest_results(state, full_only=False)


def check_freshness(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any],
                    fingerprint: Optional[str] = None) -> List[Tuple[Dict[str, Any], Optional[Dict[str, Any]], str]]:
    """(check, latest result, state) for each required check; state is fresh, stale, missing or invalid (the current
    command definition cannot run as written, so no stored result counts). An optional check is listed only when it
    has a result that is no longer current or whose definition is invalid, because acceptance rows may rest on it."""
    fingerprint = fingerprint or code_fingerprint(repo)
    latest = _latest_results(state, full_only=state["status"] != "closed")
    rows: List[Tuple[Dict[str, Any], Optional[Dict[str, Any]], str]] = []
    for check in cfg.get("checks", []):
        if state["status"] != "closed" and definition_problem(check, repo) and (check.get("required") or latest.get(check["id"])):
            rows.append((check, latest.get(check["id"]), "invalid"))
            continue
        if not check.get("required"):
            outdated = _outdated_optional(repo, state, cfg, check, fingerprint)
            if outdated:
                rows.append((check, outdated, "stale"))
            continue
        result = latest.get(check["id"])
        if not result:
            rows.append((check, None, "missing"))
        elif result.get("fingerprint") != fingerprint or not _matching_check(repo, state, cfg, check, result):
            rows.append((check, result, "stale"))
        else:
            rows.append((check, _later_failure(state, result, fingerprint), "fresh"))
    return rows



def definition_problem(check: Dict[str, Any], repo: Optional[Path] = None) -> Optional[str]:
    """Why the configured command of a check cannot run as written, or None (built-in checks have no command)."""
    if check.get("builtin") or "command" not in check:
        return None
    return command_problem(check["command"], repo=repo)


def freshness_problem(check: Dict[str, Any], freshness: str) -> str:
    if freshness == "invalid":
        return f"{check_label(check)} has an invalid command definition: {definition_problem(check)} Rewrite it and run it again."
    return f"{check_label(check)} is {freshness}; run it on the current code."


CHECK_TOKEN_RE = re.compile(r"(?<![\w:-])check:([A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?)")


def check_references(evidence: str) -> Tuple[List[str], int]:
    """(valid check ids, malformed token count) in an evidence cell. Only the explicit `check:<id>` token counts."""
    ids = CHECK_TOKEN_RE.findall(evidence)
    tokens = len(re.findall(r"(?<![\w:-])check:", evidence))
    return ids, tokens - len(ids)


def reference_problems(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any],
                       rows: Dict[str, Dict[str, str]]) -> Tuple[List[str], List[str], List[str]]:
    """(problems, validated row ids, unvalidated Passed row ids). A Passed row that cites `check:<id>` must cite a
    configured required check whose current full-invocation result passed. Mechanical only: it does not judge whether
    the check covers the criterion."""
    problems: List[str] = []
    validated: List[str] = []
    unvalidated: List[str] = []
    if state.get("status") == "closed":
        return problems, validated, unvalidated
    fresh = {c["id"]: (result, freshness) for c, result, freshness in check_freshness(repo, state, cfg)}
    configured = {c["id"]: c for c in cfg.get("checks", [])}
    for item, row in rows.items():
        if row["status"] != "Passed":
            continue
        ids, malformed = check_references(row["evidence"])
        if malformed:
            problems.append(f"{item}: a 'check:' reference must be check:<id> with an id such as check:unit.")
        if not ids and not malformed:
            unvalidated.append(item)
            continue
        ok = not malformed
        for cid in dict.fromkeys(ids):
            check = configured.get(cid)
            if check is None:
                problems.append(f"{item}: check:{cid} is not a configured check.")
            elif not check.get("required"):
                problems.append(f"{item}: check:{cid} is optional and cannot establish a mandatory criterion.")
            elif cid not in fresh or fresh[cid][1] != "fresh":
                state_name = fresh[cid][1] if cid in fresh else "missing"
                problems.append(f"{item}: check:{cid} is {state_name}; it must have a current passing result.")
            elif (fresh[cid][0] or {}).get("status") != "passed":
                status = (fresh[cid][0] or {}).get("status")
                problems.append(f"{item}: check:{cid} has status {status}, not passed, on the current code.")
            else:
                continue
            ok = False
        if ok:
            validated.append(item)
    return problems, validated, unvalidated


def _outdated_optional(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any], check: Dict[str, Any],
                       fingerprint: str) -> Optional[Dict[str, Any]]:
    if state["status"] == "closed" or not ev.generation(state):
        return None
    # As for required checks, a run with extra arguments does not refresh an outdated full run.
    full = _latest_results(state, full_only=True).get(check["id"])
    result = full or latest_results(state).get(check["id"])
    if not result:
        return None
    if full:
        current = full.get("fingerprint") == fingerprint and _matching_check(repo, state, cfg, check, full)
    else:  # only partial runs exist: their arguments are their own, so compare everything but the invocation
        try:
            definition = ev.check_input_identity(repo, cfg, check)
        except WorkflowError:
            return result
        current = (result.get("generation") == ev.generation(state) and result.get("fingerprint") == fingerprint and
                   result.get("definition") == definition)
    return None if current else result


def check_label(check: Dict[str, Any]) -> str:
    return f"{'Required check' if check.get('required') else 'Check'} '{check['id']}'"


def _later_failure(state: Dict[str, Any], full: Dict[str, Any], fingerprint: str) -> Dict[str, Any]:
    """A run with extra arguments cannot satisfy a required check, but its failure on the same code still counts."""
    if state["status"] == "closed":
        return full
    for entry in reversed(state.get("checks", [])):
        if entry is full:
            break
        if (entry["id"] == full["id"] and entry.get("supplemental") and entry.get("status") == "failed" and
                entry.get("fingerprint") == fingerprint and entry.get("generation") == ev.generation(state)):
            return entry
    return full


def _matching_check(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any],
                    check: Dict[str, Any], result: Dict[str, Any]) -> bool:
    if state["status"] == "closed":
        return True
    if not ev.generation(state) or result.get("generation") != ev.generation(state) or ev.pair_problem(repo, state):
        return False
    try:
        definition = ev.check_input_identity(repo, cfg, check,
                                             lenient=result.get("status") in ("blocked", "not-applicable"))
    except WorkflowError:
        return False
    return (result.get("definition") == definition and
            result.get("invocation") == ev.invocation_identity(state, check, definition, ()))


def _acceptance_identity(repo: Path, cfg: Dict[str, Any], check: Dict[str, Any]) -> str:
    try:
        return ev.check_input_identity(repo, cfg, check, lenient=True)
    except WorkflowError:
        if check.get("required"):
            raise
        return ev.digest(check)  # an optional check with an invalid input list must not stop the task


def matrix_context(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any]) -> str:
    """What the acceptance rows were written against: approvals, code and verification inputs. Run history such as
    decisions or an analyzer baseline stales check results, not the rows."""
    definitions = [[check["id"], _acceptance_identity(repo, cfg, check)] for check in cfg.get("checks", [])]
    return ev.digest([ev.generation(state), ev.approval_pair(state), code_fingerprint(repo),
                      ev.check_input_identity(repo, cfg, {}, lenient=True), definitions])


def audit_context(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any]) -> str:
    fingerprint = code_fingerprint(repo)
    checks = check_freshness(repo, state, cfg, fingerprint)
    relevant = [(c["id"], freshness, [r.get(k) for k in
                 ("definition", "invocation", "status", "counts", "reason")] if r else None)
                for c, r, freshness in checks]
    return ev.digest([matrix_context(repo, state, cfg), parse_matrix(repo, state["id"]), relevant])


def audit_is_current(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any]) -> bool:
    return state["status"] == "closed" or state.get("audit_context") == audit_context(repo, state, cfg)


def report_context(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any]) -> str:
    return ev.digest([audit_context(repo, state, cfg), sha256_file(task_dir(repo, state["id"]) / "audit.md")])

def expected_items(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any]) -> List[str]:
    doc = approved_doc(repo, state, "spec")
    if doc is None:
        return []
    tpl, rules, _, _ = spec_rules_and_template(repo, cfg)
    return [ident for ident, _ in verification_items(doc, rules, tpl)]


def _discovery(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any]) -> List[str]:
    problems: List[str] = []
    discovery = state.get("discovery") or {}
    if not discovery.get("inspected"):
        problems.append("Record the files you inspected: `discover <task> --inspected <paths>`.")
    if not (discovery.get("summary") or "").strip():
        problems.append("Record the discovery summary (goal, scope, exclusions, affected areas): "
                        "`discover <task> --summary \"…\"`.")
    return problems


def _dependencies(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any]) -> List[str]:
    slug = state["id"]
    problems: List[str] = []
    deps = parse_dependencies(repo, slug)
    if not deps["classified"]:
        problems.append("Classify dependencies in dependencies.md, or write "
                        "'No dependencies identified — <reason>'.")
    problems += deps["problems"]
    return problems


def _spec_review(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any]) -> List[str]:
    problems: List[str] = []
    spec_result = spec_check(repo, state, cfg)
    problems += [f"[{p['rule']}] {p['message']}" for p in spec_result["mandatory"]]
    problems += [f"[flag] {f['message']}" for f in spec_result["flags"]]
    pending = [k for k, v in spec_result["judgment"].items() if v["status"] != "pass"]
    if pending:
        problems.append(f"Review not recorded for this spec version: {', '.join(pending)} (`review <task> --pass …`).")
    return problems


def _approve_spec_only(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any]) -> List[str]:
    problems: List[str] = []
    problems.append("PLANNING starts only through `approve <task> spec`, after the user's explicit approval.")
    return problems


def _plan_review(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any]) -> List[str]:
    problems: List[str] = []
    ok, message = approval_status(repo, state, "spec")
    if not ok:
        problems.append(message)
    problems += [f"[{p['rule']}] {p['message']}" for p in plan_check(repo, state)["mandatory"]]
    return problems


def _approve_plan_only(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any]) -> List[str]:
    problems: List[str] = []
    problems.append("IMPLEMENTATION starts only through `approve <task> plan`, after the user's explicit approval.")
    return problems


def _implemented(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any]) -> List[str]:
    problems: List[str] = []
    for doc_name in ("spec", "plan"):
        ok, message = approval_status(repo, state, doc_name)
        if not ok:
            problems.append(message)
    progress = current_steps(repo, state)
    undone = [s for s in plan_steps(repo, state) if progress.get(s, {}).get("status") != "done"]
    if undone:
        problems.append(f"Plan steps not marked done: {', '.join(undone)} (`step <task> <S#> done`).")
    return problems


def _verified(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any]) -> List[str]:
    slug = state["id"]
    problems: List[str] = []
    fingerprint = code_fingerprint(repo)
    for check, result, freshness in check_freshness(repo, state, cfg, fingerprint):
        if freshness != "fresh":
            problems.append(freshness_problem(check, freshness))
        elif result and result["status"] == "failed":
            problems.append(f"Required check '{check['id']}' failed; move to FIXING.")
    rows, matrix_problems = parse_matrix(repo, slug)
    problems += matrix_problems
    problems += reference_problems(repo, state, cfg, rows)[0]
    missing = [i for i in expected_items(repo, state, cfg) if i not in rows]
    if missing:
        problems.append(f"No verification result for: {', '.join(missing)}.")
    failed = [i for i, row in rows.items() if row["status"] == "Failed"]
    if failed:
        problems.append(f"Failed items: {', '.join(failed)}; move to FIXING, or report the task as Partially Completed.")
    return problems


def _audited(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any]) -> List[str]:
    slug = state["id"]
    problems: List[str] = []
    audit = parse_audit(repo, slug)
    problems += audit["problems"]
    if audit["open"]:
        problems.append(f"Findings still Open: {', '.join(audit['open'])}. Fix them (FIXING), or record the "
                        "user's acceptance, or defer Minor ones.")
    return problems


_ENTRY_CHECKS = {
    "discovery": _discovery,
    "dependencies": _dependencies,
    "spec_review": _spec_review,
    "approve_spec_only": _approve_spec_only,
    "plan_review": _plan_review,
    "approve_plan_only": _approve_plan_only,
    "implemented": _implemented,
    "verified": _verified,
    "audited": _audited,
}


def forward_problems(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any], target: str) -> List[str]:
    if state.get("mode", FEATURE_MODE) != FEATURE_MODE:
        return ["Unknown workflow mode."]
    rule = FEATURE_GATES[target][1] if target in FEATURE_GATES else None
    problems = _ENTRY_CHECKS[rule](repo, state, cfg) if rule else []
    if target in ("SPEC_APPROVAL", "PLAN_APPROVAL"):
        problems += minimum_depth.guard(minimum_depth.inspect(repo, state), state.get("depth", {}).get("resolved"))
        problems += depth_problems(repo, state, "spec" if target == "SPEC_APPROVAL" else "plan")
    return problems + _revision_gate_problems(repo, state, cfg, target)


def _revision_gate_problems(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any], target: str) -> List[str]:
    if target == "AUDIT":
        problems = _implemented(repo, state, cfg)
        if state.get("matrix_context") != matrix_context(repo, state, cfg):
            problems.append("Acceptance evidence inputs changed. Move through FIXING and re-enter TESTING.")
        return problems
    if target == "FINAL_REPORT":
        audit = parse_audit(repo, state["id"])
        problems = _implemented(repo, state, cfg) + _verified(repo, state, cfg)
        if state.get("matrix_context") != matrix_context(repo, state, cfg):
            problems.append("Acceptance evidence inputs changed. Move through FIXING and re-enter TESTING.")
        problems += ev.finding_problems(state, audit["findings"])
        if not audit_is_current(repo, state, cfg):
            problems.append("Audit evidence changed since review started. Return to TESTING, then re-enter AUDIT.")
        return problems
    return []


def transition(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any], target: str, reason: Optional[str], agent: str) -> None:
    current = state["stage"]
    if state["status"] == "closed":
        raise WorkflowError("The task is closed.")
    if state.get("evidence_pending"):
        raise WorkflowError(ev.PENDING)
    if state.get("mode", FEATURE_MODE) != FEATURE_MODE:
        raise WorkflowError("Unknown workflow mode.")
    if target not in STAGES:
        raise WorkflowError(f"Unknown stage {target}. Stages: {', '.join(STAGES)}.")
    ci, ti = STAGES.index(current), STAGES.index(target)
    if ti > ci and state.get("evidence_revision"):
        problem = ev.record_problem(repo, state)
        if problem:
            raise WorkflowError(problem)
    if ti == ci:
        raise WorkflowError(f"The task is already in {target}.")
    early_report = target == "FINAL_REPORT" and current != "AUDIT"
    if ti < ci:
        if not reason:
            raise WorkflowError("Moving back to an earlier stage needs --reason.")
    elif early_report:
        if not reason:
            raise WorkflowError("Going to FINAL_REPORT before the audit is finished needs --reason "
                                "(the report will be Partially Completed or Blocked).")
    else:
        allowed = FEATURE_GATES[current][0]
        if target not in allowed:
            raise WorkflowError(f"From {current} the next stage is {' or '.join(allowed)}.")
        if target == "FIXING" and not reason:
            raise WorkflowError("Say what needs fixing with --reason.")
        problems = forward_problems(repo, state, cfg, target)
        if problems:
            raise WorkflowError(f"Cannot move to {target}:\n{bullet_list(problems)}")
    add_history(state, "stage", agent, **{"from": current, "to": target, "reason": reason})
    state.pop("approval_intent", None)
    state["stage"] = target
