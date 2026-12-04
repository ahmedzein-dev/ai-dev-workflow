import json
from helpers import WorkflowTestCase
from aidw.core import requirements
from aidw.errors import WorkflowError
from aidw.store.engineering import EngineeringStore


class RequirementsRecordTest(WorkflowTestCase):
    def test_round_trip_and_conflicting_edits(self):
        raw = self.wf("requirements", "create", "--statement", "Respond promptly", "--kind", "non-functional",
                      "--priority", "high", "--source", "Owner request", "--verification-refs", "tests/test_api.py")
        original = json.loads(raw)
        store = EngineeringStore(self.repo)
        record = requirements.write(store, "REQ", {"priority": "medium"}, record_id=original["id"],
                                    revision=original["revision"])
        self.assertEqual("Owner request", record["fields"]["source"])
        self.assertEqual("unverified", record["verification_status"])
        with self.assertRaisesRegex(WorkflowError, "source cannot be replaced"):
            requirements.write(store, "REQ", {"source": "Different source"}, record_id=record["id"],
                               revision=record["revision"])
        self.assertEqual("Owner request", store.read(record["id"])["fields"]["source"])
        with self.assertRaisesRegex(WorkflowError, "revision changed"):
            requirements.write(store, "REQ", {"priority": "low"}, record_id=record["id"], revision=original["revision"])

    def test_legacy_absence_is_preserved(self):
        store = EngineeringStore(self.repo)
        old = store.create("REQ", {"statement": "Legacy requirement", "kind": "functional"}, body="Original notes")
        row = requirements.view(store.read(old["id"]))
        self.assertIsNone(row["fields"]["priority"])
        self.assertIsNone(row["fields"]["source"])
        self.assertEqual("Original notes", row["body"])
        self.assertNotIn("priority", store.read(old["id"])["fields"])
