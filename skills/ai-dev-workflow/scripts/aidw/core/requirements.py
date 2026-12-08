"""Typed edits over the existing engineering record families."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Optional

from aidw.errors import WorkflowError
from aidw.records.engineering import identity
from aidw.store.engineering import EngineeringStore

FIELDS = {'REQ': ('statement', 'kind', 'source', 'priority', 'verification_refs')}
REQUIRED = {'REQ': ('statement', 'kind', 'source', 'priority')}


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
          record_id: Optional[str] = None, revision: Optional[str] = None) -> dict[str, Any]:
    if family not in FIELDS or set(changes) - set(FIELDS[family]) or not changes:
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
    if prior and record_id and revision:
        return view(store.update(record_id, revision, merged, refs=prior["refs"], body=prior["body"]))
    return view(store.create(family, merged))


def spec_map(store: EngineeringStore, repo: str, task: str) -> dict[str, Any]:
    """Read-only report: which spec FR items are cited by REQ sources as `spec:<task>#FR-n`."""
    from aidw.infra.text import read_text
    from aidw.constants import SLUG_RE
    from aidw.store.config import task_dir
    if not SLUG_RE.fullmatch(task):
        raise WorkflowError("Task names use lowercase letters, digits and hyphens.")
    path = task_dir(Path(repo), task) / "spec.md"
    if not path.is_file():
        raise WorkflowError("The task has no spec.md to map.")
    items = sorted(set(re.findall(r"\*\*(FR-\d+)", read_text(path))), key=lambda f: int(f[3:]))
    mapped: dict[str, list[str]] = {item: [] for item in items}
    for record in store.list_records("REQ"):
        source = str(record["fields"].get("source") or "")
        for item in items:
            if re.search(r"spec:%s#%s(?!\d)" % (re.escape(task), item), source):
                mapped[item].append(record["id"])
    return {"task": task, "mapped": {k: v for k, v in mapped.items() if v},
            "unmapped": [k for k, v in mapped.items() if not v],
            "note": "Report only; no gate depends on this mapping."}
