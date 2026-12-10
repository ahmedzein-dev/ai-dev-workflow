# Audit: F2.3.2 Signed Approval Receipts (A2/A3)

**Review independence:** subagent
**Reviewer:** Codex independent receipt audit, separate context
**Reviewed scope:** F2.3.2 approved spec and plan, task source and tests in the isolated worktree, approvals and C1–C9 contract regions. One independent initial audit and narrow follow-ups for the three Important findings.

## Dimensions

- **A. Specification compliance:** The audit traced receipt prepare, detached owner signing, import, checked approval validity and CI targets. Synthetic cross-boundary evidence exists. Native Windows and a protected CI rehearsal still require their own evidence.
- **B. Architecture compliance:** The implementation retains CLI/API boundaries, a single C2 shape check, the existing approval writer and F2.5.2 process runner. Gates consume receipt validity separately from freshness.
- **C. Code quality:** Bounded signed snapshot reads now feed the gate and depth checks directly. Legacy artifact reads and next-stage behavior remain compatible.
- **D. Security and privacy:** The review covered current trust, replay binding, permissions, algorithm checks, executable provenance and protected prompt paths. F-1, F-2 and F-3 below were corrected and independently re-reviewed.
- **E. Edge cases:** Stale, replayed, revoked and malformed receipts fail. Import recovery preserves the last approval and detects orphaned versions. Bounded current reads prevent reuse of reviewed bytes after an in-flight change.
- **F. Regression risk:** Legacy A0/A1 behavior, the check/evidence pair and the engine's normal approval-to-implementation path have focused regressions. No change to the other lane's check execution or evidence result fields.
- **G. Test adequacy:** The independent reviewer ran focused trust, replay, revocation with fresh evidence, and package layering tests on macOS. Synthetic A3 evidence includes signed presence and no-presence cases. Native Windows and physical device use were not exercised in the review.
- **H. Scope compliance:** Task scope includes the approval API, gates, and their CLI/store helpers. No roadmap, release, shared runner, check execution or evidence-fingerprint file changed.
- **I. Reliability and performance:** C5 time/output limits, one locked import intent and per-check read-only trust reuse are covered. Mutating gates revalidate independently. CI matrix and protected runtime deployment remain separate evidence.

## Project standards checklist

- PROJECT.md excludes roadmap files and lists no additional engineering standards. The changed source and record paths satisfy the exclusion.
- Bundle 3 contract and security guarantees, CLI golden, per-task verification and integration separation were inspected. The golden and protected CI closure gates are tracked in verification and dependencies.

## Findings

| ID | Severity | Dimension | Finding | Location | Disposition | Notes |
|----|----------|-----------|---------|----------|-------------|-------|
| F-1 | Important | D | A signed plan could use prerequisite spec validity captured before receipt verification. | `aidw/api.py` receipt import and approval writer | Fixed | Final plan readiness now revalidates its prerequisite after detached verification and amendment reads. Regression changes the prerequisite in the verifier window. |
| F-2 | Important | D | Windows signer and verifier paths could be treated as protected using only file type and reparse checks. | `aidw/infra/approval_platform.py`, `aidw/infra/approval_ssh.py`, `aidw/cli/receipts.py` | Fixed | Native handle owner and DACL checks cover the leaf and ancestors. The executable and prompt's immediate directory reject untrusted creation. The independent reviewer confirmed the control statically. Windows runtime verification remains pending. |
| F-3 | Important | B | The signed gate reopened authenticated artifacts through unbounded legacy reads. | `aidw/core/gates.py`, `aidw/core/approval_trust.py`, `aidw/core/depth_policy.py` | Fixed | Gates use bounded link-safe snapshot reads and pass the authenticated bytes to plan binding and depth. A regression disallows legacy reads on the signed branch. |

## Remediation log

- F-1 and F-3 were confirmed fixed by independent focused re-review and regression. The reviewer found no Critical issue.
- F-2 received a narrow follow-up after the immediate-parent ACL correction. The reviewer confirmed the final code denies untrusted additions there. Runtime claims remain subject to native CI evidence.
- The first full unit run was interrupted during the initial audit before edits. Its interrupted result is retained in task check history. The final candidate has its own current checks.

The final scope contains 20 intended source, documentation and test files. After remediation steps
were re-marked, the engine's latest step-attribution view omitted five paths from the original
step lists. The omitted trust loader and synthetic A3 fixture belong to S2, the command registration
to S3/S4, and the check CLI and outcome modules to S4. The audit scope covered all 20 paths.
