"""Approval receipt encoding, SSHSIG parsing and lifecycle integrity."""
from __future__ import annotations

import base64
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import hashlib
import json
import struct
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from helpers import FILLED_PLAN, FILLED_SPEC, ROOT, WorkflowTestCase
from aidw import api
from aidw.core import evidence as ev
from aidw.core.gates import approval_status, check_freshness, forward_problems, matrix_context
from aidw.errors import WorkflowError
from aidw.infra import approval_ssh
from aidw.infra.process import run_process
from aidw.records import approval_receipts as wire
from aidw.store.approval_trust import parse_registry
from aidw.store.config import load_config


def ssh_string(data):
    return struct.pack(">I", len(data)) + data


def fixture(*, hardware=False, flags=1, namespace=wire.NAMESPACE):
    kind = (wire.SECURITY_KEY if hardware else wire.ED25519).encode()
    key = ssh_string(kind) + ssh_string(bytes(range(32)))
    inner = ssh_string(kind) + ssh_string(bytes(64))
    if hardware:
        key += ssh_string(b"ssh:aidw-fixture")
        inner += bytes([flags]) + struct.pack(">I", 42)
    data = b"SSHSIG" + struct.pack(">I", 1) + ssh_string(key) + ssh_string(namespace.encode())
    data += ssh_string(b"") + ssh_string(b"sha512") + ssh_string(inner)
    encoded = base64.b64encode(data).decode("ascii")
    lines = [encoded[i:i + 70] for i in range(0, len(encoded), 70)]
    return "\n".join(["-----BEGIN SSH SIGNATURE-----", *lines, "-----END SSH SIGNATURE-----", ""])


def target(document="spec"):
    return {"schema": 1, "repo_scope": "project-1", "task": "favorites", "document": document, "version": 1,
            "document_sha256": "1" * 64, "challenge": "2" * 64, "baseline": None, "plan_binding": None}


class ReceiptWireTest(unittest.TestCase):
    def test_canonical_vector_preserves_owner_words(self):
        intent = target()
        armor = fixture()
        parsed = wire.read_signature(armor)
        meta = {"principal": "owner", "key_fingerprint": parsed.fingerprint}
        quote = "أوافق\n"
        result = wire.payload(intent, "A2", meta, quote)
        expected = ('{"baseline":null,"challenge":"' + "2" * 64
                    + '","channel":"A2","document":"spec","document_sha256":"' + "1" * 64
                    + '","evidence_sha256":"' + hashlib.sha256(quote.encode("utf-8")).hexdigest()
                    + '","key_fingerprint":"' + parsed.fingerprint
                    + '","plan_binding":null,"principal":"owner","repo_scope":"project-1",'
                      '"schema":1,"task":"favorites","version":1}')
        self.assertEqual(result, expected)
        self.assertNotEqual(result, wire.payload(intent, "A2", meta, quote.strip()))

    def test_reject_duplicate_fields_wrong_namespace_and_noncanonical_armor(self):
        with self.assertRaisesRegex(WorkflowError, "malformed"):
            wire.parse_object('{"a":1,"a":2}', 128, "Request")
        for armor in (fixture(namespace="other"), fixture().strip(), fixture() + "x", "x" * (wire.MAX_ARMOR + 1)):
            with self.subTest(armor=armor[:12]), self.assertRaises(WorkflowError):
                wire.read_signature(armor)

    def test_hardware_presence_is_parsed_but_not_trusted_without_verification(self):
        self.assertTrue(wire.read_signature(fixture(hardware=True)).user_present)
        self.assertFalse(wire.read_signature(fixture(hardware=True, flags=0)).user_present)
        self.assertFalse(wire.read_signature(fixture()).user_present)

    def test_legacy_record_shape_and_downgrade_with_signature(self):
        self.assertEqual(wire.approval_record_problems({"evidence": "old"}), [])
        self.assertEqual(wire.approval_record_problems({"channel": "A1", "approved_by": "unverified operator"}), [])
        self.assertTrue(wire.approval_record_problems({"channel": "A2"}))
        self.assertTrue(wire.approval_record_problems({"channel": "A0", "signature": {}}))

    def test_plan_includes_existing_decision_classes_and_needs_unique_order(self):
        intent = target("plan")
        decisions = [{"id": "ADR-1", "class": "delegated", "revision": "3" * 64},
                     {"id": "ADR-2", "class": "consequential", "revision": "4" * 64,
                      "scope": "decisions:release", "version": 2}]
        intent["plan_binding"] = {"spec_version": 1, "spec_sha256": "5" * 64, "decisions": decisions}
        self.assertTrue(wire.valid_intent(intent))
        decisions.reverse()
        self.assertFalse(wire.valid_intent(intent))


class ReceiptLifecycleTest(WorkflowTestCase):
    def setUp(self):
        super().setUp()
        self.init()
        self.new_task()
        self.to_specification()
        self.write(".ai-dev-workflow/tasks/favorites/spec.md", FILLED_SPEC)
        self.review_spec()
        self.wf("stage", "favorites", "SPEC_APPROVAL")
        self.key_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.key_dir.cleanup)
        key_dir = Path(self.key_dir.name).resolve()
        self.private = key_dir / "ephemeral"
        tool = approval_ssh.executable()
        result = run_process([str(tool), "-t", "ed25519", "-q", "-N", "", "-f", str(self.private)],
                             cwd=key_dir, env=approval_ssh._environment(tool, key_dir), timeout=10)
        self.assertTrue(approval_ssh._completed(result))
        label, public_key, *_ = self.private.with_suffix(".pub").read_text().split()
        self.fingerprint = wire.key_fingerprint(base64.b64decode(public_key))
        self.trust = {"schema": 1, "namespace": wire.NAMESPACE, "checkouts": {str(self.repo.resolve()): "fixture"},
                      "revoked_fingerprints": [], "signers": [
                          {"repo_scope": "fixture", "principal": "owner", "fingerprint": self.fingerprint,
                           "public_key": f"{label} {public_key}", "custody": "owner-passphrase"}]}
        self.addCleanup(patch.stopall)
        patch("aidw.store.approval_trust.load_registry", side_effect=self.registry).start()

    def registry(self):
        return parse_registry(wire.canonical(self.trust).encode("ascii"))

    def prepare(self, doc="spec", **kwargs):
        return api.receipt_prepare(repo=self.repo, task="favorites", document=doc, agent="codex", **kwargs)

    def response(self, intent, *, evidence="Owner approves these bytes."):
        signature = {"schema": 1, "challenge": intent["challenge"], "principal": "owner",
                     "key_fingerprint": self.fingerprint}
        signature["armor"] = approval_ssh.sign_message(wire.payload(intent, "A2", signature, evidence),
                                                        self.private, wire.NAMESPACE, None)
        return {"schema": 1, "intent": intent, "channel": "A2", "signature": signature, "evidence": evidence}

    def record(self, response, doc="spec"):
        return api.receipt_import(repo=self.repo, task="favorites", document=doc, agent="codex",
                                  response=wire.canonical(response))

    def signed_pair(self):
        request = self.prepare()
        self.record(self.response(request["intent"]))
        self.write(".ai-dev-workflow/tasks/favorites/plan.md", FILLED_PLAN)
        self.wf("stage", "favorites", "PLAN_APPROVAL")
        self.record(self.response(self.prepare("plan")["intent"]), "plan")

    def test_spec_and_plan_share_writer_and_keep_current_pair(self):
        self.signed_pair()
        state = self.state()
        self.assertEqual(state["stage"], "IMPLEMENTATION")
        self.assertNotIn("approval_intent", state)
        self.assertEqual(state["approvals"]["spec"]["evidence"], "Owner approves these bytes.")
        self.assertEqual(ev.approval_pair(state), [state["approvals"][doc]["sha256"] for doc in ("spec", "plan")])
        self.assertEqual(state["approvals"]["plan"]["spec_version"], state["approvals"]["spec"]["version"])
        result = api.check_records(repo=self.repo, task="favorites", required_signed=["spec", "plan"])
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["approval_channels"], ["spec: A2 verified signed receipt", "plan: A2 verified signed receipt"])

    def test_exact_evidence_and_consumed_or_superseded_request(self):
        first = self.prepare()
        self.assertEqual(first, self.prepare())
        second = self.prepare(renew=True)
        self.assertNotEqual(first["intent"]["challenge"], second["intent"]["challenge"])
        with self.assertRaisesRegex(WorkflowError, "superseded"):
            self.record(self.response(first["intent"]))
        response = self.response(second["intent"], evidence="  أوافق على هذا النص.  ")
        self.record(response)
        self.assertEqual(self.state()["approvals"]["spec"]["evidence"], response["evidence"])
        with self.assertRaisesRegex(WorkflowError, "consumed"):
            self.record(response)

    def test_wrong_key_evidence_binding_and_bounded_input(self):
        response = self.response(self.prepare()["intent"])
        before = (self.task / "state.json").read_bytes()
        wrong_fingerprint = deepcopy(response)
        wrong_fingerprint["signature"]["key_fingerprint"] = "SHA256:" + "a" * 43
        for invalid in ({**response, "evidence": "Different words"}, wrong_fingerprint,
                        {**response, "signature": {}}, {**response, "intent": {**response["intent"], "task": "other"}},
                        {**response, "intent": {**response["intent"], "version": True}}):
            with self.subTest(case=list(invalid)), self.assertRaises(WorkflowError):
                self.record(invalid)
        self.assertEqual((self.task / "state.json").read_bytes(), before)
        self.assertFalse(list((self.task / "approved").glob("*.md")))

    def test_normalized_raw_change_or_orphan_requires_fresh_request(self):
        spec = self.task / "spec.md"
        original = FILLED_SPEC.encode("utf-8")
        spec.write_bytes(original)
        response = self.response(self.prepare()["intent"])
        spec.write_bytes(original.replace(b"\n", b"\r\n"))
        with self.assertRaisesRegex(WorkflowError, "context changed"):
            self.record(response)
        response = self.response(self.prepare()["intent"])
        version = response["intent"]["version"]
        snapshot = self.task / "approved" / f"spec.v{version}.md"
        snapshot.parent.mkdir(exist_ok=True)
        snapshot.write_text("interrupted snapshot", encoding="utf-8")
        with self.assertRaisesRegex(WorkflowError, "context changed"):
            self.record(response)
        self.assertEqual(self.prepare()["intent"]["version"], version + 1)

    def test_a0_stays_legacy_and_cannot_satisfy_protected_target(self):
        self.wf("approve", "favorites", "spec", "--evidence", "Approve spec")
        self.assertTrue(api.check_records(repo=self.repo, task="favorites")["ok"])
        result = api.check_records(repo=self.repo, task="favorites", required_signed=["spec"])
        self.assertFalse(result["ok"])
        self.assertIn("verified A2 or A3", result["errors"][0])
        self.assertIn("verified A2 or A3", self.wf("check", "favorites", "--require-signed", "spec", expect=1))
        self.assertIn("explicit task", self.wf("check", "--require-signed", "plan", expect=1))

    def test_revocation_blocks_approval_and_close_independently_of_check_freshness(self):
        self.signed_pair()
        self.implement_and_test()
        state = self.state()
        cfg = load_config(self.repo)
        pair = ev.approval_pair(state)
        fingerprint = matrix_context(self.repo, state, cfg)
        self.trust["revoked_fingerprints"] = [self.fingerprint]
        self.assertIn("revoked", approval_status(self.repo, state, "spec")[1])
        self.assertEqual(pair, ev.approval_pair(state))
        self.assertEqual(fingerprint, matrix_context(self.repo, state, cfg))
        self.assertEqual([freshness for _, _, freshness in check_freshness(self.repo, state, cfg)], ["fresh"])
        self.assertIn("revoked", " ".join(forward_problems(self.repo, state, cfg, "TESTING")))
        self.assertEqual(api.outcome(repo=self.repo, task="favorites")["max"], "Blocked")
        self.wf("stage", "favorites", "FINAL_REPORT", "--reason", "test")
        with patch("aidw.api.parse_report", return_value={"problems": [], "status": "Blocked"}):
            with self.assertRaisesRegex(WorkflowError, "Closing requires"):
                api.close(repo=self.repo, task="favorites", agent="codex")

    def test_competing_imports_consume_one_intent(self):
        response = self.response(self.prepare()["intent"])
        def attempt():
            try:
                self.record(response)
                return True
            except WorkflowError as exc:
                self.assertIn("consumed", str(exc))
                return False
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(lambda _: attempt(), range(2))), [False, True])
        self.assertEqual(self.state()["approvals"]["spec"]["version"], 1)

    def test_unconfirmed_save_never_leaves_a_second_path_to_the_same_version(self):
        request = self.prepare()
        response = self.response(request["intent"])
        with patch("aidw.api.save_state", side_effect=OSError("private diagnostics")):
            with self.assertRaisesRegex(WorkflowError, "Inspect task status") as caught:
                self.record(response)
        self.assertNotIn("private diagnostics", str(caught.exception))
        self.assertFalse(self.state()["approvals"].get("spec"))
        self.assertEqual(self.prepare()["intent"]["version"], 2)
        with self.assertRaises(WorkflowError):
            self.record(response)

    def test_ci_uses_trusted_verifier_and_registry_on_candidate_data(self):
        self.signed_pair()
        # The test runner imports the verified engine outside the fixture repository.
        # Candidate tool, trust and repository paths cannot replace that execution context.
        self.write("skills/ai-dev-workflow/scripts/workflow.py", "raise SystemExit(97)\n")
        self.write(".ai-dev-workflow/approval-trust.json", wire.canonical(self.trust))
        with patch.dict("os.environ", {"AIDW_APPROVAL_TRUST": str(self.repo / ".ai-dev-workflow/approval-trust.json")}):
            self.assertIn("records are consistent", self.wf("check", "favorites", "--require-signed", "spec",
                                                           "--require-signed", "plan"))
            self.trust["revoked_fingerprints"] = [self.fingerprint]
            self.assertIn("revoked", self.wf("check", "favorites", "--require-signed", "spec",
                                             "--require-signed", "plan", expect=1))

    def test_prerequisite_spec_is_revalidated_after_signature_subprocess(self):
        self.record(self.response(self.prepare()["intent"]))
        self.write(".ai-dev-workflow/tasks/favorites/plan.md", FILLED_PLAN)
        self.wf("stage", "favorites", "PLAN_APPROVAL")
        response = self.response(self.prepare("plan")["intent"])
        original = approval_ssh.verify_message

        def verify(message, *args):
            original(message, *args)
            if '"document":"plan"' in message:
                self.write(".ai-dev-workflow/tasks/favorites/spec.md", FILLED_SPEC + "\nchanged\n")

        with patch.object(approval_ssh, "verify_message", side_effect=verify):
            with self.assertRaisesRegex(WorkflowError, "spec document changed"):
                self.record(response, "plan")
        self.assertEqual(self.state()["stage"], "PLAN_APPROVAL")
        self.assertFalse(self.state()["approvals"].get("plan"))
        self.assertFalse(list((self.task / "approved").glob("plan.*")))

    def test_signed_gate_has_no_unbounded_artifact_read(self):
        self.signed_pair()
        state = self.state()
        with patch("aidw.core.gates.sha256_file", side_effect=AssertionError("unbounded digest read")), patch(
                "aidw.core.gates.read_text", side_effect=AssertionError("unbounded artifact read")):
            self.assertTrue(approval_status(self.repo, state, "plan")[0])

    def test_synthetic_a3_import_needs_signed_presence_and_labels_its_channel(self):
        fixture_data = json.loads((ROOT / "tests/fixtures/approval-receipt-a3.json").read_text(encoding="utf-8"))
        key_blob = base64.b64decode(fixture_data["key_blob"])
        fingerprint = wire.key_fingerprint(key_blob)
        self.trust["signers"] = [{"repo_scope": "fixture", "principal": "owner", "fingerprint": fingerprint,
                                  "public_key": wire.SECURITY_KEY + " " + fixture_data["key_blob"],
                                  "custody": "owner-hardware"}]
        with patch("aidw.api.secrets.token_hex", return_value=fixture_data["intent"]["challenge"]):
            intent = self.prepare()["intent"]
        self.assertEqual(intent, fixture_data["intent"])
        response = {"schema": 1, "intent": intent, "channel": "A3", "evidence": fixture_data["evidence"],
                    "signature": {"schema": 1, "challenge": intent["challenge"], "principal": "owner",
                                  "key_fingerprint": fingerprint, "armor": fixture_data["no_presence"]}}
        with self.assertRaisesRegex(WorkflowError, "user presence"):
            self.record(response)
        response["signature"]["armor"] = fixture_data["presence"]
        self.record(response)
        report = api.check_records(repo=self.repo, task="favorites", required_signed=["spec"])
        self.assertTrue(report["ok"], report)
        self.assertIn("spec: A3 verified receipt with authenticator presence", report["approval_channels"])
