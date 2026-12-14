"""Identity and safe renewal of evidence used by the existing task gates."""
from __future__ import annotations

import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional, Sequence

from aidw.adapters.safe_manifest import read_manifest, valid_relative_path
from aidw.errors import WorkflowError
from aidw.infra.secrets import assert_no_secrets
from aidw.infra.text import make_readonly, norm, read_text, write_text
from aidw.core import rows as rows_core
from aidw.records.markdown import Doc
from aidw.store.config import record_template, task_dir
from aidw.store.state import save_state

RECORDS = ("verification.md", "audit.md", "report.md")
MAX_ARCHIVE = 4 * 1024 * 1024
MAX_INPUT = 4 * 1024 * 1024
PENDING = "Evidence renewal is incomplete. Retry the same approved artifact at its current approval gate."


def digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True,
                                     separators=(",", ":")).encode()).hexdigest()


@lru_cache(maxsize=1)
def engine_digest() -> str:
    """Identity of the engine code that implements built-in checks and analyzer parsing."""
    root = Path(__file__).resolve().parents[1]
    return digest([[p.relative_to(root).as_posix(), digest(norm(p.read_text(encoding="utf-8")))]
                   for p in sorted(root.rglob("*.py"), key=lambda p: p.relative_to(root).as_posix())])


def generation(state: dict[str, Any]) -> Optional[int]:
    return state.get("evidence_revision", {}).get("number")


def archive_path(repo: Path, state: dict[str, Any], number: int) -> Path:
    return task_dir(repo, state["id"]) / "evidence-history" / f"revision-{number}.json"


def _safe_read(repo: Path, path: Path, limit: int) -> str:
    if path.exists() and ".ai-dev-workflow" in path.parts:
        from aidw.infra.workspace import observe
        observe(path)
    value = read_manifest(repo, path.relative_to(repo).as_posix(), max_bytes=limit,
                          errors="strict", normalize=False)
    if value is None:
        raise WorkflowError("Evidence record is missing, unsafe, unreadable or too large.")
    return value


def _verified_archive(repo: Path, state: dict[str, Any], archive: dict[str, Any]) -> dict[str, Any]:
    raw = _safe_read(repo, archive_path(repo, state, archive["number"]), MAX_ARCHIVE)
    if digest(norm(raw)) != archive["digest"]:
        raise WorkflowError("Historical evidence archive failed integrity verification.")
    return json.loads(raw)


def _marker(number: int) -> str:
    return f"<!-- aidw:evidence-revision {number} -->"


def record_problem(repo: Path, state: dict[str, Any]) -> Optional[str]:
    if state["status"] == "closed":
        return None
    if state.get("evidence_pending"):
        return PENDING
    revision = state.get("evidence_revision")
    if not revision:
        return "Active evidence is unbound. Renew the current plan through PLAN_APPROVAL."
    if revision.get("archive"):
        try:
            _verified_archive(repo, state, revision["archive"])
            if _marker(revision["number"]) not in _safe_read(
                    repo, task_dir(repo, state["id"]) / "verification.md", MAX_ARCHIVE).splitlines():
                return "The verification record belongs to a different evidence revision."
        except (WorkflowError, ValueError):
            return "The evidence revision records do not agree. Inspect the current matrix and archive."
    return None


def approval_pair(state: dict[str, Any]) -> list[Optional[str]]:
    return [state["approvals"].get(name, {}).get("sha256") for name in ("spec", "plan")]


def pair_problem(repo: Path, state: dict[str, Any]) -> Optional[str]:
    message = record_problem(repo, state)
    if message or state["status"] == "closed":
        return message
    if state["evidence_revision"]["pair"] != approval_pair(state):
        return "The current plan must be approved for this evidence revision."
    return None


def new_revision(repo: Path, state: dict[str, Any], document: str, target: str) -> None:
    """Prepare and retry a material change while still at the approval gate."""
    previous = state.get("evidence_revision")
    pending = state.get("evidence_pending")
    if not pending:
        number = generation(state) or 0
        if not previous and not state["baseline"].get("implementation"):
            return
        if previous and approval_pair(state)[0 if document == "spec" else 1] == target:
            return
        if previous and document == "plan" and previous["pair"][1] is None:
            return  # the spec approval already started the generation
        if previous:
            problem = record_problem(repo, state)
            if problem:
                raise WorkflowError(problem)
        tdir = task_dir(repo, state["id"])
        saved = {name: _safe_read(repo, tdir / name, MAX_ARCHIVE) for name in RECORDS}
        raw = json.dumps({"pair": approval_pair(state), "progress": state["progress"],
                          "checks": [check for check in state["checks"] if check.get("generation") == generation(state)],
                          "records": saved}, indent=2, ensure_ascii=False) + "\n"
        assert_no_secrets(raw, "the revision evidence archive")
        if len(raw.encode("utf-8")) > MAX_ARCHIVE:
            raise WorkflowError("The evidence archive is too large to renew safely.")
        path = archive_path(repo, state, number)
        if path.parent.resolve() != path.parent:
            raise WorkflowError("Unsafe evidence archive directory.")
        # No pending marker names this generation, so a differing file is left over from an interrupted attempt.
        if path.is_symlink():
            raise WorkflowError("Unsafe evidence archive file.")
        if path.exists():
            leftover = norm(_safe_read(repo, path, MAX_ARCHIVE))
            if leftover != raw:
                kept = path.with_name(f"{path.stem}.interrupted-{digest(leftover)[:16]}.json")
                if kept.exists() or kept.is_symlink():
                    raise WorkflowError(f"Inspect the interrupted evidence archives next to {path.name}.")
                from aidw.infra.text import move
                move(path, kept)
        if not path.exists():
            write_text(path, raw)
            make_readonly(path)
        pending = {"document": document, "target": target, "archive": {"number": number, "digest": digest(raw)}}
        state["evidence_pending"] = pending
        save_state(repo, state)
    if pending["document"] != document or pending["target"] != target:
        raise WorkflowError(PENDING)
    archived = _verified_archive(repo, state, pending["archive"])
    number = pending["archive"]["number"] + 1
    preserve_unresolved(state, archived["records"]["audit.md"])
    for name in RECORDS:
        text = fresh_record(state, name, archived["records"].get(name, ""))
        if name == "verification.md":
            text += "\n" + _marker(number) + "\n"
        write_text(task_dir(repo, state["id"]) / name, text)
    state["attributed_history"] = sorted(set(state.get("attributed_history", [])) |
                                         {f for entry in archived["progress"].values() for f in entry.get("files", [])})
    state["progress"] = {}
    state.pop("carry_over", None)
    state["evidence_revision"] = {"number": number, "pair": approval_pair(state), "archive": pending["archive"]}
    if document == "spec":
        state["evidence_revision"]["pair"][1] = None
    for key in ("matrix_context", "matrix_components", "matrix_capture"):
        state.pop(key, None)
    _forget_audit(state)
    _forget_report(state)
    state.pop("evidence_pending", None)


def carry_over(repo: Path, state: dict[str, Any], plan_sha256: str, semantics: int) -> Optional[dict[str, Any]]:
    """Carry completed-step marks from the previous evidence generation into the current one (F2.5.3 FR-16).

    Only when all hold: the approved plan hash is identical, the producing engine recorded `evidence_semantics` equal to
    the current one (a missing marker means no carry-over) and the mark's attribution still verifies against the
    checkpoint recorded for that step (same step, agent and time, and the checkpoint was valid). Check results, Passed rows
    and audit conclusions are never carried; a case that cannot be shown compatible carries nothing. Provenance is
    stored in `state["carry_over"]`. Returns that provenance, or None when nothing was carried."""
    revision = state.get("evidence_revision") or {}
    archive = revision.get("archive")
    if not archive or state["progress"] or state.get("carry_over", {}).get("generation") == revision.get("number"):
        return None
    try:
        archived = _verified_archive(repo, state, archive)
    except WorkflowError:
        return None
    pair = archived.get("pair") or []
    if len(pair) != 2 or pair[1] != plan_sha256:
        return None
    checkpoints = [c for c in state.get("checkpoints", []) if c.get("kind") == "step" and c.get("valid")]
    carried: dict[str, Any] = {}
    for step, mark in (archived.get("progress") or {}).items():
        if not isinstance(mark, dict) or mark.get("status") != "done" or mark.get("evidence_semantics") != semantics:
            continue
        if not any(c.get("step") == step and c.get("at") == mark.get("at") and c.get("agent") == mark.get("agent")
                   for c in checkpoints):
            continue
        carried[step] = {**mark, "generation": revision["number"], "carried_from": archive["number"]}
    if not carried:
        return None
    state["progress"].update(carried)
    state["carry_over"] = {"generation": revision["number"], "source_generation": archive["number"],
                           "plan_sha256": plan_sha256, "evidence_semantics": semantics, "steps": sorted(carried)}
    return state["carry_over"]


def fresh_record(state: dict[str, Any], name: str, previous: str = "") -> str:
    text = read_text(record_template(name)).replace("[Task title]", state["title"])
    if name == "audit.md" and previous:
        table = Doc(previous).find_table("id", "severity")
        if table and table["rows"]:
            rows = ["| " + " | ".join(cells) + " |" for _, cells in table["rows"]]
            text = text.replace("\n\n## Remediation log", "\n".join(["", *rows, "", "## Remediation log"]))
    return text


def bind_approval(state: dict[str, Any], document: str, value: str) -> None:
    revision = state.get("evidence_revision")
    if not revision:
        if document != "plan":
            return
        revision = {"number": 1, "pair": approval_pair(state)}
        state["evidence_revision"] = revision
    revision["pair"][0 if document == "spec" else 1] = value



def preserve_unresolved(state: dict[str, Any], text: str) -> None:
    table = Doc(text).find_table("id", "severity")
    if not table:
        return
    columns = {name.lower(): i for i, name in enumerate(table["header"])}
    if "disposition" not in columns:
        return
    old = state.setdefault("unresolved_evidence_findings", {})
    for _, row in table["rows"]:
        if len(row) <= max(columns.values()):
            continue
        ident, severity, disposition = (row[columns[name]].strip() for name in
                                         ("id", "severity", "disposition"))
        severity = severity.capitalize()
        if (re.fullmatch(r"F-\d+", ident) and severity in ("Critical", "Important", "Minor")
                and disposition.lower() != "fixed"):
            old.setdefault(ident, severity)


def finding_problems(state: dict[str, Any], findings: list[dict[str, str]]) -> list[str]:
    present = {f["id"]: f["severity"] for f in findings}
    return [f"Historical unresolved finding {ident} must retain its severity and a current disposition."
            for ident, severity in state.get("unresolved_evidence_findings", {}).items()
            if present.get(ident) != severity]

def baseline_uncertain(state: dict[str, Any]) -> bool:
    return state.get("baseline_scope_uncertain", False) or (
        not generation(state) and bool(state["baseline"].get("implementation")) and
        sum(e.get("to") == "IMPLEMENTATION" and e.get("reason") == "plan approved"
            for e in state["history"]) != 1)


def _revision_input(repo: Path, cfg: dict[str, Any], check: dict[str, Any], lenient: bool,
                    snapshot: Optional[dict[str, str]]) -> Optional[str]:
    """Explicitly bound HEAD consumers. Never substitute HEAD for an arbitrary history query."""
    from aidw.core.command import split_command
    from aidw.infra.gitutil import run_git, _oid, is_tooling_path
    kind = check.get("revision_input", "source")
    command = check.get("command")
    try:
        tokens = split_command(command) if isinstance(command, str) else []
    except ValueError:
        tokens = []
    membership = None
    if tokens and Path(tokens[0]).name.lower() in ("git", "git.exe"):
        args = tokens[1:]
        if args in (["rev-parse", "HEAD"], ["rev-parse", "--verify", "HEAD"]):
            kind = "head" if kind == "source" else kind
        elif args[:3] == ["ls-files", "--error-unmatch", "--"] and len(args) > 3:
            from aidw.core.gates import approved_declaration
            from aidw.core.scope import glob_regex
            from aidw.infra.gitutil import read_snapshot
            declaration = approved_declaration(cfg, check)[0]
            if snapshot is None:
                snapshot = read_snapshot(repo)
            entries = {}
            for path in args[3:]:
                # Even a plain Git pathspec may match a directory. Require the
                # literal stage-zero entry itself, including for mixed queries.
                item = snapshot.get(path)
                index = json.loads(item)[1] if item else None
                if (not valid_relative_path(path) or is_tooling_path(path) or not index
                        or any(ch in path for ch in "*?[:")
                        or declaration and not any(glob_regex(pattern).match(path)
                                                   for pattern in declaration["depends_on"])):
                    if lenient:
                        return "unestablished"
                    raise WorkflowError("Git membership requires an exact material index entry inside the check scope.")
                entries[path] = index
            membership = digest(["exact-index-v1", entries])
        else:
            kind = "unestablished"
    if kind == "source":
        return membership
    if kind == "head":
        try:
            oid = run_git(repo, ["rev-parse", "--verify", "HEAD"]).rstrip("\n")
            if _oid(oid):
                return digest([oid, membership]) if membership else oid
        except WorkflowError:
            pass
    if lenient:
        return "unestablished"
    raise WorkflowError("Revision, history or external inputs cannot be established for reusable verification.")


def check_input_identity(repo: Path, cfg: dict[str, Any], check: dict[str, Any], *,
                         lenient: bool = False, snapshot: Optional[dict[str, str]] = None) -> str:
    """Digest of what determines a check result. `lenient` marks unreadable files instead of refusing, for records
    that claim no success (blocked, not-applicable) and for noticing that something changed."""
    declared = check.get("inputs", [])
    if (not isinstance(declared, list) or len(declared) > 32 or
            not all(isinstance(p, str) and valid_relative_path(p) for p in declared)):
        raise WorkflowError("Verification inputs must be a bounded list of project-relative files.")
    paths = set(declared)
    builtin_files = check.get("files", []) if check.get("builtin") in ("json-key-parity", "manifest-diff") else []
    if (not isinstance(builtin_files, list) or len(builtin_files) > 32 or
            not all(isinstance(p, str) and valid_relative_path(p) for p in builtin_files)):
        raise WorkflowError("Built-in verification files must be a bounded list of project-relative files.")
    paths.update(builtin_files)
    for key in ("spec_template", "spec_rules"):
        rel = cfg.get(key)
        if rel is not None:
            if not isinstance(rel, str) or not valid_relative_path(rel):
                raise WorkflowError("A configured verification input path is unsafe.")
            paths.add(rel)
    inputs: dict[str, Any] = {}
    for rel in sorted(paths):
        path = repo / rel
        if (rel in builtin_files and rel not in declared and not path.exists() and
                path.resolve() == path):
            inputs[rel] = None  # existing built-ins distinguish a missing file from readable contents
        else:
            try:
                inputs[rel] = digest(_safe_read(repo, path, MAX_INPUT))
            except WorkflowError:
                if not lenient:
                    raise WorkflowError(f"Verification input '{rel}' is missing, unsafe, not UTF-8 or larger than "
                                        f"{MAX_INPUT // (1024 * 1024)} MiB.") from None
                inputs[rel] = "unavailable"
    effective = {k: v for k, v in cfg.items() if k not in ("checks", "setup")}
    engine = engine_digest() if check.get("builtin") or check.get("parser") else None
    revision = _revision_input(repo, cfg, check, lenient, snapshot)
    return digest([check, effective, inputs, engine] + ([revision] if revision is not None else []))


def invocation_identity(state: dict[str, Any], check: dict[str, Any], definition: str,
                        argv: Sequence[str]) -> str:
    context: Any = None
    builtin = check.get("builtin")
    baseline = state["baseline"]
    if check.get("parser") == "dart-analyzer":
        context = baseline.get("analyzer", {}).get(check["id"])
    elif builtin:
        context = [baseline.get("implementation") or baseline.get("start")]
        if builtin == "rule-scan":
            context.append(state.get("excluded", []))
        elif builtin == "manifest-diff":
            context.append(state.get("decisions", []))
    return digest([approval_pair(state), definition, list(argv), context])


def refresh_review(repo: Path, state: dict[str, Any], *, reset_matrix: bool = False) -> None:
    """Retain the prior review when its source or verification context changed."""
    tdir = task_dir(repo, state["id"])
    names = RECORDS if reset_matrix else ("audit.md", "report.md")
    docs = {name: _safe_read(repo, tdir / name, MAX_ARCHIVE) for name in names}
    raw = json.dumps(docs, ensure_ascii=False, indent=2) + "\n"
    assert_no_secrets(raw, "the review evidence archive")
    path = tdir / "evidence-history" / f"review-{digest(raw)}.json"
    if len(raw.encode("utf-8")) > MAX_ARCHIVE:
        raise WorkflowError("The review evidence archive is too large to renew safely.")
    if path.parent.resolve() != path.parent:
        raise WorkflowError("Unsafe evidence archive directory.")
    if path.exists() or path.is_symlink():
        if norm(_safe_read(repo, path, MAX_ARCHIVE)) != raw:
            raise WorkflowError("An existing review archive disagrees with the current records.")
    else:
        write_text(path, raw)
        make_readonly(path)
    preserve_unresolved(state, docs["audit.md"])
    for name, old in docs.items():
        text = fresh_record(state, name, old)
        if name == "verification.md" and state.get("evidence_revision", {}).get("archive"):
            text += "\n" + _marker(state["evidence_revision"]["number"]) + "\n"
        write_text(tdir / name, text)
    if reset_matrix:
        _forget_audit(state)
    _forget_report(state)


def _forget_audit(state: dict[str, Any]) -> None:
    for key in ("audit_context", "audit_components", "audit_capture"):
        state.pop(key, None)


def _forget_report(state: dict[str, Any]) -> None:
    for key in ("report_context", "report_components"):
        state.pop(key, None)


def keep_matrix(repo: Path, state: dict[str, Any], note: str) -> list[str]:
    """Re-entry into TESTING when only the code component changed (F2.5.3, FR-4): the three records are archived for
    reference as today, the audit and report are reset, and the acceptance matrix stays in place. Check-backed rows
    are untouched; Passed judgment-based and mixed rows become Not Verified with their text kept and `note` appended.
    Nothing here writes Passed. Returns the ids of the rows that were downgraded."""
    tdir = task_dir(repo, state["id"])
    docs = {name: _safe_read(repo, tdir / name, MAX_ARCHIVE) for name in RECORDS}
    raw = json.dumps(docs, ensure_ascii=False, indent=2) + "\n"
    assert_no_secrets(raw, "the review evidence archive")
    path = tdir / "evidence-history" / f"review-{digest(raw)}.json"
    if len(raw.encode("utf-8")) > MAX_ARCHIVE:
        raise WorkflowError("The review evidence archive is too large to renew safely.")
    if path.parent.resolve() != path.parent:
        raise WorkflowError("Unsafe evidence archive directory.")
    if path.exists() or path.is_symlink():
        if norm(_safe_read(repo, path, MAX_ARCHIVE)) != raw:
            raise WorkflowError("An existing review archive disagrees with the current records.")
    else:
        write_text(path, raw)
        make_readonly(path)
    preserve_unresolved(state, docs["audit.md"])
    for name in ("audit.md", "report.md"):
        write_text(tdir / name, fresh_record(state, name, docs[name]))
    text = norm(docs["verification.md"])
    table = Doc(text).find_table("item", "status", "evidence")
    changed: list[str] = []
    if table:
        lines, changed = rows_core.downgrade_rows(text.split("\n"), table, note)
        if changed:
            write_text(tdir / "verification.md", "\n".join(lines))
    _forget_audit(state)
    _forget_report(state)
    return changed
