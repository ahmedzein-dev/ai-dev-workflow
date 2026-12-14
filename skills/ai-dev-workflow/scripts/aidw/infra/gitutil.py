"""Git access, working-tree changes, code fingerprints and change sets."""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
import hashlib
import json
import stat
from dataclasses import dataclass
from aidw.infra.workspace import Workspace, bind, current as current_workspace
from aidw.infra.git_process import invoke
import os
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Sequence, Set, Tuple
from aidw.constants import RECORDS, SKILL_NAME
from aidw.errors import WorkflowError
from aidw.infra.evalmemo import memoized
from aidw.infra.text import norm, now_iso


def git_proc(repo: Path, args: Sequence[str], input_text: Optional[str] = None) -> "subprocess.CompletedProcess[str]":
    return invoke(repo, args, input_text)


def run_git(repo: Path, args: Sequence[str], input_text: Optional[str] = None) -> str:
    proc = git_proc(repo, args, input_text)
    if proc.returncode != 0:
        raise WorkflowError(f"Git {args[0]} failed (exit {proc.returncode}).", 3)
    return proc.stdout


def git_ok(repo: Path, args: Sequence[str]) -> bool:
    return git_proc(repo, args).returncode == 0


_WORKTREE: ContextVar[Optional[Tuple[Path, Path]]] = ContextVar("operation_worktree", default=None)


@contextmanager
def worktree_operation(start: str) -> Iterator[Path]:
    """Resolve the worktree for one write operation, independently of the evidence memo."""
    if not start.strip():
        raise WorkflowError("The engine API needs an explicit repository path.")
    path = Path(start).expanduser().resolve()
    operation = _WORKTREE.get()
    if operation and path in operation and _valid_binding(path, operation[1]):
        yield operation[1]
        return
    root = _find_repo(path)
    with bind_worktree(root, entered_from=path):
        yield root


def _valid_binding(path: Path, root: Path) -> bool:
    workspace = current_workspace()
    if not workspace or workspace.root != root:
        return False
    workspace.validate()
    while path != root:
        if path.parent == path or os.path.lexists(path / ".git"):
            raise WorkflowError("The nested checkout changed.")
        path = path.parent
    return True


@contextmanager
def bind_worktree(root: Path, *, entered_from: Optional[Path] = None) -> Iterator[None]:
    """Pass an already resolved root to synchronous calls in the same operation."""
    with bind(root):
        token = _WORKTREE.set((root if entered_from is None else entered_from, root))
        try:
            yield
        finally:
            _WORKTREE.reset(token)


def find_repo(start: Optional[str]) -> Path:
    return find_workspace(start).root


def find_workspace(start: Optional[str]) -> Workspace:
    """The repository root of `start`; inside one read-only evaluation (F2.5.3 FR-14) it is looked up once."""
    path = (Path(start).expanduser() if start else Path.cwd()).resolve()
    operation = _WORKTREE.get()
    if operation and path in operation and _valid_binding(path, operation[1]):
        bound = current_workspace()
        if bound is None:
            raise WorkflowError("Workspace binding expired.")
        return bound
    workspace = memoized("repo-root", path, lambda: Workspace.capture(_find_repo(path)))
    workspace.validate()
    # A memoized parent can remain valid while a selected child becomes a worktree.
    probe = path if path.is_dir() else path.parent
    while probe != workspace.root:
        if probe.parent == probe or os.path.lexists(probe / ".git"):
            from aidw.infra.evalmemo import invalidate
            invalidate()
            return Workspace.capture(_find_repo(path))
        probe = probe.parent
    return workspace


def _find_repo(base: Path) -> Path:
    if base.is_file():
        base = base.parent
    if not base.exists():
        raise WorkflowError(f"{base} does not exist.", 3)
    proc = git_proc(base, ["rev-parse", "--show-toplevel"])
    if proc.returncode != 0 or not proc.stdout.strip():
        raise WorkflowError(
            f"{base} is not inside a git repository. AIDevWorkflow uses git to track changes and evidence; "
            "run it from the project's repository.", 3)
    if not proc.stdout.endswith("\n"):
        raise WorkflowError("Incomplete Git root response.", 3)
    root = Path(proc.stdout[:-1]).resolve(strict=True)
    if root != base and root not in base.parents:
        raise WorkflowError("Git root does not contain the requested workspace.")
    return root


def is_records_path(path: str) -> bool:
    return path == RECORDS or path.startswith(RECORDS + "/")


SKILL_INSTALL_PREFIXES = (f".agents/skills/{SKILL_NAME}/", f".claude/skills/{SKILL_NAME}/")


def is_tooling_path(path: str) -> bool:
    """Task records and project-level copies of this skill: never counted as the task's code changes."""
    return is_records_path(path) or path.startswith(SKILL_INSTALL_PREFIXES)


def _blob_hash(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def _path(repo: Path, rel: str) -> Path:
    if (not rel or any(p in ("", ".", "..") for p in rel.split("/")) or Path(rel).is_absolute()
            or (os.name == "nt" and any(c in rel for c in "\\:"))):
        raise WorkflowError("Unsafe source path.")
    full = repo / rel
    if full.parent != repo and full.parent.resolve() != repo.resolve() / Path(rel).parent:
        raise WorkflowError("Source parent changed or contains a link.")
    return full


def _exact(full: Path) -> Tuple[str, str, str, str]:
    """Bind the type and exact bytes read by a local command separately from Git's filtered blob."""
    info = full.lstat()
    digest = hashlib.sha256()
    header = f"blob {info.st_size}\0".encode()
    sha1 = hashlib.sha1(header, usedforsecurity=False)
    sha256 = hashlib.sha256(header)
    if stat.S_ISLNK(info.st_mode):
        mode = "120000"
        digest.update(os.fsencode(os.readlink(full)))
    elif stat.S_ISREG(info.st_mode) and not getattr(info, "st_file_attributes", 0) & 0x400:
        mode = "100755" if info.st_mode & 0o111 else "100644"
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0) | getattr(os, "O_NONBLOCK", 0)
        with os.fdopen(os.open(full, flags), "rb") as handle:
            if not os.path.samestat(os.fstat(handle.fileno()), info):
                raise WorkflowError("Source changed during collection.")
            for block in iter(lambda: handle.read(1 << 18), b""):
                digest.update(block)
                sha1.update(block)
                sha256.update(block)
    else:
        raise WorkflowError("Unsupported material source type or submodule.")
    after = full.lstat()
    if (not os.path.samestat(info, after) or info.st_ctime_ns != after.st_ctime_ns
            or info.st_mtime_ns != after.st_mtime_ns or info.st_size != after.st_size):
        raise WorkflowError("Source changed during collection.")
    return mode, digest.hexdigest(), sha1.hexdigest(), sha256.hexdigest()


def _quoted(rel: str) -> str:
    raw = rel.encode("utf-8", "surrogateescape")
    if raw.startswith(b'"') or b"\n" in raw or b"\r" in raw:
        return '"' + "".join("\\%03o" % byte for byte in raw) + '"'
    return rel


def _stamp(path: Path) -> Optional[Tuple[int, ...]]:
    try:
        s = path.lstat()
    except FileNotFoundError:
        return None
    return s.st_dev, s.st_ino, s.st_mode, s.st_size, s.st_mtime_ns, s.st_ctime_ns


def hash_paths(repo: Path, paths: Sequence[str]) -> Dict[str, str]:
    result: Dict[str, str] = {}
    regular = {}
    stamps = {}
    for rel in paths:
        full = _path(repo, rel)
        try:
            full.lstat()
        except FileNotFoundError:
            result[rel] = "deleted"
            continue
        stamps[rel] = _stamp(full)
        mode, exact, _, _ = _exact(full)
        if mode == "120000":
            result[rel] = f"{mode}:link:{exact}"
        else:
            regular[rel] = (mode, exact)
    if regular:
        out = run_git(repo, ["hash-object", "--stdin-paths"], "\n".join(map(_quoted, regular)) + "\n")
        values = out.splitlines()
        if len(values) != len(regular) or not all(_oid(v) for v in values):
            raise WorkflowError("Git returned an incomplete source hash set.")
        for (rel, (mode, exact)), oid in zip(regular.items(), values):
            result[rel] = f"{mode}:{oid}:{exact}"
    if any(_stamp(_path(repo, k)) != stamp for k, stamp in stamps.items()):
        raise WorkflowError("Source changed during normalization.")
    return result


def _oid(value: str) -> bool:
    return bool(re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", value))


class _Changes(dict):
    head: Optional[str]
    intent: Set[str]
    index: Dict[str, Tuple[str, str]]
    index_file: Path
    index_stamp: Optional[Tuple[int, ...]]
    versions: Dict[str, Optional[Tuple[int, ...]]]
    inputs: Dict[str, str]


def _records(out: str):
    if out and not out.endswith("\0"):
        raise WorkflowError("Truncated Git source protocol.")
    return out.split("\0")[:-1]


def worktree_changes(repo: Path) -> _Changes:
    """Collect HEAD and both sides of a rename without losing path bytes."""
    workspace = Workspace.capture(repo.resolve())
    index_file = workspace.admin / "index"
    initial = _stamp(index_file)
    out = run_git(repo, ["status", "--porcelain=v2", "--branch", "--no-ahead-behind", "--no-renames",
                         "-z", "--untracked-files=all", "--ignore-submodules=none"])
    paths = []
    changes = _Changes()
    changes.intent = set()
    changes.index = {}
    changes.index_file = index_file
    changes.index_stamp = initial
    for row in _records(out):
        if row.startswith("# branch.oid "):
            value = row[13:]
            if value != "(initial)" and not _oid(value):
                raise WorkflowError("Invalid Git HEAD observation.")
            changes.head = None if value == "(initial)" else value
            continue
        if row.startswith("# "):
            continue
        if row.startswith("u "):
            raise WorkflowError("Resolve index conflicts before establishing source evidence.")
        if row.startswith("? "):
            rel = row[2:]
        elif row.startswith("1 ") and len(parts := row.split(" ", 8)) == 9:
            if parts[2].startswith("S") and parts[2] != "S...":
                raise WorkflowError("Changed submodule source is unestablished.")
            rel = parts[8]
            if parts[1][1:] == "A" and parts[4] == "000000":
                changes.intent.add(rel)
            elif parts[4] != "000000":
                changes.index[rel] = (parts[4], parts[7])
        else:
            raise WorkflowError("Unexpected Git source status.")
        if not is_tooling_path(rel):
            paths.append(rel)
    if not hasattr(changes, "head"):
        raise WorkflowError("Missing HEAD observation.")
    changes.versions = {name: _stamp(_path(repo, name)) for name in set(paths)}
    changes.inputs = hash_paths(repo, sorted(changes.versions))
    _stable(repo, changes)
    for name, value in changes.inputs.items():
        # Attribution compares endpoint values, including a material index-only entry.
        index = changes.index.get(name)
        changes[name] = _entry(value, index, name in changes.intent) if index or name in changes.intent else value
    return changes


def _stable(repo: Path, changes: _Changes) -> None:
    if (_stamp(changes.index_file) != changes.index_stamp or
            any(_stamp(_path(repo, name)) != version for name, version in changes.versions.items())):
        raise WorkflowError("Source or index changed during collection.")


def _entry(working: str, index: Optional[Tuple[str, str]], intent: bool) -> str:
    # The missing side has its own representation. Never infer membership from equal bytes.
    return json.dumps([None if working == "deleted" else working, index, intent], separators=(",", ":"))


def code_snapshot(repo: Path) -> Dict[str, str]:
    """Version 3 source observations. Conflicts and unsupported material states cannot establish evidence."""
    try:
        return snapshot_with_changes(repo)
    except OSError as exc:
        raise WorkflowError('Unable to establish source identity from the current files.') from exc


def snapshot_with_changes(repo: Path, current: Optional[Dict[str, str]] = None, *,
                          read_only: bool = False) -> Dict[str, str]:
    """Build a snapshot, optionally using dirty paths just observed by the caller."""
    if current is None:
        current = _read_changes(repo) if read_only else worktree_changes(repo)
    if not isinstance(current, _Changes):
        # A serialized baseline is not a validated source observation.
        current = worktree_changes(repo)
    _stable(repo, current)
    blobs: Dict[str, str] = {}
    seen: Set[str] = set()
    filtered: Dict[str, str] = {}
    for row in _records(run_git(repo, ["ls-files", "-sv", "-z"])):
        fields, sep, rel = row.partition("\t")
        if not sep or len(parts := fields.split()) != 4 or not _oid(parts[2]):
            raise WorkflowError("Malformed Git index entry.")
        tag, mode, oid, stage = parts
        if stage != "0":
            raise WorkflowError("Resolve index conflicts before establishing source evidence.")
        if is_tooling_path(rel):
            continue
        if tag != "H":
            raise WorkflowError("Unsupported index flag. Restore a fully visible working tree.")
        if rel in seen:
            raise WorkflowError("Duplicate index path.")
        seen.add(rel)
        if rel in current.inputs and rel not in current.intent and current.index.get(rel) != (mode, oid):
            raise WorkflowError("The index changed during source collection.")
        full = _path(repo, rel)
        if mode == "160000":
            if rel in current or full.is_symlink() or not (full / ".git").exists():
                raise WorkflowError("Unestablished submodule checkout.")
            nested = worktree_changes(full)
            if nested.head != oid or nested:
                raise WorkflowError("Changed submodule checkout.")
            nested_fp = snapshot_fingerprint(snapshot_with_changes(full, nested))
            working = f"{mode}:{oid}:{nested_fp}"
        elif mode not in ("100644", "100755", "120000"):
            raise WorkflowError("Unsupported index file type.")
        elif rel in current.inputs:
            working = current.inputs[rel]
        else:
            current.versions[rel] = _stamp(full)
            actual, exact, sha1, sha256 = _exact(full)
            if actual != "120000" and oid != (sha1 if len(oid) == 40 else sha256):
                # Status alone predates this read. A filtered worktree may
                # legitimately differ, so ask Git once for all such paths.
                filtered[rel] = oid
            working = f"{actual}:{'link' if actual == '120000' else oid}:{exact}"
        blobs[rel] = _entry(working, (mode, oid), rel in current.intent)
    if filtered:
        result = run_git(repo, ["hash-object", "--stdin-paths"], "\n".join(map(_quoted, filtered)) + "\n")
        if result.splitlines() != list(filtered.values()):
            raise WorkflowError("Clean source changed during normalization.")
    if any(not is_tooling_path(name) for name in (current.index.keys() | current.intent) - seen):
        raise WorkflowError("The index changed during source collection.")
    for rel, work in current.inputs.items():
        if rel not in seen and work != "deleted":
            blobs[rel] = _entry(work, None, False)
    _stable(repo, current)
    return dict(sorted(blobs.items()))


def snapshot_fingerprint(snapshot: Dict[str, str]) -> str:
    encoded = json.dumps(["aidw-source-v3", sorted(snapshot.items())], ensure_ascii=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("ascii")).hexdigest()


def read_snapshot(repo: Path) -> Dict[str, str]:
    """`code_snapshot` for read-only evaluation: inside one `read_only_evaluation()` the snapshot is taken once and each
    caller gets its own copy; outside one, or after a write boundary called `invalidate()`, it is taken fresh every
    time. Nothing is stored on disk (F2.5.3 FR-14, corrections FR-1)."""
    try:
        return dict(memoized("code-snapshot", repo, lambda: snapshot_with_changes(repo, read_only=True)))
    except OSError as exc:
        raise WorkflowError("Source could not be established. Check readability and retry.") from exc


def _read_changes(repo: Path) -> Dict[str, str]:
    """One dirty-path observation shared by source queries in a read-only evaluation."""
    return memoized("worktree-changes", repo, lambda: worktree_changes(repo))


def read_fingerprint(repo: Path) -> str:
    """`code_fingerprint` for read-only evaluation, from the same single snapshot as `read_snapshot`."""
    return memoized("code-fingerprint", repo, lambda: snapshot_fingerprint(read_snapshot(repo)))


def code_fingerprint(repo: Path) -> str:
    """Identity of the current code (all non-ignored files outside the records folder); unchanged by commits."""
    return snapshot_fingerprint(code_snapshot(repo))


def git_baseline(repo: Path) -> Dict[str, Any]:
    return baseline_with_changes(repo)


def baseline_with_changes(repo: Path, current: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    dirty = worktree_changes(repo) if current is None else current
    if isinstance(dirty, _Changes):
        head = dirty.head
    else:
        head = worktree_changes(repo).head
    return {"head": head, "dirty": dirty, "captured_at": now_iso(), "source_version": 3, "unborn": head is None}


def change_set(repo: Path, baseline: Dict[str, Any], excluded: Sequence[str] = ()) -> Dict[str, Any]:
    """Files changed since a baseline, separating the task's changes from changes that existed before it."""
    return change_set_with_changes(repo, baseline, excluded, read_only=True)


def change_set_with_changes(repo: Path, baseline: Dict[str, Any], excluded: Sequence[str],
                            current: Optional[Dict[str, str]] = None, *, read_only: bool = False) -> Dict[str, Any]:
    """Attribute changes using an optional fresh observation from the same operation."""
    report, _ = _attribute_changes(repo, baseline, excluded, current, read_only=read_only)
    return report


def _baseline_diff(repo: Path, head: Any) -> Tuple[Set[str], List[str]]:
    paths: Set[str] = set()
    notes: List[str] = []
    if isinstance(head, str) and re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", head):
        commit = f"{head}^{{commit}}"
        try:
            diff = run_git(repo, ["diff", "--no-renames", "--name-only", "-z", commit, "--"])
        except WorkflowError:
            probe = run_git(repo, ["cat-file", "--batch-check"], head + "\n")
            if probe.strip() != head + " missing":
                raise
            notes.append("The baseline commit is no longer available; changes are measured against the current HEAD.")
        else:
            paths.update(path for path in diff.split("\0") if path)
    elif head:
        raise WorkflowError("Invalid baseline commit. Historical attribution is unavailable.")
    return paths, notes


def _attribute_changes(repo: Path, baseline: Dict[str, Any], excluded: Sequence[str],
                       current: Optional[Dict[str, str]], *, read_only: bool,
                       watch: Sequence[str] = ()) -> Tuple[Dict[str, Any], Dict[str, str]]:
    head = baseline.get("head")
    if current is None:
        current = _read_changes(repo) if read_only else worktree_changes(repo)
    if head is None and baseline.get("unborn") is True and baseline.get("source_version") == 3:
        baseline_paths = set(_records(run_git(repo, ["ls-files", "-z"]))) if getattr(current, "head", None) else set()
        notes: List[str] = []
    elif not head:
        baseline_paths = set()
        notes = ["Historical baseline is unestablished. Initial repository state cannot be inferred."]
    elif isinstance(current, _Changes) and current.head == head:
        # Status already enumerated all changes from this exact commit, with renames disabled.
        baseline_paths, notes = set(), []
    elif read_only and isinstance(head, str):
        baseline_paths, notes = memoized("baseline-diff", (repo, head), lambda: _baseline_diff(repo, head))
    else:
        baseline_paths, notes = _baseline_diff(repo, head)
    paths = {p for p in baseline_paths.union(current, baseline.get("dirty") or {}) if not is_tooling_path(p)}
    hashes = dict(current)
    missing = paths.union(watch).difference(hashes)
    if missing and baseline.get("source_version") == 3 and isinstance(current, _Changes):
        # A staged file becoming clean at commit still has the same two-sided identity.
        clean = snapshot_with_changes(repo, current)
        hashes.update({name: clean.get(name, "deleted") for name in missing})
    else:
        hashes.update(hash_paths(repo, sorted(missing)))
    dirty0: Dict[str, str] = baseline.get("dirty") or {}
    task: Dict[str, str] = {}
    touched: List[str] = []
    for rel in sorted(paths):
        digest = hashes.get(rel, "deleted")
        if rel in dirty0:
            if dirty0[rel] == digest:
                continue
            touched.append(rel)
        task[rel] = digest
    excluded_set = set(excluded)
    return {
        "task": {p: h for p, h in task.items() if p not in excluded_set},
        "excluded": sorted(p for p in task if p in excluded_set),
        "preexisting_modified": [p for p in touched if p not in excluded_set],
        "preexisting_untouched": sorted(p for p in dirty0 if p not in task),
        "notes": list(notes),
    }, hashes


def paths_changed_since(repo: Path, head: Optional[str], dirty: Dict[str, str]) -> Set[str]:
    """Attribute changes and notice when a previously dirty file later returned to HEAD."""
    report, hashes = _attribute_changes(repo, {"head": head, "dirty": dirty}, (), None,
                                        read_only=True, watch=list(dirty))
    return set(report["task"]) | {path for path in dirty if path in hashes and hashes[path] != dirty[path]}


def file_at(repo: Path, commit: Optional[str], rel: str) -> Optional[str]:
    if not commit:
        return None
    if not _oid(commit):
        raise WorkflowError("Invalid source revision.")
    _path(repo, rel)
    proc = git_proc(repo, ["show", f"{commit}:{rel}"])
    if not proc.returncode:
        return norm(proc.stdout)
    if run_git(repo, ["ls-tree", "-z", commit, "--", ":(literal)" + rel]):
        raise WorkflowError("Historical source material could not be read.")
    return None


@dataclass(frozen=True)
class WorkspaceSession:
    workspace: Workspace

    @classmethod
    def open(cls, start: Path) -> WorkspaceSession:
        """Resolve one external project selection. Keep no source or authorization results."""
        return cls(Workspace.capture(_find_repo(start.resolve(strict=True))))

    @contextmanager
    def operation(self) -> Iterator[Path]:
        """One synchronous service request. Revalidate the generation on each entry."""
        from aidw.infra.evalmemo import invalidate
        # bind_worktree captures the current physical checkout before equality below.
        invalidate()
        with bind_worktree(self.workspace.root):
            if current_workspace() != self.workspace:
                raise WorkflowError("Reopen the replaced checkout.")
            yield self.workspace.root
