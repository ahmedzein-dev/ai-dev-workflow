"""Controls for exact command dependencies and source publication boundaries."""
import json
from unittest.mock import patch

from helpers import WorkflowTestCase, git
import test_shared_run as shared
from aidw import api
from aidw.core import evidence, gates
from aidw.errors import WorkflowError
from aidw.infra import gitutil as g


class Contracts(WorkflowTestCase):
    def test_directory_is_not_membership(self):
        p = self.repo
        path = ".agents/skills/ai-dev-workflow/doc.md"
        self.write(path, "local")
        git(p, "add", "-f", path)
        git(p, "commit", "-qm", "local")
        args = ["ls-files", "--error-unmatch", "--", ".agents"]
        self.init(checks=[dict(id="unit", name="unit", required=True, command="git " + " ".join(args))])
        with patch.object(self, "init", return_value=None):
            self.to_implementation()
        self.wf("preflight", "favorites")
        self.write("app.py", "new=1\n")
        self.wf("step", "favorites", "S1", "done")
        self.wf("stage", "favorites", "TESTING")
        self.assertEqual(0, g.git_proc(p, args).returncode)
        self.assertIn("exact material", self.wf("run", "favorites", "unit", expect=1))
        before = g.code_fingerprint(p)
        git(p, "rm", "--cached", path)
        self.assertEqual(before, g.code_fingerprint(p))
        self.assertEqual(1, g.git_proc(p, args).returncode)
        self.assertFalse(self.state()["checks"])
        self.assertNotIn("Completed", json.loads(self.wf("outcome", "favorites", "--json"))["allowed"])
        for doc in ("spec", "plan"):
            self.assertTrue(gates.approval_status(p, self.state(), doc)[0])

    def test_exact_paths(self):
        self.write("sub/literal name", "value")
        git(self.repo, "add", "sub/literal name")

        def identity(args):
            check = {"id": "unit", "command": "git ls-files --error-unmatch -- " + args}
            return evidence.check_input_identity(self.repo, {}, check)

        self.assertTrue(identity('app.py "sub/literal name"'))
        for arg in (".agents", ".claude", ".agents/skills", ".claude/skills/ai-dev-workflow",
                    ".agents/skills/ai-dev-workflow/file", ".claude/skills/ai-dev-workflow/file",
                    "sub", "missing", "app.py sub", "app.py missing", ":(literal)app.py", "*.py", "./app.py"):
            with self.subTest(arg=arg), self.assertRaises(WorkflowError):
                identity(arg)
        with patch.object(gates, "approved_declaration", return_value=({"depends_on": ["app.py"]}, None)):
            with self.assertRaises(WorkflowError):
                identity('app.py "sub/literal name"')

    def test_clean_to_dirty(self):
        p = self.repo
        first = g.code_snapshot(p)
        exact = g._exact

        def edit(path):
            if path.name == "app.py":
                path.write_text("changed=2\n")
            return exact(path)

        with patch.object(g, "_exact", edit), self.assertRaises(WorkflowError):
            g.code_snapshot(p)
        second = g.code_snapshot(p)
        self.assertNotEqual(first, second)
        self.assertEqual(second, g.code_snapshot(p))


class Participant(shared.SharedCase):
    def late(self, target):
        self.setup_tasks(slugs=("alpha", "bravo"))
        real = api.Decision.validate_records

        def edit(decision, **kwargs):
            if decision.task == target:
                self.write("late.py", "changed=1\n")
            return real(decision, **kwargs)

        with patch.object(api.Decision, "validate_records", edit):
            rows = self.shared(primary="bravo", also=("alpha",))
        self.assertEqual(1, self.executions())
        self.assertIn("ource changed", self.row(rows, target)["reason"])
        self.assertFalse(self.results(target))
        self.assertEqual("paused", self.load("alpha")["status"])
        self.assertEqual(target == "alpha", self.row(rows, "bravo")["recorded"])

    def test_primary(self):
        self.late("bravo")

    def test_secondary(self):
        self.late("alpha")


class Authority(WorkflowTestCase):
    def test_task_closure_against_full_graph(self):
        from aidw.core.decision import authority, task_authority

        self.init()
        root = self.repo
        area = root / ".ai-dev-workflow"
        state = {"stage": "IMPLEMENTATION", "approvals": {"plan": {"decisions": []}}}

        def observe():
            return authority(root), task_authority(root, state)

        for name in ("engineering/requirements.md", "engineering/delegation-policy.md",
                     "engineering/approval-receipts/new.json", "profiles/local.md",
                     "engineering/store.json", "engineering/unknown/record.md"):
            with self.subTest(name=name):
                path = area / name
                path.parent.mkdir(parents=True, exist_ok=True)
                initial = observe()
                path.write_bytes(b"aa")
                added = observe()
                tmp = path.with_suffix(".next")
                tmp.write_bytes(b"bb")
                tmp.replace(path)
                changed = observe()
                path.rename(tmp)
                renamed = observe()
                tmp.unlink()
                self.assertEqual(initial, observe())
                for projection in zip(initial, added, changed, renamed):
                    self.assertEqual(4, len(set(projection)))
        before = observe()
        self.write(".ai-dev-workflow/engineering/research/RES-1234.md", "unrelated")
        full, narrow = observe()
        self.assertNotEqual(before[0], full)
        self.assertEqual(before[1], narrow)
        self.assertEqual(full, task_authority(root, {}))
        self.assertEqual(full, task_authority(root, dict(state, stage="PLANNING")))
        state["approvals"]["plan"]["decisions"].append({"id": "ADR-0001"})
        self.assertEqual(full, task_authority(root, state))
        self.write(".ai-dev-workflow/engineering/decisions/ADR-0001-test.md", "change")
        self.assertNotEqual(full, task_authority(root, state))
        self.assertEqual(authority(root), task_authority(root, state))
