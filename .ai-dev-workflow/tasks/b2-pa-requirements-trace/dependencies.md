# Dependencies: Bundle 2 P-A: requirement graph and baseline: F2.7.3, F4.2.1, F4.3.2, F4.3.4

| ID | Type | Class | Gate | Owner | Summary |
|----|------|-------|------|-------|---------|
| DEP-1 | data | Verified | — | Project | F2.7.1 record store (all eleven families, `refs`, expected-revision updates) and F4.3.1 `REQ` records with the `requirements` command are integrated. |
| DEP-2 | security | Verified | — | Project | F2.7.2 hash-bound approvals provide the `single:baseline:<file>` scope with A0/A1 channel labels; TD-19 stays open and an A1 operator remains unverified. |
| DEP-3 | data | Verified | — | Project | The Questions Engine package (stacked base of this branch) provides `questions check`, `requirements map` and the `Q` basis revisions that the trace index reads. |
| DEP-4 | decision | Verified | — | Owner | D-047 Practical MVP Bundle 2 membership and D-048 deferral of event-log integrity; owner directive of accelerated continuous execution authorizes preparing this package, which still needs its own approved spec and plan. |

## Details

No blocking dependency. The owner decided OD-1 to OD-6 on 2026-12-09: mandatory baseline binding to spec approval in feature mode with reuse of a current baseline approval at every depth, conservative file-level target status, dangling checks only inside `check`, depth L2, requirements.md as the baseline, and the existing approval size limits with write-time bounds and a trimming resolution instead of a late block.
