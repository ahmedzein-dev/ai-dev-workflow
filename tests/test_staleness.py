"""Decision-aware plan gates and staleness (F5.3.1, F5.3.2): ADR citations in plans, the validity predicate, the
plan approval binding (A0 and A1), dependent plan and spec validity, the staleness report and the amendment delta."""
from __future__ import annotations

import json
from pathlib import Path
from unittest import mock

from helpers import FILLED_PLAN, FILLED_SPEC, MATRIX_ROWS, WorkflowTestCase, eligible_adr
from aidw import api
from aidw.cli import decisions as cli_decisions
from aidw.core import baseline, decisions, staleness
from aidw.core import generic_approvals as approvals
from aidw.core import requirements as requirement_records
from aidw.core.gates import approval_status
from aidw.errors import DecisionsRefused, ReviewChanged, WorkflowError
from aidw.store.engineering import ROOT, EngineeringStore
from aidw.store.state import load_state


def plan_citing(*ids: str, extra: str = "") -> str:
    cited = ", ".join(ids) if ids else "no decision record"
    return FILLED_PLAN.replace("None — single-module change.", f"Follow {cited} for the favorites store.{extra}")


def denied(output: str) -> bool:
    return '"permissionDecision": "deny"' in output


class StalenessCase(WorkflowTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.repo = self.repo.resolve()
        self.init()
        self.store = EngineeringStore(self.repo)

    # -- engineering records ----------------------------------------------------------------------------------
    def req(self, statement: str = "Saving never loses a favorite.", source: str = "owner interview") -> dict:
        return self.store.create("REQ", {"statement": statement, "kind": "functional", "source": source,
                                         "priority": "should"})

    def edit_req(self, rid: str, statement: str) -> dict:
        current = self.store.read(rid)
        return requirement_records.write(self.store, "REQ", {"statement": statement}, record_id=rid,
                                         revision=current["revision"])

    def approve_scope(self, scope: str, targets=()) -> dict:
        review = approvals.prepare(self.repo, scope, list(targets))
        return approvals.confirm(self.repo, review, review.token, evidence="Owner: approved exactly this")

    def approved_adr(self, slug: str = "store", **fields) -> dict:
        record = eligible_adr(self.store, slug, **fields)
        self.approve_scope("single:decision:" + record["id"])
        return self.store.read(record["id"])

    def approve_baseline(self) -> None:
        if (self.repo / baseline.PATH).exists() and baseline.scope_status(self.repo)["status"] != "current":
            self.approve_scope(baseline.SCOPE)

    def policy(self) -> None:
        decisions.policy_init(self.store)
        self.approve_scope(decisions.POLICY_SCOPE)

    def delegated(self, slug: str = "naming", listed: bool = True) -> dict:
        record = decisions.write(self.store, {"slug": slug, "title": "Naming", "problem": "How to name files?"})
        record = decisions.delegate(self.store, record["id"], record["revision"],
                                    "Naming only; no D-023 test applies.", cli_decisions.policy_state(self.repo))
        if listed:
            decisions.mark_listed(self.store, [self.store.read(record["id"])], "set:gate")
        return self.store.read(record["id"])

    # -- task ---------------------------------------------------------------------------------------------------
    def to_plan_approval(self, plan: str) -> None:
        self.new_task()
        self.to_specification()
        self.write(".ai-dev-workflow/tasks/favorites/spec.md", FILLED_SPEC)
        self.review_spec()
        self.wf("stage", "favorites", "SPEC_APPROVAL")
        self.approve_baseline()
        self.wf("approve", "favorites", "spec", "--evidence", "Approve spec v1")
        self.write(".ai-dev-workflow/tasks/favorites/plan.md", plan)
        self.wf("stage", "favorites", "PLAN_APPROVAL")

    def approve_plan(self) -> dict:
        return api.approve(repo=self.repo, task="favorites", document="plan", evidence="Plan approved, go ahead",
                           agent="test-agent")

    def plan_status(self) -> tuple:
        state = load_state(self.repo, "favorites")
        return approval_status(self.repo, state, "plan")

    def records(self) -> dict:
        root = self.repo / ".ai-dev-workflow"
        return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*"))
                if p.is_file() and ".locks" not in p.parts}


class CitationTest(StalenessCase):
    """FR-1, OD-1."""

    def test_canonical_ids_count_once_and_non_canonical_tokens_name_the_canonical_form(self) -> None:
        ids, problems = staleness.citations("ADR-0007 and ADR-0007, decision:ADR-0012; ADR-12345 is canonical too.")
        self.assertEqual(["ADR-0007", "ADR-0012", "ADR-12345"], ids)
        self.assertEqual([], problems)
        for token in ("ADR-7", "ADR-00007", "adr-0007", "ADR 7", "ADR_0007", "ADR0007"):
            with self.subTest(token=token):
                ids, problems = staleness.citations(f"See {token}.")
                self.assertEqual([], ids)
                self.assertEqual(1, len(problems))
                self.assertIn(token, problems[0])
                self.assertIn("ADR-0007", problems[0])
        self.assertIn("no valid record number", staleness.citations("ADR-0000")[1][0])
        self.assertEqual(([], []), staleness.citations("ADR records and the adr folder; READR-1 is not one."))

    def test_plan_without_citation_reads_no_store_or_receipt(self) -> None:
        """EC-1."""
        self.to_plan_approval(FILLED_PLAN)
        with mock.patch.object(staleness, "Context", side_effect=AssertionError("store read")), \
                mock.patch.object(staleness, "scan_receipts", side_effect=AssertionError("receipt read")):
            result = api.plan_check(repo=self.repo, task="favorites")
            self.assertEqual([], result["decisions"])
            self.assertTrue(result["ready"])
            approved = self.approve_plan()
        self.assertEqual([], approved["decisions"])
        self.assertEqual([], self.state()["approvals"]["plan"]["decisions"])
        self.assertNotIn("Cited decisions", self.wf("plan-check", "favorites"))

    def test_non_canonical_token_blocks_plan_approval_entry(self) -> None:
        """EC-2."""
        self.to_plan_approval(FILLED_PLAN)
        self.wf("stage", "favorites", "PLANNING", "--reason", "add a decision")
        self.write(".ai-dev-workflow/tasks/favorites/plan.md", plan_citing("ADR-7"))
        out = self.wf("plan-check", "favorites", expect=1)
        self.assertIn("'ADR-7' looks like an ADR ID but is not canonical; write ADR-0007.", out)
        self.assertIn("ADR-0007", self.wf("stage", "favorites", "PLAN_APPROVAL", expect=1))

    def test_missing_record_and_too_many_citations_are_mandatory(self) -> None:
        """EC-3, EC-4."""
        self.to_plan_approval(FILLED_PLAN)
        self.write(".ai-dev-workflow/tasks/favorites/plan.md", plan_citing("ADR-0042"))
        result = api.plan_check(repo=self.repo, task="favorites")
        self.assertIn("ADR-0042 is cited but has no record.", [p["message"] for p in result["mandatory"]])
        with self.assertRaisesRegex(WorkflowError, "ADR-0042 is cited but has no record"):
            self.approve_plan()
        many = [f"ADR-{n:04d}" for n in range(1, 66)]
        self.write(".ai-dev-workflow/tasks/favorites/plan.md", plan_citing(*many))
        with mock.patch.object(staleness, "Context", side_effect=AssertionError("bounded")):
            result = api.plan_check(repo=self.repo, task="favorites")
        self.assertTrue(any("at most 64 distinct ADRs" in p["message"] for p in result["mandatory"]))
        self.assertFalse(result["ready"])
        with self.assertRaisesRegex(WorkflowError, "at most 64"):
            self.approve_plan()
        self.assertIsNone(self.state()["approvals"].get("plan"))

    def test_cited_ids_are_listed_once_with_status_and_unapproved_ones_are_advisory(self) -> None:
        """FR-1 decisions list; AC-1."""
        approved = self.approved_adr("store")
        draft = decisions.write(self.store, {"slug": "draft", "title": "Draft", "problem": "Open"})
        self.to_plan_approval(plan_citing(approved["id"], draft["id"], approved["id"]))
        result = api.plan_check(repo=self.repo, task="favorites")
        self.assertTrue(result["ready"])
        self.assertEqual([{"id": "ADR-0001", "status": "valid", "reason": "approved and current"},
                          {"id": "ADR-0002", "status": "invalid", "reason": "not approved"}], result["decisions"])
        self.assertIn("ADR-0002 is not approved", " ".join(a["message"] for a in result["advisory"]))
        self.assertIn("Cited decisions: 2", self.wf("plan-check", "favorites"))


class ValidityTest(StalenessCase):
    """FR-2: one reason per invalid state (EC-5, EC-6, EC-11, EC-18)."""

    def reason(self, adr_id: str) -> str:
        return staleness.adr_validity(self.repo, adr_id)["reason"]

    def test_lifecycle_states_are_invalid_with_one_reason(self) -> None:
        successor = self.approved_adr("successor")
        self.assertEqual("approved and current", self.reason(successor["id"]))
        draft = decisions.write(self.store, {"slug": "draft", "title": "Draft", "problem": "Open"})
        self.assertEqual("not approved", self.reason(draft["id"]))
        proposed = eligible_adr(self.store, "proposed")
        self.assertEqual("not approved", self.reason(proposed["id"]))
        legacy = self.store.create("ADR", {"slug": "old", "title": "Old", "problem": "Old problem"})
        self.assertEqual("not approved", self.reason(legacy["id"]))
        rejected = eligible_adr(self.store, "rejected")
        decisions.set_status(self.store, rejected["id"], rejected["revision"], "rejected", reason="No",
                             evidence="Owner: reject it")
        self.assertEqual("status rejected", self.reason(rejected["id"]))
        deferred = eligible_adr(self.store, "deferred")
        decisions.set_status(self.store, deferred["id"], deferred["revision"], "deferred", reason="Later",
                             evidence="Owner: later")
        self.assertEqual("status deferred", self.reason(deferred["id"]))
        superseded = self.approved_adr("superseded")
        decisions.set_status(self.store, superseded["id"], superseded["revision"], "superseded",
                             superseded_by=successor["id"])
        self.assertEqual("status superseded", self.reason(superseded["id"]))
        self.assertEqual("record missing or unreadable", self.reason("ADR-0099"))

    def test_edited_after_approval_and_unreadable_receipt(self) -> None:
        """EC-6, EC-11."""
        record = self.approved_adr("store")
        result = staleness.adr_validity(self.repo, record["id"])
        self.assertEqual(("valid", "single:decision:ADR-0001", 1), (result["status"], result["scope"],
                                                                     result["version"]))
        decisions.write(self.store, {"impact": "Three modules."}, record_id=record["id"],
                        revision=record["revision"])
        self.assertEqual("changed since approval", self.reason(record["id"]))
        other = self.approved_adr("other")
        (self.repo / approvals._relative("single:decision:" + record["id"])).write_text("{broken", encoding="utf-8")
        self.assertEqual("receipt could not be verified", self.reason(other["id"]))
        self.assertEqual("receipt could not be verified", self.reason(record["id"]))

    def test_corrupt_receipt_of_a_known_other_scope_does_not_cover_the_decision(self) -> None:
        record = self.approved_adr("store")
        self.req()
        self.approve_scope(baseline.SCOPE)
        raw = (self.repo / approvals._relative(baseline.SCOPE)).read_text(encoding="utf-8")
        (self.repo / approvals._relative(baseline.SCOPE)).write_text(raw.replace('"version": 1', '"version": 9'),
                                                                     encoding="utf-8")
        self.assertEqual("approved and current", self.reason(record["id"]))

    def test_delegated_decisions(self) -> None:
        """EC-18, OD-5: listed under a current policy is the only valid delegated state."""
        self.policy()
        listed = self.delegated("listed")
        result = staleness.adr_validity(self.repo, listed["id"])
        self.assertEqual(("valid", "delegated"), (result["status"], result["class"]))
        self.assertEqual({"id": listed["id"], "revision": listed["revision"], "class": "delegated"},
                         staleness.binding(result))
        unlisted = self.delegated("unlisted", listed=False)
        self.assertEqual("delegated decision not listed at a gate", self.reason(unlisted["id"]))
        vetoed = self.delegated("vetoed")
        decisions.set_status(self.store, vetoed["id"], vetoed["revision"], "rejected", reason="Veto",
                             evidence="Owner: veto that")
        self.assertEqual("status rejected", self.reason(vetoed["id"]))
        edited = self.delegated("edited")
        decisions.write(self.store, {"impact": "More files."}, record_id=edited["id"], revision=edited["revision"])
        self.assertEqual("not approved", self.reason(edited["id"]))
        policy = self.repo / decisions.POLICY
        policy.write_text(policy.read_text(encoding="utf-8") + "\nEdited after approval.\n", encoding="utf-8")
        self.assertEqual("delegation policy not current", self.reason(listed["id"]))

    def test_delegation_never_bypasses_a_consequential_test_or_open_conflict(self) -> None:
        self.policy()
        record = self.delegated("tested")
        fields = dict(record["fields"], class_reason={"tests": ["security"], "reason": ""})
        self.store.update(record["id"], record["revision"], fields)
        self.assertEqual("not approved", self.reason(record["id"]))
        req = self.req()
        record = self.delegated("conflict")
        fields = dict(record["fields"], conflicts=[{"requirement": req["id"], "description": "Slower",
                                                   "status": "open"}])
        self.store.update(record["id"], record["revision"], fields)
        self.assertEqual("not approved", self.reason(record["id"]))

    def test_basis_change_makes_the_decision_invalid(self) -> None:
        req = self.req()
        record = self.approved_adr("store", requirements=[req["id"]])
        self.assertEqual("approved and current", self.reason(record["id"]))
        self.edit_req(req["id"], "Saving never loses a favorite, even offline.")
        self.assertEqual(f"needs re-evaluation: {req['id']} changed", self.reason(record["id"]))

    def test_the_predicate_never_writes(self) -> None:
        req = self.req()
        self.approved_adr("store", requirements=[req["id"]])
        self.edit_req(req["id"], "Changed.")
        before = self.records()
        for adr_id in ("ADR-0001", "ADR-0002"):
            staleness.adr_validity(self.repo, adr_id)
        self.assertEqual(before, self.records())


class PlanApprovalBindingTest(StalenessCase):
    """FR-3: A0 and A1 refusal and binding (EC-5, EC-6/AC-3, EC-12, EC-13)."""

    def assert_refused(self, call, *names: str) -> None:
        before = self.records()
        with self.assertRaises(DecisionsRefused) as error:
            call()
        for name in names:
            self.assertIn(name, str(error.exception))
        self.assertEqual(before, self.records())
        state = self.state()
        self.assertEqual("PLAN_APPROVAL", state["stage"])
        self.assertIsNone(state["approvals"].get("plan"))

    def test_invalid_cited_decision_refuses_a0_and_a1_naming_it(self) -> None:
        draft = eligible_adr(self.store, "proposed")
        self.to_plan_approval(plan_citing(draft["id"]))
        self.assert_refused(self.approve_plan, "ADR-0001: not approved", "engineering-approvals review "
                            "single:decision:ADR-0001")
        self.assert_refused(lambda: api._review_context(self.repo, "favorites", "plan"), "ADR-0001: not approved")
        out = self.wf("approve", "favorites", "plan", "--evidence", "Plan approved", expect=1)
        self.assertIn("ADR-0001: not approved", out)

    def test_approval_binds_every_cited_decision(self) -> None:
        self.policy()
        approved = self.approved_adr("store")
        delegated = self.delegated("naming")
        self.to_plan_approval(plan_citing(approved["id"], delegated["id"]))
        result = self.approve_plan()
        expected = [{"id": approved["id"], "revision": approved["revision"], "class": "consequential",
                     "scope": "single:decision:ADR-0001", "version": 1},
                    {"id": delegated["id"], "revision": delegated["revision"], "class": "delegated"}]
        self.assertEqual(expected, self.state()["approvals"]["plan"]["decisions"])
        self.assertEqual(expected, result["decisions"])
        self.assertIn("Bound decisions: ADR-0001 (consequential", result["message"])
        self.assertTrue(self.plan_status()[0])

    def test_changed_since_approval_then_approved_again_binds_the_new_revision(self) -> None:
        """EC-6, PHASE_05 AC-5 (unit level)."""
        record = self.approved_adr("store")
        edited = decisions.write(self.store, {"impact": "Three modules."}, record_id=record["id"],
                                 revision=record["revision"])
        self.to_plan_approval(plan_citing(record["id"]))
        self.assert_refused(self.approve_plan, "ADR-0001: changed since approval")
        self.approve_scope("single:decision:" + record["id"])
        result = self.approve_plan()
        self.assertEqual(edited["revision"], result["decisions"][0]["revision"])
        self.assertEqual(2, result["decisions"][0]["version"])

    def test_a1_binds_and_a_change_between_review_and_confirmation_is_refused(self) -> None:
        """EC-12: an edit, a new approval or a basis change after review refuses confirmation."""
        req = self.req()
        record = self.approved_adr("store", requirements=[req["id"]])
        self.to_plan_approval(plan_citing(record["id"]))

        def edit() -> None:
            current = self.store.read(record["id"])
            decisions.write(self.store, {"impact": "Changed."}, record_id=record["id"],
                            revision=current["revision"])

        def approve_again() -> None:
            self.approve_scope("set:again", ["decision:" + record["id"]])

        def basis() -> None:
            self.edit_req(req["id"], "Statement " + str(len(self.store.read(req["id"])["revision"])) + " changed.")

        for name, change in (("approved again", approve_again), ("basis", basis), ("edit", edit)):
            with self.subTest(name):
                review = api._review_context(self.repo, "favorites", "plan")
                change()
                before = self.records()
                with self.assertRaisesRegex(ReviewChanged, "Approval context changed"):
                    api._confirm_review(repo=self.repo, task="favorites", agent="test-agent", review=review)
                self.assertEqual(before, self.records())
                self.assertIsNone(self.state()["approvals"].get("plan"))
                if name == "basis":
                    current = self.store.read(record["id"])
                    decisions.reevaluate(self.store, record["id"], current["revision"], "Still holds.")
                    self.approve_scope("single:decision:" + record["id"])
        self.approve_scope("single:decision:" + record["id"])
        review = api._review_context(self.repo, "favorites", "plan")
        result = api._confirm_review(repo=self.repo, task="favorites", agent="test-agent", review=review)
        self.assertEqual(self.store.read(record["id"])["revision"], result["decisions"][0]["revision"])
        self.assertEqual("A1", self.state()["approvals"]["plan"]["channel"])

    def test_concurrent_edit_during_a0_approval_leaves_the_plan_not_valid(self) -> None:
        """EC-13: the checked revision is bound; the next status reads the changed revision."""
        record = self.approved_adr("store")
        self.to_plan_approval(plan_citing(record["id"]))
        real = staleness.plan_binding

        def racing(repo: Path, text: str) -> list:
            bound = real(repo, text)
            current = self.store.read(record["id"])
            decisions.write(self.store, {"impact": "Raced."}, record_id=record["id"], revision=current["revision"])
            return bound

        before = self.state()
        with mock.patch.object(staleness, "plan_binding", side_effect=racing):
            with self.assertRaisesRegex(WorkflowError, "Approval inputs changed"):
                self.approve_plan()
        self.assertEqual(before, self.state())
        self.assertFalse(list((self.task / "approved").glob("plan.v*.md")))
        self.approve_scope("single:decision:" + record["id"])
        current = self.store.read(record["id"])
        result = self.approve_plan()
        self.assertEqual(current["revision"], result["decisions"][0]["revision"])
        self.assertTrue(self.plan_status()[0])
        decisions.write(self.store, {"impact": "Changed again."}, record_id=record["id"], revision=current["revision"])
        ok, message = self.plan_status()
        self.assertFalse(ok)
        self.assertIn("ADR-0001 (changed since plan approval; changed since approval)", message)


class DependentPlanTest(StalenessCase):
    """FR-6 (EC-7, EC-14, EC-15) and the Scenario-G unit test (AC-5)."""

    def implement(self) -> None:
        self.wf("resume", "favorites", "--agent", "claude-code", "--session", "S1")
        self.wf("preflight", "favorites", "--agent", "claude-code", "--session", "S1")
        self.write("app.py", "FAVORITES = set()\nprint('hello')\n")
        self.wf("step", "favorites", "S1", "done")
        self.wf("stage", "favorites", "TESTING")
        self.wf("run", "favorites", "unit")
        text = (self.task / "verification.md").read_text(encoding="utf-8")
        self.write(".ai-dev-workflow/tasks/favorites/verification.md",
                   text.replace("|------|--------|----------|\n", "|------|--------|----------|\n" + MATRIX_ROWS))

    def test_changed_decision_invalidates_the_plan_until_renewed(self) -> None:
        """EC-7."""
        record = self.approved_adr("store")
        self.to_plan_approval(plan_citing(record["id"]))
        self.approve_plan()
        edited = decisions.write(self.store, {"impact": "Three modules."}, record_id=record["id"],
                                 revision=record["revision"])
        self.approve_scope("single:decision:" + record["id"])
        ok, message = self.plan_status()
        self.assertFalse(ok)
        self.assertIn("ADR-0001 (changed since plan approval)", message)
        self.assertIn("stage favorites PLAN_APPROVAL --reason", message)
        self.assertIn("PREFLIGHT FAILED", self.wf("preflight", "favorites", expect=1))
        self.assertIn("ADR-0001", self.wf("step", "favorites", "S1", "done", expect=1))
        self.wf("stage", "favorites", "PLAN_APPROVAL", "--reason", "decision ADR-0001 changed")
        result = self.approve_plan()
        self.assertEqual(edited["revision"], result["decisions"][0]["revision"])
        self.assertTrue(self.plan_status()[0])

    def test_scenario_g_requirement_change_after_plan_approval(self) -> None:
        """AC-5: a REQ named by the cited ADR changes in TESTING; renewal with the same bytes retains evidence."""
        req = self.req()
        record = self.approved_adr("store", requirements=[req["id"]])
        self.to_plan_approval(plan_citing(record["id"]))
        self.approve_plan()
        self.implement()
        progress = self.state()["progress"]
        matrix = (self.task / "verification.md").read_text(encoding="utf-8")
        self.edit_req(req["id"], "Saving never loses a favorite, even offline.")
        expected = ("ADR-0001 (needs re-evaluation: REQ-1 changed)", "decisions reevaluate ADR-0001",
                    "stage favorites PLAN_APPROVAL --reason")
        status = json.loads(self.wf("status", "favorites", "--json"))
        for text in expected:
            self.assertIn(text, status["approvals"]["plan"]["message"])
        self.assertIn("ADR-0001", self.wf("preflight", "favorites", "--agent", "claude-code", "--session", "S1",
                                          expect=1))
        out = self.hook("claude-pre-edit", self.edit_payload(self.repo / "app.py"))
        self.assertTrue(denied(out))
        self.assertIn("REQ-1 changed", out)
        self.assertIn("needs re-evaluation: REQ-1 changed", self.wf("stage", "favorites", "AUDIT", expect=1))
        self.assertEqual("current", approvals.status(self.repo, "single:decision:ADR-0001")["status"])
        current = self.store.read(record["id"])
        decisions.reevaluate(self.store, record["id"], current["revision"], "Offline saving keeps the choice.")
        self.approve_scope("single:decision:" + record["id"])
        self.wf("stage", "favorites", "PLAN_APPROVAL", "--reason", "ADR-0001 re-evaluated after REQ-1 changed")
        result = self.approve_plan()
        self.assertEqual("no text change; evidence retained", result["amendment"]["evidence"])
        self.assertEqual(["ADR-0001"], result["amendment"]["decisions"]["rebound"])
        self.assertTrue(self.plan_status()[0])
        state = self.state()
        self.assertEqual(progress, state["progress"])
        self.assertEqual(matrix, (self.task / "verification.md").read_text(encoding="utf-8"))
        self.assertEqual([1, 2], [h["version"] for h in state["history"] if h.get("event") == "approved"
                                  and h.get("document") == "plan"])
        self.assertTrue((self.task / "approved" / "plan.v1.md").is_file())
        history = approvals.status(self.repo, "single:decision:ADR-0001", history=True)["history"]
        self.assertEqual([1, 2], [h["version"] for h in history])

    def test_closed_task_is_unaffected(self) -> None:
        """EC-14."""
        record = self.approved_adr("store")
        self.to_plan_approval(plan_citing(record["id"]))
        self.approve_plan()
        state = self.state()
        state["status"] = "closed"
        (self.task / "state.json").write_text(json.dumps(state), encoding="utf-8")
        decisions.write(self.store, {"impact": "Three modules."}, record_id=record["id"], revision=record["revision"])
        before = self.records()
        self.assertTrue(self.plan_status()[0])
        self.assertEqual([], staleness.report(self.repo)["tasks"])
        self.assertEqual(before, self.records())

    def test_legacy_plan_approval_with_an_adr_id_needs_one_renewal(self) -> None:
        """EC-15, OD-7."""
        record = self.approved_adr("store")
        self.to_plan_approval(plan_citing(record["id"]))
        self.approve_plan()
        state = self.state()
        del state["approvals"]["plan"]["decisions"]
        (self.task / "state.json").write_text(json.dumps(state), encoding="utf-8")
        ok, message = self.plan_status()
        self.assertFalse(ok)
        self.assertIn(staleness.LEGACY, message)
        self.wf("stage", "favorites", "PLAN_APPROVAL", "--reason", "renew the legacy plan approval")
        self.approve_plan()
        self.assertTrue(self.plan_status()[0])

    def test_legacy_plan_approval_without_adr_ids_is_unaffected(self) -> None:
        self.to_plan_approval(FILLED_PLAN)
        self.approve_plan()
        state = self.state()
        del state["approvals"]["plan"]["decisions"]
        (self.task / "state.json").write_text(json.dumps(state), encoding="utf-8")
        self.assertTrue(self.plan_status()[0])


class SpecRecheckTest(StalenessCase):
    """FR-7, OD-6 (EC-19, EC-20, EC-21, AC-6)."""

    def setUp(self) -> None:
        super().setUp()
        self.mapped = self.req("The heart toggles a favorite.", source="spec:favorites#FR-1")
        self.other = self.req("Lists load fast.", source="owner interview")
        self.to_plan_approval(FILLED_PLAN)

    def spec_status(self) -> tuple:
        return approval_status(self.repo, load_state(self.repo, "favorites"), "spec")

    def test_mapped_change_invalidates_the_spec_even_after_the_baseline_is_approved_again(self) -> None:
        """EC-19."""
        record = self.state()["approvals"]["spec"]
        self.assertEqual((baseline.SCOPE, 1), (record["baseline_scope"], record["baseline_version"]))
        self.assertTrue(self.spec_status()[0])
        self.edit_req(self.mapped["id"], "The heart toggles a favorite at once.")
        self.approve_scope(baseline.SCOPE)
        ok, message = self.spec_status()
        self.assertFalse(ok)
        self.assertIn("mapped requirements changed: REQ-1 changed", message)
        self.assertIn("stage favorites SPEC_APPROVAL --reason", message)
        self.assertFalse(self.plan_status()[0])
        with self.assertRaisesRegex(WorkflowError, "REQ-1 changed"):
            self.approve_plan()

    def test_new_mapped_requirement_invalidates_the_spec(self) -> None:
        self.req("Favorites survive a restart.", source="spec:favorites#FR-2")
        ok, message = self.spec_status()
        self.assertFalse(ok)
        self.assertIn("REQ-3 added", message)

    def test_unmapped_change_keeps_the_spec_valid_and_is_reported(self) -> None:
        """EC-20."""
        self.edit_req(self.other["id"], "Lists load within a second.")
        self.approve_scope(baseline.SCOPE)
        self.assertTrue(self.spec_status()[0])
        report = staleness.report(self.repo)
        self.assertEqual([{"task": "favorites", "from": 1, "to": 2, "message": "baseline advanced from version 1 "
                           "to 2; no requirement mapped to this task changed"}], report["baselines"])

    def test_unverifiable_bound_version_invalidates_the_spec(self) -> None:
        """EC-21."""
        state = self.state()
        state["approvals"]["spec"]["baseline_manifest_sha256"] = "0" * 64
        (self.task / "state.json").write_text(json.dumps(state), encoding="utf-8")
        ok, message = self.spec_status()
        self.assertFalse(ok)
        self.assertIn(staleness.UNVERIFIABLE, message)
        state["approvals"]["spec"]["baseline_manifest_sha256"] = self.store and \
            approvals.status(self.repo, baseline.SCOPE)["manifest_sha256"]
        (self.task / "state.json").write_text(json.dumps(state), encoding="utf-8")
        self.assertTrue(self.spec_status()[0])
        (self.repo / approvals._relative(baseline.SCOPE)).write_text("{broken", encoding="utf-8")
        self.assertIn(staleness.UNVERIFIABLE, self.spec_status()[1])

    def test_spec_approval_without_baseline_fields_is_unchanged(self) -> None:
        state = self.state()
        for key in staleness.BASELINE_KEYS:
            del state["approvals"]["spec"][key]
        (self.task / "state.json").write_text(json.dumps(state), encoding="utf-8")
        self.edit_req(self.mapped["id"], "Changed after approval.")
        self.assertTrue(self.spec_status()[0])


class StalenessReportTest(StalenessCase):
    """FR-8, AC-7."""

    def test_report_lists_stale_decisions_tasks_baselines_and_unavailable_inputs(self) -> None:
        req = self.req()
        record = self.approved_adr("store", requirements=[req["id"]])
        sibling = self.approved_adr("sibling", requirements=[req["id"]])
        self.to_plan_approval(plan_citing(record["id"]))
        self.approve_plan()
        self.edit_req(req["id"], "Saving never loses a favorite, even offline.")
        (self.repo / approvals._relative("set:broken")).write_text("{broken", encoding="utf-8")
        before = self.records()
        report = json.loads(self.wf("staleness", "--json"))
        self.assertEqual(before, self.records())
        self.assertEqual(["ADR-0001", "ADR-0002"], [row["id"] for row in report["decisions"]])
        self.assertEqual({"REQ-1": [sibling["id"]]}, report["decisions"][0]["other_adrs_referencing"])
        self.assertIn("decisions reevaluate ADR-0001 --expect-revision", report["decisions"][0]["next"][0])
        self.assertEqual([("favorites", "plan")], [(t["task"], t["document"]) for t in report["tasks"]])
        self.assertIn("receipt could not be verified", report["tasks"][0]["reason"])
        self.assertIn({"scope": "unknown", "receipt": approvals._relative("set:broken").rsplit("/", 1)[1]},
                      report["unavailable"])
        scoped = json.loads(self.wf("staleness", "--task", "favorites", "--json"))
        self.assertEqual("favorites", scoped["task"])
        self.assertIn("Decisions that need re-evaluation:", self.wf("staleness"))
        self.assertEqual(before, self.records())

    def test_unreadable_family_is_reported_without_failing(self) -> None:
        """EC-10."""
        self.write(".ai-dev-workflow/engineering/assumptions.md", "not a record\n")
        report = staleness.report(self.repo)
        self.assertIn({"family": "ASM"}, report["unavailable"])
        self.assertIn("Nothing is stale", "\n".join(staleness.render_report(
            {**report, "unavailable": []})))


class AmendmentTest(StalenessCase):
    """FR-9, EC-22, AC-8."""

    def test_plan_renewal_with_changed_steps_names_steps_decisions_and_archived_evidence(self) -> None:
        record = self.approved_adr("store")
        self.to_plan_approval(plan_citing(record["id"]))
        self.approve_plan()
        self.wf("preflight", "favorites")
        self.write("app.py", "FAVORITES = set()\n")
        self.wf("step", "favorites", "S1", "done")
        other = self.approved_adr("other")
        self.wf("stage", "favorites", "PLANNING", "--reason", "add a step")
        plan = plan_citing(other["id"]).replace(
            "- **S1:** Add the favorites toggle and list (REQ-1, REQ-2, EC-1).",
            "- **S1:** Add the favorites toggle (REQ-1, EC-1).\n- **S2:** List favorites newest first (REQ-2).")
        self.write(".ai-dev-workflow/tasks/favorites/plan.md", plan)
        self.wf("stage", "favorites", "PLAN_APPROVAL")
        preview = json.loads(self.wf("amendment", "favorites", "plan", "--json"))["amendment"]
        self.assertEqual({"added": ["S2"], "removed": [], "changed": ["S1"]}, preview["steps"])
        self.assertEqual({"added": ["ADR-0002"], "removed": ["ADR-0001"], "rebound": []}, preview["decisions"])
        self.assertEqual(["S1: done"], preview["evidence"]["steps"])
        text = self.wf("amendment", "favorites", "plan")
        self.assertIn("Plan steps: added S2; removed none; changed S1", text)
        review = api._review_context(self.repo, "favorites", "plan")
        rendered = review.render()
        self.assertLess(rendered.index("Amendment delta"), rendered.index("Changes from the verified prior snapshot"))
        result = self.approve_plan()
        self.assertEqual(preview, result["amendment"])
        entry = [h for h in self.state()["history"] if h.get("event") == "approved"][-1]
        self.assertEqual(preview, entry["amendment"])
        self.assertEqual({}, self.state()["progress"])

    def test_spec_renewal_names_changed_acceptance_rows(self) -> None:
        self.to_plan_approval(FILLED_PLAN)
        self.wf("stage", "favorites", "SPECIFICATION", "--reason", "sharpen AC-1")
        spec = FILLED_SPEC.replace("then the item appears first in favorites.",
                                   "then the item appears first in favorites within a second.")
        spec = spec.replace("- [ ] The unit test for favorites passes",
                            "- [ ] The unit test for favorites passes\n- [ ] The README names the feature")
        self.write(".ai-dev-workflow/tasks/favorites/spec.md", spec)
        delta = api.amendment(repo=self.repo, task="favorites", document="spec")["amendment"]
        self.assertEqual({"added": ["DW-3"], "removed": [], "changed": ["AC-1"]}, delta["verification_items"])

    def test_identical_bytes_and_unverifiable_prior_snapshot(self) -> None:
        record = self.approved_adr("store")
        self.to_plan_approval(plan_citing(record["id"]))
        self.approve_plan()
        delta = api.amendment(repo=self.repo, task="favorites", document="plan")["amendment"]
        self.assertEqual(staleness.RETAINED, delta["evidence"])
        snapshot = self.task / "approved" / "plan.v1.md"
        snapshot.chmod(0o644)
        snapshot.write_text("tampered\n", encoding="utf-8")
        result = api.amendment(repo=self.repo, task="favorites", document="plan")
        self.assertEqual(staleness.UNAVAILABLE, result["amendment"]["unavailable"])
        self.assertEqual(["Amendment delta: " + staleness.UNAVAILABLE], result["lines"])

    def test_first_approval_has_no_delta_and_lists_are_capped(self) -> None:
        self.to_plan_approval(FILLED_PLAN)
        self.assertIsNone(api.amendment(repo=self.repo, task="favorites", document="plan")["amendment"])
        self.assertNotIn("amendment", self.approve_plan())
        many = [f"S{n}" for n in range(1, 70)]
        self.assertEqual(many[:64] + ["5 more"], staleness.cap(many))


class EngineFieldTest(StalenessCase):
    def test_records_written_before_this_change_keep_their_shape(self) -> None:
        """FR-10: no field is added to an ADR without named records, and the receipt schema is unchanged."""
        record = self.approved_adr("store")
        self.assertNotIn("basis", record["fields"])
        raw = json.loads((self.repo / approvals._relative("single:decision:" + record["id"])).read_text("utf-8"))
        self.assertEqual({"schema", "scope", "history"}, set(raw))
        self.assertTrue((self.repo / ROOT / "decisions" / "ADR-0001-store.md").is_file())


class AuditRegressionTest(StalenessCase):
    """Independent-audit regressions: I-1 binding equals the snapshot's citations, I-2 ADR-like variants, M-1 report
    and gate agree, M-4 delegated next step, M-8 unreadable task list."""

    def test_ascii_letter_digit_lookbehind_and_unicode_variants_are_adr_like(self) -> None:
        """I-2: markdown emphasis cites; Unicode separators and non-ASCII digits are non-canonical problems."""
        for text in ("_ADR-0007_", "*ADR-0007*", "x_ADR-0007", "(ADR-0007)"):
            with self.subTest(text=text):
                self.assertEqual((["ADR-0007"], []), staleness.citations(text))
        variants = {"non-breaking hyphen": "ADR‑0007", "hyphen": "ADR‐0007", "en dash": "ADR–0007",
                    "em dash": "ADR—0007", "minus sign": "ADR−0007", "no-break space": "ADR 0007",
                    "narrow no-break space": "ADR 0007", "fullwidth hyphen": "ADR－0007",
                    "fullwidth digits": "ADR-０００７", "Arabic-Indic digits": "ADR-٠٠٠٧",
                    "emphasised short": "_ADR-7_"}
        for name, token in variants.items():
            with self.subTest(variant=name):
                ids, problems = staleness.citations(f"Follow {token} here.")
                self.assertEqual([], ids)
                self.assertEqual(1, len(problems))
                self.assertIn("not canonical; write ADR-0007.", problems[0])
        self.assertEqual(([], []), staleness.citations("READR-0007 and ADR records"))

    def test_unicode_variant_blocks_plan_check(self) -> None:
        self.to_plan_approval(FILLED_PLAN)
        self.write(".ai-dev-workflow/tasks/favorites/plan.md", plan_citing("ADR‑0001"))
        result = api.plan_check(repo=self.repo, task="favorites")
        self.assertFalse(result["ready"])
        self.assertTrue(any("ADR-0001" in p["message"] for p in result["mandatory"]))

    def test_plan_edited_after_binding_cannot_freeze_an_unbound_citation(self) -> None:
        """I-1: the A0 approval binds and freezes the same bytes, even when plan.md changes in between."""
        record = self.approved_adr("store")
        unapproved = eligible_adr(self.store, "other")
        self.to_plan_approval(plan_citing(record["id"]))
        real = staleness.plan_binding
        plan = self.task / "plan.md"

        def racing(repo: Path, text: str) -> list:
            bound = real(repo, text)
            plan.write_text(plan_citing(record["id"], unapproved["id"]), encoding="utf-8")
            return bound

        before = self.state()
        with mock.patch.object(staleness, "plan_binding", side_effect=racing):
            with self.assertRaisesRegex(WorkflowError, "Approval inputs changed"):
                self.approve_plan()
        self.assertEqual(before, self.state())
        self.assertFalse(list((self.task / "approved").glob("plan.v*.md")))
        plan.write_text(plan_citing(record["id"]), encoding="utf-8")
        result = self.approve_plan()
        snapshot = (self.task / result["snapshot"]).read_text(encoding="utf-8")
        self.assertNotIn(unapproved["id"], snapshot)
        self.assertEqual(staleness.citations(snapshot)[0], [e["id"] for e in result["decisions"]])

    def test_binding_that_differs_from_the_snapshot_citations_is_not_valid(self) -> None:
        """I-1: an empty or partial binding of a snapshot that cites ADRs is never read as valid."""
        record = self.approved_adr("store")
        other = self.approved_adr("other")
        state = {"id": "favorites", "status": "active"}
        entry = staleness.binding(staleness.adr_validity(self.repo, record["id"]))
        snapshot = plan_citing(record["id"], other["id"])
        empty = staleness.plan_problem(self.repo, state, {"version": 1, "decisions": []}, snapshot)
        self.assertIn(f"cited but not bound: {record['id']}, {other['id']}", empty or "")
        partial = staleness.plan_problem(self.repo, state, {"version": 1, "decisions": [entry]}, snapshot)
        self.assertIn(f"cited but not bound: {other['id']}", partial or "")
        extra = staleness.plan_problem(self.repo, state, {"version": 1, "decisions": [entry]}, FILLED_PLAN)
        self.assertIn(f"bound but not cited: {record['id']}", extra or "")
        self.assertIsNone(staleness.plan_problem(self.repo, state, {"version": 1, "decisions": [entry]},
                                                 plan_citing(record["id"])))
        self.assertIn(staleness.LEGACY, staleness.plan_problem(self.repo, state, {"version": 1}, snapshot) or "")
        self.assertIsNone(staleness.plan_problem(self.repo, state, {"version": 1}, FILLED_PLAN))

    def test_report_and_gate_agree_on_a_tampered_receipt_of_another_decision(self) -> None:
        """M-1: a well-formed receipt that lists other decisions only is filtered the same way by both."""
        record = self.approved_adr("store")
        other = eligible_adr(self.store, "other")
        self.approve_scope("set:other", ["decision:" + other["id"]])
        self.to_plan_approval(plan_citing(record["id"]))
        self.approve_plan()
        path = self.repo / approvals._relative("set:other")
        value = json.loads(path.read_text(encoding="utf-8"))
        value["history"][-1]["channel"] = "A9"
        path.write_text(json.dumps(value), encoding="utf-8")
        ok, _ = self.plan_status()
        report = staleness.report(self.repo)
        self.assertTrue(ok)
        self.assertEqual([], report["tasks"])
        self.assertIn({"scope": "set:other", "receipt": path.name}, report["unavailable"])

    def test_delegated_decision_with_a_changed_basis_is_presented_again_not_reviewed(self) -> None:
        """M-4."""
        self.policy()
        req = self.req()
        record = decisions.write(self.store, {"slug": "naming", "title": "Naming", "problem": "How to name files?",
                                              "requirements": [req["id"]]})
        record = decisions.delegate(self.store, record["id"], record["revision"],
                                    "Naming only; no D-023 test applies.", cli_decisions.policy_state(self.repo))
        decisions.mark_listed(self.store, [self.store.read(record["id"])], "set:gate")
        self.edit_req(req["id"], "Saving never loses a favorite, even offline.")
        entry = staleness.adr_validity(self.repo, record["id"])
        self.assertEqual(("delegated", f"needs re-evaluation: {req['id']} changed"), (entry["class"], entry["reason"]))
        step = staleness.next_step(entry)
        self.assertIn("decisions reevaluate", step)
        self.assertIn(f"decisions present single:decision:{record['id']}", step)
        self.assertNotIn("engineering-approvals review", step)
        row = staleness.report(self.repo)["decisions"][0]
        self.assertTrue(row["next"][1].startswith(f"decisions present single:decision:{record['id']}"))

    def test_unreadable_task_list_is_reported_unavailable(self) -> None:
        """M-8."""
        with mock.patch.object(staleness, "list_tasks", side_effect=OSError("denied")):
            report = staleness.report(self.repo)
        self.assertIn({"tasks": "task list cannot be read"}, report["unavailable"])
        self.assertNotIn("Nothing is stale", "\n".join(staleness.render_report(report)))


class NormalizedCitationTest(StalenessCase):
    """FR-1, EC-2, OD-1: ADR-like tokens hidden by invisible or compatibility characters are problems, never
    citations."""

    HIDDEN = {"zero-width space inside": "ADR-00​07", "zero-width space after ADR": "ADR​-0007",
              "soft hyphen": "ADR­-0007", "word joiner": "ADR-⁠0007", "zero-width joiner": "AD‍R-0007",
              "byte order mark": "﻿ADR-00﻿07", "full-width ADR": "ＡＤＲ-0007",
              "full-width all": "ＡＤＲ－０００７", "thin space": "ADR 0007",
              "ideographic space": "ADR　0007", "tab": "ADR\t0007"}

    def test_hidden_tokens_are_non_canonical_problems_and_never_cited(self) -> None:
        for name, token in self.HIDDEN.items():
            with self.subTest(variant=name):
                ids, problems = staleness.citations(f"Follow {token} here.")
                self.assertEqual([], ids)
                self.assertTrue(problems)
                self.assertTrue(any("write ADR-0007" in p for p in problems), problems)

    def test_hidden_token_beside_a_canonical_one_is_reported_once_and_not_bound(self) -> None:
        ids, problems = staleness.citations("ADR-0001 and ADR-00​07 and ADR-0001")
        self.assertEqual(["ADR-0001"], ids)
        self.assertEqual(2, len(problems))  # the raw fragment ADR-00 and the folded ADR-0007
        self.assertTrue(any("normalized but is not canonical; write ADR-0007" in p for p in problems))
        self.assertFalse(any("ADR-0001" in p for p in problems))
        ids, problems = staleness.citations("ADR-0007 then ＡＤＲ-0007")
        self.assertEqual(["ADR-0007"], ids)
        self.assertEqual(1, len(problems))
        self.assertIn("in plain ASCII", problems[0])

    def test_raw_non_canonical_tokens_are_reported_once(self) -> None:
        for token in ("ADR-7", "ADR‑0007", "ADR-０００７", "ADR 0007", "_ADR-7_"):
            with self.subTest(token=token):
                self.assertEqual(1, len(staleness.citations(f"See {token}, then {token}.")[1]))

    def test_ordinary_text_is_unaffected(self) -> None:
        for text in ("LEADR-1", "CADR-0001", "ADR alone", "ADRs 12", "ΑDR-0007 (Greek alpha)",
                     "Café — résumé ’quoted’ …", FILLED_PLAN,
                     "ADR\n0007 split over lines", "| step | owner |\n|---|---|\n`code_ADR` & **bold**"):
            with self.subTest(text=text[:20]):
                self.assertEqual(([], []), staleness.citations(text))
        self.assertEqual((["ADR-0007"], []), staleness.citations("Café — see ADR-0007 …"))

    def test_hidden_token_plan_fails_plan_check_and_binds_nothing(self) -> None:
        record = self.approved_adr("store")
        self.to_plan_approval(FILLED_PLAN)
        for name, token in (("zero-width", "ADR-00​01"), ("full-width", "ＡＤＲ-0001"),
                            ("ideographic", "ADR　0001")):
            with self.subTest(variant=name):
                self.write(".ai-dev-workflow/tasks/favorites/plan.md", plan_citing(token))
                result = api.plan_check(repo=self.repo, task="favorites")
                self.assertFalse(result["ready"])
                self.assertTrue(any("write ADR-0001" in p["message"] for p in result["mandatory"]))
                self.assertEqual([], result["decisions"])
                with self.assertRaises(WorkflowError):
                    staleness.plan_binding(self.repo, plan_citing(token))
        self.assertEqual("approved and current", staleness.adr_validity(self.repo, record["id"])["reason"])

    def test_legacy_rule_and_binding_comparison_use_raw_citations(self) -> None:
        state = {"id": "favorites", "status": "active"}
        hidden = plan_citing("ADR-00​01")
        self.assertIsNone(staleness.plan_problem(self.repo, state, {"version": 1}, hidden))
        self.assertIn("citation problems",
                      staleness.plan_problem(self.repo, state, {"version": 1, "decisions": []}, hidden) or "")
        self.assertIn(staleness.LEGACY,
                      staleness.plan_problem(self.repo, state, {"version": 1}, plan_citing("ADR-0001")) or "")

    def test_one_megabyte_input_stays_fast(self) -> None:
        """No super-linear blow-up and no large constant-factor regression, judged on this machine's own speed.

        A fixed wall-clock limit failed on slower CI runners (0.57 s against 0.5 s) with the code unchanged: the
        slowest input takes 0.19 s here, a 3x slower runner crosses 0.5 s. The two checks below do not depend on
        the machine: (1) one megabyte may cost at most 16 times what an eighth of it costs (linear is 8, a
        quadratic algorithm is 64); (2) it may cost at most 50 times the plain ASCII scan of the same size, which
        skips normalization (measured 10 to 21 times). Each time is the best of three runs, so a noisy moment
        cannot fail it."""
        import time

        def best(text: str) -> float:
            times = []
            for _ in range(3):
                start = time.perf_counter()
                staleness.citations(text)
                times.append(time.perf_counter() - start)
            return min(times)

        reference = max(best("a" * 1_000_000), 0.003)
        for text in ("ＡＤＲ​-" * 200_000, "ADR-" + "٠" * 1_000_000,
                     ("café ADR­ " * 100_000)[:1_000_000], "a" * 1_000_000):
            whole, eighth = best(text), max(best(text[:125_000]), 0.002)
            self.assertLess(whole, 16 * eighth, f"super-linear: {whole:.3f}s for 1 MB, {eighth:.4f}s for an eighth")
            self.assertLess(whole, 50 * reference, f"{whole:.3f}s against the plain scan's {reference:.4f}s")
