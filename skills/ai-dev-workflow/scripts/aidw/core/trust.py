"""Command identity for the local trust store: one function decides what a command is, and the review, the
confirmation, the gate and the executor all use it, so what the owner reviews is what is confirmed and what runs.

This module is pure: it reads the file system only to resolve the program, never writes, and imports nothing from
`store` or `api`."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, List, Mapping, Optional, Sequence, Tuple

from aidw.core.command import (
    _is_windows, join_command, split_command, windows_interpretation,
)
from aidw.errors import WorkflowError
from aidw.infra.secrets import find_secrets, redact

SECRET_WORD = re.compile(r"(?i)(pass(word|wd)?|secret|token|api[-_]?key|credential|auth)")
ARGS_PLACEHOLDER = "<the arguments exactly as given to run>"
FINGERPRINT_LENGTH = 16


class UntrustedCommand(WorkflowError):
    """A command that cannot be identified (unparsable, ambiguous or without a resolvable program)."""


@dataclass(frozen=True)
class EffectiveCommand:
    """What will actually run: the tokens (configured command plus every runtime argument), the program they start
    resolved to its real path, and the identity of both. `launch` is the path the program is started from (the
    resolved search result, which keeps virtual-environment launchers working); it is not part of the identity."""
    tokens: Tuple[str, ...]
    executable: str
    launch: str
    identity: str
    interpretation: str = "unchanged"
    legacy_tokens: Optional[Tuple[str, ...]] = None

    def start_args(self) -> List[str]:
        return [self.launch, *self.tokens[1:]]

    def display(self) -> str:
        """Redacted command text for review output and the store. Never used to decide anything."""
        if arguments_are_secret_like(self.tokens[1:]):
            return redact(join_command(list(self.tokens[:1]))) + " [arguments hidden: secret-like]"
        return redact(join_command(list(self.tokens)))


def _real(path: str) -> str:
    return os.path.normcase(os.path.realpath(path))


def _locate(first: str, repo: Path) -> Optional[str]:
    """The absolute path the program is started from, resolved against the project (never the process's current
    directory) and a search path without relative entries, so the file that is confirmed is the file that starts."""
    separators = "/" + os.sep
    if any(sep in first for sep in separators):
        candidate = first if os.path.isabs(first) else str(repo / first)
        return shutil.which(candidate)
    absolute = os.pathsep.join(p for p in os.environ.get("PATH", os.defpath).split(os.pathsep)
                               if p and os.path.isabs(p))
    found = shutil.which(first, path=absolute)
    return os.path.abspath(found) if found else None


def resolved_executable(repo: Path, first: str) -> Tuple[str, str]:
    """(identity form, launch path) of the program a command's first word starts. The identity form is the real path
    after resolving symbolic links, written relative to the project when the program lives inside it."""
    found = _locate(first, repo)
    if not found:
        has_path = "/" in first or os.sep in first
        if has_path and (os.path.exists(first) or os.path.exists(repo / first)):
            raise UntrustedCommand(f"'{redact(first)}' exists but is not executable, so there is nothing to confirm.")
        raise UntrustedCommand(f"The program '{redact(first)}' was not found on PATH, so there is nothing to confirm.")
    real = _real(found)
    root = _real(str(repo))
    prefix = root.rstrip(os.sep) + os.sep
    if real.startswith(prefix):
        return "project:" + real[len(prefix):].replace(os.sep, "/"), found
    return real, found


def identity_of(executable: str, tokens: Sequence[str]) -> str:
    payload = json.dumps({"executable": executable, "tokens": list(tokens)}, sort_keys=True, ensure_ascii=True,
                         separators=(",", ":"))
    return hashlib.sha256(payload.encode("ascii")).hexdigest()


def effective_command(repo: Path, command: str, extra: Sequence[str] = (),
                      windows: Optional[bool] = None) -> EffectiveCommand:
    """The single definition of the effective command for review, confirmation, gate and executor."""
    win = _is_windows(windows)
    interpretation, legacy = "unchanged", None
    if win:
        kind, legacy_tokens, _new = windows_interpretation(command)
        if kind == "ambiguous":
            raise UntrustedCommand("The command has a backslash before a double quote that has two meanings; rewrite it "
                                   "before confirming (see the check's refusal text).")
        if kind == "reinterpreted":
            interpretation = "reinterpreted"
            legacy = tuple(legacy_tokens) if legacy_tokens is not None else None
    try:
        tokens = split_command(command, win)
    except ValueError:
        raise UntrustedCommand("The command has an unterminated quotation mark.") from None
    tokens = tokens + [str(a) for a in extra]
    if not tokens or not tokens[0]:
        raise UntrustedCommand("The command is empty.")
    executable, launch = resolved_executable(repo, tokens[0])
    return EffectiveCommand(tuple(tokens), executable, launch, identity_of(executable, tokens), interpretation, legacy)


def review_fingerprint(commands: Iterable[EffectiveCommand]) -> str:
    """Fingerprint of everything a review shows, including both interpretations of a reinterpreted command."""
    items = sorted((c.identity, c.interpretation, list(c.legacy_tokens) if c.legacy_tokens is not None else None)
                   for c in commands)
    payload = json.dumps(items, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:FINGERPRINT_LENGTH]


def trust_state(command: EffectiveCommand, check_id: Optional[str], entries: Mapping[str, Mapping[str, Any]]) -> str:
    """`confirmed`, `changed` (another command was confirmed for this check) or `new`."""
    if command.identity in entries:
        return "confirmed"
    if check_id and any(check_id in (entry.get("checks") or []) for entry in entries.values()):
        return "changed"
    return "new"


def arguments_are_secret_like(args: Sequence[str]) -> bool:
    if any(find_secrets(arg) or redact(arg) != arg for arg in args) or bool(find_secrets(" ".join(args))):
        return True
    return any(SECRET_WORD.search(arg) and (arg.startswith("-") or "=" in arg) for arg in args)


def _quoted(args: Sequence[str]) -> str:
    return " ".join(shlex.quote(a) for a in args) if not _is_windows(None) else join_command(list(args), True)


def review_invocation(*, check: Optional[str], args: Sequence[str], supplemental: Sequence[str] = (),
                      options: str = "") -> str:
    """The `trust` invocation that reviews (or, with `options`, confirms) a command. Every option goes before `--`;
    if any argument looks like a secret, one placeholder stands for all of them and no value is printed."""
    words = list(supplemental) if check is None else list(args)
    shown = ARGS_PLACEHOLDER if arguments_are_secret_like(words) else _quoted(words)
    head = "workflow.py trust" + (f" --check {check}" if check is not None else " --command")
    tail = (" " + options if options else "") + (f" -- {shown}" if words else "")
    return head + tail
