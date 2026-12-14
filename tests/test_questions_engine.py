"""Question selection, contradictions, budget, discovery, requirement mapping and unknowns (Bundle 1)."""
import unittest
import json
from pathlib import Path

from helpers import WorkflowTestCase
from aidw import api
from aidw.core import questions
from aidw.errors import WorkflowError
from aidw.store.engineering import EngineeringStore


GENERIC_TOPICS = len(json.loads((Path(__file__).resolve().parents[1] / (
    "skills/ai-dev-workflow/scripts/aidw/profiles/bundled/generic/profile.json")).read_text())["topics"])


def q(rid, key, impact="medium", gate="SPEC_APPROVAL", status="open", text=None, refs=None, disposition=None):
    fields = {"key": key, "text": text or f"Question about {key}?", "impact": impact, "needed_by": gate,
              "why": "Because it matters", "status": status}
    if disposition:
        fields["disposition"] = disposition
    return {"id": rid, "family": "Q", "refs": refs or [], "fields": fields}


class NextQuestionsTest(unittest.TestCase):
    def test_order_exclusion_and_grouping(self):
        records = [
            q("Q-1", "low-one", "low"), q("Q-2", "high-one", "high", "PLAN_APPROVAL"),
            q("Q-3", "med-one", "medium"), q("Q-4", "answered", "high", status="answered",
                                             disposition={"text": "yes", "source": "owner"}),
            q("Q-5", "answered", "high"),  # open duplicate of an answered key
            q("Q-6", "high-two", "high", "SPEC_APPROVAL"), q("Q-7", "later", "high", "TESTING")]
        result = questions.next_questions(records, {}, stage="SPECIFICATION", depth="L3")
        self.assertEqual("SPEC_APPROVAL", result["next_gate"])
        listed = [row["key"] for group in result["groups"] for row in group["questions"]]
        self.assertEqual(["high-two", "med-one", "low-one"], listed)
        self.assertEqual(["SPEC_APPROVAL"], [g["needed_by"] for g in result["groups"]])
        self.assertEqual(2, result["needed_later"])
        again = questions.next_questions(records, {}, stage="SPECIFICATION", depth="L3")
        self.assertEqual(result, again)

    def test_gate_advances_with_the_task_stage(self):
        records = [q("Q-1", "a", "high", "SPEC_APPROVAL"), q("Q-2", "b", "high", "PLAN_APPROVAL")]
        plan_stage = questions.next_questions(records, {}, stage="PLANNING", depth="L1")
        self.assertEqual("PLAN_APPROVAL", plan_stage["next_gate"])
        self.assertEqual(["a", "b"], sorted(r["key"] for g in plan_stage["groups"] for r in g["questions"]))

    def test_empty_and_closed_ledgers(self):
        self.assertEqual([], questions.next_questions([], {}, stage="SPECIFICATION")["groups"])
        done = [q("Q-1", "x", status="deferred", disposition={"text": "later", "source": "owner"})]
        self.assertEqual([], questions.next_questions(done, {}, stage="SPECIFICATION")["groups"])

    def test_budget_follows_depth_and_never_hides_high_impact(self):
        records = [q("Q-1", "h", "high"), q("Q-2", "m", "medium"), q("Q-3", "l", "low")]

        def shown(level):
            result = questions.next_questions(records, {}, stage="SPECIFICATION", depth=level)
            return [r["key"] for g in result["groups"] for r in g["questions"]], result["hidden_by_budget"]

        self.assertEqual((["h"], 2), shown("L0"))
        self.assertEqual((["h", "m"], 1), shown("L1"))
        self.assertEqual((["h", "m"], 1), shown("L2"))
        self.assertEqual((["h", "m", "l"], 0), shown("L3"))
        full = questions.next_questions(records, {}, stage="SPECIFICATION", depth="L0", show_all=True)
        self.assertEqual(["m", "l"], [r["key"] for r in full["hidden"]])


class LedgerCommandsTest(WorkflowTestCase):
    def setUp(self):
        super().setUp()
        self.init()
        self.store = EngineeringStore(self.repo)

    def ask(self, key, text="What changes?", *extra):
        return json.loads(self.wf("questions", "ask", key, text, "--type", "requirement", "--why", "Scope",
                                  "--impact", "high", "--needed-by", "SPEC_APPROVAL", *extra))

    def test_changed_reference_triggers_reask_and_unexplained_repeat_is_refused(self):
        req = self.store.create("REQ", {"statement": "Keep exports", "kind": "functional", "source": "owner",
                                        "priority": "must"})
        first = self.ask("exports", "Which exports stay?", "--ref", req["id"])
        questions.dispose(self.store, first["id"], first["revision"], "answer", "CSV only", "Owner response")
        records = questions.list_questions(self.store)
        revisions = questions.revisions_for(self.store, records)
        self.assertTrue(questions.check(records, revisions)["clean"])
        with self.assertRaisesRegex(WorkflowError, "already settled"):
            questions.ask(self.store, "exports", "Which exports stay?", "requirement", "Scope", "high",
                          "SPEC_APPROVAL")
        self.store.update(req["id"], req["revision"], {**req["fields"], "statement": "Keep CSV and JSON"},
                          refs=req["refs"], body=req["body"])
        records = questions.list_questions(self.store)
        revisions = questions.revisions_for(self.store, records)
        report = questions.check(records, revisions)
        self.assertEqual([first["id"]], [row["id"] for row in report["reask"]])
        self.assertEqual([req["id"]], report["reask"][0]["changed"])
        pending = questions.next_questions(records, revisions, stage="SPECIFICATION")
        self.assertIn("changed", pending["groups"][0]["questions"][0]["reask"])
        again = questions.ask(self.store, "exports", "Which exports stay?", "requirement", "Scope", "high",
                              "SPEC_APPROVAL", because=req["id"])
        self.assertEqual(req["id"], again["fields"]["because"])
        with self.assertRaisesRegex(WorkflowError, "already settled"):
            questions.ask(self.store, "exports", "Which exports stay?", "requirement", "Scope", "high",
                          "SPEC_APPROVAL", because="REQ-99")

    def test_contradictions_repeats_and_derivable(self):
        a = self.ask("db", "Which database?")
        questions.dispose(self.store, a["id"], a["revision"], "answer", "Postgres", "Owner")
        b = self.store.create("Q", {"key": "db", "text": "Which database now?", "status": "open"})
        records = questions.list_questions(self.store)
        report = questions.check(records, {})
        self.assertEqual([b["id"]], [row["id"] for row in report["repeated"]])
        d1 = self.store.create("Q", {"key": "lang", "text": "Language?", "status": "answered",
                                     "disposition": {"text": "Python", "source": "Owner"}})
        d2 = self.store.create("Q", {"key": "lang", "text": "Language again?", "status": "assumed",
                                     "disposition": {"text": "Go", "source": "Guess"}})
        report = questions.check(questions.list_questions(self.store), {})
        self.assertEqual("lang", report["contradictions"][0]["key"])
        self.assertEqual({d1["id"], d2["id"]}, set(report["contradictions"][0]["records"]))
        derived = self.store.create("Q", {"key": "framework", "text": "Which framework?", "status": "derived",
                                          "disposition": {"text": "Flask", "source": "app.py:1"}})
        self.store.create("Q", {"key": "framework", "text": "Framework please?", "status": "open"})
        report = questions.check(questions.list_questions(self.store), {})
        self.assertEqual(derived["id"], report["derivable"][0]["derived_in"])

    def test_check_and_next_do_not_write(self):
        self.ask("scope")
        before = (self.repo / ".ai-dev-workflow/engineering/questions.jsonl").read_bytes()
        self.wf("questions", "check")
        self.wf("questions", "next")
        self.assertEqual(before, (self.repo / ".ai-dev-workflow/engineering/questions.jsonl").read_bytes())

    def test_legacy_record_without_new_fields_reads_unchanged(self):
        self.store.create("Q", {"key": "legacy", "text": "Legacy question"})
        result = json.loads(self.wf("questions", "next"))
        self.assertEqual(["legacy"], [r["key"] for g in result["groups"] for r in g["questions"]])
        self.assertTrue(json.loads(self.wf("questions", "check"))["clean"])


class DiscoveryTest(WorkflowTestCase):
    def setUp(self):
        super().setUp()
        self.init()
        self.new_task()

    def resolve(self, level):
        current = api.depth_status(repo=self.repo, task="favorites")
        api.update_depth(repo=self.repo, task="favorites", agent="codex", expected=current["revision"],
                         level=level, reason="Reviewed the impact")

    def test_not_applicable_topics_are_left_out_and_only_core_topics_are_recorded(self):
        self.resolve("L2")
        current = api.depth_status(repo=self.repo, task="favorites")
        api.update_depth(repo=self.repo, task="favorites", agent="codex", expected=current["revision"],
                         topics_na=[("verification", "Covered by the parent task"),
                                    ("architecture", "No structural change")])
        listed = json.loads(self.wf("questions", "discover", "--task", "favorites"))["proposals"]
        keys = [p["key"] for p in listed]
        self.assertNotIn("verification", keys)
        self.assertNotIn("architecture", keys)
        self.assertTrue(any(not p["core"] for p in listed))
        result = json.loads(self.wf("questions", "discover", "--task", "favorites", "--record"))
        recorded = {r["fields"]["key"] for r in EngineeringStore(self.repo).list_records("Q")}
        self.assertEqual({p["key"] for p in result["proposals"] if p["core"]}, recorded)
        self.assertTrue(all(p["core"] is False for p in result["proposals"] if p["key"] not in recorded))

    def test_requires_depth_and_scales_with_it(self):
        self.assertIn("Resolve the task depth", self.wf("questions", "discover", "--task", "favorites", expect=1))
        self.resolve("L0")
        self.assertEqual([], json.loads(self.wf("questions", "discover", "--task", "favorites"))["proposals"])
        self.resolve("L1")
        l1 = json.loads(self.wf("questions", "discover", "--task", "favorites"))
        self.assertEqual(["behavior", "impact", "purpose", "verification"], [p["key"] for p in l1["proposals"]])
        self.assertIn("generic", l1["profiles"])
        self.resolve("L2")
        l2 = json.loads(self.wf("questions", "discover", "--task", "favorites"))
        self.assertEqual(GENERIC_TOPICS, len(l2["proposals"]))

    def test_record_creates_questions_and_omits_asked_topics(self):
        self.resolve("L2")
        self.wf("questions", "ask", "purpose", "Why?", "--type", "requirement", "--why", "Scope",
                "--impact", "high", "--needed-by", "SPEC_APPROVAL")
        result = json.loads(self.wf("questions", "discover", "--task", "favorites", "--record"))
        self.assertNotIn("purpose", [p["key"] for p in result["proposals"]])
        core = [p for p in result["proposals"] if p["core"]]
        self.assertEqual(len(core), len(result["recorded"]))
        self.assertLess(len(result["recorded"]), GENERIC_TOPICS - 1)
        again = json.loads(self.wf("questions", "discover", "--task", "favorites"))
        self.assertEqual([], [p for p in again["proposals"] if p["core"]])
        self.assertTrue(again["proposals"] and not any(p["core"] for p in again["proposals"]))

    def test_requirements_map_reports_mapped_and_unmapped(self):
        self.write(".ai-dev-workflow/tasks/favorites/spec.md",
                   "- **FR-1:** First\n- **FR-2:** Second\n- **FR-10:** Tenth\n")
        EngineeringStore(self.repo).create("REQ", {"statement": "First", "kind": "functional",
                                                  "source": "spec:favorites#FR-1", "priority": "must"})
        EngineeringStore(self.repo).create("REQ", {"statement": "Tenth", "kind": "functional",
                                                  "source": "spec:favorites#FR-10", "priority": "must"})
        result = json.loads(self.wf("requirements", "map", "--task", "favorites"))
        self.assertEqual({"FR-1": ["REQ-1"], "FR-10": ["REQ-2"]}, result["mapped"])
        self.assertEqual(["FR-2"], result["unmapped"])


class UnknownProtocolTest(WorkflowTestCase):
    def setUp(self):
        super().setUp()
        self.init()
        self.store = EngineeringStore(self.repo)
        self.item = json.loads(self.wf("questions", "ask", "palette", "Which brand palette applies?",
                                       "--type", "constraint", "--why", "Colors affect accessibility checks",
                                       "--impact", "high", "--needed-by", "PLAN_APPROVAL"))

    def test_message_is_complete_and_question_stays_open(self):
        out = self.wf("questions", "unknown", self.item["id"], "--owner", "designer",
                      "--option", "Use the web palette=Fast, but the app may look different",
                      "--option", "Ask for the app palette=One day delay, consistent result",
                      "--recommendation", "Ask for the app palette", "--revision", self.item["revision"])
        for part in ("To: designer", "Context:", "Missing: Which brand palette applies?", "Why it matters:",
                     "Options:", "effect: One day delay", "Recommendation: Ask for the app palette"):
            self.assertIn(part, out)
        record = self.store.read(self.item["id"])
        self.assertEqual("open", record["fields"]["status"])
        self.assertEqual("designer", record["fields"]["unknown"]["owner"])

    def test_refusals_change_nothing(self):
        for args in (("--owner", "designer", "--option", "x", "--recommendation", "y"),
                     ("--owner", "designer", "--option", "a=b", "--recommendation", " ")):
            self.wf("questions", "unknown", self.item["id"], *args, "--revision", self.item["revision"], expect=1)
        with self.assertRaises(SystemExit):
            self.wf("questions", "unknown", self.item["id"], "--owner", "wizard", "--option", "a=b",
                    "--recommendation", "y", "--revision", self.item["revision"])
        self.assertNotIn("unknown", self.store.read(self.item["id"])["fields"])
        closed = questions.dispose(self.store, self.item["id"], self.item["revision"], "defer", "later", "Owner")
        with self.assertRaisesRegex(WorkflowError, "open question"):
            questions.unknown(self.store, self.item["id"], closed["revision"], "designer", [("a", "b")], "go")


class ReviewRegressionTest(WorkflowTestCase):
    """Defects found in independent review, plus coverage of the command line paths."""

    def setUp(self):
        super().setUp()
        self.init()
        self.new_task()
        self.store = EngineeringStore(self.repo)

    def test_sanctioned_reask_cycle_ends_clean(self):
        req = self.store.create("REQ", {"statement": "Keep exports", "kind": "functional", "source": "owner",
                                        "priority": "must"})
        first = json.loads(self.wf("questions", "ask", "exports", "Which exports stay?", "--type", "requirement",
                                   "--why", "Scope", "--impact", "high", "--needed-by", "SPEC_APPROVAL",
                                   "--ref", req["id"]))
        done = json.loads(self.wf("questions", "answer", first["id"], "CSV only", "--source", "Owner",
                                  "--revision", first["revision"]))
        self.assertEqual([req["id"]], list(done["fields"]["disposition"]["basis"]))
        self.store.update(req["id"], req["revision"], {**req["fields"], "statement": "Keep CSV and JSON"},
                          refs=req["refs"], body=req["body"])
        self.assertFalse(json.loads(self.wf("questions", "check"))["clean"])
        second = json.loads(self.wf("questions", "ask", "exports", "Which exports stay?", "--type", "requirement",
                                    "--why", "Scope", "--impact", "high", "--needed-by", "SPEC_APPROVAL",
                                    "--ref", req["id"], "--because", req["id"]))
        self.wf("questions", "answer", second["id"], "CSV and JSON", "--source", "Owner",
                "--revision", second["revision"])
        report = json.loads(self.wf("questions", "check"))
        self.assertTrue(report["clean"], report)
        self.assertEqual([], json.loads(self.wf("questions", "next"))["groups"])

    def test_unexplained_repeat_is_refused_on_the_command_line(self):
        first = json.loads(self.wf("questions", "ask", "scope", "What changes?", "--type", "requirement",
                                   "--why", "Scope", "--impact", "high", "--needed-by", "SPEC_APPROVAL"))
        self.wf("questions", "defer", first["id"], "Later", "--source", "Owner", "--revision", first["revision"])
        out = self.wf("questions", "ask", "scope", "What changes?", "--type", "requirement", "--why", "Scope",
                      "--impact", "high", "--needed-by", "SPEC_APPROVAL", expect=1)
        self.assertIn("already settled", out)
        # A deferred question does not appear again, so the task proceeds without it.
        self.assertEqual([], json.loads(self.wf("questions", "next"))["groups"])

    def test_requirements_map_refuses_a_path_like_task(self):
        out = self.wf("requirements", "map", "--task", "../../..", expect=1)
        self.assertIn("Task names", out)
        self.wf("questions", "next", "--task", "../x", expect=1)

    def test_discover_skips_topics_whose_text_is_already_settled(self):
        current = api.depth_status(repo=self.repo, task="favorites")
        api.update_depth(repo=self.repo, task="favorites", agent="codex", expected=current["revision"],
                         level="L2", reason="Reviewed the impact")
        done = self.store.create("Q", {"key": "other-key", "text": "Which focused check demonstrates the requested outcome?",
                                       "status": "answered", "disposition": {"text": "unit", "source": "Owner"}})
        result = json.loads(self.wf("questions", "discover", "--task", "favorites", "--record"))
        self.assertNotIn("verification", [p["key"] for p in result["proposals"]])
        self.assertEqual(len([p for p in result["proposals"] if p["core"]]), len(result["recorded"]), done["id"])
        self.assertLess(len(result["recorded"]), GENERIC_TOPICS - 1)

    def test_discover_is_read_only_without_record_and_skips_derived(self):
        current = api.depth_status(repo=self.repo, task="favorites")
        api.update_depth(repo=self.repo, task="favorites", agent="codex", expected=current["revision"],
                         level="L1", reason="Reviewed the impact")
        self.store.create("Q", {"key": "purpose", "text": "Why?", "status": "derived",
                                "disposition": {"text": "Favorites", "source": "app.py:1"}})
        before = sorted(p.name for p in (self.repo / ".ai-dev-workflow/engineering").iterdir())
        raw = (self.repo / ".ai-dev-workflow/engineering/questions.jsonl").read_bytes()
        result = json.loads(self.wf("questions", "discover", "--task", "favorites"))
        self.assertNotIn("purpose", [p["key"] for p in result["proposals"]])
        self.assertEqual(before, sorted(p.name for p in (self.repo / ".ai-dev-workflow/engineering").iterdir()))
        self.assertEqual(raw, (self.repo / ".ai-dev-workflow/engineering/questions.jsonl").read_bytes())
        self.assertEqual([], json.loads(self.wf("questions", "next"))["groups"])

    def test_discover_falls_back_to_generic_when_the_selection_is_invalid(self):
        current = api.depth_status(repo=self.repo, task="favorites")
        api.update_depth(repo=self.repo, task="favorites", agent="codex", expected=current["revision"],
                         level="L1", reason="Reviewed the impact")
        path = self.repo / ".ai-dev-workflow" / "config.json"
        config = json.loads(path.read_text(encoding="utf-8"))
        config["engineering_profiles"] = [{"id": "missing", "digest": "0" * 64, "origin": "shipped"}]
        path.write_text(json.dumps(config), encoding="utf-8")
        result = json.loads(self.wf("questions", "discover", "--task", "favorites"))
        self.assertEqual(["generic"], result["profiles"])
        self.assertTrue(result["fallback"])

    def test_next_with_a_task_applies_the_budget_and_notes_missing_depth(self):
        for key, impact in (("a", "high"), ("b", "low")):
            self.wf("questions", "ask", key, f"Question {key}?", "--type", "requirement", "--why", "Scope",
                    "--impact", impact, "--needed-by", "SPEC_APPROVAL")
        result = json.loads(self.wf("questions", "next", "--task", "favorites"))
        self.assertIn("unresolved", result["note"])
        self.assertEqual(["a"], [r["key"] for g in result["groups"] for r in g["questions"]])
        self.assertEqual(1, result["hidden_by_budget"])
        self.assertEqual(["b"], [r["key"] for r in json.loads(
            self.wf("questions", "next", "--task", "favorites", "--all"))["hidden"]])

    def test_unknown_on_legacy_record_has_no_literal_none_and_json_is_parseable(self):
        legacy = self.store.create("Q", {"key": "legacy", "text": "Which colors?"})
        out = self.wf("questions", "unknown", legacy["id"], "--owner", "designer", "--option", "a=b",
                      "--recommendation", "a", "--revision", legacy["revision"])
        self.assertNotIn("None", out)
        again = self.store.read(legacy["id"])
        parsed = json.loads(self.wf("questions", "--json", "unknown", legacy["id"], "--owner", "qa",
                                    "--option", "a=b", "--recommendation", "a", "--revision", again["revision"]))
        self.assertEqual("qa", parsed["record"]["fields"]["unknown"]["owner"])
        self.assertNotIn("None", parsed["message"])

    def test_unknown_on_a_closed_question_is_refused_on_the_command_line(self):
        item = json.loads(self.wf("questions", "ask", "scope", "What changes?", "--type", "requirement",
                                  "--why", "Scope", "--impact", "high", "--needed-by", "SPEC_APPROVAL"))
        closed = json.loads(self.wf("questions", "defer", item["id"], "Later", "--source", "Owner",
                                    "--revision", item["revision"]))
        out = self.wf("questions", "unknown", item["id"], "--owner", "qa", "--option", "a=b", "--recommendation",
                      "a", "--revision", closed["revision"], expect=1)
        self.assertIn("open question", out)


    def test_reask_keeps_all_dependencies_and_supersedes_by_record(self):
        one = self.store.create("REQ", {"statement": "A", "kind": "functional", "source": "owner", "priority": "must"})
        two = self.store.create("REQ", {"statement": "B", "kind": "functional", "source": "owner", "priority": "must"})
        first = json.loads(self.wf("questions", "ask", "exports", "Which exports stay?", "--type", "requirement",
                                   "--why", "Scope", "--impact", "high", "--needed-by", "SPEC_APPROVAL",
                                   "--ref", one["id"], "--ref", two["id"]))
        self.wf("questions", "answer", first["id"], "CSV", "--source", "Owner", "--revision", first["revision"])
        one = self.store.read(one["id"])
        one2 = self.store.update(one["id"], one["revision"], {**one["fields"], "statement": "A2"},
                                 refs=one["refs"], body=one["body"])
        # Different key, same text, no --ref: the new record must still depend on both records.
        second = json.loads(self.wf("questions", "ask", "export-formats", "Which exports stay?", "--type",
                                    "requirement", "--why", "Scope", "--impact", "high", "--needed-by",
                                    "SPEC_APPROVAL", "--because", one["id"]))
        self.assertEqual({one["id"], two["id"]}, set(second["refs"]))
        self.assertEqual([first["id"]], second["fields"]["supersedes"])
        self.wf("questions", "answer", second["id"], "CSV and JSON", "--source", "Owner",
                "--revision", second["revision"])
        self.assertTrue(json.loads(self.wf("questions", "check"))["clean"])
        two = self.store.read(two["id"])
        self.store.update(two["id"], two["revision"], {**two["fields"], "statement": "B2"},
                          refs=two["refs"], body=two["body"])
        one2 = self.store.read(one["id"])
        self.store.update(one["id"], one2["revision"], {**one2["fields"], "statement": "A3"},
                          refs=one2["refs"], body=one2["body"])
        report = json.loads(self.wf("questions", "check"))
        self.assertEqual([second["id"]], [row["id"] for row in report["reask"]])
        self.assertEqual({one["id"], two["id"]}, set(report["reask"][0]["changed"]))

    def test_editing_one_record_does_not_flag_questions_that_depend_on_another(self):
        one = self.store.create("REQ", {"statement": "A", "kind": "functional", "source": "owner", "priority": "must"})
        two = self.store.create("REQ", {"statement": "B", "kind": "functional", "source": "owner", "priority": "must"})
        first = json.loads(self.wf("questions", "ask", "exports", "Which exports stay?", "--type", "requirement",
                                   "--why", "Scope", "--impact", "high", "--needed-by", "SPEC_APPROVAL",
                                   "--ref", one["id"]))
        self.wf("questions", "answer", first["id"], "CSV", "--source", "Owner", "--revision", first["revision"])
        two = self.store.read(two["id"])
        self.store.update(two["id"], two["revision"], {**two["fields"], "statement": "B2"},
                          refs=two["refs"], body=two["body"])
        self.assertTrue(json.loads(self.wf("questions", "check"))["clean"])

    def test_a_changed_diagram_source_triggers_a_reask(self):
        dgm = self.store.create("DGM", {"title": "Flow", "type": "flowchart", "slug": "flow"}, diagram="flowchart LR\n  A --> B")
        first = json.loads(self.wf("questions", "ask", "flow", "Is the flow right?", "--type", "requirement",
                                   "--why", "Scope", "--impact", "high", "--needed-by", "SPEC_APPROVAL",
                                   "--ref", dgm["id"]))
        self.wf("questions", "answer", first["id"], "Yes", "--source", "Owner", "--revision", first["revision"])
        self.assertTrue(json.loads(self.wf("questions", "check"))["clean"])
        dgm = self.store.read(dgm["id"])
        self.store.update(dgm["id"], dgm["revision"], dgm["fields"], refs=dgm["refs"], body=dgm["body"],
                          diagram="flowchart LR\n  A --> C")
        self.assertEqual([dgm["id"]], json.loads(self.wf("questions", "check"))["reask"][0]["changed"])
