"""Approvals, check freshness and stage transitions."""
from __future__ import annotations

import copy
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from aidw.constants import FEATURE_GATES, FEATURE_MODE, STAGES
from aidw.core import evidence as ev
from aidw.core import rows as rows_core
from aidw.core import scope as scope_core
from aidw.core.environment_observe import observe_environment
from aidw.core import minimum_depth
from aidw.core import staleness
from aidw.core.command import command_problem
from aidw.core.depth_policy import problems as depth_problems
from aidw.core.spec import condition_count_problems, plan_check, spec_check, spec_rules_and_template, verification_items
from aidw.errors import WorkflowError
from aidw.infra.evalmemo import memoized
from aidw.infra.gitutil import baseline_with_changes, paths_changed_since, read_fingerprint, read_snapshot, snapshot_fingerprint
from aidw.adapters.safe_manifest import read_manifest
from aidw.infra.text import bullet_list, read_text, sha256_file, short, sha256_text
from aidw.records.markdown import Doc
from aidw.records.parsers import audit_semantic_hash, parse_audit, parse_dependencies, parse_matrix
from aidw.store.config import task_dir
from aidw.store.state import add_history


def approval_metadata_problem(record: Any, doc_name: str) -> Optional[str]:
    if not isinstance(record, dict) or doc_name not in ("spec", "plan"):
        return "Invalid approval record."
    version = record.get("version")
    digest = record.get("sha256")
    if (type(version) is not int or version < 1 or not isinstance(digest, str)
            or not re.fullmatch(r"[0-9a-f]{64}", digest)
            or record.get("snapshot") != f"approved/{doc_name}.v{version}.md"):
        return "Invalid approval snapshot metadata."
    channel = record.get("channel", "A0")
    if channel not in ("A0", "A1") or (channel == "A1" and record.get("approved_by") != "unverified operator"):
        return "Invalid approval channel metadata."
    return None


def _approval_artifact(repo: Path, slug: str, filename: str) -> Optional[str]:
    path = task_dir(repo, slug) / filename
    return read_manifest(repo, path.relative_to(repo).as_posix(), 2 * 1024 * 1024, errors="strict")


def approval_status(repo: Path, state: Dict[str, Any], doc_name: str) -> Tuple[bool, str]:
    if doc_name == "plan" and state.get("evidence_pending"):
        return False, ev.PENDING
    record = state["approvals"].get(doc_name)
    if not record:
        return False, f"The {doc_name} has not been approved."
    invalid = approval_metadata_problem(record, doc_name)
    if invalid:
        return False, invalid
    snapshot = _approval_artifact(repo, state["id"], record["snapshot"])
    if snapshot is None:
        return False, f"The approved {doc_name} snapshot {record['snapshot']} is missing or unreadable."
    if sha256_text(snapshot) != record["sha256"]:
        return False, f"The approved {doc_name} snapshot {record['snapshot']} was modified."
    current = _approval_artifact(repo, state["id"], f"{doc_name}.md")
    if current is None or sha256_text(current) != record["sha256"]:
        return False, (f"{doc_name}.md changed after v{record['version']} was approved; the change needs the "
                       "user's renewed approval.")
    if state["status"] != "closed":
        # F5.3.1/F5.3.2: an approved spec or plan of an active task depends on its bound requirement baseline and
        # cited decisions; closed tasks and their history are never re-evaluated.
        problem = (staleness.spec_problem(repo, state, record) if doc_name == "spec" else
                   staleness.plan_problem(repo, state, record, snapshot))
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
    missing_depth = depth_problems(repo, state, doc_name, content=current)
    if missing_depth:
        return False, " ".join(missing_depth) + " Revise the artifact and renew approval."
    return True, f"v{record['version']} approved ({short(record['sha256'])})"


def approved_doc(repo: Path, state: Dict[str, Any], doc_name: str) -> Optional[Doc]:
    record = state["approvals"].get(doc_name)
    if not record or approval_metadata_problem(record, doc_name):
        return None
    content = _approval_artifact(repo, state["id"], record["snapshot"])
    return Doc(content) if content is not None and sha256_text(content) == record["sha256"] else None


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


NOT_ESTABLISHED = "not-established"
SCOPE_APPROVALS = "scope_approvals"
MAX_CAPTURE = 200
MAX_PATHS = 20


def approved_declaration(cfg: Dict[str, Any], check: Dict[str, Any]) -> Tuple[Optional[Dict[str, List[str]]], Optional[str]]:
    """(declaration, None) when the check carries a valid declaration with a matching owner approval record, else
    (None, why it is not used). A hand-edited declaration without its record is ignored (FR-10)."""
    if not scope_core.has_declaration(check) or not check.get("required"):
        return None, None
    problems = scope_core.validate_declaration(check)
    if problems:
        return None, "the declaration is not valid: " + problems[0]
    declaration = scope_core.declaration_of(check)
    record = ((cfg.get("setup") or {}).get(SCOPE_APPROVALS) or {}).get(check["id"])
    if not record_matches(record, check["id"], declaration):
        return None, "the declaration has no matching owner approval record"
    assert isinstance(record, dict)  # record_matches proved it
    bound = record.get("command_digest")
    if not command_binding_holds(bound, check):
        if bound is None:
            return None, ("the approval record predates command binding (a legacy record, never converted); re-approve it "
                          "with `init --update --depends-on ...` and the owner's words")
        return None, ("the check command changed after the scope was approved; re-approve the declaration with "
                      "`init --update --depends-on ...` and the owner's words")
    return declaration, None


def record_matches(record: Any, check_id: str, declaration: Dict[str, List[str]]) -> bool:
    """An approval record exists and carries the digest of exactly this declaration (FR-10, AC-18, record match)."""
    return isinstance(record, dict) and record.get("digest") == scope_core.declaration_digest(check_id, declaration)


def command_binding_holds(bound: Any, check: Dict[str, Any]) -> bool:
    """The approval is honored only for the command it was recorded under (corrections FR-3, F-13). A record with no
    binding is legacy and is never honored. Command trust is not consulted here."""
    return isinstance(bound, str) and bound == scope_core.command_digest(check)


def current_scope(repo: Path, cfg: Dict[str, Any], check: Dict[str, Any], snapshot: Optional[Dict[str, str]],
                  fingerprint: str, environment: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """The scope a result of `check` must have been recorded under now: whole-repository unless an approved,
    valid declaration matches files; `environment` is the current F2.5.1 record when a listed tool needs it.
    Inside one read-only evaluation the same scope is computed once per check, declaration, approval record, code
    fingerprint and environment record, and every caller gets its own copy (corrections FR-1)."""
    record = ((cfg.get("setup") or {}).get(SCOPE_APPROVALS) or {}).get(check.get("id"))
    key = (str(repo), scope_core.digest([check, record, fingerprint, environment]))
    return copy.deepcopy(memoized("scoped-identity", key,
                                  lambda: _current_scope(repo, cfg, check, snapshot, fingerprint, environment)))


def _current_scope(repo: Path, cfg: Dict[str, Any], check: Dict[str, Any], snapshot: Optional[Dict[str, str]],
                   fingerprint: str, environment: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    declaration, reason = approved_declaration(cfg, check)
    if declaration is None:
        return scope_core.whole_scope(fingerprint, reason)
    try:
        definition = ev.check_input_identity(repo, cfg, check, lenient=True, snapshot=snapshot)
    except WorkflowError as exc:
        return scope_core.whole_scope(fingerprint, f"the verification inputs cannot be listed: {exc}")
    values = {name: os.environ.get(name) for name in declaration["env"]}
    tools = declaration["toolchain"]
    if tools and environment is None:
        environment = memoized("checked-environment", repo, lambda: observe_environment(repo))
    missing = [name for name in tools if scope_core.tool_entry(environment, name) is None]
    result = scope_core.scoped_scope(check["id"], declaration, snapshot or {}, definition, values,
                                     tools_unavailable=missing)
    if result.get("fallback"):
        return scope_core.whole_scope(fingerprint, result["reason"])
    result["toolchain"] = list(tools)
    return result


METRICS_KEY = "metrics"


def consumption_records(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any], op: str, fingerprint: str,
                        snapshot: Optional[Dict[str, str]] = None) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """What a mutating gate operation consumed (FR-18). Returns (consumed, eliminated), each keyed by
    `<operation>:<check>:<identity>` so a repeat of the same operation on the same identity is one record. A required
    check whose latest passing result is fresh is consumed. It is also an elimination only when its result is under a
    scoped identity and was recorded at another whole-repository fingerprint than the current one, because the
    baseline engine judges exactly that result stale and would have required a rerun. Retention across a stage change
    and consumption of a result recorded at the current fingerprint are never eliminations."""
    consumed: Dict[str, Any] = {}
    eliminated: Dict[str, Any] = {}
    for check, result, freshness in freshness_with(repo, state, cfg, fingerprint, snapshot):
        if freshness != "fresh" or not check.get("required") or not result or result.get("status") != "passed":
            continue
        scope = result.get("scope") or {}
        identity = scope.get("identity") or result.get("fingerprint") or "unknown"
        key = f"{op}:{check['id']}:{identity}"
        consumed[key] = {"check": check["id"], "operation": op}
        if scope.get("mode") == scope_core.SCOPED and result.get("fingerprint") != fingerprint:
            # One elimination per scoped result and whole-repository fingerprint, however many operations consume it:
            # the baseline engine would have required one rerun, not one per operation.
            eliminated[f"{check['id']}:{identity}:{fingerprint[:16]}"] = {"check": check["id"], "reason": "scoped identity current, whole-repository fingerprint differs",
                               "duration_s": result.get("duration_s")}
    return consumed, eliminated


def metrics_lines(state: Dict[str, Any]) -> List[str]:
    """The five separately labelled values of FR-18, from what mutating operations wrote and from the recorded results.
    Pure and read-only. Measured scenario results are reported elsewhere and never mixed into these live counters."""
    metrics = state.get(METRICS_KEY) or {}
    consumed = metrics.get("consumed") or {}
    eliminated = metrics.get("eliminated") or {}
    unknown = [k for k, v in eliminated.items() if not isinstance((v or {}).get("duration_s"), (int, float))]
    saved = sum(v["duration_s"] for v in eliminated.values() if isinstance((v or {}).get("duration_s"), (int, float)))
    executed = [e for e in state.get("checks", []) if isinstance(e.get("duration_s"), (int, float)) and
                (e.get("shared_execution") or {}).get("origin", state["id"]) == state["id"]]
    unavailable = []
    if unknown:
        unavailable.append(f"duration of {len(unknown)} eliminated execution(s)")
    if not metrics and state.get("checks"):
        unavailable.append("counts before this engine kept them")
    return [f"Retained results consumed: {len(consumed)} (observed gate operations that used a retained fresh result; "
            "this is not a saving).",
            f"Eliminated executions (actual): {len(eliminated)}.",
            f"Estimated duration saved (an estimate: the check's last measured duration times the eliminations): {saved:.1f} s.",
            f"Measured execution time of runs that executed in this task: {sum(e['duration_s'] for e in executed):.1f} s "
            f"over {len(executed)} run(s).",
            "Unavailable metrics: " + (", ".join(unavailable) if unavailable else "none") + "."]


def scope_notes(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any]) -> List[str]:
    """One line per declared scope saying which case applies and why, then what is not verified (FR-8, FR-9, FR-10).
    The words never claim that environments are equal, the same or equivalent."""
    notes: List[str] = []
    declared = [c for c in cfg.get("checks", []) if scope_core.has_declaration(c)]
    if not declared or state["status"] == "closed":
        return notes
    snapshot = read_snapshot(repo)
    fingerprint = snapshot_fingerprint(snapshot)
    for check in declared:
        declaration, reason = approved_declaration(cfg, check)
        if declaration is None:
            notes.append(f"Check '{check['id']}': whole-repository scope; its declared scope is ignored "
                         f"({reason or 'it applies to required checks only'}).")
            continue
        current = current_scope(repo, cfg, check, snapshot, fingerprint)
        if current["mode"] == scope_core.WHOLE:
            notes.append(f"Check '{check['id']}': whole-repository scope; the declared scope is not used "
                         f"({current.get('reason')}).")
            continue
        record = ((cfg.get("setup") or {}).get(SCOPE_APPROVALS) or {}).get(check["id"]) or {}
        line = (f"Check '{check['id']}': scoped to {current['matched']} file(s) by the owner's declaration (A0 attestation "
                f"recorded by {record.get('agent', 'an agent')} at {record.get('at', 'an unknown time')}; not cryptographic proof)")
        if not current.get("established", True):
            line += "; environment not established (unavailable: " + ", ".join(current["unavailable"]) + ")"
        notes.append(line + ".")
    notes.append("Not verified: tool versions, environment values and ignored or external inputs outside the declarations"
                 " (a check without a toolchain list does not consult the environment).")
    return notes


def mode_compatible(recorded: Optional[Dict[str, Any]], current: Dict[str, Any]) -> bool:
    """A result recorded under one scope mode is never accepted under the other (AC-18, mode check): a scoped result is
    not judged by the whole-repository fingerprint, and a whole-repository result is not judged by a scoped identity."""
    if current["mode"] == scope_core.WHOLE:
        return recorded is None or recorded.get("mode") != scope_core.SCOPED
    return recorded is not None and recorded.get("mode") == scope_core.SCOPED


def scope_identity_matches(recorded: Optional[Dict[str, Any]], current: Dict[str, Any]) -> bool:
    """The recorded scoped identity and declaration equal the current ones (AC-18, scope comparison)."""
    return (recorded is not None and recorded.get("identity") == current["identity"]
            and recorded.get("declaration") == current["declaration"])


def _scope_verdict(state: Dict[str, Any], check: Dict[str, Any], result: Dict[str, Any], current: Dict[str, Any],
                   fingerprint: str, environment: Optional[Dict[str, Any]]) -> str:
    """fresh, stale or not-established for one result against the check's current scope (FR-7, FR-9)."""
    recorded = result.get("scope") if isinstance(result.get("scope"), dict) else None
    task = result.get("task")
    if task is not None and task != state["id"]:
        return "stale"  # a result is fresh only in the task whose id it records
    if task is None and result.get("shared_execution"):
        return "stale"  # a shared entry that names no task cannot be tied to this one (FR-7)
    if not mode_compatible(recorded, current):
        return "stale"
    if current["mode"] == scope_core.WHOLE:
        return "fresh" if result.get("fingerprint") == fingerprint else "stale"
    if recorded is None or not scope_identity_matches(recorded, current):
        return "stale"
    if not recorded.get("established", True) or not current.get("established", True):
        return NOT_ESTABLISHED
    tools = current.get("toolchain") or []
    if tools:
        state_name, _ = scope_core.environment_difference(result.get("environment"), environment, tools)
        if state_name == "different":
            return "stale"
        if state_name == "not-established":
            return NOT_ESTABLISHED
    return "fresh"


def check_freshness(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any],
                    fingerprint: Optional[str] = None) -> List[Tuple[Dict[str, Any], Optional[Dict[str, Any]], str]]:
    """See `freshness_with`; the public signature stays (state, cfg, fingerprint)."""
    return freshness_with(repo, state, cfg, fingerprint, None)


def freshness_with(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any], fingerprint: Optional[str],
                   snapshot: Optional[Dict[str, str]]) -> List[Tuple[Dict[str, Any], Optional[Dict[str, Any]], str]]:
    """(check, latest result, state) for each required check; state is fresh, stale, missing, not-established (the
    result is recorded but an input it needs is unavailable) or invalid (the current command definition cannot run as
    written, so no stored result counts). An optional check is listed only when it has a result that is no longer
    current or whose definition is invalid, because acceptance rows may rest on it. Only the latest result of a
    check is judged, so reverting an input never revives an older one."""
    declared = {c["id"]: approved_declaration(cfg, c)[0] for c in cfg.get("checks", [])} if state["status"] != "closed" else {}
    scoped = any(declared.values())
    if scoped and snapshot is None:
        snapshot = read_snapshot(repo)
    if fingerprint is None:
        fingerprint = snapshot_fingerprint(snapshot) if snapshot is not None else read_fingerprint(repo)
    latest = _latest_results(state, full_only=state["status"] != "closed")
    environment: Optional[Dict[str, Any]] = None
    rows: List[Tuple[Dict[str, Any], Optional[Dict[str, Any]], str]] = []
    for check in cfg.get("checks", []):
        if state["status"] != "closed" and definition_problem(check, repo) and (check.get("required") or latest.get(check["id"])):
            rows.append((check, latest.get(check["id"]), "invalid"))
            continue
        if not check.get("required"):
            outdated = _outdated_optional(repo, state, cfg, check, fingerprint)
            if outdated:
                try:
                    ev.check_input_identity(repo, cfg, check)
                    verdict = "stale"
                except WorkflowError:
                    verdict = "invalid"
                rows.append((check, outdated, verdict))
            continue
        result = latest.get(check["id"])
        if not result:
            rows.append((check, None, "missing"))
            continue
        if state["status"] == "closed":
            current = scope_core.whole_scope(fingerprint)
        else:
            declaration = declared.get(check["id"])
            if declaration and declaration["toolchain"]:
                if environment is None:
                    environment = memoized("checked-environment", repo, lambda: observe_environment(repo))
            current = current_scope(repo, cfg, check, snapshot, fingerprint, environment)
        if not _matching_check(repo, state, cfg, check, result):
            rows.append((check, result, "stale"))
            continue
        verdict = _scope_verdict(state, check, result, current, fingerprint, environment)
        if verdict == "fresh":
            rows.append((check, _later_failure(state, result, fingerprint, current), "fresh"))
        else:
            rows.append((check, result, verdict))
    return rows


def definition_problem(check: Dict[str, Any], repo: Optional[Path] = None) -> Optional[str]:
    """Why the configured command of a check cannot run as written, or None (built-in checks have no command)."""
    if check.get("builtin") or "command" not in check:
        return None
    return command_problem(check["command"], repo=repo)


def freshness_problem(check: Dict[str, Any], freshness: str, result: Optional[Dict[str, Any]] = None) -> str:
    if freshness == "invalid":
        problem = definition_problem(check)
        if problem is None:
            return f"{check_label(check)} has invalid check inputs. Correct the input list in config.json."
        return f"{check_label(check)} has an invalid command definition: {problem} Rewrite it and run it again."
    if freshness == NOT_ESTABLISHED:
        unavailable = ", ".join(((result or {}).get("scope") or {}).get("unavailable") or []) or "an environment input"
        return (f"{check_label(check)} has a recorded result whose environment is not established (unavailable: "
                f"{unavailable}). Running it again cannot resolve this, because the input stays unavailable. Make the "
                "input available (add the file or version metadata, unset or shorten the variable), ask the owner to "
                "re-approve a declaration without it (`init --update --depends-on ... --evidence \"<owner words>\"`), "
                "or remove the declaration so the whole-repository scope applies.")
    return f"{check_label(check)} is {freshness}; run it on the current code."


CHECK_TOKEN_RE = re.compile(r"(?<![\w:-])check:([A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?)")


def check_references(evidence: str) -> Tuple[List[str], int]:
    """(valid check ids, malformed token count) in an evidence cell. Only the explicit `check:<id>` token counts."""
    ids = CHECK_TOKEN_RE.findall(evidence)
    tokens = len(re.findall(r"(?<![\w:-])check:", evidence))
    return ids, tokens - len(ids)


def reference_problems(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any],
                       rows: Dict[str, Dict[str, str]], *,
                       checks: Optional[List[Tuple[Dict[str, Any], Optional[Dict[str, Any]], str]]] = None
                       ) -> Tuple[List[str], List[str], List[str]]:
    """(problems, validated row ids, unvalidated Passed row ids). A Passed row that cites `check:<id>` must cite a
    configured required check whose current full-invocation result passed. Mechanical only: it does not judge whether
    the check covers the criterion."""
    problems: List[str] = []
    validated: List[str] = []
    unvalidated: List[str] = []
    if state.get("status") == "closed":
        return problems, validated, unvalidated
    if checks is None:
        checks = check_freshness(repo, state, cfg)
    fresh = {c["id"]: (result, freshness) for c, result, freshness in checks}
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


def _later_failure(state: Dict[str, Any], full: Dict[str, Any], fingerprint: str,
                   current: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """A run with extra arguments cannot satisfy a required check, but its failure on the same code still counts."""
    if state["status"] == "closed":
        return full
    scoped = current is not None and current.get("mode") == scope_core.SCOPED
    for entry in reversed(state.get("checks", [])):
        if entry is full:
            break
        if scoped:  # a failure on the same scoped inputs counts whatever else changed in the repository
            same_code = (entry.get("scope") or {}).get("identity") == (current or {}).get("identity")
        else:
            same_code = entry.get("fingerprint") == fingerprint
        if (entry["id"] == full["id"] and entry.get("supplemental") and entry.get("status") == "failed" and
                same_code and entry.get("generation") == ev.generation(state)):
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


def _definitions(repo: Path, cfg: Dict[str, Any]) -> List[List[str]]:
    return [[check["id"], _acceptance_identity(repo, cfg, check)] for check in cfg.get("checks", [])]


def matrix_context(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any], fingerprint: Optional[str] = None) -> str:
    """What the acceptance rows were written against: approvals, code and verification inputs. Run history such as
    decisions or an analyzer baseline stales check results, not the rows."""
    return ev.digest([ev.generation(state), ev.approval_pair(state), fingerprint or read_fingerprint(repo),
                      ev.check_input_identity(repo, cfg, {}, lenient=True), _definitions(repo, cfg)])


def context_components(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any],
                       fingerprint: Optional[str] = None) -> Dict[str, str]:
    """The inputs of a context kept apart (FR-2): `binding` (evidence generation and approval pair), `definitions`
    (check definitions, effective configuration and verification inputs) and `code` (always the whole-repository
    fingerprint, FR-6)."""
    return {"binding": ev.digest([ev.generation(state), ev.approval_pair(state)]),
            "definitions": ev.digest([ev.check_input_identity(repo, cfg, {}, lenient=True), _definitions(repo, cfg)]),
            "code": fingerprint or read_fingerprint(repo)}


def context_capture(repo: Path, current: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """A bounded capture of the working state, the shape of the git baseline, used only to name changed files."""
    base = baseline_with_changes(repo, current)
    dirty = base.get("dirty") or {}
    if len(dirty) > MAX_CAPTURE:
        return {"head": base.get("head"), "dirty": None, "dirty_count": len(dirty)}
    return {"head": base.get("head"), "dirty": dirty, "unborn": base.get("unborn"),
            "source_version": base.get("source_version")}


def changed_since(repo: Path, capture: Optional[Dict[str, Any]]) -> Tuple[Optional[int], List[str]]:
    """(number of changed files, up to 20 project-relative paths); (None, []) when nothing can be compared."""
    if not isinstance(capture, dict) or capture.get("dirty") is None or "head" not in capture:
        return None, []
    try:
        dirty0: Dict[str, str] = capture["dirty"]
        if capture["head"] is None:
            if capture.get("unborn") is not True or capture.get("source_version") != 3:
                return None, []
            from aidw.infra.gitutil import change_set
            changed = set(change_set(repo, capture)["task"])
        else:
            changed = paths_changed_since(repo, capture["head"], dirty0)
    except Exception:
        return None, []
    return len(changed), sorted(changed)[:MAX_PATHS]


def _change_text(count: Optional[int], paths: List[str]) -> str:
    if count is None:
        return "the changed files cannot be listed"
    shown = ", ".join(paths) + (" …" if count > len(paths) else "")
    return f"{count} changed file(s)" + (f": {shown}" if paths else "")


def matrix_problems(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any]) -> List[str]:
    """Why the acceptance evidence context differs from the one captured at TESTING entry, naming each differing
    component, the changed files, what remains valid and the exact next step (FR-2, FR-5)."""
    stored = state.get("matrix_context")
    fingerprint = read_fingerprint(repo)
    current = matrix_context(repo, state, cfg, fingerprint)
    if stored == current:
        return []
    components = state.get("matrix_components")
    if not isinstance(components, dict):
        what = "was recorded by an older engine and has no components, so it cannot be compared" if stored else \
               "was never captured"
        return [f"Acceptance evidence context {what}. Move through FIXING and re-enter TESTING once to record it; "
                "check results that are still fresh stay valid."]
    now = context_components(repo, state, cfg, fingerprint)
    differing = [name for name in ("binding", "definitions", "code") if components.get(name) != now[name]]
    count, paths = changed_since(repo, state.get("matrix_capture")) if "code" in differing else (None, [])
    summary = f" ({_change_text(count, paths)})" if "code" in differing else ""
    if "binding" in differing or "definitions" in differing:
        return ["Acceptance evidence inputs changed: " + ", ".join(differing) + summary + ". Approvals or check "
                "definitions changed, so the matrix, audit and report are archived and reset when you move through "
                "FIXING and re-enter TESTING; check results that are still fresh stay valid."]
    if not differing:
        return ["Acceptance evidence inputs changed. Move through FIXING and re-enter TESTING."]
    rows, _ = parse_matrix(repo, state["id"])
    pending = rows_core.needs_reconfirmation(rows, fingerprint)
    token = rows_core.token_for(fingerprint)
    return [f"{item}: this {kind} Passed row was written against earlier code{summary}. Reconfirm it against the current "
            f"code, then add `{token}` to its evidence; the token never replaces a check or an independent review. "
            "Alternatively move through FIXING and re-enter TESTING." for item, kind in pending]


def _audit_checks(checks: List[Tuple[Dict[str, Any], Optional[Dict[str, Any]], str]]) -> List[Any]:
    return [(c["id"], freshness, [r.get(k) for k in ("definition", "invocation", "status", "counts", "reason")]
             if r else None) for c, r, freshness in checks]


def audit_context(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any], fingerprint: Optional[str] = None, *,
                  snapshot: Optional[Dict[str, str]] = None) -> str:
    if fingerprint is None:
        if snapshot is None:
            snapshot = read_snapshot(repo)
        fingerprint = snapshot_fingerprint(snapshot)
    relevant = _audit_checks(freshness_with(repo, state, cfg, fingerprint, snapshot))
    return ev.digest([matrix_context(repo, state, cfg, fingerprint), parse_matrix(repo, state["id"]), relevant])


def audit_components(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any], fingerprint: Optional[str] = None) -> Dict[str, str]:
    """binding, definitions and code (whole-repository, whatever the check scopes are; FR-6), plus the acceptance rows
    and the per-check freshness the audit was written against."""
    snapshot = read_snapshot(repo) if fingerprint is None else None
    if snapshot is not None:
        fingerprint = snapshot_fingerprint(snapshot)
    relevant = _audit_checks(freshness_with(repo, state, cfg, fingerprint, snapshot))
    return {**context_components(repo, state, cfg, fingerprint), "rows": ev.digest(parse_matrix(repo, state["id"])),
            "checks": ev.digest(relevant)}


def audit_context_and_components(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any],
                                 snapshot: Dict[str, str]) -> Tuple[str, Dict[str, str]]:
    """Derive both audit records from the same freshly supplied source and acceptance inputs."""
    fingerprint = snapshot_fingerprint(snapshot)
    relevant = _audit_checks(freshness_with(repo, state, cfg, fingerprint, snapshot))
    rows = parse_matrix(repo, state["id"])
    context = ev.digest([matrix_context(repo, state, cfg, fingerprint), rows, relevant])
    components = {**context_components(repo, state, cfg, fingerprint), "rows": ev.digest(rows),
                  "checks": ev.digest(relevant)}
    return context, components


def audit_is_current(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any]) -> bool:
    return state["status"] == "closed" or state.get("audit_context") == audit_context(repo, state, cfg)


def audit_change_text(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any]) -> str:
    """The reason an audit is not current: each differing component and the changed files."""
    stored = state.get("audit_components")
    if not isinstance(stored, dict):
        return "Audit evidence changed since review started."
    now = audit_components(repo, state, cfg)
    differing = [name for name in ("binding", "definitions", "code", "rows", "checks") if stored.get(name) != now[name]]
    if not differing:
        return "Audit evidence changed since review started."
    count, paths = changed_since(repo, state.get("audit_capture")) if "code" in differing else (None, [])
    detail = f" ({_change_text(count, paths)})" if "code" in differing else ""
    return ("Audit evidence changed since review started: " + ", ".join(differing) + detail +
            ". The audit and report stay in place for reference only and are not current")


def report_components(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any], *,
                      snapshot: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    path = task_dir(repo, state["id"]) / "audit.md"
    return {"audit": audit_context(repo, state, cfg, snapshot=snapshot), "record": audit_semantic_hash(read_text(path))}


def report_context(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any]) -> str:
    return ev.digest(list(report_components(repo, state, cfg).values()))


def report_is_current(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any]) -> bool:
    components = report_components(repo, state, cfg)
    saved = state.get("report_context")
    if saved == ev.digest(list(components.values())):
        return True
    # A pre-existing context still works while its original audit bytes and evidence are intact.
    legacy = sha256_file(task_dir(repo, state["id"]) / "audit.md")
    return saved == ev.digest([components["audit"], legacy])


def report_change_text(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any]) -> str:
    stored = state.get("report_components")
    if not isinstance(stored, dict):
        return "Final report evidence changed."
    now = report_components(repo, state, cfg)
    differing = [("the audit evidence" if k == "audit" else "audit.md") for k in ("audit", "record") if stored.get(k) != now[k]]
    return "Final report evidence changed" + (": " + " and ".join(differing) if differing else "") + "."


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


def matrix_condition_problems(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any],
                              rows: Dict[str, Dict[str, str]], expected: Optional[List[str]] = None) -> List[str]:
    doc = approved_doc(repo, state, "spec")
    if doc is None:
        return []
    eligible = set(expected if expected is not None else expected_items(repo, state, cfg))
    mapping = (state.get("spec_review") or {}).get("map") or {}
    return condition_count_problems(doc, eligible, mapping, rows)


def _verified(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any]) -> List[str]:
    slug = state["id"]
    problems: List[str] = []
    checks = check_freshness(repo, state, cfg)
    for check, result, freshness in checks:
        if freshness != "fresh":
            problems.append(freshness_problem(check, freshness, result))
        elif result and result["status"] == "failed":
            problems.append(f"Required check '{check['id']}' failed; move to FIXING.")
    rows, matrix_problems = parse_matrix(repo, slug)
    problems += matrix_problems
    problems += reference_problems(repo, state, cfg, rows, checks=checks)[0]
    expected = expected_items(repo, state, cfg)
    problems += matrix_condition_problems(repo, state, cfg, rows, expected)
    missing = [i for i in expected if i not in rows]
    if missing:
        problems.append(f"No verification result for: {', '.join(missing)}.")
    failed = [i for i, row in rows.items() if row["status"] == "Failed"]
    if failed:
        problems.append(f"Failed items: {', '.join(failed)}; move to FIXING, or report the task as Partially Completed.")
    return problems


DELTA_HASH = re.compile(r"[0-9a-f]{10,64}")
DELTA_RANGE = re.compile(r"^([0-9a-f]{10,64})\s*(?:\.\.|->|→|to)\s*([0-9a-f]{10,64})$")
AUDIT_HISTORY_LIMIT = 20


def delta_problems(repo: Path, state: Dict[str, Any], audit: Dict[str, Any],
                   fingerprint: Optional[str] = None) -> List[str]:
    """Verify the traceability lines of a delta review (F2.5.3 FR-17). Nothing is checked for an ordinary audit. A delta
    review must name an audit recorded in this task's own audit history by its hash, state the reviewed changes as the
    whole-repository fingerprint pair (that audit's code fingerprint to the current one, so every changed file is covered;
    never a scoped identity) and have a reviewer who is not the author. Any failure leaves the audit requirement unmet;
    a delta review never lowers the requirement of the depth and never restores an archived audit."""
    delta = audit.get("delta") or {}
    if not delta:
        return []
    out: List[str] = []
    history = state.get("audit_history") or []
    named = (delta.get("audit") or "").strip().lower()
    entry = None
    if not named:
        out.append("Delta review: 'Delta review of' names no audit; give the hash of an audit recorded for this task "
                   "(at least 10 hexadecimal characters).")
    elif not history:
        out.append(f"Delta review: this task has no recorded audit, so '{named[:20]}' names no existing audit of the task.")
    elif not DELTA_HASH.fullmatch(named) or len([h for h in history if h["sha256"].startswith(named)]) != 1:
        out.append(f"Delta review: audit hash '{named[:20]}' does not match exactly one audit recorded for this task "
                   f"(recorded: {', '.join(h['sha256'][:10] for h in history[-5:])}).")
    else:
        entry = next(h for h in history if h["sha256"].startswith(named))
    if entry is not None:
        current = fingerprint or read_fingerprint(repo)
        wanted = f"{entry['code'][:10]}..{current[:10]}"
        match = DELTA_RANGE.fullmatch((delta.get("changes") or "").strip().lower())
        if not match or not entry["code"].startswith(match.group(1)) or not current.startswith(match.group(2)):
            out.append("Delta review: the reviewed-changes identity differs from the actual change since that audit; the "
                       f"whole-repository fingerprints are {wanted} (a scoped identity or a partial range does not count).")
    authors = {str(state.get("created_by") or "").strip().lower()}
    authors |= {str(p.get("agent") or "").strip().lower() for p in state.get("progress", {}).values()}
    authors |= {str(h.get("agent") or "").strip().lower() for h in state.get("history", []) if h.get("event") == "step"}
    authors.discard("")
    reviewer = (audit.get("reviewer") or "").strip().lower()
    if (not reviewer or audit.get("independence") == "second pass" or
            any(re.search(r"(?<![\w-])" + re.escape(a) + r"(?![\w-])", reviewer) for a in authors)):
        out.append("Delta review: the reviewer record is not independent of the author (it names an author of this "
                   "task's steps, or is a second pass).")
    return out


def audit_checked(repo: Path, state: Dict[str, Any], fingerprint: Optional[str] = None) -> Dict[str, Any]:
    """`parse_audit` plus the delta-review verification: a failing delta review makes the audit incomplete."""
    audit = parse_audit(repo, state["id"])
    extra = delta_problems(repo, state, audit, fingerprint)
    if extra:
        audit = {**audit, "problems": audit["problems"] + extra, "complete": False}
    return audit


def _audited(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any]) -> List[str]:
    problems: List[str] = []
    audit = audit_checked(repo, state)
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
        return _implemented(repo, state, cfg) + matrix_problems(repo, state, cfg)
    if target == "FINAL_REPORT":
        audit = audit_checked(repo, state)
        problems = _implemented(repo, state, cfg) + _verified(repo, state, cfg) + matrix_problems(repo, state, cfg)
        problems += ev.finding_problems(state, audit["findings"])
        if not audit_is_current(repo, state, cfg):
            problems.append(audit_change_text(repo, state, cfg) + ". Return to TESTING, then re-enter AUDIT.")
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
    state["stage"] = target
