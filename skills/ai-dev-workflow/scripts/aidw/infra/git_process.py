"""Binary Git protocol with bounded retention, deadline and process containment."""
from __future__ import annotations

import contextlib
import os
import subprocess
import tempfile
import time
from contextvars import ContextVar
from pathlib import Path
from typing import Any, Optional, Sequence

from aidw.errors import WorkflowError
from aidw.infra import process
from aidw.infra.process import _make_containment

LIMIT = 64 << 20
TIMEOUT = 60.0
_deadline: ContextVar[Optional[float]] = ContextVar("git_deadline", default=None)


@contextlib.contextmanager
def deadline(end: float):
    token = _deadline.set(min(end, _end()))
    try:
        yield
    finally:
        _deadline.reset(token)


def _end():
    value = _deadline.get()
    return float("inf") if value is None else value


def invoke(repo: Path, args: Sequence[str], input_text: Optional[str]) -> subprocess.CompletedProcess:
    end = min(time.monotonic() + TIMEOUT, _end())
    argv = ["git", *args]
    proc = None
    group = _make_containment()
    try:
        with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err, contextlib.ExitStack() as stack:
            source: Any = subprocess.DEVNULL
            if input_text is not None:
                data = input_text.encode("utf-8", "surrogateescape")
                if len(data) > LIMIT:
                    raise WorkflowError("Git input exceeds the protocol limit.", 3)
                source = stack.enter_context(tempfile.TemporaryFile())
                source.write(data)
                source.seek(0)
            if time.monotonic() >= end:
                raise WorkflowError("Git observation deadline expired.", 3)
            proc = subprocess.Popen(argv, cwd=str(repo), stdin=source, stdout=out, stderr=err,
                                    env=dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0"), **group.popen_kwargs())
            try:
                try:
                    group.attach(proc)
                except process.ContainmentError:
                    process._kill_started(group, proc)
                    raise
                while True:
                    if os.fstat(out.fileno()).st_size + os.fstat(err.fileno()).st_size > LIMIT:
                        raise WorkflowError("Git output exceeded the protocol limit.", 3)
                    if time.monotonic() >= end:
                        raise WorkflowError("Git observation timed out.", 3)
                    if proc.poll() is not None:
                        if group.members_alive():
                            raise WorkflowError("A Git helper outlived its command.", 3)
                        break
                    time.sleep(.001)
                out.seek(0)
                err.seek(0)
                data = out.read(LIMIT + 1)
                errors = err.read(max(0, LIMIT + 1 - len(data)))
                if len(data) + len(errors) > LIMIT:
                    raise WorkflowError("Git output exceeded the protocol limit.", 3)
                return subprocess.CompletedProcess(argv, proc.returncode, data.decode("utf-8", "surrogateescape"),
                                                   errors.decode("utf-8", "surrogateescape"))
            except BaseException:
                if not process._stop_tree(group, proc, .15):
                    process._emergency_stop(group, proc)
                    raise WorkflowError("Git process cleanup could not be confirmed.", 3) from None
                raise
    except FileNotFoundError:
        raise WorkflowError("git is not installed or not on PATH, or the workspace disappeared.", 3) from None
    except (OSError, process.ContainmentError):
        raise WorkflowError("Unable to execute Git safely.", 3) from None
    finally:
        process._release(proc)
        group.close()
