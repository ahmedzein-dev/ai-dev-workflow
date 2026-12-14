"""Read-only report of profile topics and their recorded applicability for one task."""
from __future__ import annotations

from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any

from aidw.core.profile_activation import confirmed_profiles, selected_ids
from aidw.errors import WorkflowError
from aidw.infra.secrets import redact_record_privacy
from aidw.profiles import Profile, inspect_profiles

UI_PROFILES = ("frontend", "mobile")
# Owned by the frontend and mobile profiles; only IDs those profiles (or a project override) define are reported.
DESIGN_TOPICS = ("ui-ux-design", "visual-interaction-design", "accessibility", "interaction-states",
                 "responsive-behavior")


def _safe(path: str) -> str:
    return "[redacted path]" if not path.isprintable() else redact_record_privacy(path)


def build(repo: Path, state: dict[str, Any]) -> dict[str, Any]:
    """Merge the topics of the confirmed profiles by ID with each task disposition. Writes nothing."""
    registry = inspect_profiles(repo)
    available = {profile.id: profile for profile in registry.profiles}
    fallback = None
    try:
        profiles: list[Profile] = list(confirmed_profiles(repo))
    except WorkflowError as exc:
        profiles = []
        named = selected_ids(repo)
        fallback = ((f"Confirmed profile {', '.join(named)} is missing, modified or invalid. " if named else "")
                    + f"{exc} Using the generic topics.")
    if not profiles:
        if "generic" in available:
            profiles = [available["generic"]]
        fallback = fallback or "No confirmed profile selection; using the generic profile."
    metadata = state.get("depth", {})
    paths = sorted(metadata.get("affected_paths", ()))
    reasons: list[str] = [f"profile {p.id} is active" for p in profiles if p.id in UI_PROFILES]
    matched_by_paths: list[str] = []
    generic_roots = ("android/", "ios/", "web/")
    ui_suffixes = (".dart", ".kt", ".java", ".swift", ".m", ".tsx", ".jsx", ".vue", ".svelte", ".html", ".css",
                   ".storyboard", ".xib")
    for ident in UI_PROFILES:
        profile = available.get(ident)
        if profile is None:
            continue
        hits = [path for path in paths for rule in profile.data["applicability"]
                if rule["kind"] == "path" and fnmatchcase(path, rule["value"])
                and (not path.startswith(generic_roots) or path.lower().endswith(ui_suffixes))]
        if hits:
            reasons.append(f"affected path {_safe(hits[0])} matches the {ident} profile")
            if all(p.id != ident for p in profiles):
                matched_by_paths.append(ident)
                profiles.append(profile)
    topics: dict[str, dict[str, Any]] = {}
    for profile in sorted(profiles, key=lambda item: item.id):
        for topic, data in profile.data["topics"].items():
            row = topics.setdefault(topic, {"id": topic, "question": data["question"], "reason": data["reason"],
                                            "profiles": []})
            row["profiles"].append(profile.id)
            if data["question"] != row["question"]:
                row.setdefault("other_questions", {})[profile.id] = data["question"]
    applied = set(metadata.get("topics", ()))
    not_applicable = metadata.get("topics_na", {})
    ui_work = bool(reasons)
    rows = []
    for topic in sorted(topics):
        row = topics[topic]
        design = ui_work and topic in DESIGN_TOPICS
        if topic in not_applicable:
            row.update(disposition="not applicable", reason_recorded=redact_record_privacy(not_applicable[topic]))
        elif topic in applied:
            row["disposition"] = "applied"
        else:
            row["disposition"] = "unrecorded"
            if design:
                row["default"] = "applied"
        row["design"] = design
        rows.append(row)
    known = set(topics)
    advisories = [
        f"UI work: design topic '{row['id']}' has no recorded disposition and is treated as applied. Record "
        f"`depth {state['id']} --topic {row['id']}` or `--topic-na {row['id']}=<reason>`."
        for row in rows if row["design"] and row["disposition"] == "unrecorded"]
    return {"task": state["id"], "profiles": [{"id": p.id, "origin": p.origin} for p in profiles],
            "fallback": fallback, "matched_by_paths": matched_by_paths,
            "ui_work": {"active": ui_work, "reasons": reasons},
            "topics": rows,
            "recorded_outside_profiles": sorted((applied | set(not_applicable)) - known),
            "issues": [{"id": i.id, "origin": i.origin, "reason": i.reason} for i in registry.issues],
            "advisories": advisories}


def ui_advisories(repo: Path, state: dict[str, Any]) -> list[str]:
    """Advisory lines for unrecorded design topics; never raises and never blocks."""
    if state.get("status") == "closed":
        return []
    try:
        return build(repo, state)["advisories"]
    except (WorkflowError, OSError, ValueError):
        return []


def render(result: dict[str, Any]) -> str:
    lines = [f"Topics for '{result['task']}' from profiles: "
             + (", ".join(f"{p['id']} ({p['origin']})" for p in result["profiles"]) or "none")]
    if result["fallback"]:
        lines.append(f"Note: {result['fallback']}")
    for ident in result["matched_by_paths"]:
        lines.append(f"Note: profile {ident} is included because affected paths match its applicability; "
                     "it is not confirmed (`profiles`).")
    for issue in result["issues"]:
        lines.append(f"Profile issue: {issue['id'] or 'directory'} ({issue['origin']}): {issue['reason']}")
    if result["ui_work"]["active"]:
        lines.append("UI work: " + "; ".join(result["ui_work"]["reasons"]) + ". Design topics default to applied.")
    for row in result["topics"]:
        status = row["disposition"]
        if status == "not applicable":
            status += f" - {row['reason_recorded']}"
        elif status == "unrecorded" and row.get("default"):
            status += " (defaults to applied)"
        lines.append(f"  {row['id']} [{status}] from {', '.join(row['profiles'])}: {row['question']}")
    for topic in result["recorded_outside_profiles"]:
        lines.append(f"  {topic} [recorded] not defined by any listed profile")
    for line in result["advisories"]:
        lines.append(f"Advisory: {line}")
    return "\n".join(lines)
