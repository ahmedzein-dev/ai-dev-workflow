"""Explicit project engineering records. Authoritative writes are durable per file."""
from __future__ import annotations

import contextlib
import hashlib
import os
import re
from pathlib import Path
from typing import Any, Callable, Iterator, Optional

from aidw.errors import WorkflowError
from aidw.infra.evalmemo import memoized
from aidw.infra.gitutil import find_workspace
from aidw.infra.secrets import assert_record_privacy
from aidw.records.engineering import FAMILIES, SCHEMA, identifier, identity, json_bytes, markdown, parse_json, read_markdown, validate
from aidw.store.engineering_io import decode, parent, read, replace
from aidw.store.lock import locked_records

ROOT = ".ai-dev-workflow/engineering/"
META = ROOT + "store.json"
BUCKETS = {
    "OBJ": "objectives.md", "REQ": "requirements.md", "CON": "constraints.md",
    "ASM": "assumptions.md", "Q": "questions.jsonl", "CMP": "components.md",
    "DGM": "diagrams/index.md", "MET": "outcomes.md",
}
Guard = Callable[[bytes, Optional[bytes]], None]
FOLDERS = {"ADR": "decisions", "EST": "estimates", "RES": "research"}
SINGLE = {
    "ADR": re.compile(r"ADR-[0-9]+-[a-z0-9-]+\.md\Z", re.ASCII),
    "EST": re.compile(r"EST-[0-9]+\.md\Z", re.ASCII),
    "RES": re.compile(r"RES-[0-9]+\.md\Z", re.ASCII),
}


def revision(data: bytes, diagram: Optional[bytes] = None) -> str:
    result = hashlib.sha256(data)
    if diagram is not None:
        result.update(b"\x00" + hashlib.sha256(diagram).digest())
    return result.hexdigest()


def file_for(record: dict[str, Any]) -> str:
    family = record["family"]
    if family in BUCKETS:
        return ROOT + BUCKETS[family]
    suffix = "-" + record["fields"]["slug"] if family == "ADR" else ""
    return ROOT + f"{FOLDERS[family]}/{record['id']}{suffix}.md"


def diagram_for(record: dict[str, Any]) -> str:
    return ROOT + f"diagrams/{record['id']}-{record['fields']['slug']}.mmd"


class EngineeringStore:
    """Supported API for explicit operations in one Git project."""

    def __init__(self, repo: Path) -> None:
        self.workspace = find_workspace(str(repo))
        self.repo = self.workspace.root

    @classmethod
    def for_workspace(cls, root: Path) -> EngineeringStore:
        """From an engine entry point that already resolved the workspace."""
        store = cls.__new__(cls)
        from aidw.infra.workspace import Workspace
        store.repo = root.resolve()
        store.workspace = Workspace.capture(store.repo)
        return store

    @contextlib.contextmanager
    def _locked(self) -> Iterator[None]:
        # Reserve a key containing '/' so it cannot collide with a valid task slug.
        with locked_records(self.repo, ["engineering/store"]):
            self.workspace.validate()
            yield

    def _metadata(self) -> tuple[Optional[bytes], dict[str, int]]:
        raw = read(self.repo, META)
        if raw is None:
            return None, {}
        meta = parse_json(decode(raw))
        if (not isinstance(meta, dict) or type(meta.get("schema")) is not int
                or meta["schema"] != SCHEMA):
            raise WorkflowError("Unsupported engineering store schema; inspect a compatible engine before writing.")
        counters = meta.get("counters")
        if not isinstance(counters, dict) or any(
            k not in FAMILIES or type(v) is not int or v < 1 or v > 999_999_999
            for k, v in counters.items()
        ):
            raise WorkflowError("Invalid engineering store counters.")
        return raw, counters

    def initialize(self) -> None:
        with self._locked():
            raw, counters = self._metadata()
            if raw is None:
                replace(self.repo, META, json_bytes({"schema": SCHEMA, "counters": counters}) + b"\n", None)

    def _paths(self, family: str) -> list[str]:
        if family in BUCKETS:
            return [ROOT + BUCKETS[family]]
        folder = ROOT + FOLDERS[family] + "/"
        try:
            with parent(self.repo, folder + "list-probe") as (path, fd):
                names = os.listdir(fd if fd is not None else path.parent)
        except FileNotFoundError:
            return []
        except OSError as exc:
            raise WorkflowError("Engineering directory cannot be accessed safely.") from exc
        return [folder + n for n in sorted(names) if SINGLE[family].fullmatch(n)]

    def _load(self, family: str) -> list[tuple[str, bytes, dict[str, Any]]]:
        # Read-only evaluation (F2.5.3 FR-14): the validated files of one family are read once per invocation.
        return memoized("records", (str(self.repo), family), lambda: self._load_files(family))

    def _load_files(self, family: str) -> list[tuple[str, bytes, dict[str, Any]]]:
        results = []
        ids = set()
        for path in self._paths(family):
            raw = read(self.repo, path)
            if raw is None:
                continue
            data = decode(raw).replace("\r\n", "\n")
            if family == "Q":
                if not data or not data.endswith("\n"):
                    raise WorkflowError("Question log has an invalid or torn tail; recover it explicitly.")
                records = [parse_json(line) for line in data.split("\n")[:-1]]
            else:
                records = read_markdown(data)
            if family in FOLDERS and len(records) != 1:
                raise WorkflowError("Engineering file must contain exactly one record.")
            for record in records:
                validate(record)
                if record["family"] != family or file_for(record) != path or record["id"] in ids:
                    raise WorkflowError("Engineering record family, location or unique ID is invalid.")
                ids.add(record["id"])
                results.append((path, raw, record))
        return sorted(results, key=lambda row: identity(row[2]["id"])[1])

    def decision_presentation_records(self) -> tuple[list[dict[str, Any]], int]:
        """Read individual ADR files for presentation; an unrelated bad file is reported and omitted."""
        self._metadata()
        rows: list[dict[str, Any]] = []
        seen: set[str] = set()
        bad = 0
        for path in self._paths("ADR"):
            try:
                raw = read(self.repo, path)
                if raw is None:
                    raise WorkflowError("Decision record disappeared.")
                records = read_markdown(decode(raw).replace("\r\n", "\n"))
                if len(records) != 1 or file_for(records[0]) != path or records[0]["id"] in seen:
                    raise WorkflowError("Invalid decision location or identity.")
                seen.add(records[0]["id"])
                rows.append(self._view(raw, records[0]))
            except (WorkflowError, OSError, ValueError):
                bad += 1
        return sorted(rows, key=lambda row: identity(row["id"])[1]), bad

    def _view(self, raw: bytes, record: dict[str, Any]) -> dict[str, Any]:
        result = dict(record)
        fields = record["fields"]
        if record["family"] in ("ADR", "CMP", "DGM"):
            result["approval"] = "unverified"
        if record["family"] == "EST":
            result["computation"] = "uncomputed" if fields.get("output_status") == "uncomputed" and "outputs" not in fields else "unverified"
        component = None
        if record["family"] == "DGM":
            component = read(self.repo, diagram_for(record))
            if component is None:
                raise WorkflowError("Diagram source is missing; inspect the index and source before retrying.")
            result["diagram"] = decode(component)
        result["revision"] = revision(raw, component)
        return result

    def list_records(self, family: str) -> list[dict[str, Any]]:
        if family not in FAMILIES:
            raise WorkflowError("Unknown engineering record family.")
        self._metadata()
        return [self._view(raw, record) for _, raw, record in self._load(family)]

    def read(self, record_id: str) -> dict[str, Any]:
        family, _ = identity(record_id)
        for record in self.list_records(family):
            if record["id"] == record_id:
                return record
        raise WorkflowError("Engineering record was not found.")

    @staticmethod
    def _record(record_id: str, fields: dict[str, Any], refs: Optional[list[str]], body: str) -> dict[str, Any]:
        family, _ = identity(record_id)
        if not isinstance(fields, dict):
            raise WorkflowError("Engineering record fields must be an object.")
        fields = dict(fields)
        if family == "ADR":
            fields.setdefault("status", "draft")
        if family == "EST":
            fields.setdefault("output_status", "uncomputed")
        record = {"id": record_id, "family": family, "schema": SCHEMA,
                  "refs": [] if refs is None else refs, "fields": fields, "body": body}
        validate(record, writing=True)
        assert_record_privacy(json_bytes(record).decode("utf-8"), "the engineering record")
        if "\r" in body or re.search(r"\n\n## [A-Z]+-[0-9]+\n- schema: ", body):
            raise WorkflowError("Engineering record body contains a reserved structural boundary.")
        return record

    def _save(self, record: dict[str, Any], rows: list[tuple[str, bytes, dict[str, Any]]],
              prior: Optional[bytes], guard: Optional[Guard] = None) -> bytes:
        path = file_for(record)
        records = [r for p, _, r in rows if p == path and r["id"] != record["id"]]
        records.append(record)
        records.sort(key=lambda r: identity(r["id"])[1])
        if record["family"] == "Q":
            data = b"".join(json_bytes(r) + b"\n" for r in records)
        else:
            data = ("\n\n".join(markdown(r) for r in records) + "\n").encode("utf-8")
        if guard is not None:
            # Runs on the exact rendered bytes while the store lock is held.
            guard(data, prior)
        replace(self.repo, path, data, prior)
        if record["family"] == "Q":
            try:
                self._write_question_view(records)
            except (OSError, WorkflowError) as exc:
                raise WorkflowError(f"Question {record['id']} was saved to the log; the view is stale. Rebuild the question view.") from exc
        return data

    def _write_question_view(self, records: list[dict[str, Any]]) -> None:
        path = ROOT + "questions.md"
        view = "# Questions (generated from questions.jsonl)\n\n"
        view += "\n".join(f"- **{r['id']}** {r['fields']['text']}"
                          + (f" ({r['fields']['status']})" if r["fields"].get("status") else "")
                          for r in records)
        replace(self.repo, path, (view + "\n").encode("utf-8"), read(self.repo, path))

    def rebuild_question_view(self) -> None:
        with self._locked():
            self._metadata()
            self._write_question_view([r for _, _, r in self._load("Q")])

    @staticmethod
    def _diagram(family: str, value: Optional[str]) -> Optional[bytes]:
        if family != "DGM" and value is None:
            return None
        if family != "DGM" or not isinstance(value, str) or not value.strip():
            raise WorkflowError("Diagram sources must be supplied as nonempty Mermaid text for DGM records.")
        assert_record_privacy(value, "engineering diagram source")
        try:
            return value.encode("utf-8")
        except UnicodeError as exc:
            raise WorkflowError("Engineering diagram source is not valid UTF-8.") from exc

    def create(self, family: str, fields: dict[str, Any], *, refs: Optional[list[str]] = None,
               body: str = "", diagram: Optional[str] = None, guard: Optional[Guard] = None) -> dict[str, Any]:
        if family not in FAMILIES:
            raise WorkflowError("Unknown engineering record family.")
        self._record(identifier(family, 1), fields, refs, body)
        source = self._diagram(family, diagram)
        with self._locked():
            raw, counters = self._metadata()
            rows = self._load(family)
            highest = max((identity(r["id"])[1] for _, _, r in rows), default=0)
            number = max(highest, counters.get(family, 0)) + 1
            record = self._record(identifier(family, number), fields, refs, body)
            path = file_for(record)
            prior = next((data for p, data, _ in rows if p == path), None)
            if read(self.repo, path) != prior:
                raise WorkflowError("Engineering record location changed during allocation.")
            data = self._save_with_source(record, rows, prior, source, None, guard)
            counters[family] = number
            replace(self.repo, META, json_bytes({"schema": SCHEMA, "counters": counters}) + b"\n", raw)
            return self._view(data, record)

    def _save_with_source(self, record: dict[str, Any], rows: list[tuple[str, bytes, dict[str, Any]]],
                          prior: Optional[bytes], source: Optional[bytes], old_source: Optional[bytes],
                          guard: Optional[Guard] = None) -> bytes:
        if source is None:
            return self._save(record, rows, prior, guard)
        if guard is not None:
            raise WorkflowError("A size guard is not supported for diagram records.")
        replace(self.repo, diagram_for(record), source, old_source)
        try:
            return self._save(record, rows, prior)
        except WorkflowError as exc:
            raise WorkflowError("Diagram source was written but the index update is uncertain; inspect both files.") from exc

    def update(self, record_id: str, expected_revision: str, fields: dict[str, Any], *,
               refs: Optional[list[str]] = None, body: str = "",
               diagram: Optional[str] = None, guard: Optional[Guard] = None) -> dict[str, Any]:
        family, _ = identity(record_id)
        record = self._record(record_id, fields, refs, body)
        source = self._diagram(family, diagram) if diagram is not None else None
        with self._locked():
            self._metadata()
            rows = self._load(family)
            match = next(((p, raw, r) for p, raw, r in rows if r["id"] == record_id), None)
            if match is None:
                raise WorkflowError("Engineering record was not found.")
            path, prior, old = match
            if path != file_for(record) or (family == "DGM" and diagram_for(old) != diagram_for(record)):
                raise WorkflowError("Engineering record paths are immutable.")
            old_source = read(self.repo, diagram_for(old)) if family == "DGM" else None
            if family == "DGM" and old_source is None:
                raise WorkflowError("Diagram source is missing.")
            if not isinstance(expected_revision, str) or revision(prior, old_source) != expected_revision:
                raise WorkflowError("Engineering record revision changed; reload before updating.")
            data = self._save_with_source(record, rows, prior, source, old_source, guard)
            return self._view(data, record)
