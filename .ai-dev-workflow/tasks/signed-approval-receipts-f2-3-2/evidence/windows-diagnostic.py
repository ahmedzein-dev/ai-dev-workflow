"""Temporary native diagnosis for the synthetic F2.3.2 test environment."""
from pathlib import Path
import os
import re
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path.cwd().resolve() / "tests"))
from test_approval_trust import ApprovalProcessTest, TrustRegistryTest
from aidw.infra import approval_platform as platform, approval_ssh as ssh
from aidw.infra.process import run_process

actual = platform._ace_is_safe
def traced(kind, flags, mask, sid, owners, mutation):
    verdict = actual(kind, flags, mask, sid, owners, mutation)
    if not verdict:
        safe_sid = sid if not sid.startswith("S-1-5-21-") else "machine-account"
        print("refused ACE:", kind, hex(flags), hex(mask), safe_sid, hex(mutation), flush=True)
    return verdict

for test in (ApprovalProcessTest("test_native_registry_accepts_admin_root_and_rejects_user_write"),
             ApprovalProcessTest("test_native_path_refuses_untrusted_creation_in_immediate_parent"),
             ApprovalProcessTest("test_real_synthetic_a2_signature_and_encryption_requirement"),
             TrustRegistryTest("test_a3_fixture_verifies_signed_presence_without_hardware")):
    test.setUp()
    try:
        with patch.object(platform, "_ace_is_safe", side_effect=traced):
            getattr(test, test._testMethodName)()
            print(test._testMethodName, "Passed", flush=True)
    except Exception as exc:
        print(test._testMethodName, type(exc).__name__, str(exc), flush=True)
    finally:
        test.tearDown()
        test.doCleanups()

tool = ssh.executable()
with tempfile.TemporaryDirectory() as name:
    root = Path(name)
    candidate_env = ssh._environment(tool, root)
    base = {key: value for key, value in candidate_env.items() if key.lower() != "programdata"}
    known = {key: os.environ[key] for key in ("USERNAME", "USERDOMAIN", "USERPROFILE", "HOMEDRIVE", "HOMEPATH",
                                             "PROGRAMDATA", "WINDIR", "ALLUSERSPROFILE") if key in os.environ}
    for label, env in (
        ("current candidate", candidate_env),
        ("original", base),
        ("only ProgramData", {**base, "ProgramData": known.get("PROGRAMDATA", str(root))}),
        ("ProgramData and windir", {**base, "ProgramData": str(root), "WINDIR": str(tool.parents[2])}),
        ("account name only", {**base, **{key: val for key, val in known.items() if key in ("USERNAME", "USERDOMAIN")}}),
        ("profile", {**base, "USERPROFILE": str(root)}),
        ("account", {**base, **known}),
        ("known folder variables", {**base, **known, "USERPROFILE": str(root)}),
    ):
        result = run_process([str(tool), "-t", "ed25519", "-q", "-N", "", "-C", "synthetic", "-f", str(root / "key")],
                             cwd=root, env=env, timeout=10, max_output_bytes=4096)
        output = result.output.replace(str(root), "<scratch>")
        output = re.sub(r'[A-Za-z]:[\\/][^\r\n]*', '<system path>', output)
        print(label, "exit", result.returncode, "error", result.error, "output", repr(output[:450]), flush=True)
        if result.returncode == 0:
            (root / "key").unlink()
            (root / "key.pub").unlink()
