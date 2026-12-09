"""Typed edits over the existing engineering record families."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Optional, Sequence

from aidw.core import baseline
from aidw.core.baseline import write_guard
from aidw.errors import WorkflowError
from aidw.records.engineering import identity
from aidw.store.engineering import EngineeringStore

FIELDS = {'REQ': ('statement', 'kind', 'source', 'priority', 'verification_refs', 'target', 'target_basis')}
REQUIRED = {'REQ': ('statement', 'kind', 'source', 'priority')}
# A comparator, a number and a unit, for example "<= 200 ms" or ">= 99.9 %".
# The unit must start with a character that is not a digit, so "<= 200" is refused.
TARGET = re.compile(r"\s*(?:<=|>=|<|>|=|\u2264|\u2265)\s*[0-9][0-9.,]*\s*[^\s0-9.,].*")
APPROVAL_WORD = re.compile(r"(?i)\bapprov")
STATUS_INPUT = "Target status is derived from the requirement baseline receipt and cannot be stored; approve the baseline with `engineering-approvals`."


def merge_refs(store: EngineeringStore, current: Sequence[str], add: Sequence[str] = (),
               remove: Sequence[str] = ()) -> list[str]:
    """Apply --ref/--unref: every added ID must be well-formed and exist; unchanged refs are kept."""
    refs = list(current)
    for item in remove:
        identity(item)
        if item not in refs:
            raise WorkflowError(f"{item} is not referenced by this record.")
        refs.remove(item)
    for item in add:
        identity(item)
        try:
            store.read(item)
        except WorkflowError:
            raise WorkflowError(f"Referenced record {item} does not exist.") from None
        if item not in refs:
            refs.append(item)
    return refs


def _check_target(fields: dict[str, Any]) -> None:
    target = fields.get("target")
    if target is None:
        return
    if fields.get("kind") != "non-functional":
        raise WorkflowError("A target is allowed only on a non-functional requirement.")
    if not fields.get("target_basis"):
        raise WorkflowError("A target needs --target-basis naming where the number comes from.")
    if APPROVAL_WORD.search(fields["target_basis"]):
        raise WorkflowError("A target basis names where the proposed number comes from (owner statement, "
                            "measurement, standard or estimate); approval comes only from the baseline receipt.")
    if not re.search(r"[0-9]", target) or not TARGET.fullmatch(target):
        raise WorkflowError("A target needs a comparator, a number and a unit, for example '<= 200 ms'.")


def view(record: dict[str, Any]) -> dict[str, Any]:
    family = record["family"]
    if family not in FIELDS:
        raise WorkflowError("Record belongs to a different engineering family.")
    for key in FIELDS[family]:
        record["fields"].setdefault(key, None)
    record["verification_status"] = "unverified"
    record["baseline_status"] = "not established by this record"
    return record


def write(store: EngineeringStore, family: str, changes: dict[str, Any], *,
          record_id: Optional[str] = None, revision: Optional[str] = None,
          add_refs: Sequence[str] = (), remove_refs: Sequence[str] = ()) -> dict[str, Any]:
    if "target_status" in changes:
        raise WorkflowError(STATUS_INPUT)
    if family not in FIELDS or set(changes) - set(FIELDS[family]) or not (changes or add_refs or remove_refs):
        raise WorkflowError("Select a supported record family and its typed fields.")
    if record_id and (identity(record_id)[0] != family or not revision):
        raise WorkflowError("Editing requires the current record ID and expected revision.")
    prior = store.read(record_id) if record_id else None
    known_source = prior["fields"].get("source") if prior else None
    if known_source is not None and "source" in changes and changes["source"] != known_source:
        raise WorkflowError("An established requirement source cannot be replaced by an edit.")
    merged = {**(prior["fields"] if prior else {}), **changes}
    for key, value in changes.items():
        if key == "verification_refs":
            if not isinstance(value, list) or any(not isinstance(item, str) or not item.strip() for item in value):
                raise WorkflowError("Verification references must be a list of non-empty text references.")
        elif not isinstance(value, str) or not value.strip():
            raise WorkflowError("Edits require non-empty text values.")
    if not prior and any(not merged.get(key) for key in REQUIRED[family]):
        raise WorkflowError("Provide the required source and typed fields for this record.")
    if "kind" in changes and changes["kind"] not in ("functional", "non-functional"):
        raise WorkflowError("Requirement kind must be functional or non-functional.")
    if {"target", "target_basis", "kind"} & set(changes):
        _check_target(merged)
    refs = merge_refs(store, prior["refs"] if prior else [], add_refs, remove_refs)
    if prior and record_id and revision:
        return view(store.update(record_id, revision, merged, refs=refs, body=prior["body"], guard=write_guard))
    return view(store.create(family, merged, refs=refs, guard=write_guard))


def spec_items(repo: str | Path, task: str) -> Optional[list[str]]:
    """FR items of a task's spec.md in numeric order, or None when the task has no spec.md."""
    from aidw.infra.text import read_text
    from aidw.constants import SLUG_RE
    from aidw.store.config import task_dir
    if not SLUG_RE.fullmatch(task):
        raise WorkflowError("Task names use lowercase letters, digits and hyphens.")
    path = task_dir(Path(repo), task) / "spec.md"
    if not path.is_file():
        return None
    return sorted(set(re.findall(r"\*\*(FR-\d+)", read_text(path))), key=lambda f: int(f[3:]))


def spec_map(store: EngineeringStore, repo: str, task: str) -> dict[str, Any]:
    """Read-only report: which spec FR items are cited by REQ sources as `spec:<task>#FR-n`."""
    found = spec_items(repo, task)
    if found is None:
        raise WorkflowError("The task has no spec.md to map.")
    items = found
    mapped: dict[str, list[str]] = {item: [] for item in items}
    for record in store.list_records("REQ"):
        source = str(record["fields"].get("source") or "")
        for item in items:
            if re.search(r"spec:%s#%s(?!\d)" % (re.escape(task), item), source):
                mapped[item].append(record["id"])
    return {"task": task, "mapped": {k: v for k, v in mapped.items() if v},
            "unmapped": [k for k, v in mapped.items() if not v],
            "note": "Report only. An approved spec bound to a requirement baseline loses validity while an active "
                    "task's mapped REQ differs from its bound baseline version (see `staleness`)."}


def baseline_report(repo: Path, task: Optional[str] = None) -> dict[str, Any]:
    """Read-only requirement-baseline report; records no approval."""
    store = EngineeringStore(repo)
    status, problem = baseline.context(repo)
    info = baseline.usage(baseline.read_file(repo))
    records = store.list_records("REQ") if (repo / baseline.PATH).exists() else []
    targets = []
    for record in records:
        row = baseline.annotate(view(dict(record, fields=dict(record["fields"]))), status, problem)
        if row["fields"].get("target") is not None:
            targets.append({"id": row["id"], "target": row["fields"]["target"],
                            "target_basis": row["fields"]["target_basis"], "target_status": row["target_status"],
                            "reason": row.get("target_status_reason")})
    binding = baseline.applies(repo, status)
    result: dict[str, Any] = {
        "scope": baseline.SCOPE, "status": status["status"], "version": status.get("version"),
        "new_approval_needed": status["status"] != "current", "usage": info,
        "targets": {"proposed": sum(t["target_status"] == "proposed" for t in targets),
                    "approved": sum(t["target_status"] == "approved" for t in targets)},
        "target_list": targets,
        "spec_approval": ("not applicable" if not binding else
                          "allowed" if status["status"] == "current" else "refused until the baseline is approved"),
        "review_command": baseline.REVIEW,
        "note": "Report only; no approval is recorded. Present the baseline with the spec in one owner message."}
    if status.get("reason"):
        result["reason"] = status["reason"]
    if problem:
        result["resolution"] = baseline.resolution(records, info, problem)
    if task is not None:
        proposed = {t["id"] for t in targets if t["target_status"] == "proposed"}
        mapped = spec_map(store, str(repo), task)["mapped"]
        result["task"] = task
        result["mapped_proposed_targets"] = {item: [rid for rid in ids if rid in proposed]
                                             for item, ids in mapped.items() if any(rid in proposed for rid in ids)}
    return result
