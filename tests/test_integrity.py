"""Independent audit controls on actual Git states and real workflow decisions."""
import os
import shutil
from unittest.mock import patch

import test_shared_run as shared
import test_staleness as adr
from helpers import FILLED_AUDIT, FILLED_REPORT, WorkflowTestCase, git
from aidw import api
from aidw.core import gates
from aidw.errors import WorkflowError
from aidw.infra import gitutil as g
from aidw.infra.evalmemo import read_only_evaluation
from aidw.infra.text import write_text
from aidw.store import lock


def report(x):
    x.wf("stage", "favorites", "AUDIT")
    x.write(".ai-dev-workflow/tasks/favorites/audit.md", FILLED_AUDIT.format(findings="No findings."))
    x.wf("stage", "favorites", "FINAL_REPORT")
    x.write(".ai-dev-workflow/tasks/favorites/report.md", FILLED_REPORT.format(status="Completed"))
    x.assertEqual("Completed", api.outcome(repo=x.repo, task="favorites")["max"])


class Integrity(WorkflowTestCase):
    def test_membership_blocks_stale_close(self):
        p = self.repo
        self.init(checks=[dict(id="unit", name="unit", command="git ls-files --error-unmatch -- app.py", required=True)])
        with patch.object(self, "init", return_value=None):
            self.to_implementation()
        write = self.write
        def stage_app(name, content):
            write(name, content)
            if name == "app.py":
                git(p, "add", "app.py")
        with patch.object(self, "write", stage_app):
            self.implement_and_test()
        git(p, "commit", "-qm", "implementation")
        report(self)
        argv = ["ls-files", "--error-unmatch", "--", "app.py"]
        self.assertEqual(0, g.git_proc(p, argv).returncode)
        git(p, "rm", "--cached", "app.py")
        self.assertEqual(1, g.git_proc(p, argv).returncode)
        with self.assertRaises(WorkflowError):
            api.close(repo=p, task="favorites", agent="audit")
        state = self.state()
        self.assertNotEqual("closed", state["status"])
        self.assertNotEqual(state["checkpoints"][-1]["fingerprint"], g.code_fingerprint(p))
        self.assertEqual(["stale"], [v for _, _, v in gates.check_freshness(p, state, api.load_config(p))])
        for doc in ("spec", "plan"):
            self.assertTrue(gates.approval_status(p, state, doc)[0])
        git(p, "add", "app.py")
        self.assertEqual("Completed", api.close(repo=p, task="favorites", agent="audit")["outcome"])

    def test_index_membership_intent_and_absence(self):
        p = self.repo
        f = p / "extra"
        f.write_text("new")
        untracked = g.code_fingerprint(p)
        git(p, "add", "-N", "extra")
        intent = g.code_fingerprint(p)
        git(p, "add", "extra")
        staged = g.code_fingerprint(p)
        self.assertEqual(3, len({untracked, intent, staged}))
        git(p, "commit", "-qm", "same")
        self.assertEqual(staged, g.code_fingerprint(p))
        values = []
        for content in ("a", "b"):
            f.write_text(content)
            git(p, "add", "extra")
            f.unlink()
            values.append(g.code_fingerprint(p))
        self.assertNotEqual(*values)

    def test_link_index(self):
        f = self.repo / "link"
        values = []
        for dest in ("one", "two"):
            try:
                f.symlink_to(dest)
            except OSError:
                self.skipTest("symlinks unavailable")
            git(self.repo, "add", "link")
            f.unlink()
            f.symlink_to("working")
            values.append(g.code_fingerprint(self.repo))
            f.unlink()
        self.assertNotEqual(*values)

    def test_mixed_read(self):
        real = g.run_git
        self.write("app.py", "A")
        def change(root, args, *a, **kw):
            if args[0] == "hash-object":
                self.write("app.py", "B")
            return real(root, args, *a, **kw)
        with patch.object(g, "run_git", change), self.assertRaisesRegex(WorkflowError, "changed"):
            g.code_snapshot(self.repo)
        self.assertIn("app.py", g.code_snapshot(self.repo))

    def test_unborn(self):
        p = self.tmp / "blank"
        p.mkdir()
        git(p, "init", "-q")
        base = g.git_baseline(p)
        (p / "new").write_text("new")
        git(p, "add", "new")
        git(p, "-c", "user.name=test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false",
            "commit", "-qm", "first")
        self.assertEqual({"new"}, set(g.change_set(p, base)["task"]))
        self.assertTrue(g.change_set(p, {"head": None, "dirty": {}})["notes"])

    def test_new_nested_selection(self):
        p = self.repo / "child"
        p.mkdir()
        with read_only_evaluation():
            self.assertEqual(self.repo.resolve(), g.find_repo(str(p)))
            git(p, "init", "-q")
            self.assertEqual(p.resolve(), g.find_repo(str(p)))

    def test_profile_destination(self):
        self.init()
        other = self.tmp / "copy"
        shutil.copytree(self.repo, other)
        token = api.inspect_profile_selection(repo=self.repo, ids=["generic"])["confirmation"]
        with self.assertRaises(WorkflowError):
            api.confirm_profile_selection(repo=other, ids=["generic"], confirmation=token, agent="test")
        api.confirm_profile_selection(repo=self.repo, ids=["generic"], confirmation=token, agent="test")

    def test_active_stale_holder(self):
        self.init()
        self.new_task()
        real = api.clear_active
        def stale(root, slug):
            lock._lock_path(root, None).unlink()
            real(root, slug)
        with patch.object(api, "clear_active", stale), self.assertRaisesRegex(WorkflowError, "lock changed"):
            api.pause(repo=self.repo, task="favorites", agent="test")
        self.assertTrue((self.repo / ".ai-dev-workflow/ACTIVE").is_file())
        self.assertEqual("active", self.state()["status"])

    def test_task_replaced(self):
        self.init()
        self.new_task()
        real = api.save_state
        def swap(root, state):
            dest = self.tmp / "old"
            self.task.rename(dest)
            shutil.copytree(dest, self.task)
            real(root, state)
        with patch.object(api, "save_state", swap), self.assertRaisesRegex(WorkflowError, "changed"):
            api.pause(repo=self.repo, task="favorites", agent="test")
        self.assertEqual("active", self.state()["status"])

    def test_transition_failure(self):
        self.init(commit="none")
        with patch.object(api, "save_json", side_effect=OSError("interruption")), self.assertRaises(WorkflowError):
            api.update_setup(repo=self.repo, agent="test", commit="all")
        self.assertEqual("none", api.load_config(self.repo)["records"]["commit"])
        self.assertFalse(git(self.repo, "ls-files", "--others", "--exclude-standard", "--", ".ai-dev-workflow"))

    def test_late_temporary_visibility(self):
        self.init()
        base = self.repo / ".ai-dev-workflow"
        real = os.fsync
        def change(fd):
            real(fd)
            if list(base.glob(".ACTIVE.*.local.json")):
                (base / ".gitignore").write_text("ACTIVE\n")
        with patch.object(os, "fsync", change), self.assertRaisesRegex(WorkflowError, "ignored|changed"):
            write_text(base / "ACTIVE", "private")
        self.assertFalse((base / "ACTIVE").exists())
        self.assertFalse(list(base.glob(".ACTIVE.*.local.json")))


class DecisionIntegrity(adr.StalenessCase):
    def test_adr_close(self):
        record = self.approved_adr("store")
        self.to_plan_approval(adr.plan_citing(record["id"]))
        self.approve_plan()
        adr.DependentPlanTest.implement(self)
        report(self)
        before = self.state()
        real = api.compute_outcome
        def edit(*args, **kwargs):
            result = real(*args, **kwargs)
            adr.decisions.write(self.store, {"impact": "Changed."}, record_id=record["id"], revision=record["revision"])
            self.assertFalse(self.plan_status()[0])
            self.assertEqual("Partially Completed", real(*args, **kwargs)["max"])
            return result
        with patch.object(api, "compute_outcome", edit), self.assertRaisesRegex(WorkflowError, "changed"):
            api.close(repo=self.repo, task="favorites", agent="test")
        self.assertEqual(before, self.state())


class Participant(shared.SharedCase):
    def test_secondary_late_permission(self):
        self.setup_tasks(slugs=("alpha", "bravo"))
        real = api._trust_gate
        def edit(*args, **kwargs):
            result = real(*args, **kwargs)
            if self.executions():
                path = self.path("alpha").parent / "spec.md"
                path.write_text(path.read_text() + "\nRevision\n")
            return result
        with patch.object(api, "_trust_gate", edit):
            rows = self.shared(primary="bravo", also=("alpha",))
        self.assertTrue(self.row(rows, "bravo")["recorded"])
        self.assertFalse(self.row(rows, "alpha")["recorded"])
        self.assertFalse(self.results("alpha"))
        self.assertEqual(1, self.executions())


class Policy(WorkflowTestCase):
    def test_policy_interruption_matrix(self):
        from aidw.core import setup
        for old, new in (("none", "all"), ("all", "none"), ("none", "config-only"), ("config-only", "none"),
                         ("all", "config-only"), ("config-only", "all")):
            for boundary in ("configuration", "exclude"):
                with self.subTest(old=old, new=new, boundary=boundary):
                    fixture = WorkflowTestCase()
                    fixture.setUp()
                    try:
                        fixture.init(commit=old)
                        fixture.new_task()
                        root = fixture.repo
                        exclude = root / ".git/info/exclude"
                        unrelated = b"\n# custom\n/owner-data\n"
                        with exclude.open("ab") as handle:
                            handle.write(unrelated)
                        module, method = (api, "save_json") if boundary == "configuration" else (setup, "write_bytes")
                        with patch.object(module, method, side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
                            api.update_setup(repo=root, commit=new, agent="test")
                        actual = api.load_config(root)["records"]["commit"]
                        visible = git(root, "ls-files", "-co", "--exclude-standard", "--", ".ai-dev-workflow")
                        if actual != "all":
                            self.assertNotIn("tasks/", visible)
                        if actual == "none":
                            self.assertFalse(visible)
                        self.assertIn(unrelated, exclude.read_bytes())
                        api.update_setup(repo=root, commit=new, agent="test")
                        self.assertTrue(setup.commit_mode_applied(root, new))
                        self.assertEqual(new, api.load_config(root)["records"]["commit"])
                        self.assertIn(unrelated, exclude.read_bytes())
                    finally:
                        fixture.tearDown()

    def test_revoked_config(self):
        self.init(commit="none")
        self.new_task()
        original = self.state()
        real = api.save_state
        def revoke(root, state):
            (root / ".ai-dev-workflow/config.json").rename(root / ".ai-dev-workflow/old.json")
            real(root, state)
        with patch.object(api, "save_state", revoke), self.assertRaisesRegex(WorkflowError, "privacy"):
            api.pause(repo=self.repo, task="favorites", agent="test")
        self.assertEqual(original, self.state())

    def test_revision_contract(self):
        from aidw.core.evidence import check_input_identity
        def identity(command):
            return check_input_identity(self.repo, {}, {"id": "probe", "command": command})
        stable = identity("git ls-files --error-unmatch -- app.py")
        history = identity("git rev-parse HEAD")
        git(self.repo, "commit", "--allow-empty", "-qm", "history")
        self.assertEqual(stable, identity("git ls-files --error-unmatch -- app.py"))
        self.assertNotEqual(history, identity("git rev-parse HEAD"))
        for command in ("git log", "git ls-files --others", "git show HEAD~1"):
            with self.assertRaisesRegex(WorkflowError, "history"):
                identity(command)


class CrossBoundary(WorkflowTestCase):
    def test_equivalent_commit_and_staged_rename(self):
        p = self.repo
        raw = (p / "app.py").read_bytes()
        git(p, "mv", "app.py", "renamed.py")
        (p / "app.py").write_bytes(raw)
        renamed = g.code_fingerprint(p)
        git(p, "reset", "-q", "HEAD", "--", "app.py", "renamed.py")
        self.assertNotEqual(renamed, g.code_fingerprint(p))
        git(p, "add", "renamed.py")
        both = g.code_fingerprint(p)
        self.assertNotEqual(renamed, both)
        base = g.git_baseline(p)
        git(p, "commit", "-qm", "both")
        self.assertEqual(both, g.code_fingerprint(p))
        self.assertFalse(g.change_set(p, base)["task"])

    def test_state_revision_changed_before_pause(self):
        self.init()
        self.new_task()
        real = api.save_state
        def change(root, state):
            path = self.task / "state.json"
            import json
            updated = self.state()
            updated["title"] = "Replacement title"
            path.write_text(json.dumps(updated))
            real(root, state)
        with patch.object(api, "save_state", change), self.assertRaisesRegex(WorkflowError, "changed"):
            api.pause(repo=self.repo, task="favorites", agent="test")
        self.assertEqual("Replacement title", self.state()["title"])
        self.assertEqual("active", self.state()["status"])
        self.assertTrue((self.repo / ".ai-dev-workflow/ACTIVE").exists())

    def test_interrupted_pause_preserves_pointer(self):
        self.init()
        self.new_task()
        pointer = self.repo / ".ai-dev-workflow/ACTIVE"
        before = pointer.read_bytes()
        with patch.object(api, "save_state", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            api.pause(repo=self.repo, task="favorites", agent="test")
        self.assertEqual(before, pointer.read_bytes())
        self.assertEqual("active", self.state()["status"])

    def test_scoped_membership_delta(self):
        from aidw.core import scope
        p = self.repo
        pattern = {"depends_on": ["app.py"], "toolchain": [], "env": []}
        def selected():
            return scope.scoped_scope("unit", pattern, g.code_snapshot(p), "def", {})["identity"]
        before = selected()
        self.write("other", "outside")
        git(p, "add", "other")
        self.assertEqual(before, selected())
        git(p, "rm", "--cached", "app.py")
        self.assertNotEqual(before, selected())
