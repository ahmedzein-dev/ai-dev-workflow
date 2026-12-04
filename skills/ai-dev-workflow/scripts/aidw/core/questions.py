"""Typed operations over the authoritative Q records."""
from __future__ import annotations

import re
from typing import Any

from aidw.adapters.safe_manifest import read_manifest, valid_relative_path
from aidw.constants import STAGES
from aidw.errors import WorkflowError
from aidw.records.engineering import identity
from aidw.store.engineering import EngineeringStore

KINDS = ("requirement", "preference", "constraint", "assumption", "decision")
IMPACTS = ("low", "medium", "high")
DISPOSITIONS = {"answer": "answered", "derive": "derived", "assume": "assumed", "defer": "deferred"}


def ask(store: EngineeringStore, key: str, text: str, kind: str, rationale: str,
        impact: str, gate: str) -> dict[str, Any]:
    if kind not in KINDS or impact not in IMPACTS or gate not in STAGES or not rationale.strip():
        raise WorkflowError("Provide a question type, rationale, impact and existing needed-by gate.")
    return store.create("Q", {"key": key, "text": text, "type": kind, "why": rationale,
                              "impact": impact, "needed_by": gate, "status": "open"})


def dispose(store: EngineeringStore, record_id: str, revision: str, action: str,
            text: str, source: str) -> dict[str, Any]:
    if identity(record_id)[0] != "Q" or action not in DISPOSITIONS:
        raise WorkflowError("Use a Q record and a supported question disposition.")
    if not text.strip() or not source.strip():
        raise WorkflowError("Provide a disposition and its source or basis.")
    if action == "derive":
        path, _, line = source.rpartition(":")
        if not valid_relative_path(path) or not re.fullmatch(r"[1-9][0-9]{0,8}", line):
            raise WorkflowError("A derived answer requires a repository-relative file:line reference.")
        content = read_manifest(store.repo, path, errors="strict")
        if content is None or len(content.splitlines()) < int(line):
            raise WorkflowError("The derived source line is unavailable; supply an inspected source.")
    record = store.read(record_id)
    fields = dict(record["fields"])
    fields.update(status=DISPOSITIONS[action], disposition={"text": text, "source": source})
    return store.update(record_id, revision, fields, refs=record["refs"], body=record["body"])


def list_questions(store: EngineeringStore) -> list[dict[str, Any]]:
    result = store.list_records("Q")
    for row in result:
        for field in ("type", "why", "impact", "needed_by", "status", "disposition"):
            row["fields"].setdefault(field, None)
    return result
