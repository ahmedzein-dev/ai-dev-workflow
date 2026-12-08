# Verification: F2.7.2 Generic Hash-Bound Approvals and Decision-Set Approvals

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 544 files: no findings. | `c325c3a299` | 2026-12-08T18:05:07Z | claude-code |
| unit | passed | OK (skipped=7) | `c325c3a299` | 2026-12-08T18:05:08Z | claude-code |
<!-- aidw:checks:end -->

## Acceptance matrix

One row for every AC and EC in the approved spec and every "Done when" item, numbered DW-1, DW-2, … in
order. Status is Passed, Failed, Blocked or Not Verified. Evidence names the test, command or inspection;
for Blocked and Not Verified it says why. A check that did not run is never Passed.

| Item | Status | Evidence |
|------|--------|----------|
| AC-1 | Passed | Scoped baseline fixture retrieves exact reviewed snapshots and SHA-256 (tests/test_generic_approvals.py, unit check 442 tests OK on the replay). check:unit |
| AC-2 | Passed | Deterministic set ordering and membership, distinct independent approval and stale-member refusal have targeted tests. check:unit |
| AC-3 | Passed | Cancellation, wrong confirmation, stale context and pre/post-write failures are distinguished. A1 always uses unverified operator output. check:unit |
| AC-4 | Passed | Legacy no-receipt read returns draft. Changed or invalid inputs and corrupted receipts cannot supply coverage. Prior versions survive a new approval. check:unit |
| EC-1 | Passed | Changed decision yields stale set and refuses an old confirmation. check:unit |
| EC-2 | Passed | Scope binder restricts set members to distinct supported decision identities. check:unit |
| EC-3 | Passed | Cancellation creates no coverage. Simulated write and lock cleanup errors direct inspection when outcome may be durable. check:unit |
| EC-4 | Passed | Terminal fixture reports observed A1 with unverified operator. check:unit |
| EC-5 | Passed | Prior records without receipts remain draft and undergo no conversion. check:unit |
| DW-1 | Passed | Deterministic set receipts, revision/lock checks, privacy and independent review passed on the original candidate; the replay is code-identical and passed the full suite and privacy scan. Exact-commit CI is recorded in report.md. check:unit |

## Behavioral checks

The six F2.7.2 files were diffed against approved candidate 9bfc84a: the implementation, test and documentation files are identical; only tests/golden/workflow-help.txt and cli/main.py differ because the v1.0.4 base has other changes. The full unit suite (442 tests, 7 skipped) passed on the replay, covering existing features.

## Limitations

TD-19, TD-29 and TD-30 remain open. A1 describes an observed interactive channel with an unverified operator. Per-scope publication uses one guarded file. Coverage reports an observation under the cooperative lock and cannot bind future writes to other files. The plan approval was renewed (v2, unchanged hash) on 2026-12-08 for engine compatibility; see the F2.5.3 observation in docs/roadmap.

<!-- aidw:evidence-revision 1 -->
