# AC-10 mapping to preserved evidence

AC-10 (PHASE_01.md): reproducible UX-A and UX-B baselines record the engine version, task context and measurement method; each value is labelled measured, estimated, assumed or unavailable before any usability target or improvement claim. All paths are under `.ai-dev-workflow/tasks/ux-baseline-f1-7-1/` (read only; nothing here is a new measurement). UX-B means the 28-file replacement; the original UX-B is excluded (see `representativeness.md`).

| AC-10 element | UX-A | Replacement UX-B |
|---|---|---|
| Engine version | Stable v1.0.1 from development source `060b54b`; agent Codex CLI `0.171.0-alpha.13`, `gpt-6.2-sol`, Python 3.13.2. `evidence/metric-recount.md` (header). Measured. | Stable v1.0.1 (tag target `6a7cba0`), source `060b54b`; separate Codex subagent context, same model. `evidence/ux-b-replacement-seed.md`, `evidence/ux-b-replacement-metric-recount.md`. Measured. |
| Task context | One-word spelling fix in `app/favorites.py`, fixture task `fix-unavailable-item-message`. `evidence/ux-a-endpoint.md`, `evidence/seed-manifest.md` (which also records managing source `060b54b`). Measured. | Offline favorites sync feature with spec and plan approvals, task `ux-b-offline-favorites-replacement-1`. `evidence/ux-b-replacement-seed.md`, `evidence/ux-b-replacement-seed-manifest.json` (28 files). Measured. |
| Measurement method | Prompt and response turns from timestamped CLI session files, public references in `evidence/fresh-run-ledger.md`, `interaction-ledger.md`, `agent-command-ledger.md`, `workflow-invocations.md`; method in `metric-recount.md`. Measured. | Recount in `evidence/ux-b-replacement-metric-recount.md` from engine state history, approval chronology and observed clock readings; no durable turn ledger, stated there. Independent audit: `evidence/ux-b-replacement-independent-audit.md`. Measured (method) with stated gaps. |
| Interactions | 3 invocation/resumption messages and 6 agent messages (CLI subset). Full total unavailable (no complete controlled-integrator transcript). `metric-recount.md`. Measured subset, total Unavailable. | Full total Unavailable: no complete durable turn ledger. Only a subset is recorded (invocation, 1 finding, 2 owner approvals). Unavailable. |
| Commands | 53 shell calls, 30 stable workflow invocations, 4 nonzero exits (agent trace). Whole-run total Unavailable. Measured subset. | Stable-CLI, shell and other totals Unavailable. 32 state-history events measured but explicitly not a command count. Measured (events) / Unavailable (commands). |
| Approvals | 2 valid owner approvals: spec `22f3aaed…`, plan `241c463d…`. Measured. | 2 genuine owner approvals: spec `5ba12f1b…` (06:25:47Z), plan `8738aed7…` (06:58:03Z), checked by the independent audit. Measured. |
| Questions | 0 product clarification questions in the complete agent-message subset; 2 approval requests counted separately. Measured subset. | 1 consequential decision is recorded; full distinct-question count Unavailable (no turn ledger). Full count Unavailable. |
| Time to first useful result | 53.334 s (09:45:32.831Z to 09:46:26.165Z). Measured. | About 21 s, an upper bound from second-level clock readings; exact elapsed Unavailable. Estimated. |
| Record overhead | 9 files, 26,935 bytes, 2,307 Markdown tokens, after closure. `evidence/ux-a-endpoint.md`. Measured. | 9 files, 62,454 bytes, 6,885 tokens at the active FINAL_REPORT stop (not formally closed). Measured. |

Result: every element is cited for both baselines with a label or a stated unavailable reason. No element was invented. Unavailable totals are the parent's recorded limits (no complete turn or command ledger for the controlled-integrator actions and the replacement subagent) and stay unavailable.


Note: the record-overhead values are not like-for-like (UX-A after closure, replacement at an active FINAL_REPORT stop). The replacement's Python 3.13.2 run is in `reproducibility-check.md`.

**UX-A reproducibility (S3b):**  Recorded hashes of 6 portable seed files match the seed commit (6 of 6); the unintended bytecode artifact F-1 cannot be rebuilt and is a stated limitation. `evidence/ux-a-reproducibility.md`. Measured (hash comparison; nothing re-measured).  The replacement's 28 of 28 is in `reproducibility-check.md`.
