"""POSIX qualification exercises use only disposable sessions owned by this test."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import unittest
from unittest.mock import patch

from helpers import FilesystemTestCase
from test_foundation_tools import _runner


@unittest.skipUnless(os.name == "posix", "POSIX experimental runner")
class RunnerIntegrity(FilesystemTestCase):
    def setUp(self):
        super().setUp()
        self.runner = _runner()

    def test_dead_leader_with_live_child(self):
        child = subprocess.Popen([sys.executable, "-c",
                                  "import subprocess,sys; subprocess.Popen([sys.executable,'-c','import time; time.sleep(20)'])"],
                                 start_new_session=True)
        try:
            self.assertEqual(0, child.wait(timeout=5))
            self.assertTrue(any(row[1] == child.pid for row in self.runner.processes().values()))
            with self.assertRaisesRegex(RuntimeError, "descendants"):
                self.runner.wait_workers([child], {}, set(), time.monotonic(), time.monotonic()+5)
        finally:
            self.runner.stop([child])
        self.assertFalse(any(row[1] == child.pid for row in self.runner.processes().values()))

    def test_setup_and_execution_deadlines(self):
        argv = [sys.executable, "-c", "import time; time.sleep(20)"]
        with self.assertRaises((subprocess.TimeoutExpired, TimeoutError)):
            self.runner.setup_command(argv, os.environ, time.monotonic()+.2)
        child = subprocess.Popen(argv, start_new_session=True)
        try:
            with self.assertRaises(TimeoutError):
                self.runner.wait_workers([child], {}, set(), time.monotonic(), time.monotonic()+.1)
        finally:
            self.runner.stop([child])
        self.assertIsNotNone(child.returncode)

    def test_inspection_and_skips(self):
        runner = self.runner
        with patch.object(shutil, "which", return_value=None), self.assertRaisesRegex(RuntimeError, "unavailable"):
            runner.inspect_scratch([self.tmp], set(), set(), time.monotonic()+5)
        expected = {"skips": [["known", "platform"]]}
        self.assertTrue(runner.exact_skips([expected], expected))
        for entries in ([], [["different", "platform"]], [["known", "changed"]]):
            self.assertFalse(runner.exact_skips([{"skips": entries}], expected))

    @unittest.skipUnless(shutil.which("lsof"), "lsof required to exercise open handles")
    def test_real_open_handle(self):
        probe = self.tmp / "probe"
        with probe.open("w"):
            _, handles = self.runner.inspect_scratch([self.tmp], set(), set(), time.monotonic()+8)
            self.assertIn(os.getpid(), handles)
        self.assertEqual(([], []), self.runner.inspect_scratch([self.tmp], set(), set(), time.monotonic()+8))

    @unittest.skipUnless(shutil.which("lsof"), "lsof required to inspect interrupted workers")
    def test_interrupted_phase(self):
        runner = self.runner
        workers = []
        def interrupt(children, *args):
            workers.extend(children)
            raise KeyboardInterrupt
        def stub(argv, env, deadline, cwd=None):
            if cwd is None:
                Path(argv[-1]).mkdir()
            else:
                (cwd / "tools").mkdir()
                (cwd / "tools/parallel_suite.py").write_text("import time; time.sleep(20)")
        with patch.object(runner, "setup_command", stub), patch.object(runner, "wait_workers", interrupt):
            with self.assertRaises(KeyboardInterrupt):
                runner.launch_phase([["fixture"]], self.tmp, "probe", time.monotonic()+8, "fixture")
        self.assertEqual(1, len(workers))
        self.assertIsNotNone(workers[0].returncode)
        self.assertIn("KeyboardInterrupt", (self.tmp / "probe-failure.json").read_text())
        self.assertTrue((self.tmp / "probe-cleanup.json").exists())
