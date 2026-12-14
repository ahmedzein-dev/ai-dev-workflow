"""Reference index (`trace`) and dangling-reference errors in `check`."""
from __future__ import annotations

import json

from helpers import FILLED_SPEC, WorkflowTestCase
from aidw.core import trace
from aidw.store.engineering import EngineeringStore

REQ = {"statement": "Respond within the budget", "kind": "non-functional", "source": "Owner request",
       "priority": "high"}


class TraceIndexTest(WorkflowTestCase):
    def setUp(self):
        super().setUp()
        self.store = EngineeringStore(self.repo)
        self.obj = self.store.create("OBJ", {"statement": "Faster checkout"})
        self.req = self.store.create("REQ", REQ, refs=[self.obj["id"]])
        self.q = self.store.create("Q", {
            "key": "latency", "text": "What latency is acceptable?", "status": "answered", "supersedes": ["Q-9"],
            "because": self.req["id"],
            "disposition": {"text": "200 ms", "source": "Owner", "basis": {self.obj["id"]: "x"}}},
            refs=[self.req["id"]])

    def test_index_both_directions_stable_and_json(self):
        result = trace.index(self.repo)
        self.assertEqual(["OBJ-1", "REQ-1", "Q-1"], [row["id"] for row in result["records"]])
        rows = {row["id"]: row for row in result["records"]}
        self.assertEqual([{"id": "REQ-1", "via": "refs"}, {"id": "Q-1", "via": "basis"}], rows["OBJ-1"]["incoming"])
        self.assertEqual([("OBJ-1", "basis"), ("REQ-1", "because"), ("REQ-1", "refs"), ("Q-9", "supersedes")],
                         [(e["id"], e["via"]) for e in rows["Q-1"]["outgoing"]])
        self.assertEqual([{"from": "Q-1", "to": "Q-9", "via": "supersedes"}], result["dangling"])
        self.assertEqual(result, json.loads(self.wf("trace", "--json", "index")))
        self.assertEqual(result, trace.index(self.repo))
        text = self.wf("trace", "index")
        self.assertIn("  -> Q-9 [supersedes] DANGLING", text)
        self.assertIn("Edges: 5; dangling: 1", text)
        refs = self.wf("trace", "refs", "REQ-1")
        self.assertIn("  -> OBJ-1 [refs]", refs)
        self.assertIn("  <- Q-1 [because]", refs)

    def test_unknown_and_malformed_ids_refused(self):
        self.assertIn("not found", self.wf("trace", "refs", "REQ-5", expect=1))
        self.assertIn("Invalid engineering record ID", self.wf("trace", "refs", "REQ-05", expect=1))

    def test_empty_store(self):
        for path in (self.repo / ".ai-dev-workflow/engineering").glob("*"):
            if path.is_file() and path.name != "store.json":
                path.unlink()
        result = trace.index(self.repo)
        self.assertEqual((0, [], False), (result["edges"], result["records"], result["incomplete"]))


class CheckReferencesTest(WorkflowTestCase):
    def setUp(self):
        super().setUp()
        self.init()
        self.new_task()
        self.to_specification()
        self.write(".ai-dev-workflow/tasks/favorites/spec.md", FILLED_SPEC + "\n- **FR-1:** Saved items sync.\n")
        self.clean = self.wf("check")
        self.clean_task = self.wf("check", "favorites")
        self.clean_json = self.wf("check", "--json")

    def test_no_engineering_directory_or_clean_store_unchanged(self):
        self.assertFalse((self.repo / ".ai-dev-workflow/engineering").exists())
        store = EngineeringStore(self.repo)
        obj = store.create("OBJ", {"statement": "Faster checkout"})
        store.create("REQ", {**REQ, "source": "spec:favorites#FR-1"}, refs=[obj["id"]])
        before = sorted(p.read_bytes() for p in (self.repo / ".ai-dev-workflow/engineering").rglob("*") if p.is_file())
        self.assertEqual(self.clean, self.wf("check"))
        self.assertEqual(self.clean_task, self.wf("check", "favorites"))
        self.assertEqual(self.clean_json, self.wf("check", "--json"))
        after = sorted(p.read_bytes() for p in (self.repo / ".ai-dev-workflow/engineering").rglob("*") if p.is_file())
        self.assertEqual(before, after)

    def test_dangling_ids_citations_and_unreadable_family(self):
        store = EngineeringStore(self.repo)
        store.create("REQ", {**REQ, "source": "spec:favorites#FR-9"}, refs=["OBJ-4"])
        store.create("REQ", {**REQ, "source": "spec:missing-task#FR-1"})
        store.create("CON", {"statement": "Python 3.9", "kind": "technical", "source": "Owner"})
        (self.repo / ".ai-dev-workflow/engineering/constraints.md").write_text("not a record\n", encoding="utf-8")
        for args in ((), ("favorites",)):
            out = self.wf("check", *args, expect=1)
            self.assertIn("engineering: REQ-1 references OBJ-4 (refs), which does not exist.", out)
            self.assertIn("engineering: REQ-1 cites spec:favorites#FR-9, but that spec has no FR-9.", out)
            self.assertIn("engineering: REQ-2 cites spec:missing-task#FR-1, but task 'missing-task' has no spec.md.",
                          out)
            self.assertIn("engineering: CON records cannot be read; reference check incomplete.", out)
        self.assertFalse(json.loads(self.wf("check", "--json", expect=1))["ok"])

    def test_invalid_task_names_and_control_characters_are_not_echoed(self):
        EngineeringStore(self.repo).create("REQ", {**REQ, "source": "spec:bad\x1b[2Jtask#FR-1"})
        out = self.wf("check", expect=1)
        self.assertIn("engineering: REQ-1 has an invalid task name in a spec source citation.", out)
        self.assertNotIn("bad", out)
        self.assertNotIn("\x1b", out)
        self.assertNotIn("has no spec.md", out)
