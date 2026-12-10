"""Synthetic crypto and trust-root permission coverage. No physical authenticator."""
from __future__ import annotations

import base64
from dataclasses import replace
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from helpers import ROOT
from aidw.core.approval_trust import _eligible_signature, check_encrypted_key
from aidw.errors import WorkflowError
from aidw.infra import approval_platform, approval_ssh
from aidw.infra.process import ProcessResult, run_process
from aidw.records import approval_receipts as wire
from aidw.store.approval_trust import EnrolledKey, parse_registry


class TrustRegistryTest(unittest.TestCase):
    def setUp(self):
        raw = json.loads((ROOT / "tests/fixtures/approval-receipt-a3.json").read_text())
        self.raw = raw
        key = base64.b64decode(raw["key_blob"])
        self.fingerprint = wire.key_fingerprint(key)
        self.root = Path.cwd().resolve()
        self.data = {"schema": 1, "namespace": wire.NAMESPACE, "checkouts": {str(self.root): "project"},
                     "revoked_fingerprints": [], "signers": [
                         {"repo_scope": "project", "principal": "owner", "fingerprint": self.fingerprint,
                          "public_key": wire.SECURITY_KEY + " " + raw["key_blob"], "custody": "owner-hardware"}]}

    def registry(self):
        return parse_registry(wire.canonical(self.data).encode("ascii"))

    def test_registry_rejects_missing_revoke_list_and_unbound_roots(self):
        registry = self.registry()
        self.assertEqual(registry.scope_for(self.root), "project")
        with self.assertRaisesRegex(WorkflowError, "not bound"):
            registry.scope_for(self.root / "elsewhere")
        del self.data["revoked_fingerprints"]
        with self.assertRaises(WorkflowError):
            self.registry()

    def test_revoked_or_misclassified_key_refused(self):
        registry = self.registry()
        with self.assertRaisesRegex(WorkflowError, "custody"):
            registry.eligible("project", "owner", self.fingerprint, "A2")
        self.data["revoked_fingerprints"] = [self.fingerprint]
        with self.assertRaisesRegex(WorkflowError, "revoked"):
            self.registry().eligible("project", "owner", self.fingerprint, "A3")
        self.data["signers"][0]["custody"] = "agent-accessible"
        with self.assertRaises(WorkflowError):
            self.registry()

    def test_a3_fixture_verifies_signed_presence_without_hardware(self):
        key = self.registry().eligible("project", "owner", self.fingerprint, "A3")
        _eligible_signature(self.raw["presence"], key)
        approval_ssh.verify_message(self.raw["message"], self.raw["presence"], key.principal,
                                    key.public_key, wire.NAMESPACE)
        # OpenSSH validates crypto even for a genuine no-touch payload. The approval policy refuses it.
        approval_ssh.verify_message(self.raw["message"], self.raw["no_presence"], key.principal,
                                    key.public_key, wire.NAMESPACE)
        with self.assertRaisesRegex(WorkflowError, "user presence"):
            _eligible_signature(self.raw["no_presence"], key)
        with self.assertRaises(WorkflowError):
            approval_ssh.verify_message(self.raw["message"] + ".", self.raw["presence"], key.principal,
                                        key.public_key, wire.NAMESPACE)


class ApprovalProcessTest(unittest.TestCase):
    def test_real_synthetic_a2_signature_and_encryption_requirement(self):
        tool = approval_ssh.executable()
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            key = root / "ephemeral"
            generated = run_process([str(tool), "-t", "ed25519", "-q", "-N", "", "-f", str(key)],
                                    cwd=root, env=approval_ssh._environment(tool, root), timeout=10)
            self.assertTrue(approval_ssh._completed(generated))
            with self.assertRaisesRegex(WorkflowError, "passphrase-encrypted"):
                check_encrypted_key(key)
            label, public, *_ = key.with_suffix(".pub").read_text().split()
            armor = approval_ssh.sign_message("synthetic A2 fixture", key, wire.NAMESPACE, None)
            enrolled = EnrolledKey("test", "owner", wire.key_fingerprint(base64.b64decode(public)),
                                   f"{label} {public}", "A2")
            _eligible_signature(armor, enrolled)
            approval_ssh.verify_message("synthetic A2 fixture", armor, "owner", enrolled.public_key, wire.NAMESPACE)

    def test_structured_runner_failures_are_not_success(self):
        result = ProcessResult(0, None, False, False, False, None, "", False, 0, None, 0.1)
        for variant in (replace(result, timed_out=True), replace(result, cleanup_failed=True),
                        replace(result, leftover_terminated=True), replace(result, signal=9),
                        replace(result, output_truncated=True), replace(result, error="private")):
            with self.assertRaises(WorkflowError) as caught:
                approval_ssh._completed(variant)
            self.assertNotIn("private", str(caught.exception))
        self.assertFalse(approval_ssh._completed(replace(result, returncode=1)))

    def test_windows_acl_masks_refuse_untrusted_write_or_uncertain_acl(self):
        def safe(ace_type, flags, mask, sid):
            return approval_platform._ace_is_safe(ace_type, flags, mask, sid,
                                                  approval_platform._ADMIN_SIDS, approval_platform._REGISTRY_WRITE)
        admin = "S-1-5-32-544"
        everyone = "S-1-1-0"
        self.assertTrue(safe(0, 0, 0x20019, everyone))
        self.assertTrue(safe(0, 0, 0xF003F, admin))
        self.assertTrue(safe(1, 0, 0xF003F, everyone))
        self.assertTrue(safe(0, 0x02, 0xF003F, "S-1-3-0"))
        self.assertTrue(safe(0, 0x03, 0x1F01FF, "S-1-3-4"))
        for bit in (2, 4, 0x20, 0x10000, 0x40000, 0x80000, 0x40000000, 0x10000000):
            self.assertFalse(safe(0, 0, bit, everyone))
        self.assertFalse(safe(5, 0, 0x20019, admin))

    @unittest.skipUnless(os.name == "posix", "POSIX native handle check")
    def test_protected_file_refuses_symlink_or_writable_ancestry(self):
        tool = approval_ssh.executable()
        with approval_platform.protected_posix_file(tool) as fd:
            self.assertEqual(os.fstat(fd).st_uid, 0)
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            link = root / "link"
            link.symlink_to(tool)
            with self.assertRaises((WorkflowError, OSError)):
                with approval_platform.protected_posix_file(link):
                    self.fail("an untrusted path was accepted")

    def test_windows_registry_absent_or_unverifiable_is_closed(self):
        with patch("aidw.store.approval_trust.os.name", "nt"), patch(
                "aidw.store.approval_trust.read_windows_trust", side_effect=OSError):
            from aidw.store.approval_trust import load_registry
            with self.assertRaisesRegex(WorkflowError, "unsafe"):
                load_registry()

    @unittest.skipUnless(os.name == "nt", "Windows native registry ACL check")
    def test_native_registry_accepts_admin_root_and_rejects_user_write(self):
        import ctypes
        from ctypes import wintypes
        import uuid
        import winreg

        name = "AIDevWorkflow-Approval-Test-" + uuid.uuid4().hex
        key_path = "SOFTWARE\\" + name
        access = winreg.KEY_READ | winreg.KEY_WRITE | winreg.KEY_WOW64_64KEY | 0xC0000
        try:
            handle = winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, key_path, 0, access)
        except PermissionError:
            if os.environ.get("GITHUB_ACTIONS") == "true":
                self.fail("Windows CI cannot provision the administrator-owned registry fixture.")
            self.skipTest("An elevated Windows test runner is needed for the HKLM fixture.")
        try:
            with handle:
                advapi = approval_platform._windows_library("advapi32")
                kernel = approval_platform._windows_library("kernel32")
                ptr = ctypes.c_void_p
                convert = approval_platform._function(
                    advapi, "ConvertStringSecurityDescriptorToSecurityDescriptorW", wintypes.BOOL,
                    ctypes.c_wchar_p, wintypes.DWORD, ctypes.POINTER(ptr), ptr)
                set_security = approval_platform._function(
                    advapi, "RegSetKeySecurity", wintypes.LONG, ptr, wintypes.DWORD, ptr)
                free = approval_platform._function(kernel, "LocalFree", ptr, ptr)

                def grant(users):
                    descriptor = ptr()
                    sddl = "O:BAG:BAD:P(A;;KA;;;SY)(A;;KA;;;BA)(A;;" + users + ";;;BU)"
                    self.assertTrue(convert(sddl, 1, ctypes.byref(descriptor), None))
                    try:
                        self.assertEqual(set_security(ptr(int(handle)), 0x80000005, descriptor), 0)
                    finally:
                        free(descriptor)

                winreg.SetValueEx(handle, approval_platform.WINDOWS_TRUST_VALUE, 0, winreg.REG_BINARY, b"{}")
                grant("KR")
                self.assertEqual(approval_platform._read_windows_registry(("SOFTWARE", name), 128), b"{}")
                grant("KA")
                with self.assertRaisesRegex(WorkflowError, "unsafe"):
                    approval_platform._read_windows_registry(("SOFTWARE", name), 128)
        finally:
            winreg.DeleteKeyEx(winreg.HKEY_LOCAL_MACHINE, key_path, winreg.KEY_WOW64_64KEY, 0)

    @unittest.skipUnless(os.name == "posix", "POSIX owner prompt rehearsal")
    def test_a2_encrypted_key_repeats_owner_prompt_with_c5(self):
        tool = approval_ssh.executable()
        with tempfile.TemporaryDirectory() as name:
            root = Path(name).resolve()
            key, prompt, marker = root / "encrypted", root / "prompt", root / "touches"
            phrase = "synthetic-fixture-phrase"
            result = run_process([str(tool), "-t", "ed25519", "-q", "-N", phrase, "-f", str(key)],
                                 cwd=root, env=approval_ssh._environment(tool, root), timeout=10)
            self.assertTrue(approval_ssh._completed(result))
            check_encrypted_key(key)
            prompt.write_text(f"#!/bin/sh\nprintf x >> '{marker}'\nprintf '%s\\n' '{phrase}'\n", encoding="utf-8")
            prompt.chmod(0o700)
            public = " ".join(key.with_suffix(".pub").read_text().split()[:2])
            for message in ("first review", "second review"):
                signed = approval_ssh.sign_message(message, key, wire.NAMESPACE, prompt)
                approval_ssh.verify_message(message, signed, "owner", public, wire.NAMESPACE)
            self.assertEqual(marker.read_text(encoding="ascii"), "xx")

    @unittest.skipUnless(os.sys.platform == "darwin", "Darwin native extended ACL check")
    def test_darwin_extended_allow_refused_even_with_safe_mode_bits(self):
        import getpass
        import subprocess

        with tempfile.TemporaryDirectory() as name:
            path = Path(name) / "root"
            path.write_text("{}", encoding="ascii")
            path.chmod(0o600)
            with path.open("rb") as handle:
                self.assertTrue(approval_platform._darwin_protected(handle.fileno()))
                subprocess.run(["/bin/chmod", "+a", f"{getpass.getuser()} allow write", str(path)], check=True)
                self.assertFalse(approval_platform._darwin_protected(handle.fileno()))

    @unittest.skipUnless(os.name == "nt", "Windows native file ACL check")
    def test_native_path_refuses_untrusted_creation_in_immediate_parent(self):
        import ctypes
        from ctypes import wintypes

        with tempfile.TemporaryDirectory(dir=approval_ssh._scratch_parent()) as name:
            parent = Path(name)
            trusted = parent / "input"
            trusted.write_bytes(b"fixture")
            approval_platform.protected_windows_path(trusted, directory=False, account=True, private=True)

            advapi = approval_platform._windows_library("advapi32")
            kernel = approval_platform._windows_library("kernel32")
            ptr = ctypes.c_void_p
            convert = approval_platform._function(
                advapi, "ConvertStringSecurityDescriptorToSecurityDescriptorW", wintypes.BOOL,
                ctypes.c_wchar_p, wintypes.DWORD, ctypes.POINTER(ptr), ptr)
            set_security = approval_platform._function(
                advapi, "SetFileSecurityW", wintypes.BOOL, ctypes.c_wchar_p, wintypes.DWORD, ptr)
            free = approval_platform._function(kernel, "LocalFree", ptr, ptr)
            owner = approval_platform._windows_current_sid(advapi, kernel)
            descriptor = ptr()
            # This isolated fixture grants Users FILE_ADD_FILE on the parent only. The leaf stays protected.
            sddl = f"D:P(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)(A;OICI;FA;;;{owner})(A;;0x2;;;BU)"
            self.assertTrue(convert(sddl, 1, ctypes.byref(descriptor), None))
            try:
                self.assertTrue(set_security(str(parent), 0x80000004, descriptor))
                with self.assertRaisesRegex(WorkflowError, "unsafe"):
                    approval_platform.protected_windows_path(trusted, directory=False, account=True, private=True)
            finally:
                free(descriptor)
