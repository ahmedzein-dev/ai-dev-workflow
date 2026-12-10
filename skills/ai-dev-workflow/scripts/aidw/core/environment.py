"""What a check result was produced from: the commit, the operating system, the engine's own Python and the tool
versions the project declares. Pure: the caller reads the files and the commit and passes plain values in.

Tool entries come only from project configuration and are never observed runtime versions: a file that names a
version does not prove that version ran. Every entry says so (`basis`), and has exactly one of the states
`declared` (an exact version), `constraint` (a range or requirement) or `unavailable` (with a reason)."""
from __future__ import annotations

import json
import platform
import re
from typing import Any, Dict, List, Mapping, Optional, Tuple

from aidw.infra.secrets import find_secrets, redact

BASIS = "project-configuration"
CAPTURED = "before-execution"
MAX_FILE_BYTES = 64 * 1024
MAX_NESTING = 16
FILES = (".tool-versions", ".python-version", ".nvmrc", ".node-version", "package.json", "pubspec.yaml",
         "pyproject.toml")
_EXACT = re.compile(r"^v?\d+(?:\.\d+){0,3}(?:[-+][0-9A-Za-z.]{1,20})?$")
_CONSTRAINT = re.compile(r"^[A-Za-z0-9.+\-_~^<>=!*,| ]{1,64}$")
_OPERATOR = re.compile(r"[~^<>=!*,|]")
_PLATFORM = re.compile(r"[^A-Za-z0-9._ +-]")
_TERM = re.compile(r"^(?:[~^<>=!]{0,2}v?\d[0-9A-Za-z.*+\-_]*|[~^<>=!]{1,2}|\*|x)$")
_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9._-]{0,31}$")


def classify(value: str) -> Tuple[str, str]:
    """`('declared', v)`, `('constraint', v)` or `('unavailable', reason)` for one configuration value."""
    text = value.strip().strip("\"'")
    if not text:
        return "unavailable", "empty value"
    if find_secrets(text) or redact(text) != text:
        return "unavailable", "the value looks like a secret and was not kept"
    if _EXACT.match(text):
        return "declared", text.lstrip("v") if text[:1] == "v" and text[1:2].isdigit() else text
    if _CONSTRAINT.match(text) and all(_TERM.match(term) for term in re.split(r"\s*(?:,|\|\||\s)\s*", text) if term):
        if re.search(r"\d", text) and _OPERATOR.search(text):
            return "constraint", text
    return "unavailable", "the value is not a recognizable version or constraint"


def _first_line(text: str) -> str:
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            return line
    return ""


def _tool_versions(text: str) -> List[Tuple[str, str]]:
    found = []
    for line in text.splitlines():
        parts = line.split("#", 1)[0].split()
        if len(parts) >= 2 and _NAME.match(parts[0]):
            found.append((parts[0], parts[1]))
    return found


def nesting_exceeds(text: str, limit: int = MAX_NESTING) -> bool:
    """True when brackets nest deeper than `limit` outside strings (checked before parsing so that a hostile
    document never reaches the recursive parser)."""
    depth = 0
    in_string = False
    escaped = False
    for char in text:
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
        elif char == '"':
            in_string = True
        elif char in "[{":
            depth += 1
            if depth > limit:
                return True
        elif char in "]}":
            depth = max(0, depth - 1)
    return False


def _package_json(text: str) -> List[Tuple[str, str]]:
    if nesting_exceeds(text):
        raise ValueError(f"nested deeper than {MAX_NESTING} levels")
    try:
        data = json.loads(text)
    except (ValueError, RecursionError):
        raise ValueError("not valid JSON") from None
    found: List[Tuple[str, str]] = []
    engines = data.get("engines") if isinstance(data, dict) else None
    if isinstance(engines, dict):
        for name, value in engines.items():
            if isinstance(name, str) and _NAME.match(name) and isinstance(value, str):
                found.append((name, value))
    manager = data.get("packageManager") if isinstance(data, dict) else None
    if isinstance(manager, str) and "@" in manager:
        name, _, value = manager.partition("@")
        if _NAME.match(name):
            found.append((name, value.split("+", 1)[0]))
    return found


def _pubspec(text: str) -> List[Tuple[str, str]]:
    found = []
    inside = False
    for line in text.splitlines():
        if re.match(r"^environment\s*:", line):
            inside = True
            continue
        if inside and line and not line[0].isspace():
            inside = False
        match = re.match(r"^\s+(sdk|flutter)\s*:\s*(.+?)\s*(?:#.*)?$", line) if inside else None
        if match:
            found.append(("dart" if match[1] == "sdk" else "flutter", match[2]))
    return found


def _pyproject(text: str) -> List[Tuple[str, str]]:
    match = re.search(r"(?m)^\s*requires-python\s*=\s*(.+?)\s*(?:#.*)?$", text)
    return [("python", match[1])] if match else []


_PARSERS = {
    ".tool-versions": _tool_versions,
    ".python-version": lambda t: [("python", _first_line(t))],
    ".nvmrc": lambda t: [("node", _first_line(t))],
    ".node-version": lambda t: [("node", _first_line(t))],
    "package.json": _package_json,
    "pubspec.yaml": _pubspec,
    "pyproject.toml": _pyproject,
}


def tools_from(files: Mapping[str, Tuple[str, str]]) -> Dict[str, Dict[str, str]]:
    """`files` maps a metadata file name to `('text', content)` or `('unavailable', reason)`; names not present in
    the project are simply absent. Returns tool entries keyed by tool name (the file name is appended on a clash)."""
    tools: Dict[str, Dict[str, str]] = {}

    def add(name: str, source: str, state: str, value: str) -> None:
        if find_secrets(name) or redact(name) != name:
            name, state, value = source, "unavailable", "a tool name looked like a secret and was not kept"
        key = name if name not in tools else f"{name} ({source})"
        tools[key] = {state: value, "source": source, "basis": BASIS}

    for source in FILES:
        if source not in files:
            continue
        kind, payload = files[source]
        if kind != "text":
            add(source, source, "unavailable", payload)
            continue
        try:
            pairs = _PARSERS[source](payload)
        except ValueError as exc:
            add(source, source, "unavailable", str(exc))
            continue
        except Exception:  # any other failure for one file never hides the object or other files
            add(source, source, "unavailable", "the file could not be interpreted")
            continue
        for name, raw in pairs:
            try:
                state, value = classify(raw)
            except Exception:
                state, value = "unavailable", "the value could not be interpreted"
            add(name, source, state, value)
    return tools


def _clean(text: str) -> str:
    return _PLATFORM.sub("", text).strip()[:64]


def environment_record(head: Optional[str], tools: Mapping[str, Dict[str, str]]) -> Dict[str, Any]:
    """The `environment` object recorded on a result, captured before the process starts."""
    commit = head if head and re.fullmatch(r"[0-9a-f]{40,64}", head) else None
    system = " ".join(part for part in (_clean(platform.system()), _clean(platform.release()),
                                        _clean(platform.machine())) if part)
    return {"captured": CAPTURED, "head": commit, "os": system or "unknown",
            "engine_python": _clean(platform.python_version()) or "unknown", "tools": dict(tools)}
