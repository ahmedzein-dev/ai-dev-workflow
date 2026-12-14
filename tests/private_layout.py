"""Qualification-only POSIX layout. No engine import, CLI, or production selector enables it."""
import hashlib
import json
import os
import secrets
import stat
from contextlib import contextmanager

from aidw.errors import WorkflowError
from aidw.infra.rooted import parent, _read
from aidw.infra.workspace import Workspace, guard, revision, validate_held
from aidw.infra.text import write_bytes, record_policy
from aidw.infra.visibility import require_private
from aidw.store.lock import locked_records
from aidw.store.state import active_path, read_active, load_state, state_path

BASE = "aidw-private/.git/v1"


def private(info, directory=False):
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    if (not kind(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077
            or (not directory and info.st_nlink != 1)):
        raise WorkflowError("Protected storage requires private owner-only access.")


def volume(left, right):
    if left != right:
        raise WorkflowError("Cross-volume staging refused.")


@contextmanager
def location(ws: Workspace):
    """Open each component without following links. Only create in the worktree admin."""
    if os.name != "posix":
        raise WorkflowError("Native protected storage is not qualified.")
    ws.validate()
    flags = os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW
    fd = os.open(ws.admin, flags)
    directory = ws.admin
    try:
        for part in BASE.split("/"):
            try:
                os.mkdir(part, 0o700, dir_fd=fd)
                os.fsync(fd)
            except FileExistsError:
                pass
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
            directory /= part
            private(os.fstat(fd), True)
        ws.validate()
        if not os.path.samestat(os.fstat(fd), directory.lstat()):
            raise WorkflowError("Private parent changed.")
        yield directory, fd
    finally:
        os.close(fd)


def read_optional(directory, fd, name):
    try:
        info = os.stat(name, dir_fd=fd, follow_symlinks=False)
    except FileNotFoundError:
        return None
    private(info)
    return _read(directory / name, fd)


def selected(ws):
    with location(ws) as (d, fd):
        raw = read_optional(d, fd, "ACTIVE")
        if raw is None:
            return None
        record = json.loads(raw)
        if record["generation"] != ws.generation or record["version"] != 1:
            raise WorkflowError("Rebind the workspace and explicitly resume a task.")
        ws.validate()
        return record["pointer"]


def cutover_fixture(ws, task, expected, *, quiescent=False, checkpoint=lambda phase: None):
    """Only for stopped disposable fixtures. Commit by renaming a durable prepared selector."""
    if not quiescent:
        raise WorkflowError("Writers must be quiescent.")
    root = ws.root
    old = active_path(root)
    with locked_records(root, [task], active=True), location(ws) as (d, fd), parent(
            root, ".ai-dev-workflow/ACTIVE") as (_, oldfd):
        volume(os.fstat(fd).st_dev, os.fstat(oldfd).st_dev)
        prepared = read_optional(d, fd, "prepared")
        committed = read_optional(d, fd, "ACTIVE")
        if prepared and committed:
            raise WorkflowError("Conflicting private selectors.")
        state = load_state(root, task)
        if state["status"] != "active":
            raise WorkflowError("The selected task is not active.")
        if committed is not None and not os.path.lexists(old):
            if (selected(ws) or {}).get("task") != task:
                raise WorkflowError("Conflicting committed selection.")
            return
        pointer = read_active(root)
        if not pointer or pointer["task"] != task:
            raise WorkflowError("Conflicting original selection.")
        data = json.dumps(dict(version=1, generation=ws.generation, pointer=pointer,
                               revision=expected, digest=hashlib.sha256(_read(old, oldfd)).hexdigest()),
                          sort_keys=True).encode()

        def validate():
            ws.validate()
            guard(old, expected=expected)
            guard(state_path(root, task))
            if not (os.path.samestat(d.lstat(), os.fstat(fd)) and
                    os.path.samestat(old.parent.lstat(), os.fstat(oldfd))):
                raise WorkflowError("Selector parent changed.")

        validate()
        if committed is None:
            if prepared is None:
                write_bytes(d / "prepared", data, parent_fd=fd)
                checkpoint("prepared")
            if read_optional(d, fd, "prepared") != data or read_optional(d, fd, "ACTIVE") is not None:
                raise WorkflowError("Prepared selection conflicts with the original.")
            validate()
            os.replace("prepared", "ACTIVE", src_dir_fd=fd, dst_dir_fd=fd)
            os.fsync(fd)
            checkpoint("committed")
        if read_optional(d, fd, "ACTIVE") != data:
            raise WorkflowError("Committed selection conflicts with the original.")
        validate()
        os.unlink(old.name, dir_fd=oldfd)
        os.fsync(oldfd)
        checkpoint("retired")


def publish_fixture(ws, dest, expected, payload, task, *, checkpoint=lambda: None):
    """Stage only under private admin. Retain actual visibility policy for the final name."""
    root = ws.root
    rel = dest.relative_to(root).as_posix()
    if not rel.startswith(f".ai-dev-workflow/tasks/{task}/"):
        raise WorkflowError("Unexpected task destination.")
    with locked_records(root, [task]), location(ws) as (d, fd), parent(root, rel) as (_, out):
        volume(os.fstat(fd).st_dev, os.fstat(out).st_dev)
        mode = record_policy(root, rel)
        require_private(root, rel, policy=mode)
        name = secrets.token_hex(16) + ".partial"
        write_bytes(d / name, payload, parent_fd=fd)
        original = revision(d / name)
        checkpoint()
        if record_policy(root, rel) != mode or read_optional(d, fd, name) != payload:
            raise WorkflowError("Staged content or policy changed.")
        require_private(root, rel, policy=mode)
        ws.validate()
        guard(root / ".ai-dev-workflow/config.json")
        guard(dest, expected=expected)
        guard(d / name, expected=original)
        validate_held()
        if not (os.path.samestat(d.lstat(), os.fstat(fd)) and
                os.path.samestat(dest.parent.lstat(), os.fstat(out))):
            raise WorkflowError("Publication parent changed.")
        os.replace(name, dest.name, src_dir_fd=fd, dst_dir_fd=out)
        os.fsync(out)
        os.fsync(fd)


def update_fixture(ws, task, expected, pointer):
    """Update only an already selected, migrated fixture. No implicit adoption."""
    with locked_records(ws.root, [task], active=True), location(ws) as (d, fd):
        if (os.path.lexists(active_path(ws.root)) or (selected(ws) or {}).get("task") != task
                or pointer.get("task") != task or load_state(ws.root, task)["status"] != "active"):
            raise WorkflowError("Conflicting or inactive selection.")
        guard(d / "ACTIVE", expected=expected)
        write_bytes(d / "ACTIVE", json.dumps(dict(version=1, generation=ws.generation, pointer=pointer),
                                              sort_keys=True).encode(), parent_fd=fd)
