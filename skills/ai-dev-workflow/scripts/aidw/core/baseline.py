"""Requirement baseline: size bound, derived target status, report and spec-approval binding."""
from __future__ import annotations

import contextlib
from pathlib import Path
from typing import Any, Iterator, Optional

from aidw.core import generic_approvals
from aidw.errors import BaselineRefused, ReviewChanged, WorkflowError
from aidw.records.engineering import identity, markdown
from aidw.store.engineering import EngineeringStore
from aidw.store.engineering_io import read

PATH = ".ai-dev-workflow/engineering/requirements.md"
SCOPE = "single:baseline:" + PATH
REVIEW = "engineering-approvals review " + SCOPE
# The existing approval review rules, mirrored and pinned by tests, not new limits:
# core/approval_review.read_review_text refuses more than 65,536 bytes or 1,000 lines and
# any non-printable character other than tab and newline; receipt validation enforces the bytes only.
MAX_BYTES = 65536
MAX_LINES = 1000
WARN_RATIO = 0.8
EDIT = 'requirements edit <ID> --expect-revision <revision> --statement "<shorter text>"'


def _lines(data: bytes) -> int:
    return len(data.decode("utf-8", errors="replace").replace("\r\n", "\n").splitlines())


def usage(data: Optional[bytes]) -> dict[str, Any]:
    """Size of the baseline file against the existing approval review limits."""
    size, lines = (len(data), _lines(data)) if data is not None else (0, 0)
    return {"bytes": size, "lines": lines, "max_bytes": MAX_BYTES, "max_lines": MAX_LINES,
            "within_limits": size <= MAX_BYTES and lines <= MAX_LINES,
            "warning": size >= WARN_RATIO * MAX_BYTES or lines >= WARN_RATIO * MAX_LINES}


def _describe(info: dict[str, Any]) -> str:
    return f"{info['bytes']} of {MAX_BYTES} bytes, {info['lines']} of {MAX_LINES} lines"


CHARACTERS = "control or invisible formatting characters, such as a non-breaking space"


def offending(text: str) -> int:
    """Characters read_review_text refuses: anything non-printable except tab and newline (after CRLF folding)."""
    return sum(1 for c in text.replace("\r\n", "\n") if not c.isprintable() and c not in "\t\n")


def _offending_bytes(data: Optional[bytes]) -> int:
    if data is None:
        return 0
    try:
        return offending(data.decode("utf-8"))
    except UnicodeDecodeError:
        return 1


def issue(data: Optional[bytes]) -> Optional[str]:
    """Why the approval review would refuse requirements.md: "size", "characters" or None."""
    if data is None:
        return None
    if not usage(data)["within_limits"]:
        return "size"
    return "characters" if _offending_bytes(data) else None


def write_guard(data: bytes, prior: Optional[bytes]) -> None:
    """Refuse a requirements write that would make the baseline unreviewable; never refuse one that does not
    make it worse, so trimming and repairs are always possible."""
    if _offending_bytes(data) > _offending_bytes(prior):
        raise WorkflowError(
            f"The requirement contains {CHARACTERS}, which the approval review refuses. Nothing was written. "
            "Use plain spaces and visible text.")
    after = usage(data)
    if after["within_limits"]:
        return
    before = usage(prior)
    if after["bytes"] <= before["bytes"] and after["lines"] <= before["lines"]:
        return
    raise WorkflowError(
        f"requirements.md would exceed the approval review limit ({_describe(after)}), so the requirement "
        f"baseline could not be approved. Nothing was written. Shorten existing requirements with `{EDIT}`; "
        "`requirements baseline` lists the largest records.")


def scope_status(repo: Path, *, bound: bool = False) -> dict[str, Any]:
    """The existing engineering-approvals status of the requirement-baseline scope (fails closed)."""
    try:
        if bound:
            return generic_approvals.status_for_workspace(repo, SCOPE)
        return generic_approvals.status(repo, SCOPE)
    except (WorkflowError, OSError, UnicodeError):
        return {"scope": SCOPE, "status": "unavailable", "coverage": [], "reason": "Receipt could not be verified."}


def read_file(repo: Path) -> Optional[bytes]:
    try:
        return read(repo, PATH)
    except (WorkflowError, OSError):
        return None


def present(repo: Path) -> bool:
    """requirements.md or a receipt for its scope exists (otherwise the binding cannot apply)."""
    return (repo / PATH).exists() or (repo / generic_approvals._relative(SCOPE)).exists()


def applies(repo: Path, status: dict[str, Any]) -> bool:
    """The baseline binds feature-mode spec approval when requirements.md or a receipt for its scope exists."""
    return (repo / PATH).exists() or status["status"] != "draft"


def reason(status: dict[str, Any], problem: Optional[str] = None) -> Optional[str]:
    state = status["status"]
    if state == "current":
        return None
    if problem == "size":
        return "requirement baseline exceeds the approval review limit"
    if problem == "characters":
        return "requirement baseline contains characters the approval review refuses"
    if state == "draft":
        return "requirement baseline not approved"
    if state == "stale":
        return f"requirement baseline changed since approval version {status['version']}"
    return "baseline receipt could not be verified"


def annotate(record: dict[str, Any], status: dict[str, Any], problem: Optional[str] = None) -> dict[str, Any]:
    """Add the derived target status to a REQ view that has a target; nothing is stored."""
    if record["fields"].get("target") is None:
        return record
    why = reason(status, problem)
    if why is None:
        record.update(target_status="approved", baseline_version=status["version"],
                      baseline_channel=status["channel"], baseline_operator="operator unverified")
    else:
        record.update(target_status="proposed", target_status_reason=why)
    return record


def context(repo: Path) -> tuple[dict[str, Any], Optional[str]]:
    """Scope status and why the approval review would refuse requirements.md (then the scope is unavailable)."""
    raw = read_file(repo)
    status = scope_status(repo, bound=True)
    problem = issue(raw)
    if problem == "size":
        status = {**status, "status": "unavailable",
                  "reason": f"requirements.md exceeds the approval review limit ({_describe(usage(raw))})."}
    elif problem == "characters":
        status = {**status, "status": "unavailable",
                  "reason": f"requirements.md contains {CHARACTERS}, which the approval review refuses."}
    return status, problem


def _field_text(value: Any) -> str:
    return " ".join(value) if isinstance(value, list) else value if isinstance(value, str) else ""


def resolution(records: list[dict[str, Any]], info: dict[str, Any], problem: str = "size") -> dict[str, Any]:
    """Exact guidance for a baseline the approval review refuses; no record is discarded."""
    if problem == "characters":
        found = []
        for record in records:
            parts = [(key, _field_text(value)) for key, value in sorted(record["fields"].items())]
            parts += [("refs", " ".join(record.get("refs") or [])), ("body", record.get("body") or "")]
            for key, text in parts:
                if offending(text):
                    command = (None if key in ("refs", "body") else
                               f'requirements edit {record["id"]} --expect-revision {record["revision"]} '
                               f'--{key.replace("_", "-")} "<the same text with plain spaces and visible characters>"')
                    found.append({"id": record["id"], "field": key, "revision": record["revision"],
                                  "command": command})
        return {"usage": info, "message": (
            f"requirements.md contains {CHARACTERS}, which the approval review refuses. Rewrite each listed field "
            f"with its command (a body or refs entry needs a manual edit), then review the baseline with "
            f"`{REVIEW}`. Records are not discarded and approval is not bypassed."), "records": found}
    sizes = sorted(((len(markdown(r).encode("utf-8")), r["id"], r["revision"]) for r in records),
                   key=lambda row: (-row[0], identity(row[1])[1]))
    return {"usage": info, "message": (
        f"requirements.md exceeds the approval review limit ({_describe(info)}). Shorten the largest requirements "
        f"with `{EDIT}`, then review the baseline with `{REVIEW}`. Records are not discarded and approval is not "
        "bypassed."),
        "largest": [{"id": rid, "bytes": size, "revision": rev,
                     "command": f'requirements edit {rid} --expect-revision {rev} --statement "<shorter text>"'}
                    for size, rid, rev in sizes[:10]]}


CHANGED = ("Requirement baseline changed after approval readiness was checked; nothing was recorded. "
           "Review the baseline and the spec again.")


def _bound(status: dict[str, Any]) -> dict[str, Any]:
    return {"scope": SCOPE, "version": status["version"], "manifest_sha256": status["manifest_sha256"]}


def binding(repo: Path) -> Optional[dict[str, Any]]:
    """Spec-approval binding (feature mode): None when the baseline does not apply, else the current
    baseline that the approval binds. Refuses unless the scope is approved and current."""
    status, problem = context(repo)
    if not applies(repo, status):
        return None
    if status["status"] == "current":
        return _bound(status)
    detail = (status.get("reason") or reason(status) or "").rstrip(".") + "."
    if problem == "size":
        action = (f"Shorten the largest requirements with `{EDIT}` (`requirements baseline` lists them), "
                  f"then review the baseline with `{REVIEW}`.")
    elif problem == "characters":
        action = ("Rewrite the fields that `requirements baseline` lists with their `requirements edit` commands, "
                  f"then review the baseline with `{REVIEW}`.")
    else:
        action = f"Review it with `{REVIEW}` and present it with the spec in one owner message."
    raise BaselineRefused(f"In feature mode the spec can be approved only against an approved and current "
                        f"requirement baseline. Scope {SCOPE} is {status['status']}: {detail} {action}")


def _locked_status(store: EngineeringStore) -> dict[str, Any]:
    """The status sequence generic_approvals.status runs, for a caller that already holds the store lock
    (the lock is not re-entrant). Called, not edited; pinned against status() by a test."""
    try:
        raw = read(store.repo, generic_approvals._relative(SCOPE))
        if raw is None:
            return {"scope": SCOPE, "status": "draft", "coverage": []}
        receipts = generic_approvals._entries(raw, SCOPE)
        members = generic_approvals._members(SCOPE, ())
        return generic_approvals._status_locked(store, SCOPE, members, receipts, False)
    except (WorkflowError, OSError, UnicodeError):
        return {"scope": SCOPE, "status": "unavailable", "coverage": [], "reason": "Receipt could not be verified."}


@contextlib.contextmanager
def hold(repo: Path, expected: Optional[dict[str, Any]]) -> Iterator[Optional[dict[str, Any]]]:
    """Hold the engineering lock while a spec approval is written, after re-verifying that the baseline
    is exactly the one readiness validated. Callers hold the task lock first; never the reverse."""
    store = EngineeringStore.for_workspace(repo)
    with store._locked():
        status = _locked_status(store)
        if issue(read_file(repo)):
            status = {**status, "status": "unavailable"}
        if not applies(repo, status):
            current = None
        elif status["status"] == "current":
            current = _bound(status)
        else:
            current = {"status": status["status"]}
        if current != expected:
            raise ReviewChanged(CHANGED)
        yield current
