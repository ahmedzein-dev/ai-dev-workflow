"""Real workspace, source and publication counterexamples. All mutations use private fixtures."""
import contextvars
import os
import shutil
import subprocess
from unittest.mock import patch

from helpers import FILLED_AUDIT, FILLED_REPORT, WorkflowTestCase, eligible_adr, git
from aidw import api
from aidw.core import generic_approvals, setup
from aidw.errors import WorkflowError
from aidw.infra import gitutil as g
from aidw.infra.evalmemo import read_only_evaluation
from aidw.store import lock, trust
from aidw.store.engineering import EngineeringStore
import test_shared_run as shared


class SourceBoundary(WorkflowTestCase):
    def test_path_protocol(self):
        if os.name == "nt":
            self.skipTest("POSIX control characters")
        p = self.repo
        spaced = self.tmp / "repo "
        git(p, "init", "-q", str(spaced))
        self.assertEqual(spaced.resolve(), g.find_repo(str(spaced)))
        for name in ("left", "right", "left\nright", "a\rb", '"leading'):
            self.write(name, "one")
        for name in ("left\nright", "a\rb", '"leading'):
            with self.subTest(name=name):
                before = g.code_fingerprint(p)
                self.write(name, "two")
                self.assertNotEqual(before, g.code_fingerprint(p))

    def test_conflict_does_not_disappear(self):
        p = self.repo
        self.assertIn("app.py", g.code_snapshot(p))
        oid = git(p, "rev-parse", "HEAD:app.py").strip()
        other = subprocess.check_output(["git", "hash-object", "-w", "--stdin"], cwd=p, input=b"other").decode().strip()
        raw = f"0 {'0'*len(oid)}	app.py\n100644 {oid} 1	app.py\n100644 {oid} 2	app.py\n100644 {other} 3	app.py\n"
        subprocess.run(["git", "update-index", "--index-info"], cwd=p, input=raw.encode(), check=True)
        self.assertIn("UU", git(p, "status", "--porcelain"))
        with self.assertRaisesRegex(WorkflowError, "conflict"):
            g.code_snapshot(p)

    def test_mode_and_type(self):
        if os.name == "nt":
            self.skipTest("POSIX executable mode")
        p = self.repo
        original = g.code_fingerprint(p)
        f = p / "app.py"
        f.chmod(0o755)
        self.assertNotEqual(original, g.code_fingerprint(p))
        content = f.read_text()
        f.unlink()
        f.symlink_to(content)
        self.assertNotEqual(original, g.code_fingerprint(p))

    def test_distinct_staged_input_and_commit_invariance(self):
        p = self.repo
        self.write("app.py", "version A\n")
        git(p, "add", "app.py")
        self.write("app.py", "working\n")
        first = g.code_fingerprint(p)
        self.write("app.py", "version B\n")
        git(p, "add", "app.py")
        self.write("app.py", "working\n")
        self.assertNotEqual(first, g.code_fingerprint(p))
        git(p, "add", "app.py")
        staged = g.code_fingerprint(p)
        git(p, "commit", "-qm", "identical working bytes")
        self.assertEqual(staged, g.code_fingerprint(p))

    def test_hidden_input(self):
        p = self.repo
        git(p, "update-index", "--assume-unchanged", "app.py")
        self.write("app.py", "changed")
        with self.assertRaisesRegex(WorkflowError, "index flag"):
            g.code_fingerprint(p)
        git(p, "update-index", "--no-assume-unchanged", "app.py")
        self.assertIn("app.py", g.code_snapshot(p))

    def test_gitlink(self):
        p = self.repo
        oid = git(p, "rev-parse", "HEAD").strip()
        git(p, "update-index", "--add", "--cacheinfo", f"160000,{oid},lib")
        git(p, "commit", "-qm", "pin")
        git(p, "clone", "-q", "--no-local", str(p), "lib")
        git(p / "lib", "checkout", "-q", oid)
        self.assertIn("lib", g.code_snapshot(p))
        self.write("lib/app.py", "changed")
        with self.assertRaisesRegex(WorkflowError, "submodule"):
            g.code_snapshot(p)

    def test_exact_bytes_survive_git_normalization(self):
        p = self.repo
        self.write(".gitattributes", "app.py text eol=lf\n")
        git(p, "add", "-A")
        git(p, "commit", "-qm", "normalize")
        f = p / "app.py"
        raw = f.read_bytes().replace(b"\r\n", b"\n")
        f.write_bytes(raw)
        original = g.code_snapshot(p)
        oid = git(p, "hash-object", "app.py")
        f.write_bytes(raw.replace(b"\n", b"\r\n"))
        self.assertEqual(oid, git(p, "hash-object", "app.py"))
        self.assertNotEqual(original, g.code_snapshot(p))
        git(p, "update-index", "--skip-worktree", "app.py")
        with self.assertRaisesRegex(WorkflowError, "index flag"):
            g.code_snapshot(p)

    def test_committed_rename_and_exclusions(self):
        p = self.repo
        base = g.git_baseline(p)
        git(p, "mv", "app.py", "renamed.py")
        git(p, "commit", "-qm", "move")
        report = g.change_set(p, base, ["renamed.py"])
        self.assertEqual({"app.py": "deleted"}, report["task"])
        self.assertEqual(["renamed.py"], report["excluded"])

    def test_reversion_and_rename(self):
        p = self.repo
        original = (p / "app.py").read_text()
        self.write("app.py", "dirty")
        base = g.git_baseline(p)
        self.assertFalse(g.change_set(p, base)["task"])
        self.write("app.py", original)
        self.assertIn("app.py", g.change_set(p, base)["preexisting_modified"])
        git(p, "mv", "app.py", "moved.py")
        self.assertEqual({"app.py", "moved.py"}, set(g.change_set(p, base)["task"]))

    def test_inherited_evaluation_expires(self):
        with read_only_evaluation():
            before = g.read_fingerprint(self.repo)
            ctx = contextvars.copy_context()
        self.write("app.py", "changed")
        self.assertNotEqual(before, ctx.run(g.read_fingerprint, self.repo))


class WorkspaceBoundary(WorkflowTestCase):
    def test_task_link(self):
        self.init()
        self.new_task()
        outside = self.tmp / "outside"
        self.task.rename(outside)
        try:
            self.task.symlink_to(outside, target_is_directory=True)
        except OSError:
            self.skipTest("link creation unavailable")
        original = (outside / "state.json").read_bytes()
        with self.assertRaises(WorkflowError):
            api.pause(repo=self.repo, task="favorites", agent="fixture")
        self.assertEqual(original, (outside / "state.json").read_bytes())

    def test_explicit_session_has_no_internal_discovery_or_stale_grant(self):
        p = self.repo
        with patch.object(g, "_find_repo", wraps=g._find_repo) as resolve:
            selected = g.WorkspaceSession.open(p)
            for _ in range(2):
                with selected.operation() as root:
                    self.assertEqual(root, g.find_repo(str(p)))
                    EngineeringStore.for_workspace(root).initialize()
            self.assertEqual(1, resolve.call_count)
        p.rename(self.tmp / "previous")
        git(self.tmp, "init", "-q", str(p))
        with self.assertRaises(WorkflowError), selected.operation():
            self.fail("old generation was reused")

    def test_checkout_replacement(self):
        root = self.repo
        before = trust.project_key(root)
        root.rename(self.tmp / "old")
        git(self.tmp, "init", "-q", str(root))
        self.assertNotEqual(before, trust.project_key(root))

    def test_stale_lock_holder(self):
        if os.name == "nt":
            self.skipTest("Windows holds directories open")
        p = self.repo
        with self.assertRaisesRegex(WorkflowError, "workspace|checkout"):
            with lock.locked_records(p, ["one"]):
                (p / ".git").rename(self.tmp / "old")
                git(p, "init", "-q")
                with lock.locked_records(p, ["one"], timeout=.05):
                    self.fail("two writers entered the same task")

    def test_wrong_confirmation_destination(self):
        root = self.repo
        target = eligible_adr(EngineeringStore(root), "demo")
        scope = "single:decision:" + target["id"]
        copy = self.tmp / "copy"
        shutil.copytree(root, copy)
        a = generic_approvals.prepare(root, scope)
        b = generic_approvals.prepare(copy, scope)
        self.assertNotEqual(a.token, b.token)
        with self.assertRaises(WorkflowError):
            generic_approvals.confirm(copy, a, a.token, evidence="fixture approval")
        generic_approvals.confirm(root, a, a.token, evidence="fixture approval")
        self.assertEqual("draft", generic_approvals.status(copy, scope)["status"])

    def test_effective_exclusion(self):
        self.init(commit="none")
        self.assertTrue(setup.commit_mode_applied(self.repo, "none"))
        self.write(".gitignore", "!.ai-dev-workflow/\n!.ai-dev-workflow/**\n")
        self.assertFalse(setup.commit_mode_applied(self.repo, "none"))

    def test_tracked_private(self):
        self.init(commit="none")
        git(self.repo, "add", "-f", ".ai-dev-workflow/config.json")
        self.assertFalse(setup.commit_mode_applied(self.repo, "none"))

    def test_linked_policy(self):
        self.init(commit="none")
        linked = self.tmp / "other"
        git(self.repo, "worktree", "add", "--detach", "-q", str(linked))
        with self.assertRaisesRegex(WorkflowError, "shared|linked"):
            setup.apply_commit_mode(linked, "all")
        self.assertTrue(setup.commit_mode_applied(self.repo, "none"))

    def test_late_gate_source_edit(self):
        self.to_implementation()
        self.implement_and_test()
        original = api.transition
        def edit(*args, **kwargs):
            original(*args, **kwargs)
            self.write("app.py", "changed after gate")
        before = self.state()
        with patch.object(api, "transition", edit), self.assertRaisesRegex(WorkflowError, "changed"):
            api.stage(repo=self.repo, task="favorites", stage="AUDIT", agent="fixture")
        self.assertEqual(before, self.state())

    def test_late_record_edit(self):
        self.to_implementation()
        self.implement_and_test()
        original = api.transition
        def edit(*args, **kwargs):
            original(*args, **kwargs)
            self.write(".ai-dev-workflow/tasks/favorites/verification.md", "material change\n")
        before = self.state()
        with patch.object(api, "transition", edit), self.assertRaisesRegex(WorkflowError, "changed"):
            api.stage(repo=self.repo, task="favorites", stage="AUDIT", agent="fixture")
        self.assertEqual(before, self.state())

    def test_late_close(self):
        self.to_implementation()
        self.implement_and_test()
        self.wf("stage", "favorites", "AUDIT")
        self.write(".ai-dev-workflow/tasks/favorites/audit.md", FILLED_AUDIT.format(findings="No findings."))
        self.wf("stage", "favorites", "FINAL_REPORT")
        self.write(".ai-dev-workflow/tasks/favorites/report.md", FILLED_REPORT.format(status="Completed"))
        original = api.compute_outcome

        def edit(*args, **kw):
            result = original(*args, **kw)
            self.write("app.py", "changed after outcome")
            return result
        before = self.state()
        with patch.object(api, "compute_outcome", edit), self.assertRaisesRegex(WorkflowError, "changed"):
            api.close(repo=self.repo, task="favorites", agent="fixture")
        self.assertEqual(before, self.state())
        self.assertTrue((self.repo / ".ai-dev-workflow/ACTIVE").is_file())


class SharedBoundary(shared.SharedCase):
    def test_primary_must_revalidate(self):
        self.setup_tasks(slugs=("alpha", "bravo"))
        real = api.execute

        def edit(*args, **kw):
            result = real(*args, **kw)
            path = self.path("bravo").parent / "spec.md"
            path.write_text(path.read_text() + "\nRevision\n")
            return result
        with patch.object(api, "execute", edit):
            result = self.shared(primary="bravo", also=("alpha",))
        self.assertEqual(1, self.executions())
        self.assertFalse(self.row(result, "bravo")["recorded"])
        self.assertFalse(self.results("bravo"))
        self.assertTrue(self.row(result, "alpha")["recorded"])
