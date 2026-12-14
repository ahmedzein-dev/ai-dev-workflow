"""Schema-1 engineering record validation and labelled Markdown codec."""
from __future__ import annotations

import json
import math
import re
from typing import Any, Dict, List, Mapping

from aidw.errors import WorkflowError
from aidw.infra.secrets import assert_no_secrets

SCHEMA = 1
FAMILIES = ("OBJ", "REQ", "CON", "ASM", "Q", "ADR", "CMP", "DGM", "EST", "RES", "MET")
IDENTITY = re.compile(r"(" + "|".join(FAMILIES) + r")-([0-9]{1,9})\Z", re.ASCII)
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z", re.ASCII)
REQUIRED = {
    "OBJ": ("statement",), "REQ": ("statement", "kind"), "CON": ("statement", "kind"),
    "ASM": ("statement",), "Q": ("key", "text"), "ADR": ("title", "problem"),
    "CMP": ("name", "responsibility"), "DGM": ("title", "type"),
    "EST": (), "RES": ("question",), "MET": ("metric",),
}
# ADR lifecycle statuses that may be written. `approved` is never stored: it is derived from a current receipt.
ADR_WRITABLE = (None, "draft", "proposed", "under-discussion", "rejected", "deferred", "superseded",
                "needs-re-evaluation")


def identifier(family: str, number: int) -> str:
    return f"{family}-{number:04d}" if family == "ADR" else f"{family}-{number}"


def identity(value: Any) -> tuple[str, int]:
    if isinstance(value, str):
        assert_no_secrets(value, "engineering record ID or ref")
        match = IDENTITY.fullmatch(value)
        if match:
            family, digits = match.groups()
            n = int(digits)
            if n > 0 and identifier(family, n) == value:
                return family, n
    raise WorkflowError("Invalid engineering record ID or ref.")


def json_bytes(value: Any) -> bytes:
    try:
        return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True).encode("utf-8")
    except (TypeError, ValueError, RecursionError) as exc:
        raise WorkflowError("Invalid engineering record field encoding or data.") from exc


def parse_json(data: str) -> Any:
    def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        fields: dict[str, Any] = {}
        for key, value in pairs:
            if key in fields:
                raise ValueError("duplicate field")
            fields[key] = value
        return fields

    try:
        return json.loads(data, object_pairs_hook=unique)
    except (ValueError, RecursionError) as exc:
        raise WorkflowError("Invalid engineering record JSON.") from exc


def _validate_fields(value: Any, depth: int = 0) -> None:
    if depth > 32:
        raise WorkflowError("Engineering field nesting exceeds the supported limit.")
    if isinstance(value, str):
        assert_no_secrets(value, "engineering record content")
    elif isinstance(value, list):
        for item in value:
            _validate_fields(item, depth + 1)
    elif isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise WorkflowError("Engineering field names must be text.")
            assert_no_secrets(key, "engineering record field name")
            _validate_fields(item, depth + 1)
    elif value is not None and not isinstance(value, (bool, int)) and (
        not isinstance(value, float) or not math.isfinite(value)
    ):
        raise WorkflowError("Invalid engineering record field value.")


def validate(record: Mapping[str, Any], *, writing: bool = False) -> None:
    if not isinstance(record, dict) or set(record) != {"id", "family", "schema", "refs", "fields", "body"}:
        raise WorkflowError("Invalid engineering record structure.")
    family, _ = identity(record["id"])
    if family != record["family"] or type(record["schema"]) is not int or record["schema"] != SCHEMA:
        raise WorkflowError("Engineering record family or schema does not match.")
    refs = record["refs"]
    if not isinstance(refs, list):
        raise WorkflowError("Engineering record refs must be a list.")
    for ref in refs:
        identity(ref)
    fields, body = record["fields"], record["body"]
    if not isinstance(fields, dict) or not isinstance(body, str):
        raise WorkflowError("Engineering record fields must be an object and body must be text.")
    for field in REQUIRED[family]:
        if not isinstance(fields.get(field), str) or not fields[field].strip():
            raise WorkflowError(f"Engineering record requires a nonempty {field} field.")
    if family == "Q" and "disposition" in fields:
        disposition = fields["disposition"]
        if not isinstance(disposition, dict) or (
                "basis" in disposition and not isinstance(disposition["basis"], dict)):
            raise WorkflowError("Question disposition and basis must be objects.")
    if family in ("ADR", "DGM"):
        slug = fields.get("slug")
        if not isinstance(slug, str) or len(slug) > 64 or not SLUG.fullmatch(slug):
            raise WorkflowError("Invalid engineering record slug.")
    if family == "DGM" and any(k in fields for k in ("path", "source_path")):
        raise WorkflowError("Diagram source path is derived from the record ID and slug.")
    if family == "EST" and not isinstance(fields.get("inputs"), (list, dict)):
        raise WorkflowError("Estimate inputs must be a list or object.")
    if writing:
        if family == "ADR" and fields.get("status") not in ADR_WRITABLE:
            raise WorkflowError("ADR status must be a recorded lifecycle status; approved is derived from receipts.")
        if family in ("CMP", "DGM") and fields.get("status") not in (None, "draft", "proposed", "as-is"):
            raise WorkflowError("Engineering record status requires a draft or proposed value.")
        if family == "EST" and (fields.get("output_status") != "uncomputed" or "outputs" in fields):
            raise WorkflowError("Estimate output must be uncomputed.")
    _validate_fields(fields)
    assert_no_secrets(body, "engineering record body")
    assert_no_secrets(json_bytes(dict(record)).decode("utf-8"), "engineering record fields")


def markdown(record: Dict[str, Any]) -> str:
    fields = "\n".join(f"- {key}: {json_bytes(record[key]).decode('utf-8')}"
                       for key in ("schema", "family", "refs", "fields"))
    return f"## {record['id']}\n{fields}\n\n{record['body']}"


def read_markdown(text: str) -> List[Dict[str, Any]]:
    if not text:
        raise WorkflowError("Empty engineering Markdown.")
    records = []
    cursor = 0
    while cursor < len(text):
        header = re.match(r"## ([A-Z]+-[0-9]+)\n", text[cursor:])
        if not header:
            raise WorkflowError("Malformed engineering Markdown record heading.")
        end = cursor + header.end()
        record: Dict[str, Any] = {"id": header.group(1)}
        for key in ("schema", "family", "refs", "fields"):
            start = f"- {key}: "
            line, separator, _ = text[end:].partition("\n")
            if not separator or not line.startswith(start):
                raise WorkflowError("Malformed engineering Markdown field.")
            record[key] = parse_json(line[len(start):])
            end += len(line) + 1
        if not text[end:].startswith("\n"):
            raise WorkflowError("Malformed engineering Markdown body.")
        end += 1
        boundary = re.search(r"\n\n(?=## [A-Z]+-[0-9]+\n- schema: )", text[end:])
        record["body"] = text[end:end + boundary.start()] if boundary else text[end:].removesuffix("\n")
        validate(record)
        records.append(record)
        cursor = end + boundary.end() if boundary else len(text)
    return records
