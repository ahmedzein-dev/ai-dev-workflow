"""Explicit, revision-bound profile selection from discovered components."""
from __future__ import annotations

import hashlib
import json
from contextlib import contextmanager
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any, Iterator, Sequence

from aidw.adapters.safe_manifest import read_manifest
from aidw.core.setup import discover_project
from aidw.errors import WorkflowError
from aidw.infra.secrets import assert_no_secrets
from aidw.infra.text import save_json
from aidw.profiles import Profile, inspect_profiles
from aidw.records.engineering import parse_json
from aidw.store.config import config_path
from aidw.store.lock import locked_project_config

@contextmanager
def project_config_lock(repo: Path) -> Iterator[None]:
    try:
        with locked_project_config(repo):
            yield
    except OSError as exc:
        raise WorkflowError("Project configuration I/O failed. Inspect setup and retry the review.") from exc


def _fingerprint(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True).encode()).hexdigest()


def _config(repo: Path) -> tuple[dict[str, Any], str]:
    current = read_manifest(repo, config_path(repo).relative_to(repo).as_posix(), errors="strict", normalize=False)
    if current is None:
        raise WorkflowError("Profile activation requires readable project configuration. Run setup first.")
    config = parse_json(current)
    if not isinstance(config, dict) or config.get("schema") != 1:
        raise WorkflowError("Invalid project configuration.")
    return config, hashlib.sha256(current.encode()).hexdigest()


def _selection(profile: Profile) -> dict[str, str]:
    return {"id": profile.id, "digest": profile.digest, "origin": profile.origin}


def selected_ids(repo: Path) -> list[str]:
    """IDs named in the confirmed selection, without verifying them (for reports only)."""
    try:
        chosen = _config(repo)[0].get("engineering_profiles", [])
    except WorkflowError:
        return []
    return [item["id"] for item in chosen if isinstance(item, dict) and isinstance(item.get("id"), str)] \
        if isinstance(chosen, list) else []


def confirmed_profiles(repo: Path) -> tuple[Profile, ...]:
    """Resolve only the exact current confirmed selection, or request re-review."""
    config, revision = _config(repo)
    chosen = config.get("engineering_profiles", [])
    if not isinstance(chosen, list):
        raise WorkflowError("Invalid confirmed selection. Review profiles again.")
    if not chosen:
        return ()
    profiles = {profile.id: profile for profile in inspect_profiles(repo).profiles}
    result = []
    for item in chosen:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            raise WorkflowError("Invalid confirmed selection. Review profiles again.")
        profile = profiles.get(item["id"])
        if profile is None or item != _selection(profile) or profile in result:
            raise WorkflowError("A confirmed profile changed or became unavailable. Review profiles again.")
        result.append(profile)
    if _config(repo)[1] != revision:
        raise WorkflowError("Project configuration changed during inspection. Review profiles again.")
    return tuple(result)


def _matches(profile: Profile, components: list[dict[str, Any]]) -> list[str]:
    matches = set()
    for component in components:
        signals = {"path": (component["path"], *component["evidence"]), "technology": component["technologies"],
                   "framework": component["frameworks"], "component": (component["path"],)}
        for rule in profile.data["applicability"]:
            if any(fnmatchcase(value, rule["value"]) if rule["kind"] == "path" else value == rule["value"]
                   for value in signals[rule["kind"]]):
                matches.add(component["path"])
    return sorted(matches)


def proposal(repo: Path, ids: Sequence[str] = ()) -> dict[str, Any]:
    config, config_revision = _config(repo)
    detection = discover_project(repo)
    components = detection["components"]
    registry = inspect_profiles(repo)
    profiles = {profile.id: profile for profile in registry.profiles}
    matches = {profile.id: _matches(profile, components) for profile in registry.profiles if profile.id != "generic"}
    suggested = sorted(ident for ident, paths in matches.items() if paths)
    if not suggested:
        generic = profiles.get("generic")
        if generic is not None:
            suggested = ["generic"]
    selected = sorted(set(ids)) if ids else suggested
    if any(ident not in profiles for ident in selected):
        raise WorkflowError("A requested profile is invalid or unavailable. Inspect profiles again.")
    selection = [_selection(profiles[ident]) for ident in selected]
    manifest_inputs = {}
    for source in sorted({source for component in components for source in component["evidence"]}):
        raw = read_manifest(repo, source, normalize=False)
        manifest_inputs[source] = _fingerprint(raw)
    reasons = {ident: paths for ident, paths in matches.items() if paths}
    current_status = "current"
    if config.get("engineering_profiles"):
        try:
            confirmed_profiles(repo)
        except WorkflowError:
            current_status = "review required"
    data = {"selection": selection, "suggested": suggested, "config_revision": config_revision,
            "component_revision": _fingerprint([components, manifest_inputs, detection["component_coverage_notes"]]),
            "matched_components": reasons, "current_status": current_status,
            "fallback_reason": ("No specialist matches the observed components. Review the effective generic profile."
                                if suggested == ["generic"] else
                                "The generic fallback is unavailable. Resolve the registry issues or review an explicit selection."
                                if not suggested else None),
            "issues": [{"id": issue.id, "origin": issue.origin, "reason": issue.reason} for issue in registry.issues]}
    from aidw.infra.workspace import Workspace
    proposal = ["profile-selection", Workspace.capture(repo.resolve()).generation, data]
    return {**data, "confirmation": _fingerprint(proposal)}


def confirm(repo: Path, ids: Sequence[str], confirmation: str) -> dict[str, Any]:
    if not ids or len(ids) != len(set(ids)):
        raise WorkflowError("Confirm the exact set of distinct profile IDs from the review.")
    _config(repo)
    with project_config_lock(repo):
        fresh = proposal(repo, ids)
        if fresh["confirmation"] != confirmation:
            raise WorkflowError("Profile inputs or configuration changed. Review the selection again.")
        config, revision = _config(repo)
        if revision != fresh["config_revision"]:
            raise WorkflowError("Project configuration changed. Review the selection again.")
        config["engineering_profiles"] = fresh["selection"]
        config["engineering_profile_confirmation"] = confirmation
        assert_no_secrets(json.dumps(config), "config.json")
        save_json(config_path(repo), config)
    return {"selection": fresh["selection"]}
