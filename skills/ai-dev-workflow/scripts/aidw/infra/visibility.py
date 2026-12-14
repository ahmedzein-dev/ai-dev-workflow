"""Check the effective index and ignore rules for actual private destinations."""
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import List, Optional
from aidw.errors import WorkflowError
from aidw.constants import RECORDS
from aidw.infra.git_process import invoke


_bootstrap: ContextVar[Optional[tuple]] = ContextVar("initializing_records", default=None)


@contextmanager
def initializing(root: Path, policy: str):
    token = _bootstrap.set((root, policy))
    try:
        yield
    finally:
        _bootstrap.reset(token)


def effectively_ignored(repo: Path, paths: List[str]) -> bool:
    raw = "".join(p + "\0" for p in paths)
    proc = invoke(repo, ["check-ignore", "-z", "--stdin"], raw)
    return proc.returncode == 0 and proc.stdout == raw


def require_private(repo: Path, rel: str, *, temporary: Optional[str] = None, policy: Optional[str] = None) -> None:
    """Git visibility only. Confidentiality still depends on filesystem and access policy."""
    mode = policy
    if mode is not None and mode not in ("all", "none", "config-only"):
        raise WorkflowError("Cannot determine the configured records policy.")
    if (mode == "none" or mode == "config-only" and rel.startswith(RECORDS + "/tasks/")
            or rel.startswith(RECORDS + "/.locks/engineering-backups/")
            or rel == RECORDS + "/ACTIVE" or "/.migrate-backup/" in rel or rel.endswith(".local.json")):
        private = [rel]
        if temporary:
            private.append(temporary)
        if not effectively_ignored(repo, private):
            raise WorkflowError("Private record is tracked or not effectively ignored. Check the index and ignore rules.")
