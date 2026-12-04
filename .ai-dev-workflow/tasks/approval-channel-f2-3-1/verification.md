# Verification: F2.3.1 Approval channel and identity

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 320 files: no findings. | `e0efeabbc6` | 2026-12-03T18:16:48Z | codex |
| unit | passed | OK (skipped=1) | `e0efeabbc6` | 2026-12-03T18:18:04Z | codex |
<!-- aidw:checks:end -->

## Acceptance matrix

| Item | Status | Evidence |
|---|---|---|
| AC-1 | Passed | Legacy records without a channel were read as A0 with byte-for-byte state preservation; existing approval/preflight regressions passed. |
| AC-2 | Passed | Synthetic first approval rendered the full document and fingerprint. A second-version CLI exercise displayed the verified diff, then the full captured document, and froze v2. |
| AC-3 | Passed | Focused tests covered cancellation, noninteractive invocation, invalid controls, excessive input and a stale review. No new snapshot or state mutation on refusal. |
| AC-4 | Passed | Confirmed plan retains its spec hash. CRLF-only and state-only mutations caused refusal after reacquiring the lock. |
| AC-5 | Passed | Agent-operated synthetic terminal produced A1 with an unverified operator; an agent-supplied quote and identity stayed A0. |
| AC-6 | Passed | Existing lifecycle, hook, preflight, scope, stale approval and override scenarios passed in the full suite. |
| AC-7 | Passed | Local full regression, exact source CI, privacy, quality checks and independent focused recheck passed. |
| EC-1 | Passed | Legacy test removes channel in a disposable fixture and compares state bytes before and after status. |
| EC-2 | Passed | First-approval rendering and successful spec/plan confirmation covered in the focused tests. |
| EC-3 | Passed | Noninteractive, blank and incorrect responses cannot create an approval. |
| EC-4 | Passed | Canonical-equivalent changed raw bytes and intervening state-only changes were refused. |
| EC-5 | Passed | Agent-operated terminal test and CLI status/check distinguish observed channel from identity. |
| EC-6 | Passed | Modified prior snapshot is refused before displaying its diff. |
| EC-7 | Passed | Synthetic unsent evidence stays A0; no human-source authentication is claimed or inferred. |
| EC-8 | Passed | Existing gate checks and plan/spec binding tests passed; reviewed task state is compared again under lock. |
| EC-9 | Passed | Tests cover control sequences, NULs and oversized artifacts. First approval and revision rendering are bounded. |
| EC-10 | Passed | Existing override, refusal and audit requirements remain in the legacy regression suite. |
| DW-1 | Passed | Rows above and focused independent review cover FR-1–7 and EC-1–10. |
| DW-2 | Passed | The exact candidate includes legacy, TD-25, approval interaction, race and golden tests. The help golden changed only for the interactive option. |
| DW-3 | Passed | Exact candidate CI on six supported platform/interpreter combinations, plus pinned Ruff and Mypy. |
| DW-4 | Passed | Independent focused code recheck GO; reviewed the trust limit and legacy read behavior. |
| DW-5 | Passed | Candidate changes were confined to implementation, documentation and tests; TD-19 and later trust features remain separate. |

## Exact source

Commit `bd72b6a15e9d8fe830564a9d7d3282d2972b91ac`, fingerprint `e0efeabbc665f9b8ca37e963c0975067f1f2211a805255d3f35fb859a421636e`. [Isolated CI](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47171428987) passed 7/7. Each platform job runs the unit/scenario suite, privacy scan and version check. The local official unit check ran 295 tests, with one platform skip. A preliminary run on the intermediate source detected the changed help output. A later successful run overlapped the privacy record update and could not record its result. The final recorded run was serialized.

## Limitations

TD-19 remains open. Terminal presence cannot authenticate a person. Multi-file persistence and uncoordinated writers retain their existing limits.
