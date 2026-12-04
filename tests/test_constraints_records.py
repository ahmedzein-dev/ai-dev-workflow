import json
from helpers import WorkflowTestCase
from aidw.core import constraints
from aidw.errors import WorkflowError
from aidw.store.engineering import EngineeringStore


class ConstraintsRecordTest(WorkflowTestCase):
    def test_typed_records_preserve_force_and_validation_evidence(self):
        raw = self.wf("constraints", "create", "CON", "--statement", "Stay offline", "--kind", "operational",
                      "--source", "Owner request")
        self.assertEqual("binding", json.loads(raw)["force"])
        store = EngineeringStore(self.repo)
        original = constraints.write(store, "ASM", dict(statement="Traffic remains stable", basis="Current sample",
                                     confidence="low", validation_plan="Measure traffic", review_trigger="Before rollout"))
        refreshed = constraints.write(store, "ASM", {"confidence": "medium"}, record_id=original["id"],
                                      revision=original["revision"])
        self.assertEqual("provisional", refreshed["force"])
        self.assertIsNone(refreshed["fields"]["validation_evidence"])
        self.assertEqual("Measure traffic", refreshed["fields"]["validation_plan"])
        with self.assertRaisesRegex(WorkflowError, "revision changed"):
            constraints.write(store, "ASM", {"confidence": "high"}, record_id=original["id"],
                              revision=original["revision"])

    def test_legacy_confidence_remains_unknown(self):
        store = EngineeringStore(self.repo)
        old = store.create("ASM", {"statement": "Legacy assumption"})
        self.assertIsNone(constraints.view(store.read(old["id"]))["fields"]["confidence"])
        self.assertNotIn("confidence", store.read(old["id"])["fields"])
