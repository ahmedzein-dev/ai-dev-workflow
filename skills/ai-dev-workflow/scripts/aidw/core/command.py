"""Command syntax validation shared by check execution and the gates: one tokenizer, no implicit shell."""
from __future__ import annotations

import os
import re
import shlex
import shutil
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

from aidw.infra.secrets import find_secrets


SHELL_NAMES = {"sh", "bash", "dash", "zsh", "ksh", "cmd", "powershell", "pwsh"}
# POSIX builtins that macOS also ships as stand-alone files that ignore their arguments (for example /usr/bin/cd).
SHELL_BUILTINS = {"cd", "alias", "bg", "command", "fc", "fg", "getopts", "hash", "jobs", "read", "type", "ulimit",
                  "umask", "unalias", "wait", "export", "exit", "source", "set", "."}
BATCH_UNSAFE = set("&|<>^%!\"\n\r")
ASSIGNMENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
_EXPANSION_START = set("({@*#?!$-_") | set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")


def _is_windows(windows: Optional[bool]) -> bool:
    return os.name == "nt" if windows is None else windows


def legacy_split_command(command: str) -> List[str]:
    """The Windows tokenizer before F2.6.2, kept only to review a changed interpretation: whitespace splits, a double
    quote groups and is removed, a backslash is an ordinary character."""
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


def split_command(command: str, windows: Optional[bool] = None) -> List[str]:
    """The one tokenizer for validation and execution. POSIX mode is shlex.split(posix=True). Windows mode follows the
    argument rules of the C runtime and of `subprocess.list2cmdline`: whitespace splits, a double quote groups and is
    removed, backslashes are ordinary except in a run directly before a double quote, where each pair of backslashes
    gives one backslash and an odd one escapes the quote into a literal quote."""
    if not _is_windows(windows):
        return shlex.split(command, posix=True)
    tokens: List[str] = []
    current: List[str] = []
    quoted = started = False
    i, n = 0, len(command)
    while i < n:
        char = command[i]
        if char == "\\":
            run = 1
            while i + run < n and command[i + run] == "\\":
                run += 1
            if i + run < n and command[i + run] == '"':
                current.append("\\" * (run // 2))
                started = True
                if run % 2:
                    current.append('"')
                    i += run + 1
                else:
                    quoted = not quoted
                    i += run + 1
            else:
                current.append("\\" * run)
                started = True
                i += run
            continue
        if char == '"':
            quoted, started = not quoted, True
        elif char.isspace() and not quoted:
            if started:
                tokens.append("".join(current))
                current, started = [], False
        else:
            current.append(char)
            started = True
        i += 1
    if quoted:
        raise ValueError("No closing quotation")
    if started:
        tokens.append("".join(current))
    return tokens


def _quote_windows(arg: str) -> str:
    if arg and not any(c.isspace() for c in arg) and '"' not in arg:
        return arg
    out = ['"']
    slashes = 0
    for char in arg:
        if char == "\\":
            slashes += 1
        elif char == '"':
            out.append("\\" * (slashes * 2 + 1) + '"')
            slashes = 0
        else:
            out.append("\\" * slashes + char)
            slashes = 0
    out.append("\\" * (slashes * 2) + '"')
    return "".join(out)


def join_command(args: Sequence[str], windows: Optional[bool] = None) -> str:
    """Command text that `split_command` turns back into `args` (used for extra commands given as separate arguments)."""
    if not _is_windows(windows):
        return " ".join(shlex.quote(a) for a in args)
    return " ".join(_quote_windows(a) for a in args)


def windows_interpretation(command: str) -> Tuple[str, Optional[List[str]], Optional[List[str]]]:
    """Classify a Windows command text for the tokenizer migration: ("unchanged" | "reinterpreted" | "ambiguous",
    legacy tokens, new tokens). Only text with a backslash directly before a double quote can differ.
    `reinterpreted` is canonical (what `join_command` would write) with a changed meaning and needs explicit review;
    `ambiguous` is not canonical and differs, or no longer tokenizes."""
    if '\\"' not in command:
        return "unchanged", None, None
    try:
        legacy: Optional[List[str]] = legacy_split_command(command)
    except ValueError:
        legacy = None
    try:
        new: Optional[List[str]] = split_command(command, True)
    except ValueError:
        return "ambiguous", legacy, None
    if legacy == new:
        return "unchanged", legacy, new
    if new is not None and join_command(new, True) == command:
        return "reinterpreted", legacy, new
    return "ambiguous", legacy, new


def _base_name(token: str) -> str:
    name = re.split(r"[\\/]", token)[-1].lower()
    return name[:-4] if name.endswith(".exe") else name


WRAPPERS = {"env", "nice", "nohup", "time", "exec", "timeout", "sudo", "xargs", "caffeinate", "setsid", "stdbuf", "arch"}
# Words that start another command after a positional argument (a lock file, a root, a mask) or evaluate text: the
# word the chain starts cannot be found without modelling them, so they are refused instead of guessed.
UNSUPPORTED_WRAPPERS = {"flock", "chroot", "taskset", "script", "ionice", "chrt", "doas", "watch", "unbuffer", "builtin",
                        "eval", "command"}
POSIX_SHELLS = {"sh", "bash", "dash", "zsh", "ksh"}


def resolve_executable(first: str, repo: Optional[Path] = None) -> Optional[str]:
    """The file a command's first word starts, resolved as execution does: on PATH, or relative to the repository
    (the command runs with the repository as its working directory)."""
    found = shutil.which(first)
    if not found and repo is not None and ("/" in first or os.sep in first) and not os.path.isabs(first):
        found = shutil.which(str(repo / first))
    return found


def _backslash_run(text: str, start: int) -> int:
    end = start
    while end < len(text) and text[end] == "\\":
        end += 1
    return end - start


def _shell_syntax(command: str, windows: bool, inner_word: int = -1) -> Optional[str]:
    """The kind of shell syntax outside quotes in the command text, or None. A `$` or backtick inside double quotes
    in the word numbered `inner_word` (the script of `sh -c`) is left for that shell to expand."""
    i, n = 0, len(command)
    word_start = True
    word = -1
    while i < n:
        char = command[i]
        if word_start and not char.isspace():
            word += 1
        inner_shell = word == inner_word
        if not windows and char == "\\":
            i += 2
            word_start = False
            continue
        if windows and char == "\\":
            run = _backslash_run(command, i)
            word_start = False
            if i + run < n and command[i + run] == '"' and run % 2:
                i += run + 1  # an escaped quote is an ordinary character
            else:
                i += run  # a quote after an even run still opens or closes a group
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
                if windows and command[i] == "\\":
                    run = _backslash_run(command, i)
                    i += run + 1 if (i + run < n and command[i + run] == '"' and run % 2) else run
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


def _is_wrapper(token: str) -> bool:
    """A word naming a wrapper: bare (`env`) or an absolute path (`/usr/bin/env`, `C:\\tools\\env.exe`). A relative path
    such as `./script` or `scripts/watch` is an ordinary project program."""
    relative_path = ("/" in token or "\\" in token) and not (token.startswith(("/", "\\")) or re.match(r"[A-Za-z]:[\\/]", token))
    return not relative_path and _base_name(token) in WRAPPERS | UNSUPPORTED_WRAPPERS


def _unwrap(tokens: Sequence[str]) -> Tuple[int, Optional[str]]:
    """Index of the word a wrapper chain finally starts, or a reason the chain is not understood. Only fixed, fully
    understood wrapper forms are accepted (`env [-i] [-u NAME] [NAME=value]...`, `nice [-n N]`, `timeout DURATION`,
    `nohup`, `time`, `exec`); anything else, including an option that may consume a value, is refused instead of
    guessed at, because a guess could hide a shell or a builtin."""
    i = 0
    while i < len(tokens) and _is_wrapper(tokens[i]):
        name = _base_name(tokens[i])
        if name in UNSUPPORTED_WRAPPERS:
            return i, "A wrapper form that starts another command after its own argument is not supported."
        i += 1
        if name == "env":
            while i < len(tokens):
                if tokens[i] == "-i" or (not tokens[i].startswith("-") and "=" in tokens[i]):
                    i += 1
                elif tokens[i] == "-u" and i + 1 < len(tokens):
                    i += 2
                else:
                    break
        elif name == "nice" and i + 1 < len(tokens) and tokens[i] == "-n" and tokens[i + 1].lstrip("+-").isdigit():
            i += 2
        elif name == "timeout" and i < len(tokens):
            if not re.fullmatch(r"\d+(\.\d+)?[smhd]?", tokens[i]):
                return i, "A timeout duration form is not supported."
            i += 1
        if i >= len(tokens):
            return i, "A wrapper word is not followed by a command."
        if tokens[i].startswith("-") or (name != "env" and ASSIGNMENT_RE.match(tokens[i])):
            return i, "A wrapper option is not supported; the engine cannot tell which word it would start."
    return i, None


def _script_index(tokens: Sequence[str], shell: int) -> int:
    """Index of the script word of a POSIX shell started with -c (-lc, -ec, ...), or -1."""
    if _base_name(tokens[shell]) not in POSIX_SHELLS:
        return -1
    for i in range(shell + 1, len(tokens)):
        word = tokens[i]
        if not word.startswith("-") or word == "--":
            return -1
        if not word.startswith("--") and "c" in word[1:]:
            return i + 1 if i + 1 < len(tokens) else -1
    return -1


def command_problem(command: str, windows: Optional[bool] = None, extra: Sequence[str] = (),
                    repo: Optional[Path] = None) -> Optional[str]:
    """Why a configured check command cannot run as written, or None. The engine runs commands without a shell,
    so shell syntax would be passed to the program as plain arguments. Messages never contain the command text."""
    if not isinstance(command, str):
        return "The command must be a string."
    win = _is_windows(windows)
    if win:
        kind, _legacy, new_tokens = windows_interpretation(command)
        if kind == "ambiguous":
            rewritten = join_command(new_tokens, True) if new_tokens else ""
            canonical = (" Write it as: " + rewritten + ".") if rewritten and not find_secrets(rewritten) else ""
            return ("The command has a backslash before a double quote that older and current versions read "
                    "differently, so its meaning is ambiguous." + canonical)
    try:
        tokens = split_command(command, win)
    except ValueError:
        return "The command has an unterminated quotation mark."
    if not tokens:
        return "The command is empty."
    remedy = (" The engine runs the command without a shell. Start a shell explicitly, for example "
              + ("cmd /c \"...\"" if win else "/bin/sh -c \"...\"") + ", or split the command into separate checks.")
    index, wrapper_problem = _unwrap(tokens)
    if wrapper_problem:
        return wrapper_problem + remedy
    explicit_shell = _base_name(tokens[index]) in SHELL_NAMES
    script = _script_index(tokens, index) if explicit_shell and not win else -1
    # An explicit shell still receives its operators as plain arguments when they are not quoted, so the
    # `&& flutter test` of `sh run.sh && flutter test` would never run: only the quoted `-c` script is the
    # inner shell's to expand.
    syntax = _shell_syntax(command, win, inner_word=script)
    if syntax:
        return f"The command uses shell syntax ({syntax}) outside quotes." + remedy
    if script >= 0 and script + 1 < len(tokens) and not any(c.isspace() for c in tokens[script]):
        return ("The script of `-c` must be one quoted string; a bare word followed by more words would run only the "
                "first word and pass the rest to it as arguments." + remedy)
    if explicit_shell:
        return _batch_problem(list(tokens) + list(extra), repo) if win else None
    if _base_name(tokens[index]) in SHELL_BUILTINS:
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
