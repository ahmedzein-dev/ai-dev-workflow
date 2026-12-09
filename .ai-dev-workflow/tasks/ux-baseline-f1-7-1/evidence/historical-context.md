# Historical context — separate from UX-A and UX-B fresh runs

This table cites existing task records for context only. It does not supply the UX-A or UX-B baseline measurements. The counts below are directly counted `state.json` history entries, not complete user interactions or executed-command totals.

| Record | Directly supported fields | Coverage limit |
|---|---|---|
| `.ai-dev-workflow/tasks/security-td-25/state.json` | Created `2026-11-22T09:14:29Z`, closed `2026-11-23T05:01:42Z`; 18 stage events, 4 recorded approvals, 44 check events | Security and release work crossed engine versions and branches. The task journal does not contain a complete user/assistant transcript or every shell command. Its elapsed interval is not an active-effort measure or a UX-A/UX-B comparison. |
| `.ai-dev-workflow/tasks/state-store-f1-0-5/state.json` | Created `2026-11-23T07:03:13Z`, closed `2026-11-25T06:01:49Z`; 14 stage events, 2 recorded approvals, 8 check events | A larger persistence feature with CI, audit and owner waiting. The journal does not establish full interaction or command totals or first useful result time. |
| `examples/sample-task/.ai-dev-workflow/tasks/saved-favorites/state.json` | Created `2026-11-12T06:10:53Z`, closed `2026-11-12T06:10:55Z`; 9 stage events, 2 recorded approvals, 1 check event | Curated example, not a timed human session. Its two-second journal interval must not be used as a real user-effort or delivery-speed observation. |

For all three sources, total user/assistant turns, total executed commands, total questions and time to first useful result are **unavailable** from the inspected task journals alone. Any directly recorded approval or stage count remains a field-level historical observation. Fresh UX-A and UX-B runs have separate task IDs, seed commits, prompts, event ledgers and evidence labels. No historical spec, plan, approval snapshot or solution was present in either fresh fixture seed.
