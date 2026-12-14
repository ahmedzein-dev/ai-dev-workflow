"""Local task and ACTIVE locks. They serialize writers, not multi-file transactions."""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import socket
import stat
import time
import uuid
from pathlib import Path
from typing import Dict, Iterator, Optional, Sequence, Tuple

from aidw.errors import WorkflowError
from aidw.infra.workspace import Workspace, bind, _held, _owner, _lock_bytes, _administrative_dir
from aidw.infra.rooted import parent, _read as rooted_read
from aidw.infra.evalmemo import computing, invalidate
from aidw.store.config import records_dir
from aidw.store.engineering_io import checked

_HOST = socket.gethostname()
_WAIT_SECONDS = 3.0
_POLL_SECONDS = 0.05
_RUNTIME = "aidw-locks-v2"


def _lock_path(repo: Path, task: Optional[str]) -> Path:
    return _administrative_dir(repo) / _RUNTIME / ".git" / _lock_name(task)


def _lock_name(task: Optional[str]) -> str:
    name = "active" if task is None else "task-" + hashlib.sha256(task.encode("utf-8")).hexdigest()
    return name + ".lock"


def _legacy_quiescent(repo: Path, admin: Path) -> None:
    for name in ("aidw-config.lock", "aidw-config.lock.recovery"):
        try:
            (admin / name).lstat()
        except FileNotFoundError:
            continue
        raise WorkflowError("Stop the previous engine and resolve its configuration lock before cutover.")
    legacy = records_dir(repo) / ".locks"
    try:
        checked(legacy, directory=True)
    except FileNotFoundError:
        return
    with os.scandir(legacy) as entries:
        for index, item in enumerate(entries):
            if index >= 4096 or item.name.endswith((".lock", ".recovery")):
                raise WorkflowError("Stop the previous engine and resolve legacy locks before cutover.")


@contextlib.contextmanager
def _protected_lock_directory(repo: Path, *, shared: Optional[Path] = None) -> Iterator[Path]:
    """Use one physical administrative namespace for this worktree.

    The reserved .git component cannot be put in a Git tree even when the administrative
    directory itself is inside a checkout. No tracked configuration chooses the namespace.
    """
    from aidw.store import windows_logs

    with contextlib.ExitStack() as handles:
        try:
            try:
                checked(records_dir(repo), directory=True)
            except FileNotFoundError:
                pass
            admin = shared or _administrative_dir(repo)
            runtime = admin / _RUNTIME
            namespace = runtime / ".git"
            parents = (*reversed(admin.parents), admin)
            if os.name == "nt":
                for parent_path in parents:
                    handles.enter_context(windows_logs.hold_directory(parent_path))
            else:
                for parent_path in parents:
                    info = parent_path.lstat()
                    if (not stat.S_ISDIR(info.st_mode) or info.st_uid not in (0, os.getuid())
                            or (info.st_mode & 0o022 and not (info.st_uid == 0 and info.st_mode & stat.S_ISVTX))):
                        raise WorkflowError("The workspace lock ancestry cannot be protected.")
            try:
                checked(namespace, directory=True)
            except FileNotFoundError:
                _legacy_quiescent(repo, admin)
            for path in (runtime, namespace):
                try:
                    if os.name == "nt":
                        if not path.exists():
                            windows_logs.create_directory(path)
                    else:
                        path.mkdir(mode=0o700)
                except FileExistsError:
                    pass
                checked(path, directory=True)
                if os.name == "nt":
                    handles.enter_context(windows_logs.protected_path(path, directory=True))
                else:
                    info = path.lstat()
                    if info.st_uid != os.getuid() or info.st_mode & 0o077:
                        raise WorkflowError("The workspace lock directory is not private to its owner.")
        except (OSError, ValueError, windows_logs.UnsafeLogAccess):
            raise WorkflowError("The protected workspace lock directory could not be established.") from None
        yield namespace


def _identity(path: Path) -> Optional[Tuple[int, int, int, int, bytes]]:
    result = _lock_bytes(path)
    if result is None:
        return None
    info, data = result
    return (info.st_dev, info.st_ino, info.st_mtime_ns, info.st_size, data)


def _dead_same_host(owner: Optional[Dict[str, object]]) -> bool:
    if not owner or owner.get("host") != _HOST:
        return False
    pid = owner.get("pid")
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
        return False
    if os.name == "nt":
        # On Windows os.kill(pid, 0) can terminate the process. Treat liveness as unknown.
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    except (PermissionError, OSError):
        return False
    return False  # live or PID reused: never steal


def _can_probe_stale() -> bool:
    """Windows liveness is unknown and probing can block the owner's unlink."""
    return os.name != "nt"


def _create(path: Path, data: Dict[str, object]) -> bool:
    try:
        fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return False
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, separators=(",", ":"))
            handle.flush()
            os.fsync(handle.fileno())
    except BaseException:
        # A partial lock is intentionally left for inspection; it must not be stolen as "stale".
        raise
    return True


def _release(path: Path, token: str) -> None:
    owner = _owner(path)
    if owner and owner.get("token") == token:
        path.unlink()


def _recover_stale(path: Path) -> bool:
    observed = _identity(path)
    owner = _owner(path)
    if observed is None or not _dead_same_host(owner):
        return False
    guard = path.with_name(path.name + ".recovery")
    guard_token = uuid.uuid4().hex
    guard_data: Dict[str, object] = {
        "token": guard_token, "pid": os.getpid(), "host": _HOST, "created": time.time(),
    }
    if not _create(guard, guard_data):
        return False
    try:
        # Cooperating writers check the guard before and after acquisition. Recheck both identity
        # and owner under it, so two concurrent recoverers cannot delete a newly acquired lock.
        if _identity(path) != observed or not _dead_same_host(_owner(path)):
            return False
        path.unlink()
        return True
    finally:
        _release(guard, guard_token)


@contextlib.contextmanager
def _acquire(path: Path, timeout: float, label: str) -> Iterator[None]:
    path.parent.mkdir(parents=True, exist_ok=True)
    token = uuid.uuid4().hex
    data: Dict[str, object] = {"token": token, "pid": os.getpid(), "host": _HOST, "created": time.time()}
    guard = path.with_name(path.name + ".recovery")
    deadline = time.monotonic() + timeout
    while True:
        if not os.path.lexists(guard) and _create(path, data):
            if not os.path.lexists(guard):
                break
            _release(path, token)
        elif _can_probe_stale() and path.exists():
            # Recovery already refuses to infer liveness on Windows. Opening a live
            # lock for that unused probe can prevent its owner from unlinking it.
            _recover_stale(path)
        if time.monotonic() >= deadline:
            owner = _owner(path) if _can_probe_stale() else None
            who = "same-host process" if owner and owner.get("host") == _HOST else "unknown owner"
            raise WorkflowError(
                f"Timed out waiting for the AIDevWorkflow {label} lock ({who}). "
                f"Inspect {path} and check for a live writer before removing it; "
                "an uncertain lock needs manual inspection."
            )
        time.sleep(_POLL_SECONDS)
    held = _held.set((*_held.get(), (path, token)))
    try:
        yield
    finally:
        _held.reset(held)
        _release(path, token)


@contextlib.contextmanager
def locked_project_config(repo: Path) -> Iterator[None]:
    """Use the worktree's protected namespace, including before project setup."""
    with bind(repo) as workspace, _protected_lock_directory(repo) as directory:
        with _acquire(directory / "config.lock", _WAIT_SECONDS, "project configuration"):
            workspace.validate()
            yield


@contextlib.contextmanager
def locked_records(repo: Path, tasks: Sequence[str] = (), *, active: bool = False,
                   timeout: float = _WAIT_SECONDS) -> Iterator[None]:
    """Acquire ACTIVE first, then distinct task locks in slug order; release in reverse."""
    if not computing():  # a lock taken inside a memoized read only reads
        invalidate()
    with contextlib.ExitStack() as stack:
        if active or tasks:
            deadline = time.monotonic() + timeout
            workspace = stack.enter_context(bind(repo))
            directory = stack.enter_context(_protected_lock_directory(repo))
            if active:
                stack.enter_context(_acquire(directory / _lock_name(None), max(0., deadline - time.monotonic()), "ACTIVE"))
            for task in sorted(set(tasks)):
                stack.enter_context(_acquire(directory / _lock_name(task), max(0., deadline - time.monotonic()), f"task '{task}'"))
            workspace.validate()
        yield


@contextlib.contextmanager
def exclude_resource(repo: Path):
    """One resource shared by all linked worktrees. Never lock the replaceable exclude inode."""
    ws = Workspace.capture(repo.resolve())
    with _protected_lock_directory(repo, shared=ws.common) as directory:
        with _acquire(directory / "exclude.lock", 10, "shared exclude"):
            ws.validate()
            with parent(ws.common, "info/exclude", create=True) as (path, fd):
                try:
                    data = rooted_read(path, fd)
                except FileNotFoundError:
                    data = b""
                yield ws, path, fd, data
