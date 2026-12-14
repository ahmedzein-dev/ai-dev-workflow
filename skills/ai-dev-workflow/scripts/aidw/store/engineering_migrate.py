"""Preview-first migrations for engineering records. No production converters are registered."""
from __future__ import annotations

import contextlib
import hashlib
import re
import uuid
from pathlib import Path
from typing import Any, Callable, Optional

from aidw.errors import WorkflowError
from aidw.infra.gitutil import git_ok
from aidw.infra.secrets import assert_no_secrets
from aidw.records.engineering import FAMILIES, SCHEMA, json_bytes, parse_json
from aidw.store.engineering import BUCKETS, FOLDERS, META, ROOT, SINGLE, EngineeringStore, diagram_for
from aidw.store.engineering_io import MAX_FILE, decode, read, replace

Files = dict[str, bytes]
Converter = Callable[[Files], Files]
Validator = Callable[[Files], None]
CONVERTERS: dict[int, tuple[int, Converter, Validator]] = {}
BACKUPS = ".ai-dev-workflow/.locks/engineering-backups/"


def _protect_backups(repo: Path, paths: list[str]) -> None:
    """Retain the historical backup layout and verify its visibility before an explicit migration."""
    def ignored() -> bool:
        return all(git_ok(repo, ["check-ignore", "--quiet", "--", path]) for path in paths)

    if ignored():
        return
    from aidw.store.lock import exclude_resource
    from aidw.infra.text import write_bytes
    with exclude_resource(repo) as (ws, path, fd, previous):
        rule = ("/" + BACKUPS + "\n").encode()
        if rule not in previous.splitlines(keepends=True):
            ws.validate()
            write_bytes(path, previous + (b"\n" if previous and not previous.endswith(b"\n") else b"") +
                        rule, parent_fd=fd)
    if not ignored():
        raise WorkflowError("Engineering migration backups cannot be excluded from Git.")


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _schema(raw: bytes) -> int:
    data = parse_json(decode(raw))
    if not isinstance(data, dict) or type(data.get("schema")) is not int or data["schema"] < 1:
        raise WorkflowError("Engineering migration requires a valid store schema.")
    return int(data["schema"])


def _allowed(rel: str) -> bool:
    if rel == META:
        return True
    if not rel.startswith(ROOT):
        return False
    sub = rel[len(ROOT):]
    if sub in BUCKETS.values():
        return True
    folder, _, name = sub.partition("/")
    return any(folder == value and SINGLE[key].fullmatch(name) for key, value in FOLDERS.items()) or (
        folder == "diagrams" and re.fullmatch(r"DGM-[0-9]+-[a-z0-9-]+\.mmd", name, re.ASCII) is not None
    )


def _apply_order(files: Files) -> list[str]:
    return sorted(files, key=lambda path: (path == META, path))


def _read_snapshot(store: EngineeringStore, metadata: bytes) -> Files:
    store._metadata()
    files = {META: metadata}
    for family in FAMILIES:
        for rel, raw, record in store._load(family):
            files[rel] = raw
            if family == "DGM":
                name = diagram_for(record)
                source = read(store.repo, name)
                if source is None:
                    raise WorkflowError("Engineering migration found a missing diagram source.")
                files[name] = source
    return files


def _rollback(store: EngineeringStore, backup_id: str) -> dict[str, Any]:
    if re.fullmatch(r"[0-9a-f]{32}", backup_id, re.ASCII) is None:
        raise WorkflowError("Invalid engineering migration backup ID.")
    folder = BACKUPS + backup_id + "/"
    raw = read(store.repo, folder + "manifest.json")
    meta = parse_json(decode(raw)) if raw is not None else None
    if not isinstance(meta, dict) or not isinstance(meta.get("files"), dict) or META not in meta["files"]:
        raise WorkflowError("Engineering migration backup is missing or malformed.")
    files: Files = {}
    current: Files = {}
    for key, entry in meta["files"].items():
        if not _allowed(key) or not isinstance(entry, dict):
            raise WorkflowError("Engineering migration backup contains an invalid destination.")
        backup = read(store.repo, folder + _sha(key.encode("utf-8")) + ".bak")
        result = read(store.repo, key)
        if backup is None or _sha(backup) != entry.get("source"):
            raise WorkflowError("Engineering migration backup failed verification.")
        if result is None or _sha(result) != entry.get("result"):
            raise WorkflowError("Engineering store changed after migration; rollback would erase newer evidence.")
        assert_no_secrets(decode(backup), "engineering migration backup")
        files[key], current[key] = backup, result
    if _schema(files[META]) != meta.get("source") or _schema(current[META]) != meta.get("target"):
        raise WorkflowError("Engineering migration backup schemas do not match.")
    try:
        for key in _apply_order(files):
            replace(store.repo, key, files[key], current[key])
    except WorkflowError as exc:
        raise WorkflowError(f"Rollback may be partial. Preserve engineering migration backup {backup_id}.") from exc
    return {"action": "rollback", "backup_id": backup_id, "affected_files": _apply_order(files), "changed": True}


def migrate_engineering(repo: Path, *, apply: bool = False,
                        rollback: Optional[str] = None) -> dict[str, Any]:
    """Preview or explicitly apply an engineering migration, or restore a verified backup."""
    if apply and rollback is not None:
        raise WorkflowError("Choose either engineering migration apply or rollback.")
    store = EngineeringStore(repo)
    if apply:
        raw = read(store.repo, META)
        if raw is None or _schema(raw) not in CONVERTERS:
            raise WorkflowError("No engineering migration is available for this store.")
    with store._locked() if apply or rollback is not None else contextlib.nullcontext():
        if rollback is not None:
            return _rollback(store, rollback)
        metadata = read(store.repo, META)
        schema = _schema(metadata) if metadata is not None else SCHEMA
        registered = CONVERTERS.get(schema)
        if not registered or metadata is None:
            if apply:
                raise WorkflowError("No engineering migration is available for this store.")
            return {"action": "preview", "available": False, "source_schema": schema,
                    "affected_files": [], "changed": False,
                    "message": "No converter is registered or the store has not been initialized."}
        target, converter, validator = registered
        if target <= schema:
            raise WorkflowError("Engineering migration target must be newer.")
        files = _read_snapshot(store, metadata)
        proposed = converter(dict(files))
        if set(proposed) != set(files) or _schema(proposed[META]) != target:
            raise WorkflowError("Engineering converter returned incompatible file coverage or schema.")
        for path, content in proposed.items():
            if not _allowed(path) or len(content) > MAX_FILE:
                raise WorkflowError("Engineering conversion returned an invalid file or size.")
            assert_no_secrets(decode(files[path]), "engineering migration source")
            assert_no_secrets(decode(content), "engineering migration result")
        validator(proposed)
        affected = _apply_order({key: data for key, data in proposed.items() if data != files[key]})
        result = {"action": "preview", "available": True, "source_schema": schema,
                  "target_schema": target, "affected_files": affected, "changed": False}
        if not apply:
            return result
        backup_id = uuid.uuid4().hex
        folder = BACKUPS + backup_id + "/"
        backup_paths = {key: folder + _sha(key.encode("utf-8")) + ".bak" for key in affected}
        _protect_backups(store.repo, [folder + "manifest.json", *backup_paths.values()])
        manifest = {}
        for key in affected:
            copy = backup_paths[key]
            replace(store.repo, copy, files[key], None)
            if read(store.repo, copy) != files[key]:
                raise WorkflowError("Engineering migration backup verification failed.")
            manifest[key] = {"source": _sha(files[key]), "result": _sha(proposed[key])}
        replace(store.repo, folder + "manifest.json",
                json_bytes({"source": schema, "target": target, "files": manifest}), None)
        try:
            for key in affected:
                replace(store.repo, key, proposed[key], files[key])
        except WorkflowError as exc:
            raise WorkflowError(f"Engineering migration may be partial. Preserve backup {backup_id}.") from exc
        result.update(action="apply", changed=True, backup_id=backup_id)
        return result
