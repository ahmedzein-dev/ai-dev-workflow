"""Typed ADR records: fields, lifecycle, classification, conflicts, eligibility, presentation and the CLI."""
import json
from unittest import mock

from helpers import ELIGIBLE_ADR, WorkflowTestCase, WorkspaceTestCase, eligible_adr
from aidw.core import decisions
from aidw.errors import WorkflowError
from aidw.store.engineering import ROOT, EngineeringStore

MARKER = "Marker-value-7Q"


class DecisionFixtures:
    def setUp(self):
        super().setUp()
        self.repo = self.repo.resolve()
        self.store = EngineeringStore.for_workspace(self.repo)

    def requirement(self, priority=None, statement="Bookings never double-book a slot."):
        fields = {"statement": statement, "kind": "functional", "source": "owner interview"}
        if priority is not None:
            fields["priority"] = priority
        return self.store.create("REQ", fields)

    def draft(self, slug="cache", **fields):
        return decisions.write(self.store, {"slug": slug, "title": "Cache layer", "problem": "Where to cache?",
                                            **fields})

    def approve_fixture_policy(self):
        from aidw.core import generic_approvals as approvals
        decisions.policy_init(self.store)
        review = approvals.prepare(self.repo, decisions.POLICY_SCOPE)
        approvals.confirm(self.repo, review, review.token, evidence="Fixture policy approval")

    def adrs(self):
        return self.store.list_records("ADR")


class DecisionTestCase(DecisionFixtures, WorkflowTestCase):
    """Exercise approval receipt operations and CLI entry points in an actual checkout."""


class DecisionComponentTestCase(DecisionFixtures, WorkspaceTestCase):
    """Exercise the decision core and its real store below workspace discovery."""


class RecordTest(DecisionComponentTestCase):
    def test_create_stores_typed_fields_as_draft(self):
        req = self.requirement("must")
        record = decisions.write(self.store, {
            **ELIGIBLE_ADR, "slug": "cache", "title": "Cache layer", "problem": "Where to cache?",
            "requirements": [req["id"]],
            "criteria": [{"name": "Latency", "weight": 3, "weight_approval": "Owner: latency counts triple"}],
            "numbers": [{"value": 120, "unit": "ms", "source": "load test run 4", "assumptions": "warm cache"}],
        })
        self.assertEqual("ADR-0001", record["id"])
        self.assertEqual("draft", record["fields"]["status"])
        self.assertEqual([req["id"]], record["refs"])
        self.assertEqual([], record["unresolved"][:-1])
        self.assertEqual(["class"], record["unresolved"])
        self.assertTrue((self.repo / ROOT / "decisions/ADR-0001-cache.md").is_file())
        self.assertEqual(record["revision"], self.store.read("ADR-0001")["revision"])

    def test_invalid_writes_are_refused_without_change(self):
        cases = {
            "weight without approval": {"criteria": [{"name": "Latency", "weight": 2}]},
            "number without source": {"numbers": [{"value": MARKER, "unit": "ms", "assumptions": "none"}]},
            "unknown field": {"notes": MARKER},
            "empty text": {"tradeoffs": "  "},
            "missing requirement": {"requirements": ["REQ-9"]},
            "fact without source": {"claims": [{"text": MARKER, "type": "fact"}]},
            "one alternative": {"alternatives": ELIGIBLE_ADR["alternatives"][:1]},
            "engine field": {"listed_at_gate": {"scope": "set:x", "at": "now"}},
            "status field": {"status": "proposed"},
            "approved status": {"status": "approved"},
            "class field": {"class": "delegated"},
            "unknown claim type": {"claims": [{"text": MARKER, "type": "rumour"}]},
            "bad recommendation": {"recommendation": MARKER},
        }
        for name, fields in cases.items():
            with self.subTest(name):
                with self.assertRaises(WorkflowError) as error:
                    self.draft(**fields)
                self.assertNotIn(MARKER, str(error.exception))
                self.assertEqual([], self.adrs())

    def test_only_one_reason_allows_a_single_alternative(self):
        record = self.draft(alternatives=ELIGIBLE_ADR["alternatives"][:1], only_one_reason="Only one vendor exists.")
        self.assertNotIn("alternatives", record["unresolved"])

    def test_edits_are_revision_guarded_and_keep_other_fields(self):
        record = self.draft(tradeoffs="Speed against memory.")
        first = decisions.write(self.store, {"impact": "One module."}, record_id=record["id"],
                                revision=record["revision"])
        with self.assertRaisesRegex(WorkflowError, "reload"):
            decisions.write(self.store, {"impact": "Two modules."}, record_id=record["id"],
                            revision=record["revision"])
        stored = self.store.read(record["id"])["fields"]
        self.assertEqual(("One module.", "Speed against memory."), (stored["impact"], stored["tradeoffs"]))
        self.assertEqual(first["revision"], self.store.read(record["id"])["revision"])
        with self.assertRaisesRegex(WorkflowError, "slug cannot change"):
            decisions.write(self.store, {"slug": "other"}, record_id=record["id"], revision=first["revision"])

    def test_control_and_invisible_characters_are_refused(self):
        for value in ("Esc \x1b[8m hidden", "C1 \x9b2J", "Bidi \u202e txt", "Nul \x00"):
            with self.subTest(value=repr(value)):
                with self.assertRaisesRegex(WorkflowError, "control or invisible"):
                    self.draft(tradeoffs=value)
                with self.assertRaisesRegex(WorkflowError, "control or invisible"):
                    self.draft(recommendation={"choice": "A", "reasons": [value]})
        self.assertEqual([], self.adrs())
        self.assertEqual("Line one\nLine\ttwo", self.draft(tradeoffs="Line one\nLine\ttwo")["fields"]["tradeoffs"])

    def test_credential_looking_value_is_refused(self):
        synthetic = "ghp_" + "Z" * 36
        with self.assertRaises(WorkflowError) as error:
            self.draft(tradeoffs="token " + synthetic)
        self.assertNotIn(synthetic, str(error.exception))
        self.assertEqual([], self.adrs())

    def test_legacy_minimal_adr_reads_with_unresolved_fields(self):
        legacy = self.store.create("ADR", {"slug": "old", "title": "Old", "problem": "Old problem", "notes": "x"})
        shown = decisions.view(legacy)
        self.assertEqual("draft", shown["display_status"])
        self.assertIn("recommendation", shown["unresolved"])
        self.assertIn("alternatives", shown["unresolved"])
        self.assertEqual(["notes"], shown["unknown_fields"])
        with self.assertRaisesRegex(WorkflowError, "Unknown ADR fields"):
            decisions.write(self.store, {"notes": "y"}, record_id=legacy["id"], revision=legacy["revision"])


class LifecycleTest(DecisionComponentTestCase):
    ALLOWED = {
        ("draft", "proposed"), ("draft", "under-discussion"), ("draft", "rejected"), ("draft", "deferred"),
        ("proposed", "under-discussion"), ("proposed", "rejected"), ("proposed", "deferred"),
        ("under-discussion", "proposed"), ("under-discussion", "rejected"), ("under-discussion", "deferred"),
        ("deferred", "proposed"), ("needs-re-evaluation", "proposed"),
    } | {(current, new) for current in ("proposed", "under-discussion", "deferred", "superseded",
                                        "needs-re-evaluation")
         for new in ("needs-re-evaluation", "superseded") if current != new}

    def test_every_transition_follows_the_table(self):
        successor = self.draft(slug="successor")
        for current in decisions.STATUSES:
            for new in decisions.STATUSES:
                with self.subTest(current=current, new=new):
                    record = self.draft(slug=f"t-{current}-{new}")
                    record = self.store.update(record["id"], record["revision"],
                                               {**record["fields"], "status": current})
                    call = lambda: decisions.set_status(  # noqa: E731
                        self.store, record["id"], record["revision"], new, reason="Owner asked",
                        evidence="Owner: do it", superseded_by=successor["id"] if new == "superseded" else None)
                    if (current, new) in self.ALLOWED:
                        result = call()
                        self.assertEqual(new, result["fields"]["status"])
                        self.assertEqual("Owner asked", result["fields"]["status_reason"])
                        if new == "superseded":
                            self.assertEqual(successor["id"], result["fields"]["superseded_by"])
                    else:
                        with self.assertRaises(WorkflowError):
                            call()
                        self.assertEqual(current, self.store.read(record["id"])["fields"]["status"])

    def test_required_words_and_forbidden_targets(self):
        record = self.draft()
        for status, kwargs, message in (
            ("approved", {}, "never recorded"),
            ("rejected", {"reason": "Too costly"}, "evidence"),
            ("deferred", {"evidence": "Owner: later"}, "reason"),
            ("proposed", {"superseded_by": "ADR-0001"}, "only to the superseded"),
        ):
            with self.subTest(status):
                with self.assertRaisesRegex(WorkflowError, message):
                    decisions.set_status(self.store, record["id"], record["revision"], status, **kwargs)
        proposed = decisions.set_status(self.store, record["id"], record["revision"], "proposed")
        for kwargs in ({}, {"superseded_by": "ADR-0042"}, {"superseded_by": record["id"]}):
            with self.assertRaisesRegex(WorkflowError, "another existing ADR"):
                decisions.set_status(self.store, record["id"], proposed["revision"], "superseded", **kwargs)
        with self.assertRaisesRegex(WorkflowError, "reason"):
            decisions.set_status(self.store, record["id"], proposed["revision"], "needs-re-evaluation")
        rejected = decisions.set_status(self.store, record["id"], proposed["revision"], "rejected",
                                        reason="Too costly", evidence="Owner: reject it")
        self.assertEqual("Owner: reject it", rejected["fields"]["status_evidence"])
        with self.assertRaisesRegex(WorkflowError, "cannot move from rejected"):
            decisions.set_status(self.store, record["id"], rejected["revision"], "proposed")

    def test_approved_is_derived_from_receipt_revisions(self):
        record = self.draft()
        receipt = lambda revision: [{"scope": "set:a", "status": "current", "history": [  # noqa: E731
            {"members": [{"target": "decision:" + record["id"], "revision": revision}]}]}]
        self.assertEqual("approved", decisions.view(record, receipt(record["revision"]))["display_status"])
        self.assertEqual("changed since approval", decisions.view(record, receipt("0" * 64))["display_status"])
        self.assertEqual("draft", decisions.view(record, [{"scope": "set:a", "status": "unavailable"}])["display_status"])
        self.assertEqual("draft", self.store.read(record["id"])["fields"]["status"])


class ClassificationPolicyIntegrationTest(DecisionTestCase):
    def test_classification_rules(self):
        current = {"exists": True, "status": "current"}
        plain = self.draft(slug="plain")
        for policy, message in (({}, "missing"), ({"exists": True, "status": "draft"}, "not approved"),
                                ({"exists": True, "status": "stale"}, "edited after approval"),
                                ({"exists": True, "status": "unavailable"}, "cannot be verified")):
            with self.assertRaisesRegex(WorkflowError, message):
                decisions.classify(self.store, plain["id"], plain["revision"], "delegated",
                                   reason="Internal naming only.", policy=policy)
        self.assertNotIn("class", self.store.read(plain["id"])["fields"])
        record = self.draft()
        consequential = decisions.classify(self.store, record["id"], record["revision"], "consequential",
                                           tests=["affects-data", "cost"])
        self.assertEqual({"tests": ["affects-data", "cost"], "reason": ""}, consequential["fields"]["class_reason"])
        with self.assertRaisesRegex(WorkflowError, "cannot be delegated"):
            decisions.classify(self.store, record["id"], consequential["revision"], "delegated",
                               tests=["security"], reason="Small", policy=current)
        with self.assertRaisesRegex(WorkflowError, "tests that apply or a reason"):
            decisions.classify(self.store, record["id"], consequential["revision"], "consequential")
        with self.assertRaisesRegex(WorkflowError, "recorded as meeting a D-023"):
            decisions.classify(self.store, record["id"], consequential["revision"], "delegated",
                               reason="Internal naming only.", policy=current)
        cleared = decisions.classify(self.store, record["id"], consequential["revision"], "consequential",
                                     reason="Owner review pending; no test applies.")
        self.approve_fixture_policy()
        delegated = decisions.classify(self.store, record["id"], cleared["revision"], "delegated",
                                       reason="Internal naming only.", policy=current)
        self.assertEqual("delegated", delegated["fields"]["class"])
        self.assertEqual("draft", delegated["fields"]["status"])


class ClassificationAndConflictTest(DecisionComponentTestCase):
    def test_conflicts_are_append_only_with_engine_revisions(self):
        must = self.requirement("must")
        record = self.draft()
        with self.assertRaisesRegex(WorkflowError, "set by the engine"):
            decisions.write(self.store, {"conflicts": [{"requirement": must["id"], "description": "Slower",
                                                        "recorded_revision": "0" * 64}]},
                            record_id=record["id"], revision=record["revision"])
        with self.assertRaisesRegex(WorkflowError, "missing requirement"):
            decisions.write(self.store, {"conflicts": [{"requirement": "REQ-7", "description": "Slower"}]},
                            record_id=record["id"], revision=record["revision"])
        with self.assertRaisesRegex(WorkflowError, "recorded open first"):
            decisions.write(self.store, {"conflicts": [{"requirement": must["id"], "description": "Slower",
                                                        "status": "resolved", "resolution_kind": "decision-changed",
                                                        "resolution": "Owner: fine"}]},
                            record_id=record["id"], revision=record["revision"])
        added = decisions.write(self.store, {"conflicts": [{"requirement": must["id"], "description": "Slower"}]},
                                record_id=record["id"], revision=record["revision"])
        conflict = added["fields"]["conflicts"][0]
        self.assertEqual(("open", decisions.requirement_revision(self.store.read(must["id"]))),
                         (conflict["status"], conflict["recorded_revision"]))
        with self.assertRaisesRegex(WorkflowError, "cannot be removed"):
            decisions.write(self.store, {"conflicts": []}, record_id=record["id"], revision=added["revision"])
        resolve = {**conflict, "status": "resolved", "resolution_kind": "requirement-changed",
                   "resolution": "The requirement was relaxed."}
        with self.assertRaisesRegex(WorkflowError, "stays open"):
            decisions.write(self.store, {"conflicts": [resolve]}, record_id=record["id"], revision=added["revision"])
        self.assertEqual("open", self.store.read(record["id"])["fields"]["conflicts"][0]["status"])
        self.requirement("should", "An unrelated requirement.")
        with self.assertRaisesRegex(WorkflowError, "stays open"):
            decisions.write(self.store, {"conflicts": [resolve]}, record_id=record["id"], revision=added["revision"])
        req = self.store.read(must["id"])
        self.store.update(must["id"], req["revision"], {**req["fields"], "statement": "Relaxed requirement."})
        resolved = decisions.write(self.store, {"conflicts": [resolve]}, record_id=record["id"],
                                   revision=added["revision"])
        self.assertEqual("resolved", resolved["fields"]["conflicts"][0]["status"])
        reopen = {**resolve, "status": "open"}
        reopen.pop("resolution_kind")
        reopen.pop("resolution")
        with self.assertRaisesRegex(WorkflowError, "cannot be changed or reopened"):
            decisions.write(self.store, {"conflicts": [reopen]}, record_id=record["id"],
                            revision=resolved["revision"])

    def test_decision_changed_resolution_and_missing_requirement(self):
        must = self.requirement("must")
        other = self.requirement("must", "A second requirement.")
        record = self.draft()
        added = decisions.write(self.store, {"conflicts": [
            {"requirement": must["id"], "description": "Slower"},
            {"requirement": other["id"], "description": "Bigger"}]},
            record_id=record["id"], revision=record["revision"])
        first, second = added["fields"]["conflicts"]
        changed = decisions.write(self.store, {"conflicts": [
            {**first, "status": "resolved", "resolution_kind": "decision-changed",
             "resolution": "Owner: use the faster option instead"}, second]},
            record_id=record["id"], revision=added["revision"])
        self.assertNotEqual(added["revision"], changed["revision"])
        text = (self.repo / ROOT / "requirements.md").read_text(encoding="utf-8")
        (self.repo / ROOT / "requirements.md").write_text(text.split("\n\n## REQ-2")[0] + "\n", encoding="utf-8")
        with self.assertRaisesRegex(WorkflowError, "cannot be marked resolved"):
            decisions.write(self.store, {"conflicts": [changed["fields"]["conflicts"][0], {
                **second, "status": "resolved", "resolution_kind": "decision-changed", "resolution": "Owner: ok"}]},
                record_id=record["id"], revision=changed["revision"])
        problems = decisions.eligibility(self.store, [record["id"]])[record["id"]]
        self.assertIn("conflict 2 names missing or unreadable requirement REQ-2", problems)

    def test_must_priority_is_trimmed_and_case_insensitive(self):
        for value, blocks in (("Must", True), (" must ", True), ("MUST", True), ("should", False), ("", False),
                              (None, False)):
            with self.subTest(priority=value):
                self.assertEqual(blocks, decisions.is_must(value))


class EligibilityTest(DecisionTestCase):
    def test_eligible_and_each_blocking_problem(self):
        ok = eligible_adr(self.store, "ok")
        self.assertEqual({ok["id"]: []}, decisions.eligibility(self.store, [ok["id"]]))
        draft = self.draft(slug="draft", **{k: v for k, v in ELIGIBLE_ADR.items()})
        incomplete = eligible_adr(self.store, "incomplete")
        fields = {k: v for k, v in incomplete["fields"].items() if k != "tradeoffs"}
        self.store.update(incomplete["id"], incomplete["revision"], fields)
        weighted = eligible_adr(self.store, "weighted")
        self.store.update(weighted["id"], weighted["revision"],
                          {**weighted["fields"], "criteria": [{"name": MARKER, "weight": 2}]})
        must, should = self.requirement("Must"), self.requirement("should", "Other.")
        conflicted = eligible_adr(self.store, "conflicted",
                                  conflicts=[{"requirement": must["id"], "description": MARKER}])
        soft = eligible_adr(self.store, "soft", conflicts=[{"requirement": should["id"], "description": "Minor"}])
        result = decisions.eligibility(self.store, [draft["id"], incomplete["id"], weighted["id"],
                                                    conflicted["id"], soft["id"], "ADR-0099"])
        self.assertEqual(["not classified consequential", "status is not proposed"], result[draft["id"]])
        self.assertEqual(["missing tradeoffs"], result[incomplete["id"]])
        self.assertEqual(["ADR field criteria has a weight without the owner's weight_approval"],
                         result[weighted["id"]])
        self.assertEqual([f"open conflict 1 with must requirement {must['id']}"], result[conflicted["id"]])
        self.assertEqual([], result[soft["id"]])
        self.assertEqual(["ADR is missing or unreadable"], result["ADR-0099"])
        self.assertNotIn(MARKER, json.dumps(result))
        with self.assertRaises(WorkflowError) as error:
            decisions.require_eligible(self.store, [ok["id"], conflicted["id"], draft["id"]])
        message = str(error.exception)
        self.assertIn("no receipt was published", message)
        self.assertIn(conflicted["id"], message)
        self.assertIn(draft["id"], message)
        self.assertNotIn(ok["id"] + ":", message)
        self.assertNotIn(MARKER, message)
        cleared = decisions.classify(self.store, ok["id"], ok["revision"], "consequential", reason="No test applies.")
        self.approve_fixture_policy()
        delegated = decisions.classify(self.store, ok["id"], cleared["revision"], "delegated", reason="Naming only.",
                                       policy={"exists": True, "status": "current"})
        self.assertEqual(["classified delegated"], decisions.eligibility(self.store, [delegated["id"]])[ok["id"]])


class PresentationTest(DecisionComponentTestCase):
    def render(self, members, delegated=(), counts=None):
        problems = decisions.eligibility(self.store, [m["id"] for m in members])
        requirements = {r["id"]: r for r in self.store.list_records("REQ")}
        return decisions.presentation("set:demo", members, problems, requirements, [], list(delegated), counts)

    def assertBounded(self, text):
        lines = text.splitlines()
        self.assertLessEqual(len(lines), decisions.MAX_LINES)
        self.assertTrue(all(len(line) <= decisions.MAX_WIDTH for line in lines), text)

    def test_five_parts_per_decision_and_delegated_list(self):
        should = self.requirement("should")
        long = "word " * 80
        members = [eligible_adr(self.store, f"d{i}", title=long, problem=long, tradeoffs=long,
                                claims=[{"text": long, "type": "estimate", "source": "guess",
                                         "recommendation_depends": True}],
                                conflicts=[{"requirement": should["id"], "description": "Minor"}])
                   for i in range(3)]
        veto = self.draft(slug="naming")
        text = self.render(members, [veto], decisions.interactions([]))
        self.assertBounded(text)
        for label in ("Recommendation:", "Why:", "Risks and limits:", "Approving: binds SHA-256", "Next:"):
            self.assertEqual(3, text.count(label), label)
        self.assertIn("consider a spike or proof of concept", text)
        self.assertIn(f"open conflict with {should['id']} (not must)", text)
        self.assertIn("Delegated decisions awaiting veto", text)
        self.assertIn(veto["id"], text)
        self.assertIn("measured from receipts", text)

    def test_stored_control_characters_are_neutralised_in_the_summary(self):
        record = eligible_adr(self.store, "esc")
        path = self.repo / ROOT / "decisions/ADR-0001-esc.md"
        path.write_text(path.read_text(encoding="utf-8").replace('"title": "Decision"',
                                                                 '"title": "Esc \\u001b[8m \\u202e"'),
                        encoding="utf-8")
        stored = self.store.read(record["id"])
        self.assertIn("\x1b", stored["fields"]["title"])
        text = self.render([stored])
        self.assertTrue(all(c.isprintable() or c == "\n" for c in text))
        self.assertIn("Esc ?[8m ?", text)

    def test_resolved_conflicts_are_shown(self):
        must = self.requirement("must")
        record = eligible_adr(self.store, "resolved", conflicts=[{"requirement": must["id"], "description": "x"}])
        conflict = record["fields"]["conflicts"][0]
        decisions.write(self.store, {"conflicts": [{**conflict, "status": "resolved",
                                                    "resolution_kind": "decision-changed",
                                                    "resolution": "Owner: accept the slower path"}]},
                        record_id=record["id"], revision=record["revision"])
        text = self.render([self.store.read(record["id"])])
        self.assertIn(f"conflict with {must['id']} resolved (decision-changed)", text)

    def test_many_alternatives_and_many_decisions_stay_on_one_screen(self):
        alternatives = [{"name": f"Option {i} " + "x" * 30, "advantages": "a", "disadvantages": "d" * 20,
                         "cost": "c", "complexity": "c", "risk": "r"} for i in range(20)]
        wide = eligible_adr(self.store, "wide", alternatives=alternatives,
                            recommendation={"choice": "None of them", "reasons": ["r" * 150]})
        text = self.render([wide])
        self.assertBounded(text)
        self.assertIn("more, use --details", text)
        members = [wide] + [eligible_adr(self.store, f"m{i}") for i in range(8)]
        text = self.render(members, [self.draft(slug=f"v{i}") for i in range(6)])
        self.assertBounded(text)
        self.assertIn("more decision(s), use decisions show ID --details", text)
        self.assertIn("2 more, use decisions list", text)

    def test_interaction_counter_labels(self):
        empty = decisions.interactions([])
        self.assertEqual({"confirmed_approvals": 0, "adrs_covered": 0}, empty["total"])
        self.assertEqual(("receipts", "unavailable", "unavailable"),
                         (empty["measured_from"], empty["reviews"], empty["chat_turns"]))
        self.assertIn("not comparable with the F1.7.1 baseline", empty["note"])
        stale = {"scope": "set:a", "status": "stale", "history": [
            {"members": [{"target": "decision:ADR-0001"}, {"target": "decision:ADR-0002"}]},
            {"members": [{"target": "decision:ADR-0001"}]}]}
        result = decisions.interactions([stale, {"scope": "set:b", "status": "unavailable"}], unavailable=1)
        self.assertEqual({"confirmed_approvals": 2, "adrs_covered": 3}, result["total"])
        self.assertEqual("not current", result["scopes"][0]["receipt"])
        self.assertEqual("unavailable", result["scopes"][1]["confirmed_approvals"])
        self.assertEqual(1, result["unreadable_receipts"])


class DelegationPolicyTest(DecisionTestCase):
    def policy(self):
        from aidw.core import generic_approvals as approvals
        return {"exists": (self.repo / decisions.POLICY).is_file(),
                "status": approvals.status(self.repo, decisions.POLICY_SCOPE)["status"]}

    def approve_policy(self):
        from aidw.core import generic_approvals as approvals
        review = approvals.prepare(self.repo, decisions.POLICY_SCOPE)
        approvals.confirm(self.repo, review, review.token, evidence="Owner: the delegation policy is approved")

    def test_delegation_needs_a_current_approved_policy(self):
        record = self.draft()
        with self.assertRaisesRegex(WorkflowError, "missing"):
            decisions.delegate(self.store, record["id"], record["revision"], "Naming only.", self.policy())
        result = decisions.policy_init(self.store)
        self.assertEqual(decisions.POLICY_SCOPE, result["approval_scope"])
        text = (self.repo / decisions.POLICY).read_text(encoding="utf-8")
        for test in decisions.TESTS:
            self.assertIn(f"`{test}`", text)
        with self.assertRaisesRegex(WorkflowError, "already exists"):
            decisions.policy_init(self.store)
        with self.assertRaisesRegex(WorkflowError, "not approved"):
            decisions.delegate(self.store, record["id"], record["revision"], "Naming only.", self.policy())
        self.approve_policy()
        (self.repo / decisions.POLICY).write_text(text + "\n- one more example\n", encoding="utf-8")
        with self.assertRaisesRegex(WorkflowError, "edited after approval"):
            decisions.delegate(self.store, record["id"], record["revision"], "Naming only.", self.policy())
        self.assertEqual(record["revision"], self.store.read(record["id"])["revision"])
        self.approve_policy()
        delegated = decisions.delegate(self.store, record["id"], record["revision"], "Naming only.", self.policy())
        self.assertEqual(("delegated", "draft"), (delegated["fields"]["class"], delegated["fields"]["status"]))
        self.assertNotIn("listed_at_gate", delegated["fields"])

    def test_editing_a_delegated_decision_withdraws_the_delegation(self):
        decisions.policy_init(self.store)
        self.approve_policy()
        record = self.draft()
        decisions.delegate(self.store, record["id"], record["revision"], "Naming only.", self.policy())
        pending = decisions.awaiting_veto(self.store.list_records("ADR"))
        decisions.mark_listed(self.store, pending, "set:next")
        listed = self.store.read(record["id"])
        edited = decisions.write(self.store, {"problem": "Now it changes stored personal data."},
                                 record_id=record["id"], revision=listed["revision"])
        for key in ("class", "class_reason", "listed_at_gate"):
            self.assertNotIn(key, edited["fields"])
        self.assertNotIn("classified delegated", decisions.eligibility(self.store, [record["id"]])[record["id"]])
        self.assertEqual([], decisions.awaiting_veto(self.store.list_records("ADR")))

    def test_delegated_decision_is_listed_once_and_vetoed_by_rejection(self):
        decisions.policy_init(self.store)
        self.approve_policy()
        record = self.draft()
        decisions.delegate(self.store, record["id"], record["revision"], "Naming only.", self.policy())
        pending = decisions.awaiting_veto(self.store.list_records("ADR"))
        self.assertEqual([record["id"]], [r["id"] for r in pending])
        self.assertEqual([record["id"]], decisions.mark_listed(self.store, pending, "set:next"))
        listed = self.store.read(record["id"])
        self.assertEqual("set:next", listed["fields"]["listed_at_gate"]["scope"])
        self.assertEqual([], decisions.awaiting_veto(self.store.list_records("ADR")))
        again = decisions.classify(self.store, record["id"], listed["revision"], "delegated",
                                   reason="Still naming only.", policy=self.policy())
        self.assertNotIn("listed_at_gate", again["fields"])
        listed = self.store.read(record["id"])
        decisions.mark_listed(self.store, decisions.awaiting_veto([listed]), "set:later")
        listed = self.store.read(record["id"])
        vetoed = decisions.set_status(self.store, record["id"], listed["revision"], "rejected",
                                      reason="Owner veto", evidence="Owner: not this name")
        self.assertEqual("rejected", vetoed["fields"]["status"])
        self.assertIn("classified delegated", decisions.eligibility(self.store, [record["id"]])[record["id"]])


class CliTest(DecisionTestCase):
    def present_at_gate(self, *args):
        from aidw.cli import decisions as cli_decisions
        with mock.patch.object(cli_decisions, "sys"), mock.patch("builtins.input", return_value="listed"):
            return self.cli("present", *args, "--at-gate")

    def cli(self, *args, expect=0):
        return self.wf("decisions", *args, expect=expect)

    def create(self, slug="cache"):
        path = self.tmp / f"{slug}.json"
        path.write_text(json.dumps({**ELIGIBLE_ADR, "slug": slug, "title": "Cache layer",
                                    "problem": "Where to cache?"}), encoding="utf-8")
        return json.loads(self.cli("create", "--file", str(path)))

    def make_eligible(self, record):
        record = json.loads(self.cli("classify", record["id"], "--revision", record["revision"], "--class",
                                     "consequential", "--test", "affects-data"))
        return json.loads(self.cli("status", record["id"], "proposed", "--revision", record["revision"]))

    def test_create_edit_show_status_and_list(self):
        record = self.create()
        self.assertEqual("draft", record["fields"]["status"])
        self.assertIn("both as a flag", self.cli("edit", record["id"], "--revision", record["revision"],
                                                 "--file", str(self.tmp / "cache.json"), "--title", "X", expect=1))
        edited = json.loads(self.cli("edit", record["id"], "--revision", record["revision"],
                                     "--impact", "Three modules."))
        self.assertIn("reload", self.cli("edit", record["id"], "--revision", record["revision"],
                                         "--impact", "Stale.", expect=1))
        brief = json.loads(self.cli("show", record["id"]))
        self.assertEqual("2 entries; use --details", brief["fields"]["alternatives"])
        detailed = json.loads(self.cli("show", record["id"], "--details"))
        self.assertEqual(ELIGIBLE_ADR["alternatives"], detailed["fields"]["alternatives"])
        self.assertIn("never recorded", self.cli("status", record["id"], "approved", "--revision",
                                                 edited["revision"], expect=1))
        proposed = self.make_eligible(edited)
        self.assertEqual("proposed", proposed["fields"]["status"])
        self.init()
        self.new_task()
        self.wf("decision", "favorites", "--text", "Use SQLite", "--evidence", "Owner: SQLite is fine")
        listing = json.loads(self.cli("list"))
        self.assertEqual([("ADR-0001", "proposed", "proposed")],
                         [(d["id"], d["status"], d["display_status"]) for d in listing["decisions"]])
        self.assertEqual([("favorites", "recorded (delegated), legacy format", "Use SQLite")],
                         [(d["task"], d["status"], d["text"]) for d in listing["legacy_task_decisions"]])
        self.assertEqual("Use SQLite", self.state()["decisions"][0]["text"])

    def test_review_present_delegation_and_counts(self):
        first, second = (self.make_eligible(self.create(slug)) for slug in ("first", "second"))
        targets = ["--target", "decision:" + first["id"], "--target", "decision:" + second["id"]]
        self.cli("policy", "init")
        self.assertIn("already exists", self.cli("policy", "init", expect=1))
        scope = "single:baseline:" + decisions.POLICY
        review = json.loads(self.wf("engineering-approvals", "review", scope))
        self.assertNotIn("presentation", review)
        self.wf("engineering-approvals", "approve", scope, "--confirm", review["confirmation"],
                "--evidence", "Owner: policy approved")
        naming = json.loads(self.cli("create", "--slug", "naming", "--title", "Helper names",
                                     "--problem", "How to name helpers?"))
        self.cli("delegate", naming["id"], "--revision", naming["revision"], "--reason", "Internal naming only.")
        review = json.loads(self.wf("engineering-approvals", "review", "set:storage", *targets))
        self.assertEqual(["presentation", "scope", "members", "manifest_sha256", "confirmation"], list(review))
        self.assertIn(naming["id"], review["presentation"])
        self.assertEqual(json.loads(self.cli("show", naming["id"]))["fields"].get("listed_at_gate"), None)
        text = self.cli("present", "set:storage", *targets)
        lines = text.rstrip("\n").splitlines()
        self.assertTrue(len(lines) <= 40 and all(len(line) <= 100 for line in lines))
        self.assertIn("Delegated decisions awaiting veto", text)
        self.assertIsNone(json.loads(self.cli("show", naming["id"]))["fields"].get("listed_at_gate"))
        self.cli("present", "set:storage", *targets, "--at-gate", expect=1)
        self.present_at_gate("set:storage", *targets)
        self.assertEqual("set:storage", json.loads(self.cli("show", naming["id"]))["fields"]["listed_at_gate"]["scope"])
        self.assertNotIn("Delegated decisions awaiting veto", self.cli("present", "set:storage", *targets))
        hidden = []
        for index in range(6):
            extra = json.loads(self.cli("create", "--slug", f"extra-{index}", "--title", f"Extra {index}",
                                        "--problem", "Naming?"))
            self.cli("delegate", extra["id"], "--revision", extra["revision"], "--reason", "Naming only.")
            hidden.append(extra["id"])
        shown = json.loads(self.cli("--json", "present", "set:storage", *targets))
        self.assertEqual([], shown["listed_for_veto"])
        self.assertIn("2 more, use decisions list", shown["presentation"])
        self.present_at_gate("set:storage", *targets)
        self.assertEqual(hidden[4:], [row["id"] for row in decisions.awaiting_veto(self.adrs())])
        self.present_at_gate("set:storage", *targets)
        self.assertEqual([], decisions.awaiting_veto(self.adrs()))
        # Listing the delegated decision changed only that ADR, so the reviewed set is still confirmable.
        self.wf("engineering-approvals", "approve", "set:storage", *targets, "--confirm", review["confirmation"],
                "--evidence", "Owner: approve both")
        self.assertEqual(["approved", "approved"] + ["draft"] * 7,
                         [d["display_status"] for d in json.loads(self.cli("list"))["decisions"]])
        self.assertIn("[approved]", self.cli("present", "set:storage"))
        (self.repo / approvals_dir() / ("f" * 64 + ".json")).write_text("{broken", encoding="utf-8")
        counts = json.loads(self.cli("interactions"))
        self.assertEqual({"confirmed_approvals": 1, "adrs_covered": 2}, counts["total"])
        self.assertEqual((1, "unavailable", "receipts"),
                         (counts["unreadable_receipts"], counts["reviews"], counts["measured_from"]))
        self.assertEqual(1, json.loads(self.cli("list"))["unreadable_receipts"])

    def test_interactive_review_prints_summary_then_unchanged_snapshots(self):
        from unittest.mock import patch
        record = self.make_eligible(self.create())
        scope = "single:decision:" + record["id"]
        with patch("aidw.cli.generic_approvals.sys") as terminal, patch("builtins.input", side_effect=EOFError):
            terminal.stdin.isatty.return_value = terminal.stdout.isatty.return_value = True
            output = self.wf("engineering-approvals", "approve", scope, "--interactive", expect=1)
        self.assertLess(output.index("Recommendation:"), output.index("Manifest SHA-256"))
        self.assertIn("A1 operator is unverified.", output)
        self.assertIn(f"decision:{record['id']} | revision {record['revision']}", output)
        self.assertIn("| ## " + record["id"], output)


class BasisTest(DecisionTestCase):
    """F5.3.2 FR-4 and FR-5: an engine-owned basis per named record, derived re-evaluation, `decisions reevaluate`."""

    def edit_req(self, rid, statement):
        from aidw.core import requirements
        current = self.store.read(rid)
        return requirements.write(self.store, "REQ", {"statement": statement}, record_id=rid,
                                  revision=current["revision"])

    def approve(self, record):
        from aidw.core import generic_approvals as approvals
        review = approvals.prepare(self.repo, "single:decision:" + record["id"])
        approvals.confirm(self.repo, review, review.token, evidence="Owner: approved")

    def show(self, rid):
        return json.loads(self.wf("decisions", "show", rid))

    def test_basis_tracks_named_records_and_supplied_engine_fields_are_refused(self):
        """AC-4, EC-17."""
        req1 = self.requirement(statement="One booking per slot.")
        req2 = self.requirement(statement="Bookings are visible to staff.")
        con = self.store.create("CON", {"statement": "Use the existing database.", "kind": "technical"})
        record = self.draft(requirements=[req1["id"], con["id"]])
        basis = record["fields"]["basis"]
        self.assertEqual({req1["id"]: decisions.content_digest(self.store.read(req1["id"])),
                          con["id"]: decisions.content_digest(self.store.read(con["id"]))}, basis)
        edited = decisions.write(self.store, {"requirements": [req1["id"], req2["id"]]}, record_id=record["id"],
                                 revision=record["revision"])
        self.assertEqual({req1["id"]: basis[req1["id"]],
                          req2["id"]: decisions.content_digest(self.store.read(req2["id"]))}, edited["fields"]["basis"])
        for field in ("basis", "reevaluations"):
            with self.subTest(field):
                before = self.store.read(record["id"])
                with self.assertRaisesRegex(WorkflowError, "engine-owned"):
                    decisions.write(self.store, {field: {}}, record_id=record["id"], revision=edited["revision"])
                with self.assertRaisesRegex(WorkflowError, "engine-owned"):
                    self.draft(slug="other-" + field, **{field: []})
                self.assertEqual(before, self.store.read(record["id"]))
        self.assertEqual(1, len(self.adrs()))

    def test_only_a_named_record_change_needs_re_evaluation(self):
        """AC-4, EC-8, EC-9, EC-16."""
        req1 = self.requirement(statement="One booking per slot.")
        req2 = self.requirement(statement="Bookings are visible to staff.")
        record = eligible_adr(self.store, "slots", requirements=[req1["id"]])
        self.approve(record)
        self.edit_req(req2["id"], "Bookings are visible to staff and owners.")
        self.assertEqual("approved", self.show(record["id"])["display_status"])
        self.assertEqual({record["id"]: []}, decisions.eligibility(self.store, [record["id"]]))
        self.edit_req(req1["id"], "One booking per slot, also across rooms.")
        shown = self.show(record["id"])
        self.assertEqual("needs re-evaluation", shown["display_status"])
        self.assertEqual([{"id": req1["id"], "state": "changed"}], shown["reevaluation"]["changed"])
        self.assertIn(f"decisions reevaluate {record['id']} --expect-revision {record['revision']}",
                      shown["reevaluation"]["command"])
        self.assertIn("receipt still matches the ADR bytes", shown["reevaluation"]["receipt"])
        listed = json.loads(self.wf("decisions", "list"))["decisions"][0]
        self.assertEqual("needs re-evaluation", listed["display_status"])
        present = self.wf("decisions", "present", "single:decision:" + record["id"])
        self.assertIn("[needs re-evaluation]", present)
        self.assertIn("Basis changed: REQ-1 changed; receipt still matches the ADR bytes", present)
        self.assertIn("    " + record["revision"], present)
        self.assertTrue(all(len(line) <= 100 for line in present.splitlines()))
        status = json.loads(self.wf("engineering-approvals", "status", "single:decision:" + record["id"]))
        self.assertEqual("current", status["status"])
        self.assertEqual("proposed", self.store.read(record["id"])["fields"]["status"])
        self.assertEqual([f"needs re-evaluation: {req1['id']} changed"],
                         decisions.eligibility(self.store, [record["id"]])[record["id"]])
        self.assertIn("needs re-evaluation", self.wf("engineering-approvals", "review", "set:again", "--target",
                                                     "decision:" + record["id"], expect=1))
        out = self.wf("decisions", "reevaluate", record["id"], "--expect-revision", "0" * 64, "--reason", "x",
                      expect=1)
        self.assertIn("reload", out)
        result = json.loads(self.wf("decisions", "reevaluate", record["id"], "--expect-revision",
                                    record["revision"], "--reason", "Rooms do not change the choice."))
        self.assertEqual(decisions.content_digest(self.store.read(req1["id"])), result["fields"]["basis"][req1["id"]])
        entry = result["fields"]["reevaluations"][0]
        self.assertEqual(([req1["id"]], "Rooms do not change the choice."), (entry["changed"], entry["reason"]))
        self.assertEqual("changed since approval", self.show(record["id"])["display_status"])
        self.assertIn("basis is current; nothing to re-evaluate",
                      self.wf("decisions", "reevaluate", record["id"], "--expect-revision", result["revision"],
                              "--reason", "Again.", expect=1))
        self.assertEqual(result["revision"], self.store.read(record["id"])["revision"])
        self.approve(self.store.read(record["id"]))
        self.assertEqual("approved", self.show(record["id"])["display_status"])

    def test_missing_or_unreadable_named_record_needs_re_evaluation_without_failing_reads(self):
        """EC-10."""
        con = self.store.create("CON", {"statement": "Use the existing database.", "kind": "technical"})
        asm = self.store.create("ASM", {"statement": "Staff use one timezone."})
        record = self.draft(requirements=[con["id"], asm["id"]])
        (self.repo / ROOT / "constraints.md").unlink()
        (self.repo / ROOT / "assumptions.md").write_text("not a record\n", encoding="utf-8")
        before = sorted(p.read_bytes() for p in (self.repo / ROOT).rglob("*") if p.is_file())
        shown = self.show(record["id"])
        self.assertEqual("needs re-evaluation", shown["display_status"])
        self.assertEqual([{"id": con["id"], "state": "missing"}, {"id": asm["id"], "state": "unreadable"}],
                         shown["reevaluation"]["changed"])
        self.wf("decisions", "list")
        self.assertEqual(before, sorted(p.read_bytes() for p in (self.repo / ROOT).rglob("*") if p.is_file()))
        with self.assertRaisesRegex(WorkflowError, "missing; .* unreadable"):
            decisions.reevaluate(self.store, record["id"], record["revision"], "Check")

    def test_stored_needs_re_evaluation_reads_the_same_and_rejected_never_does(self):
        req = self.requirement()
        record = eligible_adr(self.store, "slots", requirements=[req["id"]])
        flagged = decisions.set_status(self.store, record["id"], record["revision"], "needs-re-evaluation",
                                       reason="Owner flagged it")
        self.assertEqual("needs re-evaluation", self.show(flagged["id"])["display_status"])
        other = eligible_adr(self.store, "other", requirements=[req["id"]])
        rejected = decisions.set_status(self.store, other["id"], other["revision"], "rejected", reason="No",
                                        evidence="Owner: no")
        self.edit_req(req["id"], "Changed statement.")
        self.assertEqual("rejected", self.show(rejected["id"])["display_status"])

    def test_reevaluation_withdraws_a_delegated_listing(self):
        req = self.requirement()
        record = self.draft(requirements=[req["id"]])
        fields = {**record["fields"], "class": "delegated", "class_reason": {"tests": [], "reason": "Naming."},
                  "listed_at_gate": {"scope": "set:x", "at": "2026-12-09T00:00:00Z"}}
        record = self.store.update(record["id"], record["revision"], fields, refs=record["refs"])
        self.edit_req(req["id"], "Changed statement.")
        result = decisions.reevaluate(self.store, record["id"], record["revision"], "Still naming only.")
        self.assertNotIn("listed_at_gate", result["fields"])
        self.assertEqual("delegated", result["fields"]["class"])


def approvals_dir():
    return ".ai-dev-workflow/engineering/approval-receipts"
