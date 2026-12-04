"""Bounded, read-only manifest access for repository discovery.

On POSIX, each path segment is opened relative to the preceding directory
handle without following symlinks. Platforms without that guarantee return no
content; callers may still report path-only, uncertain evidence.
"""
from __future__ import annotations

import os
import stat
from pathlib import Path, PurePosixPath
from typing import Optional


MAX_MANIFEST_BYTES = 256 * 1024


def _read_bytes(fd: int, max_bytes: Optional[int], errors: str, normalize: bool = True) -> Optional[str]:
    metadata = os.fstat(fd)
    if not stat.S_ISREG(metadata.st_mode) or (max_bytes is not None and metadata.st_size > max_bytes):
        return None
    parts = []
    remaining = None if max_bytes is None else max_bytes + 1
    while remaining is None or remaining > 0:
        part = os.read(fd, 65536 if remaining is None else min(65536, remaining))
        if not part:
            break
        parts.append(part)
        if remaining is not None:
            remaining -= len(part)
    data = b"".join(parts)
    if max_bytes is not None and len(data) > max_bytes:
        return None
    text = data.decode("utf-8", errors=errors)
    return text.replace("\r\n", "\n").replace("\r", "\n") if normalize else text


def _read_windows(repo: Path, rel: str, max_bytes: Optional[int], errors: str,
                  probe_only: bool, normalize: bool = True) -> Optional[str]:
    """Verify the opened handle's final path before reading any bytes."""
    import ctypes
    import msvcrt

    expected = os.path.normcase(os.path.normpath(str(repo.resolve() / Path(rel))))
    fd = os.open(str(repo / Path(rel)), os.O_RDONLY | getattr(os, "O_BINARY", 0))
    try:
        kernel = getattr(ctypes, "windll").kernel32
        get_path = kernel.GetFinalPathNameByHandleW
        get_path.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32]
        get_path.restype = ctypes.c_uint32
        handle = getattr(msvcrt, "get_osfhandle")(fd)
        buffer = ctypes.create_unicode_buffer(32768)
        length = get_path(handle, buffer, len(buffer), 0)
        if not length or length >= len(buffer):
            return None
        actual = buffer.value
        if actual.startswith("\\\\?\\UNC\\"):
            actual = "\\\\" + actual[8:]
        elif actual.startswith("\\\\?\\"):
            actual = actual[4:]
        if os.path.normcase(os.path.normpath(actual)) != expected:
            return None
        if probe_only:
            return "" if stat.S_ISREG(os.fstat(fd).st_mode) else None
        return _read_bytes(fd, max_bytes, errors, normalize)
    finally:
        os.close(fd)


def valid_relative_path(rel: str) -> bool:
    path = PurePosixPath(rel)
    return bool(rel) and all(char.isprintable() for char in rel) and not path.is_absolute() and \
        ":" not in rel and "\\" not in rel and all(
        segment not in ("", ".", "..") for segment in rel.split("/")) and "\x00" not in rel


def read_manifest(repo: Path, rel: str, max_bytes: Optional[int] = MAX_MANIFEST_BYTES,
                  errors: str = "replace", probe_only: bool = False, normalize: bool = True) -> Optional[str]:
    """Return bounded UTF-8 regular-file content, or None if inspection is unsafe."""
    if not valid_relative_path(rel):
        return None
    if os.name == "nt":
        try:
            return _read_windows(repo, rel, max_bytes, errors, probe_only, normalize)
        except (OSError, UnicodeDecodeError, ValueError):
            return None
    if not hasattr(os, "O_NOFOLLOW"):
        return None
    flags = os.O_RDONLY | os.O_NOFOLLOW
    directory_flags = flags | getattr(os, "O_DIRECTORY", 0)
    handles = []
    try:
        root = os.open(str(repo.resolve()), directory_flags)
        handles.append(root)
        parent = root
        segments = rel.split("/")
        for segment in segments[:-1]:
            parent = os.open(segment, directory_flags, dir_fd=parent)
            handles.append(parent)
            if not stat.S_ISDIR(os.fstat(parent).st_mode):
                return None
        fd = os.open(segments[-1], flags | getattr(os, "O_NONBLOCK", 0), dir_fd=parent)
        handles.append(fd)
        if probe_only:
            return "" if stat.S_ISREG(os.fstat(fd).st_mode) else None
        return _read_bytes(fd, max_bytes, errors, normalize)
    except (OSError, UnicodeDecodeError, ValueError):
        return None
    finally:
        for fd in reversed(handles):
            os.close(fd)


def probe_manifest(repo: Path, rel: str) -> bool:
    """Check eligible regular-file presence using the same verified handle, without reading."""
    return read_manifest(repo, rel, probe_only=True) is not None
