"""Focused regressions for D-049's remaining baseline security obligations."""
from __future__ import annotations

import contextlib
import ctypes
import inspect
import json
import unittest
from unittest import mock

from helpers import FILLED_SPEC, WorkflowTestCase
import test_evidence_v2
import test_evidence_and_outcomes
from aidw import api
from aidw.core import decisions, depth_policy, gates, staleness
from aidw.errors import WorkflowError
from aidw.store.engineering import EngineeringStore, META
from aidw.core.spec import condition_count_problems
from aidw.records.markdown import Doc
from aidw.records.parsers import audit_semantic_hash, proxy_warnings
from aidw.store import windows_logs as win


class InputBoundaries(WorkflowTestCase):
    def test_discovery_refuses_external_paths_and_repairs_only_selected_invalid_entries(self):
        self.init()
        self.new_task()
        path = self.task / "state.json"
        outside = "/Users/" + "fixture-person/notes.md"
        before = path.read_bytes()
        for value in (outside, "../outside", r"C:\Users" + r"\fixture-person\notes.md"):
            with self.subTest(value=value):
                out = self.wf("discover", "favorites", "--inspected", value, expect=1)
                self.assertNotIn(value, out)
                self.assertEqual(before, path.read_bytes())
        self.wf("discover", "favorites", "--inspected", str(self.repo / "app.py"))
        state = self.state()
        self.assertEqual(["app.py"], state["discovery"]["inspected"])
        state["discovery"]["inspected"].append(outside)
        path.write_text(json.dumps(state), encoding="utf-8")  # historical fixture
        self.wf("discover", "favorites", "--repair-index", "1", expect=1)
        self.wf("discover", "favorites", "--repair-index", "2")
        now = self.state()
        self.assertEqual(["app.py"], now["discovery"]["inspected"])
        self.assertEqual({"event": "discovery-repaired", "removed": 1, "replaced": 0},
                         {k: v for k, v in now["history"][-1].items() if k not in ("agent", "at")})
        for field in ("approvals", "baseline", "checks", "progress", "checkpoints"):
            self.assertEqual(state[field], now[field])

    def test_readiness_is_read_only_and_private_approval_document_never_freezes(self):
        self.init()
        self.new_task()
        self.to_specification()
        self.write(".ai-dev-workflow/tasks/favorites/spec.md", FILLED_SPEC)
        self.review_spec()
        self.wf("stage", "favorites", "SPEC_APPROVAL")
        path = self.task / "state.json"
        before = path.read_bytes()
        self.assertIn("Ready: yes", self.wf("approve", "favorites", "spec", "--check"))
        self.assertIn("owner's exact words", self.wf("decision", "favorites", "--check"))
        self.assertEqual(before, path.read_bytes())
        private = "/home/" + "fixture-person/file.md"
        self.write(".ai-dev-workflow/tasks/favorites/spec.md", FILLED_SPEC + "\n" + private)
        out = self.wf("approve", "favorites", "spec", "--evidence", "Fixture approval", expect=1)
        self.assertIn("private home path", out)
        self.assertNotIn(private, out)
        self.assertEqual(before, path.read_bytes())
        self.assertFalse(list((self.task / "approved").glob("*.md")))

    def test_gate_refuses_inconsistent_channel_or_snapshot_identity(self):
        self.init()
        self.new_task()
        self.to_specification()
        self.write(".ai-dev-workflow/tasks/favorites/spec.md", FILLED_SPEC)
        self.review_spec()
        self.wf("stage", "favorites", "SPEC_APPROVAL")
        self.wf("approve", "favorites", "spec", "--evidence", "Fixture approval")
        state = self.state()
        record = state["approvals"]["spec"]
        record.pop("channel", None)
        self.assertTrue(gates.approval_status(self.repo, state, "spec")[0])
        record["channel"] = "A1"
        self.assertIn("channel metadata", gates.approval_status(self.repo, state, "spec")[1])
        record["channel"] = "A0"
        record["snapshot"] = "../other-record.md"
        self.assertIn("snapshot metadata", gates.approval_status(self.repo, state, "spec")[1])
        self.assertIsNone(gates.approved_doc(self.repo, state, "spec"))

    def test_commit_mode_is_unchanged_after_setup_refusal(self):
        self.init()
        self.new_task()
        saved = self.repo / ".ai-dev-workflow"
        paths = (saved / "config.json", saved / ".gitignore", self.repo / ".git" / "info" / "exclude")
        before = [path.read_bytes() if path.exists() else None for path in paths]
        self.assertIn("--add-check needs", self.wf("init", "--update", "--commit", "none", "--add-check", "malformed", expect=1))
        self.assertEqual(before, [path.read_bytes() if path.exists() else None for path in paths])

    def test_allocation_guard_refusal_does_not_consume_engineering_id(self):
        store = EngineeringStore(self.repo)
        fields = {"statement": "An essential requirement", "source": "Fixture", "kind": "functional"}
        with self.assertRaisesRegex(WorkflowError, "fixture stop"):
            store.create("REQ", fields, guard=mock.Mock(side_effect=WorkflowError("fixture stop")))
        self.assertFalse((self.repo / META).exists())
        self.assertEqual("REQ-1", store.create("REQ", fields)["id"])

    def test_malformed_check_names_never_run_or_change_check_table(self):
        self.init()
        self.new_task()
        record = (self.task / "state.json").read_bytes()
        verification = (self.task / "verification.md").read_bytes()
        for name in ("bad|name", "bad\nname"):
            with self.subTest(name=name):
                self.assertIn("Check names", self.wf("run", "favorites", name, expect=1))
        self.assertEqual(record, (self.task / "state.json").read_bytes())
        self.assertEqual(verification, (self.task / "verification.md").read_bytes())


class WindowsAccess(unittest.TestCase):
    @staticmethod
    def verify(*, kind=0, mask=1, trustee="fixture-user", owner="fixture-user", attrs=0x10, status=0, valid=True,
               readable=True, entry=True, flags=0x10):
        acl = ctypes.create_string_buffer(8)
        ctypes.c_ushort.from_buffer(acl, 4).value = 1
        ace = ctypes.create_string_buffer(16)
        ctypes.c_ubyte.from_buffer(ace).value = kind
        ctypes.c_ubyte.from_buffer(ace, 1).value = flags
        ctypes.c_ushort.from_buffer(ace, 2).value = 16
        ctypes.c_uint32.from_buffer(ace, 4).value = mask

        def info(_handle, _kind, data, _size):
            data[0] = attrs
            return readable

        def security(_h, _type, _flags, owner_out, _group, dacl, _sacl, _descriptor):
            owner_out._obj.value = 1
            dacl._obj.value = ctypes.addressof(acl)
            return status

        def get_ace(_acl, _index, out):
            out._obj.value = ctypes.addressof(ace)
            return entry

        functions = {"GetFileInformationByHandleEx": info, "GetSecurityInfo": security,
                     "IsValidAcl": lambda _: valid, "GetAce": get_ace, "LocalFree": lambda _: None}
        with mock.patch.object(win, "_call", side_effect=lambda _lib, name, *_: functions[name]), mock.patch.object(
                win, "_sid", side_effect=lambda _a, _k, ptr: owner if ptr.value == 1 else trustee):
            return win._validate_handle(None, None, None, "fixture-user", True)

    def test_native_validation_accepts_only_established_acl_and_owner(self):
        self.verify()
        self.verify(trustee=win._SYSTEM)
        self.verify(kind=1, trustee="outsider")
        cases = ({"trustee": "outsider"}, {"trustee": ""}, {"owner": "outsider"}, {"kind": 5},
                 {"attrs": 0x410}, {"status": 5}, {"valid": False}, {"readable": False}, {"entry": False})
        for case in cases:
            with self.subTest(case=case), self.assertRaises(win.UnsafeLogAccess):
                self.verify(**case)


    def test_acl_faults_detect_individual_native_guards_removed(self):
        source = inspect.getsource(win._validate_handle)
        cases = (
            ("not info(handle, 9, attr, ctypes.sizeof(attr)) or ",
             "(info(handle, 9, attr, ctypes.sizeof(attr)) and False) or ", {"readable": False}),
            (" or attr[0] & 0x400", "", {"attrs": 0x410}),
            (" or not valid_acl(dacl)", "", {"valid": False}),
            ("if owner_sid not in allowed:", "if False:", {"owner": "outsider"}),
            ("_validate_grant(kind, mask, sid, allowed)", "pass", {"trustee": "outsider"}),
        )
        for before, after, fixture in cases:
            with self.subTest(guard=before):
                self.assertIn(before, source)
                with self.assertRaises(win.UnsafeLogAccess):
                    self.verify(**fixture)
                namespace = dict(vars(win), _call=lambda *args: win._call(*args),
                                 _sid=lambda *args: win._sid(*args))
                exec(compile(source.replace(before, after, 1), "<acl-guard-regression>", "exec"), namespace)
                with mock.patch.object(win, "_validate_handle", namespace["_validate_handle"]):
                    self.verify(**fixture)

    def test_owner_rights_are_compared_against_the_validated_owner(self):
        grants, _ = self.verify(trustee="S-1-3-4", mask=3)
        self.assertEqual({"fixture-user": 3}, grants)
        with self.assertRaisesRegex(win.UnsafeLogAccess, "beyond the account profile"):
            win._profile_limit(grants, {"fixture-user": 1})
        with self.assertRaisesRegex(win.UnsafeLogAccess, "creator-owner"):
            self.verify(trustee="S-1-3-0")
        self.assertEqual(({}, 0), self.verify(trustee="S-1-3-0", flags=0x08))

    def test_profile_comparison_cannot_use_a_child_deny_to_justify_a_broader_allow(self):
        with mock.patch.object(win, "_library"), mock.patch.object(win, "_current_user", return_value="user"), (
            mock.patch.object(win, "_call", return_value=mock.Mock(return_value=1))
        ), mock.patch.object(win, "_validate_handle", return_value=({"user": 3}, 2)):
            with win.protected_path("profile", directory=True) as (_, rights):
                self.assertEqual({"user": 1}, rights)
            with self.assertRaisesRegex(win.UnsafeLogAccess, "beyond the account profile"):
                with win.protected_path("child", directory=True, profile=rights):
                    self.fail("A deny cannot establish the narrower grant.")

    def test_replaced_file_does_not_reach_log_record(self):
        with mock.patch.object(win, "protected_path", return_value=contextlib.nullcontext((1, {}))), mock.patch.object(
                win, "_library"), mock.patch.object(win, "_identity", return_value=(7, 8, 9)):
            with self.assertRaisesRegex(win.UnsafeLogAccess, "changed during publication"):
                win.validate_published("log", (7, 8, 10), {})


class LogLifecycle(test_evidence_v2.EvidenceCase):
    def test_keep_log_refuses_record_only_and_baseline_runs_before_execution(self):
        self.to_testing()
        state = (self.task / "state.json").read_bytes()
        with mock.patch.object(api, "execute") as command:
            for options in (("--baseline",), ("--blocked", "fixture"), ("--not-applicable", "fixture")):
                with self.subTest(options=options):
                    self.assertIn("--keep-log requires", self.wf(
                        "run", "favorites", "unit", "--keep-log", *options, expect=1))
            command.assert_not_called()
        self.assertEqual(state, (self.task / "state.json").read_bytes())
        self.assertFalse(self.log_directory().exists())

    def test_interrupted_result_write_discards_log(self):
        self.to_testing()
        state = (self.task / "state.json").read_bytes()
        with mock.patch.object(api, "save_state", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                api.run_check(repo=self.repo, task="favorites", check="unit", agent="test-agent", keep_log=True)
        self.assertEqual(state, (self.task / "state.json").read_bytes())
        self.assertEqual([], list(self.log_directory().glob("*.log")))

    def test_final_metadata_failure_preserves_durable_verdict_and_pending_reference(self):
        self.to_testing()
        save = api.save_state
        count = 0

        def fail_final_save(*args, **kwargs):
            nonlocal count
            count += 1
            if count == 2:
                raise OSError("private fixture location")
            return save(*args, **kwargs)

        with mock.patch.object(api, "save_state", side_effect=fail_final_save):
            out = self.wf("run", "favorites", "unit", "--keep-log")
        self.assertIn("publication did not finish", out)
        self.assertNotIn("private fixture location", out)
        self.assertEqual("passed", self.last()["status"])
        self.assertTrue(self.last()["log"]["pending"])

    def test_input_change_during_run_cannot_publish_a_log(self):
        self.to_testing()
        real_execute = api.execute

        def execute_then_change(*args, **kwargs):
            result = real_execute(*args, **kwargs)
            self.write("app.py", "pass\n")
            return result

        with mock.patch.object(api, "execute", side_effect=execute_then_change), mock.patch.object(api, "prepare_log") as log:
            self.assertIn("Verification inputs changed", self.wf("run", "favorites", "unit", "--keep-log", expect=1))
            log.assert_not_called()
        self.assertFalse(self.log_directory().exists())


class DecisionProvenance(unittest.TestCase):
    def test_listing_tracks_the_exact_presented_content(self):
        record = {"id": "ADR-0001", "family": "ADR", "schema": 1, "refs": [],
                  "fields": {"class": "delegated", "problem": "Before"}, "body": ""}
        record["fields"]["listed_at_gate"] = {"scope": "set:fixture", "at": "now",
                                               "digest": decisions.presented_digest(record)}
        self.assertTrue(decisions.listing_current(record))
        record["fields"]["problem"] = "Changed"
        self.assertFalse(decisions.listing_current(record))
        self.assertEqual([record], decisions.awaiting_veto([record]))

    def test_newest_covering_receipt_wins_across_scopes_in_the_same_second(self):
        member = {"target": "decision:ADR-0001", "revision": "test-revision"}
        old = {"scope": "set:z", "history": [{"members": [member], "at": "2026-12-11T12:00:00Z", "version": 8}]}
        new = {"scope": "set:a", "history": [{"members": [member], "at": "2026-12-11T12:00:00.000001Z", "version": 1}]}
        self.assertEqual(("set:a", 1), staleness._covering({"id": "ADR-0001", "revision": "test-revision"}, [old, new]))


class DepthReadiness(unittest.TestCase):
    def test_all_required_depth_fields_are_checked_with_the_same_gate_policy(self):
        from pathlib import Path

        root = Path.cwd()
        for level in ("L0", "L1", "L2", "L3"):
            state = {"id": "fixture", "depth": {"resolved": level}}
            for name in ("spec", "plan"):
                labels = [label for minimum, target, label, _ in depth_policy.RULES
                          if minimum <= level and target == name]
                content = "\n".join(f"**{label}:** Real fixture reasoning." for label in labels)
                self.assertEqual([], depth_policy.problems(root, state, name, content=content))
                for label in labels:
                    with self.subTest(level=level, document=name, missing=label):
                        malformed = content.replace(f"**{label}:** Real fixture reasoning.",
                                                    f"**{label}:** `placeholder`")
                        self.assertEqual(1, len(depth_policy.problems(root, state, name, content=malformed)))


class EvidenceMeaning(unittest.TestCase):
    def test_count_requires_distinct_eligible_ids_and_recorded_rows(self):
        doc = Doc("- **FR-1:** Release verification count: 2.")
        eligible = {"AC-1", "AC-2"}
        self.assertTrue(condition_count_problems(doc, eligible, {"FR-1": ["AC-1", "AC-1"]}))
        mapping = {"FR-1": ["AC-1", "AC-2"]}
        rows = {"AC-1": {"status": "Passed", "evidence": "smoke test"}}
        self.assertTrue(condition_count_problems(doc, eligible, mapping, rows))
        self.assertEqual(1, len(proxy_warnings(rows)))
        rows["AC-2"] = {"status": "Not Verified", "evidence": "No real device"}
        self.assertFalse(condition_count_problems(doc, eligible, mapping, rows))
        self.assertEqual("Passed", rows["AC-1"]["status"])

    def test_audit_semantics_ignore_formatting_but_not_mixed_or_substantive_edits(self):
        header = "| ID | Severity | Finding | Disposition | Notes |\n|---|---|---|---|---|\n"
        raw = header + "| F-1 | Minor | Example | FIXED (tests passed) | |\n"
        corrected = header + "| F-1 | Minor | Example | Fixed | tests passed |\n"
        self.assertEqual(audit_semantic_hash(raw), audit_semantic_hash(corrected))
        for after in (corrected.replace("Example", "New finding"), corrected.replace("Fixed", "Open"),
                      corrected.replace("tests passed", "tests failed")):
            self.assertNotEqual(audit_semantic_hash(raw), audit_semantic_hash(after))


class BaselineEvidence(WorkflowTestCase):
    def _run_baseline(self):
        from helpers import PY

        self.init(checks=[{"id": "analyze", "command": f'"{PY}" -c "print(\'No issues found!\')"',
                           "parser": "dart-analyzer", "required": True}])
        test_evidence_and_outcomes.EvidenceTest._advance_to_implementation(self)
        self.wf("run", "favorites", "analyze", "--baseline")
        return self.state()["checks"][-1]

    def assert_baseline_record(self, latest):
        self.assertEqual("baseline", latest["kind"])
        excluded = {"environment", "output_sha256", "output_bytes", "output_truncated", "log"}
        self.assertFalse(excluded.intersection(latest))

    def test_baseline_through_run_has_no_evidence_v2_fields(self):
        self.assert_baseline_record(self._run_baseline())

    def test_baseline_regression_detects_removed_guard(self):
        with mock.patch.object(api, "_records_process_evidence", side_effect=lambda started, _: started):
            with self.assertRaises(AssertionError):
                self.assert_baseline_record(self._run_baseline())
