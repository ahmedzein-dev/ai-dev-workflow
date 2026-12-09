"""Topic applicability records, the topics report, the UI-work advisory and legacy metadata."""
import json
from pathlib import Path

from helpers import FILLED_SPEC, WorkflowTestCase
from aidw import api
from aidw.core import topics
from aidw.errors import WorkflowError
from aidw.records import depth

DESIGN = list(topics.DESIGN_TOPICS)
GENERIC = Path(__file__).resolve().parents[1] / "skills/ai-dev-workflow/scripts/aidw/profiles/bundled/generic/profile.json"


class TopicsTestCase(WorkflowTestCase):
    def setUp(self):
        super().setUp()
        self.init()
        self.new_task()

    def profile(self, ident, applicability=(), topic_ids=(), **extra):
        data = json.loads(GENERIC.read_bytes())
        data.update(id=ident, applicability=list(applicability), guides=[], **extra)
        data["topics"] = {t: {"question": f"Question about {t}?", "reason": f"Reason for {t}."} for t in topic_ids}
        self.write(f".ai-dev-workflow/profiles/{ident}/profile.json", json.dumps(data))

    def confirm(self, *ids):
        view = api.inspect_profile_selection(repo=self.repo, ids=list(ids))
        api.confirm_profile_selection(repo=self.repo, ids=list(ids), confirmation=view["confirmation"], agent="codex")

    def revision(self):
        return api.depth_status(repo=self.repo, task="favorites")["revision"]

    def update(self, **changes):
        return api.update_depth(repo=self.repo, task="favorites", agent="codex", expected=self.revision(), **changes)

    def report(self):
        return json.loads(self.wf("topics", "favorites", "--json"))

    def disposition(self, topic):
        return next(row for row in self.report()["topics"] if row["id"] == topic)

    def ui_task(self):
        self.profile("frontend", [{"kind": "path", "value": "web/*"}], DESIGN + ["state"])
        self.confirm("frontend")


class ApplicabilityRecordTest(TopicsTestCase):
    def test_not_applicable_requires_reason_and_is_stored_in_depth_metadata(self):
        self.update(topics_na=[("accessibility", "Internal batch tool with no screens")])
        self.assertEqual({"accessibility": "Internal batch tool with no screens"}, self.state()["depth"]["topics_na"])
        self.assertIn("accessibility", self.wf("topics", "favorites", expect=0))
        self.update(topics=["state"])
        self.assertEqual(["state"], self.state()["depth"]["topics"])
        self.assertIn("topics_na", self.state()["depth"])

    def test_cli_records_reason_and_report_shows_it(self):
        self.wf("depth", "favorites", "--topic-na", "purpose=Fixed by the owner", "--expect-revision", self.revision())
        self.assertIn("purpose [not applicable - Fixed by the owner]", self.wf("topics", "favorites"))

    def test_refusals_record_nothing(self):
        before = self.state()
        for bad in (("accessibility", ""), ("accessibility", "  "), ("accessibility", "x" * 241),
                    ("accessibility", "token " + "pass" + "word=" + "hunter2hunter2"), ("accessibility", "bad\nline"),
                    ("Not An Id", "Reason"), ("", "Reason")):
            with self.subTest(bad=bad), self.assertRaises(WorkflowError):
                self.update(topics_na=[bad])
            self.assertEqual(before, self.state())
        self.wf("depth", "favorites", "--topic-na", "accessibility", "--expect-revision", self.revision(), expect=1)
        self.assertEqual(before, self.state())

    def test_a_topic_is_never_both_and_the_latest_disposition_wins(self):
        self.update(topics=["state"])
        before = self.state()
        with self.assertRaisesRegex(WorkflowError, "both applicable and not applicable"):
            self.update(topics=["accessibility", "perf"], topics_na=[("perf", "Not relevant here")])
        self.assertEqual(before, self.state())
        # Not applicable replaces an earlier applied record.
        self.update(topics_na=[("state", "Changed my mind")])
        depth_state = self.state()["depth"]
        self.assertNotIn("state", depth_state.get("topics", []))
        self.assertEqual("Changed my mind", depth_state["topics_na"]["state"])
        # Applied replaces an earlier not-applicable record, and the field is dropped when empty.
        self.update(topics=["state"])
        depth_state = self.state()["depth"]
        self.assertIn("state", depth_state["topics"])
        self.assertNotIn("topics_na", depth_state)
        self.assertTrue(depth.valid_metadata(depth_state))

    def test_metadata_validator(self):
        base = {"observations": []}
        self.assertTrue(depth.valid_metadata(base))
        self.assertTrue(depth.valid_metadata({**base, "topics": ["a"], "topics_na": {"b": "Reason"}}))
        for bad in ([], {"b": ""}, {"B": "Reason"}, {"b": 3}, {"a": "Reason"}, {str(i): "r" for i in range(65)}):
            self.assertFalse(depth.valid_metadata({**base, "topics": ["a"], "topics_na": bad}), bad)

    def test_dispositions_do_not_change_depth_rules(self):
        self.update(topics_na=[("accessibility", "No screens")])
        self.assertEqual("L2", self.update(level="L2", reason="Reviewed impact")["resolved"])


class UiAdvisoryTest(TopicsTestCase):
    def advisories(self, text):
        return [line for line in text.splitlines() if "design topic" in line]

    def test_unrecorded_design_topics_are_advisory_in_topics_status_and_spec_check(self):
        self.ui_task()
        report = self.report()
        self.assertTrue(report["ui_work"]["active"])
        self.assertEqual(5, len(report["advisories"]))
        self.assertEqual("applied", self.disposition("accessibility")["default"])
        self.assertEqual("unrecorded", self.disposition("state")["disposition"])
        self.assertNotIn("default", self.disposition("state"))
        self.assertEqual(5, len(self.advisories(self.wf("status", "favorites"))))
        self.to_specification()
        self.write(".ai-dev-workflow/tasks/favorites/spec.md", FILLED_SPEC)
        check = json.loads(self.wf("spec-check", "favorites", "--json", expect=None))
        self.assertEqual(5, len([a for a in check["advisory"] if a["rule"] == "T-design"]))
        self.assertIn("'accessibility'", " ".join(a["message"] for a in check["advisory"]))

    def test_recording_applied_or_not_applicable_clears_without_any_gate(self):
        self.ui_task()
        self.update(topics=["accessibility", "ui-ux-design", "interaction-states"])
        self.update(topics_na=[("visual-interaction-design", "Reuses the shipped design system unchanged"),
                               ("responsive-behavior", "Fixed-size kiosk display")])
        self.assertEqual([], self.report()["advisories"])
        self.assertEqual("applied", self.disposition("accessibility")["disposition"])
        self.assertEqual("Fixed-size kiosk display", self.disposition("responsive-behavior")["reason_recorded"])
        self.assertEqual([], self.advisories(self.wf("status", "favorites")))
        self.assertEqual("DISCOVERY", self.state()["stage"])

    def test_quick_never_removes_design_topics(self):
        self.ui_task()
        self.assertEqual("L0", self.update(experience="quick", reason="Owner wants a quick pass")["resolved"])
        self.assertEqual(5, len(self.report()["advisories"]))
        self.update(topics_na=[("accessibility", "Voice-only surface")])
        self.assertEqual(4, len(self.report()["advisories"]))

    def test_non_ui_task_has_no_advisory(self):
        report = self.report()
        self.assertFalse(report["ui_work"]["active"])
        self.assertEqual([], report["advisories"])
        self.assertNotIn("design topic", self.wf("status", "favorites"))

    def test_affected_paths_matching_a_ui_profile_make_it_ui_work(self):
        self.profile("frontend", [{"kind": "path", "value": "web/*"}], DESIGN)
        self.assertFalse(self.report()["ui_work"]["active"])
        self.update(affected_paths=["web/page.tsx"])
        report = self.report()
        self.assertTrue(report["ui_work"]["active"])
        self.assertEqual(["frontend"], report["matched_by_paths"])
        self.assertEqual(5, len(report["advisories"]))
        self.assertIn("not confirmed", self.wf("topics", "favorites"))

    def test_design_topic_list_follows_the_profile(self):
        self.profile("frontend", [], ["accessibility"])
        self.confirm("frontend")
        self.assertEqual(1, len(self.report()["advisories"]))


class ReportTest(TopicsTestCase):
    def test_generic_fallback_is_named_and_read_only(self):
        before = (self.task / "state.json").read_bytes()
        report = self.report()
        self.assertEqual(["generic"], [p["id"] for p in report["profiles"]])
        self.assertIn("generic", report["fallback"])
        self.assertTrue({"purpose", "impact", "contracts"} <= {row["id"] for row in report["topics"]})
        self.assertEqual({"unrecorded"}, {row["disposition"] for row in report["topics"]})
        self.wf("topics", "favorites")
        self.assertEqual(before, (self.task / "state.json").read_bytes())

    def test_mixed_components_merge_topics_by_id_with_sources(self):
        self.profile("backend", [], ["contracts", "data-model"])
        self.profile("frontend", [], DESIGN + ["contracts"])
        self.confirm("backend", "frontend")
        report = self.report()
        rows = {row["id"]: row for row in report["topics"]}
        self.assertEqual(["backend", "frontend"], rows["contracts"]["profiles"])
        self.assertEqual(["backend"], rows["data-model"]["profiles"])
        self.assertEqual(["frontend"], rows["accessibility"]["profiles"])
        self.assertEqual(7, len(rows))
        self.assertEqual(["backend", "frontend"], [p["id"] for p in report["profiles"]])
        self.assertIsNone(report["fallback"])

    def test_differing_questions_for_one_id_are_kept(self):
        self.profile("backend", [], ["contracts"])
        data = json.loads((self.repo / ".ai-dev-workflow/profiles/backend/profile.json").read_text())
        data.update(id="frontend")
        data["topics"]["contracts"]["question"] = "Which props change?"
        self.write(".ai-dev-workflow/profiles/frontend/profile.json", json.dumps(data))
        self.confirm("backend", "frontend")
        row = self.disposition("contracts")
        self.assertEqual({"frontend": "Which props change?"}, row["other_questions"])

    def test_modified_profile_falls_back_to_generic_and_names_the_profile(self):
        self.profile("frontend", [], DESIGN)
        self.confirm("frontend")
        path = self.repo / ".ai-dev-workflow/profiles/frontend/profile.json"
        path.write_text(path.read_text() + "\n")
        report = self.report()
        self.assertEqual(["generic"], [p["id"] for p in report["profiles"]])
        self.assertIn("frontend", report["fallback"])
        self.assertIn("modified", report["fallback"])
        path.write_text("not json")
        report = self.report()
        self.assertEqual(["generic"], [p["id"] for p in report["profiles"]])
        self.assertTrue(any(i["id"] == "frontend" for i in report["issues"]))
        self.assertIn("frontend", self.wf("topics", "favorites"))

    def test_topics_recorded_outside_any_profile_are_listed(self):
        self.update(topics=["custom-topic"])
        self.assertEqual(["custom-topic"], self.report()["recorded_outside_profiles"])


class LegacyTest(TopicsTestCase):
    def test_older_depth_metadata_reads_unchanged_and_is_not_rewritten(self):
        self.update(observations=[("bounded", "Observed in app.py")], topics=["purpose"])
        path = self.task / "state.json"
        before = path.read_bytes()
        self.assertNotIn("topics_na", self.state()["depth"])
        self.assertEqual("applied", self.disposition("purpose")["disposition"])
        self.wf("status", "favorites")
        self.wf("depth", "favorites")
        self.assertEqual(before, path.read_bytes())

    def test_task_without_depth_metadata_or_config_is_readable(self):
        path = self.task / "state.json"
        before = path.read_bytes()
        self.assertNotIn("depth", self.state())
        self.assertEqual([], topics.ui_advisories(self.repo, self.state()))
        self.assertEqual(before, path.read_bytes())
