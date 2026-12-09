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


class RequirementTargetAndRefsTest(WorkflowTestCase):
    def create(self, *extra):
        return json.loads(self.wf("requirements", "create", "--statement", "Respond promptly", "--kind",
                                  "non-functional", "--priority", "high", "--source", "Owner request", *extra))

    def test_target_rules(self):
        record = self.create("--target", "<= 200 ms", "--target-basis", "Owner statement in the kickoff")
        self.assertEqual(("<= 200 ms", "Owner statement in the kickoff"),
                         (record["fields"]["target"], record["fields"]["target_basis"]))
        for args, rule in ((("--target", "<= 200 ms"), "target-basis"),
                           (("--target", "fast", "--target-basis", "Estimate"), "comparator, a number"),
                           (("--target", "<= ms", "--target-basis", "Estimate"), "comparator, a number")):
            self.assertIn(rule, self.wf("requirements", "create", "--statement", "Respond", "--kind", "non-functional",
                                        "--priority", "high", "--source", "Owner", *args, expect=1))
        self.assertIn("only on a non-functional", self.wf(
            "requirements", "create", "--statement", "Save", "--kind", "functional", "--priority", "high",
            "--source", "Owner", "--target", "<= 2 s", "--target-basis", "Estimate", expect=1))
        before = (self.repo / ".ai-dev-workflow/engineering/requirements.md").read_bytes()
        self.assertIn("only on a non-functional", self.wf(
            "requirements", "edit", record["id"], "--expect-revision", record["revision"], "--kind", "functional",
            expect=1))
        store = EngineeringStore(self.repo)
        with self.assertRaisesRegex(WorkflowError, "derived from the requirement baseline"):
            requirements.write(store, "REQ", {"target_status": "approved"}, record_id=record["id"],
                               revision=record["revision"])
        self.assertEqual(before, (self.repo / ".ai-dev-workflow/engineering/requirements.md").read_bytes())

    def test_refs_add_remove_and_keep(self):
        first = self.create()
        second = self.create("--ref", first["id"])
        self.assertEqual([first["id"]], second["refs"])
        edited = json.loads(self.wf("requirements", "edit", second["id"], "--revision", second["revision"],
                                    "--priority", "low"))
        self.assertEqual([first["id"]], edited["refs"])
        for ref, reason in (("REQ-9", "does not exist"), ("REQ-01", "Invalid engineering record ID")):
            self.assertIn(reason, self.wf("requirements", "edit", second["id"], "--revision", edited["revision"],
                                          "--ref", ref, expect=1))
        self.assertEqual([first["id"]], EngineeringStore(self.repo).read(second["id"])["refs"])
        removed = json.loads(self.wf("requirements", "edit", second["id"], "--expect-revision", edited["revision"],
                                     "--unref", first["id"]))
        self.assertEqual([], removed["refs"])
        stale = self.wf("requirements", "edit", second["id"], "--revision", edited["revision"], "--ref", first["id"],
                        expect=1)
        self.assertIn("revision changed", stale)

    def test_size_guard_on_create_and_shrinking_edit(self):
        long = "measured response budget " * 1200
        first = self.create("--statement", long)
        self.create("--statement", long)
        refused = self.wf("requirements", "create", "--statement", long, "--kind", "functional", "--priority", "high",
                          "--source", "Owner", expect=1)
        self.assertIn("approval review limit", refused)
        self.assertIn("requirements edit <ID> --expect-revision", refused)
        current = EngineeringStore(self.repo).read(first["id"])
        self.wf("requirements", "edit", first["id"], "--expect-revision", current["revision"],
                "--statement", "Respond within 200 ms")

    def test_unitless_target_approved_basis_and_status_option_refused(self):
        def create(*args):
            return self.wf("requirements", "create", "--statement", "Respond", "--kind", "non-functional",
                           "--priority", "high", "--source", "Owner", *args, expect=1)
        self.assertIn("comparator, a number and a unit", create("--target", "<= 200", "--target-basis", "Estimate"))
        self.assertIn("approval comes only from the baseline receipt",
                      create("--target", "<= 200 ms", "--target-basis", "Approved by the owner"))
        self.assertIn("derived from the requirement baseline",
                      create("--target", "<= 200 ms", "--target-basis", "Estimate", "--target-status", "approved"))
        self.assertFalse((self.repo / ".ai-dev-workflow/engineering/requirements.md").exists())
