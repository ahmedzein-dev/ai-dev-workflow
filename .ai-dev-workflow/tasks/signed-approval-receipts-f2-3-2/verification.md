# Verification: F2.3.2 Signed Approval Receipts (A2/A3)

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 751 files: no findings. | `73c3f3ab66` | 2026-12-10T09:40:10Z | codex |
| unit | passed | OK (skipped=9) | `73c3f3ab66` | 2026-12-10T09:40:12Z | codex |
<!-- aidw:checks:end -->

## Acceptance matrix

One row for every AC and EC in the approved spec and every "Done when" item, numbered DW-1, DW-2, … in
order. Status is Passed, Failed, Blocked or Not Verified. Evidence names the test, command or inspection;
for Blocked and Not Verified it says why. A check that did not run is never Passed.

| Item | Status | Evidence |
|------|--------|----------|
| AC-1 | Passed | check:unit test_spec_and_plan_share_writer_and_keep_current_pair, test_a2_encrypted_key_repeats_owner_prompt_with_c5 and exact owner-word test. |
| AC-2 | Passed | check:unit test_synthetic_a3_import_needs_signed_presence_and_labels_its_channel and custody refusal tests. Synthetic cryptographic verification only. |
| AC-3 | Passed | check:unit malformed, wrong-key and altered evidence tests, consumed request test, and revoked-key approval/closure test. |
| AC-4 | Passed | check:unit concurrent import, orphan allocation, interrupted save, raw change and prerequisite race regressions. |
| AC-5 | Passed | check:unit test_revocation_blocks_approval_and_close_independently_of_check_freshness checks real fresh unit evidence, unchanged evidence pair/matrix context and invalid approval refusal. |
| AC-6 | Passed | check:unit unsafe trust and runner result tests on macOS plus portable Windows permission cases. Native Windows runtime result is tracked under AC-10. |
| AC-7 | Passed | check:unit A0/default and explicit signed target regression and existing A1 lifecycle tests. |
| AC-8 | Blocked | check:unit synthetic independent-verifier fixture passed locally. The owner-managed protected CI rehearsal has not run. See DEP-4. |
| AC-9 | Passed | macOS synthetic replacement rehearsal on candidate bytes. Verified overlap, revoke, renew spec v2, refuse the old plan and verify replacement plan v2. |
| AC-10 | Blocked | Local unit/privacy, version, lint, type and independent review evidence recorded. Exact-candidate cross-platform CI and native Windows ACL execution remain pending. |
| EC-1 | Passed | check:unit duplicate keys, unsupported/malformed armor, missing signature and input limit cases. |
| EC-2 | Passed | check:unit edited evidence refusal and bounded snapshot/digest review regressions. |
| EC-3 | Passed | check:unit wrong task, stale/replaced challenge, invalid version and current prerequisite mismatch cases. |
| EC-4 | Passed | check:unit wrong fingerprint, unknown alias/custody and revoked registry refusal. |
| EC-5 | Passed | check:unit real OpenSSH A3 fixture with no presence, agent-accessible custody rejection and misclassification refusal. |
| EC-6 | Passed | check:unit competing import, consumed-response refusal and unchanged preparation retry. |
| EC-7 | Passed | check:unit changing the prerequisite spec during receipt verification refuses before plan creation. |
| EC-8 | Passed | check:unit missing/unsafe registry, local OS path and structured runner failure tests. |
| EC-9 | Passed | check:unit interrupted state persistence and orphan snapshot regression. Existing A1 cancellation and independent signer cancelled-input guard inspected. |
| EC-10 | Passed | check:unit legacy A0/A1 regressions and explicit unsigned target failure. |
| EC-11 | Passed | check:unit revocation regression plus the synthetic key overlap and renewed approval rehearsal. |
| EC-12 | Passed | check:unit fresh evidence and revoked gate/closure regression. The F2.5.3 shared-run participant integration remains with its assigned consumer. |
| DW-1 | Passed | Every AC, EC and Done-when row has a disposition and supporting evidence or reason. |
| DW-2 | Blocked | Local check:unit and check:privacy, version consistency, Ruff and mypy ran. Exact-candidate cross-platform CI remains pending. |
| DW-3 | Passed | Independent findings re-reviewed as fixed. Owner's exact approval of the per-task CLI golden diff and full SHA-256 are recorded in state.json. |
| DW-4 | Passed | Reviewed docs/usage.md and docs/security.md cover custody, protected trust, rotation, revocation, loss, CI and the distinction between synthetic and physical A3 evidence. |

## Behavioral checks

- Approval revision sequence and isolation exercised in disposable repositories using real OpenSSH subprocesses and ephemeral software keys.
- A separate software-created Ed25519-SK wire fixture exercised the actual OpenSSH crypto verifier, both with a signed user-presence bit and without it. A3 import and the verified channel label were observed for the positive case.
- Synthetic rotation rehearsal used two temporary enrolled Ed25519 keys. The old receipt verified during overlap, failed after revocation, and returned to a valid spec/plan pair when reapproved with the replacement. The old plan was invalid between the two renewals.
- Measured macOS check for one task with two A2 cryptographic signatures: median 50.7 ms in five runs. AI usage was unavailable.
- Independent audit and narrow follow-ups are recorded in audit.md. The earlier full unit attempt was interrupted to correct the audit findings. Final fingerprint 73c3f3ab6683fb24f9c43d247d78b5a3bc493beec1b5ccbb239ac58e987e78f2. The current unit run completed in 628.345 s, 760 tests run with 9 skips and no failures. Privacy reported 751 scanned files with no findings. Ruff, mypy and version consistency passed.

## Limitations

- The actual Windows registry ACL and protected-path tests are part of the Windows CI path. This macOS host exercised Darwin ACLs and the portable Win32 permission policy. Native Windows, other CI hosts and the protected CI rehearsal remain unverified.
- The passing full unit run emitted one non-fatal subprocess ResourceWarning. Its child exited by the end of the run.
- No physical authenticator was available. Only synthetic A3 verification is established.
- Golden diff SHA-256 f232fe3db72600d35e23ad2d9da917df26bc95968516ebdb6c2bf8c8c0cc7d3e was explicitly approved by the owner and recorded in state.json.
