# Final Report: F2.3.2 Signed Approval Receipts (A2/A3)

## 1. Overall Status

**Status:** Blocked

S1–S5 are implemented and locally verified on code fingerprint
`73c3f3ab6683fb24f9c43d247d78b5a3bc493beec1b5ccbb239ac58e987e78f2`.
The individual CLI golden was approved. Protected CI rehearsal and cross-platform results remain open. This task remains active.

## 2. What Was Implemented

Detached owner review, signing and locked import for exact task approvals, with bounded SSHSIG
verification through the established process runner. Added administrator-controlled trust loading,
including native registry and file ACL checks on Windows, and current signature validity in approval
gates, check, outcome and close.

## 3. Specification Compliance

A0/A1 remain compatible. Signed approval validity is independent of evidence freshness and the hash-only
approval pair. The local matrix covers signed A2 and synthetic A3, authenticated presence, replay,
tampered context, renewal, revocation and race/interrupt behavior. AC-8 and AC-10 remain blocked on
protected CI and its native platform evidence. DW-2 remains blocked on CI. DW-3 passed with the owner's golden approval.

## 4. Testing Results

Installed-engine unit and privacy checks passed. Measured unit duration 628.345 s on macOS with 760
tests run, 9 skipped and no failures. A non-fatal subprocess ResourceWarning was emitted during the
existing F2.5.2 containment test group, which this task did not change. Privacy scanned 751 files with
no findings. Ruff, mypy and version consistency passed. Median review check time for two signed A2
receipts was 50.7 ms over five measured runs. AI usage was unavailable.

## 5. Code Audit

The independent reviewer found three Important issues and no Critical issue. The final readiness
revalidation, Windows path ACL checks and bounded signed snapshot reuse were corrected and
independently re-reviewed. See audit.md and verification.md.

## 6. Edge Cases and Regression Risks

Native Windows registry and protected-path ACL integration must be exercised on Windows CI. The
macOS run and independent review did not exercise native Windows. The A3 fixture exercises signed
presence with a real cryptographic verifier and a synthetic software-generated key. A physical
authenticator was unavailable.

## 7. Pending Dependencies

- The owner explicitly approved the per-task golden diff SHA-256
  `f232fe3db72600d35e23ad2d9da917df26bc95968516ebdb6c2bf8c8c0cc7d3e`.
- DEP-4 requires the protected CI rehearsal and exact-candidate cross-platform evidence. The
  synthetic local harness is not the protected rehearsal.
- Optional physical A3 test DEP-5 remains unverified, separately from synthetic verification.

## 8. Next Actions

The golden decision is recorded in the owner's own words. Prepare the authorized exact candidate and
obtain the protected CI evidence before closure and any separate integrator action.
