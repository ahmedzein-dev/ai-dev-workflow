"""Only disposable worktrees are eligible for these development layout exercises."""
import os
import stat
import subprocess
import sys
import unittest

from helpers import WorkflowTestCase, git
from aidw.infra.workspace import Workspace, revision
from aidw.errors import WorkflowError
from aidw.store.state import active_path
from aidw.infra.text import write_bytes
import private_layout as layout


@unittest.skipUnless(os.name == "posix", "POSIX private layout qualification")
class PrivateLayout(WorkflowTestCase):
    def test_inventory(self):
        p = self.repo
        linked = self.tmp / "linked"
        git(p, "worktree", "add", "-q", "--detach", str(linked))
        outside = self.tmp / "outside"
        inside = self.tmp / "inside"
        for root, admin in ((inside, inside / "admin"), (outside, self.tmp / "external")):
            root.mkdir()
            git(root, "init", "-q", "--separate-git-dir", str(admin))
        generations = set()
        for root in (p, linked, outside, inside):
            ws = Workspace.capture(root.resolve())
            generations.add(ws.generation)
            with layout.location(ws) as (directory, fd):
                path = directory / "ACTIVE"
                write_bytes(path, b"probe", parent_fd=fd)
                self.assertEqual(0o700, stat.S_IMODE(directory.stat().st_mode))
                self.assertEqual(0o600, stat.S_IMODE(path.stat().st_mode))
                self.assertEqual(os.geteuid(), path.stat().st_uid)
                rel = os.path.relpath(path, root)
                before = git(root, "ls-files", "-z")
                forced = subprocess.run(["git", "add", "-f", "--", str(path)], cwd=root, capture_output=True)
                self.assertEqual(128 if root in (linked, outside) else 0, forced.returncode)
                self.assertEqual(before, git(root, "ls-files", "-z"))
                self.assertNotIn(rel, git(root, "ls-files", "-z").split("\0"))
                self.assertNotIn(rel, git(root, "ls-files", "-co", "--exclude-standard", "-z").split("\0"))
                (root / "control").write_bytes(b"ok")
                git(root, "add", "-f", "control")
                self.assertIn("control", git(root, "ls-files", "-z").split("\0"))
        self.assertEqual(4, len(generations))

    def prepare(self):
        self.init(commit="none")
        self.new_task()
        return Workspace.capture(self.repo.resolve()), revision(active_path(self.repo))

    def recover(self, phase):
        ws, expected = self.prepare()

        def interrupt(step):
            if step == phase:
                raise InterruptedError()

        def migrate(**kwargs):
            layout.cutover_fixture(ws, "favorites", expected, quiescent=True, **kwargs)

        with self.assertRaises(InterruptedError):
            migrate(checkpoint=interrupt)
        self.assertEqual(phase != "retired", active_path(self.repo).exists())
        self.assertEqual(phase == "prepared", layout.selected(ws) is None)
        migrate()
        migrate()
        self.assertFalse(active_path(self.repo).exists())
        self.assertEqual("favorites", layout.selected(ws)["task"])
        subprocess.run([sys.executable, "-B", "-c",
                        "import sys,pathlib;sys.path.insert(0,'tests');import helpers,private_layout as m;"
                        "w=m.Workspace.capture(pathlib.Path(sys.argv[1]));"
                        "assert m.selected(w)['task']=='favorites'", str(self.repo.resolve())], check=True)
        self.repo.rename(self.tmp / "original")
        git(self.tmp, "init", "-q", str(self.repo))
        with self.assertRaises(WorkflowError):
            layout.selected(ws)
        self.assertIsNone(layout.selected(Workspace.capture(self.repo.resolve())))

    def test_prepared(self):
        self.recover("prepared")

    def test_committed(self):
        self.recover("committed")

    def test_retired(self):
        self.recover("retired")

    def test_conflict(self):
        ws, expected = self.prepare()
        old = active_path(self.repo)
        with self.assertRaisesRegex(WorkflowError, "quiescent"):
            layout.cutover_fixture(ws, "favorites", expected)

        def change(step):
            old.write_bytes(old.read_bytes() + b" ")

        with self.assertRaises(WorkflowError):
            layout.cutover_fixture(ws, "favorites", expected, quiescent=True, checkpoint=change)
        self.assertTrue(old.exists())
        self.assertIsNone(layout.selected(ws))
        with self.assertRaisesRegex(WorkflowError, "conflicts"):
            layout.cutover_fixture(ws, "favorites", revision(old), quiescent=True)

    def test_volume_and_publication(self):
        ws, _ = self.prepare()
        dest = self.task.resolve() / "spec.md"
        expected = revision(dest)
        with self.assertRaisesRegex(WorkflowError, "Cross-volume"):
            layout.volume(1, 2)
        with self.assertRaises(InterruptedError):
            layout.publish_fixture(ws, dest, expected, b"interrupted", "favorites",
                                   checkpoint=lambda: (_ for _ in ()).throw(InterruptedError()))
        self.assertEqual(expected, revision(dest))
        layout.publish_fixture(ws, dest, expected, b"published", "favorites")
        self.assertEqual(b"published", dest.read_bytes())
        with self.assertRaises(WorkflowError):
            layout.publish_fixture(ws, dest, expected, b"stale", "favorites")
        self.assertEqual(b"published", dest.read_bytes())
        with layout.location(ws) as (d, fd):
            self.assertTrue(list(d.glob("*.partial")))
            d.chmod(0o755)
        with self.assertRaisesRegex(WorkflowError, "owner-only"):
            layout.selected(ws)

    def test_pointer_revision(self):
        ws, expected = self.prepare()
        layout.cutover_fixture(ws, "favorites", expected, quiescent=True)
        private = ws.admin / layout.BASE / "ACTIVE"
        current = revision(private)
        pointer = layout.selected(ws)
        pointer["session"] = "local"
        layout.update_fixture(ws, "favorites", current, pointer)
        self.assertEqual(pointer, layout.selected(ws))
        with self.assertRaises(WorkflowError):
            layout.update_fixture(ws, "favorites", current, pointer)
        self.assertEqual(pointer, layout.selected(ws))
