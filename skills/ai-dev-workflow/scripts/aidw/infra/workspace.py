"""Physical checkout identity. A binding contains no approval or source evidence."""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import stat
from contextvars import ContextVar
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterator, Optional, Tuple

from aidw.errors import WorkflowError
from aidw.infra.rooted import checked


def identity(path: Path) -> Tuple[int, int, int]:
    info = path.lstat()
    if not info.st_ino or stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
        raise WorkflowError("Unsafe workspace identity.")
    return info.st_dev, info.st_ino, int(getattr(info, "st_birthtime", 0) * 1e6)


@dataclass(frozen=True)
class Workspace:
    root: Path
    admin: Path
    common: Path
    generation: str

    @classmethod
    def capture(cls, root: Path) -> Workspace:
        try:
            root = root.absolute()
            if root.resolve(strict=True) != root:
                raise WorkflowError("The workspace path changed.")
            admin = _administrative_dir(root)
            link = admin / "commondir"
            common = admin
            if os.path.lexists(link):
                raw = _lock_bytes(link)
                if not raw:
                    raise WorkflowError("Unsafe shared Git directory locator.")
                common = (admin / os.fsdecode(raw[1]).rstrip("\r\n")).resolve(strict=True)
            for key, expected in (("GIT_COMMON_DIR", common), ("GIT_WORK_TREE", root)):
                if os.environ.get(key) and (root / os.environ[key]).resolve() != expected:
                    raise WorkflowError("Git environment conflicts with the workspace.")
            if os.environ.get("GIT_INDEX_FILE"):
                raise WorkflowError("An alternate Git index cannot establish workspace evidence.")
            parts = [(str(p), identity(p)) for p in (root, root / ".git", admin, common)]
            return cls(root, admin, common, hashlib.sha256(json.dumps(parts).encode()).hexdigest())
        except (OSError, ValueError, RuntimeError) as exc:
            raise WorkflowError("The workspace identity cannot be established.") from exc

    def validate(self) -> None:
        if Workspace.capture(self.root) != self:
            raise WorkflowError("The checkout changed. Reopen the workspace before continuing.")


@dataclass
class _Lease:
    workspace: Workspace
    owner: tuple
    live: bool = True
    revisions: Dict[Path, tuple] = field(default_factory=dict)


_bound: ContextVar[Optional[_Lease]] = ContextVar("workspace_lease", default=None)


def current() -> Optional[Workspace]:
    lease = _bound.get()
    if lease is None:
        return None
    from aidw.infra.evalmemo import owner
    if not lease.live or owner() != lease.owner:
        raise WorkflowError("Expired workspace operation. Rebind the checkout.")
    return lease.workspace


@contextlib.contextmanager
def bind(root: Path) -> Iterator[Workspace]:
    root = root.resolve(strict=True)
    existing = current()
    if existing and existing.root == root:
        existing.validate()
        yield existing
        return
    from aidw.infra.evalmemo import owner
    lease = _Lease(Workspace.capture(root), owner())
    token = _bound.set(lease)
    try:
        yield lease.workspace
    finally:
        lease.live = False
        _bound.reset(token)


def _administrative_dir(repo: Path) -> Path:
    """Resolve the on-disk worktree locator without invoking Git or using its environment overrides."""
    locator = repo.resolve() / ".git"
    info = locator.lstat()
    if stat.S_ISDIR(info.st_mode):
        checked(locator, directory=True)
        target = locator
    else:
        checked(locator, directory=False)
        raw = _lock_bytes(locator)
        if raw is None:
            raise WorkflowError("The workspace Git directory cannot be resolved safely.")
        directive = os.fsdecode(raw[1]).rstrip("\r\n")
        if not directive.startswith("gitdir: ") or not directive[8:] or "\n" in directive or "\0" in directive:
            raise WorkflowError("The workspace Git directory locator is invalid.")
        target = locator.parent / directive[8:]
    admin = target.resolve(strict=True)
    checked(admin, directory=True)
    checked(admin / "HEAD", directory=False)
    override = os.environ.get("GIT_DIR")
    if override and (repo / override).resolve() != admin:
        raise WorkflowError("The Git directory override differs from the workspace locator.")
    return admin


def _lock_bytes(path: Path) -> Optional[Tuple[os.stat_result, bytes]]:
    """Read only small regular lock files; never wait on a FIFO or follow a symlink."""
    try:
        checked(path, directory=False)
        flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(str(path), flags)
        with os.fdopen(fd, "rb") as handle:
            info = os.fstat(handle.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > 4096:
                return None
            data = handle.read(4097)
            if len(data) > 4096:
                return None
            return info, data
    except (OSError, WorkflowError):
        return None


def _owner(path: Path) -> Optional[Dict[str, object]]:
    result = _lock_bytes(path)
    if result is None:
        return None
    try:
        data = json.loads(result[1].decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    return data


_held: ContextVar[tuple] = ContextVar("held_locks", default=())


def validate_held() -> None:
    for path, token in _held.get():
        if (_owner(path) or {}).get("token") != token:
            raise WorkflowError("The active lock changed. Reload the workspace.")


def revision(path: Path) -> tuple:
    """Physical parent and endpoint version. The lock is the cooperating writer barrier."""
    parent = identity(path.parent)
    try:
        info = path.lstat()
    except FileNotFoundError:
        return parent, None
    return parent, (info.st_dev, info.st_ino, info.st_ctime_ns, info.st_mtime_ns, info.st_size, info.st_mode)


def observe(path: Path, *, committed: bool = False) -> None:
    lease = _bound.get()
    if lease and current() and lease.workspace.root in path.parents:
        if committed:
            lease.revisions[path] = revision(path)
        elif path not in lease.revisions:
            lease.revisions[path] = revision(path)


def guard(path: Path, *, expected: Optional[tuple] = None) -> None:
    """Final guard for every rooted mutation, including removal and cleanup."""
    lease = _bound.get()
    validate_writer()
    actual = revision(path)
    if expected is not None and actual != expected:
        raise WorkflowError("Record destination changed during publication.")
    if lease and lease.revisions.get(path, actual) != actual:
        raise WorkflowError("Record or parent changed after collection. Reload before writing.")


def validate_writer() -> None:
    workspace = current()
    if workspace:
        workspace.validate()
    validate_held()
