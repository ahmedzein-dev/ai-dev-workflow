# Verification: Foundation Recovery F2.6.3 remaining security corrections

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 855 files: no findings. | `20d0460af2` | 2026-12-14T06:54:08Z | unknown-agent |
| unit | passed | OK (skipped=10) | `20d0460af2` | 2026-12-14T06:47:04Z | unknown-agent |
<!-- aidw:checks:end -->

## Acceptance matrix

| Item | Status | Evidence |
|---|---|---|
| AC-1 | Not Verified | Focused discovery and approval privacy fixtures passed. Final local unit and privacy checks passed. Cross-platform verification remains pending. |
| AC-2 | Passed | Local InputBoundaries, DepthReadiness, approval-channel, baseline and CLI refusal regressions passed on the decoupled candidate. Approval and readiness retain their artifact, depth and no-write boundaries. |
| AC-3 | Passed | The R-1 through R-4 audit and focused evidence is retained. Current requirement-baseline, engineering-store, approval-channel, decision, staleness, topic and setup fixtures passed, including concurrent writers and the protected lock namespace. |
| AC-4 | Passed | Current trust, check integrity, approval metadata, evidence, and record-path regressions passed. The documented same-account and Git filter boundaries remain applicable. |
| AC-5 | Passed | EvidenceMeaning and the evidence and outcomes regressions passed for distinct conditions, proxy warnings and independent reference validity. |
| AC-6 | Passed | EvidenceMeaning and revision-evidence regressions passed for formatting-only, mixed and substantive audit edits. |
| AC-7 | Passed | Targeted roadmap consistency test detects isolated drift, resynchronizes current counts and retains the historical baseline. |
| AC-8 | Blocked | Platform-neutral ACL, mask, file identity and guard-removal fixtures passed. Native Windows evidence requires the final hosted candidate. |
| AC-9 | Passed | BaselineEvidence and LogLifecycle passed, covering omission of v2 fields, refusal before execution, and interruption or input changes during publication. |
| AC-10 | Blocked | Current local unit, privacy and golden checks passed. The prior pinned lifecycle and SC-1 through SC-6 reconciliation remain attached to their original evidence. Hosted and native Windows verification remain pending. |
| EC-1 | Passed | Focused path normalization, no echo, and permitted repair-state diff fixture. |
| EC-2 | Passed | Current InputBoundaries and DepthReadiness passed, including refusal before a snapshot and read-only readiness parity. |
| EC-3 | Passed | Current requirement-baseline, engineering concurrency, lock recovery, decision provenance and delegated revision regressions passed. |
| EC-4 | Passed | Current distinct-row, proxy and evidence reference regressions passed. |
| EC-5 | Passed | Current formatting-only and substantive audit context regressions passed. |
| EC-6 | Blocked | Native Windows verification outstanding. Cross-platform fault injection verified the conservative permissions checks. |
| EC-7 | Passed | Current BaselineEvidence and LogLifecycle passed, including refusal and interrupted publication. |
| EC-8 | Passed | Focused drift and commit-mode refusal fixtures passed. |
| DW-1 | Blocked | Local AC and EC evidence is reconciled here with the prior focused audit. Native Windows ACL evidence remains outstanding for AC-8 and EC-6. |
| DW-2 | Passed | Independent delta findings are recorded as addressed. The exact golden approval is recorded via the engine. |
| DW-3 | Blocked | Current unit and privacy checks passed. Native Windows and exact hosted CI remain pending. |

## Behavioral checks

Development fixtures ran directly as scoped regressions. These are external focused results rather than configured full-suite or privacy evidence. The accepted parent evidence remains bound to the original fingerprints. Ruff and mypy passed during development.

All ten cases reported by the authorized retry passed after fixture corrections. Coverage exercised A1 confirmation and cancellation, binding to the requirement baseline, the empty-store approval lock, the policy receipt required for delegation, the unchanged gate transcript, and privacy-safe refusals. The approved CLI golden was unchanged.

## Limitations

The two approved check commands passed via the pinned export of 688559b5a7fc48a222ec0cad5e4ba9b12d565d06 on candidate source fingerprint 03d80e7fce1f3ee4055e29128e064d8acc6303254f082063ccef0d96807fe804. The blocked and failed unit runs and earlier privacy result are retained. Hosted CI and native Windows evidence remain pending. This task stays open.

## Performance and architecture optimization

The unit and privacy checks passed for `9fcfcaa03e4e625da7ee888813a22ceb51ae750b` at source fingerprint `6cab64a5d0a4efbe680abbac4c544613dd12ac66262e7eb3e3e72068f8519c53`. The engine recorded 803.3 seconds for 1,061 unit cases with 10 skips and 1.3 seconds for privacy with 839 files and no findings. Two analyzer cases moved to a Git-free class with their assertions intact. Three lock regressions were added. The approved CLI golden files match the preserved baseline.

The same 94-case cohort improved from 154.7 to 108.6 seconds and from 9,505 to 5,646 Git launches. Ignore probes fell from 3,447 to 1,101, root lookups from 1,958 to 1,120, baseline existence probes from 171 to zero, and Git initialization from 73 to one. Status, index and hash calls were unchanged in this comparison. In individual production probes, discovery, decision and the early stage transition dropped from six to two Git launches each.

The optimized cohort completed with 1, 2 and 4 processes in 108.6, 54.4 and 31.5 seconds, using 105.9, 103.1 and 114.9 CPU seconds and 55.0, 116.5 and 211.9 MiB sampled peak RSS. All configurations ran the same test IDs, with no processes left in the cohort scratch directories. Two workers are the measured balance for that cohort. The full verification used the approved serial command. Full verification's Git trace recorded 38,102 top-level launches, including Git started by external tools and the engine. The historical profile's 69,183 count covered direct invocations within measured tests, so the matched cohort supplies the exact comparison.

Linked worktrees use distinct Git directories and a shared common Git directory. Git listed the probe lock placed in an alternate administrative directory inside a worktree. Mixed engine versions would still need the legacy lock namespace to coordinate. The candidate retains that namespace with validated actual lock and recovery paths. Hosted CI and native Windows verification remain pending.

## Git decoupling

The tested source was `fd9abb74c9db0457a811aab1a9aaaedd732cee2c` with fingerprint `e0e6ffc47d3b68274306726b789355aeb54bc9f1bfe48844bc3ae7e37e329505`. The unit run passed in 576.6 engine seconds with 1,061 cases and 10 skips. Privacy passed in 1.4 seconds across 839 files. The approved CLI golden and public signature pins match. The first full result is retained. Its two failures exposed a public signature change and import cycle, both corrected and verified in the accepted run.

The matched 94-case serial cohort dropped from 5,646 to 4,407 Git launches, from 108.55 to 77.07 seconds elapsed, and from 105.90 to 76.09 CPU seconds. Sampled peak RSS rose from 55.0 to 64.1 MiB. Ignore probes in the cohort fell from 1,101 to zero. A changed-file preflight went from nine Git launches to five, sharing one status and one hash observation. Discovery, decision, early stage, and engineering requirement creation each use one public worktree lookup. Full top-level Git launches fell from 38,102 to 27,120. Root lookups were 9,432, status commands 5,486, index or inventory listings 4,186, hash commands 3,053, and ignore probes three. The remaining ignore calls protect explicit engineering migration backups.

Two workers ran the same cohort in 42.46 seconds with 80.70 CPU seconds and 123.8 MiB sampled peak RSS. Four took 25.29 seconds with 92.68 CPU seconds and 230.0 MiB. The serial run used the least CPU and memory, two workers were the middle option, and four won on elapsed time. All cohorts ran the same IDs and left no scratch-directory processes. Full verification used the approved serial command.

Discovery counted 1,061 cases before and after: ten IDs moved and four obsolete ignore-mechanism cases were replaced by four protected-namespace cases. Real cross-process tests covered live contention and stale recovery. Alternate in-worktree metadata, exact Git index exclusion, linked worktree identity, symlink refusal and quiescent cutover were exercised on macOS. The retained migration backup regression passed. Native Windows protection remains pending.

The F2.5.2 ResourceWarning was reproduced in the interruption fixture when both the initial wait and reaping wait were interrupted. The cleanup fix retries once within the existing wait budget. The focused interruption tests and full pass had no ResourceWarning, and the strengthened regression checks both leader reaping and descendant termination.

## Workspace and source-state decoupling

Tested source `a59f059c26682877e6ebbb3d752ca0cf8b12db3b` has fingerprint `96a368684519b5d9ef7260217a8ff65215ba1b599cc5a2e05ff1ccb14bb70a32`. The owner-trusted unit command passed in 484.4 engine seconds across 1,063 cases with 10 skips. Privacy passed in 1.3 seconds across 839 files with no findings. The unit timeout stays at 2700 seconds. The first result remains recorded against `ca24483c0cbb3971981f65abc0e079b7b46fb259`. Repeated setup on a test instance reused its deleted checkout. Resetting the lazy fixture corrected all affected cases, with their assertions and approved CLI goldens preserved.

The comparable full traces recorded 27,120 and 22,948 top-level launches. The previous full unit run took 576.6 engine seconds. Both traces include Git calls made by the engine and external tools.

| Git operation | Previous full run | Current full run |
|---|---:|---:|
| Workspace root | 9,432 | 8,232 |
| Working-tree status | 5,486 | 3,799 |
| Index and eligible inventory | 4,186 | 3,832 |
| Blob hash | 3,053 | 2,145 |
| Baseline diff | 1,024 | 1,025 |
| HEAD resolution | 1,933 | 1,924 |
| Git metadata path | 665 | 656 |
| Remote enumeration | 749 | 743 |
| Ignore checks | 3 | 3 |

The 15 matched production probes used 99 and 68 Git subprocesses. Setup update went from three to one, plan approval from seven to five, a dirty-source step from seven to five, audit entry from 19 to 11, and final-report entry from 25 to 13. Required external check execution stayed at eight. Worktree binding remains at independent public operations. Index, status, hashing and revision queries retain Git's tracking, filtering and provenance semantics. Observations made before an external process remain separate from the fresh ones used to record evidence. Local exclude resolution and remote enumeration still use Git's worktree and configuration semantics. The remaining three ignore probes exercise migration backups.

The 94-case serial cohort used 4,407 and 3,618 Git launches and took 77.07 and 62.42 seconds. The same current IDs were run in these configurations.

| Workers | Elapsed seconds | CPU seconds | Sampled peak MiB |
|---|---:|---:|---:|
| 1 | 62.42 | 61.47 | 58.7 |
| 2 | 34.24 | 64.79 | 105.3 |
| 4 | 20.04 | 73.16 | 207.7 |

Four workers finished the cohort fastest. Serial used the least CPU and memory. Full verification ran serially. The parser probe measured 4.56 ms per fresh in-process parse and 0.02 ms with the grammar reused. Using an absolute path to the same Git executable reduced root lookup by less than 0.2 ms. The local platform-native executable was faster in the probe. The engine continues to use the Git selected by the caller's environment.

The fixture census accounts for all 1,063 test IDs. 77 previous cases no longer need the shared Git fixture, including 64 with the same IDs. Two new regressions cover scoped binding and fresh source observation. Real checkout tests retain the Git behavior and provenance assertions. Filesystem fixtures retain the actual containment and concurrency checks for operations below workspace binding. Census SHA-256 `ac40ea5185ab5a739b3f16ee683b32d8f75320d84460508b33b0fb613ebf12c4`. Measurement summary SHA-256 `0eb5ce1862c5a58ba1813adee3e765402d8d07f5009ac4562cd2c3893ad91e72`.

The protected lock namespace and subprocess reaping correction are unchanged. The earlier SC-1 through SC-6 measurements stay bound to their original evidence. Native Windows protections and exact hosted verification remain pending. The task stays open.

## Final workspace and execution-strategy verification

The tested source is `b7bfd74180470a3191a34afc16e057959576b005` at code fingerprint `50d2bc6d383ff68ee5e26ebe2ee6b61ea7ba59b9af11404768988e64847d491f`. The unchanged owner-trusted unit command passed in 480.7 engine seconds with 1,064 cases and 10 skips. Privacy passed in 1.4 seconds across 839 files. Ruff, mypy, CLI goldens and public signature pins passed.

The CLI now renders resume from the checkout already validated by its mutation. Focused production probes measured one root lookup for resume, down from two. Status, the records check, the trace index and approval readiness each retained one. A nested checkout created between operations was discovered on the following call. A desktop session can retain the workspace path and reuse the validated binding within a single synchronous engine operation. Each independent command, review/confirmation boundary and new checkout needs its own validation. The validated path carries no approval or evidence freshness.

Eleven approval and migration cases now run the real record, lock and durability logic below workspace binding. The paired focused run went from 86 Git launches to zero across the same assertions. CLI approval, interactive confirmation, and Git exclusion of migration backups retain real integration coverage. Four migration and three CLI cases moved to separate classes. One parser regression was added and all previous cases were retained. In repeated in-process invocations, fresh versus reused grammar took 51.09 versus 44.59 ms for an actual status query, 4.38 versus 0.25 ms for help, and 4.17 versus 0.06 ms for an invalid option. The regression also verifies that a handler cannot mutate the next invocation's defaults.

The serial Git trace records 22,948 to 22,841 launches, including 8,232 to 8,145 root lookups. The trace includes independent API, CLI and test bindings. The aggregate trace does not identify each lookup's caller. The worktree status, index and inventory, blob filters, revision and baseline diff queries preserve Git source semantics. Metadata-path and remote queries serve clone exclusion and setup recommendations. The three ignore queries exercise migration backup protection. Explicit Git setup and mutation remain in tests that require checkout and provenance guarantees.

On this macOS host `/usr/bin/git` is the Apple developer-tool shim that calls into `libxcselect` to invoke `xcrun`. `xcrun --find git` identified Xcode's direct binary. The existing matched timings for PATH, the same shim by absolute path, and the direct binary were 13.11, 12.94 and 4.29 ms for root lookup. Caller selection stays unchanged. An optional direct-executable mode would require an explicitly selected absolute binary identity, a separate approved execution environment and fresh verification evidence. The Python command's trust fingerprint does not pin the Git process it starts.

| Exact-candidate verification mode | Wall seconds | CPU seconds | Sampled peak process-tree MiB |
|---|---:|---:|---:|
| Configured serial command | 481.68 | 431.07 | 268.8 |
| Four isolated workers plus the serial process-test lane | 179.48 | 479.24 | 356.8 |

The parallel experiment assigned complete modules using historical durations. Each worker had its own home, temporary directory and process group. The four shards finished in 120.84 to 134.13 seconds. The 47 timing and process-containment cases in `test_process` ran alone, taking 44.74 seconds including lane overhead. The trial started every discovered ID exactly once, reported the same 10 skips, passed every worker, and observed no surviving descendants or open scratch-directory handles. Four workers are the fastest verified full local strategy. The configured serial command remains authoritative. The two-worker evidence covers the earlier cohort. Adopting another configured command requires owner review and trust. Native Windows and hosted verification remain pending.

Measurement summary SHA-256 `ebe6250624f8c6c0e669342f30e755333270b688e11d264218a43110eb319ddb`.

## Foundation correction verification under D-049

Source `f4236ccc5c60d7d1aaa6a323ec895e7a461c1112` has source v2 fingerprint `7907a044d1973f04f23854eb4939bd7e01a70299c9eebfc412a347a00a89d0a2`.
The owner confirmed checkout-bound review `4808e24ba44c2da0` for the original serial and privacy commands.
The first candidate `a3c00062947c39c43965647a675da92332b5bcb4` remains a failed attempt in state history.
The corrected configured serial check passed in 388.6 engine seconds with 1,095 discovered, 1,085 passed and 10 skipped.
Privacy passed in 1.3 seconds with 850 files scanned and no findings.
Ruff and mypy passed. No CLI golden was updated. The serial entry carries the engine's default unknown-agent label.

The instrumented outer run took 389.52 seconds, used 332.75 CPU seconds and peaked at 292.84 MiB sampled descendant RSS.
Git Trace2 recorded 15,537 top-level starts and 119 nested starts. No sampled survivor remained.
Older digests and scenario results keep their original scope. They cannot prove source v2 guarantees.

The existing rows retain their recorded status. AC-1 awaits cross-platform verification. AC-8 and EC-6 require native Windows evidence.
AC-10, DW-1 and DW-3 stay blocked. The isolated CI DW-2 and F2.5.3 correction AC-11 hosted obligations are separate and remain open.
The previous golden review and delta review do not cover this architectural change. Independent architectural and security review remains required.
No foundation acceptance or task closure is claimed.
