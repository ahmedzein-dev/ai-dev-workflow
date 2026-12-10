"""Run only vetted approval signing tools through the F2.5.2 runner."""
from __future__ import annotations

import ctypes
import os
from pathlib import Path
import stat
import sys
import tempfile
from typing import Optional

from aidw.errors import WorkflowError
from aidw.infra.approval_platform import protected_posix_file, protected_windows_path, windows_system_directory
from aidw.infra.process import ProcessResult, run_process

TOOL_UNAVAILABLE = "Protected OpenSSH signing or verification is unavailable. Check the owner-managed installation."
VERIFY_FAILED = "The approval signature did not verify for its enrolled signer and context."
OUTPUT_LIMIT = 16384


def _not_link(path: Path) -> os.stat_result:
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
        raise WorkflowError(TOOL_UNAVAILABLE)
    return info


def executable() -> Path:
    try:
        if os.name == "nt":
            system = windows_system_directory()
            tool = system / "OpenSSH" / "ssh-keygen.exe"
            protected_windows_path(tool, directory=False, account=False)
            return tool
        tool = Path("/usr/bin/ssh-keygen")
        with protected_posix_file(tool) as fd:
            if not os.fstat(fd).st_mode & stat.S_IXUSR:
                raise WorkflowError(TOOL_UNAVAILABLE)
        return tool
    except (OSError, AttributeError, ValueError):
        raise WorkflowError(TOOL_UNAVAILABLE) from None


def _scratch_parent() -> Path:
    if os.name == "nt":
        # Ask the OS for Local AppData rather than honoring TEMP, HOME or USERPROFILE overrides.
        shell = getattr(ctypes, "WinDLL")("shell32", winmode=0x800)
        ole = getattr(ctypes, "WinDLL")("ole32", winmode=0x800)
        import uuid

        folder = (ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID("F1B32785-6FBA-4FCF-9D55-7B8E7F157091").bytes_le)
        value = ctypes.c_wchar_p()
        shell.SHGetKnownFolderPath.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p,
                                               ctypes.POINTER(ctypes.c_wchar_p)]
        shell.SHGetKnownFolderPath.restype = ctypes.c_long
        ole.CoTaskMemFree.argtypes = [ctypes.c_void_p]
        ole.CoTaskMemFree.restype = None
        try:
            if shell.SHGetKnownFolderPath(folder, 0, None, ctypes.byref(value)) != 0 or not value.value:
                raise WorkflowError(TOOL_UNAVAILABLE)
            root = Path(value.value)
            protected_windows_path(root, directory=True, account=True)
            return root
        finally:
            if value:
                ole.CoTaskMemFree(ctypes.cast(value, ctypes.c_void_p))
    root = Path("/private/tmp" if sys.platform == "darwin" else "/tmp")
    info = _not_link(root)
    if info.st_uid != 0 or info.st_mode & 0o022 and not info.st_mode & stat.S_ISVTX:
        raise WorkflowError(TOOL_UNAVAILABLE)
    return root


def _environment(tool: Path, cwd: Path, askpass: Optional[Path] = None) -> dict[str, str]:
    env = {"LC_ALL": "C", "HOME": str(cwd), "SSH_ASKPASS_REQUIRE": "never"}
    if os.name == "nt":
        env["SystemRoot"] = str(tool.parents[2])
        env["PATH"] = str(tool.parent.parent)
        # Win32 OpenSSH reads this during startup. Receipt operations need no machine SSH configuration.
        env["ProgramData"] = str(cwd)
    else:
        env["PATH"] = "/usr/bin:/bin"
    if askpass is not None:
        env.update(SSH_ASKPASS=str(askpass), SSH_ASKPASS_REQUIRE="force")
        for variable in ("DISPLAY", "WAYLAND_DISPLAY", "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS"):
            if variable in os.environ:
                env[variable] = os.environ[variable]
    return env


def _completed(result: ProcessResult) -> bool:
    if (result.signal is not None or result.timed_out or result.cleanup_failed or result.leftover_terminated
            or result.error is not None or result.output_truncated or result.returncode is None):
        raise WorkflowError(TOOL_UNAVAILABLE)
    return result.returncode == 0


def verify_message(message: str, armor: str, principal: str, public_key: str, namespace: str) -> None:
    try:
        tool = executable()
        with tempfile.TemporaryDirectory(prefix="aidw-approval-", dir=_scratch_parent()) as name:
            scratch = Path(name)
            if os.name == "nt":
                protected_windows_path(scratch, directory=True, account=True, private=True)
            allowed, signature = scratch / "allowed", scratch / "receipt.sig"
            allowed.write_text(f'{principal} namespaces="{namespace}" {public_key}\n', encoding="ascii")
            signature.write_bytes(armor.encode("ascii"))
            if os.name == "nt":
                for path in (allowed, signature):
                    protected_windows_path(path, directory=False, account=True, private=True)
            result = run_process([str(tool), "-Y", "verify", "-f", str(allowed), "-I", principal,
                                  "-n", namespace, "-s", str(signature)],
                                 cwd=scratch, env=_environment(tool, scratch), timeout=10, input_text=message,
                                 max_output_bytes=OUTPUT_LIMIT)
            if not _completed(result):
                raise WorkflowError(VERIFY_FAILED)
    except (OSError, ValueError, AttributeError):
        raise WorkflowError(TOOL_UNAVAILABLE) from None


def sign_message(message: str, key: Path, namespace: str, askpass: Optional[Path]) -> str:
    try:
        tool = executable()
        with tempfile.TemporaryDirectory(prefix="aidw-approval-", dir=_scratch_parent()) as name:
            scratch = Path(name)
            if os.name == "nt":
                protected_windows_path(scratch, directory=True, account=True, private=True)
            content = scratch / "payload"
            content.write_bytes(message.encode("ascii"))
            if os.name == "nt":
                protected_windows_path(content, directory=False, account=True, private=True)
            result = run_process([str(tool), "-Y", "sign", "-f", str(key), "-n", namespace,
                                  "-O", "hashalg=sha512", str(content)],
                                 cwd=scratch, env=_environment(tool, scratch, askpass), timeout=120,
                                 max_output_bytes=OUTPUT_LIMIT)
            if not _completed(result):
                raise WorkflowError("Owner signing failed or was cancelled. Check the protected key and sign again.")
            with (scratch / "payload.sig").open("rb") as handle:
                return handle.read(OUTPUT_LIMIT + 1).decode("ascii").replace("\r\n", "\n")
    except (OSError, ValueError, AttributeError):
        raise WorkflowError(TOOL_UNAVAILABLE) from None
