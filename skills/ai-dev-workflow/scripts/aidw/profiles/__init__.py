"""Read-only engineering profile registry.

Guide text is untrusted reference data. This module does not interpret it as
instructions or use a profile to affect setup, approval, or execution.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from aidw.adapters.safe_manifest import read_manifest
from aidw.errors import WorkflowError
from aidw.records.engineering import parse_json
from aidw.store.engineering_io import parent
from .windows_inventory import pinned_directory

PACKAGE = Path(__file__).resolve().parent
SCHEMA = json.loads((PACKAGE / "profile.schema.json").read_text(encoding="utf-8"))
ID = re.compile(SCHEMA["properties"]["id"]["pattern"])
MAX_PROFILES = 128
PROFILE_LIMIT = 64 * 1024
GUIDE_LIMIT = 32 * 1024
TOTAL_LIMIT = 256 * 1024


@dataclass(frozen=True)
class Profile:
    id: str
    origin: str
    relative_path: str
    digest: str
    data: dict[str, Any]
    guides: dict[str, str]


@dataclass(frozen=True)
class ProfileIssue:
    id: Optional[str]
    origin: str
    reason: str


@dataclass(frozen=True)
class Registry:
    profiles: tuple[Profile, ...]
    issues: tuple[ProfileIssue, ...]


def _valid(value: Any, schema: dict[str, Any]) -> bool:
    """Evaluate only the keywords used by the shipped closed profile schema."""
    kind = schema["type"]
    if kind == "integer":
        # JSON Schema defines mathematically integral JSON numbers as integers.
        return type(value) in (int, float) and value == schema["const"]
    if kind == "boolean":
        return type(value) is bool
    if kind == "string":
        return isinstance(value, str) and schema.get("minLength", 0) <= len(value) <= schema.get("maxLength", 2048) \
            and ("enum" not in schema or value in schema["enum"]) \
            and ("pattern" not in schema or re.fullmatch(schema["pattern"], value) is not None)
    if kind == "array":
        return isinstance(value, list) and len(value) <= schema["maxItems"] \
            and all(_valid(item, schema["items"]) for item in value)
    if not isinstance(value, dict):
        return False
    if "propertyNames" in schema:
        return len(value) <= schema["maxProperties"] and all(
            _valid(key, schema["propertyNames"]) and _valid(item, schema["additionalProperties"])
            for key, item in value.items())
    return set(value) == set(schema["required"]) and all(
        _valid(value[key], child) for key, child in schema["properties"].items())


def _read(root: Path, rel: str, limit: int) -> str:
    raw = read_manifest(root, rel, limit, errors="strict", normalize=False)
    if raw is None:
        raise WorkflowError("Unreadable, unsafe or oversized profile input.")
    return raw


def _inventory(root: Path, folder: str) -> list[str]:
    try:
        if os.name == "nt":
            with pinned_directory(root, folder) as directory, os.scandir(directory) as scan:
                entries = list(itertools.islice(scan, MAX_PROFILES + 1))
        else:
            with parent(root, folder + "/profile.json") as (_, fd), os.scandir(fd) as scan:
                entries = list(itertools.islice(scan, MAX_PROFILES + 1))
    except FileNotFoundError:
        return []
    if len(entries) > MAX_PROFILES:
        raise WorkflowError("Profile directory exceeds the inventory limit.")
    return sorted(entry.name for entry in entries if ID.fullmatch(entry.name))


def _load(root: Path, folder: str, ident: str, origin: str) -> Profile:
    relative = f"{folder}/{ident}/profile.json"
    raw = _read(root, relative, PROFILE_LIMIT)
    data = parse_json(raw)
    if not _valid(data, SCHEMA) or data["id"] != ident:
        raise WorkflowError("Profile does not satisfy the v1 schema and folder identity.")
    guides: dict[str, str] = {}
    size = len(raw.encode("utf-8"))
    for name in sorted(set(data["guides"])):
        guide = _read(root, f"{folder}/{ident}/{name}", GUIDE_LIMIT)
        size += len(guide.encode("utf-8"))
        if size > TOTAL_LIMIT:
            raise WorkflowError("Profile inputs exceed the combined size limit.")
        guides[name] = guide
    digest = hashlib.sha256()
    for name, content in sorted({"profile.json": raw, **guides}.items()):
        for part in (name.encode("utf-8"), content.encode("utf-8")):
            digest.update(len(part).to_bytes(8, "big"))
            digest.update(part)
    return Profile(ident, origin, relative, digest.hexdigest(), data, guides)


def inspect_profiles(repo: Path) -> Registry:
    """List effective profiles and scoped issues. An invalid override shadows its bundled ID."""
    repo = repo.resolve()
    sources = [("shipped", PACKAGE, "bundled"), ("project", repo, ".ai-dev-workflow/profiles")]
    effective: dict[str, tuple[str, Path, str]] = {}
    issues: list[ProfileIssue] = []
    for origin, root, folder in sources:
        try:
            effective.update({ident: (origin, root, folder) for ident in _inventory(root, folder)})
        except (OSError, WorkflowError):
            issues.append(ProfileIssue(None, origin, "Cannot safely enumerate profile directory."))
            if origin == "project":
                return Registry((), tuple(issues))
    profiles = []
    for ident, (origin, root, folder) in sorted(effective.items()):
        try:
            profiles.append(_load(root, folder, ident, origin))
        except (WorkflowError, ValueError, RecursionError) as exc:
            reason = str(exc) if isinstance(exc, WorkflowError) else "Invalid profile content."
            issues.append(ProfileIssue(ident, origin, reason))
    return Registry(tuple(profiles), tuple(issues))
