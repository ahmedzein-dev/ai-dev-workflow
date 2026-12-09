"""Requirement baseline: size bound, derived target status, report and spec-approval binding."""
from __future__ import annotations

from typing import Any, Optional

from aidw.errors import WorkflowError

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
