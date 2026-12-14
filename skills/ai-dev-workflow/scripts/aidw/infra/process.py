"""Run an external program contained in its own process group or job (contract C5).

`run_process` is the engine's one subprocess entry point for check commands (and, later, signing tools). It
never uses a shell, never lets a program block on a full output pipe (output goes to anonymous temporary
files), stops the whole process tree on timeout, terminates leftover group members after a normal exit, and
fails closed: if containment or cleanup cannot be established the result carries an `error` and is never a
trustworthy success. It reads no keys or passphrases and never puts `argv`, `env` or `input_text` into an
error text.
"""
from __future__ import annotations

import hashlib
import locale
import math
import os
import signal as _signal
import subprocess
import tempfile
import time
from dataclasses import dataclass
from typing import IO, Any, Dict, Mapping, Optional, Sequence, Tuple

DEFAULT_MAX_OUTPUT_BYTES = 32 * 1024 * 1024
DEFAULT_KILL_GRACE_S = 5.0
MIN_MAX_OUTPUT_BYTES = 4096
MAX_MAX_OUTPUT_BYTES = 1 << 30
MAX_TIMEOUT_S = 604800
MAX_GRACE_S = 300
MAX_INPUT_BYTES = 1 << 20
HEAD_BYTES = 1 << 20
CONFIRM_WAIT_S = 2.0
_BLOCK = 65536
_POLL_S = 0.02
IS_WINDOWS = os.name == "nt"

CONTAINMENT_ERROR = "the process could not be contained"
CLEANUP_ERROR = "the process tree could not be stopped completely"
TEMP_ERROR = "temporary output files could not be created"
READ_ERROR = "the output could not be read"


@dataclass(frozen=True)
class ProcessResult:
    returncode: Optional[int]
    signal: Optional[int]
    timed_out: bool
    leftover_terminated: bool
    cleanup_failed: bool
    error: Optional[str]
    output: str
    output_truncated: bool
    output_bytes: int
    output_sha256: Optional[str]
    duration_s: float


class ContainmentError(Exception):
    """Containment or cleanup could not be established or confirmed."""


# ---------------------------------------------------------------------------------------------- validation


def _is_real(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _validate(argv: Any, cwd: Any, env: Any, timeout: Any, input_text: Any, max_output_bytes: Any,
              kill_grace_s: Any) -> None:
    """One rule for every parameter. Messages name the parameter, never an argv, env or input value."""
    if not isinstance(argv, list) or not argv or not all(isinstance(a, str) for a in argv) or not argv[0]:
        raise ValueError("argv must be a non-empty list of strings that starts with the program name")
    if not isinstance(cwd, (str, os.PathLike)) or not os.path.isdir(cwd):
        raise ValueError("cwd must be an existing directory")
    if env is not None and (not isinstance(env, Mapping)
                            or not all(isinstance(k, str) and isinstance(v, str) for k, v in env.items())):
        raise ValueError("env must map strings to strings")
    if not _is_real(timeout) or not 0 < timeout <= MAX_TIMEOUT_S:
        raise ValueError(f"timeout must be a number greater than 0 and at most {MAX_TIMEOUT_S} seconds")
    if isinstance(max_output_bytes, bool) or not isinstance(max_output_bytes, int) \
            or not MIN_MAX_OUTPUT_BYTES <= max_output_bytes <= MAX_MAX_OUTPUT_BYTES:
        raise ValueError(f"max_output_bytes must be an integer from {MIN_MAX_OUTPUT_BYTES} to {MAX_MAX_OUTPUT_BYTES}")
    if not _is_real(kill_grace_s) or not 0 <= kill_grace_s <= MAX_GRACE_S:
        raise ValueError(f"kill_grace_s must be a number from 0 to {MAX_GRACE_S}")
    if input_text is not None:
        if not isinstance(input_text, str):
            raise ValueError("input_text must be a string")
        if len(input_text.encode("utf-8", errors="surrogatepass")) > MAX_INPUT_BYTES:
            raise ValueError(f"input_text must be at most {MAX_INPUT_BYTES} bytes")


# ---------------------------------------------------------------------------------------------- temporary files


def _temp_file() -> IO[bytes]:
    """An anonymous, owner-only temporary file (unlinked or delete-on-close)."""
    return tempfile.TemporaryFile(mode="w+b", buffering=0)  # noqa: SIM115 - closed by the caller in a finally


def _decode(data: Any) -> str:
    """Decode a bytes-like object (UTF-8, falling back to the locale encoding with replacement) without copying it."""
    view = memoryview(data)
    try:
        return str(view, "utf-8")
    except UnicodeDecodeError:
        return str(view, locale.getpreferredencoding(False), errors="replace")


def _file_size(handle: IO[bytes]) -> int:
    return os.fstat(handle.fileno()).st_size


def _read_range(files: Sequence[IO[bytes]], sizes: Sequence[int], start: int, length: int) -> bytearray:
    """Bytes [start, start + length) of the logical stream: the files concatenated in order. Read straight into
    one preallocated buffer, so only one copy of the range is ever held."""
    buffer = bytearray(length)
    view = memoryview(buffer)
    filled = 0
    offset = 0
    for handle, size in zip(files, sizes):
        lo, hi = max(start, offset), min(start + length, offset + size)
        if lo < hi:
            handle.seek(lo - offset)
            remaining = hi - lo
            while remaining:
                count = handle.readinto(view[filled:filled + min(_BLOCK * 16, remaining)])  # type: ignore[attr-defined]
                if not count:
                    raise OSError("unexpected end of the output file")
                filled += count
                remaining -= count
        offset += size
    view.release()
    return buffer if filled == length else buffer[:filled]


def _head_end(data: bytearray) -> int:
    """Length of `data` without an incomplete trailing UTF-8 sequence (at most three bytes), so the cut is on a
    character boundary."""
    for cut in range(1, min(4, len(data)) + 1):
        byte = data[-cut]
        if byte < 0x80:
            return len(data)
        if byte >= 0xC0:
            need = 2 if byte < 0xE0 else 3 if byte < 0xF0 else 4
            return len(data) if cut >= need else len(data) - cut
    return len(data)


def _tail_start(data: bytearray) -> int:
    """Index of the first byte of `data` after at most three leading UTF-8 continuation bytes."""
    index = 0
    while index < min(3, len(data)) and 0x80 <= data[index] < 0xC0:
        index += 1
    return index


def _read_output(out: IO[bytes], err: IO[bytes], cap: int) -> Tuple[str, bool, int, str]:
    """(retained text, truncated, total bytes, sha256 of the whole output) without holding the whole output."""
    files = (out, err)
    sizes = (_file_size(out), _file_size(err))
    total = sum(sizes)
    digest = hashlib.sha256()
    for handle, size in zip(files, sizes):
        handle.seek(0)
        remaining = size
        while remaining:
            block = handle.read(min(_BLOCK, remaining))
            if not block:
                raise OSError("unexpected end of the output file")
            digest.update(block)
            remaining -= len(block)
    if total <= cap:
        text = "".join(_decode(_read_range((handle,), (size,), 0, size)) for handle, size in zip(files, sizes))
        return text, False, total, digest.hexdigest()
    head_len = min(HEAD_BYTES, cap // 4)
    tail_len = cap - head_len
    head_buf = _read_range(files, sizes, 0, head_len)
    head_end = _head_end(head_buf)
    head_text = _decode(memoryview(head_buf)[:head_end])
    del head_buf
    tail_buf = _read_range(files, sizes, total - tail_len, tail_len)
    tail_begin = _tail_start(tail_buf)
    tail_text = _decode(memoryview(tail_buf)[tail_begin:])
    omitted = total - head_end - (tail_len - tail_begin)
    del tail_buf
    marker = f"\n[... {omitted} bytes omitted from the retained output ...]\n"
    return head_text + marker + tail_text, True, total, digest.hexdigest()


# ---------------------------------------------------------------------------------------------- containment


class _PosixContainment:
    """A new session, so the program leads its own process group that is signalled as a whole."""

    def __init__(self) -> None:
        self._pgid: Optional[int] = None

    def popen_kwargs(self) -> Dict[str, Any]:
        return {"start_new_session": True}

    def attach(self, proc: "subprocess.Popen[bytes]") -> None:
        self._pgid = proc.pid

    def soft_stop(self) -> None:
        self._signal(_signal.SIGTERM)

    def hard_stop(self) -> None:
        self._signal(getattr(_signal, "SIGKILL", _signal.SIGTERM))

    def _signal(self, number: int) -> None:
        if self._pgid is None:
            return
        try:
            os.killpg(self._pgid, number)
        except ProcessLookupError:
            return
        except OSError as exc:
            raise ContainmentError("the process group could not be signalled") from exc

    def members_alive(self) -> bool:
        if self._pgid is None:
            return False
        try:
            os.killpg(self._pgid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        except OSError as exc:
            raise ContainmentError("the process group could not be checked") from exc
        return True

    def close(self) -> None:
        return None


class _WindowsContainment:
    """A job object with kill-on-close. The program is created suspended and resumed only after it is in the job,
    so it can execute no instruction and start no child outside the job."""

    CREATE_SUSPENDED = 0x00000004
    KILL_ON_JOB_CLOSE = 0x00002000

    def __init__(self) -> None:
        self._job: Any = None
        self._kernel: Any = None
        self._ntdll: Any = None

    def popen_kwargs(self) -> Dict[str, Any]:
        flags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x200) | self.CREATE_SUSPENDED
        return {"creationflags": flags}

    def _api(self) -> None:
        import ctypes
        from ctypes import wintypes
        if self._kernel is not None:
            return
        try:
            kernel = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined,unused-ignore]
            ntdll = ctypes.WinDLL("ntdll")  # type: ignore[attr-defined,unused-ignore]
            kernel.CreateJobObjectW.restype = wintypes.HANDLE
            kernel.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
            kernel.SetInformationJobObject.restype = wintypes.BOOL
            kernel.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
            kernel.QueryInformationJobObject.restype = wintypes.BOOL
            kernel.QueryInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID,
                                                         wintypes.DWORD, wintypes.LPVOID]
            kernel.AssignProcessToJobObject.restype = wintypes.BOOL
            kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
            kernel.TerminateJobObject.restype = wintypes.BOOL
            kernel.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
            kernel.CloseHandle.restype = wintypes.BOOL
            kernel.CloseHandle.argtypes = [wintypes.HANDLE]
            ntdll.NtResumeProcess.restype = ctypes.c_long
            ntdll.NtResumeProcess.argtypes = [wintypes.HANDLE]
        except (OSError, AttributeError) as exc:
            raise ContainmentError(CONTAINMENT_ERROR) from exc
        self._kernel, self._ntdll = kernel, ntdll

    def attach(self, proc: "subprocess.Popen[bytes]") -> None:
        """Create the job, assign the suspended process, then resume it. Any failure raises ContainmentError."""
        import ctypes
        from ctypes import wintypes
        self._api()
        kernel = self._kernel

        class BasicLimit(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                        ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                        ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                        ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                        ("SchedulingClass", wintypes.DWORD)]

        class IoCounters(ctypes.Structure):
            _fields_ = [(name, ctypes.c_uint64) for name in (
                "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
                "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

        class ExtendedLimit(ctypes.Structure):
            _fields_ = [("BasicLimitInformation", BasicLimit), ("IoInfo", IoCounters),
                        ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                        ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

        job = kernel.CreateJobObjectW(None, None)
        if not job:
            raise ContainmentError(CONTAINMENT_ERROR)
        self._job = job
        info = ExtendedLimit()
        info.BasicLimitInformation.LimitFlags = self.KILL_ON_JOB_CLOSE
        if not kernel.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)):
            raise ContainmentError(CONTAINMENT_ERROR)
        handle = int(getattr(proc, "_handle"))
        if not kernel.AssignProcessToJobObject(job, handle):
            raise ContainmentError(CONTAINMENT_ERROR)
        if self._ntdll.NtResumeProcess(handle) != 0:
            raise ContainmentError(CONTAINMENT_ERROR)

    def soft_stop(self) -> None:
        self.hard_stop()

    def hard_stop(self) -> None:
        if self._job is None:
            return
        if not self._kernel.TerminateJobObject(self._job, 1):
            raise ContainmentError("the job could not be terminated")

    def members_alive(self) -> bool:
        if self._job is None:
            return False
        import ctypes
        from ctypes import wintypes

        class Accounting(ctypes.Structure):
            _fields_ = [("TotalUserTime", ctypes.c_int64), ("TotalKernelTime", ctypes.c_int64),
                        ("ThisPeriodTotalUserTime", ctypes.c_int64), ("ThisPeriodTotalKernelTime", ctypes.c_int64),
                        ("TotalPageFaultCount", wintypes.DWORD), ("TotalProcesses", wintypes.DWORD),
                        ("ActiveProcesses", wintypes.DWORD), ("TotalTerminatedProcesses", wintypes.DWORD)]

        info = Accounting()
        if not self._kernel.QueryInformationJobObject(self._job, 1, ctypes.byref(info), ctypes.sizeof(info), None):
            raise ContainmentError("the job could not be checked")
        return info.ActiveProcesses > 0

    def close(self) -> None:
        job, self._job = self._job, None
        if job is not None and self._kernel is not None:
            self._kernel.CloseHandle(job)


def _make_containment() -> Any:
    return _WindowsContainment() if IS_WINDOWS else _PosixContainment()


# ---------------------------------------------------------------------------------------------- the runner


def _wait_empty(cont: Any, proc: "subprocess.Popen[bytes]", seconds: float) -> bool:
    """True when the direct child is reaped and no group or job member remains within `seconds`."""
    deadline = time.monotonic() + seconds
    while True:
        if proc.poll() is not None and not cont.members_alive():
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(_POLL_S)


def _stop_tree(cont: Any, proc: "subprocess.Popen[bytes]", grace: float) -> bool:
    """Stop the whole tree: soft stop, `grace` seconds, hard stop, bounded confirmation. True if confirmed empty.
    Every step is bounded (grace + CONFIRM_WAIT_S in total) and never raises."""
    try:
        cont.soft_stop()
        if _wait_empty(cont, proc, grace):
            return True
        cont.hard_stop()
        return _wait_empty(cont, proc, CONFIRM_WAIT_S)
    except ContainmentError:
        try:
            cont.hard_stop()
        except ContainmentError:
            try:  # last resort: at least the direct child
                proc.kill()
            except OSError:
                pass
        try:
            return _wait_empty(cont, proc, CONFIRM_WAIT_S)
        except ContainmentError:
            return False


def _kill_started(cont: Any, proc: "subprocess.Popen[bytes]") -> bool:
    """Stop a process whose containment failed (it may be suspended): kill it and what can be reached."""
    try:
        cont.hard_stop()
    except ContainmentError:
        pass
    try:
        proc.kill()
    except OSError:
        pass
    try:
        proc.wait(timeout=CONFIRM_WAIT_S)
    except (subprocess.TimeoutExpired, OSError):
        return False
    try:
        return not cont.members_alive()
    except ContainmentError:
        return False


def _emergency_stop(cont: Any, proc: "subprocess.Popen[bytes]") -> None:
    """Best effort when an exception (an interrupt) leaves the normal stop path: never raises, never waits long."""
    try:
        cont.hard_stop()
    except (Exception, KeyboardInterrupt):
        pass
    try:
        proc.kill()
    except (Exception, KeyboardInterrupt):
        pass
    deadline = time.monotonic() + 2
    for _ in range(2):
        try:
            proc.wait(timeout=max(0.0, deadline - time.monotonic()))
            return
        except KeyboardInterrupt:
            continue  # let the original interrupt propagate after a bounded attempt to reap the leader
        except Exception:
            return


def _release(proc: Optional["subprocess.Popen[bytes]"]) -> None:
    """Close the Windows process handle explicitly so repeated runs never accumulate handles."""
    if proc is None or proc.returncode is None:  # a process that may still run keeps its handle open
        return
    handle = getattr(proc, "_handle", None) if IS_WINDOWS else None
    if handle is not None and hasattr(handle, "Close"):
        try:
            handle.Close()
        except OSError:
            pass


def _close_all(files: Sequence[Optional[IO[bytes]]]) -> None:
    for handle in files:
        if handle is not None:
            try:
                handle.close()
            except OSError:
                pass


def run_process(argv: Sequence[str], *, cwd: Any, env: Optional[Mapping[str, str]] = None, timeout: float,
                input_text: Optional[str] = None, max_output_bytes: int = DEFAULT_MAX_OUTPUT_BYTES,
                kill_grace_s: float = DEFAULT_KILL_GRACE_S) -> ProcessResult:
    """Run `argv` (never through a shell) in its own process group or job and return a ProcessResult.

    Raises ValueError for an invalid parameter before anything starts. Every other failure is returned in
    `error` (and `cleanup_failed` when the tree could not be confirmed stopped); a result with an `error` is
    never a successful run."""
    _validate(argv, cwd, env, timeout, input_text, max_output_bytes, kill_grace_s)
    argv = list(argv)
    started = time.monotonic()

    def done(**fields: Any) -> ProcessResult:
        base: Dict[str, Any] = dict(returncode=None, signal=None, timed_out=False, leftover_terminated=False,
                                    cleanup_failed=False, error=None, output="", output_truncated=False,
                                    output_bytes=0, output_sha256=None, duration_s=round(time.monotonic() - started, 3))
        base.update(fields)
        return ProcessResult(**base)

    out = err = inp = None
    cont = None
    proc: Optional["subprocess.Popen[bytes]"] = None
    try:
        try:
            out, err = _temp_file(), _temp_file()
            if input_text is not None:
                inp = _temp_file()
                inp.write(input_text.encode("utf-8", errors="surrogatepass"))
                inp.seek(0)
        except OSError:
            return done(error=TEMP_ERROR)
        cont = _make_containment()
        try:
            proc = subprocess.Popen(argv, cwd=os.fspath(cwd), env=None if env is None else dict(env),
                                    stdin=inp if inp is not None else subprocess.DEVNULL, stdout=out, stderr=err,
                                    **cont.popen_kwargs())
        except OSError as exc:
            return done(error=f"it could not start: {exc}")  # the system's own text: program path only, never env or input
        except ValueError as exc:  # for example an embedded null byte in an argument
            return done(error=f"it could not start: {type(exc).__name__}")
        timed_out = False
        leftover = False
        cleanup_failed = False
        try:
            try:
                cont.attach(proc)
            except Exception:  # any failure to contain: nothing may run uncontained
                clean = _kill_started(cont, proc)
                return done(error=CONTAINMENT_ERROR, cleanup_failed=not clean)
            try:
                proc.wait(timeout=max(0.0, timeout - (time.monotonic() - started)))
            except subprocess.TimeoutExpired:
                timed_out = True
                cleanup_failed = not _stop_tree(cont, proc, float(kill_grace_s))
            else:
                try:
                    if cont.members_alive():
                        leftover = True
                        cleanup_failed = not _stop_tree(cont, proc, 0.0)
                except ContainmentError:
                    cleanup_failed = True
        except BaseException:  # an interrupt anywhere after the start: stop the tree, then let it propagate
            _emergency_stop(cont, proc)
            raise
        returncode = None if timed_out else proc.returncode
        signal_number = -returncode if (returncode is not None and returncode < 0) else None
        try:
            text, truncated, total, sha = _read_output(out, err, max_output_bytes)
        except OSError:
            return done(returncode=returncode, signal=signal_number, timed_out=timed_out,
                        leftover_terminated=leftover, cleanup_failed=cleanup_failed, error=READ_ERROR)
        error: Optional[str] = None
        if timed_out:
            shown = int(timeout) if float(timeout).is_integer() else timeout
            error = f"it timed out after {shown} seconds"
        elif cleanup_failed:
            error = CLEANUP_ERROR
        return done(returncode=returncode, signal=signal_number, timed_out=timed_out, leftover_terminated=leftover,
                    cleanup_failed=cleanup_failed, error=error, output=text, output_truncated=truncated,
                    output_bytes=total, output_sha256=sha)
    finally:
        if cont is not None:
            cont.close()
        _close_all((out, err, inp))
        _release(proc)


__all__ = ["DEFAULT_KILL_GRACE_S", "DEFAULT_MAX_OUTPUT_BYTES", "ProcessResult", "run_process"]
