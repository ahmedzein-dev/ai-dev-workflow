"""Project-level engineering record storage contracts and failure behavior."""
from __future__ import annotations

import multiprocessing
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from helpers import PY, SKILL
from aidw.errors import WorkflowError
from aidw.records.engineering import parse_json, json_bytes
from aidw.store.engineering import META, ROOT, EngineeringStore
from aidw.store.engineering_io import replace
from aidw.store.engineering_migrate import CONVERTERS, migrate_engineering
from aidw.store.lock import _acquire


def allocate(repo: str, count: int) -> None:
    store = EngineeringStore.for_workspace(Path(repo).resolve())
    for i in range(count):
        store.create("OBJ", {"statement": f"Objective {i}"})


class EngineeringStoreTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name).resolve()
        metadata = self.repo / ".git"
        metadata.mkdir()
        (metadata / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
        self.store = EngineeringStore.for_workspace(self.repo)

    def test_eleven_families_round_trip(self) -> None:
        rows = [
            ("OBJ", {"statement": "Objective"}, "objectives.md"),
            ("REQ", {"statement": "Requirement", "kind": "functional"}, "requirements.md"),
            ("CON", {"statement": "Constraint", "kind": "technical"}, "constraints.md"),
            ("ASM", {"statement": "Assumption"}, "assumptions.md"),
            ("Q", {"key": "topic", "text": "What matters?"}, "questions.jsonl"),
            ("ADR", {"title": "Decision", "problem": "Tradeoffs", "slug": "decision"}, "decisions/ADR-0001-decision.md"),
            ("CMP", {"name": "Library", "responsibility": "Core functions"}, "components.md"),
            ("DGM", {"title": "Diagram", "type": "flowchart", "slug": "diagram"}, "diagrams/index.md"),
            ("EST", {"inputs": {"quantity": 3}}, "estimates/EST-1.md"),
            ("RES", {"question": "What changed?"}, "research/RES-1.md"),
            ("MET", {"metric": "Duration"}, "outcomes.md"),
        ]
        for family, fields, relative in rows:
            with self.subTest(family=family):
                source = "flowchart TD\n  A --> B\n" if family == "DGM" else None
                item = self.store.create(family, fields, refs=["REQ-9"], body="Notes\n", diagram=source)
                self.assertEqual(item, self.store.read(item["id"]))
                self.assertEqual([item], self.store.list_records(family))
                self.assertTrue((self.repo / ROOT / relative).is_file())
        self.assertEqual(self.store.read("ADR-0001")["fields"]["status"], "draft")
        self.assertEqual(self.store.read("DGM-1")["approval"], "unverified")
        self.assertEqual(self.store.read("EST-1")["computation"], "uncomputed")
        self.assertTrue((self.repo / ROOT / "diagrams/DGM-1-diagram.mmd").is_file())

    def test_invalid_records_refuse_before_creation(self) -> None:
        for family, fields in [
            ("bad", {}), ("REQ", {"statement": "missing kind"}), ("EST", {"inputs": {}, "outputs": [3]}),
            ("ADR", {"title": "Decision", "problem": "Tradeoffs", "slug": "test", "status": "approved"}),
            ("DGM", {"title": "Diagram", "type": "flow", "slug": "test", "source_path": "../other.mmd"}),
            ("OBJ", {"statement": "Test", "data": {1: "invalid"}}),
        ]:
            with self.subTest(family=family):
                with self.assertRaises(WorkflowError):
                    self.store.create(family, fields)
        with self.assertRaises(WorkflowError):
            self.store.create("OBJ", {"statement": "Ref validation"}, refs=["../REQ-1"])
        synthetic = "ghp_" + "X" * 36
        with self.assertRaises(WorkflowError) as error:
            self.store.create("OBJ", {"statement": "secret check", "data": [synthetic]})
        self.assertNotIn(synthetic, str(error.exception))
        self.assertFalse((self.repo / ROOT).exists())

    def test_adr_lifecycle_statuses_are_writable_but_approved_is_not(self) -> None:
        base = {"title": "Decision", "problem": "Tradeoffs"}
        statuses = ("draft", "proposed", "under-discussion", "rejected", "deferred", "superseded",
                    "needs-re-evaluation")
        for number, status in enumerate(statuses, 1):
            with self.subTest(status=status):
                record = self.store.create("ADR", {**base, "slug": f"s{number}", "status": status})
                self.assertEqual(status, self.store.read(record["id"])["fields"]["status"])
        record = self.store.read("ADR-0001")
        for status in ("approved", "as-is", "Approved", 1):
            with self.subTest(refused=status):
                with self.assertRaisesRegex(WorkflowError, "approved is derived"):
                    self.store.update(record["id"], record["revision"], {**record["fields"], "status": status})
        self.assertEqual("draft", self.store.read("ADR-0001")["fields"]["status"])
        for family, fields in (("CMP", {"name": "Library", "responsibility": "Core"}),
                               ("DGM", {"title": "Diagram", "type": "flowchart", "slug": "d"})):
            for status in ("under-discussion", "approved"):
                with self.subTest(family=family, status=status):
                    with self.assertRaisesRegex(WorkflowError, "draft or proposed"):
                        self.store.create(family, {**fields, "status": status},
                                          diagram="flowchart TD\n  A --> B\n" if family == "DGM" else None)

    def test_concurrent_allocation_and_revision(self) -> None:
        self.store.initialize()
        ctx = multiprocessing.get_context("spawn")
        processes = [ctx.Process(target=allocate, args=(str(self.repo), 3)) for _ in range(3)]

        def stop_worker(worker):
            if worker.pid is None:
                return
            if worker.is_alive():
                worker.terminate()
            worker.join(5)
            if worker.is_alive():
                worker.kill()
                worker.join(5)
            self.assertFalse(worker.is_alive(), "Engineering allocation worker did not exit")
            worker.close()

        for proc in processes:
            self.addCleanup(stop_worker, proc)
        for proc in processes:
            proc.start()
        for proc in processes:
            proc.join(25)
            self.assertEqual(proc.exitcode, 0)
        records = self.store.list_records("OBJ")
        self.assertEqual([f"OBJ-{i}" for i in range(1, 10)], [x["id"] for x in records])
        old = records[0]
        self.store.update(old["id"], old["revision"], {"statement": "Updated"})
        with self.assertRaisesRegex(WorkflowError, "revision changed"):
            self.store.update(old["id"], old["revision"], {"statement": "Stale"})

    def test_windows_lock_waiter_never_opens_the_held_lock(self) -> None:
        lock = self.repo / "held.lock"
        lock.touch()
        with patch("aidw.store.lock.os.name", "nt"), patch("aidw.store.lock._create", side_effect=[False, True]), \
                patch("aidw.store.lock._recover_stale") as recover, patch("aidw.store.lock._release"), \
                patch("aidw.store.lock._owner") as owner, patch("aidw.store.lock.time.sleep"):
            with _acquire(lock, 3, "engineering"):
                pass
        recover.assert_not_called()
        owner.assert_not_called()

    def test_manual_edit_and_nonreuse_after_removal(self) -> None:
        item = self.store.create("OBJ", {"statement": "Original"}, body="Initial")
        path = self.repo / ROOT / "objectives.md"
        path.write_text(path.read_text().replace("Initial", "Manual edit"), encoding="utf-8")
        with self.assertRaisesRegex(WorkflowError, "revision changed"):
            self.store.update(item["id"], item["revision"], {"statement": "Do not overwrite"})
        self.assertEqual(self.store.read(item["id"])["body"], "Manual edit")
        path.unlink()
        self.assertEqual(self.store.create("OBJ", {"statement": "Next"})["id"], "OBJ-2")

    def test_static_symlinked_directory_and_file_are_refused(self) -> None:
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        target = Path(outside.name)
        (self.repo / ROOT).parent.mkdir()
        try:
            (self.repo / ROOT).symlink_to(target, target_is_directory=True)
        except OSError:
            self.skipTest("Directory symlinks are unavailable")
        with self.assertRaises(WorkflowError):
            self.store.initialize()
        self.assertEqual(list(target.iterdir()), [])
        (self.repo / ROOT).unlink()
        self.store.initialize()
        external = target / "file.md"
        external.write_text("outside")
        try:
            (self.repo / ROOT / "objectives.md").symlink_to(external)
        except OSError:
            self.skipTest("File symlinks are unavailable")
        with self.assertRaises(WorkflowError):
            self.store.list_records("OBJ")
        with self.assertRaises(WorkflowError):
            self.store.create("OBJ", {"statement": "Cannot replace link"})
        self.assertEqual(external.read_text(), "outside")

    def test_commit_failures_and_uncertainty(self) -> None:
        item = self.store.create("OBJ", {"statement": "Original"})
        with patch("aidw.infra.text.os.replace", side_effect=OSError("failed")):
            with self.assertRaisesRegex(WorkflowError, "failed before"):
                self.store.update(item["id"], item["revision"], {"statement": "Changed"})
        self.assertEqual(self.store.read(item["id"]), item)
        if os.name != "nt":
            real_sync = os.fsync
            real_replace = os.replace
            replaced = False

            def sync(fd: int) -> None:
                if replaced:
                    raise OSError("directory sync")
                real_sync(fd)

            def swap(*args, **kwargs) -> None:
                nonlocal replaced
                real_replace(*args, **kwargs)
                replaced = True

            rel = ROOT + "objectives.md"
            raw = (self.repo / rel).read_bytes()
            new = raw.replace(b"Original", b"Survived")
            with patch("aidw.infra.text.os.fsync", side_effect=sync), patch("aidw.infra.text.os.replace", side_effect=swap):
                with self.assertRaisesRegex(WorkflowError, "indeterminate"):
                    replace(self.repo, rel, new, raw)
            self.assertEqual((self.repo / rel).read_bytes(), new)

    @unittest.skipIf(os.name == "nt", "POSIX directory fsync")
    def test_failed_ancestor_sync_prevents_replacement(self) -> None:
        rel = ROOT + "decisions/probe.md"
        with patch("aidw.store.engineering_io.os.fsync", side_effect=OSError("ancestor sync")):
            with self.assertRaisesRegex(WorkflowError, "failed before"):
                replace(self.repo, rel, b"test", None)
        self.assertFalse((self.repo / rel).exists())
        replace(self.repo, rel, b"test", None)
        self.assertEqual((self.repo / rel).read_bytes(), b"test")

    def test_question_log_is_authoritative_on_view_failure_and_torn_tail(self) -> None:
        self.store.initialize()
        real = replace

        def fail_view(repo: Path, path: str, data: bytes, prior: bytes | None) -> None:
            if path.endswith("questions.md"):
                raise WorkflowError("injected")
            real(repo, path, data, prior)

        with patch("aidw.store.engineering.replace", side_effect=fail_view):
            with self.assertRaisesRegex(WorkflowError, "view"):
                self.store.create("Q", {"key": "topic", "text": "Question"})
        self.assertEqual(self.store.read("Q-1")["fields"]["text"], "Question")
        self.store.rebuild_question_view()
        self.assertIn("Question", (self.repo / ROOT / "questions.md").read_text())
        log = self.repo / ROOT / "questions.jsonl"
        corrupted = log.read_bytes() + b'{"id":'
        log.write_bytes(corrupted)
        with self.assertRaisesRegex(WorkflowError, "tail"):
            self.store.create("Q", {"key": "topic", "text": "Another"})
        self.assertEqual(log.read_bytes(), corrupted)


class EngineeringStoreIntegrationTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        self.store = EngineeringStore(self.repo)

    def test_no_implicit_store_from_task_commands(self) -> None:
        workflow = SKILL / "scripts/workflow.py"
        subprocess.run([PY, str(workflow), "status"], cwd=self.repo, capture_output=True, text=True)
        self.assertFalse((self.repo / ROOT).exists())
        self.assertEqual([], self.store.list_records("REQ"))
        self.assertFalse((self.repo / ROOT).exists())


    def test_preview_apply_and_guarded_rollback(self) -> None:
        self.assertEqual(migrate_engineering(self.repo)["affected_files"], [])
        with self.assertRaises(WorkflowError):
            migrate_engineering(self.repo, apply=True)
        self.assertFalse((self.repo / ROOT).exists())
        self.store.initialize()
        path = self.repo / META
        original = path.read_bytes()
        with self.assertRaises(WorkflowError):
            migrate_engineering(self.repo, apply=True)

        def convert(files):
            doc = parse_json(files[META].decode())
            doc["schema"] = 2
            files[META] = json_bytes(doc)
            return files

        def validate(files):
            self.assertEqual(parse_json(files[META].decode())["schema"], 2)

        with patch.dict(CONVERTERS, {1: (2, convert, validate)}, clear=True):
            self.assertEqual(migrate_engineering(self.repo)["affected_files"], [META])
            self.assertEqual(path.read_bytes(), original)
            with patch("aidw.store.engineering_migrate.git_ok", side_effect=lambda _repo, args: not args[-1].endswith(".bak")):
                with self.assertRaisesRegex(WorkflowError, "excluded from Git"):
                    migrate_engineering(self.repo, apply=True)
            self.assertEqual(path.read_bytes(), original)
            self.assertFalse((self.repo / ".ai-dev-workflow/.locks/engineering-backups").exists())
            result = migrate_engineering(self.repo, apply=True)
            changed = path.read_bytes()
            with self.assertRaisesRegex(WorkflowError, "schema"):
                self.store.list_records("OBJ")
            path.write_bytes(changed + b"\n")
            with self.assertRaisesRegex(WorkflowError, "changed"):
                migrate_engineering(self.repo, rollback=result["backup_id"])
            path.write_bytes(changed)
            migrate_engineering(self.repo, rollback=result["backup_id"])
            self.assertEqual(path.read_bytes(), original)
