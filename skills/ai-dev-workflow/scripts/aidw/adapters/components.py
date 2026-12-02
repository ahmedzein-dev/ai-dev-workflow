"""Read-only, bounded component discovery over Git's eligible file inventory."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

from aidw.adapters.safe_manifest import read_manifest, valid_relative_path
from aidw.infra.secrets import find_secrets


MAX_COMPONENT_DEPTH = 8
MAX_MANIFEST_CANDIDATES = 4096
_EXACT = {
    "pubspec.yaml": "Dart", "package.json": "Node.js", "pyproject.toml": "Python",
    "setup.py": "Python", "setup.cfg": "Python", "requirements.txt": "Python",
    "tox.ini": "Python", "go.mod": "Go", "Cargo.toml": "Rust",
    "build.gradle": "JVM", "build.gradle.kts": "JVM", "pom.xml": "JVM",
    "Gemfile": "Ruby", "Package.swift": "Swift",
}


def _technology(name: str) -> str:
    if name in _EXACT:
        return _EXACT[name]
    if name.endswith((".csproj", ".sln")) and name not in (".csproj", ".sln"):
        return ".NET"
    return ""


def _attributes(name: str, content: str) -> Tuple[List[str], List[str], bool]:
    frameworks: List[str] = []
    managers: List[str] = []
    if name == "pubspec.yaml":
        if re.search(r"(?m)^\s+sdk:\s*flutter\s*$", content):
            frameworks.append("Flutter")
        managers.append("pub")
    elif name == "package.json":
        try:
            data = json.loads(content)
        except (ValueError, TypeError):
            data = None
        if isinstance(data, dict):
            deps = data.get("dependencies") or {}
            dev = data.get("devDependencies") or {}
            names = set(deps) | set(dev) if isinstance(deps, dict) and isinstance(dev, dict) else set()
            for package, label in (("react", "React"), ("next", "Next.js"), ("vue", "Vue"),
                                   ("@angular/core", "Angular")):
                if package in names:
                    frameworks.append(label)
            manager = data.get("packageManager")
            if isinstance(manager, str):
                match = re.match(r"^(npm|pnpm|yarn|bun)@", manager)
                if match:
                    managers.append(match.group(1))
        else:
            return frameworks, managers, False
    elif name == "Cargo.toml":
        managers.append("Cargo")
    elif name == "Gemfile":
        managers.append("Bundler")
    elif name == "pom.xml":
        managers.append("Maven")
    elif name in ("build.gradle", "build.gradle.kts"):
        managers.append("Gradle")
    elif name == "Package.swift":
        managers.append("Swift Package Manager")
    return frameworks, managers, True


def discover_components(repo: Path, files: Sequence[str]) -> Dict[str, Any]:
    """Return stable component records and coverage notes, without reading other paths."""
    eligible = {rel for rel in files if valid_relative_path(rel) and not find_secrets(rel)}
    notes: List[str] = []
    rejected = len(files) - len(eligible)
    if rejected:
        notes.append(f"Skipped {rejected} invalid Git inventory path(s).")
    candidates = sorted(rel for rel in eligible if _technology(rel.rsplit("/", 1)[-1]))
    deep = [rel for rel in candidates if rel.count("/") > MAX_COMPONENT_DEPTH]
    candidates = [rel for rel in candidates if rel.count("/") <= MAX_COMPONENT_DEPTH]
    if deep:
        notes.append(f"Skipped {len(deep)} manifest(s) beyond directory depth {MAX_COMPONENT_DEPTH}.")
    if len(candidates) > MAX_MANIFEST_CANDIDATES:
        notes.append(f"Inspected only the first {MAX_MANIFEST_CANDIDATES} manifest paths; "
                     f"{len(candidates) - MAX_MANIFEST_CANDIDATES} omitted.")
        candidates = candidates[:MAX_MANIFEST_CANDIDATES]
    grouped: Dict[str, List[str]] = {}
    for rel in candidates:
        directory = rel.rsplit("/", 1)[0] if "/" in rel else "."
        grouped.setdefault(directory, []).append(rel)
    components: List[Dict[str, Any]] = []
    for directory, manifests in sorted(grouped.items()):
        technologies = sorted({_technology(rel.rsplit("/", 1)[-1]) for rel in manifests})
        frameworks: List[str] = []
        managers: List[str] = []
        unreadable: List[str] = []
        malformed: List[str] = []
        for rel in manifests:
            content = read_manifest(repo, rel)
            if content is None:
                unreadable.append(rel)
                continue
            found_frameworks, found_managers, parsed = _attributes(rel.rsplit("/", 1)[-1], content)
            frameworks.extend(found_frameworks)
            managers.extend(found_managers)
            if not parsed:
                malformed.append(rel)
        if unreadable or malformed:
            reason = "Some manifest content was unavailable, unsafe or malformed; attributes may be incomplete."
            confidence = "low"
        else:
            reason = "Recognized manifest paths and safely inspected bounded file content; unsupported details remain unknown."
            confidence = "medium"
        components.append({"path": directory, "technologies": technologies,
                           "frameworks": sorted(set(frameworks)), "package_managers": sorted(set(managers)),
                           "evidence": manifests, "confidence": confidence, "reason": reason,
                           "uncertain_files": sorted(unreadable + malformed)})
    return {"components": components, "coverage_notes": notes}
