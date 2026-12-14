"""The local trust store: confirmations of check commands, kept outside the repository.

The location comes from the operating-system account record, never from an environment variable, configuration key
or repository file. Every problem with the store makes commands unconfirmed (fail closed); a damaged store is
reported and left as it is."""
from __future__ import annotations

import contextlib
import json
import os
import stat
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, Optional

from aidw.errors import WorkflowError
from aidw.store.lock import _acquire

SCHEMA = 1
MAX_ENTRIES = 256
MAX_BYTES = 512 * 1024
LOCK_WAIT_SECONDS = 20.0
SUBDIRECTORY = (".ai-dev-workflow", "trust")


class TrustStoreError(WorkflowError):
    """The trust store cannot be used safely; every command is treated as unconfirmed."""


def _windows_profile_directory() -> str:  # pragma: no cover - exercised on the Windows CI jobs
    import ctypes
    from ctypes import wintypes

    class GUID(ctypes.Structure):
        _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD), ("Data3", wintypes.WORD),
                    ("Data4", ctypes.c_ubyte * 8)]

    # FOLDERID_Profile {5E6C858F-0E22-4760-9AFE-EA3317B67173}
    folder = GUID(0x5E6C858F, 0x0E22, 0x4760, (ctypes.c_ubyte * 8)(0x9A, 0xFE, 0xEA, 0x33, 0x17, 0xB6, 0x71, 0x73))
    pointer = ctypes.c_wchar_p()
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)  # type: ignore[attr-defined,unused-ignore]
    ole32 = ctypes.WinDLL("ole32")  # type: ignore[attr-defined,unused-ignore]
    shell32.SHGetKnownFolderPath.argtypes = [ctypes.POINTER(GUID), wintypes.DWORD, wintypes.HANDLE,
                                             ctypes.POINTER(ctypes.c_wchar_p)]
    shell32.SHGetKnownFolderPath.restype = ctypes.c_long
    ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
    result = shell32.SHGetKnownFolderPath(ctypes.byref(folder), 0, None, ctypes.byref(pointer))
    try:
        if result != 0 or not pointer.value:
            raise OSError("the profile folder is unavailable")
        return str(pointer.value)
    finally:
        ole32.CoTaskMemFree(pointer)


def account_home() -> Path:
    """The home directory recorded for the current operating-system account. `HOME`, `USERPROFILE`, `HOMEDRIVE`,
    `HOMEPATH` and `XDG_*` are never consulted."""
    try:
        if os.name == "nt":
            home = _windows_profile_directory()
        else:
            import pwd
            home = pwd.getpwuid(os.getuid()).pw_dir
    except (KeyError, OSError, ImportError, AttributeError) as exc:
        raise TrustStoreError("The account's home directory could not be determined, so no command is confirmed "
                              f"({type(exc).__name__}).") from None
    path = Path(home)
    if not home or not path.is_absolute() or not path.is_dir():
        raise TrustStoreError("The account's home directory is missing or not an absolute directory, so no command "
                              "is confirmed.")
    if os.name != "nt" and path.stat().st_uid != os.getuid():
        raise TrustStoreError("The account's home directory is not owned by the account, so no command is confirmed.")
    return path


def _inside(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def _check_directory(path: Path, label: str) -> None:
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
        raise TrustStoreError(f"The trust {label} is a symbolic link or not a directory, so no command is confirmed.")
    if os.name != "nt" and (info.st_uid != os.getuid() or info.st_mode & 0o022):
        raise TrustStoreError(f"The trust {label} is not owned by the account or is writable by others, so no command "
                              "is confirmed.")


def project_key(repo: Path) -> str:
    from aidw.infra.workspace import Workspace
    return Workspace.capture(repo.resolve(strict=True)).generation[:32]


def store_location(repo: Path, create: bool = False) -> Path:
    """The validated trust file for this project (it may not exist yet)."""
    home = account_home()
    root = Path(os.path.realpath(str(repo)))
    real_home = Path(os.path.realpath(str(home)))
    if _inside(real_home, root) or real_home == root:
        raise TrustStoreError("The trust store location is inside the project, so no command is confirmed.")
    directory = real_home
    for part in SUBDIRECTORY:
        directory = directory / part
        if not directory.exists() and not directory.is_symlink():
            if not create:
                return real_home.joinpath(*SUBDIRECTORY, project_key(repo) + ".json")
            try:
                directory.mkdir(mode=0o700)
            except FileExistsError:
                pass  # another process created it first; it is validated below
        _check_directory(directory, "directory")
    if Path(os.path.realpath(str(directory))) != directory or _inside(directory, root):
        raise TrustStoreError("The trust store location is reached through a symbolic link or lies inside the "
                              "project, so no command is confirmed.")
    return directory / (project_key(repo) + ".json")


def _read_checked(path: Path) -> Optional[bytes]:
    """The file's bytes after refusing links, strangers' files and anything not an ordinary private file."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise TrustStoreError(f"The trust store cannot be read ({type(exc).__name__}); it was not changed.") from None
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        raise TrustStoreError("The trust store file is a symbolic link or not a regular file; it was not changed.")
    if os.name != "nt" and (info.st_uid != os.getuid() or info.st_mode & 0o022):
        raise TrustStoreError("The trust store file is not owned by the account or is writable by others; it was not "
                              "changed.")
    if info.st_size > MAX_BYTES:
        raise TrustStoreError("The trust store file is larger than allowed; it was not changed.")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(str(path), flags)
    except OSError as exc:
        raise TrustStoreError(f"The trust store cannot be read ({type(exc).__name__}); it was not changed.") from None
    try:
        opened = os.fstat(fd)
        if not os.path.samestat(info, opened):
            raise TrustStoreError("The trust store file changed while it was opened; it was not changed.")
        with os.fdopen(fd, "rb", closefd=False) as handle:
            return handle.read(MAX_BYTES + 1)
    finally:
        os.close(fd)


def _validate(data: Any) -> Dict[str, Dict[str, Any]]:
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise TrustStoreError("The trust store has an unsupported schema; it was not changed.")
    entries = data.get("entries")
    if not isinstance(entries, dict) or len(entries) > MAX_ENTRIES:
        raise TrustStoreError("The trust store is malformed or has too many entries; it was not changed.")
    for identity, entry in entries.items():
        if (not isinstance(identity, str) or len(identity) != 64 or not isinstance(entry, dict)
                or entry.get("channel") not in ("A0", "A1") or not isinstance(entry.get("checks", []), list)):
            raise TrustStoreError("The trust store has a malformed entry; it was not changed.")
    return entries


def load_entries(repo: Path) -> Dict[str, Dict[str, Any]]:
    """The confirmed identities for this project. A missing store is empty; every other problem raises."""
    path = store_location(repo)
    raw = _read_checked(path)
    if raw is None:
        return {}
    if len(raw) > MAX_BYTES:
        raise TrustStoreError("The trust store file is larger than allowed; it was not changed.")
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise TrustStoreError("The trust store is not valid JSON; it was not changed.") from None
    return _validate(data)


@contextlib.contextmanager
def locked(repo: Path) -> Iterator[Path]:
    path = store_location(repo, create=True)
    with _acquire(path.with_name(path.name + ".lock"), LOCK_WAIT_SECONDS, "trust store"):
        yield path


def update_entries(repo: Path, change: Callable[[Dict[str, Dict[str, Any]]], Dict[str, Dict[str, Any]]]) -> Dict[str, Any]:
    """Read, change and atomically write the store under its lock. `change` returns the new entries."""
    from aidw.infra.workspace import Workspace
    workspace = Workspace.capture(repo.resolve(strict=True))
    with locked(repo) as path:
        raw = _read_checked(path)
        current: Dict[str, Dict[str, Any]] = {}
        if raw is not None:
            try:
                current = _validate(json.loads(raw.decode("utf-8")))
            except (UnicodeDecodeError, ValueError):
                raise TrustStoreError("The trust store is not valid JSON; it was not changed.") from None
        updated = change(dict(current))
        if len(updated) > MAX_ENTRIES:
            raise TrustStoreError(f"The trust store would exceed {MAX_ENTRIES} entries; revoke commands that are "
                                  "no longer used first. Nothing was written.")
        data = json.dumps({"schema": SCHEMA, "entries": updated}, indent=1, sort_keys=True).encode("utf-8")
        if len(data) > MAX_BYTES:
            raise TrustStoreError("The trust store would exceed its size limit. Nothing was written.")
        workspace.validate()
        from aidw.store.engineering_io import parent
        from aidw.infra.text import _publish
        base = path.parents[2]
        with parent(base, path.relative_to(base).as_posix()) as (_, fd):
            if path != store_location(repo) or raw != _read_checked(path):
                raise TrustStoreError("Trust destination changed before publication.")
            _publish(path, data, fd)
        return updated
