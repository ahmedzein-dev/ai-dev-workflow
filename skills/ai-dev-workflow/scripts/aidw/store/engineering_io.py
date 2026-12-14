"""Rooted per-file I/O for the engineering store."""
from __future__ import annotations

import os as os  # compatibility for callers injecting durability failures
from pathlib import Path
from typing import Optional

from aidw.errors import WorkflowError
from aidw.infra.evalmemo import invalidate
from aidw.infra.text import write_bytes
from aidw.infra.workspace import observe, validate_writer
from aidw.infra.rooted import checked as checked, parent, _read, MAX_FILE


def read(repo: Path, rel: str) -> Optional[bytes]:
    try:
        with parent(repo, rel) as (path, fd):
            observe(path)
            return _read(path, fd)
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise WorkflowError("Engineering file cannot be accessed safely.") from exc


def replace(repo: Path, rel: str, value: bytes, expected: Optional[bytes]) -> None:
    invalidate()  # a write boundary (F2.5.3 FR-14)
    if len(value) > MAX_FILE:
        raise WorkflowError("Engineering file exceeds its size limit.")
    try:
        validate_writer()
        with parent(repo, rel, create=True) as (path, fd):
            try:
                current = _read(path, fd)
            except FileNotFoundError:
                current = None
            if current != expected:
                raise WorkflowError("Engineering file changed since reading it; reload before updating.")
            write_bytes(path, value, parent_fd=fd)
    except OSError as exc:
        raise WorkflowError("Engineering file replacement failed before completion.") from exc


def decode(data: bytes) -> str:
    try:
        return data.decode("utf-8")
    except UnicodeError as exc:
        raise WorkflowError("Engineering file is not valid UTF-8.") from exc
