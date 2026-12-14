# Implementation Plan: Recovery Bundle 1 isolated CI and validation

> Spec: v1 · 919bba42
> Frozen once approved. Progress goes through the existing step command.

## 1. Goal

Deliver baseline CI, TD-42 and the isolated TD-40 correction ready for joint review after the F2.5.3 handover.

## 2. Current Behavior

The existing `.github/workflows/tests.yml` covers code and privacy. The engine's check and outcome inspect one checkout, and do not detect branch divergence. The ID parser used by `skills/ai-dev-workflow/scripts/aidw/core/spec.py` drops unsupported declarations before required ID checks can see them.

## 3. Proposed Solution

Build a read-only CI workflow for pull requests with explicit full history, base and head objects, and the exact merge candidate. Bind the candidate to the event revisions before evaluating repository data. The recipe runs with contents read permission, no repository secrets, no persisted credentials and no privileged pull_request_target trigger. Treat its verdict as baseline candidate CI.

Use Git object reads in a small standalone Python verifier that compares task states on merge base, target, source and candidate. Walk only task-state and approved snapshot paths, bound reads and reject ambiguous ancestry, invalid object modes, inconsistent documents and malformed data. Apply existing normalization and state semantics without writing checkout files. Compare entries across histories as collections that preserve provenance and multiplicity, including entries keyed by their recorded invocation. Honor existing retention only where the accepted history and policy establish what was superseded. Refuse unverifiable truncation. On a conflict, print task, section, side and digest, with guidance to reconcile using engine operations and rerun. Then run normal check and outcome on the exact candidate, including closed tasks. Do not infer a closure from an open outcome cap.

For TD-40, recognize candidate ID declarations in the relevant structured sections before normal ID extraction. Classify ambiguous prose as advisory. Keep supported IDs and fenced or commented examples as they are and reuse existing spec and plan issue formatting from `skills/ai-dev-workflow/scripts/aidw/core/spec.py`.

## 4. Affected Areas

Own `.github/workflows/records.yml`, `tools/check_record_provenance.py`, `tests/test_record_provenance.py`, `skills/ai-dev-workflow/scripts/aidw/core/spec.py`, and `tests/test_spec_rules.py`. Use `docs/usage.md` for a baseline CI note if needed. Coordinate any unexpected overlap before touching another path. No edits to the runner, store, API, commands, evidence, gates, outcomes or environment. Roadmap reconciliation is tracked separately as project management.

## 5. Implementation Steps

- **S1:** Implement the bounded read-only provenance comparison and targeted Git fixtures for FR-2 and EC-1 through EC-4.
- **S2:** Wire baseline record CI and outcome checks to the event candidate, add integration fixtures and document reconciliation for FR-1, FR-4 and EC-6.
- **S3:** Apply TD-40 to specification and plan checks, with scope-aware regressions for FR-3 and EC-5.
- **S4:** Review protected paths and run targeted regressions during work, then run required final checks on the fixed candidate and prepare the isolated handover. Independent audit covers the candidate delta. Consolidated integration waits for authorization and the F2.5.3 handover.

## 6. Important Technical Decisions

**Consequential decisions:** Keep branch comparison separate from the live engine so the reconciliation recipe can progress in parallel. Use the existing check and outcome for candidate record semantics. Fail closed when provenance cannot be established. The approved baseline recipe is ordinary CI and has no protected-signature claim.

**Diagrams:** Not applicable — the four input revisions and read-only result are described in the proposed solution.

## 7. Edge Cases

EC-1 must retain the updated approval and evidence. EC-2 and EC-3 refuse by digest and distinguish conflict, omission and malformed input. EC-4 verifies candidate inputs explicitly and fails closed. EC-5 treats each declaration, prose and fenced case separately. EC-6 distinguishes an honest non-final outcome from an invalid closed status.

## 8. Testing Plan

Run the new provenance fixture suite and focused spec and plan rules. Check event pinning, one-sided changes, disjoint histories, missing entries, conflicts, closed outcome behavior and unchanged bytes. Exercise malformed declaration, valid declaration, ambiguous mention and fenced input cases. Run repository unit and privacy checks, Ruff, mypy and exact-candidate CI at the verification checkpoint once authorized. Reuse independently reviewed evidence belonging to the same candidate.

## 9. Risks and Dependencies

Git graph ambiguity, lossy retention, or interpreting a structured identifier as prose could hide an omitted record. Use bounded reads, verified event identities and focused regressions. Existing F1.0.4 and approval semantics are required. Shared correction work and consolidated integration depend on the F2.5.3 handover and explicit authorization.

## 10. Expected Result

Candidate CI reports trustworthy baseline record outcomes and actionable provenance conflicts without changing the records. The readiness checks flag malformed required item declarations before approval.
