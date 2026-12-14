"""Hash-bound engineering approvals with one publication point per scope."""
from __future__ import annotations

import copy
import hashlib
from datetime import datetime, timezone
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

from aidw.adapters.safe_manifest import valid_relative_path
from aidw.core import decisions
from aidw.core.approval_review import read_review_text
from aidw.errors import WorkflowError
from aidw.infra.workspace import Workspace
from aidw.infra.evalmemo import invalidate, memoized
from aidw.infra.secrets import assert_no_secrets, assert_record_privacy
from aidw.records.engineering import identity, json_bytes, parse_json
from aidw.store.engineering import EngineeringStore, file_for, revision
from aidw.store.engineering_io import decode, read, replace

MAX_MEMBERS = 16
MAX_TOTAL = 128 * 1024
MAX_HISTORY = 32
MAX_RECEIPT = 1_800_000
HEX = re.compile(r"[0-9a-f]{64}")
SCOPE_ID = re.compile(r"[a-z][a-z0-9-]{0,63}")


def _hash(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _target(target: str) -> tuple[str, str]:
    if not isinstance(target, str) or len(target) > 240:
        raise WorkflowError("Invalid approval target.")
    assert_no_secrets(target, "the approval target")
    kind, _, name = target.partition(":")
    if kind == "decision":
        if identity(name)[0] == "ADR":
            return kind, name
    elif kind in ("baseline", "design") and valid_relative_path(name):
        parts = name.split("/")
        if name.endswith(".md") and all(part.casefold() != ".git" for part in parts):
            return kind, name
    raise WorkflowError("Use decision:ADR-ID or a supported baseline/design repository Markdown target.")


def _scope(value: str) -> str:
    kind, _, name = value.partition(":")
    if kind == "set" and SCOPE_ID.fullmatch(name):
        assert_no_secrets(name, "the decision set ID")
        return value
    if kind == "single":
        _target(name)
        return value
    raise WorkflowError("Use set:ID or single:TARGET as the approval scope.")


def _members(scope: str, targets: Sequence[str]) -> list[str]:
    if scope.startswith("single:"):
        fixed = scope[len("single:"):]
        if targets and list(targets) != [fixed]:
            raise WorkflowError("The single-target scope binds exactly its named target.")
        return [fixed]
    if not 1 <= len(targets) <= MAX_MEMBERS or len(set(targets)) != len(targets):
        raise WorkflowError("A decision set needs 1–16 unique decision targets.")
    for target in targets:
        if _target(target)[0] != "decision":
            raise WorkflowError("Decision-set members must be canonical ADR targets.")
    return sorted(targets)


def _relative(scope: str) -> str:
    return ".ai-dev-workflow/engineering/approval-receipts/" + _hash(scope.encode()) + ".json"


def _manifest(scope: str, members: Sequence[dict[str, str]]) -> str:
    fields = [{"target": m["target"], "revision": m["revision"], "sha256": m["sha256"]} for m in members]
    return _hash(json_bytes({"schema": 1, "scope": scope, "members": fields}))


def _require_eligible(store: EngineeringStore, targets: Sequence[str]) -> None:
    ids = [target[len("decision:"):] for target in targets if target.startswith("decision:")]
    if ids:
        decisions.require_eligible(store, ids)


def _snapshot(store: EngineeringStore, target: str) -> dict[str, str]:
    kind, name = _target(target)
    repo = store.repo
    if kind == "decision":
        record = store.read(name)
        path = repo / file_for(record)
        snapshot = read_review_text(repo, path)
        rev = revision(snapshot.encode("utf-8"))
        if rev != record["revision"]:
            raise WorkflowError("Decision changed while being inspected. Review the scope again.")
    else:
        snapshot = read_review_text(repo, repo / name)
        rev = _hash(snapshot.encode("utf-8"))
    return {"target": target, "revision": rev, "sha256": _hash(snapshot.encode("utf-8")), "snapshot": snapshot}


def _snapshots(store: EngineeringStore, targets: Sequence[str]) -> list[dict[str, str]]:
    items = []
    total = 0
    for target in targets:
        item = _snapshot(store, target)
        total += len(item["snapshot"].encode("utf-8"))
        if total > MAX_TOTAL:
            raise WorkflowError("Combined approval snapshots exceed 128 KiB.")
        items.append(item)
    return items


def _entries(raw: bytes | None, scope: str) -> list[dict[str, Any]]:
    if raw is None:
        return []
    value = parse_json(decode(raw))
    if not isinstance(value, dict) or set(value) != {"schema", "scope", "history"} or value["scope"] != scope:
        raise WorkflowError("Invalid approval receipt scope or schema.")
    history = value["history"]
    if type(value["schema"]) is not int or value["schema"] != 1 or not isinstance(history, list) \
            or not 1 <= len(history) <= MAX_HISTORY or len(raw) > MAX_RECEIPT:
        raise WorkflowError("Invalid approval receipt history.")
    for index, receipt in enumerate(history, 1):
        if not isinstance(receipt, dict) or set(receipt) != {
            "version", "manifest_sha256", "members", "channel", "operator", "evidence", "at"
        } or type(receipt["version"]) is not int or receipt["version"] != index:
            raise WorkflowError("Invalid versioned approval receipt.")
        channel = receipt["channel"]
        if channel not in ("A0", "A1") or receipt["operator"] != (
                "unverified operator" if channel == "A1" else "agent-recorded"):
            raise WorkflowError("Invalid approval channel metadata.")
        if not all(isinstance(receipt[field], str) and receipt[field] for field in ("evidence", "at")):
            raise WorkflowError("Invalid approval provenance metadata.")
        assert_no_secrets(receipt["evidence"], "the approval evidence")
        members = receipt["members"]
        if not isinstance(members, list) or not members or len(members) > MAX_MEMBERS:
            raise WorkflowError("Invalid approval receipt members.")
        total = 0
        for member in members:
            if not isinstance(member, dict) or set(member) != {"target", "snapshot", "sha256", "revision"} \
                    or not all(isinstance(value, str) for value in member.values()):
                raise WorkflowError("Invalid approval member snapshot.")
            assert_no_secrets(member["snapshot"], "the approval snapshot")
            raw_snapshot = member["snapshot"].encode("utf-8")
            total += len(raw_snapshot)
            if len(raw_snapshot) > 65536 or total > MAX_TOTAL or not HEX.fullmatch(member["revision"]) \
                    or _hash(raw_snapshot) != member["sha256"]:
                raise WorkflowError("Approval snapshot integrity verification failed.")
        targets = [m["target"] for m in members]
        if targets != _members(scope, targets) or receipt["manifest_sha256"] != _manifest(scope, members):
            raise WorkflowError("Approval manifest integrity verification failed.")
    return history


@dataclass(frozen=True)
class Review:
    scope: str
    members: list[dict[str, str]]
    manifest: str
    previous: str
    workspace: Path
    generation: str

    @property
    def token(self) -> str:
        # Bind confirmation to the exact current members and prior receipt bytes.
        return _hash(json_bytes([self.generation, self.scope, self.manifest, self.previous]))

    def render(self) -> str:
        lines = [f"Scope {self.scope}", f"Manifest SHA-256: {self.manifest}", "A1 operator is unverified."]
        for member in self.members:
            lines.extend([f"{member['target']} | revision {member['revision']} | SHA-256 {member['sha256']}",
                          *("| " + line for line in member["snapshot"].splitlines())])
        return "\n".join(lines)


def prepare(repo: Path, scope: str, targets: Sequence[str] = ()) -> Review:
    return _prepare(repo, scope, targets)


def _prepare(repo: Path | EngineeringStore, scope: str, targets: Sequence[str]) -> Review:
    invalidate()  # the review and its confirmation always evaluate fresh (F2.5.3 FR-14, EC-21)
    scope = _scope(scope)
    store = repo if isinstance(repo, EngineeringStore) else EngineeringStore(repo)
    targets = _members(scope, targets)
    _require_eligible(store, targets)
    members = _snapshots(store, targets)
    raw = read(store.repo, _relative(scope))
    _entries(raw, scope)
    return Review(scope, members, _manifest(scope, members), _hash(raw or b""), store.repo, Workspace.capture(store.repo).generation)


def confirm(repo: Path, reviewed: Review, token: str, *, evidence: str) -> dict[str, Any]:
    """Record supplied evidence through A0."""
    return _confirm(repo, reviewed, token, evidence=evidence, channel="A0")


def _confirm(repo: Path | EngineeringStore, reviewed: Review, token: str, *, evidence: str, channel: str) -> dict[str, Any]:
    invalidate()
    if reviewed.token != token or not isinstance(evidence, str) or not 2 <= len(evidence.strip()) <= 2048:
        raise WorkflowError("Exact confirmation and bounded approval evidence are required.")
    assert_record_privacy(evidence, "the approval evidence")
    if isinstance(repo, EngineeringStore):
        store = repo
    elif repo.resolve(strict=True) == reviewed.workspace:
        # The exact root was selected at review. Reopen physical identity, never reuse consent.
        store = EngineeringStore.for_workspace(reviewed.workspace)
    else:
        store = EngineeringStore(repo)
    scope = _scope(reviewed.scope)
    targets = [m["target"] for m in reviewed.members]
    try:
        with store._locked():
            if reviewed.workspace != store.repo or reviewed.generation != Workspace.capture(store.repo).generation:
                raise WorkflowError("Approval workspace changed. Review the destination again.")
            path = _relative(scope)
            raw = read(store.repo, path)
            current = _snapshots(store, _members(scope, targets))
            if current != reviewed.members or _manifest(scope, current) != reviewed.manifest or _hash(raw or b"") != reviewed.previous:
                raise WorkflowError("Approval scope changed. Review the entire scope again.")
            _require_eligible(store, targets)
            history = _entries(raw, scope)
            if len(history) == MAX_HISTORY:
                raise WorkflowError("Approval history is full. Existing evidence was preserved.")
            entry = {"version": len(history) + 1, "manifest_sha256": reviewed.manifest, "members": current,
                     "channel": channel,
                     "operator": "unverified operator" if channel == "A1" else "agent-recorded",
                     "evidence": evidence.strip(), "at": datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")}
            content = json_bytes({"schema": 1, "scope": scope, "history": [*history, entry]}) + b"\n"
            if len(content) > MAX_RECEIPT:
                raise WorkflowError("Approval receipt exceeds its bound. Existing evidence was preserved.")
            assert_record_privacy(content.decode("utf-8"), "the approval receipt")
            try:
                replace(store.repo, path, content, raw)
            except (WorkflowError, OSError, KeyboardInterrupt):
                try:
                    observed = read(store.repo, path)
                except (WorkflowError, OSError):
                    observed = content
                if observed == raw:
                    raise WorkflowError("Approval was refused before effective publication. Review again before retrying.") from None
                raise WorkflowError("Approval publication or durability is indeterminate. Inspect scope status and history before retrying.") from None
    except (OSError, KeyboardInterrupt):
        raise WorkflowError("The approval operation was interrupted. Inspect scope status and history before retrying.") from None
    return {"scope": scope, "version": entry["version"], "manifest_sha256": reviewed.manifest,
            "channel": entry["channel"], "operator": entry["operator"]}


def status(repo: Path, scope: str, targets: Sequence[str] = (), *, history: bool = False) -> dict[str, Any]:
    return _read_status(repo, scope, targets, history, bound=False)


def status_for_workspace(repo: Path, scope: str, targets: Sequence[str] = (), *,
                         history: bool = False) -> dict[str, Any]:
    """Inspect receipts in the workspace already resolved by the enclosing engine operation."""
    return _read_status(repo, scope, targets, history, bound=True)


def _read_status(repo: Path, scope: str, targets: Sequence[str], history: bool, *, bound: bool) -> dict[str, Any]:
    # Inside one read-only evaluation (F2.5.3 FR-14) the same scope is evaluated once; a copy is returned each time.
    return copy.deepcopy(memoized("approval-status", (repo, scope, tuple(targets), history, bound),
                                  lambda: _status(repo, scope, targets, history=history, bound=bound)))


def _status(repo: Path, scope: str, targets: Sequence[str], *, history: bool, bound: bool) -> dict[str, Any]:
    scope = _scope(scope)
    store = EngineeringStore.for_workspace(repo) if bound else EngineeringStore(repo)
    requested = _members(scope, targets) if targets or scope.startswith("single:") else None
    try:
        if read(store.repo, _relative(scope)) is None:
            return {"scope": scope, "status": "draft", "coverage": []}
        with store._locked():
            receipts = _entries(read(store.repo, _relative(scope)), scope)
            return _status_locked(store, scope, requested, receipts, history)
    except (WorkflowError, OSError, UnicodeError):
        return {"scope": scope, "status": "unavailable", "coverage": [], "reason": "Receipt could not be verified."}


def _status_locked(store: EngineeringStore, scope: str, requested: list[str] | None,
                   receipts: list[dict[str, Any]], history: bool) -> dict[str, Any]:
    if not receipts:
        return {"scope": scope, "status": "draft", "coverage": []}
    latest = receipts[-1]
    members = [m["target"] for m in latest["members"]]
    result: dict[str, Any] = {"scope": scope, "version": latest["version"], "manifest_sha256": latest["manifest_sha256"],
                              "status": "stale", "coverage": [], "channel": latest["channel"], "operator": latest["operator"]}
    if history:
        result["history"] = receipts
    if requested is not None and requested != members:
        return result
    try:
        current = _snapshots(store, members)
    except (WorkflowError, OSError, UnicodeError):
        result.update(status="unavailable", reason="Current approval inputs could not be verified.")
        return result
    if current == latest["members"]:
        result.update(status="current", coverage=members)
    return result
