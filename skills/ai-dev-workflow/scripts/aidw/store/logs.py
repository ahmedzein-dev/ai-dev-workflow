"""Optional redacted run logs, kept outside the project under the operating-system account's home.

The location comes from the account record (as for the trust store), never from an environment variable. A log is
built in a fixed order: redact, truncate to head and tail within the cap, validate the exact final bytes, then write
them to a private temporary file and move it into a unique final name. Retention keeps the 20 newest logs of the whole
project under an exclusive directory lock. Any problem means no log; the check result is recorded regardless."""
from __future__ import annotations

import contextlib
import hashlib
from dataclasses import dataclass
import os
import re
import secrets as _random
import stat
import time
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

from aidw.infra.secrets import find_secrets, redact
from aidw.store.lock import _acquire
from aidw.store import trust as trust_store, windows_logs

MAX_LOG_BYTES = 1024 * 1024
KEEP_LOGS = 20
LOCK_WAIT_SECONDS = 10.0
SUBDIRECTORY = (".ai-dev-workflow", "logs")
LOG_NAME = re.compile(r"^[A-Za-z0-9._-]{1,100}-\d{8}T\d{6}Z-[0-9a-f]{8}\.log$")
_SAFE = re.compile(r"[^A-Za-z0-9._-]")


class LogUnavailable(Exception):
    """No log was written; the message names the problem class and never a path or content."""


def _inside(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def _private(info: os.stat_result) -> bool:
    return os.name == "nt" or (info.st_uid == os.getuid() and not info.st_mode & 0o077)


@contextlib.contextmanager
def protected_log_directory(repo: Path) -> Iterator[tuple[Path, Optional[Dict[str, int]]]]:
    """Validate or create the directory, holding Windows ancestry until the writer is done."""
    with contextlib.ExitStack() as handles:
        try:
            account = trust_store.account_home()
            home = Path(os.path.realpath(str(account)))
            profile = None
            if os.name == "nt":
                if account != home:
                    raise LogUnavailable("the Windows profile path cannot be established without redirection")
                _, profile = handles.enter_context(windows_logs.protected_path(home, directory=True))
            root = Path(os.path.realpath(str(repo)))
            if home == root or _inside(home, root):
                raise LogUnavailable("the log location would be inside the project")
            directory = home
            for part in SUBDIRECTORY + (trust_store.project_key(repo),):
                directory = directory / part
                if not directory.exists() and not directory.is_symlink():
                    try:
                        if profile is not None:
                            windows_logs.create_directory(directory, profile)
                        else:
                            directory.mkdir(mode=0o700)
                    except FileExistsError:
                        pass
                info = directory.lstat()
                if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
                    raise LogUnavailable("the log directory is a symbolic link or not a directory")
                if profile is not None:
                    handles.enter_context(windows_logs.protected_path(directory, directory=True, profile=profile))
                elif info.st_uid != os.getuid() or info.st_mode & 0o022:
                    raise LogUnavailable("the log directory is not owned by the account or is writable by others")
            if profile is None and directory.lstat().st_mode & 0o077:
                raise LogUnavailable("the log directory is not private to the account")
            if Path(os.path.realpath(str(directory))) != directory or _inside(directory, root):
                raise LogUnavailable("the log directory is reached through a symbolic link or lies inside the project")
        except windows_logs.UnsafeLogAccess as exc:
            raise LogUnavailable(str(exc)) from None
        except trust_store.TrustStoreError:
            raise LogUnavailable("the account's home directory could not be determined") from None
        except (OSError, ValueError, AttributeError):
            raise LogUnavailable("the protected log directory could not be established") from None
        yield directory, profile


def log_directory(repo: Path) -> Path:
    with protected_log_directory(repo) as (directory, _):
        return directory


def final_bytes(output: str) -> Tuple[bytes, bool]:
    """Redact, then truncate to head and tail within the cap (with a visible marker). Returns the exact bytes to be
    written and whether the cap cut the text."""
    text = redact(output)
    raw = text.encode("utf-8")
    if len(raw) <= MAX_LOG_BYTES:
        return raw, False
    omitted = len(raw)
    marker_template = "\n[... log truncated: %d bytes omitted ...]\n"
    budget = MAX_LOG_BYTES - len(marker_template % omitted)
    head = raw[: budget // 2].decode("utf-8", "ignore")
    tail = raw[len(raw) - (budget - budget // 2):].decode("utf-8", "ignore")
    kept = len(head.encode("utf-8")) + len(tail.encode("utf-8"))
    return (head + marker_template % (omitted - kept) + tail).encode("utf-8"), True


def validate_final(data: bytes) -> None:
    """The last check before writing: the exact bytes must be UTF-8, within the cap and clean of secret-like text."""
    if len(data) > MAX_LOG_BYTES:
        raise LogUnavailable("the log would exceed its size limit")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise LogUnavailable("the log is not valid UTF-8") from None
    if find_secrets(text) or redact(text) != text:
        raise LogUnavailable("secret-like text remained after redaction, so no log was written")


def _log_files(directory: Path) -> List[Tuple[int, str]]:
    found: List[Tuple[int, str]] = []
    try:
        names = os.listdir(str(directory))
    except OSError:
        return found
    for name in names:
        if not LOG_NAME.match(name):
            continue
        try:
            info = (directory / name).lstat()
        except OSError:
            continue
        if stat.S_ISREG(info.st_mode):
            found.append((info.st_mtime_ns, name))
    return found


def apply_retention(directory: Path, keep_name: str) -> None:
    """Keep the newest KEEP_LOGS log files and `keep_name`; remove older matching regular files. A file that is
    already gone is ignored."""
    cutoff = time.time() - 3600
    try:
        for name in os.listdir(str(directory)):  # abandoned temporary files of crashed writers
            if name.startswith(".tmp-"):
                try:
                    info = (directory / name).lstat()
                    if stat.S_ISREG(info.st_mode) and info.st_mtime < cutoff:
                        (directory / name).unlink()
                except OSError:
                    pass
    except OSError:
        pass
    files = sorted(_log_files(directory), reverse=True)
    ordered = [name for _, name in files if name == keep_name] + [name for _, name in files if name != keep_name]
    keep = set(ordered[:KEEP_LOGS])  # the file just written always counts first, so at most KEEP_LOGS remain
    for _, name in files:
        if name in keep:
            continue
        try:
            (directory / name).unlink()
        except FileNotFoundError:
            pass
        except OSError:
            pass



@dataclass
class PreparedLog:
    directory: Path
    temporary: Path
    record: Dict[str, Any]
    windows_identity: Optional[Tuple[int, int, int]]
    posix_identity: Tuple[int, int]
    profile: Optional[Dict[str, int]]

    def publish(self) -> None:
        """Publish only after a result exists that can reference this exact file."""
        name = self.record["file"]
        final = self.directory / name
        linked = False
        try:
            with _acquire(self.directory / ".lock", LOCK_WAIT_SECONDS, "log directory"):
                os.utime(self.temporary, None)
                os.link(self.temporary, final)  # an existing name is never overwritten
                linked = True
                if self.windows_identity is not None and self.profile is not None:
                    windows_logs.validate_published(final, self.windows_identity, self.profile)
                else:
                    info = final.lstat()
                    if (not stat.S_ISREG(info.st_mode) or not _private(info)
                            or (info.st_dev, info.st_ino) != self.posix_identity):
                        raise LogUnavailable("the log file changed during publication")
                apply_retention(self.directory, name)
        except BaseException as exc:
            if linked:
                try:
                    final.unlink(missing_ok=True)
                except OSError:
                    # The result already owns the reserved filename. Never expose the raw path.
                    pass
            if isinstance(exc, (KeyboardInterrupt, SystemExit)):
                raise
            if isinstance(exc, (LogUnavailable, windows_logs.UnsafeLogAccess)):
                raise LogUnavailable(str(exc)) from None
            raise LogUnavailable("the log could not be published") from None


@contextlib.contextmanager
def prepare_log(repo: Path, task: str, check: str, output: str, output_truncated: bool,
                original_sha256: str) -> Iterator[PreparedLog]:
    """Stage redacted bytes privately; abandonment leaves no published log."""
    data, cut = final_bytes(output)
    validate_final(data)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    label = _SAFE.sub("-", f"{task}-{check}")[:100]
    name = f"{label}-{stamp}-{_random.token_hex(4)}.log"
    if not LOG_NAME.fullmatch(name):
        raise LogUnavailable("the log name is not valid")
    with protected_log_directory(repo) as (directory, profile):
        temporary = directory / (".tmp-" + _random.token_hex(8))
        try:
            fd = os.open(str(temporary), os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
        except OSError:
            raise LogUnavailable("the protected log could not be created") from None
        try:
            try:
                info = os.fstat(fd)
                if not stat.S_ISREG(info.st_mode) or not _private(info):
                    raise LogUnavailable("the log file is not private to the account")
                windows_identity = windows_logs.validate_file(fd, profile) if profile is not None else None
                with os.fdopen(fd, "wb", closefd=False) as handle:
                    handle.write(data)
                    handle.flush()
                    os.fsync(handle.fileno())
            except windows_logs.UnsafeLogAccess as exc:
                raise LogUnavailable(str(exc)) from None
            except (OSError, ValueError, AttributeError):
                raise LogUnavailable("the protected log could not be written") from None
            finally:
                os.close(fd)
            record = {"file": name, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
                      "redacted": True, "incomplete": bool(cut or output_truncated),
                      "original_output_sha256": original_sha256}
            yield PreparedLog(directory, temporary, record, windows_identity, (info.st_dev, info.st_ino), profile)
        finally:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass  # Existing retention removes abandoned, privately staged files.


def write_log(repo: Path, task: str, check: str, output: str, output_truncated: bool,
              original_sha256: str) -> Dict[str, Any]:
    """Write a standalone redacted log. Check records use prepare_log and persist before publication."""
    with prepare_log(repo, task, check, output, output_truncated, original_sha256) as pending:
        pending.publish()
        return pending.record
