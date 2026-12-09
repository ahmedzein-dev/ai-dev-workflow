# Implementation Plan: F1.7.1 completion: verify AC-10 against the preserved baseline

> Spec: v2 · 38f5c948
> Frozen once approved. Progress is recorded with `workflow.py step`, never by editing this plan.

## 1. Goal

Record, as evidence files only, that the preserved UX-A and replacement UX-B baselines meet roadmap AC-10, close the one outstanding verification gap (Python 3.9) honestly, and obtain an independent review. No measurement is repeated and no fixture file is added.

## 2. Current Behavior

Inspected: `tasks/ux-baseline-f1-7-1/report.md`, `evidence/metric-recount.md` (UX-A and original UX-B), `evidence/ux-b-replacement-metric-recount.md`, `evidence/ux-a-endpoint.md`, `evidence/ux-b-replacement-seed.md`, `evidence/ux-b-replacement-seed-manifest.json`, `evidence/ux-b-replacement-independent-audit.md`, this task's `evidence/reproducibility-check.md`, `.github/workflows/tests.yml`, `docs/roadmap/phases/PHASE_01.md` (AC-10).

- The parent is closed Partially Completed (owner-Accepted F-1, F-4). All six metric groups already carry measured, estimated or unavailable labels for UX-A and the replacement UX-B.
- Reproducibility was already shown on 2026-12-08: 28 of 28 manifest hashes match seed commit `2085ffae`, and the 18 fixture tests pass on Python 3.13.2. Python 3.9 was never run (not installed locally; parent report and audit say so).
- The repository CI matrix (`tests.yml`: ubuntu-24.04, macos-latest, windows-latest by Python 3.9 and 3.13) tests only `tests/` of this repository. It does not run the fixture: the fixture and its seed commit live outside this repository (`pilot-f171/build/.../ux-b-replacement-1`), and no fixture file is tracked here. The pinned source `060b54b` and tag target `6a7cba0` do exist in this repository's history.

## 3. Proposed Solution

Write four evidence files under this task's `evidence/` and fill the task records; change nothing else. Reuse existing records by citation, following the parent's own evidence style.

1. `evidence/ac10-mapping.md`: a table of every AC-10 element by UX-A and by replacement UX-B, giving the preserved file, the label, or the unavailable reason (FR-1).
2. `evidence/python39-verification.md`: the Python 3.9 outcome, per the decision in section 6 (FR-2, EC-5).
3. `evidence/representativeness.md`: what the fixtures represent and do not, with no improvement claim (FR-3), and how the replacement pair supersedes the original attempts for baseline use (FR-4).
4. `evidence/parent-integrity.md`: a SHA-256 listing of the parent task directory taken before and after, showing it is byte-identical (FR-4, AC-4).

Mapping content (the preserved evidence each element points to):

| AC-10 element | UX-A | Replacement UX-B |
|---|---|---|
| Engine version | `metric-recount.md` header: stable v1.0.1, Codex CLI `0.171.0-alpha.13`, `gpt-6.2-sol`; measured | `ux-b-replacement-seed.md`, `ux-b-replacement-metric-recount.md`: v1.0.1 (tag target `6a7cba0`), source `060b54b`; separate subagent runtime; measured |
| Task context | `ux-a-endpoint.md`: small spelling fix; `seed-manifest.md` | `ux-b-replacement-seed.md`: standard feature with approvals; 28-file manifest JSON |
| Measurement method | `metric-recount.md`, `fresh-run-ledger.md`, `interaction-ledger.md`, `agent-command-ledger.md` | `ux-b-replacement-metric-recount.md` and the independent audit; no durable turn ledger |
| Interactions | Measured CLI subset (3 invocation, 6 agent messages); full total unavailable | Full total unavailable (no complete turn ledger); observed subset only |
| Commands | Measured agent trace (53 shell, 30 workflow); whole-run total unavailable | Measured 32 history events (not a command count); stable-CLI and shell totals unavailable |
| Approvals | Measured: 2 valid owner approvals | Measured: 2 genuine owner approvals (spec and plan hashes recorded) |
| Questions | Measured subset: 0 product questions | Observed: 1; full count unavailable |
| Time to first useful result | Measured 53.334 s | Estimated upper bound about 21 s; exact unavailable |
| Record overhead | Measured 9 files, 26,935 bytes, 2,307 tokens | Measured at the stop 9 files, 62,454 bytes, 6,885 tokens (task not formally closed) |

## 4. Affected Areas

Only `.ai-dev-workflow/tasks/f1-7-1-completion/` (plan, evidence, verification, audit, report, state). Read-only: `.ai-dev-workflow/tasks/ux-baseline-f1-7-1/`, the preserved fixture, `.github/workflows/tests.yml`. No source, test, golden or workflow file changes, which keeps spec section 1 impact notes true.

## 5. Implementation Steps

- **S1:** Hash the parent task directory (before) and copy no parent file. Write `evidence/parent-integrity.md` baseline section (FR-4, AC-4).
- **S2:** Write `evidence/ac10-mapping.md` from the table in section 3, opening each cited file to confirm the label and number; mark any missing element unavailable with its reason (FR-1, EC-1, AC-1).
- **S3:** Re-run read-only only what proves reproducibility: the manifest-hash comparison against seed commit `2085ffae` and the fixture tests on Python 3.13.2 in the preserved tree. A mismatch stops the task (EC-2); a failure lowers the status (EC-3). Cite the 2026-12-08 check; do not repeat any recorded measurement (FR-2, AC-2).
- **S3b:** Compare the UX-A fixture's portable files read-only with the hashes recorded in `seed-manifest.md` and `seed-provenance.md`, without modifying the fixture or running any test or measurement. Write `evidence/ux-a-reproducibility.md` with the result per file and the unintended bytecode artifact (F-1) reported as an explicit limitation, and add a UX-A reproducibility row to `evidence/ac10-mapping.md`. A mismatch stops the task for that fixture (EC-2); do not claim reproducibility on it (FR-2, EC-2, AC-2).
- **S4:** Python 3.9 per the owner decision in section 6, then write `evidence/python39-verification.md` stating exactly what ran and where, or that it did not run (FR-2, EC-5).
- **S5:** Write `evidence/representativeness.md`: represents a small fix (UX-A) and a standard feature with approvals (replacement UX-B) in controlled, 28-file Python fixtures; does not represent the full 225-file repository, a live backend, UI or device, other runtimes, or user effort; states the replacement pair supersedes the original attempts for baseline use and why; no improvement or productivity claim (FR-3, FR-4, AC-3).
- **S6:** Record verification, `verification.md` for AC-1 to AC-5 and the Done-when items; run the official privacy check and record integrity checks; repeat the parent hash and show zero differences (AC-4).
- **S7:** Independent review: a fresh reviewer who did not write the evidence reads the mapping against the parent files and the limitations, rerunning the hash comparison. Fix any Critical or Important finding within this task or lower the status (FR-5, EC-4, AC-5).
- **S8:** Fill `audit.md` and `report.md`; the status is the engine's allowed outcome (expected Partially Completed if Python 3.9 stays unrun, otherwise as the engine allows).

## 6. Important Technical Decisions

**D1 (owner decision): how Python 3.9 verification is satisfied.** No local Python 3.9 exists. The existing CI matrix cannot satisfy it today without a change, because it runs only this repository's `tests/` and the fixture is not in the repository. Options:

- **Option A, record as not run (default, no scope change).** S4 records the limitation as EC-5 requires. Nothing is claimed as passed. The report status stays at what the engine allows with this open limitation, which is Partially Completed.
- **Option B, run once on a temporary Python 3.9 (needs owner permission).** The owner permits one download of a Python 3.9 build (for example python.org or a standalone build; file name, source and size to be stated first). The 18 tests run against a copy of the preserved working tree in the scratchpad. The result is recorded as run locally on that interpreter, not on the CI matrix. No repository change.
- **Option C, CI matrix at the integration boundary (needs a spec amendment, so a new spec version).** The fixture tests run as one added step in the existing `tests.yml` matrix on 3.9 and 3.13. This requires the two fixture implementation files (the 4 seed tests and `app/favorites.py` come from the repository's `examples/sample-task`, but the 18-test endpoint exists only in the preserved tree) to be tracked in this repository. That adds files and a workflow change, which spec v1 excludes. It is the only route that uses the CI matrix and it is not available within spec v1.

Recommendation: Option B if the owner accepts the download; otherwise Option A. Option C only if the owner wants a permanent 3.9 regression guard and accepts the added files.

**D2:** Parent records are cited, never copied or edited; integrity is proved by hashes. Alternative of copying evidence in was rejected as unnecessary duplication.

## 7. Edge Cases

EC-1: unavailable labels keep the parent's stated reason. EC-2: S3 and S3b stop on any hash mismatch and no reproducibility claim is made. EC-3: a failing or blocked test run is recorded and the status lowered. EC-4: S7 findings are fixed here or the status stays Partially Completed. EC-5: S4 records an unrun Python 3.9 or a device limit as a limitation, never as passed.

## 8. Testing Plan

AC-1: S2 mapping, checked cell by cell by the reviewer in S7. AC-2: S3 hash comparison (28 of 28) and unit tests, plus the S3b UX-A hash comparison; Python 3.9 result per D1. AC-3: S5 statement read by the reviewer for any improvement claim. AC-4: S1 and S6 parent hash diff is empty. AC-5: S7 review and the engine's outcome evaluation. Done-when: evidence present, review complete, official privacy check passes.

## 9. Risks and Dependencies

DEP-1 (parent preserved) and DEP-2 (fixture size decision) are Verified. The main risk is that Python 3.9 stays unverified, which caps the status at Partially Completed and must be reported as such. Reading the preserved fixture is read-only. The unrelated parent limits (read isolation, runtime difference, TD-19) are carried into the representativeness statement, not resolved. F1.7.3 integration is out of scope.

## 10. Expected Result

A reader can judge AC-10 from the evidence: each element cited for both baselines with its label, reproducibility confirmed, bounds stated, Python 3.9 reported as run or not run, and an independent review recorded. The parent task is unchanged.
