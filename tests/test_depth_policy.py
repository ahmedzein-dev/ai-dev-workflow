"""Depth requirements add to the hash-bound feature gates."""
from helpers import WorkflowTestCase, FILLED_SPEC
from aidw import api
from aidw.core.depth_policy import problems


class DepthPolicyTest(WorkflowTestCase):
    def setUp(self):
        super().setUp()
        self.init()
        self.new_task()
        self.to_specification()
        self.write(".ai-dev-workflow/tasks/favorites/spec.md", FILLED_SPEC)

    def resolve(self, level):
        current = api.depth_status(repo=self.repo, task="favorites")
        api.update_depth(repo=self.repo, task="favorites", agent="codex", expected=current["revision"],
                         level=level, reason="Reviewed the impact")

    def test_policy_progression_and_unavailable_placeholders(self):
        for level, count in (("L0", 0), ("L1", 3), ("L2", 7), ("L3", 12)):
            self.resolve(level)
            state = self.state()
            self.assertEqual(count, sum(len(problems(self.repo, state, d)) for d in ("spec", "plan")))
        p = self.task / "spec.md"
        p.write_text(FILLED_SPEC + "\n**Relevant questions:** Not applicable — requirements follow directly from the approved correction.\n"
                     "\n**Applicable NFRs:** Unavailable\n", encoding="utf-8")
        missing = "\n".join(problems(self.repo, self.state(), "spec"))
        self.assertNotIn("Relevant questions", missing)
        self.assertIn("Applicable NFRs", missing)

    def test_depth_change_requires_reapproval_and_keeps_normal_gates(self):
        self.resolve("L0")
        self.review_spec()
        self.wf("stage", "favorites", "SPEC_APPROVAL")
        self.wf("approve", "favorites", "spec", "--evidence", "Owner approved exact L0 specification")
        self.resolve("L1")
        self.assertIn("Affected requirements", self.wf("status", "favorites"))
        result = self.wf("preflight", "favorites", expect=1)
        self.assertIn("renew approval", result)
        self.assertIn("The plan has not been approved", result)

    def test_blocks_missing_evidence_at_the_existing_gate(self):
        self.resolve("L2")
        self.review_spec()
        self.assertIn("Failure cases", self.wf("stage", "favorites", "SPEC_APPROVAL", expect=1))
        self.assertEqual("SPECIFICATION", self.state()["stage"])


    def test_placeholder_cannot_satisfy_required_or_conditional_evidence(self):
        self.resolve("L1")
        doc = self.task / "spec.md"
        for placeholder in ("...", "(TBD)", "N.A.", "Not applicable — TBD pending decision"):
            with self.subTest(placeholder=placeholder):
                doc.write_text(FILLED_SPEC + f"\n**Relevant questions:** {placeholder}\n"
                               f"\n**Impact notes:** {placeholder}\n", encoding="utf-8")
                missing = "\n".join(problems(self.repo, self.state(), "spec"))
                self.assertIn("Relevant questions", missing)
                self.assertIn("Impact notes", missing)
