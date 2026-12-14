"""Scoped check identities (F2.5.3). Pure: callers pass plain values (the file snapshot, declaration, environment
states) and receive plain values. Nothing here reads a file, starts a process or touches the project.

A declaration says which inputs the owner accepts as the dependencies of a check. It never says that two
environments are equivalent: the environment record only detects a known difference (FR-9)."""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Dict, List, Mapping, Optional, Sequence, Set, Tuple

from aidw.core.command import split_command
from aidw.infra.secrets import find_secrets, redact

MAX_PATTERNS = 32
MAX_TOOLS = 16
MAX_ENV = 16
MAX_VALUE = 256
MAX_WORDS = 500
SEMANTICS = 1  # bumped only when an approved specification changes freshness or context semantics (FR-16)
WHOLE = "whole"
SCOPED = "scoped"
GUARDED_WORDS = ("privacy", "security", "secret", "scan")
_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9._-]{0,31}$")
MAX_DOUBLE_STAR, MAX_STARS = 4, 12
_SECRET_NAME = re.compile(r"(?i)(pass|secret|token|key|cred|auth|private|cert|session|cookie)")
_ENV_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")
_PATH_PART = re.compile(r"^[^\\\x00-\x1f:]+$")


def digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True,
                                     separators=(",", ":")).encode()).hexdigest()


class GlobMatcher:
    """A project glob compiled to tokens and matched by a state-set simulation: time is linear in the path length times
    the pattern length for any pattern, never exponential or high-degree polynomial as a backtracking regex can be.
    `*` is any run without `/`, `**` any run, `**/` zero or more whole directories, `?` one character but `/`."""

    def __init__(self, pattern: str) -> None:
        tokens: List[Tuple[str, str]] = []
        pattern = re.sub(r"(?:\*\*/)+", "**/", pattern)  # consecutive `**/` mean one
        i = 0
        while i < len(pattern):
            if pattern.startswith("**/", i):
                tokens.append(("dslash", ""))
                i += 3
            elif pattern.startswith("**", i):
                tokens.append(("dstar", ""))
                i += 2
            elif pattern[i] == "*":
                tokens.append(("star", ""))
                i += 1
            elif pattern[i] == "?":
                tokens.append(("any", ""))
                i += 1
            else:
                tokens.append(("lit", pattern[i]))
                i += 1
        self._tokens = tokens

    def _close(self, states: Set[int]) -> Set[int]:
        """Add the positions reachable without consuming a character (a wildcard may match nothing). A state above
        `len(tokens)` is the inside of a `**/` run (it can only be left after a `/`) and is never skipped."""
        n = len(self._tokens)
        for k in sorted(states):
            while k < n and self._tokens[k][0] in ("star", "dstar", "dslash"):
                k += 1
                states.add(k)
        return states

    def match(self, path: str) -> bool:
        tokens, n = self._tokens, len(self._tokens)
        current = self._close({0})
        for ch in path:
            following: Set[int] = set()
            for k in current:
                if k == n:
                    continue
                if k > n:  # inside a `**/` run: any character stays, a `/` may close it
                    following.add(k)
                    if ch == "/":
                        following.add(k - n)
                    continue
                kind, literal = tokens[k]
                if kind == "lit":
                    if ch == literal:
                        following.add(k + 1)
                elif kind == "any":
                    if ch != "/":
                        following.add(k + 1)
                elif kind == "star":
                    if ch != "/":
                        following.add(k)
                elif kind == "dstar":
                    following.add(k)
                else:  # dslash: enter the directory run (or close an empty one with this `/`)
                    following.add(k + n + 1)
                    if ch == "/":
                        following.add(k + 1)
            current = self._close(following)
            if not current:
                return False
        return n in current


def glob_regex(pattern: str) -> GlobMatcher:
    """Kept under its earlier name: the returned object answers `.match(path)` like the compiled expression did."""
    return GlobMatcher(pattern)


def safe_pattern(pattern: Any) -> bool:
    """A project-relative path or glob: no absolute path, no drive, no backslash, no `..`, no empty part."""
    if not isinstance(pattern, str) or not pattern or len(pattern) > 200 or pattern != pattern.strip():
        return False
    if pattern.startswith("/") or pattern.endswith("/") or "\\" in pattern or "//" in pattern:
        return False
    if pattern.count("**") > MAX_DOUBLE_STAR or pattern.count("*") > MAX_STARS:
        return False
    parts = pattern.split("/")
    return all(part not in ("", ".", "..") and _PATH_PART.match(part) for part in parts)


def matches(pattern: str, path: str) -> bool:
    return glob_regex(pattern).match(path)


def secret_like(value: str) -> bool:
    return bool(find_secrets(value)) or redact(value) != value


def declaration_of(check: Mapping[str, Any]) -> Dict[str, List[str]]:
    return {key: list(check.get(key) or []) for key in ("depends_on", "toolchain", "env")}


def has_declaration(check: Mapping[str, Any]) -> bool:
    return any(key in check for key in ("depends_on", "toolchain", "env"))


def declaration_digest(check_id: str, declaration: Mapping[str, Sequence[str]]) -> str:
    return digest([check_id, {key: list(declaration.get(key) or []) for key in ("depends_on", "toolchain", "env")}])


def command_digest(check: Mapping[str, Any]) -> str:
    """Bind the command under both supported tokenizers so an approval travels safely between platforms.
    This intentionally invalidates POSIX-only bindings. Execution trust still binds the resolved executable separately.
    """
    command = check.get("command")
    if isinstance(command, str):
        identities: Dict[str, Any] = {}
        for platform, windows in (("posix", False), ("windows", True)):
            try:
                identities[platform] = split_command(command, windows=windows)
            except ValueError:
                # A command valid on only one platform can still be approved there.
                identities[platform] = {"invalid": command}
        return digest({"command": identities})
    return digest({"builtin": str(check.get("builtin") or ""), "parser": str(check.get("parser") or "")})


def guarded_name(check: Mapping[str, Any]) -> bool:
    text = f"{check.get('id', '')} {check.get('name', '')}".lower()
    return any(word in text for word in GUARDED_WORDS)


def validate_declaration(check: Mapping[str, Any], known_tools: Optional[Sequence[str]] = None) -> List[str]:
    """Why a declaration cannot be used, or an empty list. `known_tools` are the tool names of the F2.5.1 table."""
    problems: List[str] = []
    if check.get("builtin") or check.get("parser"):
        return ["built-in and parser checks have the whole-repository scope only"]
    if "command" not in check:
        return ["only a command-bearing check can declare dependencies"]
    paths, tools, names = (check.get(k) for k in ("depends_on", "toolchain", "env"))
    for key, value, limit in (("depends_on", paths, MAX_PATTERNS), ("toolchain", tools, MAX_TOOLS), ("env", names, MAX_ENV)):
        if value is not None and (not isinstance(value, list) or len(value) > limit or
                                  not all(isinstance(v, str) for v in value)):
            problems.append(f"{key} must be a list of at most {limit} text values")
    if problems:
        return problems
    paths, tools, names = paths or [], tools or [], names or []
    if not paths:
        problems.append("depends_on needs at least one path or glob")
    bad = [p for p in paths if not safe_pattern(p)]
    if bad:
        problems.append("unsafe or malformed path pattern: " + ", ".join(repr(p)[:60] for p in bad[:3]))
    if guarded_name(check) and "**" not in paths:
        problems.append("a check whose id or name contains privacy, security, secret or scan keeps the "
                        "whole-repository scope unless its patterns include the whole-tree pattern `**`")
    for name in tools:
        if not _NAME.match(name) or secret_like(name):
            problems.append(f"toolchain name {name[:40]!r} is not a valid tool name")
        elif known_tools is not None and name not in known_tools:
            problems.append(f"toolchain name '{name}' has no entry in the environment table (known: "
                            + (", ".join(sorted(known_tools)) or "none, the project's metadata files declare no tool versions") + ")")
    for name in names:
        if not _ENV_NAME.match(name) or secret_like(name):
            problems.append(f"env name {name[:40]!r} is not a valid variable name or looks like a secret")
        elif _SECRET_NAME.search(name):
            problems.append(f"env name {name[:40]!r} looks like it holds a secret; its value would feed a stored digest, so it "
                            "cannot be a declared input")
    return problems


def env_state(value: Optional[str]) -> Tuple[str, Optional[str]]:
    """('unset' | 'empty' | 'set' | 'unavailable', reason)."""
    if value is None:
        return "unset", None
    if value == "":
        return "empty", None
    if len(value) > MAX_VALUE:
        return "unavailable", "the value is longer than 256 characters"
    if secret_like(value):
        return "unavailable", "the value looks like a secret"
    return "set", None


def whole_scope(fingerprint: str, reason: Optional[str] = None) -> Dict[str, Any]:
    return {"mode": WHOLE, "identity": fingerprint, "declaration": None, "established": True, "unavailable": [],
            "reason": reason, "matched": None}


def scoped_scope(check_id: str, declaration: Mapping[str, Sequence[str]], snapshot: Mapping[str, str],
                 definition: str, environment: Mapping[str, Optional[str]],
                 unhashable: Sequence[str] = (), tools_unavailable: Sequence[str] = ()) -> Dict[str, Any]:
    """The scoped identity of a check, or a whole-repository fallback when nothing matches (EC-2).

    `environment` maps each declared variable name to its value or None when unset. A value is folded into the
    combined digest and is never returned; `unhashable` names declared inputs that could not be hashed."""
    patterns = list(declaration.get("depends_on") or [])
    compiled = [(p, glob_regex(p)) for p in patterns]
    matched = {rel: blob for rel, blob in snapshot.items() if any(rx.match(rel) for _, rx in compiled)}
    empty = [p for p, rx in compiled if not any(rx.match(rel) for rel in snapshot)]
    if not matched:
        return {"mode": WHOLE, "identity": None, "declaration": None, "established": True, "unavailable": [],
                "reason": "no file matches the declared paths: " + ", ".join(empty[:3]), "matched": 0,
                "fallback": True}
    unavailable: List[str] = [f"input:{name}" for name in unhashable] + [f"tool:{name}" for name in tools_unavailable]
    states: List[Any] = []
    for name in sorted(declaration.get("env") or []):
        state, reason = env_state(environment.get(name))
        if state == "unavailable":
            unavailable.append(f"env:{name}")
            states.append([name, "unavailable"])
        else:
            states.append([name, state, environment.get(name) if state == "set" else None])
    decl = declaration_digest(check_id, declaration)
    identity = digest(["aidw-source-v3", sorted(matched.items()), definition, states, decl, sorted(unavailable)])
    return {"mode": SCOPED, "identity": identity, "declaration": decl, "established": not unavailable,
            "unavailable": sorted(unavailable), "reason": None, "matched": len(matched)}


def tool_entry(environment: Optional[Mapping[str, Any]], name: str) -> Optional[Tuple[str, str]]:
    """('declared'|'constraint', value) for a listed tool in an environment record, else None (absent or unavailable)."""
    tools = (environment or {}).get("tools")
    entry = tools.get(name) if isinstance(tools, dict) else None
    if not isinstance(entry, dict):
        return None
    for state in ("declared", "constraint"):
        if isinstance(entry.get(state), str):
            return state, entry[state]
    return None


def environment_difference(recorded: Optional[Mapping[str, Any]], current: Optional[Mapping[str, Any]],
                           tools: Sequence[str]) -> Tuple[str, List[str]]:
    """('different', names) | ('not-established', names) | ('no-difference-detected', []).

    Only a known difference is reported. The last state is never a claim of equal or equivalent environments: it
    says that nothing listed differs in what the two records show (FR-9)."""
    if not tools:
        return "no-difference-detected", []
    if not recorded or not current:
        return "not-established", ["environment"]
    unknown = [f"tool:{n}" for n in tools if tool_entry(recorded, n) is None or tool_entry(current, n) is None]
    for key in ("os", "engine_python"):
        if not isinstance(recorded.get(key), str) or not isinstance(current.get(key), str) or "unknown" in (
                recorded.get(key), current.get(key)):
            unknown.append(key)
    if unknown:
        return "not-established", unknown
    differing = [f"tool:{n}" for n in tools if tool_entry(recorded, n) != tool_entry(current, n)]
    differing += [k for k in ("os", "engine_python") if recorded.get(k) != current.get(k)]
    return ("different", differing) if differing else ("no-difference-detected", [])
