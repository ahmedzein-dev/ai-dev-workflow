"""Business objectives (OBJ) with typed fields and success metrics."""
from __future__ import annotations

import json

from helpers import WorkflowTestCase
from aidw.core import objectives
from aidw.errors import WorkflowError
from aidw.store.engineering import EngineeringStore

METRIC = {"name": "p95 checkout latency", "unit": "ms", "baseline": 900, "target": 300, "expected": 400,
          "basis": "Owner statement in the kickoff"}


class ObjectivesTest(WorkflowTestCase):
    def create(self, *extra, expect=0):
        return self.wf("objectives", "create", "--statement", "Faster checkout", *extra, expect=expect)

    def test_round_trip_display_and_edit(self):
        record = json.loads(self.create("--stakeholder", "Shoppers", "--stakeholder", "Support",
                                        "--success-metric", json.dumps(METRIC), "--scope-mvp", "Card payments",
                                        "--scope-future", "Wallets", "--failure-impact", "Abandoned carts"))
        fields = record["fields"]
        self.assertEqual(["Shoppers", "Support"], fields["stakeholders"])
        self.assertEqual((["Card payments"], ["Wallets"], "Abandoned carts"),
                         (fields["scope_mvp"], fields["scope_future"], fields["failure_impact"]))
        metric = fields["success_metrics"][0]
        self.assertEqual(900, metric["baseline"])
        self.assertEqual(["measured", "measured_source"], metric["not_recorded"])
        self.assertFalse(metric["incomplete"])
        self.assertEqual([], record["not_recorded"])
        shown = json.loads(self.wf("objectives", "show", record["id"]))
        self.assertEqual(fields, shown["fields"])
        edited = json.loads(self.wf("objectives", "edit", record["id"], "--expect-revision", record["revision"],
                                    "--success-metric", json.dumps({"name": "conversion", "unit": "%"})))
        self.assertTrue(edited["fields"]["success_metrics"][0]["incomplete"])
        self.assertEqual(["Shoppers", "Support"], edited["fields"]["stakeholders"])
        stored = EngineeringStore(self.repo).read(record["id"])["fields"]["success_metrics"]
        self.assertEqual([{"name": "conversion", "unit": "%"}], stored)
        self.assertIn("revision changed", self.wf("objectives", "edit", record["id"], "--revision",
                                                  record["revision"], "--statement", "Other", expect=1))

    def test_absent_facts_and_legacy_records(self):
        record = json.loads(self.create())
        self.assertEqual(list(objectives.FIELDS[1:]), record["not_recorded"])
        store = EngineeringStore(self.repo)
        legacy = store.create("OBJ", {"statement": "Legacy objective"}, body="Notes")
        before = (self.repo / ".ai-dev-workflow/engineering/objectives.md").read_bytes()
        row = json.loads(self.wf("objectives", "show", legacy["id"]))
        self.assertIsNone(row["fields"]["success_metrics"])
        self.assertEqual("Notes", row["body"])
        self.wf("objectives", "list")
        self.assertEqual(before, (self.repo / ".ai-dev-workflow/engineering/objectives.md").read_bytes())

    def test_metric_rules_refuse_without_change(self):
        self.create()
        path = self.repo / ".ai-dev-workflow/engineering/objectives.md"
        before = path.read_bytes()
        cases = (({"name": "latency", "measured": 410}, "measured_source"),
                 ({"name": "latency", "target": 300}, "needs a basis"),
                 ({"name": "latency", "colour": "red"}, "unsupported key; use only"),
                 ({"unit": "ms"}, "needs a name"))
        for metric, rule in cases:
            self.assertIn(rule, self.create("--success-metric", json.dumps(metric), expect=1))
        self.assertIn("JSON object", self.create("--success-metric", "{not json", expect=1))
        self.assertEqual(before, path.read_bytes())
        with self.assertRaisesRegex(WorkflowError, "statement"):
            objectives.write(EngineeringStore(self.repo), {"stakeholders": ["Shoppers"]})

    def test_refs(self):
        req = json.loads(self.wf("requirements", "create", "--statement", "Respond", "--kind", "functional",
                                 "--priority", "high", "--source", "Owner"))
        record = json.loads(self.create("--ref", req["id"]))
        self.assertEqual([req["id"]], record["refs"])
        self.assertIn("does not exist", self.create("--ref", "REQ-7", expect=1))
        kept = json.loads(self.wf("objectives", "edit", record["id"], "--revision", record["revision"],
                                  "--failure-impact", "Lost sales"))
        self.assertEqual([req["id"]], kept["refs"])
        removed = json.loads(self.wf("objectives", "edit", record["id"], "--revision", kept["revision"],
                                     "--unref", req["id"]))
        self.assertEqual([], removed["refs"])

    def test_secret_guard_runs_first_and_values_are_not_echoed(self):
        token = "ghp_" + "A1b2C3d4" * 5
        for metric in ({"name": token, "measured": 3}, {"name": token, "colour": "red"}):
            out = self.create("--success-metric", json.dumps(metric), expect=1)
            self.assertIn("secret", out)
            self.assertNotIn(token, out)
        out = self.create("--success-metric", json.dumps({"name": "Checkout p95", "measured": 3}), expect=1)
        self.assertIn("Success metric 1: a measured value needs a measured_source", out)
        self.assertNotIn("Checkout p95", out)
