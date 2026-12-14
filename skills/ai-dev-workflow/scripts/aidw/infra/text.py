"""Text, hashing, atomic file writes and small helpers."""
from __future__ import annotations

import argparse
import contextlib
import datetime as _dt
import hashlib
import json
import os
import re
import stat
import uuid
from pathlib import Path
from typing import Any, Optional, Sequence

from aidw.errors import WorkflowError
from aidw.infra.evalmemo import invalidate
from aidw.infra.workspace import guard, observe, revision, validate_writer


def now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


def norm(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _root(path: Path) -> Optional[Path]:
    from aidw.constants import RECORDS
    for directory in path.parents:
        if directory.name == RECORDS:
            return directory.parent
    return None


@contextlib.contextmanager
def anchored(path: Path, create: bool = False):
    from aidw.infra.rooted import parent
    from aidw.infra.workspace import current
    root = _root(path)
    if root is None:
        yield str(path), None
        return
    workspace = current()
    if workspace:
        if create and root.resolve() != workspace.root:
            raise WorkflowError("Record destination outside the current workspace.")
        if not create:
            workspace.validate()
    if create:
        validate_writer()
    try:
        with parent(root, path.relative_to(root).as_posix(), create=create) as (_, fd):
            yield str(path) if fd is None else path.name, fd
    except (NotADirectoryError, IsADirectoryError) as exc:
        raise WorkflowError("Unsafe record directory or file.") from exc
    except OSError as exc:
        import errno
        if exc.errno == errno.ELOOP:
            raise WorkflowError("Unsafe record link.") from exc
        raise


def read_bytes(path: Path) -> bytes:
    if _root(path) is None:
        return path.read_bytes()
    from aidw.infra.rooted import _read
    with anchored(path) as (_, fd):
        observe(path)
        return _read(path, fd, 64 << 20)


def remove(path: Path, *, directory: bool = False) -> None:
    with anchored(path) as (name, fd):
        guard(path)
        (os.rmdir if directory else os.unlink)(name, dir_fd=fd)
        observe(path, committed=True)
        invalidate()


def mkdir(path: Path, exist_ok: bool = False) -> None:
    with anchored(path, True) as (name, fd):
        guard(path)
        try:
            os.mkdir(name, mode=0o700, dir_fd=fd)
        except FileExistsError:
            if not exist_ok or not stat.S_ISDIR(os.stat(name, dir_fd=fd, follow_symlinks=False).st_mode):
                raise


def move(path: Path, kept: Path) -> None:
    if kept.parent != path.parent:
        raise WorkflowError("Archive must remain in its directory.")
    with anchored(path) as (name, fd):
        repo = _root(path)
        if repo is not None:
            from aidw.infra.visibility import require_private
            destination = kept.relative_to(repo).as_posix()
            require_private(repo, destination, temporary=path.relative_to(repo).as_posix(),
                            policy=record_policy(repo, destination))
        guard(path)
        guard(kept)
        if os.path.lexists(kept):
            raise WorkflowError("Archive destination changed.")
        os.rename(name, str(kept) if fd is None else kept.name, src_dir_fd=fd, dst_dir_fd=fd)
        observe(kept, committed=True)
        observe(path, committed=True)
        invalidate()


def read_text(path: Path) -> str:
    return norm(read_bytes(path).decode("utf-8", errors="replace"))


def sha256_text(text: str) -> str:
    return hashlib.sha256(norm(text).encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_text(read_text(path))


def write_text(path: Path, text: str) -> None:
    write_bytes(path, text.encode("utf-8"))


def write_bytes(path: Path, data: bytes, *, parent_fd: Optional[int] = None) -> None:
    invalidate()  # a write boundary: a read-only evaluation memoizes nothing after it (F2.5.3 FR-14)
    if parent_fd is None and _root(path) is not None:
        with anchored(path, True) as (_, fd):
            _publish(path, data, fd)
        return
    _publish(path, data, parent_fd)


def record_policy(repo: Path, rel: str) -> Optional[str]:
    from aidw.constants import RECORDS
    from aidw.infra.visibility import _bootstrap
    cfg = repo / RECORDS / "config.json"
    if os.path.lexists(cfg):
        project = load_json(cfg)
        settings = project.get("records") if isinstance(project, dict) else None
        mode = settings.get("commit") if isinstance(settings, dict) else None
        if mode not in ("none", "config-only", "all"):
            raise WorkflowError("Project records privacy policy is missing or uncertain.")
        return mode
    startup = _bootstrap.get()
    if startup and startup[0] == repo:
        return startup[1]
    # Engineering-only stores may exist without task setup. Existing task data
    # must never be mistaken for a new unconfigured project.
    if (rel.startswith(RECORDS + "/tasks/") or (cfg.parent / "PROJECT.md").exists()
            or (cfg.parent / "tasks").exists()):
        raise WorkflowError("Project privacy configuration changed or is missing.")
    return None


def _publish(path: Path, data: bytes, parent_fd: Optional[int]) -> None:
    if parent_fd is None and _root(path) is None and not path.parent.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
    expected = revision(path)
    guard(path, expected=expected)
    suffix = "local.json" if path.name == "ACTIVE" or path.name.endswith(".local.json") else "tmp"
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{uuid.uuid4().hex}.{suffix}")
    temporary = str(tmp) if parent_fd is None else tmp.name
    destination = str(path) if parent_fd is None else path.name
    from aidw.infra.workspace import current
    repo = _root(path)
    workspace = current()
    if repo is not None and (workspace is None or workspace.root == repo.resolve()) and path.name != ".gitignore":
        from aidw.infra.visibility import require_private
        relative = path.relative_to(repo).as_posix()
        policy = None
        if relative == ".ai-dev-workflow/config.json":
            policy = json.loads(data).get("records", {}).get("commit")
            if policy not in ("all", "none", "config-only"):
                raise WorkflowError("A configured records privacy policy is required.")
        mode = policy or record_policy(repo, relative)
    else:
        repo = None
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=parent_fd)
    original = os.fstat(fd)
    replaced = False
    try:
        with os.fdopen(fd, "wb") as handle:
            if repo is not None:
                # Check both exact names after exclusive creation, before any private bytes.
                require_private(repo, relative, temporary=tmp.relative_to(repo).as_posix(), policy=mode)
                if not policy:
                    guard(repo / ".ai-dev-workflow/config.json")
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        if repo is not None:
            if not policy and record_policy(repo, relative) != mode:
                raise WorkflowError("Record privacy policy changed during publication.")
            require_private(repo, relative, temporary=tmp.relative_to(repo).as_posix(), policy=mode)
            if not policy:
                guard(repo / ".ai-dev-workflow/config.json")
        guard(path, expected=expected)
        if parent_fd is not None and not os.path.samestat(os.fstat(parent_fd), path.parent.lstat()):
            raise WorkflowError("Record destination changed during publication.")
        if not os.path.samestat(os.stat(temporary, dir_fd=parent_fd, follow_symlinks=False), original):
            raise WorkflowError("Temporary record changed before publication.")
        if os.path.lexists(path) and not stat.S_ISREG(path.lstat().st_mode):
            raise WorkflowError("Unsafe record destination.")
        if parent_fd is None:
            os.replace(temporary, destination)
        else:
            os.replace(temporary, destination, src_dir_fd=parent_fd, dst_dir_fd=parent_fd)
        replaced = True
        observe(path, committed=True)
        if parent_fd is not None:
            os.fsync(parent_fd)
        elif os.name != "nt":
            directory = os.open(str(path.parent), os.O_RDONLY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
    except BaseException as exc:
        if not replaced:
            try:
                if os.path.samestat(os.stat(temporary, dir_fd=parent_fd, follow_symlinks=False), original):
                    os.unlink(temporary, dir_fd=parent_fd)
            except OSError:
                pass
            raise
        raise WorkflowError(
            f"{path} was replaced, but its directory sync failed; durability is indeterminate. "
            "Inspect the file before retrying."
        ) from exc


def cleanup_orphan_temps(path: Path) -> int:
    """Remove known, dead-writer temps only after the caller validated an existing target under its lock."""
    if os.name == "nt":
        # os.kill(pid, 0) can terminate a Windows process; leave ambiguous temps for inspection.
        return 0
    if not path.is_file():
        return 0
    pattern = re.compile(rf"\.{re.escape(path.name)}\.(\d+)(?:\.[0-9a-f]{{32}})?\.(?:tmp|local\.json)\Z")
    removed = 0
    for candidate in path.parent.iterdir():
        match = pattern.fullmatch(candidate.name)
        if not match:
            continue
        try:
            info = candidate.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                continue
            if hasattr(os, "getuid") and info.st_uid != os.getuid():
                continue
            pid = int(match.group(1))
            if pid <= 0:
                continue
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                pass
            except (PermissionError, OSError):
                continue  # alive or not reliably known
            else:
                continue
            if os.path.samestat(candidate.lstat(), info):
                remove(candidate)
                removed += 1
        except OSError:
            continue
    return removed


def load_json(path: Path) -> Any:
    return json.loads(read_text(path))


def save_json(path: Path, data: Any) -> None:
    write_text(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def short(value: Optional[str], n: int = 8) -> str:
    return (value or "")[:n] or "-"


def bullet_list(items: Sequence[str]) -> str:
    return "\n".join(f"  - {item}" for item in items)


def make_readonly(path: Path) -> None:
    try:
        with anchored(path) as (name, fd):
            guard(path)
            if fd is None:
                if not path.is_symlink():
                    os.chmod(name, 0o444)
            else:
                opened = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
                try:
                    if os.fstat(opened).st_nlink == 1:
                        os.fchmod(opened, 0o444)
                finally:
                    os.close(opened)
    except OSError:
        pass


def clean_session(value: Optional[str]) -> Optional[str]:
    if not value or "${" in value or value.strip() in ("", "none", "null"):
        return None
    return value.strip()


def agent_name(args: argparse.Namespace) -> str:
    return (getattr(args, "agent", None) or os.environ.get("AI_DEV_WORKFLOW_AGENT") or "unknown-agent").strip()
