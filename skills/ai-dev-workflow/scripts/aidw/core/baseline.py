"""Requirement baseline: size bound, derived target status, report and spec-approval binding."""
from __future__ import annotations

import contextlib
from pathlib import Path
from typing import Any, Iterator, Optional

from aidw.core import generic_approvals
from aidw.errors import ReviewChanged, WorkflowError
from aidw.records.engineering import identity, markdown
from aidw.store.engineering import EngineeringStore
from aidw.store.engineering_io import read

PATH = ".ai-dev-workflow/engineering/requirements.md"
SCOPE = "single:baseline:" + PATH
REVIEW = "engineering-approvals review " + SCOPE
# The existing approval review limits (core/approval_review.read_review_text and
# receipt snapshot validation). Mirrored here and pinned by a test, not new limits.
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


def size_guard(data: bytes, prior: Optional[bytes]) -> None:
    """Refuse a requirements write that would make the baseline unreviewable; never refuse one that does not enlarge it."""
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


def scope_status(repo: Path) -> dict[str, Any]:
    """The existing engineering-approvals status of the requirement-baseline scope (fails closed)."""
    try:
        return generic_approvals.status(repo, SCOPE)
    except (WorkflowError, OSError, UnicodeError):
        return {"scope": SCOPE, "status": "unavailable", "coverage": [], "reason": "Receipt could not be verified."}


def read_file(repo: Path) -> Optional[bytes]:
    try:
        return read(repo, PATH)
    except (WorkflowError, OSError):
        return None


def applies(repo: Path, status: dict[str, Any]) -> bool:
    """The baseline binds feature-mode spec approval when requirements.md or a receipt for its scope exists."""
    return (repo / PATH).exists() or status["status"] != "draft"


def reason(status: dict[str, Any], over_limit: bool = False) -> Optional[str]:
    state = status["status"]
    if state == "current":
        return None
    if over_limit:
        return "requirement baseline exceeds the approval review limit"
    if state == "draft":
        return "requirement baseline not approved"
    if state == "stale":
        return f"requirement baseline changed since approval version {status['version']}"
    return "baseline receipt could not be verified"


def annotate(record: dict[str, Any], status: dict[str, Any], over_limit: bool = False) -> dict[str, Any]:
    """Add the derived target status to a REQ view that has a target; nothing is stored."""
    if record["fields"].get("target") is None:
        return record
    why = reason(status, over_limit)
    if why is None:
        record.update(target_status="approved", baseline_version=status["version"],
                      baseline_channel=status["channel"], baseline_operator="operator unverified")
    else:
        record.update(target_status="proposed", target_status_reason=why)
    return record


def context(repo: Path) -> tuple[dict[str, Any], bool]:
    """Scope status and whether requirements.md is over the review limits (then the scope is unavailable)."""
    raw = read_file(repo)
    status = scope_status(repo)
    over = raw is not None and not usage(raw)["within_limits"]
    if over:
        status = {**status, "status": "unavailable",
                  "reason": f"requirements.md exceeds the approval review limit ({_describe(usage(raw))})."}
    return status, over


def resolution(records: list[dict[str, Any]], info: dict[str, Any]) -> dict[str, Any]:
    """Exact trimming guidance for a baseline over the review limits; no record is discarded."""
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
    status, over = context(repo)
    if not applies(repo, status):
        return None
    if status["status"] == "current":
        return _bound(status)
    detail = status.get("reason") or reason(status)
    if over:
        action = (f"Shorten the largest requirements with `{EDIT}` (`requirements baseline` lists them), "
                  f"then review the baseline with `{REVIEW}`.")
    else:
        action = f"Review it with `{REVIEW}` and present it with the spec in one owner message."
    raise WorkflowError(f"In feature mode the spec can be approved only against an approved and current "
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
    store = EngineeringStore(repo)
    with store._locked():
        status = _locked_status(store)
        raw = read_file(repo)
        if raw is not None and not usage(raw)["within_limits"]:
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
