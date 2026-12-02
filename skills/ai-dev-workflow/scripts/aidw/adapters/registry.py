"""Versioned, inert technology adapters and bounded read-only evaluation.

The registry is deliberately disconnected from setup recommendations. Adapter
commands are metadata only; this module never executes them.
"""
from __future__ import annotations

import fnmatch
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, List, Optional, Sequence, Tuple

from aidw.adapters.safe_manifest import probe_manifest, read_manifest, valid_relative_path
from aidw.errors import WorkflowError
from aidw.infra.gitutil import run_git
from aidw.infra.secrets import find_secrets


MAX_BUNDLE_BYTES = 256 * 1024
MAX_ADAPTERS = 128
MAX_INVENTORY = 4096
MAX_EVIDENCE = 64
_IDENTIFIER = re.compile(r"^[a-z][a-z0-9-]{0,63}$")
_KEY = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]*(?:\.[A-Za-z_][A-Za-z0-9_-]*)*$")
_BARE = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]*$")
_GLOB = re.compile(r"^[A-Za-z0-9_./*? -]{1,256}$")
_VALUE = re.compile(r"(?:true|false|[+-]?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?|"
                    r'"(?:[^"\\]|\\[btnfr"\\])*"|\'[^\']*\')')


@dataclass(frozen=True)
class Condition:
    operator: str
    path: str
    operand: str = ""


@dataclass(frozen=True)
class CheckProposal:
    id: str
    name: str
    command: str


@dataclass(frozen=True)
class Adapter:
    id: str
    name: str
    detect: Tuple[Condition, ...]
    technology: str = ""
    framework: str = ""
    package_manager: str = ""
    confidence: str = ""
    checks: Tuple[CheckProposal, ...] = ()


@dataclass(frozen=True)
class Evaluation:
    status: str  # match, nonmatch, error
    evidence: Tuple[str, ...] = ()
    reason: str = ""
    declared_confidence: str = ""


class AdapterError(ValueError):
    """Invalid bundled data or unsafe evaluation input; messages omit input values."""


def _safe_text(value: Any, maximum: int) -> bool:
    return isinstance(value, str) and 0 < len(value) <= maximum and value.strip() != "" and \
        all(char.isprintable() for char in value) and not find_secrets(value)


def _safe_path(value: Any) -> bool:
    return _safe_text(value, 512) and valid_relative_path(value) and not find_secrets(value)


def _key_path(value: Any) -> bool:
    return _safe_text(value, 256) and _KEY.fullmatch(value) is not None


def _condition(raw: Any) -> Condition:
    if not isinstance(raw, dict) or len(raw) != 1:
        raise AdapterError("condition must contain exactly one supported operator")
    operator, value = next(iter(raw.items()))
    if operator in ("file", "glob"):
        if operator == "glob":
            if not _safe_path(value) or not _GLOB.fullmatch(value):
                raise AdapterError("invalid glob operand")
        elif not _safe_path(value):
            raise AdapterError("invalid file operand")
        return Condition(operator, value)
    if operator not in ("contains", "json_has", "toml_has") or not isinstance(value, dict):
        raise AdapterError("unsupported condition operator or operand")
    expected = {"path", "literal" if operator == "contains" else "key"}
    if set(value) != expected or not _safe_path(value.get("path")):
        raise AdapterError("invalid condition path or fields")
    operand = value["literal"] if operator == "contains" else value["key"]
    if not (_safe_text(operand, 256) if operator == "contains" else _key_path(operand)):
        raise AdapterError("invalid condition operand")
    return Condition(operator, value["path"], operand)


def validate_adapter(raw: Any) -> Adapter:
    """Validate and freeze one adapter; never activate a partial document."""
    if not isinstance(raw, dict) or set(raw) - {
        "schema_version", "id", "name", "detect", "technology", "framework", "package_manager",
        "confidence", "checks",
    } or not {"schema_version", "id", "name", "detect"}.issubset(raw):
        raise AdapterError("invalid adapter fields")
    if type(raw["schema_version"]) is not int or raw["schema_version"] != 1:
        raise AdapterError("unsupported adapter schema version")
    if not isinstance(raw["id"], str) or not _IDENTIFIER.fullmatch(raw["id"]):
        raise AdapterError("invalid adapter ID")
    if not _safe_text(raw["name"], 120):
        raise AdapterError("invalid adapter name")
    for field in ("technology", "framework", "package_manager"):
        if field in raw and not _safe_text(raw[field], 120):
            raise AdapterError(f"invalid {field} metadata")
    if "confidence" in raw and raw["confidence"] not in ("low", "medium", "high"):
        raise AdapterError("invalid confidence label")
    detect = raw["detect"]
    if not isinstance(detect, list) or not 1 <= len(detect) <= 32:
        raise AdapterError("detect must contain 1 to 32 conditions")
    conditions = tuple(_condition(item) for item in detect)
    checks = raw.get("checks", [])
    if not isinstance(checks, list) or len(checks) > 32:
        raise AdapterError("invalid proposed checks")
    proposals = []
    for item in checks:
        if not isinstance(item, dict) or set(item) != {"id", "name", "command"} or \
                not isinstance(item["id"], str) or not _IDENTIFIER.fullmatch(item["id"]) or \
                not _safe_text(item["name"], 120) or not _safe_text(item["command"], 512):
            raise AdapterError("invalid proposed check metadata")
        proposals.append(CheckProposal(item["id"], item["name"], item["command"]))
    return Adapter(raw["id"], raw["name"], conditions, raw.get("technology", ""),
                   raw.get("framework", ""), raw.get("package_manager", ""),
                   raw.get("confidence", ""), tuple(proposals))


def load_registry(directory: Optional[Path] = None) -> Tuple[Adapter, ...]:
    """Load only bundled assets (or a test-supplied directory), all or nothing."""
    folder = directory or Path(__file__).with_name("bundled")
    if not folder.is_dir():
        raise AdapterError("bundled adapter directory is missing")
    paths = sorted(folder.glob("*.json"), key=lambda path: path.name)
    if not paths:
        raise AdapterError("bundled adapter directory is empty")
    if len(paths) > MAX_ADAPTERS:
        raise AdapterError("bundled adapter count exceeds limit")
    loaded: List[Adapter] = []
    seen = set()
    for path in paths:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_BUNDLE_BYTES:
            raise AdapterError("bundled adapter file is unsafe or over limit")
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            raise AdapterError("bundled adapter JSON cannot be read") from exc
        adapter = validate_adapter(raw)
        if adapter.id in seen:
            raise AdapterError(f"duplicate bundled adapter ID: {adapter.id}")
        seen.add(adapter.id)
        loaded.append(adapter)
    return tuple(loaded)


def _inventory(repo: Path, files: Sequence[str], component_root: str) -> Tuple[str, ...]:
    if component_root != "." and not _safe_path(component_root):
        raise AdapterError("invalid component root")
    if len(files) > MAX_INVENTORY:
        raise AdapterError("eligible inventory exceeds evaluation limit")
    normalized = set()
    try:
        actual = set(run_git(repo, ["ls-files", "-co", "--exclude-standard", "-z"]).split("\0"))
    except (WorkflowError, OSError) as exc:
        raise AdapterError("Git eligibility could not be verified") from exc
    for rel in files:
        if not _safe_path(rel):
            raise AdapterError("invalid eligible inventory path")
        if rel not in actual:
            raise AdapterError("supplied path is not Git-eligible")
        if component_root == "." or rel.startswith(component_root + "/"):
            normalized.add(rel)
    return tuple(sorted(normalized))


def _candidate(component_root: str, path: str) -> str:
    return path if component_root == "." else component_root + "/" + path


def _missing_on_disk(repo: Path, rel: str) -> bool:
    try:
        (repo / rel).lstat()
        return False
    except FileNotFoundError:
        return True
    except OSError:
        return False


def _strip_toml_comment(line: str) -> str:
    quote = ""
    escaped = False
    for index, char in enumerate(line):
        if escaped:
            escaped = False
        elif quote == '"' and char == "\\":
            escaped = True
        elif char == quote:
            quote = ""
        elif not quote and char in ('"', "'"):
            quote = char
        elif not quote and char == "#":
            return line[:index]
    if quote:
        raise AdapterError("unsupported TOML syntax")
    return line


def _toml_keys(content: str) -> Tuple[str, ...]:
    """Strict Python-3.9-compatible subset: bare tables/keys and scalar/flat arrays."""
    table = ""
    keys = []
    seen = set()
    for source_line in content.splitlines():
        line = _strip_toml_comment(source_line).strip()
        if not line:
            continue
        if line.startswith("["):
            if not line.endswith("]") or line.startswith("[[") or not _key_path(line[1:-1]):
                raise AdapterError("unsupported TOML syntax")
            table = line[1:-1]
            continue
        if "=" not in line:
            raise AdapterError("unsupported TOML syntax")
        key, value = (part.strip() for part in line.split("=", 1))
        if not _BARE.fullmatch(key):
            raise AdapterError("unsupported TOML syntax")
        if value.startswith("[") and value.endswith("]"):
            body = value[1:-1].strip()
            elements = [item.strip() for item in body.split(",")] if body else []
            if any(not _VALUE.fullmatch(item) for item in elements):
                raise AdapterError("unsupported TOML syntax")
        elif not _VALUE.fullmatch(value):
            raise AdapterError("unsupported TOML syntax")
        complete = f"{table}.{key}" if table else key
        if complete in seen:
            raise AdapterError("unsupported TOML syntax")
        seen.add(complete)
        keys.append(complete)
    return tuple(keys)


def _one(repo: Path, inventory: Tuple[str, ...], component_root: str, condition: Condition) -> Evaluation:
    rel = _candidate(component_root, condition.path)
    eligible = set(inventory)
    if condition.operator == "glob":
        matches = tuple(path for path in inventory if fnmatch.fnmatchcase(path, rel))
        if not matches:
            return Evaluation("nonmatch", reason="no eligible path matched")
        live = []
        for path in matches:
            if _missing_on_disk(repo, path):
                continue
            if not probe_manifest(repo, path):
                return Evaluation("error", reason="matched file could not be inspected safely")
            live.append(path)
            if len(live) > MAX_EVIDENCE:
                return Evaluation("error", reason="glob evidence limit reached")
        return Evaluation("match", tuple(live)) if live else \
            Evaluation("nonmatch", reason="no eligible file is present")
    if rel not in eligible:
        return Evaluation("nonmatch", reason="file is absent from eligible inventory")
    if _missing_on_disk(repo, rel):
        return Evaluation("nonmatch", reason="eligible file is absent on disk")
    if condition.operator == "file":
        return Evaluation("match", (rel,)) if probe_manifest(repo, rel) else \
            Evaluation("error", reason="eligible file could not be inspected safely")
    content = read_manifest(repo, rel, errors="strict")
    if content is None:
        return Evaluation("error", reason="eligible file is unreadable, unsafe or over limit")
    if condition.operator == "contains":
        matched = condition.operand in content
    elif condition.operator == "json_has":
        try:
            value = json.loads(content)
        except ValueError:
            return Evaluation("error", reason="eligible JSON is malformed")
        for part in condition.operand.split("."):
            if not isinstance(value, dict) or part not in value:
                return Evaluation("nonmatch", reason="JSON object key is absent")
            value = value[part]
        matched = True
    else:
        try:
            matched = condition.operand in _toml_keys(content)
        except AdapterError:
            return Evaluation("error", reason="unsupported TOML syntax")
    return Evaluation("match", (rel,)) if matched else Evaluation("nonmatch", reason="condition did not match")


def evaluate_adapter(adapter: Adapter, repo: Path, files: Sequence[str], component_root: str = ".") -> Evaluation:
    """Evaluate all declared conditions without executing or configuring checks."""
    if not repo.is_absolute() or not repo.is_dir():
        return Evaluation("error", reason="repository root is invalid")
    try:
        inventory = _inventory(repo, files, component_root)
    except AdapterError as exc:
        return Evaluation("error", reason=str(exc))
    evidence: List[str] = []
    any_nonmatch = False
    for condition in adapter.detect:
        result = _one(repo, inventory, component_root, condition)
        if result.status == "error":
            return result
        if result.status == "nonmatch":
            any_nonmatch = True
        else:
            evidence.extend(result.evidence)
    if any_nonmatch:
        return Evaluation("nonmatch", reason="one or more conditions did not match")
    return Evaluation("match", tuple(sorted(set(evidence))),
                      declared_confidence=adapter.confidence)
