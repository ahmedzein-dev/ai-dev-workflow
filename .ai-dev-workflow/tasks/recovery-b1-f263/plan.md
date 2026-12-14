# Implementation Plan: Foundation Recovery F2.6.3 remaining security corrections

> Spec: v1 · 368a0c05 (SHA-256 368a0c05725a3a12b1faa1bbc4da43767d5a6e5166ed29ec28549863a16f14a3)
> Freeze both artifacts only after explicit owner approval.

## 1. Goal

Deliver the remaining F2.6.3 obligations on the accepted consolidation checkpoint as one work package, preserving its verified evidence and the approvals of both parent candidates.

## 2. Current Behavior

The checkpoint combines baseline record CI, TD-40 and F2.5.3 corrections. The remaining defects and boundaries are specified by the F2.6.3 addendum, the findings register and inventory, and the technical-debt records at 57bf076. The existing `store/logs.py` relies on POSIX ownership and mode checks and lacks production Windows ACL validation. The other work aligns gate reporting, protects writes, validates evidence meaning, and enforces consistent roadmap counts.

## 3. Proposed Solution

**Design analysis:** Put each correction at its existing boundary. Share the existing `core/depth_policy.py` predicates between read-only readiness and mutating `core/gates.py` gates, and validate exact approval content inside the existing lock order before any write. Use the existing receipt selection, store and parser contracts for robustness; introduce no new approval authority. Compare canonical audit meaning with the same normalized representation used to validate real changes. Share roadmap derivation between synchronization and validation.

On Windows, inspect the same file and directory objects that are used to write or publish the log, using native handle security information where available. Validate inheritance and path identity; reject unsupported paths, ACL forms or access facts that cannot prove the boundary. Create protected storage before writing bytes, confirm the final named file before publishing its reference, and clean up failed attempts through the existing log transaction and retention paths. Keep output handling separate from check verdicts.

**Capacity analysis:** Reuse bounded parsers, existing read-only evaluation and existing lock budgets. Validate bounded task and log inputs at entry, avoid duplicate store reads, and keep Windows ACL work local to the checked objects and grants. Read roadmap data once per invocation. Use in-process, deterministic fixtures and existing results before considering a new check.

**Failure analysis:** Make refusal paths write nothing and leave the last accepted result current if its inputs did not change. If state or check inputs change during a run, discard the pending log and apply current evidence rules. On interruption or partial log publication, clean up safe temporary state without losing an accepted reference. Preserve established outcome caps and record any unresolved obligation explicitly.

**Security review:** Validate before mutation, enforce lock order and avoid returning raw input or file paths in diagnostics. Bind to exact bytes read, and preserve approval authenticity limits and frozen versions. Protect logs from broad permissions, inherited grants and path replacement without running an external command. Isolate fault fixtures from real user records and credentials.

**Validation strategy:** Tie one focused regression to each open inventory defect and fault branch. Reuse existing guard tests when their target remains current. Use genuinely scoped tests while editing, one delta review of the new work, and the single final consolidated verification in S5.

## 4. Affected Areas

Existing `aidw/api.py` and `cli/commands.py`, `core/gates.py` and `core/depth_policy.py`, engineering record and approval services, `records/parsers.py`, evidence context, `store/logs.py` and focused tests. For TD-49 use `docs/roadmap/roadmap-data.js` and `tests/test_roadmap_data.py` and add only the minimal synchronization and check entry points. Update the existing security notes or test guidance for changed behavior and limits. Do not change closed records or edit approved artifacts by hand.

## 5. Implementation Steps

- **S1:** Enforce input boundaries and discovery repair (TD-34/CF-18 through CF-20). Scan exact approval bytes and centralize check-name validation and safe refusals (TD-27/28). Fix the corresponding R-1 ingestion, corruption and lock cases. Add byte-preservation tests on refusal and state-diff tests for repair. Covers FR-1 through FR-3 and EC-1 through EC-3.
- **S2:** Finish native Windows log protection and the R-5 evidence and lifecycle changes. Validate protected ancestry and the opened and final file using native APIs. Add all ACL fault fixtures and per-guard removals, stub-analyzer baseline coverage, prohibited option combinations, and state-change, input-change and interruption cleanup cases. Covers FR-8/FR-9 and EC-6/EC-7.
- **S3:** Finish the remaining R-2, R-3 and R-4 defects. Align approval and decision readiness with the shared depth checks, add the refusal catalogue, and enforce baseline assurance cases and the documented limits. Keep the A0/A1 boundary and distinguish all carry-forward coverage. Present any CLI golden delta together for its existing separate approval. Covers FR-2 through FR-4 and EC-2/EC-3/EC-8.
- **S4:** Implement the AI-7 advisory and AI-8 count-to-evidence coverage; separate audit formatting from actual changes in the governing context; centralize TD-49 derivation and wire its local guard and CI. Add targeted matrix, audit and drift fixtures. Covers FR-5 through FR-7 and EC-4/EC-5/EC-8.
- **S5:** Perform the required independent delta review of this work only. Fix material findings before freezing the candidate. Use the pinned final engine for lifecycle verification, the configured unit and privacy checks once when ready, and the required SC-1 to SC-6 reconciliation. Run the hosted matrix and record CI only when authorized for the exact consolidated candidate. Record remaining gates and outcomes honestly. Covers AC-10 and the Done-when checks.

## 6. Important Technical Decisions

**Consequential decisions:** Use current local A0/A1 authority and the existing trust store. Keep protected signed approval out of baseline. Prefer the existing narrow transaction and verification boundaries to cross-cutting rewrites. A Windows descriptor or access check that cannot be fully evaluated makes the optional log unavailable. Store work and verification stay in the isolated consolidation lane.

**Diagrams:** The two changed flows are linear. Validate input → lock and revalidate → record approved bytes. Resolve and validate log ancestry → check the open file → write protected bytes → validate the final file → accept the reference or discard the artifact.

## 7. Edge Cases

Use existing isolated test projects for EC-1 through EC-8. Include legacy records whose evidence remains valid, refusal after lock acquisition, interleaved writes, inherited and disallowed Windows access, unknown security facts, no-reference check rows, and a mixed audit edit. Test the specific no-write guarantees by comparing unchanged bytes or permitted state deltas.

## 8. Testing Plan

Run only fixture-level regressions for the modules changed in each step and existing cheap pins when affected. The focused ACL fixtures run on every supported CI platform with injected native results; the Windows jobs exercise native permissions. Mutation tests omit each required ACL gate and the baseline evidence guard independently. Record official evidence through the pinned candidate engine after implementation. The already confirmed commands are `python3 -m unittest discover -s tests` and `python3 tools/prepublish_check.py`. Other command trust remains governed separately by the existing invocation policy. Complete lint, typing and contractual pins before the final full suite. Reconcile prior and final scenario records once; keep synthetic results, measurements and estimates distinct.

## 9. Risks and Dependencies

The major risks are unsafe inherited Windows grants, partial log publication, lock inversion, and overly broad normalization of approvals or audit meaning. Use native checked handles, refusal/interruption fixtures, existing lock ordering and semantic comparisons that preserve substantive differences. Real Windows and hosted results, any golden approval, and final lifecycle evidence are acceptance dependencies. D-049 and this bundled authorization define the engineering scope; later publication and integration retain their own authorization boundaries.

## 10. Expected Result

One exact consolidated candidate contains all remaining baseline security corrections and demonstrable evidence for each assigned item. TD-40 and the previous findings retain their original provenance. Distinct final lifecycle, native Windows, privacy, scenario and hosted obligations are visible through completion.
