"""Typed edits over the existing OBJ engineering record family (business objectives)."""
from __future__ import annotations

from typing import Any, Optional, Sequence

from aidw.core.requirements import merge_refs
from aidw.errors import WorkflowError
from aidw.infra.secrets import assert_no_secrets
from aidw.records.engineering import identity, json_bytes
from aidw.store.engineering import EngineeringStore

FIELDS = ("statement", "stakeholders", "success_metrics", "scope_mvp", "scope_future", "failure_impact")
TEXT_LISTS = ("stakeholders", "scope_mvp", "scope_future")
METRIC_KEYS = ("name", "unit", "baseline", "target", "expected", "measured", "basis", "measured_source")
METRIC_TEXT = ("name", "unit", "basis", "measured_source")


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _metric(index: int, metric: Any) -> None:
    if not isinstance(metric, dict):
        raise WorkflowError(f"Success metric {index} must be an object.")
    unknown = sorted(set(metric) - set(METRIC_KEYS))
    if unknown:
        raise WorkflowError(f"Success metric {index} has an unsupported key; use only: {', '.join(METRIC_KEYS)}.")
    label = str(index)  # never echo supplied values in an error
    if not _text(metric.get("name")):
        raise WorkflowError(f"Success metric {index} needs a name.")
    for key, value in metric.items():
        if value is None:
            continue
        if key in METRIC_TEXT and not _text(value):
            raise WorkflowError(f"Success metric {label}: {key} must be non-empty text.")
        if key not in METRIC_TEXT and (isinstance(value, bool) or not (
                _text(value) or isinstance(value, (int, float)))):
            raise WorkflowError(f"Success metric {label}: {key} must be a number or non-empty text.")
    if (metric.get("target") is not None or metric.get("expected") is not None) and metric.get("basis") is None:
        raise WorkflowError(f"Success metric {label}: a target or expected value needs a basis.")
    if metric.get("measured") is not None and metric.get("measured_source") is None:
        raise WorkflowError(f"Success metric {label}: a measured value needs a measured_source.")


def _validate(changes: dict[str, Any]) -> None:
    for key, value in changes.items():
        if key in TEXT_LISTS:
            if not isinstance(value, list) or not all(_text(item) for item in value):
                raise WorkflowError(f"{key} must be a list of non-empty text values.")
        elif key == "success_metrics":
            if not isinstance(value, list):
                raise WorkflowError("success_metrics must be a list of metric objects.")
            for index, metric in enumerate(value, 1):
                _metric(index, metric)
        elif not _text(value):
            raise WorkflowError("Edits require non-empty text values.")


def view(record: dict[str, Any]) -> dict[str, Any]:
    if record["family"] != "OBJ":
        raise WorkflowError("Record belongs to a different engineering family.")
    fields = record["fields"]
    for key in FIELDS:
        fields.setdefault(key, None)
    metrics = []
    for metric in fields["success_metrics"] or []:
        row: dict[str, Any] = ({key: metric.get(key) for key in METRIC_KEYS} if isinstance(metric, dict)
                               else {"name": None})
        row["not_recorded"] = [key for key in METRIC_KEYS if row.get(key) is None]
        row["incomplete"] = row.get("baseline") is None or row.get("target") is None
        metrics.append(row)
    if fields["success_metrics"] is not None:
        fields["success_metrics"] = metrics
    record["not_recorded"] = [key for key in FIELDS if fields[key] is None]
    return record


def write(store: EngineeringStore, changes: dict[str, Any], *, record_id: Optional[str] = None,
          revision: Optional[str] = None, add_refs: Sequence[str] = (),
          remove_refs: Sequence[str] = ()) -> dict[str, Any]:
    if set(changes) - set(FIELDS) or not (changes or add_refs or remove_refs):
        raise WorkflowError("Select supported objective fields: " + ", ".join(FIELDS) + ".")
    # The secret guard runs before any validation message can refer to the supplied content.
    assert_no_secrets(json_bytes(changes).decode("utf-8"), "the objective fields")
    if record_id and (identity(record_id)[0] != "OBJ" or not revision):
        raise WorkflowError("Editing requires the current record ID and expected revision.")
    _validate(changes)
    prior = store.read(record_id) if record_id else None
    merged = {**(prior["fields"] if prior else {}), **changes}
    if not prior and not _text(merged.get("statement")):
        raise WorkflowError("An objective needs a statement.")
    refs = merge_refs(store, prior["refs"] if prior else [], add_refs, remove_refs)
    if prior and record_id and revision:
        return view(store.update(record_id, revision, merged, refs=refs, body=prior["body"]))
    return view(store.create("OBJ", merged, refs=refs))
