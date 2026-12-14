"""CLI helpers: loading a task from the command-line arguments and printing a task summary."""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any, Dict, Tuple
from aidw.core import guidance
from aidw.core.depth import EXPERIENCES
from aidw.infra.gitutil import find_repo
from aidw.store.config import load_config
from aidw.store.state import load_state


def require_task(args: argparse.Namespace) -> Tuple[Path, Dict[str, Any], Dict[str, Any]]:
    repo = find_repo(args.repo)
    cfg, state = load_task_view(repo, args.task)
    return repo, cfg, state


def load_task_view(repo: Path, task: str) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    return load_config(repo), load_state(repo, task)


def print_summary(info: Dict[str, Any]) -> None:
    _print_summary_lines(info, "Next")


def print_task_view(repo: Path, cfg: Dict[str, Any], state: Dict[str, Any], info: Dict[str, Any], *,
                    details: bool = False) -> None:
    """Compact recommendation first (F1.7.2); with `details` the full prior status block follows."""
    for line in guidance.render(guidance.build(repo, cfg, state, info), info):
        print(line)
    for note in info.get("scope_notes", []):
        print(f"Scope: {note}")
    for item in info.get("audit_history", []):
        print(f"Audit record: {item['sha256']} (code {item['code']}) reviewed by {item['reviewer'] or 'unknown'}")
    for line in info.get("metrics", []):
        print(f"Evidence measurement — {line}")
    if details:
        print("")
        print("Details:")
        _print_summary_lines(info, "Stage guidance")


def _print_summary_lines(info: Dict[str, Any], next_label: str) -> None:
    print(f"AIDevWorkflow task '{info['task']}' ({info.get('type')}): {info.get('title')}")
    print(f"Status: {info['status_line']}  ·  stage {info['stage_number']}/11  ·  {info['status']}"
          + ("  ·  active in this checkout" if info.get("active_here") else ""))
    for doc_name, data in info.get("approvals", {}).items():
        marker = "valid" if data["valid"] else "not valid"
        channel = data.get("channel")
        label = {"A0": " [A0 agent-recorded]", "A1": " [A1 interactive CLI, unverified operator]"}.get(channel, "")
        print(f"{doc_name.capitalize()}: {marker} — {data['message']} (current file {data['current_sha256'] or 'missing'}){label}")
    if "depth" in info:
        print_depth(info["depth"])
    if info.get("progress"):
        print("Progress: " + ", ".join(f"{s} {st}" for s, st in info["progress"].items()))
    for warning in info.get("warnings", []):
        print(f"Warning: {warning}")
    print(f"{next_label}: {info['next']}")
    print(f"Read: {info['read']}")



def print_depth(data: Dict[str, Any], *, details: bool = False) -> None:
    recommended = data["recommended"]
    print(f"Recommended depth {recommended} ({EXPERIENCES[recommended]}). {data['rationale']}")
    if data["leading_evidence"]:
        print(f"Evidence: {data['leading_evidence']}")
    if data["resolved"]:
        resolved = data["resolved"]
        print(f"Resolved depth {resolved} ({EXPERIENCES[resolved]}). {data['resolution_reason']}")
    for message in data.get("warnings", []):
        print(f"Warning: {message}")
    for topic, why in data.get("topics_na", {}).items():
        print(f"Topic {topic}: not applicable — {why}")
    for unknown in data["uncertainty"]:
        print(f"Uncertainty: {unknown}")
    for problem in data.get("depth_blockers", []):
        print(f"Depth blocker: {problem}")
    for match in data.get("minimum_depth", {}).get("matches", []):
        label = "Mandatory minimum" if match["mandatory"] else "Advisory depth"
        print(f"{label} {match['level']} from {match['rule']}: {', '.join(match['evidence'])}")
    if details:
        for row in data["observations"]:
            print(f"  {row['signal']}: {row['evidence']}")
        print(f"Depth revision {data['revision']}")
