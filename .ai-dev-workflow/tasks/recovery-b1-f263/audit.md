# Audit: Foundation Recovery F2.6.3 remaining security corrections

**Review independence:** subagent
**Reviewer:** Codex delta reviewer in a separate context
**Reviewed scope:** The F2.6.3 delta in the consolidation checkout against c3a383222979877ae3d9fe0f8b435f43e66e139d and the frozen spec and plan. The reviewer inspected the new work and followed up on material fixes only.

## Dimensions

- **A. Specification compliance:** Traced Windows production log protection, approval and input boundaries, lifecycle safeguards and the remaining F2.6.3 requirements against the approved task.
- **B. Architecture compliance:** Changes reuse the engine's guarded writes, record parsers, trust commands and readiness policy. Windows security descriptor reads are outside the engine's approval authority.
- **C. Code quality:** Readiness and approval use shared structural validators; the roadmap writer and check use the same derivation.
- **D. Security and privacy:** Reviewed exact artifact validation, canonical snapshot paths, bounded native ACL and resolved-trustee validation, and privacy-safe refusals.
- **E. Edge cases:** Reviewed corrupted discovery state, legacy approval metadata, same-second receipts, denied access ordering, path identity and interrupted log publication.
- **F. Regression risk:** A0/A1 provenance and evidence freshness stay separate. Protected signed approval remains deferred.
- **G. Test adequacy:** Focused fixtures exercise the review findings. Native Windows and final candidate verification are still outstanding.
- **H. Scope compliance:** The delta is limited to the approved recovery task. The original candidate commits are retained.
- **I. Reliability and performance:** The log publisher holds protected ancestry through publication. A pending log cannot turn a durable passing verdict into a false execution failure. No rerun is required solely for evidence formatting.

## Project standards checklist

No additional standards files are configured. Final verification and approval of the actual CLI golden diff are tracked in the existing task records.

## Findings

| ID | Severity | Dimension | Finding | Location | Disposition | Notes |
|---|---|---|---|---|---|---|
| F-1 | Important | D/E | Windows ancestry and final file identity needed to survive publication. | store/windows_logs.py, store/logs.py | Fixed | Hold protected ancestry handles and compare the native file identity at publication. Replacement fixture passed. |
| F-2 | Important | D/E | Effective child access could be understated by denied rights or pseudo trustees. | store/windows_logs.py | Fixed | Compare conservative child allow masks to the profile bound. Map effective Owner Rights to the validated owner and refuse unresolved Creator Owner grants. Focused ACL faults and guard-removal cases passed. |
| F-3 | Important | E/I | Publishing before durable state could orphan a usable log; finalization could mask an accepted verdict. | api.py, store/logs.py | Fixed | Stage privately, save a durable pending reference, publish and finalize. Interrupted and failed metadata writes are exercised by fixtures. |
| F-4 | Important | A/D | Approval readiness could read different bytes from the artifact being frozen. | api.py, core/spec.py, core/depth_policy.py | Fixed | Use bounded captured content for scan, structure, binding and depth checks. Shared previews protect captured and prior content. |
| F-5 | Important | D/E | Recorded approval metadata could bypass validated channel or canonical snapshot paths during mutating gates. | core/gates.py, api.py | Fixed | Shared gate validator and bounded artifact reader. Negative fixtures cover invalid channel and path while retaining legacy A0. |
| F-6 | Important | D/E | Legacy depth and review data could expose unsafe values, and corrupt discovery could raise an unhandled exception. | api.py, core/minimum_depth.py, core/topics.py | Fixed | Safe presentation and input checks, guarded discovery shape and static refusal guidance. |
| F-7 | Important | A/E | Second-resolution ordering could choose an older covering receipt from a different scope. | core/staleness.py, core/generic_approvals.py | Fixed | Timestamp precision for new receipts and parsed chronology with deterministic legacy ties. Focused cross-scope fixture passed. |

## Remediation log

- Independent findings were corrected and rechecked in scope. The last owner-rights adjustment was covered by a targeted fixture after the bounded follow-up.
- Final suite, privacy, pinned lifecycle verification, SC-1 through SC-6, native Windows and hosted verification remain pending.
