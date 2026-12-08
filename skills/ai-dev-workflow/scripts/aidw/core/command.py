"""Command syntax validation shared by check execution and the gates: one tokenizer, no implicit shell."""
from __future__ import annotations

import os
import re
import shlex
import shutil
from pathlib import Path
from typing import List, Optional, Sequence, Tuple


SHELL_NAMES = {"sh", "bash", "dash", "zsh", "ksh", "cmd", "powershell", "pwsh"}
# POSIX builtins that macOS also ships as stand-alone files that ignore their arguments (for example /usr/bin/cd).
SHELL_BUILTINS = {"cd", "alias", "bg", "command", "fc", "fg", "getopts", "hash", "jobs", "read", "type", "ulimit",
                  "umask", "unalias", "wait"}
BATCH_UNSAFE = set("&|<>^%!\"\n\r")
ASSIGNMENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
_EXPANSION_START = set("({@*#?!$-_") | set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")


def _is_windows(windows: Optional[bool]) -> bool:
    return os.name == "nt" if windows is None else windows


def split_command(command: str, windows: Optional[bool] = None) -> List[str]:
    """The one tokenizer for validation and execution. POSIX mode is shlex.split(posix=True). Windows mode splits on
    whitespace, a double quote groups and is removed, a backslash and a single quote are ordinary characters."""
    if not _is_windows(windows):
        return shlex.split(command, posix=True)
    tokens: List[str] = []
    current: List[str] = []
    quoted = started = False
    for char in command:
        if char == '"':
            quoted, started = not quoted, True
        elif char.isspace() and not quoted:
            if started:
                tokens.append("".join(current))
                current, started = [], False
        else:
            current.append(char)
            started = True
    if quoted:
        raise ValueError("No closing quotation")
    if started:
        tokens.append("".join(current))
    return tokens


def join_command(args: Sequence[str], windows: Optional[bool] = None) -> str:
    """Command text that `split_command` turns back into `args` (used for extra commands given as separate arguments)."""
    if not _is_windows(windows):
        return " ".join(shlex.quote(a) for a in args)
    return " ".join('"' + a + '"' if (not a or any(c.isspace() for c in a)) and '"' not in a else a for a in args)


def _base_name(token: str) -> str:
    name = re.split(r"[\\/]", token)[-1].lower()
    return name[:-4] if name.endswith(".exe") else name


WRAPPERS = {"env", "nice", "nohup", "time", "exec"}


def resolve_executable(first: str, repo: Optional[Path] = None) -> Optional[str]:
    """The file a command's first word starts, resolved as execution does: on PATH, or relative to the repository
    (the command runs with the repository as its working directory)."""
    found = shutil.which(first)
    if not found and repo is not None and ("/" in first or os.sep in first) and not os.path.isabs(first):
        found = shutil.which(str(repo / first))
    return found


def _shell_syntax(command: str, windows: bool, inner_shell: bool = False) -> Optional[str]:
    """The kind of shell syntax outside quotes in the command text, or None. With `inner_shell` (the first word is an
    explicit shell) a `$` or backtick inside double quotes is left for that shell to expand."""
    i, n = 0, len(command)
    word_start = True
    while i < n:
        char = command[i]
        if not windows and char == "\\":
            i += 2
            word_start = False
            continue
        if not windows and char == "'":
            end = command.find("'", i + 1)
            i = n if end < 0 else end + 1
            word_start = False
            continue
        if char == '"':
            i += 1
            while i < n and command[i] != '"':
                if not windows and command[i] == "\\" and i + 1 < n and command[i + 1] in '"\\$`':
                    i += 2
                    continue
                if not windows and not inner_shell and command[i] == "`":
                    return "command substitution"
                if (not windows and not inner_shell and command[i] == "$" and i + 1 < n
                        and command[i + 1] in _EXPANSION_START):
                    return "variable expansion or command substitution"
                i += 1
            i += 1
            word_start = False
            continue
        if char in "&|;<>":
            return "an unquoted shell operator (& | ; < >)"
        if char in "()":
            return "unquoted parentheses"
        if char in "\n\r":
            return "a line break"
        if char == "`" and not windows:
            return "command substitution"
        if char == "$" and not windows and i + 1 < n and command[i + 1] in _EXPANSION_START:
            return "variable expansion or command substitution"
        if char == "#" and word_start:
            return "a comment marker (#)"
        word_start = char.isspace()
        i += 1
    return None


def _batch_problem(tokens: Sequence[str], repo: Optional[Path] = None) -> Optional[str]:
    first = tokens[0]
    resolved = first if first.lower().endswith((".bat", ".cmd")) else (resolve_executable(first, repo) or "")
    if not resolved.lower().endswith((".bat", ".cmd")):
        return None
    if any(set(token) & BATCH_UNSAFE for token in tokens[1:]):
        return ("A batch file (.bat or .cmd) is started through cmd.exe, which would interpret a metacharacter "
                "(& | < > ^ % ! or a double quote) in one of its arguments. Remove it, or call cmd /c explicitly.")
    return None


def command_problem(command: str, windows: Optional[bool] = None, extra: Sequence[str] = (),
                    repo: Optional[Path] = None) -> Optional[str]:
    """Why a configured check command cannot run as written, or None. The engine runs commands without a shell,
    so shell syntax would be passed to the program as plain arguments. Messages never contain the command text."""
    if not isinstance(command, str):
        return "The command must be a string."
    win = _is_windows(windows)
    try:
        tokens = split_command(command, win)
    except ValueError:
        return "The command has an unterminated quotation mark."
    if not tokens:
        return "The command is empty."
    remedy = (" The engine runs the command without a shell. Start a shell explicitly, for example "
              "/bin/sh -c \"...\", or split the command into separate checks.")
    explicit_shell = _base_name(tokens[0]) in SHELL_NAMES
    # An explicit shell still receives its operators as plain arguments when they are not quoted, so the
    # `&& flutter test` of `sh run.sh && flutter test` would never run: only quoted text is left to the shell.
    syntax = _shell_syntax(command, win, inner_shell=explicit_shell)
    if syntax:
        return f"The command uses shell syntax ({syntax}) outside quotes." + remedy
    if explicit_shell:
        return _batch_problem(list(tokens) + list(extra), repo) if win else None
    command_word = tokens[0]
    index = 0
    while _base_name(command_word) in WRAPPERS and index + 1 < len(tokens):  # `env cd x` starts the same stand-alone cd
        index += 1
        while index < len(tokens) - 1 and (tokens[index].startswith("-") or ASSIGNMENT_RE.match(tokens[index])):
            index += 1
        command_word = tokens[index]
    if _base_name(command_word) in SHELL_BUILTINS:
        return ("The command starts with a shell builtin name. A stand-alone program of that name may exist and "
                "would ignore its arguments." + remedy)
    if ASSIGNMENT_RE.match(tokens[0]):
        return "The command starts with a NAME=value assignment, which only a shell understands." + remedy
    return _batch_problem(list(tokens) + list(extra), repo) if win else None


def failure_kind(code: Optional[int], error: Optional[str], output: str) -> Tuple[str, Optional[str]]:
    """A non-gating label for a failed or blocked run, and a hint when the output suggests a restricted environment."""
    text = error or ""
    if "timed out" in text:
        kind = "timeout"
    elif error and ("was not found on PATH" in text or "not executable" in text):
        kind = "not-executable-or-not-found"
    elif error:
        kind = "could-not-start"
    elif code is not None and code < 0:
        kind = "signal"
    elif code in (126, 127):
        kind = "not-executable-or-not-found"
    else:
        kind = "exit-nonzero"
    hint = "possible-environment-restriction" if re.search(r"Operation not permitted|Permission denied", output) else None
    return kind, hint
