"""Short-lived decision inputs. Endpoint comparison cannot exclude arbitrary external writers."""
from __future__ import annotations

import hashlib
import os
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from aidw.errors import WorkflowError
from aidw.infra.gitutil import code_snapshot, snapshot_fingerprint
from aidw.infra.text import read_bytes
from aidw.infra.workspace import Workspace, guard
from aidw.infra.rooted import _read, parent
from aidw.store.config import config_path, task_dir, load_config
from aidw.store.state import load_state
from aidw.core import scope


def _digest(path: Path) -> Optional[str]:
    try:
        return hashlib.sha256(read_bytes(path)).hexdigest()
    except FileNotFoundError:
        return None


def authority(root: Path, *, uncited: bool = False) -> str:
    """One handle per directory. Never reuse the walk across a publication boundary.

    Only an approved plan with an explicit empty decision binding can bypass
    the ADR family and its research/estimate basis. Keep receipt sets, policy,
    mapped requirements, profiles and all unknown namespaces conservative.
    """
    entries = []
    base = ".ai-dev-workflow/"
    engineering = base + "engineering"
    pending = [engineering, base + "profiles"]
    while pending:
        rel = pending.pop()
        try:
            with parent(root, rel + "/probe") as (probe, fd):
                directory = probe.parent
                names = os.listdir(fd if fd is not None else directory)
                for name in names:
                    child = rel + "/" + name
                    info = os.stat(name if fd is not None else directory / name,
                                   dir_fd=fd, follow_symlinks=False)
                    if getattr(info, "st_file_attributes", 0) & 0x400:
                        raise WorkflowError("Unsafe authority path.")
                    if stat.S_ISDIR(info.st_mode):
                        if uncited and rel == engineering and name in ("decisions", "estimates", "research"):
                            continue
                        pending.append(child)
                    elif stat.S_ISREG(info.st_mode):
                        data = _read(directory / name, fd, 64 << 20)
                        entries.append((child, hashlib.sha256(data).hexdigest()))
                    else:
                        raise WorkflowError("Unsafe authority entry.")
        except FileNotFoundError:
            if rel in (engineering, base + "profiles") and not os.path.lexists(root / rel):
                continue
            raise WorkflowError("Authority changed during collection.") from None
        except OSError:
            raise WorkflowError("Cannot establish engineering authority.") from None
    return scope.digest(sorted(entries))


def task_authority(root, state):
    plan = state.get("approvals", {}).get("plan") or {}
    # A draft can introduce citations independently of a prior frozen plan.
    # Limit the projection to downstream consumers of the frozen approval.
    downstream = state.get("stage") in ("IMPLEMENTATION", "TESTING", "FIXING", "AUDIT", "FINAL_REPORT")
    return authority(root, uncited=downstream and plan.get("decisions") == [])


def _inputs(root, cfg, state, graph):
    from aidw.core import evidence
    from aidw.core.environment_observe import observe_environment
    from aidw.core.gates import approved_declaration
    directory = task_dir(root, state["id"])
    files = [config_path(root), root / '.ai-dev-workflow' / 'ACTIVE'] + [directory / name for name in (
        "state.json", "spec.md", "plan.md", "dependencies.md")]
    from aidw.store.config import template_path, load_rules
    files.append(template_path(root, cfg))
    _, rule_path = load_rules(root, cfg)
    if rule_path:
        files.append(root / rule_path)
    for doc in ("spec", "plan"):
        version = (state.get("approvals", {}).get(doc) or {}).get("version")
        if isinstance(version, int):
            files.append(directory / "approved" / f"{doc}.v{version}.md")
    env = {}
    definitions = []
    tools = set()
    for check in cfg.get("checks", []):
        try:
            definitions.append(evidence.check_input_identity(root, cfg, check, lenient=True))
        except WorkflowError:
            # Optional invalid definitions still participate in invalidation. Gate
            # policy alone determines whether an unavailable check blocks entry.
            definitions.append("unavailable:" + scope.digest(check))
        declaration = approved_declaration(cfg, check)[0]
        if declaration:
            tools.update(declaration["toolchain"])
            for name in declaration["env"]:
                env[name] = os.environ.get(name)
    environment = observe_environment(root) if tools else None
    rev = state.get("evidence_revision") or {}
    archive = rev.get("archive")
    if archive:
        files.append(evidence.archive_path(root, state, archive["number"]))
    return scope.digest([graph, [_digest(path) for path in files], definitions, env,
                         [scope.tool_entry(environment, name) for name in sorted(tools)]])


def _reviews(root, task):
    directory = task_dir(root, task)
    return tuple(_digest(directory / name) for name in ("verification.md", "audit.md", "report.md"))


@dataclass(frozen=True)
class Decision:
    workspace: Workspace
    task: str
    graph: str
    records: str
    source: Optional[str]
    reviews: tuple

    @classmethod
    def collect(cls, root, cfg, state, snapshot):
        ws = Workspace.capture(root)
        graph = task_authority(root, state)
        records = _inputs(root, cfg, state, graph)
        if cfg != load_config(root) or state != load_state(root, state["id"]):
            raise WorkflowError("Decision inputs changed before evaluation.")
        return cls(ws, state["id"], graph, records, snapshot_fingerprint(snapshot) if snapshot is not None else None,
                   _reviews(root, state["id"]))

    def validate_source(self):
        self.workspace.validate()
        root = self.workspace.root
        if self.source is not None and self.source != snapshot_fingerprint(code_snapshot(root)):
            raise WorkflowError("Source changed after evaluation. Review the current inputs and retry.")

    def validate(self, *, refreshed=False):
        self.validate_source()
        self.validate_records(refreshed=refreshed)

    def validate_records(self, *, refreshed=False):
        self.workspace.validate()
        root = self.workspace.root
        state = load_state(root, self.task)
        if self.records != _inputs(root, load_config(root), state, task_authority(root, state)):
            raise WorkflowError("Decision records or environment changed after evaluation.")
        if refreshed:
            # Only the files the engine replaced may differ. The lease remembers each
            # successfully committed revision and the original revision for unchanged files.
            for name in ("verification.md", "audit.md", "report.md"):
                guard(task_dir(root, self.task) / name)
        elif self.reviews != _reviews(root, self.task):
            raise WorkflowError("Decision records changed during evaluation.")
