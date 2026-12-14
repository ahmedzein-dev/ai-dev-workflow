"""F1.7.2: one safe next action first in status, resume, refusals and Claude hook denials; details on demand.

These tests pin behaviour (the recommended action, what stays visible, what must not change), not exact wording of
the whole block, so they stay valid when the reviewed golden fixtures are updated."""
from __future__ import annotations

import hashlib
import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

from helpers import FILLED_AUDIT, FILLED_PLAN, FILLED_SPEC, MATRIX_ROWS, WorkflowTestCase, use_seed
from aidw.core import guidance
from aidw.infra import gitutil


def first_line(text: str) -> str:
    return text.splitlines()[0]


def tree_bytes(root: Path) -> dict:
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file() and ".git" not in p.parts}


class StatusGuidanceTest(WorkflowTestCase):
    def status(self, *extra: str) -> str:
        return self.wf("status", "favorites", *extra)

    def setUp(self) -> None:
        super().setUp()
        use_seed(self, "guidance-new", self._new)

    def _new(self):
        self.init()
        self.new_task()

    def test_every_stage_leads_with_one_next_action_and_never_claims_edit_readiness(self) -> None:
        seen = {}

        def snap() -> None:
            out = self.status()
            seen[self.state()["stage"]] = out
            self.assertTrue(first_line(out).startswith("Next: "), out)
            self.assertEqual(sum(1 for line in out.splitlines() if line.startswith("Next: ")), 1)
            for label in ("Task:", "Done:", "Attention:", "Why:", "More:"):
                self.assertIn(label, out)
            self.assertNotIn("ready to edit", out.lower())

        snap()  # DISCOVERY
        self.wf("discover", "favorites", "--inspected", "app.py", "--summary", "Add favorites to app.py; no sharing.")
        self.wf("stage", "favorites", "DEPENDENCIES")
        snap()
        self.write(".ai-dev-workflow/tasks/favorites/dependencies.md",
                   "# Dependencies: Saved favorites\n\nNo dependencies identified — the change is local to app.py.\n")
        self.wf("stage", "favorites", "SPECIFICATION")
        snap()
        self.write(".ai-dev-workflow/tasks/favorites/spec.md", FILLED_SPEC)
        self.review_spec()
        self.wf("stage", "favorites", "SPEC_APPROVAL")
        snap()
        self.wf("approve", "favorites", "spec", "--evidence", "Approve spec v1")
        snap()  # PLANNING
        self.write(".ai-dev-workflow/tasks/favorites/plan.md", FILLED_PLAN)
        self.wf("stage", "favorites", "PLAN_APPROVAL")
        snap()
        self.wf("approve", "favorites", "plan", "--evidence", "Plan approved, go ahead")
        snap()  # IMPLEMENTATION
        self.wf("preflight", "favorites")
        self.write("app.py", "FAVORITES = set()\nprint('hello')\n")
        self.wf("step", "favorites", "S1", "done")
        self.wf("stage", "favorites", "TESTING")
        snap()
        self.wf("stage", "favorites", "FIXING", "--reason", "exercise the fixing view")
        snap()
        self.wf("stage", "favorites", "TESTING", "--reason", "back to testing")
        self.wf("run", "favorites", "unit")
        text = (self.task / "verification.md").read_text(encoding="utf-8")
        self.write(".ai-dev-workflow/tasks/favorites/verification.md",
                   text.replace("|------|--------|----------|\n", "|------|--------|----------|\n" + MATRIX_ROWS))
        self.wf("stage", "favorites", "AUDIT")
        snap()
        self.write(".ai-dev-workflow/tasks/favorites/audit.md", FILLED_AUDIT.format(findings="No findings."))
        self.wf("stage", "favorites", "FINAL_REPORT")
        snap()
        self.assertEqual(sorted(seen), sorted(set(guidance.STAGES)))
        # code stages name preflight; approval stages ask for the owner, never a stage move or code edit
        self.assertIn("preflight", first_line(seen["IMPLEMENTATION"]))
        self.assertIn("preflight", first_line(seen["FIXING"]))
        for stage in ("SPEC_APPROVAL", "PLAN_APPROVAL"):
            lead = first_line(seen[stage])
            self.assertIn("owner", lead)
            self.assertNotIn("workflow.py stage", lead)

    def test_one_valid_non_approval_successor_suggests_the_explicit_stage_command(self) -> None:
        self.assertNotIn("workflow.py stage favorites DEPENDENCIES", first_line(self.status()))
        self.wf("discover", "favorites", "--inspected", "app.py", "--summary", "Scope noted.")
        self.assertIn("`workflow.py stage favorites DEPENDENCIES`", first_line(self.status()))
        self.assertEqual(self.state()["stage"], "DISCOVERY")  # a recommendation never moves the stage

    def test_blocked_gate_lists_the_engine_reason_before_a_stage_command(self) -> None:
        out = self.status()
        self.assertIn("Resolve before moving to DEPENDENCIES", first_line(out))
        self.assertIn("inspected", first_line(out))

    def test_paused_and_closed_tasks(self) -> None:
        self.wf("pause", "favorites")
        out = self.status()
        self.assertIn("Resume the task with `workflow.py resume favorites", first_line(out))
        self.assertNotIn("preflight", first_line(out))
        state = self.state()
        state.update(status="closed", outcome="Completed")
        (self.task / "state.json").write_text(json.dumps(state), encoding="utf-8")
        closed = self.status()
        self.assertIn("No task action is required", first_line(closed))
        self.assertNotIn("workflow.py stage", closed.split("More:")[0])

    def test_blocking_dependency_is_named_first_and_in_attention(self) -> None:
        self.wf("discover", "favorites", "--inspected", "app.py", "--summary", "Scope noted.")
        self.wf("stage", "favorites", "DEPENDENCIES")
        table = ("| ID | Type | Class | Gate | Owner | Summary |\n|---|---|---|---|---|---|\n"
                 "| DEP-1 | backend | Blocking | spec | Backend developer | Favorites API contract |\n")
        details = ("\n### DEP-1 — Favorites API\n\n**Message to send:**\n```text\nHi?\n```\n**Answer received:** Waiting.\n")
        self.write(".ai-dev-workflow/tasks/favorites/dependencies.md", "# Dependencies\n\n" + table + details)
        self.wf("stage", "favorites", "SPECIFICATION")
        out = self.status()
        self.assertIn("blocking dependency", first_line(out))
        self.assertIn("Favorites API contract", first_line(out))
        self.assertIn("Attention: Blocking dependency", out)
        self.assertNotIn("workflow.py stage", first_line(out))

    def test_invalid_approval_names_renewal_and_suggests_no_forward_move(self) -> None:
        self.to_implementation_after_new()
        self.write(".ai-dev-workflow/tasks/favorites/plan.md", FILLED_PLAN + "\nExtra line.\n")
        out = self.status()
        self.assertIn("renewed owner approval of plan.md", first_line(out))
        self.assertIn("Attention: Invalid plan approval", out)
        self.assertNotIn("preflight", first_line(out))
        self.assertNotIn("workflow.py stage favorites TESTING", out)

    def to_implementation_after_new(self) -> None:
        self.to_specification()
        self.write(".ai-dev-workflow/tasks/favorites/spec.md", FILLED_SPEC)
        self.review_spec()
        self.wf("stage", "favorites", "SPEC_APPROVAL")
        self.wf("approve", "favorites", "spec", "--evidence", "Approve spec v1")
        self.write(".ai-dev-workflow/tasks/favorites/plan.md", FILLED_PLAN)
        self.wf("stage", "favorites", "PLAN_APPROVAL")
        self.wf("approve", "favorites", "plan", "--evidence", "Plan approved, go ahead")

    def test_stale_required_check_stays_visible_in_the_compact_view(self) -> None:
        self.to_implementation_after_new()
        self.wf("preflight", "favorites")
        self.write("app.py", "FAVORITES = set()\n")
        self.wf("step", "favorites", "S1", "done")
        self.wf("stage", "favorites", "TESTING")
        self.wf("run", "favorites", "unit")
        self.write("app.py", "FAVORITES = set()\nCHANGED = 1\n")
        out = self.status()
        compact = out.split("More:")[0]
        self.assertIn("stale", compact)
        self.assertIn("Attention:", compact)
        self.assertNotIn("nothing needs attention", compact)

    def test_details_flag_adds_the_prior_full_block_after_the_recommendation(self) -> None:
        self.to_implementation_after_new()
        compact, details = self.status(), self.status("--details")
        self.assertTrue(details.startswith(compact.rstrip("\n")))
        for needle in ("Spec: valid", "Plan: valid", "Progress: S1 todo", "Read: references/", "Stage guidance:"):
            self.assertIn(needle, details)
            self.assertNotIn(needle, compact)

    def test_json_and_list_outputs_are_unchanged_and_json_wins_over_details(self) -> None:
        self.to_implementation_after_new()
        plain = self.status("--json")
        self.assertEqual(plain, self.status("--json", "--details"))
        data = json.loads(plain)
        for key in ("task", "title", "type", "stage", "stage_number", "status", "outcome", "status_line", "updated_at",
                    "approvals", "progress", "active_here", "warnings", "next", "read"):
            self.assertIn(key, data)
        self.assertNotIn("guidance", plain)
        self.assertEqual(data["next"], guidance.NEXT["IMPLEMENTATION"])
        listing = self.wf("status")
        self.assertEqual(listing.splitlines()[-1], "(* = active in this checkout)  Details: workflow.py status <task>")
        self.assertFalse(first_line(listing).startswith("Next:"))

    def test_status_and_recommendations_are_read_only(self) -> None:
        self.to_implementation_after_new()
        before = tree_bytes(self.repo)
        self.status()
        self.status("--details")
        self.assertEqual(before, tree_bytes(self.repo))


class ResumeGuidanceTest(WorkflowTestCase):
    def test_resume_in_implementation_recommends_preflight_without_running_it(self) -> None:
        use_seed(self, "guidance-implementation", self.to_implementation)
        self.wf("pause", "favorites")
        out = self.wf("resume", "favorites", "--agent", "claude-code", "--session", "S1")
        self.assertTrue(first_line(out).startswith("Next: Run `workflow.py preflight favorites"))
        self.assertIn("resume does not run it", out)
        self.assertNotIn("PREFLIGHT PASSED", out)
        state = self.state()
        self.assertFalse([c for c in state["checkpoints"] if c["kind"] == "preflight"])
        active = json.loads((self.repo / ".ai-dev-workflow" / "ACTIVE").read_text(encoding="utf-8"))
        self.assertFalse(active.get("preflight_at"))
        # the existing hook still denies code until a later explicit preflight
        denied = self.hook("claude-pre-edit", self.edit_payload(self.repo / "app.py", session="S1"))
        self.assertIn('"permissionDecision": "deny"', denied)
        self.wf("preflight", "favorites", "--agent", "claude-code", "--session", "S1")
        self.assertEqual(self.hook("claude-pre-edit", self.edit_payload(self.repo / "app.py", session="S1")), "")

    def test_resume_in_fixing_and_in_a_non_code_stage(self) -> None:
        use_seed(self, "guidance-implementation", self.to_implementation)
        self.wf("preflight", "favorites")
        self.write("app.py", "FAVORITES = set()\n")
        self.wf("step", "favorites", "S1", "done")
        self.wf("stage", "favorites", "TESTING")
        self.wf("stage", "favorites", "FIXING", "--reason", "a check failed")
        self.wf("pause", "favorites")
        out = self.wf("resume", "favorites")
        self.assertIn("preflight", first_line(out))
        self.wf("stage", "favorites", "TESTING", "--reason", "re-test")
        self.wf("pause", "favorites")
        self.assertNotIn("preflight", first_line(self.wf("resume", "favorites")))

    def test_done_line_reports_only_verified_items_never_stages_merely_reached(self) -> None:
        use_seed(self, "guidance-implementation", self.to_implementation)
        self.wf("preflight", "favorites")
        self.write("app.py", "FAVORITES = set()\n")
        self.wf("step", "favorites", "S1", "done")
        self.wf("stage", "favorites", "TESTING")
        self.wf("stage", "favorites", "FIXING", "--reason", "a check failed")
        for out in (self.wf("status", "favorites"), self.wf("status", "favorites", "--details")):
            self.assertNotIn("earlier stage", out)
            self.assertNotIn("TESTING", out.split("Attention:")[0].split("Done:")[1])
        done = [ln for ln in self.wf("status", "favorites").splitlines() if ln.startswith("Done:")][0]
        self.assertIn("approval valid", done)
        self.assertIn("plan steps done", done)

    def test_resume_reports_a_task_it_paused_after_the_recommendation(self) -> None:
        self.init()
        self.new_task()
        self.wf("new", "other", "--title", "Other", "--invocation", "/ai-dev-workflow other")
        with mock.patch.object(gitutil, "_find_repo", wraps=gitutil._find_repo) as resolve:
            out = self.wf("resume", "favorites")
        self.assertEqual(1, resolve.call_count)
        self.assertTrue(first_line(out).startswith("Next: "))
        self.assertIn("was active and is now paused", out)


class RefusalGuidanceTest(WorkflowTestCase):
    def setUp(self) -> None:
        super().setUp()
        use_seed(self, "guidance-new", self._new)

    def _new(self):
        self.init()
        self.new_task()

    def test_forward_gate_refusal_is_unchanged_because_no_unique_corrective_action_exists(self) -> None:
        out = self.wf("stage", "favorites", "DEPENDENCIES", expect=1)
        self.assertNotIn("next action", out)
        self.assertNotIn("Resolve the items", out)
        self.assertTrue(out.startswith("AIDevWorkflow: Cannot move to DEPENDENCIES:"))
        self.assertIn("inspected", out)

    def test_refusal_without_a_specific_action_is_the_original_output_with_no_generic_lead(self) -> None:
        out = self.wf("approve", "favorites", "spec", "--evidence", "Approve spec v1", expect=1)
        self.assertNotIn("next action", out)
        self.assertNotIn("Read the reason", out)
        self.assertTrue(out.startswith("AIDevWorkflow: The spec can be approved only in SPEC_APPROVAL"))
        self.assertEqual(len(out.strip().splitlines()), 1)

    def test_refusal_keeps_exit_code_channels_and_writes_no_bytes(self) -> None:
        import contextlib
        import io
        import workflow
        before = tree_bytes(self.repo)
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = workflow.main(["approve", "favorites", "spec", "--repo", str(self.repo), "--evidence",
                                  "approved with token " + "ghp_" + "A" * 36])
        self.assertEqual(code, 1)
        self.assertEqual(out.getvalue(), "")
        self.assertEqual(before, tree_bytes(self.repo))
        self.assertTrue(err.getvalue().startswith("AIDevWorkflow: "))
        self.assertNotIn("next action", err.getvalue())
        self.assertNotIn("A" * 36, err.getvalue())


class HookGuidanceTest(WorkflowTestCase):
    def reason(self, path: Path, session: str = "S1") -> str:
        out = self.hook("claude-pre-edit", self.edit_payload(path, session=session))
        data = json.loads(out)
        self.assertEqual(set(data), {"hookSpecificOutput"})
        inner = data["hookSpecificOutput"]
        self.assertEqual(set(inner), {"hookEventName", "permissionDecision", "permissionDecisionReason"})
        self.assertEqual((inner["hookEventName"], inner["permissionDecision"]), ("PreToolUse", "deny"))
        return str(inner["permissionDecisionReason"])

    def test_stage_denial_leads_with_the_task_action_and_keeps_the_reason(self) -> None:
        self.init()
        self.new_task("--agent", "claude-code", "--session", "S1")
        reason = self.reason(self.repo / "app.py")
        self.assertTrue(reason.startswith("Next safe action: "))
        self.assertIn("Reason: AIDevWorkflow task 'favorites' is in DISCOVERY; code may change only in IMPLEMENTATION", reason)
        self.assertIn("pause the task first", reason)

    def test_preflight_and_approval_denials(self) -> None:
        use_seed(self, "guidance-implementation", self.to_implementation)
        self.wf("resume", "favorites", "--agent", "claude-code", "--session", "S1")
        reason = self.reason(self.repo / "app.py")
        self.assertTrue(reason.startswith("Next safe action: Run `workflow.py preflight favorites"))
        lead = reason.split("Reason:")[0]
        self.assertIn("--agent claude-code --session <this session>", lead)
        self.assertNotIn("<you>", lead)
        self.assertIn("Reason: Run `workflow.py preflight favorites --agent claude-code --session <this session>`", reason)
        self.wf("preflight", "favorites", "--agent", "claude-code", "--session", "S1")
        self.write(".ai-dev-workflow/tasks/favorites/plan.md", FILLED_PLAN + "\nExtra line.\n")
        reason = self.reason(self.repo / "app.py")
        self.assertIn("renewed owner approval of plan.md", reason.split("Reason:")[0])
        self.assertIn("changed after", reason.split("Reason:")[1])

    def test_record_denials_have_specific_leads(self) -> None:
        use_seed(self, "guidance-implementation", self.to_implementation)
        self.wf("resume", "favorites", "--agent", "claude-code", "--session", "S1")
        self.wf("preflight", "favorites", "--agent", "claude-code", "--session", "S1")
        for rel, lead, cause in (("approved/plan.v1.md", "Do not edit approved snapshots", "Approved snapshots are immutable"),
                                 ("state.json", "Use a workflow.py command", "written by workflow.py only"),
                                 ("plan.md", "Move the task back a stage", "plan is approved and immutable")):
            reason = self.reason(self.task / rel)
            self.assertTrue(reason.startswith("Next safe action: " + lead), reason)
            self.assertIn(cause, reason)

    def test_invalid_or_secret_like_session_stays_denied_without_echoing_it(self) -> None:
        self.init()
        self.new_task("--agent", "claude-code", "--session", "S1")
        secret = "ghp_" + "B" * 36
        log = self.tmp / "hook.log"
        with mock.patch.dict(os.environ, {"AI_DEV_WORKFLOW_HOOK_LOG": str(log)}):
            reason = self.reason(self.repo / "app.py", session=secret)
        self.assertNotIn(secret, reason)
        self.assertNotIn("B" * 36, log.read_text(encoding="utf-8"))
        self.assertTrue(reason.startswith("Next safe action: "))
        self.assertIn("this session's id is not valid", reason)
        self.assertNotIn("B" * 36, (self.repo / ".ai-dev-workflow" / "ACTIVE").read_text(encoding="utf-8"))

    def test_unvalidatable_state_fails_closed_with_an_inspect_lead(self) -> None:
        self.init()
        self.new_task("--agent", "claude-code", "--session", "S1")
        (self.task / "state.json").write_text("{broken", encoding="utf-8")
        reason = self.reason(self.repo / "app.py")
        self.assertTrue(reason.startswith("Next safe action: Inspect ACTIVE"))
        self.assertIn("could not validate the active workflow", reason)

    def test_lead_failure_never_changes_the_decision(self) -> None:
        self.init()
        self.new_task("--agent", "claude-code", "--session", "S1")
        with mock.patch("aidw.agents.claude_hooks.guidance.build", side_effect=RuntimeError("boom")):
            reason = self.reason(self.repo / "app.py")
        self.assertTrue(reason.startswith("AIDevWorkflow task 'favorites' is in DISCOVERY"))

    def test_prompt_reminder_gives_the_same_action_before_stage_detail(self) -> None:
        self.init()
        self.new_task("--agent", "claude-code", "--session", "S1")
        out = self.hook("claude-prompt", {"session_id": "S1", "cwd": str(self.repo)})
        self.assertIn("Active task 'favorites'", out)
        self.assertIn("Next: Resolve before moving to DEPENDENCIES", out)
        self.assertIn("(Rules: re-read the skill's references/", out)
        self.assertLess(out.index("Next:"), out.index("Rules:"))



class ErrorValueTest(unittest.TestCase):
    def test_exit_code_and_message_of_the_error_object_are_unchanged(self) -> None:
        from aidw.errors import WorkflowError
        plain = WorkflowError("reason", code=2)
        self.assertEqual((str(plain), plain.code, plain.action), ("reason", 2, None))
        self.assertEqual(guidance.refusal_text(plain), "AIDevWorkflow: reason")
        led = WorkflowError("reason", action="Do X.")
        self.assertEqual(guidance.refusal_text(led), "AIDevWorkflow next action: Do X.\nAIDevWorkflow: reason")


if __name__ == "__main__":
    sys.exit(unittest.main())
