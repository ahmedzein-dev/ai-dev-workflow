"""Bounded, safe reads of the project's tool-version metadata files (data only; nothing is executed)."""
from __future__ import annotations

import os
import stat
from pathlib import Path
from typing import Dict, Sequence, Tuple


def read_metadata_file(repo: Path, name: str, limit: int) -> Tuple[str, str]:
    """`('text', content)`, `('unavailable', reason)`, or `('absent', '')` when the project has no such file.
    Only an ordinary file directly inside the project is read: a link, directory or device is unavailable, at most
    64 KiB is read (one byte more is detected), and the content must be UTF-8."""
    path = repo / name
    try:
        info = path.lstat()
    except FileNotFoundError:
        return "absent", ""
    except OSError:
        return "unavailable", "the file cannot be inspected"
    if not stat.S_ISREG(info.st_mode):
        return "unavailable", "not an ordinary file (a link, directory or device is never read)"
    if info.st_size > limit:
        return "unavailable", "larger than the read limit"
    try:
        fd = os.open(str(path), os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    except OSError:
        return "unavailable", "the file cannot be opened"
    try:
        if not os.path.samestat(info, os.fstat(fd)):
            return "unavailable", "the file changed while it was opened"
        with os.fdopen(fd, "rb", closefd=False) as handle:
            raw = handle.read(limit + 1)
    except OSError:
        return "unavailable", "the file cannot be read"
    finally:
        os.close(fd)
    if len(raw) > limit:
        return "unavailable", "larger than the read limit"
    try:
        return "text", raw.decode("utf-8")
    except UnicodeDecodeError:
        return "unavailable", "not valid UTF-8"


def read_project_metadata(repo: Path, names: Sequence[str], limit: int) -> Dict[str, Tuple[str, str]]:
    """Every known metadata file that exists in the project, read once."""
    found: Dict[str, Tuple[str, str]] = {}
    for name in names:
        kind, payload = read_metadata_file(repo, name, limit)
        if kind != "absent":
            found[name] = (kind, payload)
    return found

