"""Read-only one-hop reference index over engineering records and its consistency problems."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from aidw.constants import SLUG_RE
from aidw.core.requirements import spec_items
from aidw.errors import WorkflowError
from aidw.records.engineering import FAMILIES, IDENTITY, identity
from aidw.store.engineering import EngineeringStore

CITATION = re.compile(r"spec:([^\s#]+)#(FR-[0-9]+)(?![0-9])")


def _order(record_id: str) -> tuple[int, int]:
    family, number = identity(record_id)
    return FAMILIES.index(family), number


def _well_formed(value: Any) -> bool:
    if not isinstance(value, str) or not IDENTITY.fullmatch(value):
        return False
    try:
        identity(value)
    except WorkflowError:
        return False
    return True


def _edges(record: dict[str, Any]) -> list[tuple[str, str]]:
    """Outgoing (target, via) pairs: refs, and for questions supersedes, because and basis keys."""
    found = [(item, "refs") for item in record.get("refs") or []]
    if record["family"] == "Q":
        fields = record["fields"]
        found += [(item, "supersedes") for item in fields.get("supersedes") or []]
        if fields.get("because"):
            found.append((fields["because"], "because"))
        found += [(item, "basis") for item in ((fields.get("disposition") or {}).get("basis") or {})]
    unique = []
    for target, via in found:
        if _well_formed(target) and (target, via) not in unique:
            unique.append((target, via))
    return sorted(unique, key=lambda edge: (_order(edge[0]), edge[1]))


def _load(store: EngineeringStore) -> tuple[dict[str, dict[str, Any]], list[str]]:
    records: dict[str, dict[str, Any]] = {}
    unreadable = []
    for family in FAMILIES:
        try:
            rows = store.list_records(family)
        except (WorkflowError, OSError, UnicodeError):
            unreadable.append(family)
            continue
        for row in rows:
            records[row["id"]] = row
    return records, unreadable


def index(repo: Path) -> dict[str, Any]:
    """Every record with outgoing and incoming references; edges to missing records are marked dangling."""
    return index_for_store(EngineeringStore(repo))


def index_for_store(store: EngineeringStore) -> dict[str, Any]:
    return _index(*_load(store))


def _index(records: dict[str, dict[str, Any]], unreadable: list[str]) -> dict[str, Any]:
    rows: dict[str, dict[str, Any]] = {
        rid: {"id": rid, "family": records[rid]["family"], "outgoing": [], "incoming": []}
        for rid in sorted(records, key=_order)}
    dangling = []
    count = 0
    for rid in rows:
        for target, via in _edges(records[rid]):
            count += 1
            missing = target not in records
            rows[rid]["outgoing"].append({"id": target, "via": via, "dangling": missing})
            if missing:
                dangling.append({"from": rid, "to": target, "via": via})
            else:
                rows[target]["incoming"].append({"id": rid, "via": via})
    for row in rows.values():
        row["incoming"].sort(key=lambda edge: (_order(edge["id"]), edge["via"]))
    return {"records": list(rows.values()), "edges": count, "dangling": dangling,
            "unreadable": unreadable, "incomplete": bool(unreadable)}


def refs(repo: Path, record_id: str) -> dict[str, Any]:
    family, _ = identity(record_id)
    result = index(repo)
    for row in result["records"]:
        if row["id"] == record_id:
            return row
    if family in result["unreadable"]:
        raise WorkflowError(f"{family} records cannot be read; the reference index is incomplete.")
    raise WorkflowError("Engineering record was not found.")


def problems(store: EngineeringStore) -> list[str]:
    """Consistency errors for `check`: dangling IDs, dangling spec citations, unreadable families."""
    repo = store.repo
    records, unreadable = _load(store)
    result = _index(records, unreadable)
    found = [f"engineering: {edge['from']} references {edge['to']} ({edge['via']}), which does not exist."
             for edge in result["dangling"]]
    specs: dict[str, Any] = {}
    for rid in sorted((r for r in records if r.startswith("REQ-")), key=_order):
        source = records[rid]["fields"].get("source")
        for task, item in CITATION.findall(source if isinstance(source, str) else ""):
            if not SLUG_RE.fullmatch(task):
                found.append(f"engineering: {rid} has an invalid task name in a spec source citation.")
                continue
            if task not in specs:
                try:
                    specs[task] = spec_items(repo, task)
                except (OSError, ValueError, WorkflowError):
                    specs[task] = ()
                    found.append(f"engineering: a cited specification for {rid} could not be read.")
            if specs[task] is None:
                found.append(f"engineering: {rid} cites spec:{task}#{item}, but task '{task}' has no spec.md.")
            elif isinstance(specs[task], list) and item not in specs[task]:
                found.append(f"engineering: {rid} cites spec:{task}#{item}, but that spec has no {item}.")
    found += [f"engineering: {family} records cannot be read; reference check incomplete."
              for family in result["unreadable"]]
    return found
