# Verification: F2.7.1 — Project-level engineering record store

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 289 files: no findings. | `7bb2e51363` | 2026-12-03T13:09:18Z | codex |
| unit | passed | OK (skipped=1) | `7bb2e51363` | 2026-12-03T13:09:22Z | codex |
<!-- aidw:checks:end -->

## Acceptance matrix

One row for every AC and EC in the approved spec and every "Done when" item, numbered DW-1, DW-2, … in
order. Status is Passed, Failed, Blocked or Not Verified. Evidence names the test, command or inspection;
for Blocked and Not Verified it says why. A check that did not run is never Passed.

| Item | Status | Evidence |
|------|--------|----------|
| AC-1 | Passed | All 11 families round-trip through the API and each D-021 path is checked, including Mermaid source and index. |
| AC-2 | Passed | Read-only list on an existing Git project and normal task status leave the engineering store absent. |
| AC-3 | Passed | Invalid structure, refs, path, encoding and recognized secrets are refused; outside paths remain untouched. |
| AC-4 | Passed | Multiprocess allocation is unique and stale revisions or manual edits are refused. |
| AC-5 | Passed | Injected ancestor, replace, directory sync and view errors plus torn-log preservation and explicit regeneration. |
| AC-6 | Passed | Read-only preview, refusal without converter, Git-excluded backups and changed-current rollback regression. |
| AC-7 | Passed | Existing suites include task compatibility and TD-25; draft ADR and uncomputed EST stay untrusted. |
| AC-8 | Passed | Exact candidate CI 7/7 on Ubuntu, macOS and Windows, each with Python 3.9 and 3.13, plus Ruff/Mypy. Official local unit: 286 discovered, one platform skip. Official privacy: 289 files, zero findings. |
| AC-9 | Passed | Independent review caught two issues; focused recheck on a768378 gave GO after both fixes. |
| EC-1 | Passed | No implicit store from task commands. |
| EC-2 | Passed | Multiprocess allocation plus stale-revision conflict tests. |
| EC-3 | Passed | Ancestor and pre-replacement refusal, post-replacement uncertainty with retained bytes. |
| EC-4 | Passed | Static directory and file links refused; POSIX rooted handles, Windows reparse inspection. |
| EC-5 | Passed | Invalid input, future schema and torn question log tests. |
| EC-6 | Passed | Missing canonical refs correctly survive round trip; graph enforcement is out of scope. |
| EC-7 | Passed | View failure preserves the question log and the view can be rebuilt. |
| EC-8 | Passed | No-converter preview/refusal and guarded rollback tests. |
| EC-9 | Passed | Intervening manual edit survives rejected replacement. |
| EC-10 | Passed | Synthetic secret in nested data rejected without echo. |
| EC-11 | Passed | Reading draft ADR, CMP and DGM sets approval to unverified; accepting an approved write is outside the API. |
| EC-12 | Passed | Wrong diagram path and asserted computed estimate refused; distinct diagram files exercised. |
| DW-1 | Passed | All families and FR/EC coverage mapped above; coordination is bounded and does not grant trust. |
| DW-2 | Passed | Local exact code checks, regression coverage and migration tests; whole-system atomicity remains out of scope. |
| DW-3 | Passed | Exact candidate CI 7/7 on Ubuntu, macOS and Windows, each with Python 3.9 and 3.13, plus Ruff/Mypy. Official local unit: 286 discovered, one platform skip. Official privacy: 289 files, zero findings. |
| DW-4 | Passed | Independent audit resolved both findings, and acceptance evidence preserves approved scope. |

## Behavioral checks

Exact candidate `a7683786be3d6581cc695254f961a6e87c6a0bf4`, fingerprint `350568fe5ed659266bf3e066d7d80bde7d02c301e3ec9a57447d3a364e65e776`. [Required CI](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47074863816) passed 7/7. The official local unit run discovered 285 tests, with one platform skip. Independent audit findings F-1 and F-2 are Fixed and rechecked.

## Limitations

Writes are durable per file within platform limits. Windows directory fsync, arbitrary uncoordinated writers, graph enforcement and production schema conversion are outside this feature's guarantees.

## Windows lock follow-up

The superseded aa81c6c job (47074394039, Windows Python 3.13) failed under multiprocess contention with a sharing violation during lock release. a768378 passed 7/7 but did not change the lock, so performance timing alone was insufficient evidence. Candidate fde3dd8 removes unnecessary Windows waiter reads and adds a deterministic regression. Independent focused review gave GO. The final matrix will cite run 47077278367 separately from the superseded evidence.

[The fde3dd8 CI run](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47077278367) failed on Windows in the historical synthetic stale-lock test, which injected proof without enabling the platform probe. The corrected test retains the exact stale-token replacement and lock-release assertions and explicitly enables the synthetic probe. The production no-probe regression and real multiprocess allocation are still exercised. Focused local suite passed 20/20. [Final-source CI](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47112768334) is tracked on commit 3924cc0.

On exact commit 3924cc0, Windows Python 3.9 and 3.13 both reported OK for real concurrent allocation, Windows no-probe contention behavior, and synthetic stale recovery with owner-token assertions. Jobs 144275607994 and 144275607665 respectively.

## Exact final candidate evidence

Exact final source `3924cc02c122824350cb2916c6787db730259ada`, fingerprint `7bb2e51363245d0f2eb6d5c159db00b89b9b6e515f78c38853b6aecee61ec0eb`. [GitHub CI](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47112768334) passed 7/7. Exact candidate CI 7/7 on Ubuntu, macOS and Windows, each with Python 3.9 and 3.13, plus Ruff/Mypy. Official local unit: 286 discovered, one platform skip. Official privacy: 289 files, zero findings. Audits are scoped to the recorded source; outcomes and records remain in the isolated workspace for integration review.

## Combined verification

Combined source `b9d12be245f2cb10dfa2a49e140438bc1f35f90a`, fingerprint `13b0fe4274fcbd8cf931be311261ba6285809b0528e531048d9bbb3e2f1fe14e`, passed [GitHub CI](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47138107989) 7/7. The focused independent integration review returned GO. The reviewed source was fast-forwarded into `phase-1/foundations` after verifying the unchanged expected base `44a980faa94ca894922c9977e6c9953a154b144e`.
