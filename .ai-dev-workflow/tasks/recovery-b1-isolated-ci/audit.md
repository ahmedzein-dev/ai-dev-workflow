# Audit: Recovery Bundle 1 isolated CI and validation

**Review independence:** subagent
**Reviewer:** Codex independent recovery CI audit in a separate context
**Reviewed scope:** Approved specification and plan, standalone provenance comparison, baseline workflow, isolated TD-40 checks, regression fixtures and F2.5.3 file ownership.

## Dimensions

- **A. Specification compliance:** Compared the event merge base, both branch tips and the candidate. The workflow calls the engine for record consistency and for outcome limits on changed tasks.
- **B. Architecture compliance:** Git comparison stays outside the engine. Specification and plan validation reuse the existing Markdown checks. No schema, configuration, state, CLI or gate implementation changed.
- **C. Code quality:** Source eligibility and candidate checks have separate entry points. Historical outcomes can be checked in a clean source checkout. A dirty candidate is refused before the engine runs.
- **D. Security and privacy:** The workflow uses the pull request event, read-only repository access, pinned checkout and no retained credentials. Refusals return section names and digests. It is ordinary candidate CI.
- **E. Edge cases:** Covered one-sided approval, disjoint parallel changes, conflicts, missing and unreferenced snapshots, generation conflicts, historical closure and dirtiness. Source closure eligibility is checked across matching tips.
- **F. Regression risk:** 42 tracked starting tasks parsed in the independent compatibility pass. The corrected declaration scanner distinguishes structured items, prose and fenced examples.
- **G. Test adequacy:** Targeted Git fixtures exercised comparison failures and an independent engine harness exercised check, outcome and historical closure routing. A disposable pull request merge also exercised the actual candidate engine for an open task.
- **H. Scope compliance:** F2.2.2/TD-42 and TD-40 only. The audited diff avoids shared F2.5.3 engine, state, evidence, gate and command paths.
- **I. Reliability and performance:** The common path reads bounded objects and runs the engine checks. Source-context outcome evaluation is used only for an otherwise unsupported changed closure with exact matching records from a branch.

## Project standards checklist

PROJECT.md lists no additional engineering standards. Roadmap reconciliation was present at task start and is separate from the implementation scope.

## Findings

| ID | Severity | Dimension | Finding | Location | Disposition | Notes |
|----|----------|-----------|---------|----------|-------------|-------|
| F-1 | Important | D | Candidate inspection could miss the loss of unreferenced immutable snapshots or approved records. | `tools/check_record_provenance.py` | Fixed | All source snapshot versions and evidence archives retain their identity. Task documents must match their source or their clean merge. Loss and disjoint merge have Git fixtures. |
| F-2 | Important | D | An archive could override the current evidence generation or supply an unverified pair. | `tools/check_record_provenance.py` | Fixed | Reject overlapping generations and incompatible pairs. Validate the current pair and archive reference and confirm historical pairs against tracked snapshots. The independent reviewer rechecked the correction against the 42 tracked starting tasks. |
| F-3 | Important | E | Candidate freshness could invalidate a historical closure on unrelated parallel code. Report status could differ from the stored outcome. | `tools/check_record_provenance.py` | Fixed | Use the engine in the proved matching source context when needed. Match the report to stored closure and refuse unsupported outcomes. The fixture covers both historical closure and report disagreement. |
| F-4 | Minor | F | A matching source tip with stale evidence could mask a second matching source tip. A dirty checkout could differ from the inspected commit. | `tools/check_record_provenance.py` | Fixed | Consider all matching tips and require a clean checkout. Targeted fixture confirms that checkout dirtiness is refused. |
| F-5 | Minor | E | Unambiguously malformed declarations could escape the initial ID scanner. | `skills/ai-dev-workflow/scripts/aidw/core/spec.py` | Fixed | Distinguish noncanonical declaration separators and wrappers while keeping ambiguous prose advisory. |
| F-6 | Important | E | Standalone execution could create parser bytecode in the candidate checkout. | `tools/check_record_provenance.py` | Fixed | The first full suite detected the untracked directory. Suppress bytecode before the dynamic import. Independent delta review confirmed the order, and 8 fixtures passed without environment-based bytecode suppression. |

## Remediation log

- Independent source and fixture review preceded the final full-suite run. The reviewer rechecked the Important corrections and identified the narrow source-tip and clean-checkout follow-ups. Both were applied before the full suite.
- There are no open findings in the reviewed slice. Hosted exact-candidate verification is a separate acceptance requirement.
