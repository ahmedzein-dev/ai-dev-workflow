"""Apply confirmed profile rules to recorded task scope."""
from __future__ import annotations

import hashlib
import json
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any, Optional, Sequence

from aidw.core.profile_activation import confirmed_profiles
from aidw.errors import WorkflowError
from aidw.infra.gitutil import change_set
from aidw.infra.secrets import redact_record_privacy
from aidw.store.config import config_path


def inspect(repo: Path, state: dict[str, Any], *, prospective_paths: Sequence[str] = ()) -> dict[str, Any]:
    scope = state.get("depth", {})
    if state.get("status") == "closed" or (not config_path(repo).exists() and not config_path(repo).is_symlink()):
        # Legacy task-only fixtures and checkouts without project profile setup.
        return {"minimum": None, "matches": [], "selection": [], "problem": None}
    try:
        profiles = confirmed_profiles(repo)
    except WorkflowError:
        return {"minimum": None, "matches": [], "selection": [],
                "problem": "Confirmed profile inputs cannot be verified. Review and confirm profiles again."}
    paths = set(scope.get("affected_paths", ())) | set(prospective_paths)
    baseline = state.get("baseline", {}).get("implementation")
    if baseline and any(rule["kind"] == "path" for p in profiles for rule in p.data["minimum_depth"]):
        paths.update(change_set(repo, baseline, state.get("excluded", ()))["task"])
    matches = []
    for profile in sorted(profiles, key=lambda item: item.id):
        for index, rule in enumerate(profile.data["minimum_depth"], 1):
            if rule["kind"] == "path":
                evidence = ["[redacted path]" if not path.isprintable() else redact_record_privacy(path)
                            for path in sorted(paths) if fnmatchcase(path, rule["value"])]
            else:
                evidence = [topic for topic in scope.get("topics", []) if topic == rule["value"]]
            if evidence:
                matches.append({"rule": f"{profile.id}:minimum-depth:{index}", "kind": rule["kind"],
                                "level": rule["level"], "mandatory": rule["mandatory"], "evidence": evidence})
    return {"minimum": max((r["level"] for r in matches if r["mandatory"]), default=None),
            "matches": matches, "selection": [(p.id, p.origin, p.digest) for p in profiles], "problem": None}


def guard(policy: dict[str, Any], level: Optional[str]) -> list[str]:
    if policy["problem"]:
        return [policy["problem"]]
    required = policy["minimum"]
    if required and (level is None or level < required):
        rules = ", ".join(f"{row['rule']} ({row['level']}, {', '.join(row['evidence'])})"
                          for row in policy["matches"] if row["mandatory"])
        return [f"Depth {level or 'unresolved'} is below mandatory minimum {required}. Matched rules: {rules}."]
    return []


def apply_status(policy: dict[str, Any], status: dict[str, Any]) -> dict[str, Any]:
    status["minimum_depth"] = policy
    status["depth_blockers"] = guard(policy, status["resolved"])
    if policy["minimum"] and status["recommended"] < policy["minimum"]:
        status["recommended"] = policy["minimum"]
        status["rationale"] = "A confirmed profile rule sets the mandatory minimum."
        status["leading_evidence"] = ", ".join(row["rule"] for row in policy["matches"]
                                               if row["mandatory"] and row["level"] == policy["minimum"])
    if policy["selection"] or policy["problem"]:
        payload = json.dumps([status["revision"], policy], ensure_ascii=True, sort_keys=True)
        status["revision"] = hashlib.sha256(payload.encode()).hexdigest()
    return status
