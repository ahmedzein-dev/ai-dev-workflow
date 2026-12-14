"""Decision approvals pass the eligibility check at review and again under the publication lock (F5.2.2)."""
from contextlib import contextmanager
from unittest.mock import patch

from helpers import WorkflowTestCase, eligible_adr
from aidw.core import decisions
from aidw.core import generic_approvals as approvals
from aidw.errors import WorkflowError
from aidw.store.engineering import EngineeringStore


class DecisionApprovalTestCase(WorkflowTestCase):
    def setUp(self):
        super().setUp()
        self.repo = self.repo.resolve()
        self.store = EngineeringStore(self.repo)

    def review(self, scope, targets):
        return approvals.prepare(self.repo, scope, targets)

    def approve(self, review):
        return approvals.confirm(self.repo, review, review.token, evidence="Owner: approve exactly this scope")

    def assertNoReceipt(self, scope):
        self.assertFalse((self.repo / approvals._relative(scope)).exists())
        self.assertEqual("draft", approvals.status(self.repo, scope)["status"])


class EligibilityHookTest(DecisionApprovalTestCase):
    def test_any_ineligible_member_refuses_the_whole_scope(self):
        must = self.store.create("REQ", {"statement": "No double booking.", "kind": "functional", "priority": "must"})
        good = eligible_adr(self.store, "good")
        incomplete = eligible_adr(self.store, "incomplete")
        self.store.update(incomplete["id"], incomplete["revision"],
                          {k: v for k, v in incomplete["fields"].items() if k != "consequences"})
        draft = decisions.write(self.store, {"slug": "draft", "title": "Draft", "problem": "Open"})
        delegated = eligible_adr(self.store, "delegated")
        cleared = decisions.classify(self.store, delegated["id"], delegated["revision"], "consequential",
                                     reason="No D-023 test applies after review.")
        decisions.policy_init(self.store)
        self.approve(self.review(decisions.POLICY_SCOPE, ()))
        decisions.classify(self.store, delegated["id"], cleared["revision"], "delegated", reason="Naming only.",
                           policy={"exists": True, "status": "current"})
        conflicted = eligible_adr(self.store, "conflicted",
                                  conflicts=[{"requirement": must["id"], "description": "Allows overlap"}])
        for member, problem in ((incomplete, "missing consequences"), (draft, "status is not proposed"),
                                (delegated, "classified delegated"),
                                (conflicted, f"open conflict 1 with must requirement {must['id']}")):
            with self.subTest(problem):
                scope = "set:" + member["fields"]["slug"]
                targets = ["decision:" + good["id"], "decision:" + member["id"]]
                with self.assertRaises(WorkflowError) as error:
                    self.review(scope, targets)
                self.assertIn(f"{member['id']}: ", str(error.exception))
                self.assertIn(problem, str(error.exception))
                self.assertNotIn(good["id"] + ":", str(error.exception))
                self.assertNoReceipt(scope)
                self.wf("engineering-approvals", "review", scope, "--target", targets[0], "--target", targets[1],
                        expect=1)
        with self.assertRaisesRegex(WorkflowError, "status is not proposed"):
            self.review("single:decision:" + draft["id"], [])

    def test_member_becoming_ineligible_after_review_is_refused_under_the_lock(self):
        req = self.store.create("REQ", {"statement": "Fast replies.", "kind": "non-functional", "priority": "should"})
        first = eligible_adr(self.store, "first")
        second = eligible_adr(self.store, "second", conflicts=[{"requirement": req["id"], "description": "Slower"}])
        scope, targets = "set:pair", ["decision:" + first["id"], "decision:" + second["id"]]
        reviewed = self.review(scope, targets)
        current = self.store.read(req["id"])
        self.store.update(req["id"], current["revision"], {**current["fields"], "priority": "Must"})
        with self.assertRaisesRegex(WorkflowError, "open conflict 1 with must requirement"):
            self.approve(reviewed)
        self.assertNoReceipt(scope)
        reviewed = self.review("set:other", targets[:1])
        record = self.store.read(first["id"])
        self.store.update(first["id"], record["revision"], {**record["fields"], "impact": "Changed impact."})
        with self.assertRaisesRegex(WorkflowError, "Review the entire scope again"):
            self.approve(reviewed)
        self.assertNoReceipt("set:other")

    def test_eligibility_runs_while_the_store_guard_is_held_without_reentry(self):
        record = eligible_adr(self.store, "only")
        reviewed = self.review("set:held", ["decision:" + record["id"]])
        original_lock, original_check = EngineeringStore._locked, decisions.require_eligible
        held = []

        @contextmanager
        def mark(store):
            self.assertFalse(held, "the store guard must not be acquired again while held")
            with original_lock(store):
                held.append(True)
                try:
                    yield
                finally:
                    held.pop()

        calls = []

        def observe(store, ids):
            calls.append(bool(held))
            return original_check(store, ids)

        with patch.object(EngineeringStore, "_locked", mark), patch.object(decisions, "require_eligible", observe):
            self.approve(reviewed)
        self.assertEqual([True], calls)
        self.assertEqual(["decision:" + record["id"]], approvals.status(self.repo, "set:held")["coverage"])

    def test_member_bound_and_full_history_keep_existing_refusals(self):
        records = [eligible_adr(self.store, f"m{i}") for i in range(17)]
        targets = ["decision:" + r["id"] for r in records]
        with self.assertRaisesRegex(WorkflowError, "1–16 unique decision targets"):
            self.review("set:large", targets)
        self.assertNoReceipt("set:large")
        scope = "set:full"
        for _ in range(approvals.MAX_HISTORY):
            self.approve(self.review(scope, targets[:1]))
        saved = approvals.status(self.repo, scope, history=True)["history"]
        with self.assertRaisesRegex(WorkflowError, "history is full"):
            self.approve(self.review(scope, targets[:1]))
        self.assertEqual(saved, approvals.status(self.repo, scope, history=True)["history"])


class ScenarioTest(DecisionApprovalTestCase):
    def display(self, scope, record_id):
        return decisions.display_status(self.store.read(record_id), [approvals.status(self.repo, scope, history=True)])

    def test_scenario_b_three_related_decisions_one_message(self):
        records = [eligible_adr(self.store, slug, title, problem) for slug, title, problem in (
            ("slot-locking", "Slot locking", "How are concurrent bookings of one slot serialised?"),
            ("isolation-level", "Isolation level", "Which transaction isolation do bookings use?"),
            ("retry-policy", "Retry policy", "How do clients retry a refused booking?"))]
        scope, targets = "set:booking-concurrency", ["decision:" + r["id"] for r in records]
        result = self.approve(self.review(scope, targets))
        self.assertEqual(1, result["version"])
        status = approvals.status(self.repo, scope, history=True)
        self.assertEqual(("current", targets), (status["status"], status["coverage"]))
        members = status["history"][0]["members"]
        self.assertEqual(targets, [m["target"] for m in members])
        for member, record in zip(members, records):
            self.assertEqual(record["revision"], member["revision"])
            self.assertEqual(record["revision"], member["sha256"])
        self.assertEqual(3, len({m["sha256"] for m in members}))
        self.assertEqual(["approved"] * 3, [self.display(scope, r["id"]) for r in records])
        edited = self.store.read(records[1]["id"])
        self.store.update(edited["id"], edited["revision"], {**edited["fields"], "impact": "All booking paths."})
        self.assertEqual(["approved", "changed since approval", "approved"],
                         [self.display(scope, r["id"]) for r in records])
        self.assertEqual(("stale", []), (approvals.status(self.repo, scope)["status"],
                                         approvals.status(self.repo, scope)["coverage"]))
        self.assertEqual("proposed", self.store.read(edited["id"])["fields"]["status"])
        self.assertEqual(1, len(approvals.status(self.repo, scope, history=True)["history"]))

    def conflicted(self, slug):
        must = self.store.create("REQ", {"statement": f"Bookings for {slug} confirm within one second.",
                                         "kind": "non-functional", "priority": " Must "})
        record = eligible_adr(self.store, slug, conflicts=[{"requirement": must["id"],
                                                            "description": "Synchronous fraud checks add latency."}])
        other = eligible_adr(self.store, slug + "-other")
        scope, targets = "set:" + slug, ["decision:" + record["id"], "decision:" + other["id"]]
        with self.assertRaisesRegex(WorkflowError, f"open conflict 1 with must requirement {must['id']}"):
            self.review(scope, targets)
        self.assertNoReceipt(scope)
        return must, self.store.read(record["id"]), scope, targets

    def test_scenario_h_must_conflict_blocks_until_requirement_changes(self):
        must, record, scope, targets = self.conflicted("fraud-check")
        conflict = record["fields"]["conflicts"][0]
        resolve = {**conflict, "status": "resolved", "resolution_kind": "requirement-changed",
                   "resolution": "The owner relaxed the latency target."}
        with self.assertRaisesRegex(WorkflowError, "stays open"):
            decisions.write(self.store, {"conflicts": [resolve]}, record_id=record["id"], revision=record["revision"])
        with self.assertRaisesRegex(WorkflowError, "open conflict"):
            self.review(scope, targets)
        req = self.store.read(must["id"])
        self.store.update(must["id"], req["revision"], {**req["fields"], "statement": "Confirm within three seconds."})
        decisions.write(self.store, {"conflicts": [resolve]}, record_id=record["id"], revision=record["revision"])
        self.approve(self.review(scope, targets))
        self.assertEqual("current", approvals.status(self.repo, scope)["status"])

    def test_scenario_h_must_conflict_resolved_by_an_owner_worded_decision_change(self):
        _, record, scope, targets = self.conflicted("fraud-async")
        conflict = record["fields"]["conflicts"][0]
        decisions.write(self.store, {
            "recommendation": {"choice": "Asynchronous fraud checks", "reasons": ["Keeps confirmation fast."]},
            "conflicts": [{**conflict, "status": "resolved", "resolution_kind": "decision-changed",
                           "resolution": "Owner: run the fraud check after confirmation instead."}]},
            record_id=record["id"], revision=record["revision"])
        self.approve(self.review(scope, targets))
        self.assertEqual("current", approvals.status(self.repo, scope)["status"])
