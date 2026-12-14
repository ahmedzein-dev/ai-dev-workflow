"""Observing the project's tool-version metadata and HEAD once (reads files and asks git; starts nothing else)."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

from aidw.core import environment as environment_core
from aidw.infra.gitutil import git_proc
from aidw.store.metadata import read_project_metadata


def observe_environment(repo: Path) -> Optional[Dict[str, Any]]:
    """HEAD and project metadata as observed now. Never raises and never drops the object (TD-51): a failure is
    recorded as an unavailable entry with a reason, so absence of data is never mistaken for a project without it."""
    unavailable = {"environment": {"unavailable": "the project metadata could not be read", "source": "engine",
                                   "basis": environment_core.BASIS}}
    try:
        from aidw.infra.evalmemo import memoized
        from aidw.infra.gitutil import _oid

        def revision():
            proc = git_proc(repo, ["rev-parse", "--verify", "-q", "HEAD"])
            return proc.stdout.strip() if not proc.returncode and _oid(proc.stdout.strip()) else None
        head = memoized("head", repo, revision)
    except Exception:
        head = None
    try:
        tools = environment_core.tools_from(read_project_metadata(repo, environment_core.FILES,
                                                                  environment_core.MAX_FILE_BYTES))
    except Exception:  # evidence is additive: never let it stop a check from being recorded
        tools = unavailable
    try:
        return environment_core.environment_record(head, tools)
    except Exception:
        return {"captured": environment_core.CAPTURED, "head": None, "os": "unknown", "engine_python": "unknown",
                "tools": unavailable}
