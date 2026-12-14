"""Checks for the checks. No host process is signalled by these fakes."""
import importlib.util
import os
import unittest
from unittest import mock

import helpers
import test_evidence_mutations as mutations
from aidw.errors import WorkflowError
from aidw.infra import gitutil


def _runner():
    path = helpers.ROOT / "tools/parallel_suite.py"
    spec = importlib.util.spec_from_file_location("runner", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ToolBoundary(helpers.WorkflowTestCase):
    def test_operational_git_failure_never_echoes_input(self):
        with self.assertRaises(WorkflowError) as error:
            gitutil.run_git(self.repo, ["show", "sensitive-fixture-text"])
        self.assertNotIn("sensitive-fixture-text", str(error.exception))
        self.assertIn("app.py", gitutil.run_git(self.repo, ["ls-files"]))

    def test_protocol_limits(self):
        from aidw.infra import git_process
        with mock.patch.object(git_process, "LIMIT", 1), self.assertRaisesRegex(WorkflowError, "output"):
            gitutil.run_git(self.repo, ["ls-files"])
        with git_process.deadline(0), self.assertRaisesRegex(WorkflowError, "deadline"):
            gitutil.run_git(self.repo, ["ls-files"])
        self.assertIn("app.py", gitutil.run_git(self.repo, ["ls-files"]))

    def test_incomplete_hash_set(self):
        with mock.patch.object(gitutil, "run_git", return_value=""), self.assertRaises(WorkflowError):
            gitutil.hash_paths(self.repo, ["app.py"])

    def test_stale_holder_cannot_publish(self):
        from aidw.store import lock
        from aidw.infra.text import write_text
        with lock.locked_records(self.repo, ("one",)):
            target = self.repo / ".ai-dev-workflow" / "note"
            write_text(target, "original")
            lock._lock_path(self.repo, "one").unlink()
            with self.assertRaises(WorkflowError):
                write_text(target, "late")
            self.assertEqual("original", target.read_text())

    def test_private_write_after_negation(self):
        self.init(commit="none")
        self.new_task()
        self.write(".gitignore", "!.ai-dev-workflow/\n!.ai-dev-workflow/**\n")
        before = self.state()
        with self.assertRaises(WorkflowError):
            helpers.api.pause(repo=self.repo, task="favorites", agent="tester")
        self.assertEqual(before, self.state())

    def test_temporary_destination_must_be_private_before_writing(self):
        from aidw.infra.text import write_text
        self.init(commit="all")
        pointer = self.repo / ".ai-dev-workflow" / "ACTIVE"
        self.write(".ai-dev-workflow/.gitignore", "ACTIVE\n")
        with self.assertRaisesRegex(WorkflowError, "ignored"):
            write_text(pointer, "sensitive")
        self.assertFalse(pointer.exists())
        self.write(".ai-dev-workflow/.gitignore", "ACTIVE\n*.local.json\n")
        write_text(pointer, "protected")
        self.assertEqual("protected", pointer.read_text())

    def test_mutation_error_is_inconclusive(self):
        class Target(unittest.TestCase):
            def runTest(self):
                raise RuntimeError("fixture setup was broken")
        with mock.patch.object(unittest.defaultTestLoader, "loadTestsFromName", return_value=Target()):
            with self.assertRaises(AssertionError):
                mutations.survives(Target().id())

    @unittest.skipUnless(os.name == "posix", "POSIX experiment")
    def test_runner_deadline_and_skip_policy(self):
        runner = _runner()
        with self.assertRaises(TimeoutError):
            runner.remaining(-1)
        policy = self.tmp / "policy.json"
        policy.write_text('{"platform":"other","skips":[]}')
        with self.assertRaisesRegex(ValueError, "platform"):
            runner.run(1, self.tmp / "result", None, policy)
        self.assertFalse((self.tmp / "result").exists())

    @unittest.skipUnless(os.name == "posix", "POSIX experiment")
    def test_runner_checks_group_after_exit(self):
        runner = _runner()
        leader = mock.Mock(pid=321, returncode=0)
        leader.poll.return_value = 0
        with mock.patch.object(runner.os, "killpg", side_effect=ProcessLookupError) as signal:
            runner.stop([leader])
            signal.assert_called()
