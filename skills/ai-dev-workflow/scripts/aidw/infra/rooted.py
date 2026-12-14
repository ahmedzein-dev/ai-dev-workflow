"""Handle-relative directory traversal and bounded regular-file reads."""
from __future__ import annotations

import contextlib
import os
import stat
from pathlib import Path
from typing import Iterator, Optional

from aidw.errors import WorkflowError
MAX_FILE = 2_000_000
REPARSE_POINT = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)


def checked(path: Path, *, directory: bool) -> None:
    st = path.lstat()
    allowed = stat.S_ISDIR(st.st_mode) if directory else stat.S_ISREG(st.st_mode)
    if not allowed or getattr(st, "st_file_attributes", 0) & REPARSE_POINT:
        raise WorkflowError("Unsafe engineering path: expected an ordinary directory or file without links.")


@contextlib.contextmanager
def parent(repo: Path, rel: str, *, create: bool = False) -> Iterator[tuple[Path, Optional[int]]]:
    parts = rel.split("/")
    if any(not part or part in (".", "..") or any(c in part for c in "\\:\x00") for part in parts):
        raise WorkflowError("Invalid engineering path.")
    path = repo.joinpath(*parts)
    if os.name == "nt":
        from aidw.infra.windows_paths import hold_directory
        with contextlib.ExitStack() as handles:
            current = repo
            handles.enter_context(hold_directory(current))
            for part in parts[:-1]:
                current /= part
                if create:
                    current.mkdir(exist_ok=True)
                checked(current, directory=True)
                handles.enter_context(hold_directory(current))
            yield path, None
        return
    if not hasattr(os, "O_NOFOLLOW"):
        raise WorkflowError("Engineering storage requires safe directory handles on this platform.")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    with contextlib.ExitStack() as stack:
        fd = os.open(str(repo), flags)
        stack.callback(os.close, fd)
        for part in parts[:-1]:
            if create:
                try:
                    os.mkdir(part, mode=0o700, dir_fd=fd)
                except FileExistsError:
                    pass
                else:
                    os.fsync(fd)
            fd = os.open(part, flags, dir_fd=fd)
            stack.callback(os.close, fd)
        yield path, fd


def _read(path: Path, fd: Optional[int], limit: int = MAX_FILE) -> bytes:
    if fd is None:
        checked(path, directory=False)
        name = str(path)
        flags = getattr(os, "O_BINARY", 0)
    else:
        name = path.name
        flags = os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(name, os.O_RDONLY | flags, dir_fd=fd), "rb") as handle:
        st = os.fstat(handle.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_size > limit:
            raise WorkflowError("Engineering file exceeds its size limit or is not regular.")
        result = handle.read(limit + 1)
        if len(result) > limit:
            raise WorkflowError("Engineering file exceeds its size limit.")
        return result
